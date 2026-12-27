"""Unified CLI for OmniExtract (powered by Typer + Rich)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Ensure project root is importable when invoked directly as `python cli.py`
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractors  # noqa: F401  (registers all built-in plugins)
from core.base import registry
from core.cache import LocalCache
from core.config import Config
from core.exporter import MultiFormatExporter

app = typer.Typer(
    name="omniextract",
    help="OmniExtract — Open-source, modular, free-API-first data extractor.",
    no_args_is_help=True,
)
console = Console()


@app.command("list")
def list_plugins() -> None:
    """List all registered extractor plugins and whether they need an API key."""
    table = Table(title="🧩 OmniExtract Built-in Plugins", header_style="bold cyan")
    table.add_column("ID", style="bold green")
    table.add_column("Category", style="magenta")
    table.add_column("Name", style="white")
    table.add_column("API Key", justify="center")
    for p in registry.list_all():
        key_badge = "[yellow]LLM / Ollama[/yellow]" if p.meta.requires_api_key else "[green]Free (None)[/green]"
        table.add_row(p.meta.id, p.meta.category.value, f"{p.meta.icon} {p.meta.name}", key_badge)
    console.print(table)


@app.command("run")
def run_extractor(
    extractor_id: str = typer.Argument(..., help="Plugin ID (run `omniextract list` to see all)."),
    param: List[str] = typer.Option(
        [],
        "--param",
        "-p",
        help="Plugin parameter as key=value (repeatable), e.g., -p url=https://example.com",
    ),
    formats: str = typer.Option(
        "master_excel,json,markdown",
        "--formats",
        "-f",
        help="Comma-separated export formats: master_excel,individual_excels,csv,json,jsonl,sqlite,markdown",
    ),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="LLM model override (AI extractor only)."),
    api_key: Optional[str] = typer.Option(None, "--api-key", help="API key override (never written to disk)."),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", "-o", help="Output base directory."),
    flat_output: bool = typer.Option(False, "--flat", help="Write files directly into output dir instead of timestamped subfolder."),
) -> None:
    """Run any extractor plugin from the command line."""
    try:
        plugin = registry.get(extractor_id)
    except KeyError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)

    parsed_params: Dict[str, str] = {}
    for entry in param:
        if "=" not in entry:
            console.print(f"[bold red]Invalid --param '{entry}'. Expected key=value.[/bold red]")
            raise typer.Exit(code=1)
        k, v = entry.split("=", 1)
        parsed_params[k.strip()] = v.strip()

    cfg = Config.load(output_dir=output_dir)
    if model:
        cfg.llm_model = model
    if api_key:
        cfg.set_api_key_for_model(cfg.llm_model, api_key)

    console.print(
        Panel(
            f"[bold cyan]{plugin.meta.icon} {plugin.meta.name}[/bold cyan]\n"
            f"[dim]Params: {json.dumps(parsed_params)}[/dim]",
            border_style="bright_blue",
        )
    )

    def _progress(msg: str, frac: float) -> None:
        console.print(f"[dim][{int(frac * 100):3d}%][/dim] {msg}")

    bundle = plugin.run(parsed_params, cfg, progress_callback=_progress)

    export_formats = [f.strip() for f in formats.split(",") if f.strip()]
    run_dir: Optional[Path] = None
    if export_formats and bundle.datasets:
        exporter = MultiFormatExporter(cfg.output_dir)
        run_dir, files = exporter.export_all_requested(
            extracted_data=bundle.datasets,
            export_formats=export_formats,
            source=bundle.source,
            run_prefix=extractor_id,
            use_timestamped_dir=not flat_output,
        )
        bundle.exported_files = files

    LocalCache(cfg.cache_dir).record_run(
        extractor_id=bundle.extractor_id,
        source=bundle.source,
        total_records=bundle.total_records,
        elapsed_seconds=bundle.elapsed_seconds,
        status="error" if bundle.errors else "ok",
        output_dir=str(run_dir or ""),
        exported_files=[str(f) for f in bundle.exported_files],
        created_at=bundle.created_at,
    )

    summary_table = Table(title="📊 Extraction Summary", header_style="bold magenta")
    summary_table.add_column("Dataset", style="cyan")
    summary_table.add_column("Rows", justify="right", style="green")
    for k, rows in bundle.datasets.items():
        summary_table.add_row(k, str(len(rows)))
    console.print(summary_table)

    if bundle.warnings:
        for w in bundle.warnings:
            console.print(f"[yellow]! Warning:[/yellow] {w}")
    if bundle.errors:
        for err in bundle.errors:
            console.print(f"[bold red]x Error:[/bold red] {err}")
        raise typer.Exit(code=1)

    if bundle.exported_files:
        files_text = "\n".join(f"• {f.resolve()}" for f in bundle.exported_files)
        console.print(Panel(files_text, title="📁 Exported Files", border_style="green"))


@app.command("doctor")
def doctor() -> None:
    """Check installed optional dependencies and API key configuration."""
    cfg = Config.load()
    checks = [
        ("httpx", "Core HTTP"),
        ("bs4", "Core HTML parser"),
        ("pandas", "Core tables"),
        ("openpyxl", "Excel export"),
        ("streamlit", "Web Dashboard"),
        ("crawl4ai", "Optional: Headless browser"),
        ("playwright", "Optional: Playwright"),
        ("litellm", "Optional: AI extraction"),
        ("tiktoken", "Optional: Token chunking"),
        ("pypdf", "Optional: PDF extraction"),
        ("docx", "Optional: DOCX extraction"),
        ("pytesseract", "Optional: Image OCR"),
        ("defusedxml", "Optional: Safe XML parsing"),
    ]
    table = Table(title="🩺 OmniExtract Environment Check", header_style="bold cyan")
    table.add_column("Package")
    table.add_column("Purpose")
    table.add_column("Status", justify="center")
    for mod, purpose in checks:
        ok = importlib.util.find_spec(mod) is not None
        status = "[green]Installed[/green]" if ok else "[yellow]Missing[/yellow]"
        table.add_row(mod, purpose, status)
    console.print(table)
    console.print(
        f"[dim]Active LLM Model:[/dim] {cfg.llm_model} "
        f"(provider: {cfg.get_provider()}, key loaded: {bool(cfg.get_active_api_key())})"
    )


@app.command("ui")
def launch_ui() -> None:
    """Launch the local Streamlit Web Dashboard."""
    import subprocess

    app_path = Path(__file__).resolve().parent / "app.py"
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)], check=False)


@app.command("mcp")
def launch_mcp() -> None:
    """Start the zero-dependency MCP stdio server for AI agents (Claude, Cursor, Antigravity)."""
    import mcp_server

    mcp_server.serve_stdio()


if __name__ == "__main__":
    app()
