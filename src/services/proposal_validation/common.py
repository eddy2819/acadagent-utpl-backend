from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.exceptions import AppError
from src.core.logging import request_id
from src.db.transactions import write_transaction
from src.enums import TicCallStatus
from src.models import AcademicPeriod, AuditEvent, TicCall, TicSurveyVersion


class TicError(AppError):
    def __init__(self, code: str, detail: str, status: int = 409):
        self.code = code
        self.detail = detail
        self.status_code = status
        super().__init__(detail)


def missing() -> TicError:
    return TicError("tic_not_found", "Recurso TIC no encontrado.", 404)


def invalid(detail: str) -> TicError:
    return TicError("tic_invalid", detail, 422)


def audit(session: Session, actor: UUID, entity, action: str) -> None:
    session.add(
        AuditEvent(
            actor_id=actor,
            action=action,
            entity_type=entity.__tablename__,
            entity_id=entity.id,
            request_id=request_id.get(),
        )
    )


def active_call(session: Session, call_id: UUID) -> TicCall:
    stmt = (
        select(TicCall)
        .join(AcademicPeriod)
        .join(TicSurveyVersion)
        .where(
            TicCall.id == call_id,
            AcademicPeriod.is_active.is_(True),
            TicSurveyVersion.published_at.is_not(None),
        )
        .with_for_update(read=True)
    )
    call = session.scalar(stmt)
    now = datetime.now(UTC)
    if (
        not call
        or call.status != TicCallStatus.OPEN
        or not call.opens_at
        or not call.closes_at
        or not call.opens_at <= now < call.closes_at
    ):
        raise TicError(
            "tic_call_unavailable", "La convocatoria no admite envíos en este momento."
        )
    return call


@contextmanager
def transaction(session):
    try:
        with write_transaction(session):
            yield
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) not in {
            "23505",
            "23503",
            "23514",
            "23P01",
        }:
            raise
        raise TicError(
            "tic_conflict", "Registro duplicado o incompatible con los datos actuales."
        ) from None
