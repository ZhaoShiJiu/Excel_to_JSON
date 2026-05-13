from pathlib import Path
from settings import Settings
from excel.loader import load_excel
from excel.merged_cell_handler import MergedCellExpander
from analyzer.sheet_analyzer import analyze_sheet
from analyzer.block_detector import detect_blocks, BlockType
from parsers.kv_block_parser import parse_kv_block
from parsers.table_block_parser import parse_table_block
from transform.block_mapper import BlockMapper
from transform.row_transformer import RowTransformer
from transform.json_builder import JSONBuilder
from validation.data_cleaner import clean_all
from validation.schema_validator import SchemaValidator
from writer.checkpoint import CheckpointManager
from writer.json_writer import StreamingJSONWriter
from utils.logger import setup_logger, get_logger


class TaskManager:
    """Main orchestrator: wires all layers and controls execution flow.

    Flow:
        for each sheet:
            if checkpoint done → skip
            analyze → detect blocks → parse → transform → validate → write
            update checkpoint
    """

    def __init__(self, settings: Settings, verbose: bool = False):
        self.settings = settings
        self.logger = setup_logger(settings.log_dir, verbose=verbose)
        self.merged_expander = MergedCellExpander()

        # Config-driven components
        self.block_mapper = BlockMapper(settings.block_mapping_path)
        self.row_transformer = RowTransformer(settings.synonyms_path)
        self.json_builder = JSONBuilder(self.block_mapper, self.row_transformer)
        self.validator = SchemaValidator(settings.field_rules_path)

    def run(self, input_path: Path, output_name: str | None = None) -> Path:
        """Execute full pipeline on an Excel file. Returns output JSON path.

        Args:
            input_path: Path to the input Excel file.
            output_name: Output JSON filename (e.g., '先正达集团.json').
                         If None, derived from input filename.
        """
        logger = get_logger()

        if not input_path.exists():
            logger.error(f"File not found: {input_path}")
            raise FileNotFoundError(f"File not found: {input_path}")

        # Derive output filename from input
        if output_name is None:
            output_name = input_path.stem + ".json"

        # Checkpoint (per-file)
        checkpoint_name = f".checkpoint_{input_path.stem}.json"
        checkpoint = CheckpointManager(
            self.settings.output_dir / checkpoint_name
        )
        checkpoint.set_file(input_path.name)

        # Load Excel
        sheets = load_excel(input_path)
        if not sheets:
            logger.warning("No sheets found in workbook")
            return self.settings.output_dir / output_name

        # Output writer
        output_path = self.settings.output_dir / output_name

        # Write JSON incrementally: one section per sheet
        # Since multi-sheet data goes into one JSON, we accumulate in memory
        # (per-section, not entire file) and write at the end
        all_sections: dict = {}

        for sheet in sheets:
            if checkpoint.is_sheet_done(sheet.name):
                logger.info(f"Sheet '{sheet.name}' — already processed, skipping")
                continue

            logger.info(f"Processing sheet: '{sheet.name}'")

            # Step 1: Expand merged cells
            sheet = self.merged_expander.expand(sheet)

            # Step 2: Analyze — find data region
            region = analyze_sheet(sheet, self.settings.analysis_sample_rows)
            if region.total_rows <= 0:
                logger.info(f"Sheet '{sheet.name}' has no data, skipping")
                checkpoint.mark_sheet_done(sheet.name)
                continue

            # Step 3: Detect blocks
            blocks = detect_blocks(sheet, region)
            if not blocks:
                logger.info(f"Sheet '{sheet.name}' — no blocks detected, skipping")
                checkpoint.mark_sheet_done(sheet.name)
                continue

            # Step 4: Parse each block
            rows = list(sheet.iter_rows())
            parsed_blocks: list[tuple[str, object]] = []

            for block in blocks:
                logger.debug(f"Parsing block: '{block.name}' ({block.type.name})")

                if block.type == BlockType.KV:
                    data = parse_kv_block(rows, block.start_row, block.end_row)
                elif block.type == BlockType.TABLE:
                    data = parse_table_block(
                        rows, block.start_row, block.end_row,
                        synonyms=self.row_transformer.synonyms,
                    )
                else:
                    # Try KV first, fall back to table
                    data = parse_kv_block(rows, block.start_row, block.end_row)
                    if len(data) <= 2:
                        data = parse_table_block(
                            rows, block.start_row, block.end_row,
                            synonyms=self.row_transformer.synonyms,
                        )

                parsed_blocks.append((block.name, data))

            # Step 5: Build JSON structure
            sheet_json = self.json_builder.build(sheet.name, parsed_blocks)

            # Step 6: Clean data
            sheet_json = clean_all(sheet_json)

            # Step 7: Validate (non-fatal)
            for key, data in sheet_json.items():
                self.validator.validate(key, data)

            # Merge into all sections (merge dicts, extend lists)
            for key, data in sheet_json.items():
                if key in all_sections:
                    existing = all_sections[key]
                    if isinstance(existing, dict) and isinstance(data, dict):
                        merged = dict(existing)
                        merged.update(data)
                        all_sections[key] = merged
                    elif isinstance(existing, list) and isinstance(data, list):
                        all_sections[key] = existing + data
                    else:
                        # Type mismatch — prefer non-empty data
                        existing_empty = (isinstance(existing, dict) and len(existing) == 0) or (isinstance(existing, list) and len(existing) == 0)
                        new_empty = (isinstance(data, dict) and len(data) == 0) or (isinstance(data, list) and len(data) == 0)
                        if existing_empty and not new_empty:
                            all_sections[key] = data
                        elif new_empty and not existing_empty:
                            pass  # keep existing non-empty data
                        else:
                            all_sections[key] = data
                else:
                    all_sections[key] = data

            # Mark done
            checkpoint.mark_sheet_done(sheet.name)
            logger.info(f"Sheet '{sheet.name}' — done")

        # Report validation
        self.validator.report()

        # Write final JSON
        writer = StreamingJSONWriter(output_path, pretty=self.settings.pretty_json)
        writer.write_all(all_sections)

        # Clean up checkpoint on full success
        if len(checkpoint.data.get("finished_sheets", [])) == len(sheets):
            logger.info("All sheets processed, clearing checkpoint")
            checkpoint.reset()

        return output_path
