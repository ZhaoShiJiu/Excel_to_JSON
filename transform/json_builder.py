from transform.block_mapper import BlockMapper
from transform.row_transformer import RowTransformer
from utils.logger import get_logger

logger = get_logger()


class JSONBuilder:
    """Build the final JSON structure from parsed blocks.

    Groups parsed block data by their mapped JSON keys and
    assembles the final output dictionary.
    """

    def __init__(self, block_mapper: BlockMapper, row_transformer: RowTransformer):
        self.block_mapper = block_mapper
        self.row_transformer = row_transformer

    def build(
        self,
        sheet_name: str,
        parsed_blocks: list[tuple[str, object]],
    ) -> dict:
        """Assemble parsed blocks into the final JSON structure.

        Args:
            sheet_name: Name of the sheet being processed
            parsed_blocks: List of (block_name, parsed_data) tuples.
                          parsed_data is dict for KV blocks, list[dict] for TABLE blocks.

        Returns:
            dict with structure like {basic_info: {}, shareholders: [], ...}
        """
        result: dict = {}

        for block_name, data in parsed_blocks:
            json_key = self.block_mapper.map(block_name)
            if json_key is None:
                # Use a sanitized version of the block name
                json_key = self._sanitize_key(block_name)
                logger.debug(f"Unmapped block '{block_name}' → key '{json_key}'")

            # Apply field name transformations
            if isinstance(data, dict):
                data = self.row_transformer.transform_dict(data)
            elif isinstance(data, list):
                data = self.row_transformer.transform_list(data)

            # Merge: same key from different blocks → combine
            if json_key in result:
                existing = result[json_key]
                if isinstance(existing, dict) and isinstance(data, dict):
                    # Merge KV dicts (later values take precedence)
                    merged = dict(existing)
                    merged.update(data)
                    result[json_key] = merged
                    logger.debug(f"Merged dict for '{json_key}' ({len(existing)}+{len(data)} fields)")
                elif isinstance(existing, list) and isinstance(data, list):
                    result[json_key] = existing + data
                    logger.debug(f"Concatenated list for '{json_key}' ({len(existing)}+{len(data)} items)")
                else:
                    # Type mismatch — prefer non-empty data
                    existing_empty = (isinstance(existing, dict) and len(existing) == 0) or (isinstance(existing, list) and len(existing) == 0)
                    new_empty = (isinstance(data, dict) and len(data) == 0) or (isinstance(data, list) and len(data) == 0)
                    if existing_empty and not new_empty:
                        result[json_key] = data
                        logger.debug(f"Replaced empty '{json_key}' with non-empty {type(data).__name__}")
                    elif new_empty and not existing_empty:
                        logger.debug(f"Ignored empty data for '{json_key}', keeping non-empty {type(existing).__name__}")
                    else:
                        result[json_key] = data
                        logger.debug(f"Overwriting '{json_key}' (type mismatch, old={type(existing).__name__}, new={type(data).__name__})")
            else:
                result[json_key] = data

        logger.debug(f"Built JSON with keys: {list(result.keys())}")
        return result

    @staticmethod
    def _sanitize_key(name: str) -> str:
        """Convert Chinese block name to a safe JSON key."""
        import re
        # Remove numbers and special chars, keep Chinese/letters
        cleaned = re.sub(r"[^\w一-鿿]", "_", name)
        return cleaned.strip("_").lower() or "unknown"
