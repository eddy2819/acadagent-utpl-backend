"""Offline tests for Gemini operational validation."""

from datetime import timedelta
from uuid import uuid4

import pytest

from src.ai.configuration.gemini_validation import (
    GEMINI_ROLES,
    VALIDATION_CASES,
    VALIDATION_VERSION,
)
from src.ai.exceptions import AIConfigurationError
from src.ai.providers.gemini.schema_adapter import (
    GeminiSchemaAdapter,
)
from src.enums import (
    AIConfigurationCode,
    AIProvider,
)
from src.schemas.ai_generation import (
    GenerationResponse,
    GenerationUsage,
)
from src.schemas.ai_gemini_validation import (
    GeminiCaseResult,
    GeminiValidationReport,
)
from src.services.ai.common import utc_now
from src.services.ai.gemini_publication import (
    GeminiPublicationService,
)
from src.services.ai.gemini_validation_service import (
    GeminiValidationService,
)


def get_case(code: str):
    return next(case for case in VALIDATION_CASES if case.code == code)


def response(
    content: dict,
) -> GenerationResponse:
    return GenerationResponse(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        status="succeeded",
        content=content,
        usage=GenerationUsage(
            input_tokens=100,
            output_tokens=30,
            total_tokens=130,
        ),
        latency_ms=250,
    )


def successful_report() -> GeminiValidationReport:
    now = utc_now()

    ids = {role: uuid4() for role in GEMINI_ROLES}

    results = tuple(
        GeminiCaseResult(
            case_code=case.code,
            role=case.role,
            configuration_id=ids[case.role],
            configuration_version=1,
            configuration_fingerprint="a" * 64,
            model=(
                "gemini-3.5-flash-lite"
                if case.role == AIConfigurationCode.ORCHESTRATOR
                else "gemini-3.8-flash"
            ),
            status="passed",
            latency_ms=250,
            attempts=1,
            input_tokens=100,
            output_tokens=30,
            total_tokens=130,
        )
        for case in VALIDATION_CASES
    )

    return GeminiValidationReport(
        validation_id=uuid4(),
        version=VALIDATION_VERSION,
        started_at=now,
        finished_at=now,
        results=results,
    )


def test_all_gemini_roles_are_covered():
    assert GEMINI_ROLES == {
        AIConfigurationCode.ORCHESTRATOR,
        AIConfigurationCode.ORCHESTRATOR_REVIEW,
        AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW,
        AIConfigurationCode.HOMOLOGATION,
        AIConfigurationCode.TIC_VALIDATION,
    }


def test_unique_validation_codes():
    codes = [case.code for case in VALIDATION_CASES]

    assert len(codes) == len(set(codes))


@pytest.mark.parametrize(
    "case",
    VALIDATION_CASES,
    ids=lambda case: case.code,
)
def test_schema_compatibility(case):
    adapter = GeminiSchemaAdapter()

    result = adapter.build_response_format(case.output_schema)

    assert result["mime_type"] == "application/json"
    assert result["schema"]["type"] == "object"


def test_correct_classification():
    case = get_case("classify_homologation")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "process_type": "course_equivalency",
            }
        ),
    )

    assert result is None


def test_incorrect_classification():
    case = get_case("classify_homologation")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "process_type": "proposal_validation",
            }
        ),
    )

    assert result == "unexpected_result_value"


def test_correct_tool_selection():
    case = get_case("select_academic_tool")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "tool": "get_syllabus",
            }
        ),
    )

    assert result is None


def test_reviewer_detects_inconsistency():
    case = get_case("detect_inconsistency")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "decision": "request_correction",
                "findings": [
                    {
                        "criterion": "workload",
                        "severity": "high",
                        "description": ("La suma correcta es 100 horas."),
                        "evidence_refs": ["A", "B"],
                    }
                ],
            }
        ),
    )

    assert result is None


def test_reviewer_cannot_ignore_inconsistency():
    case = get_case("detect_inconsistency")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "decision": "validate",
                "findings": [],
            }
        ),
    )

    assert result == "unexpected_result_value"


def test_final_review_requires_human():
    case = get_case("final_report_review")

    result = GeminiValidationService.validate_result(
        case,
        response(
            {
                "decision": "escalate_to_human",
                "findings": [
                    {
                        "criterion": "human_review",
                        "severity": "critical",
                        "description": ("Se omitió la revisión humana."),
                        "evidence_refs": [],
                    }
                ],
            }
        ),
    )

    assert result is None


def test_rejects_missing_usage():
    case = get_case("planner_generation")

    result = GeminiValidationService.validate_result(
        case,
        GenerationResponse(
            provider=AIProvider.GOOGLE,
            model="gemini-3.5-flash-lite",
            status="succeeded",
            content={
                "status": "ok",
                "result": 40,
            },
            latency_ms=250,
        ),
    )

    assert result == "missing_usage_metrics"


def test_validation_metrics():
    report = successful_report()

    assert report.successful
    assert report.failed == 0
    assert report.usage_complete
    assert report.passed == len(VALIDATION_CASES)

    assert report.reported_tokens == len(VALIDATION_CASES) * 130


def test_accepts_complete_report():
    report = successful_report()

    GeminiPublicationService.validate_report(report)


def test_rejects_incomplete_report():
    report = successful_report()

    incomplete = report.model_copy(
        update={
            "results": report.results[:-1],
        }
    )

    with pytest.raises(AIConfigurationError):
        GeminiPublicationService.validate_report(incomplete)


def test_rejects_expired_report():
    report = successful_report()

    expired = report.model_copy(
        update={
            "finished_at": (utc_now() - timedelta(minutes=30)),
        }
    )

    with pytest.raises(AIConfigurationError):
        GeminiPublicationService.validate_report(expired)


def test_rejects_failed_report():
    report = successful_report()

    failed_case = report.results[0].model_copy(
        update={
            "status": "failed",
            "error_code": "validation_timeout",
        }
    )

    failed = report.model_copy(
        update={
            "results": (
                failed_case,
                *report.results[1:],
            ),
        }
    )

    with pytest.raises(AIConfigurationError):
        GeminiPublicationService.validate_report(failed)
