"""Verified PDF -> Docling pages -> authorized local generation -> evidence."""

import asyncio
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.exceptions import AIConfigurationError, AIError, AIExecutionError
from src.ai.prompts.documents.catalog import DOCUMENT_TEMPLATES
from src.ai.providers.ollama.request_adapter import OllamaRequestAdapter
from src.config import Settings
from src.core.exceptions import DocumentAccessError
from src.enums import AIAgent, AIAllowedField, AIExecutionMode, AINode, AIProvider
from src.models.execution import Execution
from src.models.execution_step import ExecutionStep
from src.models.submission_document import SubmissionDocument
from src.schemas.ai_execution import AIGenerationCommand
from src.schemas.ai_resolution import AIResolvedExecution
from src.schemas.syllabus_extraction import (
    AcademicExtraction,
    Evidence,
    FragmentOutput,
    SyllabusExtraction,
)
from src.services.ai.generation_service import AIGenerationService
from src.services.documents.fragments import (
    PREPROCESSING_VERSION,
    Fragment,
    normalize_page,
    split_page,
)
from src.services.documents.service import read_verified_pdf
from src.services.documents.syllabus_extraction import (
    consolidate,
    locate,
    verified_facts,
)
from src.tools.extract_pdf import extract_pdf


@dataclass(frozen=True, slots=True)
class DocumentJob:
    execution_id: UUID
    version_id: UUID
    user_id: UUID


class AcademicExtractionService:
    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        generation: AIGenerationService,
        settings: Settings,
    ):
        self._sessions = sessions
        self._generation = generation
        self._settings = settings

    def _read(self, job: DocumentJob) -> tuple[str, bytes]:
        with self._sessions() as db:
            attached = db.scalar(
                select(Execution.id)
                .join(
                    SubmissionDocument,
                    SubmissionDocument.submission_id == Execution.submission_id,
                )
                .where(
                    Execution.id == job.execution_id,
                    SubmissionDocument.document_version_id == job.version_id,
                )
            )
            if attached is None:
                raise DocumentAccessError()
            version, content = read_verified_pdf(db, job.user_id, job.version_id)
            return version.sha256, content

    def _resolve(
        self, job: DocumentJob, node: AINode, key: AIAllowedField
    ) -> AIResolvedExecution:
        spec = DOCUMENT_TEMPLATES[node]
        with self._sessions.begin() as db:
            resolver = AIConfigurationResolver(db)
            resolved = resolver.resolve_execution(
                execution_id=job.execution_id,
                agent=AIAgent.ORCHESTRATOR,
                node=node,
                requested_fields=frozenset({key}),
            )
            template = resolved.template
            _, digest = resolver.templates.read_content(spec.path)
            if (
                key not in spec.fields
                or resolved.configuration.provider != AIProvider.OLLAMA
                or resolved.configuration.mode != AIExecutionMode.LOCAL
                or template.code != spec.code
                or template.sha256 != digest
                or template.input_schema != spec.input_schema()
                or template.output_schema != FragmentOutput.model_json_schema()
            ):
                raise AIConfigurationError(
                    "La plantilla documental publicada no corresponde al nodo."
                )
            return resolved

    def _start(self, job: DocumentJob, node: AINode, instance: str) -> UUID:
        with self._sessions.begin() as db:
            step = ExecutionStep(
                id=uuid4(),
                execution_id=job.execution_id,
                node=node.value,
                node_instance=instance,
                agent=AIAgent.ORCHESTRATOR.value,
                attempt=1,
                status="running",
            )
            db.add(step)
            return step.id

    def _finish(self, step_id: UUID, status: str, code: str | None = None) -> None:
        with self._sessions.begin() as db:
            step = db.get(ExecutionStep, step_id, with_for_update=True)
            if step is None or step.status != "running":
                raise AIExecutionError("El paso documental dejó de estar activo.")
            step.status = status
            step.error_code = code

    async def _process(
        self,
        job: DocumentJob,
        node: AINode,
        key: AIAllowedField,
        fragment: Fragment,
        run_id: UUID,
    ) -> tuple[UUID, list[Evidence]]:
        page = fragment.data
        instance = (
            f"{node.value}:{job.version_id}:{run_id}:{page.page}:{fragment.start}"
        )
        step = await asyncio.to_thread(self._start, job, node, instance)
        try:
            result = await self._generation.generate(
                AIGenerationCommand(
                    step_id=step, payload={key: page.model_dump(mode="json")}
                )
            )
            facts = verified_facts(
                page,
                result.response.content or {},
                general=node == AINode.EXTRACT_DOCUMENT,
            )
            evidence = [locate(fragment, fact, result.model_call_id) for fact in facts]
        except asyncio.CancelledError:
            await asyncio.shield(
                asyncio.to_thread(self._finish, step, "cancelled", "document_cancelled")
            )
            raise
        except Exception as exc:
            code = (
                exc.code if isinstance(exc, AIError) else "document_extraction_failed"
            )
            await asyncio.to_thread(self._finish, step, "failed", code)
            raise
        await asyncio.to_thread(self._finish, step, "succeeded")
        return result.model_call_id, evidence

    async def _extract(
        self, job: DocumentJob, node: AINode, key: AIAllowedField
    ) -> AcademicExtraction:
        digest, content = await asyncio.to_thread(self._read, job)
        resolved = await asyncio.to_thread(self._resolve, job, node, key)
        engine, pages = await asyncio.to_thread(
            extract_pdf, content, self._settings.max_pdf_pages
        )
        budget = OllamaRequestAdapter(self._settings).input_budget(
            resolved.template.content, resolved.output_token_limit
        )
        evidence = {}
        calls = []
        empty = []
        run_id = uuid4()
        for page in pages:
            text = normalize_page(page.text)
            if not text:
                empty.append(page.number)
                continue
            for fragment in split_page(page.number, text, key, budget):
                call_id, items = await self._process(job, node, key, fragment, run_id)
                calls.append(call_id)
                for item in items:
                    evidence.setdefault(
                        (item.page, item.field, item.value, item.start, item.end), item
                    )
        return AcademicExtraction(
            document_version_id=job.version_id,
            sha256=digest,
            engine_version=engine,
            preprocessing_version=PREPROCESSING_VERSION,
            template_id=resolved.template.id,
            template_version=resolved.template.version,
            page_count=len(pages),
            pages_without_text=tuple(empty),
            model_call_ids=tuple(calls),
            evidence=tuple(evidence.values()),
        )

    async def extract_document(self, job: DocumentJob) -> AcademicExtraction:
        return await self._extract(
            job, AINode.EXTRACT_DOCUMENT, AIAllowedField.ACADEMIC_EVIDENCE
        )

    async def extract_syllabus(
        self,
        job: DocumentJob,
        *,
        field: AIAllowedField = AIAllowedField.SOURCE_SYLLABUS,
    ) -> SyllabusExtraction:
        if field not in DOCUMENT_TEMPLATES[AINode.EXTRACT_SYLLABUS].fields:
            raise AIConfigurationError("Se requiere un sílabo de origen o de destino.")
        document = await self._extract(job, AINode.EXTRACT_SYLLABUS, field)
        return consolidate(document)
