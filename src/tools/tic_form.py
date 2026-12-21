"""Extractor local de etiquetas. No ejecuta instrucciones del PDF."""

import re
import unicodedata
from typing import TypedDict

from src.tools.extract_pdf import extract_pdf


class FieldSuggestion(TypedDict):
    """Sugerencia extraída de un campo del formulario."""

    value: str
    page: int


LABELS = {
    # Identificación del estudiante
    "nombres y apellidos completos": "full_name",
    "nombre del estudiante": "full_name",
    "correo electronico": "email",
    "correo institucional": "email",
    "correo del estudiante": "email",
    "correo electronico del estudiante": "email",

    # Información académica
    "carrera": "program",
    "modalidad": "mode",
    "malla": "plan",
    "plan de estudios": "plan",

    # Información de la propuesta
    "titulo": "title",
    "titulo de la propuesta": "title",
    "titulo de la propuesta de tic": "title",
    "titulo del proyecto": "title",
    "titulo del tt/tic": "title",
    "titulo del tic/tt": "title",
    "nombre de la propuesta": "title",
    "problematica": "problem_statement",
    "problematica a abordar": "problem_statement",
    "descripcion de la problematica": "problem_statement",
    "planteamiento del problema": "problem_statement",
    "problema": "problem_statement",
    "contexto": "application_context",
    "contexto de aplicacion": "application_context",
    "contexto de la aplicacion": "application_context",
    "objetivo general": "general_objective",
    "objetivos especificos": "specific_objectives",
    "dominio de conocimiento": "domain",
    "dominio academico": "domain",
    "dominio": "domain",

    # Ubicación
    "localidad": "locality",
    "provincia": "province",
    "canton": "canton",
    "parroquia": "parish",

    # Etiquetas que delimitan otras secciones
    "docente": None,
    "tutor": None,
    "director": None,
    "firma": None,
    "referencias": None,
}


EMAIL = re.compile(
    r"[^\s@<>:,;]+@[^\s@<>:,;]+\.[^\s@<>:,;]+"
)


# Instrucciones generadas por los formularios.
HINT = re.compile(
    r"(?:respuesta (?:necesaria|obligatoria|opcional)|"
    r"texto de (?:una sola linea|varias lineas)|"
    r"opcion (?:unica|multiple))"
    r"(?:\.\s*(?:texto de (?:una sola linea|varias lineas)|"
    r"opcion (?:unica|multiple)))?\.?"
)


MULTILINE_KEYS = {
    "title",
    "problem_statement",
    "application_context",
    "general_objective",
    "specific_objectives",
}

STAFF = {
    "docente",
    "tutor",
    "director",
    "datos del tutor",
    "datos del docente",
    "datos del director",
}


STUDENT = {
    "datos del estudiante",
    "datos del solicitante",
    "nombre del estudiante",
    "correo del estudiante",
    "correo electronico del estudiante",
}


def norm(value: str) -> str:
    """Normaliza etiquetas eliminando tildes y espacios adicionales."""

    return " ".join(
        "".join(
            character
            for character in unicodedata.normalize(
                "NFKD",
                value.casefold(),
            )
            if not unicodedata.combining(character)
        ).split()
    )


def split_label(line: str) -> tuple[str, str]:
    """Separa la etiqueta del valor y elimina la numeración."""

    line = re.sub(
        r"^\d{1,3}[.)]\s*",
        "",
        line,
    )

    label, _, value = line.partition(":")

    label = re.sub(
        r"\s*\([^)]*\)?\s*$",
        "",
        label,
    )

    label = re.sub(
        r"\s*\*?\s*\d{0,2}\.?\s*$",
        "",
        label,
    )

    return norm(label), value.strip()


