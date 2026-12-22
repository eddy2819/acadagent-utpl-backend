"""Readiness must include both specialist paths and the supervisor."""

from datetime import UTC, datetime

import pytest

from src.ai.configuration.agent_mapping import PROFILE_ROLES
from src.config import get_settings
from src.enums import AIConfigurationCode, AIProcessType
from src.schemas.ai_admin import AIStatus
from src.schemas.ai_institutional import CatalogDiagnostics, RoleCheck
from src.services.ai.institutional_diagnostics import _summarize


@pytest.fixture
def ready(monkeypatch):
    settings = get_settings().model_copy(
        update={
            "ai_supervision_enabled": True,
            "ai_review_enabled": True,
            "ai_review_each_agent_output": True,
            "ai_final_review_enabled": True,
            "ai_max_correction_cycles": 3,
        }
    )
    monkeypatch.setattr(
        "src.services.ai.institutional_diagnostics.get_settings", lambda: settings
    )
    status = AIStatus(
        enabled=True,
        cloud_enabled=True,
        local_enabled=True,
        rag_enabled=False,
        workflow_version="1",
        configurations={},
        templates={},
        issues=[],
        policies={process.value: "cloud_allowed" for process in AIProcessType},
        profiles={
            f"{agent.value}/{node.value}": "valid"
            for agent, nodes in PROFILE_ROLES.items()
            for node in nodes
        },
    )
    return CatalogDiagnostics(
        checked_at=datetime.now(UTC),
        status=status,
        roles={
            code: RoleCheck(code=code, published=True, live="verified", version=1)
            for code in AIConfigurationCode
        },
        process_blockers={},
        history_issues=[],
        versions_checked=7,
        live_requested=True,
        catalog_consistent=True,
    )


def test_live_proof_required(ready):
    _summarize(ready)
    assert ready.ready_for_execution
    ready.live_requested = False
    _summarize(ready)
    assert not ready.ready_for_execution


@pytest.mark.parametrize(
    "role,affected",
    [
        (AIConfigurationCode.ORCHESTRATOR_REVIEW, set(AIProcessType)),
        (AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW, set(AIProcessType)),
        (AIConfigurationCode.HOMOLOGATION, {AIProcessType.COURSE_EQUIVALENCY}),
        (AIConfigurationCode.TIC_VALIDATION, {AIProcessType.PROPOSAL_VALIDATION}),
    ],
)
def test_failures_are_scoped_by_process(ready, role, affected):
    ready.roles[role].live = "error"
    _summarize(ready)
    assert not ready.ready_for_execution
    assert {key for key, issues in ready.process_blockers.items() if issues} == affected


def test_unpublished_role_is_not_ready(ready):
    ready.roles[AIConfigurationCode.ORCHESTRATOR].published = False
    _summarize(ready)
    assert not ready.ready_for_execution


def test_older_review_profile_blocks_both_processes(ready):
    ready.status.profiles["orchestrator/review_final_report"] = "older_configuration"
    _summarize(ready)
    assert all(ready.process_blockers.values())
    assert not ready.ready_for_execution
