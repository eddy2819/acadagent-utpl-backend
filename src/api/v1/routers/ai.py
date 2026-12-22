"""System administrator access to the AI catalog."""

from collections.abc import Iterator
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from src.ai.configuration.runtime import get_ai_runtime
from src.ai.exceptions import (
    AIConfigurationNotFoundError,
    AIError,
    AIPolicyViolationError,
)
from src.ai.privacy.semantic import SemanticDetector
from src.ai.prompts.documents.catalog import DOCUMENT_TEMPLATES
from src.api.dependencies import (
    AIConcurrency,
    AIPrivacy,
    AIProviders,
    CurrentUser,
    DatabaseSession,
)
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.config import get_settings
from src.core.exceptions import AppError
from src.db.transactions import write_transaction
from src.enums import (
    AIAgent,
    AIConfigurationCode,
    AINode,
    AIProcessType,
    AIProvider,
    UserRole,
)
from src.models.agent_profile import AgentProfile
from src.models.ai_configuration import AIConfiguration
from src.models.ai_policy import AIPolicy
from src.models.ai_template import AITemplate
from src.models.audit_event import AuditEvent
from src.models.user import User
from src.schemas.agent_profile import AgentProfileRead
from src.schemas.ai_admin import (
    AIAuditRead,
    AIStatus,
    ConfigurationCreate,
    ConfigurationVersion,
)
from src.schemas.ai_configuration import (
    AIConfigurationRead,
    AIConfigurationRecord,
    ProviderVerification,
)
from src.schemas.ai_diagnostics import (
    AIModelCallPage,
    AIModelUsage,
    AIRuntimeDiagnostics,
    AIUsageSummary,
)
from src.schemas.ai_institutional import CatalogDiagnostics, SupervisionRead
from src.schemas.ai_policy import AIPolicyRead
from src.schemas.ai_privacy import AIPolicyCreate
from src.schemas.ai_profile import AIAgentProfileCreate
from src.schemas.ai_prompt import AITemplateCreate
from src.schemas.ai_provider import AIProviderListRead
from src.schemas.ai_review import ReviewDecision, ReviewInput, ReviewPreview, ReviewRead
from src.schemas.ai_template import AITemplateRead
from src.schemas.ollama_diagnostics import OllamaDiagnostics
from src.services.ai.configuration_service import AIConfigurationService
from src.services.ai.consistency import inspect_configuration
from src.services.ai.diagnostics_service import (
    AIDiagnosticsService,
)
from src.services.ai.initialization_service import initialize_ai_configuration
from src.services.ai.institutional_diagnostics import (
    check_providers,
    inspect_catalog,
    supervision_summary,
)
from src.services.ai.ollama_service import OllamaService
from src.services.ai.policy_service import AIPolicyService
from src.services.ai.privacy_reviews import PrivacyReviews
from src.services.ai.profile_service import AIProfileService
from src.services.ai.provider_verification import verify_google, verify_local
from src.services.ai.template_service import AITemplateService
from src.services.auth.service import user_has_role


class AIAdminError(AppError):
    def __init__(self, status: int, code: str, detail: str):
        self.status_code = status
        self.code = code
        self.detail = detail
        super().__init__(detail)


def require_admin(user: CurrentUser) -> Iterator[User]:
    if not user_has_role(user, UserRole.SYSTEM_ADMIN.value):
        raise AIAdminError(
            403, "ai_admin_required", "Se requiere un administrador del sistema."
        )
    try:
        yield user
    except AIConfigurationNotFoundError as exc:
        raise AIAdminError(404, exc.code, "Recurso de IA no encontrado.") from exc
    except AIPolicyViolationError as exc:
        raise AIAdminError(
            409, exc.code, "PolÃ­tica de IA ausente, vencida o incompatible."
        ) from exc
    except AIError as exc:
        raise AIAdminError(
            422,
            exc.code,
            "Revisa el modelo, la versiÃ³n y las referencias seleccionadas.",
        ) from exc
    except (ValueError, OSError) as exc:
        raise AIAdminError(
            422, "ai_invalid_input", "ConfiguraciÃ³n o plantilla invÃ¡lida."
        ) from exc
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) not in {"23503", "23505", "23514"}:
            raise
        raise AIAdminError(
            409, "ai_conflict", "Conflicto de versiÃ³n o referencia de IA."
        ) from exc


