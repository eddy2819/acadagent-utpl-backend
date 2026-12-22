"""Verification of institutional syllabus documents and evidence."""

from collections import defaultdict
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.exceptions import AIOutputValidationError
from src.config import get_settings
from src.core.exceptions import DocumentIntegrityError
from src.integrations.minio_client import get_pdf
from src.models.document import Document
from src.models.document_version import DocumentVersion
from src.schemas.curriculum_syllabus import (
    InstitutionalSyllabusCreate,
)
from src.schemas.syllabus_extraction import (
    AcademicFact,
    PageFragment,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.documents.fragments import normalize_page
from src.services.documents.syllabus_extraction import (
    verified_facts,
)
from src.services.proposal_validation.common import (
    invalid,
)
from src.tools.extract_pdf import extract_pdf


class InstitutionalSyllabusService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

        self.sources = AcademicSourceService(db)

        self.settings = get_settings()

    def verify(
        self,
        data: InstitutionalSyllabusCreate,
    ) -> list[AcademicFact]:
        source = self.sources.require_valid(
            data.academic_source_id
        )

        if (
            source.document_version_id
            != data.document_version_id
        ):
            raise invalid(
                "La fuente académica no corresponde "
                "a la versión documental seleccionada."
            )

        statement = (
            select(DocumentVersion)
            .join(
                Document,
                Document.id
                == DocumentVersion.document_id,
            )
            .where(
                DocumentVersion.id
                == data.document_version_id,

                Document.case_file_id.is_(None),
            )
        )

        version = self.db.scalar(
            statement
        )

        if version is None:
            raise invalid(
                "Se requiere un documento institucional."
            )

        if version.mime_type != "application/pdf":
            raise invalid(
                "El sílabo debe ser un documento PDF."
            )

        if (
            version.size_bytes
            > self.settings.max_pdf_upload_bytes
        ):
            raise invalid(
                "El documento excede el tamaño permitido."
            )

        if version.sha256 != data.document_sha256:
            raise DocumentIntegrityError()

        content = get_pdf(
            bucket=version.bucket,
            object_key=version.object_key,
            expected_size=version.size_bytes,
        )

        if sha256(content).hexdigest() != version.sha256:
            raise DocumentIntegrityError()

        _, pages = extract_pdf(
            content,
            self.settings.max_pdf_pages,
        )

        page_texts = {
            page.number: normalize_page(page.text)
            for page in pages
        }

        grouped = defaultdict(list)

        for fact in data.facts:
            grouped[fact.page].append(
                fact
            )

        verified = []

        for page_number, facts in grouped.items():
            text = page_texts.get(
                page_number
            )

            if not text:
                raise invalid(
                    "La evidencia hace referencia a una "
                    "página inexistente o sin texto."
                )

            fragment = PageFragment(
                page=page_number,
                text=text,
            )

            for start in range(0, len(facts), 64):
                batch = facts[start:start + 64]

                try:
                    result = verified_facts(
                        fragment,
                        {
                            "facts": [
                                fact.model_dump()
                                for fact in batch
                            ]
                        },
                    )

                except AIOutputValidationError:
                    raise invalid(
                        "Una evidencia del sílabo no coincide "
                        "con el documento institucional."
                    ) from None

                verified.extend(result)

        return verified