def parse_pages(pages, email: str) -> dict:
    """Extrae sugerencias y detecta inconsistencias de identidad."""

    values: dict[str, FieldSuggestion] = {}
    conflicts = set()
    addresses = set()

    staff = False

    for n, page in enumerate(pages, 1):

        lines = [
            line.strip()
            for line in page.splitlines()
            if line.strip()
        ]

        for i, line in enumerate(lines):

            label, value = split_label(line)

            # Identificar secciones correspondientes al personal.
            if label in STAFF:
                staff = True
                continue

            # Volver a la sección del estudiante.
            if label in STUDENT:
                staff = False

            key = LABELS.get(label)

            if not key:
                continue

            # Evitar confundir datos del tutor con los del estudiante.
            if staff and key in {"email", "full_name"}:
                continue

            # Buscar la respuesta omitiendo instrucciones del formulario.
            if not value or HINT.fullmatch(norm(value)):
                value = ""

            if not value or key in MULTILINE_KEYS:
                collected = [value] if value else []
                limit = 30 if key in MULTILINE_KEYS else (15 if key == "domain" else 5)

                for candidate in lines[i + 1:i + 1 + limit]:
                    # Ignorar instrucciones del formulario y cierres de paréntesis de la pregunta.
                    if HINT.fullmatch(norm(candidate)) or (
                        not collected
                        and candidate.rstrip().endswith(")")
                        and "(" not in candidate
                    ):
                        continue

                    next_label, _ = split_label(candidate)

                    # Detenerse si comienza otro campo o sección.
                    if (
                        next_label in LABELS
                        or next_label in STAFF | STUDENT
                    ):
                        break

                    # Para dominio de conocimiento, buscar la opción marcada con (X).
                    if key == "domain":
                        selected = re.match(r"^\([xX]\)\s*(.+)$", candidate)
                        if selected:
                            collected = [selected.group(1).strip()]
                            break
                        if re.match(r"^\(\s*\)\s*", candidate):
                            continue

                    # Evitar capturar otras preguntas numeradas (excepto objetivos específicos).
                    if key != "specific_objectives" and re.match(
                        r"^\d{1,3}[.)]\s+[^:]+:",
                        candidate,
                    ):
                        break

                    collected.append(candidate)

                    if key not in MULTILINE_KEYS:
                        break

                separator = "\n" if key == "specific_objectives" else " "
                value = separator.join(collected).strip()

            if not value or len(value) > 2000:
                continue

            # Extraer provincia, cantón y parroquia desde "Localidad".
            if key == "locality":
                loc_patterns = {
                    "province": r"provincia\s+(?:de\s+)?([^,]+)",
                    "canton": r"cant[oó]n\s+([^,]+)",
                    "parish": r"parroquia\s+(?:(?:urbana|rural)\s+)?([^,]+)",
                }
                for loc_key, pattern in loc_patterns.items():
                    match = re.search(pattern, value, re.IGNORECASE)
                    if match:
                        loc_val = match.group(1).strip()
                        if (
                            loc_key in values
                            and norm(values[loc_key]["value"]) != norm(loc_val)
                        ):
                            conflicts.add(loc_key)
                        else:
                            values.setdefault(
                                loc_key,
                                {"value": loc_val, "page": n},
                            )
                continue

            # Validación específica de correos electrónicos.
            if key == "email":

                for address in re.split(r"[,;\s]+", value):

                    if (
                        EMAIL.fullmatch(address)
                        and ":" not in value
                    ):
                        addresses.add(address.casefold())

                continue

            # Detectar contradicciones en otros campos.
            if (
                key in values
                and norm(values[key]["value"]) != norm(value)
            ):
                conflicts.add(key)

            else:
                values.setdefault(
                    key,
                    {
                        "value": value,
                        "page": n,
                    },
                )

    # Comparar con el correo de la cuenta autenticada.
    account_email = email.strip().casefold()

    multiple_emails = len(addresses) > 1

    email_mismatch = bool(
        addresses and account_email not in addresses
    )

    # Bloquear sugerencias ante inconsistencias de identidad.
    if multiple_emails or email_mismatch:
        return {
            "review_identity": True,
            "suggestions": {},
            "conflicts": (
                ["email"] if multiple_emails else []
            ),
        }

    # Evitar sugerir identidad sin un correo identificado.
    if not addresses:
        values.pop("full_name", None)

    # Descartar campos con valores contradictorios.
    for key in conflicts:
        values.pop(key, None)

    return {
        "review_identity": False,
        "suggestions": values,
        "conflicts": sorted(conflicts),
    }


def extract(
    content: bytes,
    max_pages: int,
    email: str,
):
    """Extrae información localmente sin proveedores externos."""

    engine, pages = extract_pdf(
        content,
        max_pages,
    )

    result = parse_pages(
        [page.text for page in pages],
        email,
    )

    result["pages_without_text"] = [
        page.number
        for page in pages
        if not page.text.strip()
    ]

    return engine, result
