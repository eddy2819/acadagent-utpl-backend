"""Technical completeness requirements, independent of institutional grading weights."""

from types import MappingProxyType

from src.enums import AINode, AIProcessType

REVIEW_VERSION = "1.0.0"

REVIEW_NODES = frozenset(
    {AINode.REVIEW_AGENT_OUTPUT, AINode.REVIEW_CORRECTION, AINode.REVIEW_FINAL_REPORT}
)

NODE_CRITERIA = MappingProxyType(
    {
        AINode.COMPARE_SYLLABI: frozenset(
            {"contents", "workload", "learning_outcomes"}
        ),
        AINode.COMPARE_COMPETENCIES: frozenset({"competencies"}),
        AINode.ANALYZE_ACADEMIC_GAPS: frozenset({"academic_gaps"}),
        AINode.PRELIMINARY_ANALYSIS: frozenset({"feasibility", "limitations"}),
        AINode.INDIVIDUAL_EVALUATION: frozenset(
            {"problem", "objectives", "methodology"}
        ),
        AINode.PROPOSAL_COMPARISON: frozenset({"proposal_comparison"}),
        AINode.PROFILE_ANALYSIS: frozenset({"academic_profile"}),
        AINode.CRITERIA_VALIDATION: frozenset({"rubric", "institutional_rules"}),
    }
)

PROCESS_CRITERIA = MappingProxyType(
    {
        AIProcessType.COURSE_EQUIVALENCY: frozenset(
            {
                "contents",
                "workload",
                "learning_outcomes",
                "competencies",
                "academic_gaps",
                "institutional_rules",
            }
        ),
        AIProcessType.PROPOSAL_VALIDATION: frozenset(
            {
                "proposal_comparison",
                "academic_profile",
                "rubric",
                "institutional_rules",
                "feasibility",
                "limitations",
            }
        ),
    }
)


def required_criteria(process: AIProcessType, node: AINode) -> frozenset[str]:
    if node in (AINode.CONSOLIDATE_RESULTS, AINode.GENERATE_REPORT):
        return PROCESS_CRITERIA[process]
    return NODE_CRITERIA[node]
