"""Cifrado de respuestas restringidas. La clave se proporciona fuera de PostgreSQL."""

import base64
import os
from uuid import UUID

from Crypto.Cipher import AES

from src.schemas.tic_restricted_answer import TicRestrictedAnswerCreate
from src.services.proposal_validation.common import TicError

KEY_VERSION = "v1"


def _key() -> bytes:
    try:
        key = base64.b64decode(os.environ.get("TIC_PROFILE_KEY", ""), validate=True)
        if len(key) == 32:
            return key
    except ValueError:
        pass
    raise TicError(
        "profile_key_unavailable",
        "Cifrado de respuestas restringidas sin configurar.",
        503,
    )


def encrypt(profile_id: UUID, data: dict) -> bytes:
    nonce = os.urandom(12)
    cipher = AES.new(_key(), AES.MODE_GCM, nonce=nonce)
    cipher.update(profile_id.bytes)
    content = (
        TicRestrictedAnswerCreate.model_validate(data)
        .model_dump_json(exclude_none=True)
        .encode()
    )
    encrypted, tag = cipher.encrypt_and_digest(content)
    return nonce + tag + encrypted


def decrypt(row) -> dict:
    data = row.protected_answers
    if row.key_version == KEY_VERSION:
        try:
            cipher = AES.new(_key(), AES.MODE_GCM, nonce=data[:12])
            cipher.update(row.profile_id.bytes)
            raw = cipher.decrypt_and_verify(data[28:], data[12:28])
            return TicRestrictedAnswerCreate.model_validate_json(raw).model_dump(
                exclude_none=True
            )
        except ValueError:
            pass
    raise TicError(
        "profile_decryption_failed",
        "No se pudieron verificar las respuestas restringidas.",
        503,
    )
