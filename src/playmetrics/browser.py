"""Session-persistent login."""

from __future__ import annotations

from playwright.sync_api import Page

from .config import BASE_URL, Settings
from .util import wait_net


def login(page: Page, ctx, settings: Settings, console) -> None:
    """
    If a saved session exists, restore it and verify we're logged in.
    Otherwise do a full login (including 2FA) and save the session afterwards.
    The browser window is visible so the user can tick "Remember this device".
    """
    if settings.session_file.exists():
        console.log("Restoring saved session…")
        page.goto(f"{BASE_URL}/program-admin/programs",
                  wait_until="domcontentloaded", timeout=20000)
        wait_net(page, 4)
        if "/login" not in page.url and "2fa" not in page.url.lower():
            console.log(f"Session valid → [link={page.url}]{page.url}[/link]")
            return
        console.log("[yellow]Saved session expired — logging in again…[/yellow]")

    console.log("Logging in…")
    page.goto(f"{BASE_URL}/login", wait_until="networkidle")
    page.wait_for_selector('input[type="email"], input[placeholder*="mail" i]', timeout=15000)
    page.fill('input[type="email"], input[placeholder*="mail" i]', settings.email)
    page.fill('input[type="password"]', settings.password)
    page.click('button[type="submit"], button:text("Login")')

    page.wait_for_url(lambda u: "/login" not in u, timeout=15000)

    if "2fa" in page.url.lower():
        console.print(
            "\n[bold yellow]2FA screen[/bold yellow] — tick 'Remember this device', "
            "enter your code, then submit. Waiting up to 3 minutes…"
        )
        page.wait_for_url(lambda u: "2fa" not in u.lower(), timeout=180000)

    console.log(f"Logged in → {page.url}")

    ctx.storage_state(path=str(settings.session_file))
    console.log(f"Session saved to {settings.session_file}")
