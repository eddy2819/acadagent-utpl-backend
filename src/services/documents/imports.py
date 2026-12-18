"""Importaciones privadas TIC. Un único commit por operación de escritura."""

import logging
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import func, select

from src.config import get_settings
from src.core.constants import PDF_MIME_TYPE
from src.core.exceptions import DocumentIntegrityError
from src.enums import DocumentImportStatus as Status
from src.enums import DocumentProcessingStatus, ProcessingAttemptStatus
from src.integrations.minio_client import get_pdf, put_pdf
from src.models import AcademicProgram, DeliveryMode, Document, DocumentProcessing
from src.models import DocumentImport as Batch
from src.models import DocumentImportItem as Item
from src.models import DocumentVersion as Version
from src.schemas.document_import import DocumentImportRead
from src.schemas.document_import_item import DocumentImportItemRead
from src.schemas.intake import Draft
from src.services.proposal_validation import intake
from src.services.proposal_validation.common import (
    TicError,
    audit,
    invalid,
    missing,
    transaction,
)
from src.tools.tic_form import extract, norm
from src.tools.validate_document import read_and_validate_pdf

logger = logging.getLogger(__name__)
TTL = timedelta(hours=24)
MAX_FILES = 2


def now():
    return datetime.now(UTC)


def owned(db, actor, uid, *, lock=False):
    stmt = select(Batch).where(Batch.user_id == actor, Batch.id == uid)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    row = db.scalar(stmt)
    if not row:
        raise missing()
    return row


def ensure(row, *allowed):
    if row.expires_at <= now():
        raise TicError("import_expired", "La importación ha caducado.", 410)
    if row.status not in allowed:
        raise TicError(
            "import_state", "El estado de importación no permite esta operación."
        )


def items(db, row):
    return db.scalars(
        select(Item)
        .where(Item.import_id == row.id, Item.user_id == row.user_id)
        .order_by(Item.position)
    ).all()


def create(db, actor, data):
    if data.process_type != "proposal_validation":
        raise invalid("Por ahora la importación admite propuestas TIC.")
    row = Batch(user_id=actor, process_type=data.process_type, expires_at=now() + TTL)
    db.add(row)
    db.flush()
    audit(db, actor, row, "import.created")
    return DocumentImportRead.model_validate(row)


def detail(db, actor, uid):
    row = owned(db, actor, uid)
    return {
        "session": DocumentImportRead.model_validate(row),
        "items": [DocumentImportItemRead.model_validate(i) for i in items(db, row)],
    }


def checked_bytes(version):
    if (
        version.size_bytes > get_settings().max_pdf_upload_bytes
        or version.mime_type != PDF_MIME_TYPE
    ):
        raise DocumentIntegrityError()
    raw = get_pdf(version.bucket, version.object_key, version.size_bytes)
    if sha256(raw).hexdigest() != version.sha256:
        raise DocumentIntegrityError()
    return raw


def upload(db, actor, uid, stream):
    settings = get_settings()
    vid = uuid4()
    key = f"imports/{uid}/{vid}.pdf"
    attempted = False
    try:
        with transaction(db):
            row = owned(db, actor, uid, lock=True)
            ensure(row, Status.CREATED, Status.UPLOADING, Status.FAILED)
            existing = items(db, row)
            if len(existing) >= MAX_FILES:
                raise invalid("Máximo dos propuestas.")
            content = read_and_validate_pdf(
                stream=stream,
                max_bytes=settings.max_pdf_upload_bytes,
                max_pages=settings.max_pdf_pages,
            )
            digest = sha256(content).hexdigest()
            if any(
                db.get(Version, i.document_version_id).sha256 == digest
                for i in existing
            ):
                raise TicError("duplicate_file", "El PDF ya está en esta importación.")
            pos = len(existing) + 1
            doc = Document(title=f"Propuesta {pos}", document_type="tic_proposal")
            db.add(doc)
            db.flush()
            version = Version(
                id=vid,
                document_id=doc.id,
                uploaded_by=actor,
                version_number=1,
                bucket=settings.minio_bucket,
                object_key=key,
                sha256=digest,
                mime_type=PDF_MIME_TYPE,
                size_bytes=len(content),
                processing_status=DocumentProcessingStatus.PENDING,
            )
            db.add(version)
            db.flush()
            item = Item(
                import_id=uid,
                user_id=actor,
                document_version_id=vid,
                position=pos,
                document_role="proposal",
            )
            db.add(item)
            row.status = Status.UPLOADING
            row.error_code = None
            db.flush()
            attempted = True
            put_pdf(version.bucket, key, content)
            checked_bytes(version)
            audit(db, actor, row, "import.uploaded")
            return DocumentImportItemRead.model_validate(item)
    except Exception:
        if attempted:
            logger.error(
                "import_reconciliation_required", extra={"version_id": str(vid)}
            )
        raise


