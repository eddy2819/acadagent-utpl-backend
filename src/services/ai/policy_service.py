"""Institutional AI policy management and authorization."""

import re
import unicodedata
from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.privacy import (
    POLICY_CODES,
    PROCESS_FIELDS,
    RESTRICTED_FIELDS,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIPolicyViolationError,
)
from src.config import get_settings
from src.enums import (
    AIAllowedField,
    AIExecutionMode,
    AIPrivacyReason,
    AIProcessType,
    AIRoutingDecision,
)
from src.models.ai_policy import AIPolicy
from src.schemas.ai_policy import (
    AIPolicyRead,
    AIPolicyRecord,
)
from src.schemas.ai_privacy import (
    AIPolicyCreate,
    AIPrivacyAuthorization,
    AISanitizedPayload,
)
from src.services.ai.audit import record_change
from src.services.ai.common import (
    next_version,
    utc_now,
)


def normalize_field_name(value: str) -> str:
    value = re.sub(
        r"([a-z0-9])([A-Z])",
        r"\1_\2",
        value,
    )

    value = unicodedata.normalize(
        "NFKD",
        value.casefold(),
    )

    value = "".join(
        character
        for character in value
        if not unicodedata.combining(character)
    )

    return re.sub(
        r"[^a-z0-9]+",
        "_",
        value,
    ).strip("_")


def reject_restricted_fields(
    value: object,
) -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise AIPolicyViolationError(
                    "El contexto contiene claves inválidas."
                )

            normalized = normalize_field_name(key)

            if normalized in RESTRICTED_FIELDS:
                raise AIPolicyViolationError(
                    "El contexto contiene información restringida."
                )

            reject_restricted_fields(item)

    elif isinstance(value, (list, tuple)):
        for item in value:
            reject_restricted_fields(item)

    elif value is not None and not isinstance(
        value,
        (str, int, float, bool),
    ):
        raise AIPolicyViolationError(
            "El contexto contiene tipos de datos no admitidos."
        )


class AIPolicyService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def get(
        self,
        policy_id: UUID,
    ) -> AIPolicy:
        policy = self.db.get(
            AIPolicy,
            policy_id,
        )

        if policy is None:
            raise AIPolicyViolationError(
                "Política de IA inexistente."
            )

        return policy

    def approve(
        self,
        actor_id: UUID,
        data: AIPolicyCreate,
    ) -> AIPolicy:
        now = utc_now()

        if data.valid_until and data.valid_until <= now:
            raise AIConfigurationError(
                "La vigencia debe ser posterior "
                "a la fecha de aprobación."
            )

        supported = PROCESS_FIELDS[
            data.process_type
        ]

        if not data.allowed_fields.issubset(supported):
            raise AIPolicyViolationError(
                "La política contiene campos incompatibles "
                "con el proceso académico."
            )

        code = POLICY_CODES[
            data.process_type
        ].value

        version = next_version(
            self.db,
            AIPolicy,
            code,
        )

        record = AIPolicyRecord(
            code=code,
            version=version,
            process_type=data.process_type.value,
            allow_cloud=data.allow_cloud,
            allowed_fields=sorted(
                field.value
                for field in data.allowed_fields
            ),
            filter_version=data.filter_version,
            approved_at=now,
            valid_until=data.valid_until,
        )

        policy = AIPolicy(
            **record.model_dump()
        )

        self.db.add(policy)
        self.db.flush()

        record_change(self.db, actor_id, policy, "policy.approved")

        return policy

    def latest_approved(
        self,
        process_type: AIProcessType,
    ) -> AIPolicy | None:
        now = utc_now()

        code = POLICY_CODES[
            process_type
        ].value

        statement = (
            select(AIPolicy)
            .where(
                AIPolicy.code == code,
                AIPolicy.process_type == process_type.value,
                AIPolicy.approved_at <= now,
            )
            .order_by(
                AIPolicy.version.desc()
            )
            .limit(1)
        )

        return self.db.scalar(statement)

    def current(
        self,
        process_type: AIProcessType,
    ) -> AIPolicy:
        policy = self.latest_approved(
            process_type
        )

        if policy is None:
            raise AIPolicyViolationError(
                "No existe una política institucional aprobada."
            )

        if (
            policy.valid_until is not None
            and policy.valid_until <= utc_now()
        ):
            raise AIPolicyViolationError(
                "La última política institucional ha expirado."
            )

        return policy

    def history(
        self,
        process_type: AIProcessType,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[AIPolicyRead]:
        statement = (
            select(AIPolicy)
            .where(
                AIPolicy.process_type == process_type.value
            )
            .order_by(
                AIPolicy.version.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            AIPolicyRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]

    def authorize_fields(
        self,
        process_type: AIProcessType,
        destination: AIExecutionMode,
        fields: frozenset[AIAllowedField],
    ) -> AIPrivacyAuthorization:
        policy = self.current(process_type)

        if not self.settings.ai_enabled:
            raise AIPolicyViolationError(
                "El procesamiento de IA está deshabilitado."
            )

        if not fields:
            raise AIPolicyViolationError(
                "No existen campos para autorizar."
            )

        try:
            allowed = frozenset(
                AIAllowedField(field)
                for field in policy.allowed_fields
            )

        except (TypeError, ValueError) as error:
            raise AIPolicyViolationError(
                "La política contiene campos inválidos."
            ) from error

        permitted = (
            allowed
            & PROCESS_FIELDS[process_type]
        )

        if not fields.issubset(permitted):
            raise AIPolicyViolationError(
                "La política no autoriza todos "
                "los campos solicitados."
            )

        if destination == AIExecutionMode.CLOUD:
            if not self.settings.cloud_available:
                raise AIPolicyViolationError(
                    "El procesamiento cloud no está habilitado."
                )

            if not policy.allow_cloud:
                raise AIPolicyViolationError(
                    "La política prohíbe el envío a la nube."
                )

            if not self.settings.ai_anonymize_inputs:
                raise AIPolicyViolationError(
                    "Se requiere anonimización de entradas."
                )

        elif not self.settings.local_available:
            raise AIPolicyViolationError(
                "El procesamiento local está deshabilitado."
            )

        return AIPrivacyAuthorization(
            policy_id=policy.id,
            policy_version=policy.version,
            process_type=process_type,
            destination=destination,
            decision=AIRoutingDecision.ALLOW,
            reason=AIPrivacyReason.AUTHORIZED,
            filter_version=policy.filter_version,
            authorized_fields=fields,
            authorized_at=utc_now(),
        )

    def validate_payload(
        self,
        authorization: AIPrivacyAuthorization,
        payload: AISanitizedPayload,
    ) -> dict:
        current_policy = self.current(
            authorization.process_type
        )

        if current_policy.id != authorization.policy_id:
            raise AIPolicyViolationError(
                "La política cambió después de la autorización."
            )

        if payload.filter_version != authorization.filter_version:
            raise AIPolicyViolationError(
                "La versión del filtro de privacidad "
                "no coincide con la política."
            )

        expected = {
            field.value
            for field in authorization.authorized_fields
        }

        received = set(payload.fields)

        if received != expected:
            raise AIPolicyViolationError(
                "El contenido no coincide con los "
                "campos autorizados."
            )

        reject_restricted_fields(payload.fields)

        return payload.model_dump(
            mode="json"
        )["fields"]
