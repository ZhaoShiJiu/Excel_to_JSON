import re
import unicodedata
from utils.regex_patterns import WHITESPACE_PATTERN, DATE_PATTERN

# Unicode bidi control characters that corrupt text matching
_BIDI_RE = re.compile(
    r"[‎‏‪‫‬‭‮﻿]"
)


def strip_bidi(text: str) -> str:
    """Remove Unicode bidirectional control characters."""
    return _BIDI_RE.sub("", text)


def normalize_text(value) -> str:
    """Clean cell value: strip bidi chars, collapse whitespace, handle None."""
    if value is None:
        return ""
    text = str(value)
    text = strip_bidi(text)
    text = unicodedata.normalize("NFKC", text)
    text = WHITESPACE_PATTERN.sub(" ", text).strip()
    return text


def normalize_date(text: str) -> str:
    """Convert various Chinese date formats to ISO YYYY-MM-DD."""
    if not text:
        return ""
    m = DATE_PATTERN.search(text)
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return text
