from dataclasses import dataclass, field
from typing import Iterator


@dataclass
class Cell:
    """Represents a single cell with its position."""
    row: int
    col: int
    value: str


@dataclass
class SheetContext:
    """Unified interface for sheet data — streaming-safe."""
    name: str
    _rows: list[tuple] = field(repr=False, default_factory=list)
    merged_ranges: list[tuple[int, int, int, int]] = field(default_factory=list)
    # merged_ranges: list of (min_row, min_col, max_row, max_col)

    def iter_rows(self) -> Iterator[list[Cell]]:
        """Yield one row at a time as Cell objects."""
        for row_idx, row_data in enumerate(self._rows, start=1):
            yield [Cell(row=row_idx, col=col_idx, value=v)
                   for col_idx, v in enumerate(row_data, start=1)]

    def __len__(self) -> int:
        return len(self._rows)

    def __repr__(self) -> str:
        return f"SheetContext(name='{self.name}', rows={len(self._rows)}, merged={len(self.merged_ranges)})"