Admin = Annotated[User, Depends(require_admin)]
router = APIRouter(
    prefix="/ai", tags=["AI administration"], dependencies=[Depends(require_admin)]
)


@router.get("/supervision")
def supervision() -> SupervisionRead:
    return supervision_summary()


@router.get("/diagnostics/institutional")
def institutional_diagnostics(db: DatabaseSession) -> CatalogDiagnostics:
    return inspect_catalog(db).report


@router.post("/diagnostics/institutional/verify")
async def verify_institutional(request: Request, db: DatabaseSession) -> CatalogDiagnostics:
    snapshot = await run_in_threadpool(inspect_catalog, db)
    state = request.app.state
    ollama = OllamaService(client=state.ollama_client, settings=get_settings())
    return await check_providers(snapshot, ollama, state.gemini_client)


@router.get("/diagnostics/ollama")
async def ollama_diagnostics(request: Request) -> OllamaDiagnostics:
    client = request.app.state.ollama_client
    controller = request.app.state.ollama_concurrency
    service = OllamaService(client=client, settings=get_settings())
    verification = await service.verify_models()
    running = None
    error = None
    if verification.health.available:
        try:
            running = (await service.list_running_models()).models
        except AIError as exc:
            error = exc.code
    return OllamaDiagnostics(
        verification=verification,
        running=running,
        running_error=error,
        concurrency_limit=controller.limit,
        active=controller.active_requests,
        waiting=controller.waiting_requests,
        worker_http_metrics=client.metrics.snapshot()
        if client.metrics.enabled
        else None,
    )


@router.post("/privacy/reviews")
async def review_content(
    data: ReviewInput,
    request: Request,
    response: Response,
    db: DatabaseSession,
    actor: Admin,
    privacy: AIPrivacy,
) -> ReviewPreview:
    response.headers["Cache-Control"] = "no-store"
    service = PrivacyReviews(db)
    fields = await run_in_threadpool(
        privacy.prepare_for_review, process_type=data.process_type, fields=data.fields
    )
    policy_id = await run_in_threadpool(service.authorize, data.process_type, fields)
    state = request.app.state
    detector = SemanticDetector(
        state.ollama_client, get_settings(), state.ollama_concurrency
    )
    categories = await detector.scan(fields)
    review = await run_in_threadpool(
        service.save, actor.id, data.process_type, fields, policy_id, categories
    )
    return ReviewPreview(review=review, fields=None if categories else fields)


@router.get("/privacy/reviews/{review_id}")
def read_review(review_id: UUID, db: DatabaseSession) -> ReviewRead:
    return ReviewRead.model_validate(PrivacyReviews(db).get(review_id))


@router.post("/privacy/reviews/{review_id}/decision")
def decide_review(
    review_id: UUID, data: ReviewDecision, db: DatabaseSession, actor: Admin
) -> ReviewRead:
    return PrivacyReviews(db).decide(actor.id, review_id, data)


@router.get("/providers")
def providers() -> AIProviderListRead:
    return get_ai_runtime().providers()


@router.get("/status")
def status(db: DatabaseSession) -> AIStatus:
    return inspect_configuration(db)


