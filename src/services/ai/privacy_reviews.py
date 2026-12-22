"""Policy-bound human approval of local semantic reviews."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.ai.exceptions import AIConfigurationNotFoundError, AIPolicyViolationError
from src.ai.privacy.approval import payload_fingerprint
from src.ai.privacy.sanitizer import AcademicPrivacyFilter
from src.ai.privacy.semantic import DETECTOR_VERSION, Category
from src.config import get_settings
from src.db.transactions import write_transaction
from src.enums import AIAllowedField, AIExecutionMode, AIProcessType
from src.models.ai_privacy_review import AIPrivacyReview
from src.schemas.ai_review import ReviewDecision, ReviewRead
from src.services.ai.audit import record_change
from src.services.ai.common import lock_resource, utc_now
from src.services.ai.policy_service import AIPolicyService

REVIEW_TTL = timedelta(hours=24)


def detector_id() -> str:
    return f"{get_settings().ollama_chat_model}@{DETECTOR_VERSION}"


class DatabaseApprovalRegistry:
    def __init__(self, sessions: sessionmaker[Session]):
        self.sessions = sessions

    def is_approved(
        self,
        *,
        process_type: AIProcessType,
        filter_version: str,
        fields: dict,
        policy_id: UUID | None = None,
    ) -> bool:
        if policy_id is None or filter_version != AcademicPrivacyFilter.version:
            return False
        digest = payload_fingerprint(
            process_type=process_type, filter_version=filter_version, fields=fields
        )
        with self.sessions() as db:
            return (
                db.scalar(
                    select(AIPrivacyReview.id).where(
                        AIPrivacyReview.policy_id == policy_id,
                        AIPrivacyReview.fingerprint == digest,
                        AIPrivacyReview.detector == detector_id(),
                        AIPrivacyReview.status == "approved",
                        AIPrivacyReview.expires_at > utc_now(),
                    )
                )
                is not None
            )


class PrivacyReviews:
    def __init__(self, db: Session):
        self.db = db
        self.policies = AIPolicyService(db)

    def authorize(self, process: AIProcessType, fields: dict) -> UUID:
        auth = self.policies.authorize_fields(
            process,
            AIExecutionMode.LOCAL,
            frozenset(AIAllowedField(key) for key in fields),
        )
        if auth.filter_version != AcademicPrivacyFilter.version:
            raise AIPolicyViolationError("Filtro incompatible.")
        return auth.policy_id

    def save(
        self,
        actor: UUID,
        process: AIProcessType,
        fields: dict,
        policy_id: UUID,
        categories: list[Category],
    ) -> ReviewRead:
        digest = payload_fingerprint(
            process_type=process,
            filter_version=AcademicPrivacyFilter.version,
            fields=fields,
        )
        with write_transaction(self.db):
            lock_resource(self.db, f"review:{policy_id}:{digest}")
            policy = self.policies.current(process)
            if policy.id != policy_id:
                raise AIPolicyViolationError("La política cambió durante la revisión.")
            row = self.db.scalar(
                select(AIPrivacyReview)
                .where(
                    AIPrivacyReview.policy_id == policy_id,
                    AIPrivacyReview.fingerprint == digest,
                )
                .with_for_update()
            )
            if row is None:
                row = AIPrivacyReview(
                    policy_id=policy_id, fingerprint=digest, version=0
                )
                self.db.add(row)
            row.version += 1
            row.requester_id = actor
            row.reviewer_id = None
            row.decided_at = None
            row.scanned_at = utc_now()
            row.expires_at = row.scanned_at + REVIEW_TTL
            if policy.valid_until:
                row.expires_at = min(row.expires_at, policy.valid_until)
            row.detector = detector_id()
            row.categories = categories
            row.status = "blocked" if categories else "pending"
            return self._record(row, actor)

    def _record(self, row: AIPrivacyReview, actor: UUID) -> ReviewRead:
        self.db.flush()
        record_change(self.db, actor, row, f"privacy.{row.status}")
        return ReviewRead.model_validate(row)

    def get(self, review_id: UUID, *, lock: bool = False) -> AIPrivacyReview:
        row = self.db.get(
            AIPrivacyReview, review_id, with_for_update=lock, populate_existing=True
        )
        if row is None:
            raise AIConfigurationNotFoundError("Revisión inexistente.")
        return row

    def decide(self, actor: UUID, review_id: UUID, data: ReviewDecision) -> ReviewRead:
        with write_transaction(self.db):
            row = self.get(review_id, lock=True)
            expected = "approved" if data.action == "revoke" else "pending"
            if row.version != data.version or row.status != expected:
                raise AIPolicyViolationError(
                    "La revisión cambió o no permite la acción."
                )
            if data.action == "approve":
                policy = self.policies.get(row.policy_id)
                current = self.policies.current(AIProcessType(policy.process_type))
                if (
                    current.id != row.policy_id
                    or current.filter_version != AcademicPrivacyFilter.version
                    or row.expires_at <= utc_now()
                    or row.detector != detector_id()
                    or row.categories
                ):
                    raise AIPolicyViolationError("Se requiere otra revisión.")
            row.status = {
                "approve": "approved",
                "reject": "rejected",
                "revoke": "revoked",
            }[data.action]
            row.reviewer_id = actor
            row.decided_at = utc_now()
            row.version += 1
            return self._record(row, actor)
