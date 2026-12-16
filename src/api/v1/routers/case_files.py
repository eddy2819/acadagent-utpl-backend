from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from src.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.enums import CaseFileStatus
from src.schemas.case_file import CaseFileCreate, CaseFileRead
from src.services.case_files.service import (
    create_case_file,
    get_own_case_file,
    list_own_case_files,
)

routerCaseFiles = APIRouter(
    prefix="/case-files",
    tags=["Case files"],
)

StatusFilter = Annotated[CaseFileStatus | None, Query()]


@routerCaseFiles.post(
    "",
    response_model=CaseFileRead,
    status_code=status.HTTP_201_CREATED,
)
def create(
    data: CaseFileCreate,
    session: DatabaseSession,
    applicant: CurrentUser,
) -> CaseFileRead:
    case_file = create_case_file(
        session=session,
        applicant=applicant,
        data=data,
    )

    return CaseFileRead.model_validate(case_file)


@routerCaseFiles.get(
    "",
    response_model=list[CaseFileRead],
)
def list_mine(
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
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
    case_file = get_own_case_file(
        session=session,
        case_file_id=case_file_id,
        applicant_id=user.id,
    )

    return CaseFileRead.model_validate(case_file)
