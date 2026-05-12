from pathlib import Path
import yaml
from utils.logger import get_logger

logger = get_logger()


class RowTransformer:
    """Apply field name synonym mappings to normalize field names."""

    def __init__(self, synonyms_path: Path):
        self.synonyms: dict[str, str] = {}
        self._load(synonyms_path)

    def _load(self, path: Path) -> None:
        if not path.exists():
            logger.warning(f"Synonyms file not found: {path}")
            return
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if isinstance(data, dict):
                self.synonyms = {k: v for k, v in data.items() if v}
        logger.debug(f"Loaded {len(self.synonyms)} field synonyms")

    def transform_record(self, record: dict[str, str]) -> dict[str, str]:
        """Normalize field names in a record using synonym mapping."""
        transformed: dict[str, str] = {}
        for key, value in record.items():
            canonical = self.synonyms.get(key, key)
            transformed[canonical] = value
        return transformed

    def transform_list(self, records: list[dict[str, str]]) -> list[dict[str, str]]:
        """Transform a list of records."""
        return [self.transform_record(r) for r in records]

    def transform_dict(self, data: dict[str, str]) -> dict[str, str]:
        """Transform a KV dict."""
        return self.transform_record(data)
