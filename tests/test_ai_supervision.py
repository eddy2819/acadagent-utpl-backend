"""Offline contracts for institutional supervision."""

import pytest
from pydantic import ValidationError

from src.ai.configuration.agent_mapping import (
    SUPERVISION_CONTROL_NODES,
    expected_configuration_code,
)
from src.ai.configuration.runtime import get_ai_runtime
from src.ai.configuration.validators import REQUIRED_ROLE_CAPABILITIES
from src.ai.exceptions import AIConfigurationError
from src.config import get_settings
from src.enums import (
    AIAgent,
    AICapability,
    AIConfigurationCode,
    AINode,
    AIReviewDecision,
)
from src.schemas.ai_supervision import AIReviewResult


def test_catalog_is_complete():
    runtime = get_ai_runtime()
    assert set(REQUIRED_ROLE_CAPABILITIES) == set(AIConfigurationCode)
    for code in AIConfigurationCode:
        assert runtime.configuration(code).code == code
    assert runtime.governance().supervision == get_settings().supervision()


@pytest.mark.parametrize(
    "node,role",
    [
        (AINode.PLAN_EXECUTION, AIConfigurationCode.ORCHESTRATOR),
        (AINode.REVIEW_AGENT_OUTPUT, AIConfigurationCode.ORCHESTRATOR_REVIEW),
        (AINode.REVIEW_CORRECTION, AIConfigurationCode.ORCHESTRATOR_REVIEW),
        (AINode.REVIEW_FINAL_REPORT, AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW),
    ],
)
def test_orchestrator_role(node, role):
    assert expected_configuration_code(AIAgent.ORCHESTRATOR, node) == role
    required = REQUIRED_ROLE_CAPABILITIES[role]
    assert AICapability.STRUCTURED_OUTPUT in required
    assert (AICapability.TOOL_CALLING in required) == (
        role == AIConfigurationCode.ORCHESTRATOR
    )
    for agent in (AIAgent.COURSE_EQUIVALENCY, AIAgent.TIC_VALIDATION):
        with pytest.raises(AIConfigurationError):
            expected_configuration_code(agent, node)


def test_control_nodes_do_not_use_models():
    for node in SUPERVISION_CONTROL_NODES:
        with pytest.raises(AIConfigurationError):
            expected_configuration_code(AIAgent.ORCHESTRATOR, node)


@pytest.mark.parametrize(
    "override",
    [
        {"ai_allow_automatic_final_decision": True},
        {"ai_require_human_review": False},
        {"ai_supervision_enabled": False, "ai_review_enabled": True},
        {"ai_max_correction_cycles": -1},
        {"ai_max_correction_cycles": 11},
        {"ai_orchestrator_review_timeout_ms": 0},
        {"ai_orchestrator_final_review_max_output_tokens": 0},
        {"ai_escalate_on_review_failure": False, "ai_review_enabled": True},
    ],
)
def test_invalid_controls(override):
    settings = get_settings()
    with pytest.raises(ValidationError):
        type(settings).model_validate(settings.model_dump() | override)


def test_corrections_are_independent_of_transport_retries():
    settings = get_settings()
    updated = type(settings).model_validate(
        settings.model_dump() | {"ai_max_correction_cycles": 0}
    )
    assert updated.supervision().max_correction_cycles == 0
    assert updated.ai_max_retries == settings.ai_max_retries


def test_review_requires_reasons_and_blocks_unresolved_findings():
    with pytest.raises(ValidationError):
        AIReviewResult(decision=AIReviewDecision.REQUEST_CORRECTION, findings=())
    finding = {
        "criterion": "credits",
        "description": "Créditos sin justificar",
        "severity": "high",
    }
    with pytest.raises(ValidationError):
        AIReviewResult.model_validate({"decision": "validate", "findings": [finding]})
    result = AIReviewResult.model_validate(
        {"decision": "request_correction", "findings": [finding]}
    )
    assert result.decision == AIReviewDecision.REQUEST_CORRECTION
