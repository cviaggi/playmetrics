"""`playmetrics` CLI entry point."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import click
import pandas as pd
from playwright.sync_api import sync_playwright
from rich.console import Console
from rich.table import Table

from . import exporters, report
from .browser import login
from .config import (
    DATASETS,
    DEFAULT_ENV_FILE,
    DEFAULT_EXCLUDED_COACHES_FILE,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SESSION_FILE,
    Settings,
)
from .util import shot

EXTRACTORS = {
    "volunteer-signups": ("volunteer_signups", exporters.extract_volunteer_signups),
    "volunteers":        ("volunteers", exporters.extract_volunteers),
    "coach-requests":    ("coach_requests", exporters.extract_coach_requests),
    "player-questions":  ("player_questions", exporters.extract_player_questions),
    "players":           ("players", exporters.extract_players),
}


@click.command()
@click.option(
    "--output-dir", "output_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=DEFAULT_OUTPUT_DIR,
    show_default=True,
    help="Parent directory to create the timestamped run directory in.",
)
@click.option(
    "--env-file", "env_file",
    type=click.Path(dir_okay=False, path_type=Path),
    default=DEFAULT_ENV_FILE,
    show_default=True,
    help="Path to the .env file with PLAYMETRICS_EMAIL / PLAYMETRICS_PASSWORD.",
)
@click.option(
    "--session-file", "session_file",
    type=click.Path(dir_okay=False, path_type=Path),
    default=DEFAULT_SESSION_FILE,
    show_default=True,
    help="Path to the saved browser session (created on first login).",
)
@click.option(
    "--headless/--headed", default=False, show_default=True,
    help="Run the browser headless. Use --headed the first time so you can complete 2FA.",
)
@click.option(
    "--dataset", "datasets", multiple=True,
    type=click.Choice(DATASETS),
    help="Limit the run to specific datasets (repeatable). Default: all four.",
)
@click.option(
    "--excluded-coaches-file", "excluded_coaches_file",
    type=click.Path(dir_okay=False, path_type=Path),
    default=DEFAULT_EXCLUDED_COACHES_FILE,
    show_default=True,
    help="Plain-text file, one coach name per line, struck through in the report as no longer available.",
)
def main(output_dir: Path, env_file: Path, session_file: Path, headless: bool,
         datasets: tuple[str, ...], excluded_coaches_file: Path) -> None:
    """Extract AYSO Region 45 volunteer/coaching data from Playmetrics."""
    console = Console()

    settings = Settings(
        env_file=env_file,
        session_file=session_file,
        output_dir=output_dir,
        headless=headless,
    )

    selected = list(datasets) if datasets else list(DATASETS)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = settings.output_dir / f"playmetrics_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)
    console.print(f"[bold]Output directory:[/bold] {run_dir}")

    results: dict[str, Path | None] = {}
    errors: dict[str, str] = {}

    with sync_playwright() as pw:
        storage = str(settings.session_file) if settings.session_file.exists() else None
        browser = pw.firefox.launch(headless=settings.headless)
        ctx = browser.new_context(
            viewport={"width": 1400, "height": 900},
            accept_downloads=True,
            storage_state=storage,
        )
        page = ctx.new_page()

        login(page, ctx, settings, console)

        for key in selected:
            result_key, fn = EXTRACTORS[key]
            try:
                results[result_key] = fn(page, run_dir, console)
            except Exception as e:
                console.print(f"[red]ERROR in {key}: {e}[/red]")
                shot(page, f"err_{result_key}")
                results[result_key] = None
                errors[result_key] = str(e)

        browser.close()

    excluded_coaches = report.load_excluded_coaches(excluded_coaches_file)
    html_path = report.generate_html_summary(run_dir, results, ts, console, excluded_coaches=excluded_coaches)
    missing_pq_path = report.generate_missing_player_questions_report(run_dir, results, console)

    _print_summary_table(console, run_dir, results, errors, html_path, missing_pq_path)


def _print_summary_table(console: Console, run_dir: Path, results: dict,
                          errors: dict[str, str], html_path: Path,
                          missing_pq_path: Path | None = None) -> None:
    console.rule("Summary")

    table = Table(show_header=True, header_style="bold")
    table.add_column("Dataset")
    table.add_column("File")
    table.add_column("Rows", justify="right")
    table.add_column("Status")

    any_failed = False
    for name, path in results.items():
        label = report.LABEL_MAP.get(name, name)
        if path and path.exists():
            try:
                nrows = len(pd.read_excel(path))
            except Exception:
                nrows = "?"
            table.add_row(label, path.name, str(nrows), "[green]OK[/green]")
        else:
            any_failed = True
            table.add_row(label, "—", "—", "[red]FAILED[/red]")

    console.print(table)
    console.print(f"\n[bold]Run directory:[/bold] {run_dir}")
    console.print(f"[bold]HTML summary:[/bold] {html_path}")
    if missing_pq_path:
        console.print(f"[bold]Missing player-questions report:[/bold] {missing_pq_path}")

    if errors:
        console.print("\n[bold red]Errors:[/bold red]")
        for name, msg in errors.items():
            console.print(f"  [red]{name}[/red]: {msg}")
        console.print(
            "\n[yellow]Re-run with --dataset for just the failed dataset(s), "
            "e.g.:[/yellow]"
        )
        for name in errors:
            key = next(k for k, (rk, _) in EXTRACTORS.items() if rk == name)
            console.print(f"  [dim]playmetrics --dataset {key}[/dim]")
    elif any_failed:
        console.print("\n[yellow]Some datasets did not produce output — re-run to retry.[/yellow]")


if __name__ == "__main__":
    main()
