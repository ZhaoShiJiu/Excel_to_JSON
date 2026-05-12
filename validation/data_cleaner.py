from utils.text_normalizer import normalize_text, normalize_date
from utils.regex_patterns import is_placeholder
from utils.logger import get_logger

logger = get_logger()


def clean_record(record: dict[str, str]) -> dict[str, str]:
    """Clean a single record: strip whitespace, normalize dates, remove placeholders."""
    cleaned: dict[str, str] = {}

    for key, value in record.items():
        clean_key = normalize_text(key)
        clean_val = normalize_text(value)

        # Skip placeholder values
        if is_placeholder(clean_val):
            continue

        # Normalize date fields
        if "日期" in clean_key or "时间" in clean_key:
            clean_val = normalize_date(clean_val)

        cleaned[clean_key] = clean_val

    return cleaned


def clean_kv_dict(data: dict[str, str]) -> dict[str, str]:
    """Clean a key-value dictionary."""
    return clean_record(data)


def clean_table_records(records: list[dict[str, str]]) -> list[dict[str, str]]:
    """Clean a list of table records."""
    return [clean_record(r) for r in records if clean_record(r)]


def clean_all(sections: dict) -> dict:
    """Clean all sections in a parsed JSON."""
    result = {}
    for key, value in sections.items():
        if isinstance(value, dict):
            result[key] = clean_kv_dict(value)
        elif isinstance(value, list):
            result[key] = clean_table_records(value)
        else:
            result[key] = value
    logger.debug(f"Data cleaner: processed {len(sections)} sections")
    return result
