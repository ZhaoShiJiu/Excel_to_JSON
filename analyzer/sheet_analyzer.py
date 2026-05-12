from dataclasses import dataclass
from excel.sheet_context import SheetContext
from utils.regex_patterns import chinese_ratio, is_placeholder
from utils.logger import get_logger

logger = get_logger()


@dataclass
class DataRegion:
    """The meaningful data area within a sheet, excluding headers/footers/notes."""
    first_data_row: int
    last_data_row: int
    total_rows: int


def analyze_sheet(sheet: SheetContext, sample_rows: int = 30) -> DataRegion:
    """Scan a sheet to find where real data starts and ends.

    Algorithm:
    1. Scan first `sample_rows` rows
    2. Compute "text density" — Chinese character ratio
    3. First row above threshold = first_data_row
    4. Scan from bottom to find last non-empty row
    """
    rows = list(sheet.iter_rows())
    if not rows:
        return DataRegion(first_data_row=1, last_data_row=1, total_rows=0)

    # Phase 1: Find first data row (skip headers like disclaimers)
    first_data = 1
    scan_limit = min(sample_rows, len(rows))

    for i in range(scan_limit):
        row = rows[i]
        combined = " ".join(
            str(c.value) for c in row if c.value is not None
        )
        if not combined.strip():
            continue
        if is_placeholder(combined):
            continue

        ratio = chinese_ratio(combined)
        if ratio >= 0.3:
            first_data = i + 1
            break

    # Phase 2: Find last data row (scan from bottom)
    last_data = len(rows)
    for i in range(len(rows) - 1, max(first_data - 1, 0), -1):
        row = rows[i]
        combined = " ".join(
            str(c.value) for c in row if c.value is not None
        )
        if combined.strip() and not is_placeholder(combined):
            last_data = i + 1
            break

    region = DataRegion(
        first_data_row=first_data,
        last_data_row=last_data,
        total_rows=last_data - first_data + 1,
    )
    logger.debug(
        f"Sheet '{sheet.name}': data region rows {first_data}-{last_data} "
        f"({region.total_rows} rows)"
    )
    return region
