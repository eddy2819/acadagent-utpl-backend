"""Supported relationships between agents, nodes and AI roles."""

from types import MappingProxyType

from src.ai.exceptions import AIConfigurationError
from src.enums import (
    AIAgent,
    AIConfigurationCode,
    AINode,
)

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


AGENT_NODES = MappingProxyType(
    {
        AIAgent.ORCHESTRATOR: ORCHESTRATOR_NODES,

        AIAgent.COURSE_EQUIVALENCY: HOMOLOGATION_NODES,

        AIAgent.TIC_VALIDATION: TIC_VALIDATION_NODES,
    }
)


AGENT_CONFIGURATION_CODES = MappingProxyType(
    {
        AIAgent.COURSE_EQUIVALENCY: (
            AIConfigurationCode.HOMOLOGATION
        ),

        AIAgent.TIC_VALIDATION: (
            AIConfigurationCode.TIC_VALIDATION
        ),
    }
)


def expected_configuration_code(
    agent: AIAgent,
    node: AINode,
) -> AIConfigurationCode:
    if node in DOCUMENT_NODES:
        if agent == AIAgent.ORCHESTRATOR:
            return AIConfigurationCode.DOCUMENT_EXTRACTION

        raise AIConfigurationError(
            "La extracción documental corresponde "
            "al procesamiento compartido del orquestador."
        )

    supported_nodes = AGENT_NODES.get(agent)

    if supported_nodes is None or node not in supported_nodes:
        raise AIConfigurationError(
            f"El nodo {node.value} no pertenece "
            f"al agente {agent.value}."
        )

    if agent == AIAgent.ORCHESTRATOR:
        return ORCHESTRATOR_ROLES[node]

    return AGENT_CONFIGURATION_CODES[agent]
