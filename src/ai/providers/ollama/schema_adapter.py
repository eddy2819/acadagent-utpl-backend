"""Prepare JSON schemas for Ollama structured outputs."""

import json
from copy import deepcopy

from pydantic import JsonValue

from src.ai.exceptions import AIConfigurationError
from src.services.ai.template_service import (
    validate_json_schema,
)


class OllamaSchemaAdapter:
    MAX_SCHEMA_DEPTH = 20

    MAX_SCHEMA_BYTES = 100_000

    def build(
        self,
        schema: dict[str, JsonValue],
    ) -> dict[str, JsonValue]:
        if not schema:
            raise AIConfigurationError(
                "El esquema de salida está vacío."
            )

        self._validate_depth(
            schema,
            depth=0,
        )

        try:
            serialized = json.dumps(
                schema,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )

        except (
            TypeError,
            ValueError,
            RecursionError,
        ):
            raise AIConfigurationError(
                "El esquema de salida no es serializable."
            ) from None

        if len(serialized.encode("utf-8")) > self.MAX_SCHEMA_BYTES:
            raise AIConfigurationError(
                "El esquema de salida excede "
                "el tamaño permitido."
            )

        validate_json_schema(schema)

        properties = schema.get(
            "properties"
        )

        if not isinstance(properties, dict) or not properties:
            raise AIConfigurationError(
                "El esquema académico debe declarar "
                "propiedades de salida."
            )

        return deepcopy(schema)

    def _validate_depth(
        self,
        value: object,
        *,
        depth: int,
    ) -> None:
        if depth > self.MAX_SCHEMA_DEPTH:
            raise AIConfigurationError(
                "El esquema excede la profundidad permitida."
            )

        if isinstance(value, dict):
            for item in value.values():
                self._validate_depth(
                    item,
                    depth=depth + 1,
                )

        elif isinstance(value, list):
            for item in value:
                self._validate_depth(
                    item,
                    depth=depth + 1,
                )
