from io import BytesIO
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class InvalidPdfError(Exception):
    pass


class PdfTooLargeError(Exception):
    pass


def read_and_validate_pdf(
    stream: BinaryIO,
    max_bytes: int,
    max_pages: int,
) -> bytes:
    stream.seek(0)
    content = stream.read(max_bytes + 1)

    if not content:
        raise InvalidPdfError("El archivo está vacío.")

    if len(content) > max_bytes:
        raise PdfTooLargeError("El archivo supera el tamaño máximo permitido.")

    # No confiamos únicamente en la extensión o el MIME del cliente.
    if not content.startswith(b"%PDF-"):
        raise InvalidPdfError("El archivo no tiene una cabecera PDF válida.")

    try:
        reader = PdfReader(BytesIO(content), strict=False)

        if reader.is_encrypted:
            raise InvalidPdfError(
                "Para esta demo, sube un PDF sin cifrado ni contraseña."
            )

        page_count = len(reader.pages)

        if page_count == 0:
            raise InvalidPdfError("El PDF no contiene páginas.")

        if page_count > max_pages:
            raise InvalidPdfError(f"El PDF supera el máximo de {max_pages} páginas.")

    except (PyPdfError, ValueError, OSError, EOFError) as error:
        raise InvalidPdfError("No se pudo abrir la estructura del PDF.") from error

    return content
