"""Institutional rules for supervision and academic review."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.enums import AIReviewDecision, AIReviewSeverity

CorrectionLimit = Annotated[int, Field(ge=0, le=10)]


class ExecutionLimits(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_calls: int = Field(ge=1, le=10000)
    max_output_tokens: int = Field(ge=1)
    max_model_time_ms: int = Field(ge=1000)


class AISupervisionConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool
    review_enabled: bool
    review_each_agent_output: bool
    final_review_enabled: bool
    max_correction_cycles: CorrectionLimit
    verify_citations: bool
    check_consistency: bool
    check_completeness: bool
    require_traceable_evidence: bool
    escalate_on_review_failure: bool
    allow_automatic_final_decision: Literal[False] = False

    @model_validator(mode="after")
    def validate_controls(self) -> Self:
        if self.review_enabled and not self.enabled:
            raise ValueError("La revisión requiere supervisión activa.")
        if self.review_enabled != (
            self.review_each_agent_output or self.final_review_enabled
        ):
            raise ValueError(
                "Las etapas de revisión deben coincidir con AI_REVIEW_ENABLED."
            )
        if self.max_correction_cycles and not self.review_enabled:
            raise ValueError("Los ciclos de corrección requieren revisión activa.")
        if self.review_enabled and not self.escalate_on_review_failure:
            raise ValueError("Una revisión fallida requiere escalamiento humano.")
        return self


class AIReviewFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    criterion: str = Field(min_length=1, max_length=120)
    severity: AIReviewSeverity
    description: str = Field(min_length=1, max_length=2000, repr=False)
    evidence_refs: tuple[Annotated[str, Field(min_length=1, max_length=200)], ...] = ()


class AIReviewResult(BaseModel):
    """Technical recommendation only. The academic decision belongs to a human."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decision: AIReviewDecision
    findings: tuple[AIReviewFinding, ...]

    @model_validator(mode="after")
    def validate_findings(self) -> Self:
        if self.decision == AIReviewDecision.VALIDATE:
            if any(item.severity != AIReviewSeverity.INFO for item in self.findings):
                raise ValueError("Quedan observaciones sin resolver.")
        elif not self.findings:
            raise ValueError("La decisión requiere observaciones fundamentadas.")
        return self
