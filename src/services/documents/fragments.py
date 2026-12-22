"""Page-local splitting with offsets in normalized text and a UTF-8 budget."""

import json
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field

from src.ai.exceptions import OllamaContextError
from src.enums import AIAllowedField
from src.schemas.syllabus_extraction import PageFragment

PREPROCESSING_VERSION = "academic-pages-v1"


def normalize_page(text: str) -> str:
    text = unicodedata.normalize("NFC", text.replace("\x00", ""))
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


@dataclass(frozen=True, slots=True)
class Fragment:
    start: int
    data: PageFragment = field(repr=False)


def split_page(
    page: int, text: str, key: AIAllowedField, budget: int, overlap: int = 100
) -> Iterator[Fragment]:
    """Measure the same JSON escaping and envelope used by AITemplateService."""
    envelope = json.dumps({key.value: {"page": page, "text": ""}}, ensure_ascii=False)
    available = budget - len(envelope.encode())
    if available < 64 or overlap < 0:
        raise OllamaContextError("El presupuesto documental es insuficiente.")
    start = 0
    while start < len(text):
        low, high = start, min(start + available, len(text))
        while low < high:
            mid = (low + high + 1) // 2
            length = len(json.dumps(text[start:mid], ensure_ascii=False).encode()) - 2
            if length <= available:
                low = mid
            else:
                high = mid - 1
        end = low
        if end < len(text):
            for sep in ("\n", ". ", " "):
                boundary = text.rfind(sep, start + (end - start) // 2, end)
                if boundary >= 0:
                    end = boundary + len(sep)
                    break
        yield Fragment(start, PageFragment(page=page, text=text[start:end]))
        if end == len(text):
            break
        start = end - min(overlap, (end - start) // 3)
