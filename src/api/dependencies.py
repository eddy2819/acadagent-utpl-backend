from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import (
    Session,
    sessionmaker,
)

from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.privacy.approval import (
    ContentApproval,
)
from src.ai.privacy.sanitizer import (
    AcademicPrivacyFilter,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)
from src.config import get_settings
from src.core.exceptions import (
    AuthenticationRequiredError,
    CatalogPermissionError,
)
from src.db.session import get_engine, get_session
from src.enums import UserRole
from src.models.user import User
from src.services.ai.embedding_service import AIEmbeddingService
from src.services.ai.execution_service import (
    AIExecutionService,
)
from src.services.ai.generation_service import (
    AIGenerationService,
)
from src.services.ai.model_call_service import (
    AIModelCallService,
)
from src.services.ai.output_validation_service import (
    AIOutputValidationService,
)
from src.services.ai.privacy_reviews import DatabaseApprovalRegistry
from src.services.auth.security import read_access_token
from src.services.auth.service import user_has_role
from src.services.documents.academic_extraction import AcademicExtractionService

DatabaseSession = Annotated[Session, Depends(get_session)]

bearer_scheme = HTTPBearer(auto_error=False)
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(bearer_scheme),
]


def get_current_user(
    session: DatabaseSession,
    credentials: BearerCredentials,
) -> User:
    if credentials is None:
        raise AuthenticationRequiredError()

    try:
        user_id = read_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError):
        raise AuthenticationRequiredError() from None

    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationRequiredError()

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_catalog_editor(
    user: CurrentUser,
) -> User:
    allowed_roles = (
        UserRole.SYSTEM_ADMIN,
        UserRole.SECRETARY,
    )

    if not any(user_has_role(user, role.value) for role in allowed_roles):
        raise CatalogPermissionError()

    return user


CatalogEditor = Annotated[
    User,
    Depends(require_catalog_editor),
]


# ==========================================================
# Artificial intelligence dependencies
# ==========================================================


def get_ai_providers(
    request: Request,
) -> GenerativeProviderFactory:
    return request.app.state.ai_providers


def get_ai_concurrency(
    request: Request,
) -> AIConcurrencyController:
    return request.app.state.ai_concurrency


AIProviders = Annotated[
    GenerativeProviderFactory,
    Depends(get_ai_providers),
]


AIConcurrency = Annotated[
    AIConcurrencyController,
    Depends(get_ai_concurrency),
]

@lru_cache
def get_ai_session_factory() -> sessionmaker[Session]:
    return sessionmaker(
        bind=get_engine(),
        class_=Session,
        expire_on_commit=False,
        autoflush=False,
    )


def get_ai_embedding_service(request: Request) -> AIEmbeddingService:
    return AIEmbeddingService(
        sessions=get_ai_session_factory(),
        provider=request.app.state.embedding_provider,
        settings=get_settings(),
    )


AIEmbeddings = Annotated[AIEmbeddingService, Depends(get_ai_embedding_service)]


def get_ai_content_approval() -> ContentApproval:
    return DatabaseApprovalRegistry(get_ai_session_factory())


AIContentApproval = Annotated[
    ContentApproval,
    Depends(get_ai_content_approval),
]


def get_ai_privacy_filter(
    approval: AIContentApproval,
) -> AcademicPrivacyFilter:
    return AcademicPrivacyFilter(
        approval=approval
    )


AIPrivacy = Annotated[
    AcademicPrivacyFilter,
    Depends(get_ai_privacy_filter),
]


def get_ai_execution_service(
    privacy_filter: AIPrivacy,
) -> AIExecutionService:
    return AIExecutionService(
        sessions=get_ai_session_factory(),
        privacy_filter=privacy_filter,
    )


AIExecutions = Annotated[
    AIExecutionService,
    Depends(get_ai_execution_service),
]


def get_ai_model_call_service() -> AIModelCallService:
    return AIModelCallService(
        sessions=get_ai_session_factory()
    )


AIModelCalls = Annotated[
    AIModelCallService,
    Depends(get_ai_model_call_service),
]


def get_ai_output_validation_service() -> (
    AIOutputValidationService
):
    return AIOutputValidationService()


AIOutputValidations = Annotated[
    AIOutputValidationService,
    Depends(get_ai_output_validation_service),
]


def get_ai_generation_service(
    providers: AIProviders,
    executions: AIExecutions,
    calls: AIModelCalls,
    validations: AIOutputValidations,
) -> AIGenerationService:
    return AIGenerationService(
        providers=providers,
        executions=executions,
        calls=calls,
        validations=validations,
    )


AIGeneration = Annotated[
    AIGenerationService,
    Depends(get_ai_generation_service),
]


def get_academic_extraction_service(generation: AIGeneration) -> AcademicExtractionService:
    return AcademicExtractionService(
        sessions=get_ai_session_factory(), generation=generation, settings=get_settings()
    )


AcademicExtractionDependency = Annotated[
    AcademicExtractionService, Depends(get_academic_extraction_service)
]
