"""Extractor local de etiquetas. No ejecuta instrucciones del PDF."""

import re
import unicodedata

from src.tools.extract_pdf import extract_pdf

LABELS = {
    "nombres y apellidos completos": "full_name",
    "nombre del estudiante": "full_name",
    "correo electronico": "email",
    "correo institucional": "email",
    "carrera": "program",
    "modalidad": "mode",
    "malla": "plan",
    "titulo": "title",
    "titulo de la propuesta": "title",
    "problematica": "problem_statement",
    "contexto de aplicacion": "application_context",
    "objetivo general": "general_objective",
    "objetivos especificos": "specific_objectives",
    "dominio de conocimiento": "domain",
    "provincia": "province",
    "canton": "canton",
    "parroquia": "parish",
    "docente": None,
    "tutor": None,
    "director": None,
    "localidad": None,
    "firma": None,
    "referencias": None,
}


def norm(value):
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKD", value.casefold())
            if not unicodedata.combining(c)
        ).split()
    )


def parse_pages(pages, email):
    # Se aceptan etiquetas al comienzo de una línea, no menciones dentro de un párrafo.
    values = {}
    conflicts = set()
    for n, page in enumerate(pages, 1):
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            label, sep, value = re.sub(r"^\d{1,2}[.)]\s*", "", line).partition(":")
            key = LABELS.get(norm(re.sub(r"\s*\*?\s*\d{0,2}\.?\s*$", "", label)))
            if not key:
                continue
            value = value.strip()
            if not value and i + 1 < len(lines):
                candidate = lines[i + 1]
                if ":" not in candidate and norm(candidate) not in LABELS:
                    value = candidate
            if not value or len(value) > 2000:
                continue
            if key in values and norm(values[key]["value"]) != norm(value):
                conflicts.add(key)
            else:
                values[key] = {"value": value, "page": n}
    address = values.pop("email", None)
    mismatch = bool(address and address["value"].lower() != email.lower())
    if mismatch or "email" in conflicts:
        return {"review_identity": True, "suggestions": {}, "conflicts": ["email"]}
    for key in conflicts:
        values.pop(key, None)
    if not address:
        values.pop("full_name", None)
    return {
        "review_identity": False,
        "suggestions": values,
        "conflicts": sorted(conflicts),
    }


def extract(content, max_pages, email):
    # Ruta nativa aislada. No enviar nombres ni texto a un proveedor externo.
    engine, pages = extract_pdf(content, max_pages)
    result = parse_pages([p.text for p in pages], email)
    result["pages_without_text"] = [p.number for p in pages if not p.text.strip()]
    return engine, result
