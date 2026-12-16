"""Proceso efímero para PDF nativos. Recibe solo bytes por stdin."""

import json
import sys
from io import BytesIO

MAX_CHARS = 2_000_000


def main():
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    from docling_parse.pdf_parser import (
        ContentConfig,
        ContentLevel,
        DecodeConfig,
        DoclingPdfParser,
    )

    parser = DoclingPdfParser(loglevel="fatal")
    pdf = parser.load(
        path_or_stream=BytesIO(sys.stdin.buffer.read()),
        decode_config=DecodeConfig(do_sanitization=True, keep_glyphs=False),
        content_config=ContentConfig(
            char_cells_content_level=ContentLevel.SKIP,
            word_cells_content_level=ContentLevel.SKIP,
            line_cells_content_level=ContentLevel.COMPUTE_AND_MATERIALIZE,
            shapes_content_level=ContentLevel.SKIP,
            bitmaps_content_level=ContentLevel.SKIP,
        ),
    )
    pages = []
    total = 0
    for number, page in pdf.iterate_pages():
        text = "\n".join(line.text for line in page.textline_cells).strip()
        total += len(text)
        if total > MAX_CHARS or number > int(sys.argv[1]):
            sys.exit(3)
        pages.append({"number": number, "text": text})
    if not pages or len(pages) != pdf.number_of_pages():
        sys.exit(2)
    print(json.dumps(pages))


if __name__ == "__main__":
    main()
