from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.schemas.common import NonBlankText
from src.schemas.tic_expected_result import TicExpectedResultCreate
from src.schemas.tic_proposal_component import TicProposalComponentCreate
from src.schemas.tic_proposal_reference import TicProposalReferenceCreate
from src.schemas.tic_specific_objective import TicSpecificObjectiveCreate


class TicProposalVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    proposal_id: UUID
    case_file_id: UUID
    tic_call_id: UUID
    submission_id: UUID
    version_number: int
    stage: str
    title: str | None
    problem_statement: str | None
    application_context: str | None
    province: str | None
    canton: str | None
    parish: str | None
    domain_id: UUID | None
    general_objective: str | None
    work_description: str | None
    general_justification: str | None
    technical_justification: str | None
    research_justification: str | None
    innovation_justification: str | None
    submitted_at: datetime | None
    created_at: datetime


class TicProposalVersionCreate(BaseModel):
    """Borrador parcial. El servicio asigna autor, número, orden y fechas."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    submission_id: UUID
    stage: Literal["summary", "extended"]
    title: NonBlankText | None = None
    problem_statement: NonBlankText | None = None
    application_context: NonBlankText | None = None
    province: NonBlankText | None = None
    canton: NonBlankText | None = None
    parish: NonBlankText | None = None
    domain_id: UUID | None = None
    general_objective: NonBlankText | None = None
    specific_objectives: list[TicSpecificObjectiveCreate] = Field(default_factory=list)
    work_description: NonBlankText | None = None
    general_justification: NonBlankText | None = None
    technical_justification: NonBlankText | None = None
    research_justification: NonBlankText | None = None
    innovation_justification: NonBlankText | None = None
    components: list[TicProposalComponentCreate] = Field(default_factory=list)
    references: list[TicProposalReferenceCreate] = Field(default_factory=list)
    expected_results: list[TicExpectedResultCreate] = Field(default_factory=list)

    @field_validator("problem_statement")
    @classmethod
    def limit_words(cls, value: str | None) -> str | None:
        if value and len(value.split()) > 300:
            raise ValueError("La problemática admite hasta 300 palabras.")
        return value

    @model_validator(mode="after")
    def check_objectives(self):
        size = len(self.specific_objectives)
        if self.stage == "summary" and size > 5:
            raise ValueError("El resumen admite hasta cinco objetivos específicos.")
        for item in [*self.components, *self.expected_results]:
            if item.objective_position > size:
                raise ValueError("El objetivo asociado no existe en esta versión.")
        return self


class TicProposalSummarySubmit(TicProposalVersionCreate):
    """Validación del resumen TI antes de congelar la versión de la entrega."""

    stage: Literal["summary"]
    title: NonBlankText
    problem_statement: NonBlankText
    application_context: NonBlankText
    province: NonBlankText
    canton: NonBlankText
    parish: NonBlankText
    domain_id: UUID
    general_objective: NonBlankText
    specific_objectives: list[TicSpecificObjectiveCreate] = Field(
        min_length=3, max_length=5
    )

    @field_validator("specific_objectives")
    @classmethod
    def unique_objectives(cls, values):
        normalized = {" ".join(item.description.casefold().split()) for item in values}
        if len(normalized) != len(values):
            raise ValueError("Hay objetivos específicos repetidos.")
        return values
