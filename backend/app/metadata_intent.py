import re
from dataclasses import dataclass


ZH_AUTHOR = "\u4f5c\u8005"
ZH_PUBLISH = "\u53d1\u8868"
ZH_PUBLICATION = "\u51fa\u7248"
ZH_JOURNAL = "\u671f\u520a"
ZH_LITERATURE = "\u6587\u732e"
ZH_PAPER = "\u8bba\u6587"
ZH_ARTICLE = "\u6587\u7ae0"
ZH_YEAR = "\u5e74\u4efd"

METADATA_HINTS = (
    ZH_AUTHOR,
    ZH_PUBLISH,
    ZH_PUBLICATION,
    ZH_JOURNAL,
    ZH_LITERATURE,
    ZH_PAPER,
    ZH_ARTICLE,
    ZH_YEAR,
    "doi",
    "journal",
    "author",
    "publication",
    "published",
    "year",
)


@dataclass(frozen=True)
class MetadataIntent:
    is_metadata: bool
    author: str | None = None
    year: int | None = None
    year_op: str | None = None
    journal: str | None = None


def detect_metadata_intent(question: str) -> MetadataIntent:
    normalized = " ".join(question.strip().split())
    lower = normalized.lower()
    has_hint = any(hint in lower for hint in METADATA_HINTS)
    year, year_op = _extract_year_filter(normalized)
    author = _extract_author(normalized, year)
    journal = _extract_journal(normalized)
    is_metadata = has_hint and bool(author or year or journal or "doi" in lower)
    return MetadataIntent(is_metadata=is_metadata, author=author, year=year, year_op=year_op, journal=journal)


def _extract_year_filter(question: str) -> tuple[int | None, str | None]:
    match = re.search(r"((?:19|20)\d{2})\s*\u5e74?\s*(\u4e4b\u540e|\u4ee5\u540e|\u540e|\u4ee5\u6765|\u8d77|\u53ca\u4ee5\u540e|\u53ca\u4e4b\u540e)", question)
    if match:
        inclusive = {"\u4ee5\u6765", "\u8d77", "\u53ca\u4ee5\u540e", "\u53ca\u4e4b\u540e"}
        return int(match.group(1)), ">=" if match.group(2) in inclusive else ">"

    match = re.search(r"(after|since)\s+((?:19|20)\d{2})", question, re.IGNORECASE)
    if match:
        return int(match.group(2)), ">=" if match.group(1).lower() == "since" else ">"

    match = re.search(r"((?:19|20)\d{2})", question)
    if match:
        return int(match.group(1)), "="

    return None, None


def _extract_author(question: str, year: int | None) -> str | None:
    patterns = [
        r"\u4f5c\u8005\s*[:\uff1a]?\s*([A-Za-z\u4e00-\u9fff .'-]{2,40})",
        r"author\s+([A-Za-z .'-]{2,40}?)(?:\s+publish|\s+published|\s+after|\s+since|\?|$)",
        r"([A-Za-z\u4e00-\u9fff .'-]{2,40})\s*(?:\u5728|\u4e8e)?\s*(?:19|20)\d{2}\s*\u5e74?\s*(?:\u4e4b\u540e|\u4ee5\u540e|\u540e|\u4ee5\u6765|\u8d77|\u53ca\u4ee5\u540e|\u53ca\u4e4b\u540e)",
        r"papers?\s+by\s+([A-Za-z .'-]{2,40})",
        r"articles?\s+by\s+([A-Za-z .'-]{2,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            return _clean_author(match.group(1))

    if year is not None:
        before_year = question.split(str(year), maxsplit=1)[0]
        before_year = re.sub(r"(\u8bf7|\u5e2e\u6211|\u5217\u51fa|\u67e5\u8be2|\u54ea\u4e9b|\u53c2\u4e0e\u53d1\u8868\u7684|\u53d1\u8868\u7684|\u6587\u7ae0|\u8bba\u6587|\u6587\u732e)", " ", before_year)
        candidate = _clean_author(before_year)
        if 1 < len(candidate) <= 40:
            return candidate
    return None


def _extract_journal(question: str) -> str | None:
    match = re.search(r"(?:\u671f\u520a|journal)\s*[:\uff1a]?\s*([A-Za-z0-9\u4e00-\u9fff &.,'-]{2,80})", question, re.IGNORECASE)
    if match:
        return match.group(1).strip(" ?\uff1f\u3002")
    return None


def _clean_author(value: str) -> str:
    value = re.sub(r"(\u67e5\u8be2|\u53c2\u4e0e\u53d1\u8868\u7684|\u53d1\u8868\u7684|\u6587\u7ae0|\u8bba\u6587|\u6587\u732e|after|since|papers?|articles?|by)", " ", value, flags=re.IGNORECASE)
    return " ".join(value.strip(" ?\uff1f\uff0c,\u7684").split())
