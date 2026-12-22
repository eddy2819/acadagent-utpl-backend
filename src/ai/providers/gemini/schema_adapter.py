"""Convert academic JSON schemas to Gemini-compatible schemas."""

from copy import deepcopy
from typing import Any

from src.ai.exceptions import AIConfigurationError
from src.services.ai.template_service import (
    validate_json_schema,
)


class GeminiSchemaAdapter:
    MAX_DEPTH = 20

    SUPPORTED_TYPES = frozenset(
        {
            "object",
            "array",
            "string",
            "integer",
            "number",
            "boolean",
            "null",
        }
    )

    SUPPORTED_KEYWORDS = frozenset(
        {
            "type",
            "title",
            "description",
            "enum",
            "minimum",
            "maximum",
            "minItems",
            "maxItems",
            "required",
            "properties",
            "items",
            "additionalProperties",
            "anyOf",
        }
    )

    LOCAL_VALIDATION_KEYWORDS = frozenset(
        {
            "$schema",
            "$id",
            "$comment",
            "examples",
            "default",
            "minLength",
            "maxLength",
            "minProperties",
            "maxProperties",
            "uniqueItems",
            "pattern",
            "format",
            "readOnly",
            "writeOnly",
            "deprecated",
        }
    )

    def build_response_format(
        self,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        converted = self.convert(schema)

        return {
            "type": "text",
            "mime_type": "application/json",
            "schema": converted,
        }

    def convert(
        self,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        validate_json_schema(schema)

        original = deepcopy(schema)

        converted = self._convert_node(
            node=original,
            root=original,
            depth=0,
            references=frozenset(),
        )

        if converted.get("type") != "object":
            raise AIConfigurationError(
                "La respuesta estructurada debe ser un objeto."
            )

        return converted

    def _convert_node(
        self,
        *,
        node: dict[str, Any],
        root: dict[str, Any],
        depth: int,
        references: frozenset[str],
    ) -> dict[str, Any]:
        if depth > self.MAX_DEPTH:
            raise AIConfigurationError(
                "El esquema supera la profundidad permitida."
            )

        if not isinstance(node, dict):
            raise AIConfigurationError(
                "Se esperaba un objeto JSON Schema."
            )

        if "$ref" in node:
            reference = node["$ref"]

            if reference in references:
                raise AIConfigurationError(
                    "El esquema contiene referencias circulares."
                )

            if set(node) - {"$ref", "title", "description"}:
                raise AIConfigurationError(
                    "La referencia contiene restricciones "
                    "adicionales no compatibles."
                )

            resolved = self._resolve_reference(
                root,
                reference,
            )

            result = self._convert_node(
                node=resolved,
                root=root,
                depth=depth + 1,
                references=references | {reference},
            )

            for key in ("title", "description"):
                if key in node:
                    result[key] = node[key]

            return result

        result: dict[str, Any] = {}

        for key, value in node.items():
            if key in {"$defs", "definitions"}:
                continue

            if key in self.LOCAL_VALIDATION_KEYWORDS:
                continue

            if key == "const":
                if "enum" in node:
                    raise AIConfigurationError(
                        "No se admite combinar const y enum."
                    )

                result["enum"] = [value]
                continue

            if key not in self.SUPPORTED_KEYWORDS:
                raise AIConfigurationError(
                    f"Restricción JSON Schema incompatible: {key}."
                )

            if key == "type":
                self._validate_type(value)
                result[key] = value

            elif key == "properties":
                result[key] = {
                    name: self._convert_node(
                        node=child,
                        root=root,
                        depth=depth + 1,
                        references=references,
                    )
                    for name, child in value.items()
                }

            elif key == "items":
                result[key] = self._convert_node(
                    node=value,
                    root=root,
                    depth=depth + 1,
                    references=references,
                )

            elif key == "anyOf":
                result[key] = [
                    self._convert_node(
                        node=child,
                        root=root,
                        depth=depth + 1,
                        references=references,
                    )
                    for child in value
                ]

            elif key == "additionalProperties":
                if isinstance(value, bool):
                    result[key] = value
                else:
                    result[key] = self._convert_node(
                        node=value,
                        root=root,
                        depth=depth + 1,
                        references=references,
                    )

            else:
                result[key] = value

        return result

    def _validate_type(
        self,
        value: str | list[str],
    ) -> None:
        types = value if isinstance(value, list) else [value]

        if not types or any(
            item not in self.SUPPORTED_TYPES
            for item in types
        ):
            raise AIConfigurationError(
                "El esquema contiene un tipo no compatible."
            )

    @staticmethod
    def _resolve_reference(
        root: dict[str, Any],
        reference: str,
    ) -> dict[str, Any]:
        if not reference.startswith("#/"):
            raise AIConfigurationError(
                "Solo se permiten referencias JSON internas."
            )

        current: Any = root

        for part in reference[2:].split("/"):
            key = part.replace("~1", "/").replace("~0", "~")

            if not isinstance(current, dict) or key not in current:
                raise AIConfigurationError(
                    "Referencia JSON Schema inexistente."
                )

            current = current[key]

        if not isinstance(current, dict):
            raise AIConfigurationError(
                "La referencia debe apuntar a un objeto."
            )

        return current
