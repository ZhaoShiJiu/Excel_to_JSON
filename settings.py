from pathlib import Path
from pydantic import BaseModel


class Settings(BaseModel):
    """Global configuration. Override via constructor or env vars."""

    # Paths
    project_root: Path = Path(__file__).parent
    config_dir: Path = Path("config")
    input_dir: Path = Path("input")
    output_dir: Path = Path("output")
    log_dir: Path = Path("output/logs")

    # Config files
    block_mapping_file: str = "block_mapping.yaml"
    field_rules_file: str = "field_rules.yaml"
    synonyms_file: str = "synonyms.yaml"

    # Processing
    encoding: str = "utf-8"
    analysis_sample_rows: int = 30  # rows scanned to find data region
    min_chinese_ratio: float = 0.3  # threshold for "text-dense" row detection

    # Output
    output_json: str = "company.json"
    checkpoint_file: str = "checkpoint.json"
    pretty_json: bool = True

    @property
    def block_mapping_path(self) -> Path:
        return self.config_dir / self.block_mapping_file

    @property
    def field_rules_path(self) -> Path:
        return self.config_dir / self.field_rules_file

    @property
    def synonyms_path(self) -> Path:
        return self.config_dir / self.synonyms_file


settings = Settings()