def annotate(db, result):
    hints = result["suggestions"]
    for key, model in [("program", AcademicProgram), ("mode", DeliveryMode)]:
        if key not in hints:
            continue
        name = norm(hints[key]["value"])
        ids = [
            r.id
            for r in db.scalars(select(model).where(model.is_active.is_(True)))
            if name in (norm(r.code), norm(r.name))
        ]
        if len(ids) == 1:
            hints[key]["candidate_id"] = ids[0]
    return result


def process(db, actor, uid, email):
    # Dos fases breves. No mantener bloqueada la sesión SQL durante Docling.
    with transaction(db):
        row = owned(db, actor, uid, lock=True)
        ensure(row, Status.UPLOADING, Status.READY_FOR_REVIEW, Status.FAILED)
        entries = items(db, row)
        if not entries:
            raise invalid("Carga primero los PDF.")
        row.status = Status.PROCESSING
        row.error_code = None
        jobs = []
        for i in entries:
            v = db.get(Version, i.document_version_id)
            number = (
                db.scalar(
                    select(func.max(DocumentProcessing.attempt_number)).where(
                        DocumentProcessing.document_version_id == v.id,
                        DocumentProcessing.stage == "tic_preview",
                    )
                )
                or 0
            )
            job = DocumentProcessing(
                document_version_id=v.id,
                stage="tic_preview",
                attempt_number=number + 1,
                tool_name="docling-parse",
                tool_version="unknown",
                started_at=now(),
                status=ProcessingAttemptStatus.RUNNING,
            )
            db.add(job)
            db.flush()
            jobs.append((job.id, v.id))
    output = []
    try:
        for jid, vid in jobs:
            with transaction(db):
                version = db.get(Version, vid)
                if not version or version.uploaded_by != actor:
                    raise missing()
                raw = checked_bytes(version)
            engine, result = extract(raw, get_settings().max_pdf_pages, email)
            with transaction(db):
                job = db.get(DocumentProcessing, jid)
                job.status = ProcessingAttemptStatus.SUCCEEDED
                job.tool_version = engine
                job.finished_at = now()
                db.get(
                    Version, vid
                ).processing_status = DocumentProcessingStatus.EXTRACTED
                output.append({"document_version_id": vid, **annotate(db, result)})
        with transaction(db):
            row = owned(db, actor, uid, lock=True)
            ensure(row, Status.PROCESSING)
            row.status = Status.READY_FOR_REVIEW
            audit(db, actor, row, "import.previewed")
        return output
    except Exception:
        with transaction(db):
            row = owned(db, actor, uid, lock=True)
            if row.status == Status.PROCESSING:
                row.status = Status.FAILED
                row.error_code = "extraction_failed"
            for jid, vid in jobs:
                job = db.get(DocumentProcessing, jid)
                if job.status == ProcessingAttemptStatus.RUNNING:
                    job.status = ProcessingAttemptStatus.FAILED
                    job.error_code = "batch_interrupted"
                    job.finished_at = now()
                    db.get(
                        Version, vid
                    ).processing_status = DocumentProcessingStatus.FAILED
        raise


def confirm(db, actor, uid, data):
    row = owned(db, actor, uid, lock=True)
    if row.status == Status.CONFIRMED:
        return Draft(case_file_id=row.case_file_id, submission_id=row.submission_id)
    ensure(row, Status.READY_FOR_REVIEW)
    entries = items(db, row)
    for i in entries:
        checked_bytes(db.get(Version, i.document_version_id))
    draft = intake.register(db, actor, data, entries)
    ensure(row, Status.READY_FOR_REVIEW)
    row.submission_id = draft.submission_id
    row.case_file_id = draft.case_file_id
    row.status = Status.CONFIRMED
    row.confirmed_at = now()
    audit(db, actor, row, "import.confirmed")
    db.flush()
    return draft


def cancel(db, actor, uid):
    row = owned(db, actor, uid, lock=True)
    ensure(
        row, Status.CREATED, Status.UPLOADING, Status.FAILED, Status.READY_FOR_REVIEW
    )
    row.status = Status.CANCELLED
    row.error_code = None
    audit(db, actor, row, "import.cancelled")
