"""Environment, paths and constants shared across the package."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent.parent  # .../playmetrics (repo root)

DEFAULT_ENV_FILE = PROJECT_DIR / ".env"
DEFAULT_SESSION_FILE = PROJECT_DIR / ".session.json"
DEFAULT_OUTPUT_DIR = Path.home() / "Downloads"
DEFAULT_EXCLUDED_COACHES_FILE = PROJECT_DIR / "excluded_coaches.txt"

BASE_URL = "https://playmetrics.com"

DATASETS = ("volunteer-signups", "volunteers", "coach-requests", "player-questions", "players")


class Settings:
    """Resolved runtime configuration for a single extractor run."""

    def __init__(
        self,
        env_file: Path = DEFAULT_ENV_FILE,
        session_file: Path = DEFAULT_SESSION_FILE,
        output_dir: Path = DEFAULT_OUTPUT_DIR,
        headless: bool = False,
    ) -> None:
        load_dotenv(env_file)
        self.email = os.environ.get("PLAYMETRICS_EMAIL")
        self.password = os.environ.get("PLAYMETRICS_PASSWORD")
        if not self.email or not self.password:
            raise RuntimeError(
                f"PLAYMETRICS_EMAIL / PLAYMETRICS_PASSWORD not set (looked in {env_file})"
            )
        self.session_file = session_file
        self.output_dir = output_dir
        self.headless = headless
