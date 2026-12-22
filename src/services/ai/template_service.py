"""Versioned AI prompt template management."""

import hashlib
import json
from pathlib import Path
from uuid import UUID

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.exceptions import (
    AIConfigurationError,
    AIConfigurationNotFoundError,
)
from src.config import PROJECT_ROOT
from src.models.ai_template import AITemplate
from src.schemas.ai_prompt import (
    AIResolvedTemplate,
    AITemplateCreate,
)
from src.schemas.ai_template import (
    AITemplateRead,
    AITemplateRecord,
)
from src.services.ai.audit import record_change
from src.services.ai.common import (
    ensure_published,
    lock_resource,
    next_version,
    utc_now,
)

PROMPTS_ROOT = (
    PROJECT_ROOT / "src" / "ai" / "prompts"
).resolve()

ALLOWED_EXTENSIONS = frozenset(
    {
        ".md",
        ".txt",
    }
)

MAX_TEMPLATE_BYTES = 262144


def validate_schema_references(
    value: object,
) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"$ref", "$dynamicRef"}:
                if not isinstance(item, str):
                    raise AIConfigurationError(
                        "Referencia JSON Schema inválida."
                    )

                if not item.startswith("#"):
                    raise AIConfigurationError(
                        "Solo se permiten referencias "
                        "internas en JSON Schema."
                    )

            validate_schema_references(item)

    elif isinstance(value, list):
        for item in value:
            validate_schema_references(item)


def validate_json_schema(
    schema: dict,
) -> None:
    if schema.get("type") != "object":
        raise AIConfigurationError(
            "El esquema debe definir un objeto JSON."
        )

    validate_schema_references(schema)

    try:
        Draft202012Validator.check_schema(
            schema
        )

    except SchemaError as error:
        raise AIConfigurationError(
            "La plantilla contiene un JSON Schema inválido."
        ) from error


def validate_payload_schema(
    schema: dict,
    payload: dict,
) -> None:
    validate_json_schema(schema)

    validator = Draft202012Validator(
        schema,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )

    error = next(
        validator.iter_errors(payload),
        None,
    )

    if error is not None:
        raise AIConfigurationError(
            "El contenido no satisface "
            "el esquema de la plantilla."
        )


