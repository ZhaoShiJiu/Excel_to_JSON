from pathlib import Path
from openpyxl import load_workbook
from excel.sheet_context import SheetContext
from utils.logger import get_logger

logger = get_logger()


def load_excel_streaming(filepath: Path) -> list[SheetContext]:
    """Load Excel and extract sheet data with merged cell support.

    Uses a single-pass approach with normal mode (not read_only):
      - Many exported Excel files (e.g., from qcc.com) use formatting
        that breaks openpyxl's read_only parser.
      - Enterprise credit reports are typically < 10K rows, so
        normal-mode loading is perfectly adequate.

    Row iteration via iter_rows(values_only=True) remains memory-efficient
    as only one row is materialized at a time.
    """
    logger.info(f"Opening Excel: {filepath}")

    wb = load_workbook(filepath, read_only=False, data_only=True)

    sheets: list[SheetContext] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]

        # Read merged cell ranges
        merged_ranges = []
        for mr in ws.merged_cells.ranges:
            merged_ranges.append((mr.min_row, mr.min_col, mr.max_row, mr.max_col))

        # Read all rows
        rows = []
        for row in ws.iter_rows(values_only=True):
            rows.append(tuple(row))

        if not rows:
            logger.debug(f"Sheet '{sheet_name}' is empty, skipping")
            continue

        ctx = SheetContext(
            name=sheet_name,
            _rows=rows,
            merged_ranges=merged_ranges,
        )
        sheets.append(ctx)
        logger.debug(
            f"Loaded sheet '{sheet_name}': {len(rows)} rows, "
            f"{len(merged_ranges)} merged ranges"
        )

    wb.close()
    logger.info(f"Loaded {len(sheets)} sheet(s)")
    return sheets
