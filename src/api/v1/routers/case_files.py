from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from src.api.dependencies import (
    ApplicantUser,
    CurrentUser,
    DatabaseSession,
)
from src.enums import CaseFileStatus
from src.schemas.case_file import CaseFileCreate, CaseFileRead
from src.services.case_files.service import (
    ApplicantRoleRequiredError,
    CaseFileNotFoundError,
    StudyPlanNotFoundError,
    create_case_file,
    get_own_case_file,
    list_own_case_files,
)

routerCaseFiles = APIRouter(
    prefix="/case-files",
    tags=["Case files"],
)

Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]
StatusFilter = Annotated[CaseFileStatus | None, Query()]


@routerCaseFiles.post(
    "",
    response_model=CaseFileRead,
    status_code=status.HTTP_201_CREATED,
)
def create(
    data: CaseFileCreate,
    session: DatabaseSession,
    applicant: ApplicantUser,
) -> CaseFileRead:
    try:
        case_file = create_case_file(
            session=session,
            applicant=applicant,
            data=data,
        )

    except StudyPlanNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La malla académica no existe.",
        ) from None

    except ApplicantRoleRequiredError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Necesitas el rol de estudiante para crear un expediente.",
        ) from None

    return CaseFileRead.model_validate(case_file)


@routerCaseFiles.get(
    "",
    response_model=list[CaseFileRead],
)
def list_mine(
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = 0,
    limit: Limit = 20,
    current_status: StatusFilter = None,
) -> list[CaseFileRead]:
    case_files = list_own_case_files(
        session=session,
        applicant_id=user.id,
        offset=offset,
        limit=limit,
        current_status=current_status,
    )

    return [CaseFileRead.model_validate(case_file) for case_file in case_files]


@routerCaseFiles.get(
    "/{case_file_id}",
    response_model=CaseFileRead,
)
def read_mine(
    case_file_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
) -> CaseFileRead:
    try:
        case_file = get_own_case_file(
            session=session,
            case_file_id=case_file_id,
            applicant_id=user.id,
        )

    except CaseFileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expediente no encontrado.",
        ) from None

    return CaseFileRead.model_validate(case_file)
