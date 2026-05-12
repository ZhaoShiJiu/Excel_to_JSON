from utils.text_normalizer import normalize_text
from utils.regex_patterns import is_placeholder
from utils.logger import get_logger

logger = get_logger()


def parse_header_row(
    cells: list, synonyms: dict[str, str] | None = None,
) -> list[str]:
    """Parse a header row into a list of canonical column names.

    Args:
        cells: List of cell values from the header row
        synonyms: Dict mapping raw field names → canonical field names

    Returns:
        List of normalized column names in order
    """
    columns = []
    for cell in cells:
        raw = normalize_text(cell)
        if not raw or is_placeholder(raw):
            columns.append("")
            continue

        # Apply synonym mapping
        if synonyms and raw in synonyms:
            columns.append(synonyms[raw])
        else:
            columns.append(raw)

    # Filter out fully empty headers
    result = [c for c in columns if c]
    if not result:
        logger.warning("Header row parsed to empty column list")

    return columns
