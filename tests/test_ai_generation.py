"""Offline integration tests for AI generation and privacy."""

import asyncio

from types import SimpleNamespace
from unittest.mock import (
    AsyncMock,
    Mock,
)
from uuid import uuid4

import pytest

from src.ai.configuration.privacy import (
    PRIVACY_FILTER_VERSION,
)
from src.ai.exceptions import (
    AIOutputValidationError,
    AIPolicyViolationError,
)
from src.ai.privacy.approval import (
    ApprovedContentRegistry,
    payload_fingerprint,
)
from src.ai.privacy.sanitizer import (
    AcademicPrivacyFilter,
)
from src.enums import (
    AIAllowedField,
    AIProcessType,
    AIProvider,
)
from src.schemas.ai_execution import AIGenerationCommand
from src.schemas.ai_generation import GenerationResponse
from src.services.ai.generation_service import (
    AIGenerationService,
)


@pytest.fixture
def generation():
    provider = AsyncMock()

    providers = Mock()

    providers.get.return_value = provider

    executions = Mock()

    calls = Mock()
    calls.complete.return_value = None

    validations = Mock()

    prepared = SimpleNamespace(
        step_id=uuid4(),
        routing_decision_id=uuid4(),
        model_call_id=uuid4(),
        request=SimpleNamespace(
            execution_id=uuid4(),
            provider=AIProvider.GOOGLE,
        ),
    )

    executions.prepare.return_value = prepared

    service = AIGenerationService(
        providers=providers,
        executions=executions,
        calls=calls,
        validations=validations,
    )

    command = AIGenerationCommand(
        step_id=prepared.step_id,
        payload={
            AIAllowedField.PROPOSAL: {
                "title": "Academic proposal"
            }
        },
    )

    return SimpleNamespace(
        service=service,
        command=command,
        provider=provider,
        executions=executions,
        calls=calls,
        validations=validations,
        prepared=prepared,
    )


def test_generation_success(generation):
    generation.provider.generate.return_value = (
        GenerationResponse(
            provider=AIProvider.GOOGLE,
            model="gemini-3.8-flash",
            status="succeeded",
            content={
                "result": "valid"
            },
            latency_ms=1000,
        )
    )

    result = asyncio.run(
        generation.service.generate(
            generation.command
        )
    )

    assert result.output_valid is True
    assert result.review is None

    assert result.model_call_id == (
        generation.prepared.model_call_id
    )

    generation.validations.validate.assert_called_once()

    generation.calls.complete.assert_called_once()

    generation.calls.fail.assert_not_called()


def test_policy_block_prevents_provider_call(generation):
    generation.executions.prepare.side_effect = (
        AIPolicyViolationError(
            "Policy rejected"
        )
    )

    with pytest.raises(AIPolicyViolationError):
        asyncio.run(
            generation.service.generate(
                generation.command
            )
        )

    generation.provider.generate.assert_not_awaited()

    generation.calls.complete.assert_not_called()


def test_invalid_output_is_recorded(generation):
    generation.provider.generate.return_value = (
        GenerationResponse(
            provider=AIProvider.GOOGLE,
            model="gemini-3.8-flash",
            status="succeeded",
            content={
                "result": "invalid"
            },
            latency_ms=500,
        )
    )

    generation.validations.validate.side_effect = (
        AIOutputValidationError(
            "Invalid academic response"
        )
    )

    with pytest.raises(AIOutputValidationError):
        asyncio.run(
            generation.service.generate(
                generation.command
            )
        )

    generation.calls.fail.assert_called_once()

    generation.calls.complete.assert_not_called()

    arguments = generation.calls.fail.call_args.kwargs

    assert arguments["invalid_output"] is True


def test_privacy_removes_personal_fields():
    privacy = AcademicPrivacyFilter(
        approval=ApprovedContentRegistry()
    )

    sanitized = privacy.prepare_for_review(
        process_type=AIProcessType.PROPOSAL_VALIDATION,
        fields={
            "academic_profile": {
                "student_id": "123",
                "student_name": "Example Student",
                "email": "student@example.org",
                "cycle": 8,
                "competencies": [
                    "Programming"
                ],
            }
        },
    )

    profile = sanitized["academic_profile"]

    assert "student_id" not in profile

    assert "student_name" not in profile

    assert "email" not in profile

    assert profile["cycle"] == 8


def test_unapproved_context_is_blocked():
    privacy = AcademicPrivacyFilter(
        approval=ApprovedContentRegistry()
    )

    with pytest.raises(AIPolicyViolationError):
        privacy.sanitize(
            process_type=AIProcessType.PROPOSAL_VALIDATION,
            filter_version=PRIVACY_FILTER_VERSION,
            fields={
                "proposal": {
                    "title": "Academic proposal"
                }
            },
        )


def test_approved_context_is_accepted():
    fields = {
        "proposal": {
            "title": "Academic proposal"
        }
    }

    process = AIProcessType.PROPOSAL_VALIDATION

    fingerprint = payload_fingerprint(
        process_type=process,
        filter_version=PRIVACY_FILTER_VERSION,
        fields=fields,
    )

    registry = ApprovedContentRegistry(
        fingerprints=frozenset(
            {fingerprint}
        )
    )

    privacy = AcademicPrivacyFilter(
        approval=registry
    )

    result = privacy.sanitize(
        process_type=process,
        filter_version=PRIVACY_FILTER_VERSION,
        fields=fields,
    )

    assert result.fields == fields


def test_modified_content_loses_approval():
    fields = {
        "proposal": {
            "title": "Reviewed proposal"
        }
    }

    process = AIProcessType.PROPOSAL_VALIDATION

    fingerprint = payload_fingerprint(
        process_type=process,
        filter_version=PRIVACY_FILTER_VERSION,
        fields=fields,
    )

    privacy = AcademicPrivacyFilter(
        approval=ApprovedContentRegistry(
            fingerprints=frozenset(
                {fingerprint}
            )
        )
    )

    with pytest.raises(AIPolicyViolationError):
        privacy.sanitize(
            process_type=process,
            filter_version=PRIVACY_FILTER_VERSION,
            fields={
                "proposal": {
                    "title": "Modified proposal"
                }
            },
        )


def test_process_boundaries():
    privacy = AcademicPrivacyFilter(
        approval=ApprovedContentRegistry()
    )

    with pytest.raises(AIPolicyViolationError):
        privacy.prepare_for_review(
            process_type=AIProcessType.COURSE_EQUIVALENCY,
            fields={
                "proposals": [
                    {"title": "Invalid context"}
                ]
            },
        )
