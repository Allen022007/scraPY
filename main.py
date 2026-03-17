"""
main.py — CLI entry point for the Tamil Nadu Google Maps Business Scraper.
Uses Playwright browser automation — NO API KEY REQUIRED, completely free.

Usage:
  python main.py
  python main.py --max-results 100
  python main.py --show-browser                  # watch the browser scrape live
  python main.py --no-website-only --export-excel
  python main.py --cities Chennai Madurai --categories restaurants gyms
  python main.py --scrape-emails --auto-expand-cities
"""

import argparse
import sys
import os
from typing import List

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import (
        Progress, SpinnerColumn, BarColumn,
        TaskProgressColumn, TimeElapsedColumn, TextColumn,
    )
    from rich import box
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

from scraper.scraper import GoogleMapsScraper, DEFAULT_CATEGORIES
from scraper.exporter import export_csv, export_json, export_excel, get_summary_stats
from scraper.city_expander import get_cities

console = Console() if RICH_AVAILABLE else None


def _print(msg: str, style: str = "") -> None:
    if RICH_AVAILABLE:
        console.print(msg, style=style)
    else:
        print(msg)


def _rule(title: str = "") -> None:
    if RICH_AVAILABLE:
        console.rule(title)
    else:
        print(f"\n{'─'*60}  {title}")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python main.py",
        description=(
            "Google Maps Business Scraper — Tamil Nadu\n"
            "Uses Playwright browser automation. No API key needed."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --show-browser
  python main.py --max-results 100 --export-excel
  python main.py --no-website-only --scrape-emails
  python main.py --cities Chennai Madurai --categories restaurants gyms
  python main.py --auto-expand-cities
        """,
    )

    # Scope
    p.add_argument("--cities", "-c", nargs="+", default=None,
        help="Cities to scrape. Defaults to 24 Tamil Nadu cities.")
    p.add_argument("--categories", "-C", nargs="+", default=None,
        help="Business categories. Defaults to 8 preset categories.")
    p.add_argument("--auto-expand-cities", action="store_true", default=False,
        help="Auto-discover more Tamil Nadu cities via OpenStreetMap.")

    # Volume
    p.add_argument("--max-results", "-m", type=int, default=50,
        help="Max results per (city, category) pair. Default: 50.")

    # Browser
    p.add_argument("--show-browser", action="store_true", default=False,
        help="Show the browser window while scraping (useful for debugging).")

    # Filters
    p.add_argument("--no-website-only", action="store_true", default=False,
        help="Only export businesses WITHOUT a website.")

    # Output
    p.add_argument("--output-csv", default="tamilnadu_business_leads.csv",
        help="CSV output filename.")
    p.add_argument("--export-excel", action="store_true", default=False,
        help="Also export to styled .xlsx (requires openpyxl).")

    # Email enrichment
    p.add_argument("--scrape-emails", action="store_true", default=False,
        help="Visit business websites to harvest email addresses.")
    p.add_argument("--email-workers", type=int, default=5,
        help="Parallel threads for email scraping. Default: 5.")

    return p


# ---------------------------------------------------------------------------
# Summary table
# ---------------------------------------------------------------------------

def print_summary(records: list, csv_path: str, xlsx_path: str = "") -> None:
    stats = get_summary_stats(records)

    if not RICH_AVAILABLE:
        print(f"\n{'='*50}")
        print(f"  DONE  |  Total: {stats['total']}  |  No Website: {stats['no_website']}")
        print(f"  CSV  → {csv_path}")
        if xlsx_path:
            print(f"  XLSX → {xlsx_path}")
        return

    console.print()
    console.print(
        Panel.fit(
            f"[bold green]✓ Scrape Complete![/bold green]\n\n"
            f"  [cyan]Total records:[/cyan]   {stats['total']}\n"
            f"  [red]No Website:[/red]      {stats['no_website']}\n"
            f"  [green]Has Website:[/green]     {stats['has_website']}",
            title="[bold]Results Summary[/bold]",
            border_style="bright_green",
        )
    )

    if stats["by_city"]:
        t = Table(title="Top Cities", box=box.SIMPLE_HEAD)
        t.add_column("City", style="cyan")
        t.add_column("Records", justify="right", style="yellow")
        for city, count in list(stats["by_city"].items())[:8]:
            t.add_row(city, str(count))
        console.print(t)

    if stats["by_category"]:
        t = Table(title="By Category", box=box.SIMPLE_HEAD)
        t.add_column("Category", style="magenta")
        t.add_column("Records", justify="right", style="yellow")
        for cat, count in stats["by_category"].items():
            t.add_row(cat, str(count))
        console.print(t)

    console.print(f"\n[bold]Files saved:[/bold]")
    console.print(f"  📄 [green]{csv_path}[/green]")
    if xlsx_path:
        console.print(f"  📊 [blue]{xlsx_path}[/blue]")
    console.print(
        "\n[dim]Open [bold]dashboard/index.html[/bold] in your browser "
        "and drop in the JSON file to view results.\n[/dim]"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if RICH_AVAILABLE:
        console.print(
            Panel(
                "[bold cyan]Google Maps Business Scraper[/bold cyan]\n"
                "[dim]Tamil Nadu Edition · Playwright · No API Key · Free[/dim]",
                border_style="bright_cyan",
            )
        )
    else:
        print("=" * 60)
        print("  Google Maps Business Scraper — Tamil Nadu (Playwright)")
        print("=" * 60)

    cities:     List[str] = args.cities or get_cities(auto_expand=args.auto_expand_cities)
    categories: List[str] = args.categories or DEFAULT_CATEGORIES
    headless:   bool      = not args.show_browser

    _print(f"Cities      : {len(cities)}", style="dim")
    _print(f"Categories  : {len(categories)}", style="dim")
    _print(f"Max/pair    : {args.max_results}", style="dim")
    _print(f"Browser     : {'visible' if not headless else 'headless'}", style="dim")
    _rule()

    scraper = GoogleMapsScraper(
        max_results=args.max_results,
        headless=headless,
    )

    records = []
    total_pairs = len(cities) * len(categories)

    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
            transient=False,
        ) as progress:
            task = progress.add_task("[cyan]Scraping …", total=total_pairs)

            def on_progress(city, category, count):
                progress.update(
                    task,
                    advance=1,
                    description=(
                        f"[cyan]{category}[/cyan] in "
                        f"[yellow]{city}[/yellow] → {count} found"
                    ),
                )

            records = scraper.scrape(
                cities=cities,
                categories=categories,
                progress_callback=on_progress,
            )
    else:
        records = scraper.scrape(cities=cities, categories=categories)

    # Filter no-website only
    if args.no_website_only:
        before  = len(records)
        records = [r for r in records if r.get("Website_Status") == "No Website"]
        _print(f"Filtered: {len(records)}/{before} kept (No Website only)", style="yellow")

    if not records:
        _print("No records found. Try --show-browser to debug.", style="bold red")
        sys.exit(0)

    # Email enrichment
    if args.scrape_emails:
        _print("\nHarvesting emails from websites …", style="cyan")
        from scraper.email_scraper import enrich_with_emails
        records = enrich_with_emails(records, max_workers=args.email_workers)

    # Export
    csv_path  = export_csv(records, filename=args.output_csv)
    json_name = args.output_csv.replace(".csv", ".json")
    export_json(records, filename=json_name)

    xlsx_path = ""
    if args.export_excel:
        xlsx_path = export_excel(records, filename=args.output_csv.replace(".csv", ".xlsx"))

    print_summary(records, csv_path, xlsx_path)


if __name__ == "__main__":
    main()