class AITemplateService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def resolve_path(
        git_path: str,
    ) -> Path:
        relative = Path(git_path)

        if relative.is_absolute() or relative.drive:
            raise AIConfigurationError(
                "La ruta debe ser relativa al proyecto."
            )

        path = (
            PROJECT_ROOT / relative
        ).resolve()

        if not path.is_relative_to(PROMPTS_ROOT):
            raise AIConfigurationError(
                "La plantilla está fuera del directorio autorizado."
            )

        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            raise AIConfigurationError(
                "Formato de plantilla no permitido."
            )

        if not path.is_file():
            raise AIConfigurationNotFoundError(
                "No se encontró el archivo de plantilla."
            )

        return path

    def read_content(
        self,
        git_path: str,
    ) -> tuple[str, str]:
        path = self.resolve_path(git_path)

        with path.open("rb") as file:
            raw = file.read(
                MAX_TEMPLATE_BYTES + 1
            )

        if len(raw) > MAX_TEMPLATE_BYTES:
            raise AIConfigurationError(
                "La plantilla supera el tamaño permitido."
            )

        try:
            content = raw.decode("utf-8")

        except UnicodeDecodeError as error:
            raise AIConfigurationError(
                "La plantilla debe utilizar UTF-8."
            ) from error

        if not content.strip():
            raise AIConfigurationError(
                "La plantilla está vacía."
            )

        digest = hashlib.sha256(
            raw
        ).hexdigest()

        return content, digest

    def get(
        self,
        template_id: UUID,
    ) -> AITemplate:
        template = self.db.get(
            AITemplate,
            template_id,
        )

        if template is None:
            raise AIConfigurationNotFoundError(
                "Plantilla de IA inexistente."
            )

        return template

    def create_version(
        self,
        data: AITemplateCreate,
        *,
        actor_id: UUID | None = None,
    ) -> AITemplate:
        validate_json_schema(data.input_schema)

        validate_json_schema(data.output_schema)

        _, digest = self.read_content(
            data.git_path
        )

        version = next_version(
            self.db,
            AITemplate,
            data.code,
        )

        record = AITemplateRecord(
            code=data.code,
            version=version,
            git_path=data.git_path,
            git_commit=data.git_commit,
            sha256=digest,
            input_schema=data.input_schema,
            output_schema=data.output_schema,
            published_at=None,
        )

        template = AITemplate(
            **record.model_dump()
        )

        self.db.add(template)
        self.db.flush()

        record_change(self.db, actor_id, template, "template.created")
        return template

    def publish(
        self,
        template_id: UUID,
        *,
        actor_id: UUID | None = None,
    ) -> AITemplate:
        template = self.get(template_id)

        lock_resource(
            self.db,
            f"ai_templates:{template.code}",
        )

        self.db.refresh(
            template,
            with_for_update=True,
        )

        if template.published_at is not None:
            return template

        newer = self.db.scalar(
            select(AITemplate.id)
            .where(
                AITemplate.code == template.code,
                AITemplate.version > template.version,
                AITemplate.published_at.is_not(None),
            )
            .limit(1)
        )

        if newer is not None:
            raise AIConfigurationError(
                "Existe una plantilla posterior publicada."
            )

        self.verify_integrity(template)

        validate_json_schema(template.input_schema)

        validate_json_schema(template.output_schema)

        template.published_at = utc_now()

        self.db.flush()

        record_change(self.db, actor_id, template, "template.published")
        return template

    def current(
        self,
        code: str,
    ) -> AITemplate:
        statement = (
            select(AITemplate)
            .where(
                AITemplate.code == code,
                AITemplate.published_at.is_not(None),
                AITemplate.published_at <= utc_now(),
            )
            .order_by(
                AITemplate.version.desc()
            )
            .limit(1)
        )

        template = self.db.scalar(statement)

        if template is None:
            raise AIConfigurationNotFoundError(
                f"No existe una plantilla publicada para {code}."
            )

        return template

    def history(
        self,
        code: str,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[AITemplateRead]:
        statement = (
            select(AITemplate)
            .where(
                AITemplate.code == code
            )
            .order_by(
                AITemplate.version.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            AITemplateRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]

    def verify_integrity(
        self,
        template: AITemplate,
    ) -> str:
        content, digest = self.read_content(
            template.git_path
        )

        if digest != template.sha256:
            raise AIConfigurationError(
                "El contenido de la plantilla cambió "
                "después de registrarse."
            )

        return content

    def resolve(
        self,
        template_id: UUID,
    ) -> AIResolvedTemplate:
        template = self.get(template_id)

        ensure_published(
            template.published_at,
            "La plantilla",
        )

        content = self.verify_integrity(
            template
        )

        return AIResolvedTemplate(
            id=template.id,
            code=template.code,
            version=template.version,
            git_commit=template.git_commit,
            sha256=template.sha256,
            content=content,
            input_schema=template.input_schema,
            output_schema=template.output_schema,
        )

    @staticmethod
    def build_messages(
        template: AIResolvedTemplate,
        payload: dict,
    ) -> list[dict[str, str]]:
        validate_payload_schema(
            template.input_schema,
            payload,
        )

        return [
            {
                "role": "system",
                "content": template.content,
            },
            {
                "role": "user",
                "content": json.dumps(
                    payload,
                    ensure_ascii=False,
                    sort_keys=True,
                    allow_nan=False,
                ),
            },
        ]

    @staticmethod
    def validate_output(
        template: AIResolvedTemplate,
        output: dict,
    ) -> None:
        validate_payload_schema(
            template.output_schema,
            output,
        )
