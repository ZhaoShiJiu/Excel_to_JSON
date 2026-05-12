from excel.sheet_context import Cell
from utils.text_normalizer import normalize_text
from utils.regex_patterns import is_placeholder
from utils.logger import get_logger

logger = get_logger()


def parse_kv_block(
    rows: list[list[Cell]],
    start_row: int,
    end_row: int,
) -> dict[str, str]:
    """Parse a key-value block into a flat dictionary.

    Supports two layouts:
      1. Simple:   A=Key1  B=Value1
      2. Multi-pair: A=Key1  B=Value1  C=Key2  D=Value2  ...

    Merged cells should already be expanded before calling this.
    """
    result: dict[str, str] = {}

    for row_idx in range(start_row, end_row + 1):
        if row_idx > len(rows):
            break
        row = rows[row_idx - 1]

        # Collect all non-empty cells
        cells = [
            normalize_text(c.value)
            for c in row
            if c.value is not None and normalize_text(c.value)
        ]

        if len(cells) < 2:
            continue

        # Process in pairs: (cells[0], cells[1]), (cells[2], cells[3]), ...
        for i in range(0, len(cells) - 1, 2):
            key = cells[i]
            value = cells[i + 1]

            # Skip if key looks like a block title (not a real field)
            if not key or is_placeholder(key):
                continue
            if is_placeholder(value):
                continue

            # Skip if key looks like a header row rather than a field
            # (field keys are typically 2-8 chars, not long sentences)
            if len(key) > 30:
                continue

            result[key] = value

    logger.debug(
        f"KV parser: extracted {len(result)} key-value pairs "
        f"from rows {start_row}-{end_row}"
    )
    return result
