"""Contratos de entrada del resumen TIC y políticas de ejecución."""
from uuid import uuid4
import pytest
from pydantic import ValidationError
from src.schemas.tic_proposal_version import TicProposalSummarySubmit, TicProposalVersionCreate
from src.schemas.routing_decision import RoutingDecisionRecord
from src.schemas.ai_configuration import AIConfigurationRecord
from src.schemas.tic_resolution import TicResolutionRecord

@pytest.fixture
def summary():
    return dict(
        submission_id=uuid4(),stage="summary",
        title="Estudio de accesibilidad",
        application_context="Campus universitario",
        province="Loja",canton="Loja",parish="El Valle",
        problem_statement="texto "*300,domain_id=uuid4(),
        general_objective="Evaluar la accesibilidad.",
        specific_objectives=[{"description":s} for s in ["Medir", "Comparar", "Validar"]],
    )

@pytest.mark.parametrize("count",[3,4,5])
def test_valid_submission(summary,count):
    summary["specific_objectives"]=[{"description":f"Objetivo {i}"} for i in range(count)]
    result=TicProposalSummarySubmit(**summary)
    assert len(result.specific_objectives)==count

def test_draft_without_content():
    draft=TicProposalVersionCreate(submission_id=uuid4(),stage="summary")
    assert draft.problem_statement is None
    with pytest.raises(ValidationError):
        TicProposalSummarySubmit.model_validate(draft.model_dump())

@pytest.mark.parametrize("update",[
    {"problem_statement":"texto "*301},
    {"specific_objectives":[{"description":"A"},{"description":"B"}]},
    {"specific_objectives":[{"description":str(n)} for n in range(6)]},
    {"specific_objectives":[{"description":s} for s in ["Medir"," medir ","Comparar"]]},
    {"components":[{"description":"Prueba","objective_position":4}]},
    {"student_id":uuid4()},
    {"submitted_at":"2026-01-01T00:00:00Z"},
    {"parish":" "},
    {"domain_id":None},
])
def test_reject_invalid_summary(summary, update):
    with pytest.raises(ValidationError):
        TicProposalSummarySubmit.model_validate(summary | update)

def test_cloud_requires_anonymization():
    data=dict(step_id=uuid4(),agent_profile_id=uuid4(),policy_id=uuid4(),attempt=1,
        destination="cloud",decision="block",reason_code="privacy",anonymized=False,
        execution_id=uuid4(),node="evaluation")
    assert RoutingDecisionRecord(**data).decision=="block"
    with pytest.raises(ValidationError):
        RoutingDecisionRecord(**(data|{"decision":"allow"}))

def test_no_credentials_in_ai_configuration():
    with pytest.raises(ValidationError):
        AIConfigurationRecord(code="test",version=1,mode="local",provider="test",
        model="sample",model_version="1",parameters={"headers":{"authorization":"dummy"}},
        timeout_ms=1,max_retries=0)

def test_automatic_rejection_is_internal():
    data=dict(evaluation_id=uuid4(),scope="internal",origin="automatic",
        objective_rule_id=uuid4(),result="rejected",reason="Prueba",verification={"ok":True})
    assert TicResolutionRecord(**data).scope=="internal"
    with pytest.raises(ValidationError):
        TicResolutionRecord(**(data|{"scope":"final"}))
