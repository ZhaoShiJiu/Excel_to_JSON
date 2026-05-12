import json
from pathlib import Path
from utils.logger import get_logger

logger = get_logger()


class CheckpointManager:
    """Manage checkpoint/resume: track which sheets have been processed."""

    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.data: dict = {"file": "", "finished_sheets": []}
        self._load()

    def _load(self) -> None:
        if self.filepath.exists():
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                logger.debug(
                    f"Loaded checkpoint: {len(self.data.get('finished_sheets', []))} "
                    f"finished sheet(s)"
                )
            except (json.JSONDecodeError, KeyError):
                logger.warning("Corrupted checkpoint file, starting fresh")
                self.data = {"file": "", "finished_sheets": []}

    def save(self) -> None:
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        logger.debug(f"Checkpoint saved: {self.data['finished_sheets']}")

    def is_sheet_done(self, sheet_name: str) -> bool:
        return sheet_name in self.data.get("finished_sheets", [])

    def mark_sheet_done(self, sheet_name: str) -> None:
        if sheet_name not in self.data["finished_sheets"]:
            self.data["finished_sheets"].append(sheet_name)
            self.save()

    def set_file(self, filename: str) -> None:
        self.data["file"] = filename
        self.save()

    def reset(self) -> None:
        self.data = {"file": "", "finished_sheets": []}
        if self.filepath.exists():
            self.filepath.unlink()
