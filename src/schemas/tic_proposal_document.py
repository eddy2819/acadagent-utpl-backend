from datetime import datetime
from uuid import UUID

from src.enums import ProposalDocumentRole
from src.schemas.academic_base import InputModel, ReadModel


class TicProposalDocumentCreate(InputModel):
    document_version_id: UUID
    document_role: ProposalDocumentRole


class TicProposalDocumentRead(ReadModel):
    proposal_version_id: UUID
    submission_id: UUID
    document_version_id: UUID
    document_role: ProposalDocumentRole
    created_at: datetime
