"""Entregas y referencias a versiones privadas del expediente."""

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.core.exceptions import (
    AttachmentReferencedError,
    CaseFileNotFoundError,
    DocumentAccessError,
    DocumentAlreadyAttachedError,
    DraftExistsError,
    SubmissionLockedError,
    SubmissionNotFoundError,
)
from src.core.logging import request_id
from src.db.transactions import write_transaction
from src.enums import SubmissionStatus
from src.models import (
    AuditEvent,
    CaseFile,
    Document,
    DocumentVersion,
    Submission,
    SubmissionDocument,
    SubmissionIssue,
    TicProposalDocument,
)
from src.services.case_files.service import get_own_case_file
from src.services.proposal_validation.common import TicError


def _audit(
    session: Session,
    actor: UUID,
    submission: Submission,
    action: str,
    version_id: UUID | None = None,
) -> None:
    session.add(
        AuditEvent(
            actor_id=actor,
            action=action,
            entity_type="submission",
            entity_id=submission.id,
            request_id=request_id.get(),
            details={"version_id": str(version_id)} if version_id else None,
        )
    )


def create_draft(session: Session, user_id: UUID, case_file_id: UUID) -> Submission:
    with write_transaction(session):
        # Serializar el cálculo del número y la comprobación del borrador.
        case_id = session.scalar(
            select(CaseFile.id)
            .where(CaseFile.id == case_file_id, CaseFile.applicant_id == user_id)
            .with_for_update()
        )
        if case_id is None:
            raise CaseFileNotFoundError()
        if (
            session.scalar(
                select(Submission.id).where(
                    Submission.case_file_id == case_id,
                    Submission.review_status == SubmissionStatus.DRAFT,
                )
            )
            is not None
        ):
            raise DraftExistsError()
        last = session.scalar(
            select(func.max(Submission.submission_number)).where(
                Submission.case_file_id == case_id
            )
        )
        draft = Submission(
            id=uuid4(), case_file_id=case_id, submission_number=(last or 0) + 1
        )
        session.add(draft)
        _audit(session, user_id, draft, "submission.created")
    session.refresh(draft)
    return draft


def list_submissions(
    session: Session, user_id: UUID, case_file_id: UUID, offset: int, limit: int
) -> list[Submission]:
    get_own_case_file(session, case_file_id, user_id)
    return list(
        session.scalars(
            select(Submission)
            .where(Submission.case_file_id == case_file_id)
            .order_by(Submission.submission_number.desc())
            .offset(offset)
            .limit(limit)
        )
    )


def get_submission(
    session: Session,
    user_id: UUID,
    submission_id: UUID,
    *,
    edit: bool = False,
    lock: bool = False,
) -> Submission:
    stmt = (
        select(Submission)
        .join(CaseFile, CaseFile.id == Submission.case_file_id)
        .where(Submission.id == submission_id, CaseFile.applicant_id == user_id)
    )
    if lock:
        stmt = stmt.with_for_update(of=Submission).execution_options(
            populate_existing=True
        )
    submission = session.scalar(stmt)
    if submission is None:
        raise SubmissionNotFoundError()
    if edit and submission.review_status != SubmissionStatus.DRAFT:
        raise SubmissionLockedError()
    return submission


def list_attachments(
    session: Session, user_id: UUID, submission_id: UUID, offset: int, limit: int
):
    submission = get_submission(session, user_id, submission_id)
    stmt = (
        select(
            SubmissionDocument.submission_id,
            SubmissionDocument.created_at,
            Document.title,
            Document.document_type,
            DocumentVersion,
        )
        .join(
            DocumentVersion,
            DocumentVersion.id == SubmissionDocument.document_version_id,
        )
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            SubmissionDocument.submission_id == submission.id,
            Document.case_file_id == submission.case_file_id,
        )
        .order_by(SubmissionDocument.created_at.desc(), DocumentVersion.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        dict(
            submission_id=sid,
            created_at=created,
            title=title,
            document_type=kind,
            version=version,
        )
        for sid, created, title, kind, version in session.execute(stmt)
    ]


def link_version(
    session: Session, user_id: UUID, submission_id: UUID, version_id: UUID
) -> SubmissionDocument:
    """El llamador controla la transacción, también durante una carga nueva."""
    draft = get_submission(session, user_id, submission_id, edit=True, lock=True)
    document_id = session.scalar(
        select(DocumentVersion.document_id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            DocumentVersion.id == version_id,
            Document.case_file_id == draft.case_file_id,
        )
        .with_for_update(read=True, of=Document)
    )
    if document_id is None:
        raise DocumentAccessError()
    existing = session.scalar(
        select(SubmissionDocument.document_version_id)
        .join(
            DocumentVersion,
            DocumentVersion.id == SubmissionDocument.document_version_id,
        )
        .where(
            SubmissionDocument.submission_id == draft.id,
            DocumentVersion.document_id == document_id,
        )
    )
    if existing is not None:
        raise DocumentAlreadyAttachedError()
    link = SubmissionDocument(submission_id=draft.id, document_version_id=version_id)
    session.add(link)
    draft.updated_at = func.now()
    _audit(session, user_id, draft, "submission.document_attached", version_id)
    return link


def attach_version(
    session: Session, user_id: UUID, submission_id: UUID, version_id: UUID
) -> SubmissionDocument:
    with write_transaction(session):
        link = link_version(session, user_id, submission_id, version_id)
    session.refresh(link)
    return link


def detach_version(
    session: Session, user_id: UUID, submission_id: UUID, version_id: UUID
) -> None:
    with write_transaction(session):
        draft = get_submission(session, user_id, submission_id, edit=True, lock=True)
        link = session.get(
            SubmissionDocument, (draft.id, version_id), with_for_update=True
        )
        if link is None:
            raise DocumentAccessError()
        if (
            session.scalar(
                select(SubmissionIssue.id)
                .where(
                    SubmissionIssue.submission_id == draft.id,
                    SubmissionIssue.document_version_id == version_id,
                )
                .limit(1)
            )
            is not None
        ):
            raise AttachmentReferencedError()

        linked_proposal = session.scalar(
            select(TicProposalDocument.proposal_version_id).where(
                TicProposalDocument.submission_id == submission_id,
                TicProposalDocument.document_version_id == version_id,
            )
        )

        if linked_proposal is not None:
            raise TicError(
                "document_in_use",
                "El documento está asociado a una propuesta.",
            )
        session.delete(link)
        draft.updated_at = func.now()
        _audit(session, user_id, draft, "submission.document_detached", version_id)
