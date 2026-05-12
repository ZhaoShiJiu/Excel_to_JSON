from excel.sheet_context import Cell
from parsers.header_parser import parse_header_row
from utils.text_normalizer import normalize_text
from utils.regex_patterns import BLOCK_TITLE_PATTERN, is_placeholder
from utils.logger import get_logger

logger = get_logger()


def parse_table_block(
    rows: list[list[Cell]],
    start_row: int,
    end_row: int,
    synonyms: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    """Parse a table block into a list of dictionaries.

    Flow:
    1. Find header row (first row after block title with "序号" or field names)
    2. Parse header → canonical column names
    3. Read data rows until empty row or next block
    4. Convert each row to dict using header columns as keys
    """
    if start_row > len(rows):
        return []

    # Step 1: Find header row
    header_row_idx = start_row
    header_cells_raw = []

    for offset in range(min(3, end_row - start_row + 1)):
        candidate_idx = start_row + offset
        if candidate_idx > len(rows):
            break
        row = rows[candidate_idx - 1]
        row_text = " ".join(
            str(c.value) for c in row if c.value is not None
        )
        if "序号" in row_text or "序号" in row_text:
            header_row_idx = candidate_idx
            header_cells_raw = [c.value for c in row]
            break

    if not header_cells_raw and start_row <= len(rows):
        # Fallback: use first row as header
        header_row_idx = start_row
        header_cells_raw = [c.value for c in rows[start_row - 1]]

    # Step 2: Parse header
    columns = parse_header_row(header_cells_raw, synonyms)
    if not columns:
        logger.warning(f"No valid columns found for table block at row {start_row}")
        return []

    # Step 3: Read data rows
    data_start = header_row_idx + 1
    records: list[dict[str, str]] = []

    for row_idx in range(data_start, end_row + 1):
        if row_idx > len(rows):
            break
        row = rows[row_idx - 1]
        values = [normalize_text(c.value) for c in row]

        # Stop at empty rows (end of table)
        non_empty = [v for v in values if v and not is_placeholder(v)]
        if not non_empty:
            continue

        # Stop if this looks like a new block title
        first_val = ""
        for c in row:
            first_val = normalize_text(c.value)
            if first_val:
                break
        # Check if first cell is a block title (Chinese-starting, ends with number or section keyword)
        if first_val and BLOCK_TITLE_PATTERN.match(first_val):
            break

        # Build record dict
        record: dict[str, str] = {}
        for idx, col_name in enumerate(columns):
            if idx < len(values) and values[idx]:
                record[col_name] = values[idx]

        if record:
            records.append(record)

    logger.debug(
        f"Table parser: {len(records)} records from rows {data_start}-{end_row} "
        f"(columns: {columns})"
    )
    return records
