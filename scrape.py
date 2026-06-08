"""
scrape.py — Universal Web Data Extractor CLI entry point.

Usage:
    python scrape.py https://example.com
    python scrape.py https://example.com --paginate --selenium
    python scrape.py https://example.com --strategy product_listing --no-quality
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Optional

import typer
from loguru import logger
from rich import print as rprint
from rich.panel import Panel
from rich.table import Table
from rich import box

import config
from extractor import fetcher, parser, cleaner, exporter, quality
from extractor.utils import configure_logger, is_valid_url, domain_slug, timestamp_str

app = typer.Typer(
    name="scrape",
    help="[bold cyan]Universal Web Data Extractor[/bold cyan] — extract structured data from any website.",
    rich_markup_mode="rich",
    no_args_is_help=True,
)


def _print_banner() -> None:
    rprint(
        Panel.fit(
            "[bold cyan]Universal Web Data Extractor[/bold cyan]\n"
            "[dim]Production-grade web scraping · Auto-detection · Multi-strategy[/dim]",
            border_style="cyan",
        )
    )


def _build_metadata_report(
    url: str,
    strategy: str,
    df_shape: tuple[int, int],
    exported_files: dict[str, Path],
    pages_fetched: int,
    used_selenium: bool,
) -> dict:
    return {
        "url": url,
        "extraction_date": datetime.now(tz=timezone.utc).isoformat(),
        "pages_fetched": pages_fetched,
        "used_selenium": used_selenium,
        "extraction_strategy": strategy,
        "rows": df_shape[0],
        "columns": df_shape[1],
        "exported_files": {fmt: str(p) for fmt, p in exported_files.items()},
    }


def _save_metadata_report(report: dict, url: str, strategy: str) -> Path:
    stem = f"{domain_slug(url)}__{strategy}__{timestamp_str()}__metadata"
    path = config.REPORTS_DIR / f"{stem}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.success(f"Metadata report → {path}")
    return path


def _print_metadata(report: dict) -> None:
    table = Table(title="Extraction Metadata", box=box.ROUNDED, border_style="cyan")
    table.add_column("Field", style="bold white")
    table.add_column("Value", style="green")

    table.add_row("URL", report["url"])
    table.add_row("Date", report["extraction_date"])
    table.add_row("Strategy", report["extraction_strategy"])
    table.add_row("Used Selenium", str(report["used_selenium"]))
    table.add_row("Pages Fetched", str(report["pages_fetched"]))
    table.add_row("Rows", str(report["rows"]))
    table.add_row("Columns", str(report["columns"]))
    for fmt, path in report["exported_files"].items():
        table.add_row(f"Export ({fmt.upper()})", path)

    rprint(table)


@app.command()
def main(
    url: Annotated[str, typer.Argument(help="Target URL to scrape.")],
    # Fetcher options
    selenium: Annotated[bool, typer.Option("--selenium", help="Force Selenium (JS rendering).")] = False,
    requests_only: Annotated[bool, typer.Option("--requests", help="Force Requests (no JS).")] = False,
    paginate: Annotated[bool, typer.Option("--paginate", "-p", help="Follow pagination.")] = False,
    # Strategy override
    strategy: Annotated[
        Optional[str],
        typer.Option("--strategy", "-s", help=f"Force extraction strategy. Choices: {config.STRATEGY_PRIORITY}"),
    ] = None,
    # Output options
    no_csv: Annotated[bool, typer.Option("--no-csv", help="Skip CSV export.")] = False,
    no_json: Annotated[bool, typer.Option("--no-json", help="Skip JSON export.")] = False,
    no_quality: Annotated[bool, typer.Option("--no-quality", help="Skip quality report.")] = False,
    # Misc
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Enable DEBUG logging.")] = False,
    header: Annotated[
        Optional[list[str]],
        typer.Option("--header", "-H", help="Extra request header in 'Key: Value' format."),
    ] = None,
) -> None:
    """
    Extract structured data from [bold cyan]URL[/bold cyan] and export to CSV/JSON.

    Examples:

      python scrape.py https://books.toscrape.com

      python scrape.py https://news.ycombinator.com --paginate

      python scrape.py https://example.com --selenium --strategy product_listing
    """
    _print_banner()
    configure_logger("DEBUG" if verbose else config.LOG_LEVEL)

    # Validate URL
    if not is_valid_url(url):
        rprint(f"[bold red]✗ Invalid URL:[/bold red] {url}")
        raise typer.Exit(code=1)

    # Parse extra headers
    extra_headers: dict[str, str] = {}
    if header:
        for h in header:
            if ":" in h:
                key, _, val = h.partition(":")
                extra_headers[key.strip()] = val.strip()

    # Validate strategy override
    if strategy and strategy not in config.STRATEGY_PRIORITY:
        rprint(f"[red]Unknown strategy: {strategy}[/red]. Valid: {config.STRATEGY_PRIORITY}")
        raise typer.Exit(code=1)

    # ── 1. Fetch ──────────────────────────────────────────────────────────────
    rprint(f"\n[bold]→[/bold] Fetching [cyan]{url}[/cyan] …")
    with typer.progressbar(length=100, label="Fetching") as progress:
        result = fetcher.smart_fetch(
            url,
            force_selenium=selenium,
            force_requests=requests_only,
            follow_pagination=paginate,
            extra_headers=extra_headers or None,
        )
        progress.update(100)

    if result.error and not result.html:
        rprint(f"[bold red]✗ Fetch failed:[/bold red] {result.error}")
        raise typer.Exit(code=1)

    rprint(f"  [green]✓[/green] Fetched {result.pages_fetched} page(s) via {'Selenium' if result.used_selenium else 'Requests'}")

    # ── 2. Parse ──────────────────────────────────────────────────────────────
    rprint("\n[bold]→[/bold] Detecting data structure …")

    if strategy:
        # Override: temporarily set STRATEGY_PRIORITY to run only the chosen one
        original = config.STRATEGY_PRIORITY[:]
        config.STRATEGY_PRIORITY = [strategy]

    extraction = parser.parse(result.soup, url)

    if strategy:
        config.STRATEGY_PRIORITY = original

    rprint(f"  [green]✓[/green] Strategy: [bold]{extraction.strategy}[/bold] — {extraction.dataframe.shape[0]} rows extracted")

    # ── 3. Clean ──────────────────────────────────────────────────────────────
    rprint("\n[bold]→[/bold] Cleaning data …")
    df = cleaner.clean(extraction.dataframe)
    rprint(f"  [green]✓[/green] {df.shape[0]} rows × {df.shape[1]} columns after cleaning")

    # ── 4. Export ─────────────────────────────────────────────────────────────
    rprint("\n[bold]→[/bold] Exporting …")
    exported: dict[str, Path] = {}

    if not no_csv:
        exported["csv"] = exporter.export_csv(df, url, extraction.strategy)
    if not no_json:
        exported["json"] = exporter.export_json(df, url, extraction.strategy)

    # ── 5. Metadata report ────────────────────────────────────────────────────
    meta = _build_metadata_report(
        url=url,
        strategy=extraction.strategy,
        df_shape=df.shape,
        exported_files=exported,
        pages_fetched=result.pages_fetched,
        used_selenium=result.used_selenium,
    )
    meta_path = _save_metadata_report(meta, url, extraction.strategy)
    exported["metadata"] = meta_path

    # ── 6. Quality report ─────────────────────────────────────────────────────
    if not no_quality:
        rprint("\n[bold]→[/bold] Generating quality report …")
        qreport = quality.compute_quality_report(df, url, extraction.strategy)
        quality.save_quality_report(qreport, url, extraction.strategy)
        quality.print_quality_summary(qreport)

    # ── 7. Summary ────────────────────────────────────────────────────────────
    rprint("\n")
    _print_metadata(meta)
    rprint("\n[bold green]✓ Extraction complete![/bold green]")


if __name__ == "__main__":
    app()
