"""Offline role selection for both academic processes."""

from unittest.mock import Mock

import pytest

from src.ai.configuration.agent_mapping import (
    AGENT_NODES,
    CONTEXT_NODES,
    SUPERVISION_CONTROL_NODES,
    expected_configuration_code,
)
from src.ai.configuration.defaults import AIDefaultConfigurationFactory
from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.configuration.runtime import get_ai_runtime
from src.ai.configuration.validators import (
    REQUIRED_ROLE_CAPABILITIES,
    AIConfigurationValidator,
)
from src.ai.exceptions import AIConfigurationError
from src.config import get_settings
from src.enums import AIAgent, AIExecutionMode, AINode, AIProvider
from src.enums import AIConfigurationCode as Code


def test_all_nodes_have_a_single_execution_path():
    generative = frozenset().union(*AGENT_NODES.values())
    control = CONTEXT_NODES | SUPERVISION_CONTROL_NODES
    assert not generative & control
    assert AINode.GENERATE_EMBEDDINGS not in generative | control
    assert generative | control | {AINode.GENERATE_EMBEDDINGS} == set(AINode)
    runtime = get_ai_runtime()
    for node in control:
        assert runtime.default_for_node(AIAgent.ORCHESTRATOR, node) is None
    with pytest.raises(AIConfigurationError):
        expected_configuration_code(AIAgent.ORCHESTRATOR, AINode.GENERATE_EMBEDDINGS)


@pytest.mark.parametrize("node", [AINode.CONSOLIDATE_RESULTS, AINode.GENERATE_REPORT])
def test_specialists_keep_distinct_roles_for_shared_nodes(node):
    runtime = get_ai_runtime()
    assert (
        runtime.default_for_node(AIAgent.COURSE_EQUIVALENCY, node).code
        == Code.HOMOLOGATION
    )
    assert (
        runtime.default_for_node(AIAgent.TIC_VALIDATION, node).code
        == Code.TIC_VALIDATION
    )
    with pytest.raises(AIConfigurationError):
        runtime.default_for_node(AIAgent.ORCHESTRATOR, node)


def test_independent_role_parameters_and_local_models():
    overrides = {}
    prefixes = {
        Code.ORCHESTRATOR: "ai_orchestrator",
        Code.ORCHESTRATOR_REVIEW: "ai_orchestrator_review",
        Code.ORCHESTRATOR_FINAL_REVIEW: "ai_orchestrator_final_review",
        Code.HOMOLOGATION: "ai_homologation",
        Code.TIC_VALIDATION: "ai_tic",
        Code.DOCUMENT_EXTRACTION: "ai_document",
    }
    for i, prefix in enumerate(prefixes.values(), 1):
        overrides[f"{prefix}_timeout_ms"] = 1000 * i
        overrides[f"{prefix}_max_output_tokens"] = 100 * i
    settings = get_settings().model_copy(
        update=overrides | {"ai_embedding_batch_size": 3}
    )
    factory = AIDefaultConfigurationFactory(settings, AIProviderRegistry(settings))
    catalog = factory.build_all()
    for code, prefix in prefixes.items():
        config = catalog[code]
        assert config.timeout_ms == overrides[f"{prefix}_timeout_ms"]
        assert (
            config.generation.max_output_tokens
            == overrides[f"{prefix}_max_output_tokens"]
        )
        assert config.generation.structured_output
        if code != Code.DOCUMENT_EXTRACTION:
            assert config.provider == AIProvider.GOOGLE
            assert config.model == getattr(settings, f"{prefix}_model")
    assert catalog[Code.DOCUMENT_EXTRACTION].model == settings.ollama_chat_model
    assert catalog[Code.EMBEDDINGS].model == settings.ollama_embedding_model
    assert catalog[Code.EMBEDDINGS].embedding.batch_size == 3
    for code in (Code.DOCUMENT_EXTRACTION, Code.EMBEDDINGS):
        assert catalog[code].mode == AIExecutionMode.LOCAL
        assert catalog[code].provider == AIProvider.OLLAMA


@pytest.mark.parametrize(
    "role",
    [
        Code.HOMOLOGATION,
        Code.TIC_VALIDATION,
        Code.ORCHESTRATOR_REVIEW,
        Code.ORCHESTRATOR_FINAL_REVIEW,
    ],
)
def test_local_chat_cannot_replace_academic_role(role):
    config = get_ai_runtime().configuration(Code.DOCUMENT_EXTRACTION)
    wrong = config.model_copy(
        update={"code": role, "required_capabilities": REQUIRED_ROLE_CAPABILITIES[role]}
    )
    with pytest.raises(AIConfigurationError):
        AIConfigurationValidator(AIProviderRegistry(get_settings())).validate(wrong)


@pytest.mark.parametrize(
    "node,flag,value",
    [
        (AINode.REVIEW_FINAL_REPORT, "ai_final_review_enabled", False),
        (AINode.REVIEW_AGENT_OUTPUT, "ai_review_each_agent_output", False),
        (AINode.CHECK_CONSISTENCY, "ai_check_consistency", False),
        (AINode.REVIEW_CORRECTION, "ai_max_correction_cycles", 0),
    ],
)
def test_inactive_stages_never_use_planner(monkeypatch, node, flag, value):
    settings = get_settings().model_copy(
        update={
            flag: value,
            "ai_review_enabled": True,
            "ai_supervision_enabled": True,
            **(
                {"ai_review_each_agent_output": True}
                if flag != "ai_review_each_agent_output"
                else {"ai_final_review_enabled": True}
            ),
        }
    )
    monkeypatch.setattr("src.ai.configuration.resolver.get_settings", lambda: settings)
    resolver = AIConfigurationResolver(Mock())
    resolve = Mock()
    monkeypatch.setattr(resolver, "resolve_configuration", resolve)
    with pytest.raises(AIConfigurationError):
        resolver.published_for_node(AIAgent.ORCHESTRATOR, node)
    resolve.assert_not_called()
    resolver.published_for_node(AIAgent.ORCHESTRATOR, node, require_enabled=False)
    resolve.assert_called_once_with(
        expected_configuration_code(AIAgent.ORCHESTRATOR, node), require_enabled=False
    )
