from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.constants import DEFAULT_LIMIT, DEFAULT_OFFSET
from src.core.exceptions import (
    ApplicantRoleRequiredError,
    CaseFileNotFoundError,
    StudyPlanNotFoundError,
)
from src.db.transactions import write_transaction
from src.enums import CaseFileStatus, UserRole
from src.models.case_file import CaseFile
from src.models.study_plan import StudyPlan
from src.models.user import User
from src.schemas.case_file import CaseFileCreate
from src.services.auth.service import user_has_role


def create_case_file(
    session: Session,
    applicant: User,
    data: CaseFileCreate,
) -> CaseFile:
    with write_transaction(session):
        if not user_has_role(
            applicant,
            UserRole.STUDENT.value,
        ):
            raise ApplicantRoleRequiredError()

        study_plan = session.scalar(
            select(StudyPlan)
            .where(StudyPlan.id == data.target_study_plan_id)
            .with_for_update()
        )

        if study_plan is None:
            raise StudyPlanNotFoundError()

        case_file = CaseFile(
            applicant_id=applicant.id,
            target_study_plan_id=study_plan.id,
            process_type=data.process_type,
            current_status=CaseFileStatus.DRAFT
            if data.process_type == "proposal_validation"
            else CaseFileStatus.RECEIVED,
        )

        session.add(case_file)

    session.refresh(case_file)
    return case_file


def list_own_case_files(
    session: Session,
    applicant_id: UUID,
    offset: int = DEFAULT_OFFSET,
    limit: int = DEFAULT_LIMIT,
    current_status: CaseFileStatus | None = None,
) -> list[CaseFile]:
    statement = select(CaseFile).where(CaseFile.applicant_id == applicant_id)

    if current_status is not None:
        statement = statement.where(CaseFile.current_status == current_status)

    statement = (
        statement.order_by(
            CaseFile.created_at.desc(),
            CaseFile.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    return list(session.scalars(statement).all())


def find_own_case_file(
    session: Session, case_file_id: UUID, applicant_id: UUID, *, lock: bool = False
) -> CaseFile | None:
    statement = select(CaseFile).where(
        CaseFile.id == case_file_id, CaseFile.applicant_id == applicant_id
    )
    if lock:
        statement = statement.with_for_update(read=True)
    return session.scalar(statement)


def get_own_case_file(
    session: Session,
    case_file_id: UUID,
    applicant_id: UUID,
) -> CaseFile:
    case_file = find_own_case_file(session, case_file_id, applicant_id)

    if case_file is None:
        raise CaseFileNotFoundError()

    return case_file
