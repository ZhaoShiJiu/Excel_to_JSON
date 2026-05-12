import re
from pathlib import Path
from typing import Any
import yaml
from utils.logger import get_logger

logger = get_logger()


class SchemaValidator:
    """Validate parsed data against field rules. Non-fatal — logs errors only."""

    def __init__(self, rules_path: Path):
        self.rules: dict[str, dict] = {}
        self.errors: list[str] = []
        self._load(rules_path)

    def _load(self, path: Path) -> None:
        if not path.exists():
            logger.warning(f"Field rules file not found: {path}")
            return
        with open(path, "r", encoding="utf-8") as f:
            self.rules = yaml.safe_load(f) or {}
        logger.debug(f"Loaded validation rules for: {list(self.rules.keys())}")

    def validate(self, json_key: str, data: Any) -> list[str]:
        """Validate data for a given JSON key. Returns list of error messages."""
        errors: list[str] = []
        rules = self.rules.get(json_key)
        if not rules:
            return errors

        if isinstance(data, dict):
            errors.extend(self._validate_record(json_key, data, rules))
        elif isinstance(data, list):
            for idx, record in enumerate(data):
                errors.extend(self._validate_record(f"{json_key}[{idx}]", record, rules))

        self.errors.extend(errors)
        return errors

    def _validate_record(
        self, context: str, record: dict[str, str], rules: dict,
    ) -> list[str]:
        errors: list[str] = []

        # Check required fields
        for field in rules.get("required", []):
            if field not in record or not record.get(field):
                errors.append(f"[{context}] 缺少必填字段: {field}")

        # Check field types
        type_rules = rules.get("types", {})
        for field, expected_type in type_rules.items():
            value = record.get(field, "")
            if not value:
                continue
            if expected_type == "numeric":
                if not _is_numeric(value):
                    errors.append(f"[{context}] 字段'{field}'应为数字，实际值: {value}")
            elif expected_type == "date":
                if not _is_date(value):
                    errors.append(f"[{context}] 字段'{field}'应为日期，实际值: {value}")

        return errors

    def report(self) -> None:
        """Log a summary of validation results."""
        if not self.errors:
            logger.info("Validation: 全部通过")
        else:
            logger.warning(f"Validation: {len(self.errors)} 个问题")
            for err in self.errors[:20]:  # Limit output
                logger.warning(f"  {err}")
            if len(self.errors) > 20:
                logger.warning(f"  ... 还有 {len(self.errors) - 20} 个问题未显示")


def _is_numeric(value: str) -> bool:
    """Check if string value looks like a number."""
    cleaned = value.replace(",", "").replace("，", "").replace(" ", "")
    cleaned = re.sub(r"[万元亿%％]$", "", cleaned)
    try:
        float(cleaned)
        return True
    except ValueError:
        return False


def _is_date(value: str) -> bool:
    """Check if string value looks like a date."""
    return bool(re.search(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}", value))
