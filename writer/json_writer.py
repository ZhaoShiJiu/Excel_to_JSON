import json
from pathlib import Path
from utils.logger import get_logger

logger = get_logger()


class StreamingJSONWriter:
    """Write JSON incrementally — avoids loading entire structure in memory.

    Strategy for a single file:
        1. Open file, write "{"
        2. For each section, write '"key": value,' (streaming)
        3. Write closing "}"
    """

    def __init__(self, output_path: Path, pretty: bool = True):
        self.output_path = output_path
        self.pretty = pretty
        self._file = None
        self._section_count = 0

    def open(self) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.output_path, "w", encoding="utf-8")
        self._file.write("{")
        if self.pretty:
            self._file.write("\n")
        self._section_count = 0
        logger.debug(f"Opened JSON output: {self.output_path}")

    def write_section(self, key: str, data: object) -> None:
        """Write a top-level section to the JSON file."""
        if self._file is None:
            raise RuntimeError("Writer not opened. Call open() first.")

        if self._section_count > 0:
            self._file.write(",")
            if self.pretty:
                self._file.write("\n")

        indent = 2 if self.pretty else 0
        serialized = json.dumps(
            {key: data},
            ensure_ascii=False,
            indent=indent,
            default=str,
        )
        # Strip the outer { and } from {"key": data}
        inner = serialized.strip()
        if inner.startswith("{") and inner.endswith("}"):
            inner = inner[1:-1].rstrip()
        if self.pretty:
            self._file.write("  ")
        self._file.write(inner)
        self._section_count += 1

    def close(self) -> None:
        """Finalize and close the JSON file."""
        if self._file is None:
            return
        if self.pretty:
            self._file.write("\n")
        self._file.write("}")
        if self.pretty:
            self._file.write("\n")
        self._file.close()
        self._file = None
        logger.info(f"JSON written: {self.output_path} ({self._section_count} sections)")

    def write_all(self, data: dict) -> None:
        """Convenience: write all sections at once."""
        self.open()
        for key, value in data.items():
            self.write_section(key, value)
        self.close()
