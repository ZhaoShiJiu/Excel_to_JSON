from pathlib import Path
import yaml
from utils.logger import get_logger

logger = get_logger()


class BlockMapper:
    """Map Chinese block names to JSON keys using configuration."""

    def __init__(self, mapping_path: Path):
        self.mapping: dict[str, str] = {}
        self._load(mapping_path)

    def _load(self, path: Path) -> None:
        if not path.exists():
            logger.warning(f"Block mapping file not found: {path}")
            return
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if isinstance(data, dict):
                self.mapping = {k: v for k, v in data.items() if v}
        logger.debug(f"Loaded {len(self.mapping)} block mappings")

    def map(self, block_name: str) -> str | None:
        """Get the JSON key for a block name. Returns None if not mapped."""
        # 1. Exact match
        if block_name in self.mapping:
            return self.mapping[block_name]

        # 2. Normalize: strip trailing numbers and parenthesized counts
        import re
        clean = re.sub(r"\s*[（(][^)）]*[)）]", "", block_name)  # remove (XXX)
        clean = re.sub(r"\s*\d+$", "", clean).strip()            # remove trailing digits

        if clean in self.mapping:
            logger.debug(f"Stripped match: '{block_name}' → '{self.mapping[clean]}' (via '{clean}')")
            return self.mapping[clean]

        # 3. Fuzzy prefix — block name must start with the mapping key
        best_match = None
        best_len = 0
        for cn_name, json_key in self.mapping.items():
            if len(cn_name) <= 2:
                continue  # skip very short keys (too ambiguous)
            if clean.startswith(cn_name) and len(cn_name) > best_len:
                best_match = json_key
                best_len = len(cn_name)

        if best_match and best_len >= 3:
            logger.debug(f"Fuzzy match: '{block_name}' → '{best_match}' (best_len={best_len})")
            return best_match

        logger.debug(f"No mapping found for block: '{block_name}'")
        return None

    def reverse_map(self, json_key: str) -> str | None:
        """Get the Chinese block name for a JSON key."""
        for cn, jk in self.mapping.items():
            if jk == json_key:
                return cn
        return None
