from excel.sheet_context import SheetContext, Cell
from utils.logger import get_logger

logger = get_logger()


class MergedCellExpander:
    """Fill merged-cell values into all constituent cells.

    In Excel, when cells B2:B5 are merged, only B2 has the value.
    B3,B4,B5 return None. This expander copies the value downward,
    producing a rectangular grid where every cell has the correct value.
    """

    def expand(self, sheet: SheetContext) -> SheetContext:
        if not sheet.merged_ranges:
            return sheet

        # Build a lookup: (row, col) → value to fill
        fill_map: dict[tuple[int, int], str] = {}

        for min_row, min_col, max_row, max_col in sheet.merged_ranges:
            # Find the anchor cell value (top-left of the merge range)
            anchor_value = ""
            for row_data in sheet._rows:
                row_idx = sheet._rows.index(row_data) + 1
                if row_idx == min_row:
                    col_idx = min_col - 1  # 0-indexed
                    if col_idx < len(row_data):
                        val = row_data[col_idx]
                        anchor_value = str(val) if val is not None else ""
                    break

            # Fill all cells in the merge range
            for r in range(min_row, max_row + 1):
                for c in range(min_col, max_col + 1):
                    fill_map[(r, c)] = anchor_value

        # Apply fill values to each row
        new_rows = []
        for row_idx, row_data in enumerate(sheet._rows, start=1):
            new_row = list(row_data)
            for col_idx in range(len(row_data)):
                key = (row_idx, col_idx + 1)
                if key in fill_map:
                    original = new_row[col_idx]
                    if original is None or str(original).strip() == "":
                        new_row[col_idx] = fill_map[key]
            new_rows.append(tuple(new_row))

        sheet._rows = new_rows
        logger.debug(f"MergedCellExpander: filled {len(fill_map)} cells from {len(sheet.merged_ranges)} merge ranges")
        return sheet
