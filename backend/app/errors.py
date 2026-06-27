import re


def sanitize_error(error: object) -> str:
    text = str(error)
    text = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "sk-***", text)
    text = re.sub(r"(?i)(api[_ -]?key(?: provided)?:?\s*)[A-Za-z0-9_\-]{8,}", r"\1***", text)
    return text
