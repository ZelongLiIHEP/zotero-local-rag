from dataclasses import dataclass


@dataclass(frozen=True)
class PageText:
    page: int
    text: str


def chunk_pages(pages: list[PageText], target_chars: int, overlap_chars: int) -> list[dict]:
    chunks: list[dict] = []
    for page in pages:
        text = normalize_text(page.text)
        if not text:
            continue
        start = 0
        chunk_index = 0
        while start < len(text):
            end = min(len(text), start + target_chars)
            if end < len(text):
                boundary = max(text.rfind("\n", start, end), text.rfind(". ", start, end), text.rfind("。", start, end))
                if boundary > start + target_chars // 2:
                    end = boundary + 1
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({"page": page.page, "chunk_index": chunk_index, "text": chunk_text})
                chunk_index += 1
            if end >= len(text):
                break
            start = max(end - overlap_chars, start + 1)
    return chunks


def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.replace("\x00", " ").splitlines()]
    return "\n".join(line for line in lines if line)

