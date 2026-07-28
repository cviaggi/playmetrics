"""The four dataset extractors: volunteer signups, volunteers, coach requests,
player questions."""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from playwright.sync_api import Page
from rich.progress import BarColumn, Progress, TextColumn, TimeRemainingColumn

from .config import BASE_URL
from .util import click_text, csv_to_xlsx, shot, wait_net


def _countdown(console, seconds: int, description: str) -> None:
    """Rich progress bar for the async-export wait."""
    with Progress(
        TextColumn("  [progress.description]{task.description}"),
        BarColumn(),
        TimeRemainingColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task(description, total=seconds)
        for _ in range(seconds):
            time.sleep(1)
            progress.update(task, advance=1)


def retrieve_export(page: Page, run_dir: Path, export_url: str, stem: str,
                     console, wait_sec: int = 70) -> Path | None:
    """
    Navigate to the export results page, wait for the file to be ready,
    then download it.
    """
    _countdown(console, wait_sec, "Waiting for export to generate…")

    page.goto(export_url, wait_until="domcontentloaded", timeout=20000)
    wait_net(page, 5)
    shot(page, f"{stem}_export_results")
    console.log(f"Export results page: {page.url}")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_csv = run_dir / f"playmetrics_{stem}_{ts}.csv"

    dl_link = page.query_selector(
        'a[href*=".csv"], a[href*="download"], button:has-text("Download"), '
        'a:has-text("Download"), a:has-text(".csv")'
    )
    if dl_link:
        console.log("Download link found — clicking…")
        with page.expect_download(timeout=60000) as dl_info:
            dl_link.click()
        dl_info.value.save_as(dest_csv)
        console.log(f"[saved] {dest_csv.name}")
        return csv_to_xlsx(dest_csv, console)

    all_links = page.eval_on_selector_all(
        "a[href]", "els => els.map(e => [e.href, e.innerText.trim()])"
    )
    console.log("[red]Could not auto-download.[/red] Links on export results page:")
    for href, text in all_links[:20]:
        console.log(f"    {text[:40]:<42} {href}")
    shot(page, f"{stem}_export_results_links")
    return None


# ── Volunteer Signups ─────────────────────────────────────────────────────────

def extract_volunteer_signups(page: Page, run_dir: Path, console) -> Path | None:
    console.rule("Volunteer Signups")

    page.goto(f"{BASE_URL}/club-admin/volunteers/signups",
              wait_until="domcontentloaded", timeout=20000)
    wait_net(page, 5)
    shot(page, "vs_01_signups_list")
    console.log(f"URL: {page.url}")

    console.log("Clicking '2026 | Fall Core'…")
    click_text(page, "2026 | Fall Core", "vs_02_campaign", console)

    console.log("Clicking 'More Actions'…")
    click_text(page, "More Actions", "vs_03_more_actions", console)

    console.log("Clicking 'Export volunteers'…")
    click_text(page, "Export volunteers", "vs_04_export_menu", console)

    wait_net(page, 2)
    shot(page, "vs_05_export_form")
    btn_sel = ('button:has-text("Download as .CSV"), '
               'button:has-text("Download as CSV"), '
               'button:has-text("Download")')
    page.wait_for_selector(btn_sel, state="visible", timeout=10000)
    console.log("Clicking 'Download as .CSV'…")
    page.click(btn_sel)
    wait_net(page, 2)

    return retrieve_export(
        page, run_dir,
        f"{BASE_URL}/club-admin/volunteers/export-results/0",
        "volunteer-signups", console,
    )


# ── Shared: navigate to "2026 | Fall Core" program detail ────────────────────

def open_program_more_actions(page: Page, console) -> None:
    """Programs → click '2026 | Fall Core' → open More Actions menu."""
    page.goto(f"{BASE_URL}/program-admin/programs",
              wait_until="domcontentloaded", timeout=20000)
    wait_net(page, 5)
    console.log(f"Programs page: {page.url}")

    console.log("Clicking '2026 | Fall Core'…")
    click_text(page, "2026 | Fall Core", console=console)
    wait_net(page, 4)
    console.log(f"Program detail: {page.url}")
    shot(page, "prog_detail")

    console.log("Clicking 'More Actions'…")
    click_text(page, "More Actions", console=console)
    wait_net(page, 2)
    shot(page, "prog_more_actions")


# ── Volunteers ────────────────────────────────────────────────────────────────
# Path: Programs → 2026 | Fall Core → More Actions → Export Volunteer Info

def extract_volunteers(page: Page, run_dir: Path, console) -> Path | None:
    console.rule("Volunteers")
    open_program_more_actions(page, console)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = run_dir / f"playmetrics_volunteers_{ts}.csv"

    console.log("Clicking 'Export Volunteer Info' (direct download)…")
    with page.expect_download(timeout=60000) as dl_info:
        page.locator('a:text-is("Export Volunteer Info")').click()

    dl_info.value.save_as(dest)
    console.log(f"[saved] {dest.name}")
    return csv_to_xlsx(dest, console)


# ── Player Questions ──────────────────────────────────────────────────────────
# Path: Programs → 2026 | Fall Core → More Actions → Export Responses

def extract_player_questions(page: Page, run_dir: Path, console) -> Path | None:
    console.rule("Player Questions")
    open_program_more_actions(page, console)

    console.log("Clicking 'Export Responses'…")
    click_text(page, "Export Responses", console=console)
    wait_net(page, 3)
    shot(page, "pq_01_form_top")
    wait_net(page, 2)
    shot(page, "pq_02_form_open")

    # Leave the gender checkboxes untouched — leaving both unchecked exports
    # every player (both genders). Checking "Male" and "Female" explicitly
    # was found to be buggy: it silently limited the export to Female-only
    # rows (242 of 632 total), rather than being equivalent to "all".

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = run_dir / f"playmetrics_player-questions_{ts}.csv"

    console.log("Clicking 'Download as .CSV' (direct download)…")
    with page.expect_download(timeout=60000) as dl_info:
        page.locator('a.button.is-primary:has-text("Download"), '
                     'a.is-primary:has-text("Download")').first.click()

    dl_info.value.save_as(dest)
    console.log(f"[saved] {dest.name}")
    return csv_to_xlsx(dest, console)


# ── Coach Requests ────────────────────────────────────────────────────────────
# The UI "Export Coaching Requests" button makes no network calls to playmetrics.
# The coaching request data is already fully loaded in the page via the league
# detail API call (club_admin/club_leagues/9940?populate=coach_requests,...).
# We intercept that JSON response and build the spreadsheet directly.

def _extract_coach_request_row(cr: dict) -> dict:
    """Flatten a single coaching request record into a spreadsheet row."""
    row: dict = {}

    for field in ["id", "_id", "status", "notes", "created_at", "updated_at",
                  "priority", "gender", "age_group", "division"]:
        if field in cr:
            row[field] = cr[field]

    coach = cr.get("coach") or {}
    row["coach_id"] = coach.get("id") or coach.get("_id", "")
    row["coach_name"] = coach.get("full_name") or coach.get("name", "")
    row["coach_email"] = coach.get("email", "")
    row["coach_phone"] = coach.get("phone", "")

    players = cr.get("players") or []
    row["player_count"] = len(players)
    player_names, player_emails, player_ids = [], [], []
    for p in players:
        pii = p.get("pii") or {}
        player_ids.append(str(p.get("id") or p.get("_id", "")))
        player_names.append(
            pii.get("full_name") or pii.get("name") or
            f"{pii.get('first_name', '')} {pii.get('last_name', '')}".strip()
        )
        player_emails.append(pii.get("email", ""))
    row["player_ids"] = ",".join(player_ids)
    row["player_names"] = ",".join(filter(None, player_names))
    row["player_emails"] = ",".join(filter(None, player_emails))

    for k, v in cr.items():
        if k not in ("coach", "players") and k not in row:
            if isinstance(v, (str, int, float, bool, type(None))):
                row[k] = v

    return row


def extract_players(page: Page, run_dir: Path, console) -> Path | None:
    console.rule("Players")

    page.goto(f"{BASE_URL}/club-admin/players/all-players",
              wait_until="domcontentloaded", timeout=20000)
    wait_net(page, 5)
    shot(page, "pl_01_all_players")
    console.log(f"URL: {page.url}")

    console.log("Clicking 'More Actions'…")
    click_text(page, "More Actions", "pl_02_more_actions", console)

    console.log("Clicking 'Export Players'…")
    click_text(page, "Export Players", "pl_03_export_form", console)

    wait_net(page, 2)
    console.log("Submitting export (all players, no filters)…")
    page.click('button:has-text("Export Players")')
    wait_net(page, 2)
    shot(page, "pl_04_export_submitted")

    return retrieve_export(
        page, run_dir,
        f"{BASE_URL}/club-admin/players/export-results",
        "players", console,
    )


def extract_coach_requests(page: Page, run_dir: Path, console) -> Path | None:
    console.rule("Coach Requests")
    console.log("(Intercepting league API response — no export button needed)")

    captured_json: dict = {}

    def handle_response(resp):
        if "club_admin/club_leagues/9940" in resp.url and "populate" in resp.url:
            try:
                captured_json.update(resp.json())
            except Exception:
                pass

    page.on("response", handle_response)

    for url in [f"{BASE_URL}/club-admin/leagues", f"{BASE_URL}/program-admin/leagues"]:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        wait_net(page, 5)
        if page.query_selector(':text("2026 | Fall Core")'):
            break

    click_text(page, "2026 | Fall Core", "cr_01_league", console)
    wait_net(page, 4)
    click_text(page, "Coaching Requests", "cr_02_cr_tab", console)
    wait_net(page, 6)
    shot(page, "cr_03_tab_loaded")

    page.remove_listener("response", handle_response)

    if not captured_json:
        console.log("[yellow]WARNING: League API response not captured — retrying…[/yellow]")
        page.goto(f"{BASE_URL}/club-admin/leagues", wait_until="domcontentloaded")
        wait_net(page, 3)
        page.on("response", handle_response)
        click_text(page, "2026 | Fall Core", console=console)
        wait_net(page, 4)
        click_text(page, "Coaching Requests", console=console)
        wait_net(page, 6)
        page.remove_listener("response", handle_response)

    console.log(f"API response captured: {bool(captured_json)}, keys: {list(captured_json.keys())[:8]}")

    coach_requests = captured_json.get("coach_requests") or []
    if not coach_requests:
        coach_requests = captured_json.get("data", {}).get("coach_requests", [])

    console.log(f"Coach requests found: {len(coach_requests)}")

    if not coach_requests:
        console.log(f"[red]ERROR: No coach_requests in API response.[/red] Raw keys: {list(captured_json.keys())}")
        shot(page, "cr_err_no_data")
        return None

    rows = [_extract_coach_request_row(cr) for cr in coach_requests]
    df = pd.DataFrame(rows)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = run_dir / f"playmetrics_coach-requests_{ts}.xlsx"
    df.to_excel(dest, index=False)
    console.log(f"[saved] {dest.name}  ({len(df)} rows, {len(df.columns)} cols)")
    return dest
