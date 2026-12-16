"""Ejecutar el analizador nativo fuera del proceso de FastAPI."""

import os
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from threading import BoundedSemaphore

from pydantic import TypeAdapter, ValidationError

from src.core.exceptions import AppError
from src.schemas.document_extraction import ExtractedPage

_slots = BoundedSemaphore(1)
_worker = Path(__file__).with_name("docling_worker.py")
_pages = TypeAdapter(list[ExtractedPage])


class ParserBusy(AppError):
    code = "parser_busy"
    detail = "El procesador documental está ocupado. Vuelve a intentarlo."
    status_code = 503


class ParserUnavailable(AppError):
    code = "parser_unavailable"
    detail = "Docling Parse no está disponible."
    status_code = 503


class ParserTimeout(AppError):
    code = "parser_timeout"
    detail = "El PDF excedió el tiempo de análisis."
    status_code = 504


class ExtractionFailed(AppError):
    code = "pdf_extraction_failed"
    detail = "No se pudo extraer el PDF completo dentro de los límites establecidos."
    status_code = 422


def extract_pdf(content: bytes, max_pages: int) -> tuple[str, list[ExtractedPage]]:
    if not _slots.acquire(blocking=False):
        raise ParserBusy()
    try:
        engine_version = version("docling-parse")
        env = {
            k: os.environ[k]
            for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP")
            if k in os.environ
        }
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", HOME="/tmp")
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(_worker), str(max_pages)],
            input=content,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=60,
            check=False,
        )
        if result.returncode:
            raise ExtractionFailed()
        pages = _pages.validate_json(result.stdout)
        if (
            not pages
            or len(pages) > max_pages
            or any(page.number != i for i, page in enumerate(pages, 1))
        ):
            raise ExtractionFailed()
        return engine_version, pages
    except subprocess.TimeoutExpired:
        raise ParserTimeout() from None
    except (OSError, PackageNotFoundError):
        raise ParserUnavailable() from None
    except ValidationError:
        raise ExtractionFailed() from None
    finally:
        _slots.release()
