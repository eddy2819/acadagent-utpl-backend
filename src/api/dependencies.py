from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src.db.session import get_session
from src.enums import UserRole
from src.models.user import User
from src.services.auth.security import read_access_token
from src.services.auth.service import user_has_role

DatabaseSession = Annotated[Session, Depends(get_session)]

bearer_scheme = HTTPBearer(auto_error=False)
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(bearer_scheme),
]


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    session: DatabaseSession,
    credentials: BearerCredentials,
) -> User:
    if credentials is None:
        raise unauthorized()

    try:
        user_id = read_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None

    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized()

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_applicant(
    user: CurrentUser,
    session: DatabaseSession,
) -> User:
    if not user_has_role(
        session,
        user,
        UserRole.STUDENT.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Necesitas el rol de estudiante para crear un expediente.",
        )

    return user


ApplicantUser = Annotated[
    User,
    Depends(require_applicant),
]


def require_catalog_editor(
    user: CurrentUser,
    session: DatabaseSession,
) -> User:
    allowed_roles = (
        UserRole.SYSTEM_ADMIN,
        UserRole.SECRETARY,
    )

    if not any(user_has_role(session, user, role.value) for role in allowed_roles):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para modificar el catálogo académico.",
        )

    return user


CatalogEditor = Annotated[
    User,
    Depends(require_catalog_editor),
]
