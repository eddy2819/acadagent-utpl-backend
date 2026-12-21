from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from src.schemas.submission import SubmissionRead
from src.schemas.tic_academic_profile import AcademicAnswersV1, TicAcademicProfileRead
from src.schemas.tic_expected_result import TicExpectedResultRead
from src.schemas.tic_profile_domain import TicProfileDomainCreate, TicProfileDomainRead
from src.schemas.tic_proposal_component import TicProposalComponentRead
from src.schemas.tic_proposal_reference import TicProposalReferenceRead
from src.schemas.tic_proposal_version import TicProposalVersionRead
from src.schemas.tic_restricted_answer import TicRestrictedAnswerCreate
from src.schemas.tic_specific_objective import TicSpecificObjectiveRead


class ProfilePatch(BaseModel):
    """Los objetos se fusionan por campo. Una lista de dominios sustituye a la anterior."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    academic_answers: AcademicAnswersV1 | None = None
    domains: list[TicProfileDomainCreate] | None = None
    restricted_answers: TicRestrictedAnswerCreate | None = Field(
        default=None, repr=False
    )

    @model_validator(mode="after")
    def nonempty(self):
        if (
            self.academic_answers is None
            and self.domains is None
            and self.restricted_answers is None
        ):
            raise ValueError("Faltan cambios.")
        return self


class ProfileDetail(TicAcademicProfileRead):
    domains: list[TicProfileDomainRead]
    has_restricted_answers: bool


class ProposalVersionDetail(TicProposalVersionRead):
    specific_objectives: list[TicSpecificObjectiveRead]
    components: list[TicProposalComponentRead]
    expected_results: list[TicExpectedResultRead]
    references: list[TicProposalReferenceRead]


class SubmitDelivery(BaseModel):
    """Presentación de propuestas y contexto académico."""

    model_config = ConfigDict(
        extra="forbid"
    )

    profile_id: UUID | None = None

    academic_confirmed: StrictBool = False

    itinerary: int | None = Field(
        default=None,
        ge=1,
    )

class DeliveryDetail(BaseModel):
    submission: SubmissionRead
    tic_call_id: UUID
    stage: str
    profile_id: UUID | None
    profile_missing: bool
    versions: list[TicProposalVersionRead]
    academic_snapshot: dict | None = None
    academic_confirmed_at: datetime | None = None
