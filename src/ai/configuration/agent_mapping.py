"""Supported relationships between agents, nodes and AI roles."""

from types import MappingProxyType

from src.ai.exceptions import AIConfigurationError
from src.enums import (
    AIAgent,
    AIConfigurationCode,
    AINode,
)
from src.schemas.ai_supervision import AISupervisionConfiguration

# Control nodes run in Python and must never acquire a generative profile.
SUPERVISION_CONTROL_NODES = frozenset(
    {
        AINode.VALIDATE_INPUTS,
        AINode.SUPERVISE_EXECUTION,
        AINode.VALIDATE_OUTPUT,
        AINode.VERIFY_CITATIONS,
        AINode.CHECK_COMPLETENESS,
        AINode.REQUEST_CORRECTION,
        AINode.ESCALATE_TO_HUMAN,
        AINode.HUMAN_REVIEW,
    }
)

ORCHESTRATOR_ROLES = MappingProxyType(
    {
        AINode.CLASSIFY_REQUEST: AIConfigurationCode.ORCHESTRATOR,
        AINode.SELECT_TOOLS: AIConfigurationCode.ORCHESTRATOR,
        AINode.PLAN_EXECUTION: AIConfigurationCode.ORCHESTRATOR,
        AINode.REVIEW_AGENT_OUTPUT: AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AINode.VERIFY_EVIDENCE: AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AINode.CHECK_CONSISTENCY: AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AINode.DETECT_UNSUPPORTED_CLAIMS: AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AINode.REVIEW_CORRECTION: AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AINode.REVIEW_FINAL_REPORT: AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW,
    }
)

ORCHESTRATOR_NODES = frozenset(ORCHESTRATOR_ROLES)


HOMOLOGATION_NODES = frozenset(
    {
        AINode.COMPARE_SYLLABI,
        AINode.COMPARE_COMPETENCIES,
        AINode.ANALYZE_ACADEMIC_GAPS,
        AINode.CONSOLIDATE_RESULTS,
        AINode.GENERATE_REPORT,
    }
)


TIC_VALIDATION_NODES = frozenset(
    {
        AINode.PRELIMINARY_ANALYSIS,
        AINode.INDIVIDUAL_EVALUATION,
        AINode.PROPOSAL_COMPARISON,
        AINode.PROFILE_ANALYSIS,
        AINode.CRITERIA_VALIDATION,
        AINode.CONSOLIDATE_RESULTS,
        AINode.GENERATE_REPORT,
    }
)


DOCUMENT_NODES = frozenset(
    {
        AINode.EXTRACT_DOCUMENT,
        AINode.EXTRACT_SYLLABUS,
    }
)


CONTEXT_NODES = frozenset(
    {
        AINode.LOAD_CURRICULUM,
        AINode.LOAD_PROFILE,
        AINode.LOAD_RUBRIC,
        AINode.LOAD_RULES,
        AINode.RETRIEVE_EVIDENCE,
    }
)

# Only these pairs require a versioned prompt and a generative profile.
PROFILE_ROLES = MappingProxyType(
    {
        AIAgent.ORCHESTRATOR: MappingProxyType(
            {
                **ORCHESTRATOR_ROLES,
                **dict.fromkeys(
                    DOCUMENT_NODES, AIConfigurationCode.DOCUMENT_EXTRACTION
                ),
            }
        ),
        AIAgent.COURSE_EQUIVALENCY: MappingProxyType(
            dict.fromkeys(HOMOLOGATION_NODES, AIConfigurationCode.HOMOLOGATION)
        ),
        AIAgent.TIC_VALIDATION: MappingProxyType(
            dict.fromkeys(TIC_VALIDATION_NODES, AIConfigurationCode.TIC_VALIDATION)
        ),
    }
)

AGENT_NODES = MappingProxyType(
    {agent: frozenset(roles) for agent, roles in PROFILE_ROLES.items()}
)


def expected_configuration_code(agent: AIAgent, node: AINode) -> AIConfigurationCode:
    """Resolve a generative profile. Never fall back to the planner."""
    try:
        return PROFILE_ROLES[agent][node]
    except KeyError:
        raise AIConfigurationError(
            f"El agente {agent.value} no admite un perfil generativo para {node.value}."
        ) from None


def node_configuration_code(agent: AIAgent, node: AINode) -> AIConfigurationCode | None:
    """Return None only for known operations without a direct model call."""
    if agent == AIAgent.ORCHESTRATOR:
        if node == AINode.GENERATE_EMBEDDINGS:
            return AIConfigurationCode.EMBEDDINGS
        if node in SUPERVISION_CONTROL_NODES or node in CONTEXT_NODES:
            return None
    return expected_configuration_code(agent, node)


def review_node_enabled(node: AINode, supervision: AISupervisionConfiguration) -> bool:
    """Apply stage switches without substituting a different model."""
    role = ORCHESTRATOR_ROLES.get(node)
    if role == AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW:
        return supervision.final_review_enabled
    if role != AIConfigurationCode.ORCHESTRATOR_REVIEW:
        return True
    if node == AINode.REVIEW_AGENT_OUTPUT:
        return supervision.review_each_agent_output
    if node == AINode.REVIEW_CORRECTION:
        return supervision.max_correction_cycles > 0
    if node == AINode.CHECK_CONSISTENCY:
        return supervision.review_enabled and supervision.check_consistency
    return supervision.review_enabled
