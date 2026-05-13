from dataclasses import dataclass, field
from enum import Enum, auto
from excel.sheet_context import Cell, SheetContext
from analyzer.sheet_analyzer import DataRegion
from utils.regex_patterns import BLOCK_TITLE_PATTERN, TABLE_HEADER_PATTERN, chinese_ratio, is_placeholder
from utils.text_normalizer import normalize_text
from utils.logger import get_logger

logger = get_logger()


class BlockType(Enum):
    KV = auto()      # Key-value pairs (e.g., business license info)
    TABLE = auto()   # Tabular data (e.g., shareholders, staff)
    UNKNOWN = auto()


@dataclass
class Block:
    """A detected block within a sheet."""
    name: str
    start_row: int
    end_row: int
    type: BlockType
    header_row: int | None = None  # For TABLE blocks, the header row index


def detect_blocks(sheet: SheetContext, region: DataRegion) -> list[Block]:
    """Split a sheet's data region into semantic blocks.

    Detection algorithm:
    1. Scan each row in the data region
    2. A row matching BLOCK_TITLE_PATTERN is a candidate block boundary
    3. Check the NEXT row to determine block type:
       - Contains "序号" → TABLE
       - Contains continuous Chinese field names → KV
    4. A block extends until the next block title or end of data region
    """
    rows = list(sheet.iter_rows())
    blocks: list[Block] = []
    current_block_start: int | None = None
    current_block_name: str = ""
    current_block_type: BlockType = BlockType.UNKNOWN

    def finalize_block(end_row: int):
        nonlocal current_block_start, current_block_name, current_block_type
        if current_block_start is not None:
            blocks.append(Block(
                name=current_block_name,
                start_row=current_block_start,
                end_row=end_row,
                type=current_block_type,
                header_row=current_block_start + 1 if current_block_type == BlockType.TABLE else None,
            ))
            current_block_start = None
            current_block_name = ""
            current_block_type = BlockType.UNKNOWN

    for row_idx in range(region.first_data_row, region.last_data_row + 1):
        if row_idx > len(rows):
            break
        row = rows[row_idx - 1]

        # Get first cell text as potential title
        first_cell_text = ""
        for c in row:
            text = normalize_text(c.value)
            if text:
                first_cell_text = text
                break

        if not first_cell_text:
            continue

        # Skip disclaimers / boilerplate (long text, or contains keywords)
        if _is_disclaimer(first_cell_text):
            continue

        # Check if this looks like a block title
        is_title = _is_block_title(first_cell_text, row_idx, rows)

        if is_title:
            # Finalize previous block
            finalize_block(row_idx - 1)

            current_block_start = row_idx
            current_block_name = first_cell_text

            # Determine block type by examining the next row
            current_block_type = _classify_block_type(row_idx, rows)
            logger.debug(
                f"Block detected: '{current_block_name}' at row {row_idx}, "
                f"type={current_block_type.name}"
            )

    # Finalize last block
    finalize_block(region.last_data_row)

    logger.info(
        f"Sheet '{sheet.name}': detected {len(blocks)} block(s): "
        + ", ".join(f"'{b.name}'({b.type.name})" for b in blocks)
    )
    return blocks


def _is_block_title(
    text: str, row_idx: int, rows: list[list[Cell]],
) -> bool:
    """Check if a row looks like a block/section title."""
    # Must match the block title pattern
    if not BLOCK_TITLE_PATTERN.match(text):
        return False

    # Must have reasonable Chinese ratio
    if chinese_ratio(text) < 0.3:
        return False

    # Block title rows have few non-empty cells (title + optional count).
    # Rows with many cells are data rows, not titles.
    current_row = rows[row_idx - 1]
    non_empty_in_row = sum(
        1 for c in current_row
        if c.value is not None and normalize_text(c.value)
    )
    if non_empty_in_row > 3:
        return False

    # Look ahead up to 5 rows to find a non-empty row with field/data content.
    # Some sheets (e.g., 经营风险) have empty rows between block titles and data.
    found_content_row = False
    for lookahead in range(5):
        next_idx = row_idx + lookahead
        if next_idx >= len(rows):
            break
        next_row = rows[next_idx]
        next_text = " ".join(
            normalize_text(c.value) for c in next_row
            if c.value is not None and normalize_text(c.value)
        )
        if not next_text.strip():
            continue
        # Found a non-empty row — check if it has Chinese content or "序号"
        if chinese_ratio(next_text) >= 0.2 or "序号" in next_text:
            found_content_row = True
            break

    if not found_content_row:
        return False

    return True


def _classify_block_type(
    title_row_idx: int, rows: list[list[Cell]],
) -> BlockType:
    """Determine block type by examining the row after the title."""
    if title_row_idx >= len(rows):
        return BlockType.UNKNOWN

    next_row = rows[title_row_idx]  # 0-indexed → next row after title
    next_text = " ".join(
        normalize_text(c.value) for c in next_row
        if c.value is not None and normalize_text(c.value)
    )

    # Table blocks have "序号" in the header row
    if TABLE_HEADER_PATTERN.search(next_text):
        return BlockType.TABLE

    # If the row after the title is all-labels (every cell looks like
    # a Chinese field name with no value-like content), this block may
    # be a complex table/layout — mark as UNKNOWN so fallback parsing
    # can try both KV and TABLE strategies.
    if _row_is_all_labels(next_row):
        return BlockType.UNKNOWN

    # KV blocks have multiple Chinese field names side by side (key value)
    # or the row is mostly Chinese (field names)
    if chinese_ratio(next_text) >= 0.4:
        return BlockType.KV

    return BlockType.KV  # default for Chinese documents


def _row_is_all_labels(row: list[Cell]) -> bool:
    """Check if every non-empty cell in a row looks like a field label.

    A cell is label-like if it: has no digits, no value markers (万元, %, dates),
    is short (< 15 chars), and Chinese-dominant.
    Returns True only if there are at least 2 non-empty cells and ALL of them
    are label-like — this distinguishes label-only header rows from real KV data.
    """
    non_empty = [
        normalize_text(c.value)
        for c in row
        if c.value is not None and normalize_text(c.value)
    ]
    if len(non_empty) < 3:
        return False

    for text in non_empty:
        # Has digits → value, not label
        if any(ch.isdigit() for ch in text):
            return False
        # Has value markers → value, not label
        if any(kw in text for kw in ("万", "元", "%", "年", "月", "日")):
            return False
        # Long text → value (address, description), not label
        if len(text) > 15:
            return False
        # Must be Chinese-dominant to be a label
        if chinese_ratio(text) < 0.4:
            return False

    return True


def _is_disclaimer(text: str) -> bool:
    """Check if text is a disclaimer/boilerplate rather than a real block title."""
    # Too long to be a block title (real titles are < 50 chars)
    if len(text) > 50:
        return True
    # Contains disclaimer keywords
    disclaimers = ["声明", "免责", "www.", "http", "联系电话"]
    for kw in disclaimers:
        if kw in text:
            return True
    return False
