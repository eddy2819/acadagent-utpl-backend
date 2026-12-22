from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.academic_review import required_criteria
from src.ai.configuration.agent_mapping import HOMOLOGATION_NODES, TIC_VALIDATION_NODES
from src.ai.exceptions import AIExecutionBudgetError, AIPolicyViolationError
from src.db.session import get_engine
from src.enums import AINode, AIProcessType, AIReviewStatus
from src.models.audit_event import AuditEvent
from src.models.execution import Execution
from src.models.execution_step import ExecutionStep
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.models.sent_context import SentContext
from src.schemas.ai_academic_review import ReviewScope
from src.schemas.ai_execution import AIGenerationCommand
from src.schemas.ai_supervision import AIReviewResult, ExecutionLimits
from src.services.ai.academic_review import policy_hash, prepare_review, record_review
from src.services.ai.execution_budget import check_reservation
from src.services.ai.review_rules import decide, fingerprint


def recommendation(decision="validate", severity="high"):
    return AIReviewResult.model_validate(
        {
            "decision": decision,
            "findings": []
            if decision == "validate"
            else [
                {
                    "criterion": "credits",
                    "description": "private observation",
                    "severity": severity,
                }
            ],
        }
    )


def scope(**overrides):
    return ReviewScope.model_validate(
        dict(
            target_call_id=uuid4(),
            target_node="compare_syllabi",
            scope_key="scope",
            cycle=0,
            final=False,
            issues=(),
            evidence_count=1,
            policy_hash=policy_hash(),
            rule_version_id=uuid4(),
            rubric_version_id=None,
        )
        | overrides
    )


@pytest.mark.parametrize(
    "process,nodes",
    [
        (AIProcessType.COURSE_EQUIVALENCY, HOMOLOGATION_NODES),
        (AIProcessType.PROPOSAL_VALIDATION, TIC_VALIDATION_NODES),
    ],
)
def test_criteria_cover_every_specialist_node(process, nodes):
    for node in nodes:
        assert required_criteria(process, node)


@pytest.mark.parametrize(
    "result",
    [
        None,
        recommendation("request_correction", "critical"),
        recommendation("escalate_to_human"),
    ],
)
def test_failures_escalate(result):
    outcome = decide(scope(), result, max_cycles=3)
    assert outcome.requires_human and not outcome.automatic_approval


def test_final_report_never_approves_automatically():
    assert (
        decide(scope(), recommendation(), max_cycles=3).status
        == AIReviewStatus.VALIDATED
    )
    assert decide(
        scope(final=True, target_node=AINode.GENERATE_REPORT),
        recommendation(),
        max_cycles=3,
    ).requires_human


@pytest.mark.parametrize("limit", [0, 1, 3])
def test_correction_limit(limit):
    outcome = decide(
        scope(cycle=limit), recommendation("request_correction"), max_cycles=limit
    )
    assert outcome.requires_human and outcome.cycle == limit
    assert "correction_limit" in outcome.reasons


@pytest.mark.parametrize(
    "overrides",
    [{"max_calls": 1}, {"max_output_tokens": 19}, {"max_model_time_ms": 1999}],
)
def test_budget_includes_pending_calls(overrides):
    request = SimpleNamespace(max_output_tokens=10, timeout_ms=1000)
    limits = ExecutionLimits(max_calls=2, max_output_tokens=20, max_model_time_ms=2000)
    rows = [(vars(request), None, None)]
    check_reservation(rows, request, limits)
    with pytest.raises(AIExecutionBudgetError):
        check_reservation(rows, request, limits.model_copy(update=overrides))
    check_reservation(
        [(vars(request), 1, 10)],
        request,
        limits.model_copy(update={"max_output_tokens": 11}),
    )


@pytest.fixture
def session():
    with get_engine().connect() as conn:
        transaction = conn.begin()
        try:
            for table in (
                "executions",
                "execution_steps",
                "routing_decisions",
                "model_calls",
                "sent_contexts",
                "audit_events",
                "verified_citations",
                "tic_evidence",
                "tic_evaluations",
            ):
                conn.exec_driver_sql(
                    f"CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING ALL) ON COMMIT DROP"
                )
            conn.exec_driver_sql("SET LOCAL search_path=pg_temp,pg_catalog")
            assert (
                conn.exec_driver_sql("SELECT current_schema()")
                .scalar_one()
                .startswith("pg_temp_")
            )
            with Session(conn, join_transaction_mode="create_savepoint") as db:
                yield db
        finally:
            transaction.rollback()


def add_call(db, execution, node, params, seq, agent):
    step = ExecutionStep(
        id=uuid4(),
        execution_id=execution.id,
        node=node.value,
        node_instance=node.value,
        agent=agent,
        attempt=seq,
        status="running",
    )
    routing = RoutingDecision(
        id=uuid4(),
        execution_id=execution.id,
        step_id=step.id,
        agent_profile_id=uuid4(),
        policy_id=uuid4(),
        attempt=1,
        destination="cloud",
        decision="allow",
        reason_code="authorized",
        anonymized=True,
        node=step.node,
    )
    call = ModelCall(
        id=uuid4(),
        routing_decision_id=routing.id,
        decision="allow",
        status="succeeded",
        parameters={"workflow_version": "1.0.0", **params},
        output_valid=True,
        created_at=datetime.now(UTC) + timedelta(seconds=seq),
    )
    db.add_all([step, routing, call])
    db.flush()
    return call


