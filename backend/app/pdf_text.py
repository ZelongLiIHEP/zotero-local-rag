from pathlib import Path

from .chunking import PageText


def extract_pdf_pages(path: Path) -> list[PageText]:
    try:
        return _extract_with_pymupdf(path)
    except Exception:
        return _extract_with_pypdf(path)


def _extract_with_pymupdf(path: Path) -> list[PageText]:
    import fitz

    pages: list[PageText] = []
    with fitz.open(path) as doc:
        for index, page in enumerate(doc):
            pages.append(PageText(page=index + 1, text=page.get_text("text") or ""))
    return pages


def _extract_with_pypdf(path: Path) -> list[PageText]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return [PageText(page=index + 1, text=page.extract_text() or "") for index, page in enumerate(reader.pages)]

