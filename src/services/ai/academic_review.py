"""Bind academic supervision to completed calls, never to model-supplied identities."""

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.ai.configuration.academic_review import (
    NODE_CRITERIA,
    PROCESS_CRITERIA,
    REVIEW_NODES,
    REVIEW_VERSION,
    required_criteria,
)
from src.ai.configuration.agent_mapping import expected_configuration_code
from src.ai.exceptions import AIPolicyViolationError
from src.config import get_settings
from src.core.logging import request_id
from src.enums import AIAgent, AIAllowedField, AINode, AIProcessType, AIReviewStatus
from src.models.audit_event import AuditEvent
from src.models.execution import Execution
from src.models.execution_step import ExecutionStep
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.models.sent_context import SentContext
from src.models.tic_evaluation import TicEvaluation
from src.models.tic_evidence import TicEvidence
from src.models.verified_citation import VerifiedCitation
from src.schemas.ai_academic_review import AcademicOutput, ReviewOutcome, ReviewScope
from src.schemas.ai_execution import AIGenerationCommand
from src.schemas.ai_supervision import AIReviewResult
from src.services.ai.review_rules import check_claims, decide, fingerprint


def policy_hash() -> str:
    settings = get_settings()
    return fingerprint(
        {
            "version": REVIEW_VERSION,
            "node_criteria": {
                key.value: sorted(values) for key, values in NODE_CRITERIA.items()
            },
            "process_criteria": {
                key.value: sorted(values) for key, values in PROCESS_CRITERIA.items()
            },
            "controls": settings.supervision().model_dump(),
            "limits": settings.execution_limits().model_dump(),
            "require_evidence": settings.ai_require_evidence,
            "require_human_review": settings.ai_require_human_review,
        }
    )


def verified_references(
    db: Session, execution: Execution, target_id: UUID, output: AcademicOutput
) -> set[tuple[str, str]]:
    if execution.process_type == AIProcessType.PROPOSAL_VALIDATION:
        # Institutional TIC evidence must match the claim, fragment, execution and rubric.
        rows = db.execute(
            select(VerifiedCitation.claim_key, SentContext.citation_alias)
            .select_from(SentContext)
            .join(VerifiedCitation, VerifiedCitation.sent_context_id == SentContext.id)
            .join(TicEvidence, TicEvidence.id == VerifiedCitation.evidence_id)
            .join(TicEvaluation, TicEvaluation.id == TicEvidence.evaluation_id)
            .where(
                SentContext.model_call_id == target_id,
                VerifiedCitation.fragment_id == SentContext.fragment_id,
                TicEvidence.fragment_id == SentContext.fragment_id,
                TicEvaluation.execution_id == execution.id,
                TicEvaluation.rubric_version_id == execution.rubric_version_id,
            )
        )
        return {(key, alias) for key, alias in rows}

    # For equivalency the schema only records sent fragments. This proves
    # provenance, not entailment; semantic support is judged by the reviewer.
    aliases = set(
        db.scalars(
            select(SentContext.citation_alias).where(
                SentContext.model_call_id == target_id
            )
        )
    )
    return {
        (claim.criterion, ref)
        for claim in output.claims
        for ref in claim.evidence_refs
        if ref in aliases
    }


def _cycle(
    db: Session, execution_id: UUID, key: str, target: ModelCall, node: AINode
) -> int:
    # The caller holds the execution row lock until the review is registered.
    latest = db.scalar(
        select(ModelCall)
        .join(RoutingDecision, RoutingDecision.id == ModelCall.routing_decision_id)
        .where(
            RoutingDecision.execution_id == execution_id,
            ModelCall.parameters["review_scope"]["scope_key"].astext == key,
        )
        .order_by(ModelCall.parameters["review_scope"]["cycle"].as_integer().desc())
        .limit(1)
    )
    if latest is None:
        if node == AINode.REVIEW_CORRECTION:
            raise AIPolicyViolationError("No existe una corrección solicitada.")
        return 0

    params = latest.parameters or {}
    outcome = params.get("review_outcome", {})
    if (
        outcome.get("status")
        not in (
            AIReviewStatus.CORRECTION_REQUIRED,
            AIReviewStatus.INSUFFICIENT_EVIDENCE,
        )
        or node != AINode.REVIEW_CORRECTION
        or target.created_at <= latest.created_at
        or params["review_scope"]["target_call_id"] == str(target.id)
        or params["review_scope"]["policy_hash"] != policy_hash()
    ):
        raise AIPolicyViolationError(
            "Revisión cerrada, pendiente o incompatible con la corrección."
        )
    return outcome["cycle"]


