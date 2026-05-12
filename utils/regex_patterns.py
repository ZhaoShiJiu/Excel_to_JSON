import re

# Block title: Chinese-starting, with count/条数据 OR ending with section keywords
BLOCK_TITLE_PATTERN = re.compile(
    r"^[一-龥].*(?:\d+|条数据)"          # has number or "条数据"
    r"|"                                 # OR
    r"^[一-龥]+(?:信息|记录|情况|明细|列表|目录)$"  # ends with section keyword
)

# Detect "序号" column in header row → table block
TABLE_HEADER_PATTERN = re.compile(r"序号")

# Cleanup patterns
WHITESPACE_PATTERN = re.compile(r"\s+")
DATE_PATTERN = re.compile(
    r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?"
)
PLACEHOLDER_PATTERNS = [
    re.compile(p)
    for p in [
        r"^暂无[信息数据]*$",
        r"^无$",
        r"^—+$",
        r"^\-+$",
        r"^/$",
    ]
]

# Chinese character ratio
CHINESE_CHAR_PATTERN = re.compile(r"[一-龥]")


def chinese_ratio(text: str) -> float:
    """Ratio of Chinese characters in text."""
    if not text:
        return 0.0
    chinese_chars = len(CHINESE_CHAR_PATTERN.findall(text))
    total = len(text.strip())
    return chinese_chars / total if total > 0 else 0.0


def is_placeholder(text: str) -> bool:
    """Check if text is a placeholder like '暂无信息'."""
    if not text or not text.strip():
        return True
    cleaned = text.strip()
    return any(p.match(cleaned) for p in PLACEHOLDER_PATTERNS)
