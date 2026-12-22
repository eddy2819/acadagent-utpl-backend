"""Trusted approval of sanitized academic content."""

import hashlib
import json
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from src.enums import AIProcessType


def payload_fingerprint(
    *,
    process_type: AIProcessType,
    filter_version: str,
    fields: dict,
) -> str:
    document = {
        "process_type": process_type.value,
        "filter_version": filter_version,
        "fields": fields,
    }

    serialized = json.dumps(
        document,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


class ContentApproval(Protocol):
    def is_approved(
        self,
        *,
        process_type: AIProcessType,
        filter_version: str,
        fields: dict,
        policy_id: UUID | None = None,
    ) -> bool:
        ...


@dataclass(frozen=True, slots=True)
class ApprovedContentRegistry:
    fingerprints: frozenset[str] = frozenset()

    def is_approved(
        self,
        *,
        process_type: AIProcessType,
        filter_version: str,
        fields: dict,
        policy_id: UUID | None = None,
    ) -> bool:
        fingerprint = payload_fingerprint(
            process_type=process_type,
            filter_version=filter_version,
            fields=fields,
        )

        return fingerprint in self.fingerprints
