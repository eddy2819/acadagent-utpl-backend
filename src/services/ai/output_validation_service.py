"""Validation and traceability of academic AI outputs."""

import json
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from src.ai.configuration.academic_review import REVIEW_NODES
from src.ai.exceptions import (
    AIConfigurationError,
    AIOutputBlockedError,
    AIOutputIncompleteError,
    AIOutputValidationError,
    AIPolicyViolationError,
)
from src.ai.prompts.documents.catalog import DOCUMENT_TEMPLATES
from src.enums import AINode
from src.models.output_validation import OutputValidation
from src.schemas.ai_execution import AIPreparedGeneration
from src.schemas.ai_generation import GenerationResponse
from src.schemas.ai_supervision import AIReviewResult
from src.schemas.syllabus_extraction import PageFragment
from src.services.ai.policy_service import (
    reject_restricted_fields,
)
from src.services.ai.template_service import (
    AITemplateService,
)
from src.services.documents.syllabus_extraction import verified_facts


class AIOutputValidationService:
    CONTROL = "academic_structured_output"

    VERSION = "1.0.0"

    def validate(
        self,
        *,
        prepared: AIPreparedGeneration,
        response: GenerationResponse,
    ) -> None:
        self._validate_provider(
            prepared,
            response,
        )

        self._validate_status(response)

        self._validate_content(
            prepared,
            response,
        )

        self._validate_privacy(response)

        node = prepared.resolved.node
        if node in REVIEW_NODES:
            try:
                AIReviewResult.model_validate(response.content)
            except ValidationError:
                raise AIOutputValidationError("La recomendación de revisión es inválida.") from None

        spec = DOCUMENT_TEMPLATES.get(node)
        if spec and prepared.resolved.template.code == spec.code:
            payload = json.loads(prepared.request.input_text)
            if len(payload) != 1 or not set(payload).issubset(spec.fields):
                raise AIOutputValidationError("Entrada documental incompatible.")
            fragment = PageFragment.model_validate(next(iter(payload.values())))
            if response.content is None:
                raise AIOutputValidationError("La respuesta estructurada no contiene datos.")
            verified_facts(fragment, response.content, general=node == AINode.EXTRACT_DOCUMENT)

    @staticmethod
    def _validate_provider(
        prepared: AIPreparedGeneration,
        response: GenerationResponse,
    ) -> None:
        request = prepared.request

        if response.provider != request.provider:
            raise AIOutputValidationError(
                "El proveedor de respuesta es incompatible."
            )

        if response.model != request.model:
            raise AIOutputValidationError(
                "El modelo de respuesta es incompatible."
            )

    @staticmethod
    def _validate_status(
        response: GenerationResponse,
    ) -> None:
        if response.status == "blocked":
            raise AIOutputBlockedError(
                "El proveedor bloqueó la generación."
            )

        if response.status == "incomplete":
            raise AIOutputIncompleteError(
                "La generación quedó incompleta."
            )

        if response.status != "succeeded":
            raise AIOutputValidationError(
                "La generación no terminó correctamente."
            )

    @staticmethod
    def _validate_content(
        prepared: AIPreparedGeneration,
        response: GenerationResponse,
    ) -> None:
        if prepared.request.output_schema is None:
            raise AIOutputValidationError(
                "La ejecución carece de esquema de salida."
            )

        if not isinstance(response.content, dict):
            raise AIOutputValidationError(
                "La respuesta debe contener un objeto JSON."
            )

        if not response.content:
            raise AIOutputValidationError(
                "La respuesta estructurada está vacía."
            )

        try:
            AITemplateService.validate_output(
                prepared.resolved.template,
                response.content,
            )

        except AIConfigurationError:
            raise AIOutputValidationError(
                "La respuesta incumple el esquema "
                "de la plantilla académica."
            ) from None

    @staticmethod
    def _validate_privacy(
        response: GenerationResponse,
    ) -> None:
        try:
            reject_restricted_fields(
                response.content
            )

        except AIPolicyViolationError:
            raise AIOutputValidationError(
                "La respuesta contiene campos restringidos."
            ) from None

    @classmethod
    def record(
        cls,
        *,
        db: Session,
        model_call_id: UUID,
        template_version: int,
        valid: bool,
        error_code: str | None = None,
    ) -> OutputValidation:
        validation = OutputValidation(
            model_call_id=model_call_id,
            control=cls.CONTROL,
            version=(
                f"{cls.VERSION}-template-{template_version}"
            ),
            result="passed" if valid else "failed",
            error_code=error_code,
        )

        db.add(validation)

        db.flush()

        return validation