@router.get("/configurations")
def configurations(
    db: DatabaseSession,
    code: AIConfigurationCode | None = None,
    published_only: bool = False,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[AIConfigurationRead]:
    return AIConfigurationService(db).list_configurations(
        code=code, published_only=published_only, offset=offset, limit=limit
    )


def _create(
    service: AIConfigurationService,
    actor: UUID,
    code: AIConfigurationCode,
    data: ConfigurationVersion,
) -> AIConfigurationRead:
    record = AIConfigurationRecord(
        code=code.value,
        version=1,
        mode=service.registry.get_provider(data.provider).mode.value,
        provider=data.provider.value,
        model=data.model,
        model_version=data.model_version,
        parameters=data.parameters.model_dump(mode="json", exclude_none=True),
        timeout_ms=data.timeout_ms,
        max_retries=data.max_retries,
    )
    return AIConfigurationRead.model_validate(
        service.create_version(record, actor_id=actor)
    )


@router.post("/configurations", status_code=201)
def create_configuration(
    data: ConfigurationCreate, db: DatabaseSession, user: Admin
) -> AIConfigurationRead:
    with write_transaction(db):
        return _create(AIConfigurationService(db), user.id, data.code, data)


@router.post("/configurations/initialize")
def initialize_configurations(db: DatabaseSession, user: Admin) -> dict[str, str]:
    with write_transaction(db):
        return initialize_ai_configuration(db, actor_id=user.id)


@router.get("/configurations/{uid}")
def configuration(uid: UUID, db: DatabaseSession) -> AIConfigurationRead:
    return AIConfigurationRead.model_validate(AIConfigurationService(db).get(uid))


@router.post("/configurations/{uid}/versions", status_code=201)
def new_version(
    uid: UUID, data: ConfigurationVersion, db: DatabaseSession, user: Admin
) -> AIConfigurationRead:
    with write_transaction(db):
        service = AIConfigurationService(db)
        return _create(
            service, user.id, AIConfigurationCode(service.get(uid).code), data
        )


async def _check_provider(
    request: Request, service: AIConfigurationService, row: AIConfiguration
) -> ProviderVerification:
    runtime = service.to_runtime(row, require_enabled=True)
    state = request.app.state
    if runtime.provider == AIProvider.OLLAMA:
        report = await OllamaService(
            client=state.ollama_client, settings=get_settings()
        ).verify_models()
        return verify_local(runtime, report)
    return await verify_google(runtime, state.gemini_client)


@router.post("/configurations/{uid}/verify")
async def verify_configuration(
    uid: UUID, request: Request, db: DatabaseSession
) -> ProviderVerification:
    service = AIConfigurationService(db)
    row = await run_in_threadpool(service.get, uid)
    return await _check_provider(request, service, row)


@router.post("/configurations/{uid}/publish")
async def publish_configuration(
    uid: UUID, request: Request, db: DatabaseSession, user: Admin
) -> AIConfigurationRead:
    service = AIConfigurationService(db)
    row = await run_in_threadpool(service.get, uid)
    if row.published_at is not None:
        return AIConfigurationRead.model_validate(row)
    check = await _check_provider(request, service, row)
    actor_id = user.id

    def publish() -> AIConfigurationRead:
        with write_transaction(db):
            published = service.publish(uid, actor_id=actor_id, verification=check)
            return AIConfigurationRead.model_validate(published)

    return await run_in_threadpool(publish)


@router.get("/configurations/{uid}/history")
def configuration_history(
    uid: UUID,
    db: DatabaseSession,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[AIConfigurationRead]:
    service = AIConfigurationService(db)
    return service.history(
        AIConfigurationCode(service.get(uid).code), offset=offset, limit=limit
    )


@router.get("/policies")
def policies(
    db: DatabaseSession,
    process_type: AIProcessType | None = None,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[AIPolicyRead]:
    query = select(AIPolicy)
    if process_type:
        query = query.where(AIPolicy.process_type == process_type.value)
    return [
        AIPolicyRead.model_validate(row)
        for row in db.scalars(
            query.order_by(AIPolicy.code, AIPolicy.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/policies/current")
def current_policy(process_type: AIProcessType, db: DatabaseSession) -> AIPolicyRead:
    return AIPolicyRead.model_validate(AIPolicyService(db).current(process_type))


@router.get("/policies/{uid}")
def policy(uid: UUID, db: DatabaseSession) -> AIPolicyRead:
    return AIPolicyRead.model_validate(AIPolicyService(db).get(uid))


@router.post("/policies", status_code=201)
def approve_policy(
    data: AIPolicyCreate, db: DatabaseSession, user: Admin
) -> AIPolicyRead:
    with write_transaction(db):
        return AIPolicyRead.model_validate(AIPolicyService(db).approve(user.id, data))


@router.get("/document-templates")
def document_templates(
    git_commit: Annotated[str, Query(pattern=r"^[0-9a-f]{40}([0-9a-f]{24})?$")],
) -> list[AITemplateCreate]:
    """Devuelve los borradores para registrar con POST /templates."""
    return [spec.draft(git_commit) for spec in DOCUMENT_TEMPLATES.values()]


@router.get("/templates")
def templates(
    db: DatabaseSession,
    code: str | None = None,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[AITemplateRead]:
    query = select(AITemplate)
    if code:
        query = query.where(AITemplate.code == code)
    return [
        AITemplateRead.model_validate(row)
        for row in db.scalars(
            query.order_by(AITemplate.code, AITemplate.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/templates/{uid}")
def template(uid: UUID, db: DatabaseSession) -> AITemplateRead:
    return AITemplateRead.model_validate(AITemplateService(db).get(uid))


@router.post("/templates", status_code=201)
def create_template(
    data: AITemplateCreate, db: DatabaseSession, user: Admin
) -> AITemplateRead:
    with write_transaction(db):
        return AITemplateRead.model_validate(
            AITemplateService(db).create_version(data, actor_id=user.id)
        )


@router.post("/templates/{uid}/publish")
def publish_template(uid: UUID, db: DatabaseSession, user: Admin) -> AITemplateRead:
    with write_transaction(db):
        return AITemplateRead.model_validate(
            AITemplateService(db).publish(uid, actor_id=user.id)
        )


@router.get("/profiles")
def profiles(
    db: DatabaseSession,
    agent: AIAgent | None = None,
    node: AINode | None = None,
    workflow_version: str | None = None,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[AgentProfileRead]:
    query = select(AgentProfile)
    if agent:
        query = query.where(AgentProfile.agent == agent.value)
    if node:
        query = query.where(AgentProfile.node == node.value)
    if workflow_version:
        query = query.where(AgentProfile.workflow_version == workflow_version)
    return [
        AgentProfileRead.model_validate(row)
        for row in db.scalars(
            query.order_by(
                AgentProfile.agent,
                AgentProfile.node,
                AgentProfile.workflow_version,
                AgentProfile.version.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/profiles/{uid}")
def profile(uid: UUID, db: DatabaseSession) -> AgentProfileRead:
    return AgentProfileRead.model_validate(AIProfileService(db).get(uid))


@router.post("/profiles", status_code=201)
def create_profile(
    data: AIAgentProfileCreate, db: DatabaseSession, user: Admin
) -> AgentProfileRead:
    with write_transaction(db):
        return AgentProfileRead.model_validate(
            AIProfileService(db).create_version(data, actor_id=user.id)
        )


@router.get("/audit")
def audit_history(
    db: DatabaseSession, offset: Offset = DEFAULT_OFFSET, limit: Limit = DEFAULT_LIMIT
) -> list[AIAuditRead]:
    query = (
        select(AuditEvent)
        .where(AuditEvent.action.startswith("ai."))
        .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
    )
    return [
        AIAuditRead.model_validate(row)
        for row in db.scalars(query.offset(offset).limit(limit))
    ]

def get_ai_diagnostics_service(
    db: DatabaseSession,
) -> AIDiagnosticsService:
    return AIDiagnosticsService(
        db=db,
        settings=get_settings(),
    )


AIDiagnostics = Annotated[
    AIDiagnosticsService,
    Depends(get_ai_diagnostics_service),
]


DiagnosticDays = Annotated[
    int,
    Query(
        ge=1,
        le=365,
        description="NÃºmero de dÃ­as que se consultarÃ¡n.",
    ),
]


ModelCallStatus = Literal[
    "running",
    "succeeded",
    "failed",
    "blocked",
    "incomplete",
    "cancelled",
]

@router.get(
    "/diagnostics/runtime",
    response_model=AIRuntimeDiagnostics,
    summary="Consultar estado operativo de IA",
)
def ai_runtime_diagnostics(
    diagnostics: AIDiagnostics,
    providers: AIProviders,
    concurrency: AIConcurrency,
) -> AIRuntimeDiagnostics:
    return diagnostics.runtime(
        providers=providers,
        concurrency=concurrency,
    )

@router.get(
    "/diagnostics/usage",
    response_model=AIUsageSummary,
    summary="Consultar consumo general de IA",
)
def ai_usage_diagnostics(
    diagnostics: AIDiagnostics,
    days: DiagnosticDays = 30,
) -> AIUsageSummary:
    return diagnostics.usage(
        days=days
    )

@router.get(
    "/diagnostics/models",
    response_model=list[AIModelUsage],
    summary="Consultar consumo por modelo",
)
def ai_model_diagnostics(
    diagnostics: AIDiagnostics,
    days: DiagnosticDays = 30,
) -> list[AIModelUsage]:
    return diagnostics.models(
        days=days
    )

@router.get(
    "/diagnostics/calls",
    response_model=AIModelCallPage,
    summary="Consultar historial de llamadas a modelos",
)
def ai_call_diagnostics(
    diagnostics: AIDiagnostics,
    days: DiagnosticDays = 30,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
    status: ModelCallStatus | None = None,
    model: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=150,
        ),
    ] = None,
) -> AIModelCallPage:
    return diagnostics.calls(
        days=days,
        limit=limit,
        offset=offset,
        status=status,
        model=model,
    )
