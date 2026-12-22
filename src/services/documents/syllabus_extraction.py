"""Validate literal evidence and consolidate a reviewable syllabus draft."""

import re
from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import ValidationError

from src.ai.exceptions import AIOutputValidationError
from src.schemas.syllabus_extraction import (
    AcademicExtraction,
    AcademicFact,
    Evidence,
    FragmentOutput,
    PageFragment,
    SyllabusExtraction,
)
from src.services.documents.fragments import Fragment, normalize_page

HOURS = ("teacher_contact", "practical", "autonomous")
NUMERIC_LABELS = {
    "credits": r"\b(?:cr[eé]ditos?|credits?|ects)\b",
    "teacher_contact": r"\b(?:docen\w*|contacto|acd|teacher contact)\b",
    "practical": r"\b(?:pr[aá]ctic\w*|experimental\w*|ape|laboratorio)\b",
    "autonomous": r"\b(?:aut[oó]nom\w*|aa|independent)\b",
    "total_hours": r"\b(?:total\w*|carga horaria|duraci[oó]n)\b",
}
NUMERIC = tuple(NUMERIC_LABELS)
DATES = ("valid_from", "valid_until")
MULTIPLE = ("minimum_contents", "learning_outcomes", "competencies")
GENERAL = {"course_name", "course_code", *MULTIPLE}


class InvalidEvidence(AIOutputValidationError):
    code = "invalid_document_evidence"


def _validate_value(fact: AcademicFact) -> None:
    value = fact.value
    if not value.strip() or value != value.strip() or value not in fact.quote:
        raise InvalidEvidence("El valor no figura en su cita.")
    if fact.field in NUMERIC:
        if not re.fullmatch(r"[0-9]{1,5}(?:[.,][0-9]{1,3})?", value):
            raise InvalidEvidence("Cantidad académica inválida.")
        if not re.search(
            r"(?<![\w+−-])(?<!\d[.,])" + re.escape(value) + r"(?!\w|[.,]\d)", fact.quote
        ):
            raise InvalidEvidence("La cantidad no coincide con el número citado.")
        if not re.search(NUMERIC_LABELS[fact.field], fact.quote, re.IGNORECASE):
            raise InvalidEvidence("La cantidad requiere una cita con contexto.")
    if fact.field in DATES:
        if date.fromisoformat(value).isoformat() != value:
            raise InvalidEvidence("La fecha no tiene formato ISO.")
    if fact.field in ("course_name", "course_code") and (
        "\n" in value or len(value) > 250
    ):
        raise InvalidEvidence("Identificación de asignatura inválida.")


def verified_facts(
    fragment: PageFragment, output: dict, *, general: bool = False
) -> tuple[AcademicFact, ...]:
    try:
        facts = FragmentOutput.model_validate(output).facts
        for fact in facts:
            if general and fact.field not in GENERAL:
                raise InvalidEvidence("Campo incompatible con la plantilla documental.")
            if fact.page != fragment.page or fact.quote not in fragment.text:
                raise InvalidEvidence(
                    "La cita no pertenece al fragmento de la página indicada."
                )
            _validate_value(fact)
        return facts
    except (ValidationError, ValueError):
        raise InvalidEvidence("Datos académicos inválidos.") from None


def locate(fragment: Fragment, fact: AcademicFact, call_id: UUID) -> Evidence:
    start = fragment.start + fragment.data.text.index(fact.quote)
    return Evidence(
        **fact.model_dump(),
        start=start,
        end=start + len(fact.quote),
        model_call_id=call_id,
    )


def consolidate(document: AcademicExtraction) -> SyllabusExtraction:
    values: dict[str, dict] = {}
    for fact in document.evidence:
        value = fact.value
        if fact.field in NUMERIC:
            parsed = Decimal(value.replace(",", "."))
        elif fact.field in DATES:
            parsed = date.fromisoformat(value)
        else:
            parsed = value
        key = normalize_page(value).casefold() if isinstance(parsed, str) else parsed
        values.setdefault(fact.field, {}).setdefault(key, parsed)

    reasons = []
    if document.pages_without_text:
        reasons.append("pages_without_text")

    def unique(name):
        items = values.get(name, {})
        if len(items) > 1:
            reasons.append(f"conflicting_{name}")
            return None
        return next(iter(items.values()), None)

    for name in (
        "course_name",
        "minimum_contents",
        "learning_outcomes",
        "competencies",
    ):
        if name not in values:
            reasons.append(f"missing_{name}")

    hours = {name: number for name in HOURS if (number := unique(name)) is not None}
    total = unique("total_hours")
    if total is not None and (
        sum(hours.values()) > total
        or (len(hours) == len(HOURS) and sum(hours.values()) != total)
    ):
        reasons.append("inconsistent_hours")

    start, end = unique("valid_from"), unique("valid_until")
    if start and end and start > end:
        reasons.append("invalid_validity_period")
        start = end = None

    name, code, credits = (
        unique("course_name"),
        unique("course_code"),
        unique("credits"),
    )
    return SyllabusExtraction(
        **document.model_dump(),
        course_name=name,
        course_code=code,
        credits=credits,
        **{key: tuple(values.get(key, {}).values()) for key in MULTIPLE},
        hours_by_component=hours,
        total_hours=total,
        valid_from=start,
        valid_until=end,
        review_reasons=tuple(reasons),
    )
