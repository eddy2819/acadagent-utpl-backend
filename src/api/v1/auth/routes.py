from fastapi import APIRouter, status

from src.api.dependencies import (
    BearerCredentials,
    CurrentUser,
    DatabaseSession,
    get_current_user,
)
from src.core.exception_handlers import ErrorResponse
from src.core.exceptions import AuthenticationRequiredError
from src.enums import UserRole
from src.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from src.schemas.user import UserRead
from src.services.auth.security import create_access_token
from src.services.auth.service import (
    authenticate_user,
    create_user,
)

routerAuth = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@routerAuth.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Se requiere autenticación."},
        403: {
            "model": ErrorResponse,
            "description": "No tienes permiso para asignar ese rol.",
        },
        409: {"model": ErrorResponse, "description": "El correo ya está registrado."},
        503: {
            "model": ErrorResponse,
            "description": "El catálogo de roles no está configurado.",
        },
    },
)
def register(
    data: RegisterRequest,
    session: DatabaseSession,
    credentials: BearerCredentials,
) -> UserRead:
    actor = None

    if credentials is not None or data.role != UserRole.STUDENT:
        actor = get_current_user(
            session=session,
            credentials=credentials,
        )

    user = create_user(
        session=session,
        email=str(data.email),
        password=data.password.get_secret_value(),
        role=data.role,
        actor=actor,
    )

    return UserRead.model_validate(user)


@routerAuth.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: LoginRequest,
    session: DatabaseSession,
) -> TokenResponse:
    user = authenticate_user(
        session=session,
        email=str(data.email),
        password=data.password.get_secret_value(),
    )

    if user is None:
        raise AuthenticationRequiredError()

    return TokenResponse(
        access_token=create_access_token(user.id),
    )


@routerAuth.get(
    "/me",
    response_model=UserRead,
)
def read_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
