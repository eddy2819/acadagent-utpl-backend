"""Supported relationships between agents, nodes and AI roles."""

from types import MappingProxyType

from src.ai.exceptions import AIConfigurationError
from src.enums import (
    AIAgent,
    AIConfigurationCode,
    AINode,
)


ORCHESTRATOR_NODES = frozenset(
    {
        AINode.CLASSIFY_REQUEST,
        AINode.SELECT_TOOLS,
    }
)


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
        AIAgent.ORCHESTRATOR: (
            AIConfigurationCode.ORCHESTRATOR
        ),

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

    return AGENT_CONFIGURATION_CODES[agent]
