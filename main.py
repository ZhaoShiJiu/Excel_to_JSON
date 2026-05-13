"""Excel to JSON -- Enterprise Credit Report Semi-Structured Converter

Excel-to-JSON converter with block detection for
semi-structured enterprise credit reports.
"""

import time
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich import box

from settings import settings
from orchestrator.task_manager import TaskManager

app = typer.Typer(
    name="excel2json",
    help="Convert semi-structured Excel (enterprise credit reports) to structured JSON",
    add_completion=False,
)
console = Console()


@app.command()
def run(
    input_file: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=True,
            dir_okay=False,
            help="Input Excel file path (.xlsx)",
        ),
    ],
    output_path: Annotated[
        Path | None,
        typer.Option(
            "--output", "-o",
            help="Output JSON file path (default: output/<input_name>.json)",
        ),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed logs"),
    ] = False,
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Ignore checkpoint, force re-process all sheets"),
    ] = False,
):
    """Convert Excel enterprise credit report to JSON format."""
    _print_banner()

    # Determine output filename
    if output_path:
        output_dir = output_path.parent
        output_name = output_path.name
    else:
        output_dir = settings.output_dir
        output_name = input_file.stem + ".json"

    settings.output_dir = Path(output_dir)
    settings.log_dir = settings.output_dir / "logs"

    # Display input info
    info_table = Table(box=box.ROUNDED, show_header=False, padding=(0, 2))
    info_table.add_column("Key", style="cyan")
    info_table.add_column("Value", style="white")
    info_table.add_row("Input File", str(input_file))
    info_table.add_row("Output File", str((settings.output_dir / output_name).resolve()))
    info_table.add_row("Log Dir", str(settings.log_dir.resolve()))
    console.print(info_table)

    # Reset checkpoint if forced
    if force:
        for cp_file in settings.output_dir.glob(f".checkpoint_{input_file.stem}*.json"):
            cp_file.unlink()
            console.print("[yellow][!] Checkpoint cleared[/yellow]")

    # Run
    start_time = time.perf_counter()
    try:
        with Progress(
            SpinnerColumn("dots"),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=40),
            TextColumn("[cyan]{task.completed}/{task.total}"),
            console=console,
        ) as progress:

            task_id = progress.add_task("[cyan]Processing...", total=100)

            manager = TaskManager(settings, verbose=verbose)
            progress.update(task_id, advance=20, description="[cyan]Loading Excel file...")
            result_path = manager.run(input_file, output_name=output_name)
            progress.update(task_id, completed=100, description="[green][OK] Done")

    except FileNotFoundError as e:
        console.print(f"[red][FAIL] File not found: {e}[/red]")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[red][FAIL] Processing failed: {e}[/red]")
        if verbose:
            console.print_exception()
        raise typer.Exit(code=1)

    elapsed = time.perf_counter() - start_time

    # Success summary
    console.print()
    _print_result(result_path, elapsed)


@app.command()
def validate(
    input_file: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=True,
            dir_okay=False,
            help="Input JSON file path",
        ),
    ],
):
    """Validate generated JSON file structure."""
    import json

    console.print(Panel.fit(
        "[bold cyan]JSON Structure Validation[/bold cyan]",
        border_style="cyan",
    ))

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        console.print(f"[red][FAIL] JSON parse error: {e}[/red]")
        raise typer.Exit(code=1)

    sections = Table(title="JSON Structure Overview", box=box.ROUNDED)
    sections.add_column("Field (JSON Key)", style="cyan")
    sections.add_column("Type", style="yellow")
    sections.add_column("Records", style="green", justify="right")

    for key, value in data.items():
        if isinstance(value, dict):
            sections.add_row(key, "KV (key-value)", str(len(value)))
        elif isinstance(value, list):
            sections.add_row(key, "LIST (array)", str(len(value)))
        else:
            sections.add_row(key, type(value).__name__, "1")

    console.print(sections)
    console.print(f"\n[green][OK] Valid JSON with {len(data)} top-level fields[/green]")


