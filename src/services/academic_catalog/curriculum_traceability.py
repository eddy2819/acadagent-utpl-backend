import hashlib
import json

from src.schemas.curriculum import (
    CurriculumDetailRead,
)


def canonical_curriculum(
    curriculum: CurriculumDetailRead,
) -> dict:
    data = curriculum.model_dump(mode="json")

    # La disponibilidad operativa puede cambiar sin
    # modificar la estructura académica.
    data["plan"].pop("is_active", None)

    return data


def calculate_curriculum_hash(
    curriculum: CurriculumDetailRead,
) -> str:
    content = canonical_curriculum(curriculum)

    serialized = json.dumps(
        content,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()
