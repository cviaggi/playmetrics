"""Small Playwright/pandas helpers shared by the exporters."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
from playwright.sync_api import Page


def wait_net(page: Page, sec: float = 4.0) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=int(sec * 1000))
    except Exception:
        pass
    time.sleep(0.5)


def shot(page: Page, label: str) -> None:
    page.screenshot(path=f"/tmp/pm_{label}.png")


def click_text(page: Page, text: str, label: str = "", console=None, timeout: int = 10000) -> None:
    """Click the first visible element containing this text."""
    for sel in [
        f'text="{text}"',
        f':text-is("{text}")',
        f'button:has-text("{text}")',
        f'a:has-text("{text}")',
        f'li:has-text("{text}")',
        f'span:has-text("{text}")',
        f'div:has-text("{text}")',
    ]:
        try:
            el = page.wait_for_selector(sel, state="visible", timeout=3000)
            if el:
                el.click()
                wait_net(page)
                if label:
                    shot(page, label)
                if console:
                    console.log(f"clicked '{text}' → {page.url}")
                return
        except Exception:
            pass
    raise RuntimeError(f"Could not find: '{text}'")


def csv_to_xlsx(csv_path: Path, console=None) -> Path:
    xlsx_path = csv_path.with_suffix(".xlsx")
    df = pd.read_csv(csv_path)
    df.to_excel(xlsx_path, index=False)
    csv_path.unlink()
    if console:
        console.log(f"[converted] {xlsx_path.name}  ({len(df)} rows, {len(df.columns)} cols)")
    return xlsx_path
