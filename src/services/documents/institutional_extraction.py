"""Local extraction of institutional syllabi."""

import asyncio

from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.ai.exceptions import (
    AIConfigurationError,
    AIOutputValidationError,
)
from src.ai.prompts.documents.catalog import (
    DOCUMENT_TEMPLATES,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)
from src.ai.providers.ollama.request_adapter import (
    OllamaRequestAdapter,
)
from src.config import get_settings
from src.core.exceptions import DocumentIntegrityError
from src.enums import (
    AIAgent,
    AIAllowedField,
    AIConfigurationCode,
    AIExecutionMode,
    AINode,
    AIProcessType,
    AIProvider,
)
from src.integrations.minio_client import get_pdf
from src.models.document import Document
from src.models.document_version import DocumentVersion
from src.schemas.ai_generation import GenerationRequest
from src.schemas.ai_privacy import AISanitizedPayload
from src.schemas.ai_prompt import AIResolvedTemplate
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.schemas.syllabus_extraction import (
    AcademicFact,
    FragmentOutput,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.ai.configuration_service import (
    AIConfigurationService,
)
from src.services.ai.policy_service import AIPolicyService
from src.services.ai.profile_service import AIProfileService
from src.services.ai.template_service import AITemplateService
from src.services.documents.fragments import (
    PREPROCESSING_VERSION,
    normalize_page,
    split_page,
)
from src.services.documents.syllabus_extraction import (
    verified_facts,
)
from src.services.proposal_validation.common import invalid
from src.tools.extract_pdf import extract_pdf


@dataclass(frozen=True, slots=True)
class InstitutionalExtractionConfig:
    document_version_id: UUID
    source_id: UUID
    document_sha256: str
    bucket: str
    object_key: str
    size_bytes: int

    configuration_id: UUID
    profile_id: UUID
    policy_id: UUID

    token_limit: int

    configuration: AIRuntimeConfiguration

    template: AIResolvedTemplate


@dataclass(frozen=True, slots=True)
class InstitutionalExtractionResult:
    document_version_id: UUID
    document_sha256: str
    facts: tuple[AcademicFact, ...]
    metadata: dict


class InstitutionalExtractionService:
    FIELD = AIAllowedField.TARGET_SYLLABUS

    NODE = AINode.EXTRACT_SYLLABUS

    PROCESS = AIProcessType.COURSE_EQUIVALENCY

    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        providers: GenerativeProviderFactory,
    ):
        self._sessions = sessions

        self._providers = providers

        self._settings = get_settings()

    def _resolve(
        self,
        source_id: UUID,
    ) -> InstitutionalExtractionConfig:
        with self._sessions() as db:
            source = AcademicSourceService(
                db
            ).require_valid(source_id)

            version = db.scalar(
                select(DocumentVersion)
                .join(
                    Document,
                    Document.id
                    == DocumentVersion.document_id,
                )
                .where(
                    DocumentVersion.id
                    == source.document_version_id,

                    Document.case_file_id.is_(None),

                    Document.document_type
                    == "institutional_syllabus",
                )
            )

            if version is None:
                raise invalid(
                    "La fuente no contiene un sílabo institucional."
                )

            if version.mime_type != "application/pdf":
                raise invalid(
                    "Se requiere un documento PDF."
                )

            if (
                version.size_bytes
                > self._settings.max_pdf_upload_bytes
            ):
                raise invalid(
                    "El documento supera el tamaño permitido."
                )

            profile = AIProfileService(db).current(
                agent=AIAgent.ORCHESTRATOR,
                node=self.NODE,
                workflow_version=(
                    self._settings.ai_workflow_version
                ),
            )

            configuration = (
                AIConfigurationService(db)
                .resolve_published(
                    profile.configuration_id,
                    require_enabled=True,
                )
            )

            if (
                configuration.code
                != AIConfigurationCode.DOCUMENT_EXTRACTION
                or configuration.mode
                != AIExecutionMode.LOCAL
                or configuration.provider
                != AIProvider.OLLAMA
                or configuration.generation is None
                or not configuration.generation.structured_output
            ):
                raise AIConfigurationError(
                    "La extracción institucional requiere "
                    "Ollama local y salida estructurada."
                )

            templates = AITemplateService(db)

            template = templates.resolve(
                profile.template_id
            )

            spec = DOCUMENT_TEMPLATES[self.NODE]

            _, expected_digest = templates.read_content(
                spec.path
            )

            if (
                template.code != spec.code
                or template.sha256 != expected_digest
                or template.input_schema != spec.input_schema()
                or template.output_schema
                != FragmentOutput.model_json_schema()
            ):
                raise AIConfigurationError(
                    "La plantilla de sílabos es incompatible."
                )

            authorization = AIPolicyService(
                db
            ).authorize_fields(
                process_type=self.PROCESS,
                destination=AIExecutionMode.LOCAL,
                fields=frozenset({self.FIELD}),
            )

            return InstitutionalExtractionConfig(
                document_version_id=version.id,
                source_id=source.id,
                document_sha256=version.sha256,
                bucket=version.bucket,
                object_key=version.object_key,
                size_bytes=version.size_bytes,
                configuration_id=profile.configuration_id,
                profile_id=profile.id,
                policy_id=authorization.policy_id,
                token_limit=min(
                    profile.token_limit,
                    configuration.generation.max_output_tokens,
                ),
                configuration=configuration,
                template=template,
            )

    def _prepare_request(
        self,
        config: InstitutionalExtractionConfig,
        payload: dict,
        operation_id: UUID,
    ) -> GenerationRequest:
        with self._sessions() as db:
            AcademicSourceService(
                db
            ).require_valid(config.source_id)

            policies = AIPolicyService(db)

            authorization = policies.authorize_fields(
                process_type=self.PROCESS,
                destination=AIExecutionMode.LOCAL,
                fields=frozenset({self.FIELD}),
            )

            if authorization.policy_id != config.policy_id:
                raise AIConfigurationError(
                    "La política cambió durante la extracción."
                )

            validated = policies.validate_payload(
                authorization,
                AISanitizedPayload(
                    filter_version=authorization.filter_version,
                    fields=payload,
                ),
            )

            messages = AITemplateService.build_messages(
                config.template,
                validated,
            )

            runtime = config.configuration

            return GenerationRequest(
                execution_id=operation_id,
                configuration_id=config.configuration_id,
                agent_profile_id=config.profile_id,
                template_id=config.template.id,
                policy_id=config.policy_id,
                provider=AIProvider.OLLAMA,
                model=runtime.model,
                system_instruction=messages[0]["content"],
                input_text=messages[1]["content"],
                output_schema=config.template.output_schema,
                max_output_tokens=config.token_limit,
                temperature=(
                    runtime.generation.temperature
                    if runtime.generation is not None
                    else None
                ),
                timeout_ms=runtime.timeout_ms,
                max_retries=runtime.max_retries,
            )

    async def extract(
        self,
        source_id: UUID,
    ) -> InstitutionalExtractionResult:
        config = await asyncio.to_thread(
            self._resolve,
            source_id,
        )

        content = await asyncio.to_thread(
            get_pdf,
            config.bucket,
            config.object_key,
            config.size_bytes,
        )

        if sha256(content).hexdigest() != config.document_sha256:
            raise DocumentIntegrityError()

        engine, pages = await asyncio.to_thread(
            extract_pdf,
            content,
            self._settings.max_pdf_pages,
        )

        provider = self._providers.get(
            AIProvider.OLLAMA
        )

        budget = OllamaRequestAdapter(
            self._settings
        ).input_budget(
            config.template.content,
            config.token_limit,
        )

        operation_id = uuid4()

        facts = {}

        empty_pages = []

        calls = []

        for page in pages:
            text = normalize_page(
                page.text
            )

            if not text:
                empty_pages.append(
                    page.number
                )
                continue

            fragments = split_page(
                page.number,
                text,
                self.FIELD,
                budget,
            )

            for fragment in fragments:
                payload = {
                    self.FIELD.value: (
                        fragment.data.model_dump(
                            mode="json"
                        )
                    )
                }

                request = await asyncio.to_thread(
                    self._prepare_request,
                    config,
                    payload,
                    operation_id,
                )

                response = await provider.generate_structured(
                    request
                )

                if (
                    response.status != "succeeded"
                    or response.content is None
                ):
                    raise AIOutputValidationError(
                        "La extracción del sílabo quedó incompleta."
                    )

                evidence = verified_facts(
                    fragment.data,
                    response.content,
                )

                for fact in evidence:
                    identity = (
                        fact.page,
                        fact.field,
                        fact.value,
                        fact.quote,
                    )

                    facts.setdefault(
                        identity,
                        fact,
                    )

                calls.append(
                    {
                        "page": page.number,
                        "fragment_start": fragment.start,
                        "latency_ms": response.latency_ms,
                        "attempts": response.attempts,
                        "input_tokens": (
                            response.usage.input_tokens
                            if self._settings.ai_track_usage
                            else None
                        ),
                        "output_tokens": (
                            response.usage.output_tokens
                            if self._settings.ai_track_usage
                            else None
                        ),
                    }
                )

        return InstitutionalExtractionResult(
            document_version_id=config.document_version_id,
            document_sha256=config.document_sha256,
            facts=tuple(
                facts.values()
            ),
            metadata={
                "operation_id": str(operation_id),
                "engine": "docling-parse",
                "engine_version": engine,
                "provider": "ollama",
                "model": config.configuration.model,
                "model_version": (
                    config.configuration.model_version
                ),
                "template_id": str(config.template.id),
                "template_version": config.template.version,
                "template_sha256": config.template.sha256,
                "profile_id": str(config.profile_id),
                "configuration_id": str(
                    config.configuration_id
                ),
                "policy_id": str(config.policy_id),
                "preprocessing_version": PREPROCESSING_VERSION,
                "page_count": len(pages),
                "pages_without_text": empty_pages,
                "requires_ocr": bool(empty_pages),
                "calls": calls,
            },
        )