@app.command()
def resume():
    """Show current checkpoint status."""
    from writer.checkpoint import CheckpointManager

    cp_files = sorted(settings.output_dir.glob(".checkpoint_*.json"))
    if not cp_files:
        console.print("[yellow][!] No checkpoints found. No files have been processed yet.[/yellow]")
        return

    for cp_path in cp_files:
        cpm = CheckpointManager(cp_path)
        data = cpm.data

        table = Table(title=f"Checkpoint: {cp_path.name}", box=box.ROUNDED)
        table.add_column("Item", style="cyan")
        table.add_column("Value", style="white")
        table.add_row("File", data.get("file", "-"))
        table.add_row("Completed Sheets", str(len(data.get("finished_sheets", []))))
        for sheet in data.get("finished_sheets", []):
            table.add_row("  [OK] Done", sheet)
        console.print(table)
        console.print()


@app.command()
def schema():
    """Display current configuration (block mappings, field rules)."""
    import yaml

    # Block mappings
    if settings.block_mapping_path.exists():
        with open(settings.block_mapping_path, "r", encoding="utf-8") as f:
            mapping = yaml.safe_load(f)
        console.print(Panel.fit("[bold]Block Mappings (block_mapping.yaml)[/bold]", border_style="cyan"))
        map_table = Table(box=box.SIMPLE)
        map_table.add_column("Chinese Block Name", style="yellow")
        map_table.add_column("JSON Field", style="green")
        for cn, en in mapping.items():
            map_table.add_row(cn, en)
        console.print(map_table)
        console.print()

    # Field rules
    if settings.field_rules_path.exists():
        with open(settings.field_rules_path, "r", encoding="utf-8") as f:
            rules = yaml.safe_load(f)
        console.print(Panel.fit("[bold]Field Rules (field_rules.yaml)[/bold]", border_style="cyan"))
        rules_table = Table(box=box.SIMPLE)
        rules_table.add_column("Section", style="cyan")
        rules_table.add_column("Required Fields", style="yellow")
        rules_table.add_column("Type Constraints", style="magenta")
        for section, r in rules.items():
            required = ", ".join(r.get("required", []))
            types = ", ".join(f"{k}:{v}" for k, v in r.get("types", {}).items())
            rules_table.add_row(section, required, types)
        console.print(rules_table)


def _print_banner():
    """Print the app banner."""
    console.print()
    console.print(Panel.fit(
        "[bold cyan]Excel -> JSON[/bold cyan]\n"
        "[dim]Enterprise Credit Report Converter[/dim]\n"
        "[dim]Semi-structured docs | Block detection[/dim]",
        border_style="cyan",
    ))
    console.print()


def _print_result(output_path: Path, elapsed: float):
    """Print success summary with file tree."""
    tree = Tree(f"[bold green][OK] Conversion complete ({elapsed:.2f}s)[/bold green]")
    tree.add(f"[cyan]{output_path.name}[/cyan]")
    log_tree = tree.add("[dim]logs/[/dim]")

    log_dir = settings.log_dir
    if log_dir.exists():
        for log_file in sorted(log_dir.glob("*.log")):
            log_tree.add(f"[dim]{log_file.name}[/dim]")

    # Show per-file checkpoints if any exist
    for cp_file in sorted(settings.output_dir.glob(".checkpoint_*.json")):
        tree.add(f"[dim]{cp_file.name} (checkpoint)[/dim]")
        break  # Only show one for brevity

    console.print()
    console.print(Panel(tree, border_style="green", title="Output"))

    # Show JSON preview if file exists
    if output_path.exists():
        try:
            import json
            with open(output_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            preview = Table(title="JSON Content Preview", box=box.ROUNDED)
            preview.add_column("Field", style="cyan")
            preview.add_column("Type", style="yellow")
            preview.add_column("Count", style="green", justify="right")

            for key, value in data.items():
                if isinstance(value, dict):
                    preview.add_row(key, "object", f"{len(value)} fields")
                elif isinstance(value, list):
                    preview.add_row(key, "array", f"{len(value)} records")
                else:
                    preview.add_row(key, type(value).__name__, "1")

            console.print()
            console.print(preview)
        except Exception:
            pass


if __name__ == "__main__":
    app()
