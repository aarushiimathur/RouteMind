"""Environment variables override backend settings and the original root .env."""

from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]


def load_settings():
    for path in (ROOT / "backend" / ".env", ROOT / ".env"):
        load_dotenv(path, encoding="utf-8-sig")
