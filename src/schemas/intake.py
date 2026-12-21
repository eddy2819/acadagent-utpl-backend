"""Contratos de selección e importación. El servidor decide identidad y estados."""

from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from src.schemas.academic_base import InputModel
from src.schemas.common import LongText, PositiveSmallInteger
from src.schemas.tic_proposal_version import TicProposalVersionCreate
from src.schemas.tic_workflow import ProfilePatch


class PlanQuery(InputModel):
    program_id: UUID
    delivery_mode_id: UUID | None = None
    admission_period_id: UUID | None = None
    call_id: UUID | None = None


class Choice(InputModel):
    result: Literal["none", "single", "multiple", "incomplete"]
    candidates: list[UUID]
    suggested_id: UUID | None = None


class Start(InputModel):
    study_plan_id: UUID
    tic_call_id: UUID | None = None
    submission_id: UUID | None = None
    academic_confirmed: StrictBool = False


class Draft(InputModel):
    case_file_id: UUID
    submission_id: UUID


class ProposalInput(InputModel):
    document_version_id: UUID
    # Se valida con el esquema existente antes de guardar.
    fields: dict = Field(repr=False)

    def as_version(self, sid: UUID) -> TicProposalVersionCreate:
        from pydantic import ValidationError

        from src.services.proposal_validation.common import invalid

        try:
            return TicProposalVersionCreate(
                submission_id=sid, stage="summary", **self.fields
            )
        except (ValidationError, TypeError):
            raise invalid(
                "Revisa los campos de la propuesta. No envíes etapa ni entrega."
            ) from None


class Confirmation(Start):
    tic_call_id: UUID
    proposals: list[ProposalInput] = Field(min_length=1, max_length=2)
    full_name: LongText | None = Field(default=None, repr=False)
    profile_patch: ProfilePatch | None = Field(default=None, repr=False)
    admission_period_id: UUID | None = None
    current_cycle: PositiveSmallInteger | None = None

    @model_validator(mode="after")
    def different_files(self):
        if len({p.document_version_id for p in self.proposals}) != len(self.proposals):
            raise ValueError("Cada propuesta requiere un PDF distinto.")
        return self
