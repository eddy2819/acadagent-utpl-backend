from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src.core.exceptions import (
    AuthenticationRequiredError,
    CatalogPermissionError,
)
from src.db.session import get_session
from src.enums import UserRole
from src.models.user import User
from src.services.auth.security import read_access_token
from src.services.auth.service import user_has_role
from fastapi import Request

from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)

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