def test_persistent_cycle_integrity_and_pause(session):
    db = session
    execution = Execution(
        id=uuid4(),
        submission_id=uuid4(),
        rule_version_id=uuid4(),
        thread_id="local",
        idempotency_key="local",
        status="running",
        workflow_version="1.0.0",
        stage="summary",
        process_type="course_equivalency",
    )
    db.add(execution)
    db.flush()
    data = {
        "claims": [
            {
                "criterion": "competencies",
                "value": "private result",
                "evidence_refs": ["A"],
            }
        ]
    }
    params = {"output_sha256": fingerprint(data)}
    target = add_call(
        db, execution, AINode.COMPARE_COMPETENCIES, params, 1, execution.process_type
    )
    cmd = AIGenerationCommand(
        step_id=uuid4(),
        review_target_call_id=target.id,
        payload={"evaluation_results": data},
    )
    with pytest.raises(AIPolicyViolationError):
        prepare_review(
            db,
            execution,
            AINode.REVIEW_AGENT_OUTPUT,
            cmd.model_copy(update={"payload": {"evaluation_results": {"claims": []}}}),
        )
    scope1 = prepare_review(db, execution, AINode.REVIEW_AGENT_OUTPUT, cmd)
    assert scope1.issues == ("unverified_citation",)
    review = add_call(
        db,
        execution,
        AINode.REVIEW_AGENT_OUTPUT,
        {"review_scope": scope1.model_dump(mode="json")},
        2,
        "orchestrator",
    )
    result = record_review(db, review, execution.id, recommendation())
    assert result.status == AIReviewStatus.INSUFFICIENT_EVIDENCE
    db.flush()
    with pytest.raises(AIPolicyViolationError):
        prepare_review(db, execution, AINode.REVIEW_CORRECTION, cmd)
    corrected = add_call(
        db, execution, AINode.COMPARE_COMPETENCIES, params, 3, execution.process_type
    )
    db.add(
        SentContext(
            model_call_id=corrected.id,
            search_result_id=uuid4(),
            citation_alias="A",
            position=1,
            transformation_version="1",
            content_hmac="a" * 64,
            fragment_id=uuid4(),
        )
    )
    db.flush()
    scope2 = prepare_review(
        db,
        execution,
        AINode.REVIEW_CORRECTION,
        cmd.model_copy(update={"review_target_call_id": corrected.id}),
    )
    assert scope2.cycle == 1 and not scope2.issues
    correction = add_call(
        db,
        execution,
        AINode.REVIEW_CORRECTION,
        {"review_scope": scope2.model_dump(mode="json")},
        4,
        "orchestrator",
    )
    outcome = record_review(
        db, correction, execution.id, recommendation("request_correction", "critical")
    )
    db.flush()
    assert outcome.requires_human and execution.status == "waiting"
    details = list(db.scalars(select(AuditEvent.details)))
    assert len(details) == 2
    assert "private" not in str(details)


def test_conflicts_and_missing_evidence():
    from src.config import get_settings
    from src.schemas.ai_academic_review import AcademicOutput
    from src.services.ai.review_rules import check_claims

    output = AcademicOutput.model_validate(
        {
            "claims": [
                {"criterion": "workload", "value": 120, "evidence_refs": ["A"]},
                {"criterion": "workload", "value": 135, "evidence_refs": []},
            ]
        }
    )
    issues = check_claims(
        output,
        required=frozenset({"contents", "workload"}),
        references={("contents", "A")},
        policy=get_settings().supervision(),
        require_evidence=True,
    )
    assert set(issues) == {
        "incomplete_criteria",
        "contradictory_claims",
        "unverified_citation",
        "missing_evidence",
    }
    outcome = decide(scope(issues=issues), recommendation(), max_cycles=3)
    assert outcome.cycle == 1 and not outcome.requires_human


def test_tic_citation_requires_same_execution_rubric_claim_and_call(session):
    from src.models.tic_evaluation import TicEvaluation
    from src.models.tic_evidence import TicEvidence
    from src.models.verified_citation import VerifiedCitation
    from src.schemas.ai_academic_review import AcademicOutput
    from src.services.ai.academic_review import verified_references

    db = session
    execution = Execution(
        id=uuid4(), process_type="proposal_validation", rubric_version_id=uuid4()
    )
    target = uuid4()
    fragment = uuid4()
    ctx = SentContext(
        id=uuid4(),
        model_call_id=target,
        search_result_id=uuid4(),
        citation_alias="S1",
        position=1,
        transformation_version="1",
        content_hmac="b" * 64,
        fragment_id=fragment,
    )
    evaluation = TicEvaluation(
        id=uuid4(),
        execution_id=execution.id,
        proposal_version_id=uuid4(),
        rubric_version_id=execution.rubric_version_id,
        affinity_source="no_data",
        completeness="pending",
    )
    evidence = TicEvidence(
        id=uuid4(), evaluation_id=evaluation.id, fragment_id=fragment, purpose="test"
    )
    citation = VerifiedCitation(
        sent_context_id=ctx.id,
        fragment_id=fragment,
        evidence_id=evidence.id,
        claim_key="methodology",
    )
    db.add_all([ctx, evaluation, evidence, citation])
    db.flush()
    output = AcademicOutput.model_validate(
        {
            "claims": [
                {"criterion": "methodology", "value": "a", "evidence_refs": ["S1"]}
            ]
        }
    )
    assert verified_references(db, execution, target, output) == {("methodology", "S1")}
    assert not verified_references(db, execution, uuid4(), output)
    execution.rubric_version_id = uuid4()
    assert not verified_references(db, execution, target, output)
    execution.rubric_version_id = evaluation.rubric_version_id
    execution.id = uuid4()
    assert not verified_references(db, execution, target, output)