def prepare_review(
    db: Session, execution: Execution, node: AINode, command: AIGenerationCommand
) -> ReviewScope | None:
    if node not in REVIEW_NODES:
        if command.review_target_call_id is not None:
            raise AIPolicyViolationError(
                "El nodo no admite un resultado para revisión."
            )
        return None
    target_id = command.review_target_call_id
    raw = command.payload.get(AIAllowedField.EVALUATION_RESULTS)
    if target_id is None or not isinstance(raw, dict):
        raise AIPolicyViolationError("La revisión requiere un resultado identificable.")
    pair = db.execute(
        select(ModelCall, ExecutionStep)
        .join(RoutingDecision, RoutingDecision.id == ModelCall.routing_decision_id)
        .join(ExecutionStep, ExecutionStep.id == RoutingDecision.step_id)
        .where(
            ModelCall.id == target_id,
            ModelCall.status == "succeeded",
            ModelCall.output_valid.is_(True),
            RoutingDecision.execution_id == execution.id,
            ExecutionStep.execution_id == execution.id,
            ExecutionStep.agent == execution.process_type,
        )
    ).one_or_none()
    if pair is None or (pair[0].parameters or {}).get("output_sha256") != fingerprint(
        raw
    ):
        raise AIPolicyViolationError("Resultado ajeno, alterado o sin validar.")
    target, step = pair
    target_node = AINode(step.node)
    expected_configuration_code(AIAgent(step.agent), target_node)
    final = target_node == AINode.GENERATE_REPORT
    if node != AINode.REVIEW_CORRECTION and final != (
        node == AINode.REVIEW_FINAL_REPORT
    ):
        raise AIPolicyViolationError("La etapa no corresponde al resultado revisado.")
    key = fingerprint([str(execution.id), step.agent, step.node, step.node_instance])
    cycle = _cycle(db, execution.id, key, target, node)
    settings = get_settings()
    policy = settings.supervision()
    required = required_criteria(AIProcessType(execution.process_type), target_node)
    missing = required if policy.check_completeness else frozenset()
    try:
        output = AcademicOutput.model_validate({"claims": raw.get("claims")})
    except ValidationError:
        issues = ("invalid_claims",)
        refs = set()
    else:
        missing = missing.difference(claim.criterion for claim in output.claims)
        refs = verified_references(db, execution, target_id, output)
        issues = check_claims(
            output,
            required=required,
            references=refs,
            policy=policy,
            require_evidence=settings.ai_require_evidence,
        )
    return ReviewScope(
        target_call_id=target_id,
        target_node=target_node,
        scope_key=key,
        cycle=cycle,
        final=final,
        missing_criteria=tuple(sorted(missing)),
        issues=issues,
        evidence_count=len(refs),
        policy_hash=policy_hash(),
        rule_version_id=execution.rule_version_id,
        rubric_version_id=execution.rubric_version_id,
    )


def pause_for_human(db: Session, execution_id: UUID) -> None:
    db.execute(
        update(Execution)
        .where(
            Execution.id == execution_id, Execution.status.in_(("pending", "running"))
        )
        .values(status="waiting")
    )


def record_review(
    db: Session, call: ModelCall, execution_id: UUID, result: AIReviewResult | None
) -> ReviewOutcome | None:
    params = call.parameters or {}
    if "review_scope" not in params:
        return None
    scope = ReviewScope.model_validate(params["review_scope"])
    outcome = decide(
        scope,
        result,
        max_cycles=get_settings().ai_max_correction_cycles,
        failure="governance_changed" if scope.policy_hash != policy_hash() else None,
    )
    if outcome.requires_human:
        pause_for_human(db, execution_id)
    data = outcome.model_dump(mode="json")
    call.parameters = {**params, "review_outcome": data}
    db.add(
        AuditEvent(
            action="ai.review." + outcome.status.value,
            entity_type="executions",
            entity_id=execution_id,
            request_id=request_id.get(),
            details={
                "model_call_id": str(call.id),
                "review_version": REVIEW_VERSION,
                "workflow_version": params["workflow_version"],
                "scope": params["review_scope"],
                "outcome": data,
                "finding_count": len(result.findings) if result else 0,
            },
        )
    )
    return outcome
