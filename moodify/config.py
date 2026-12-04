"""Konfigurasi aplikasi. Pindahkan secret/API key ke environment variable."""
import os
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Optional[Path] = None) -> None:
    """Muat variabel dari file .env lokal tanpa menimpa env sistem/Vercel."""
    target = env_path or (BASE_DIR / ".env")
    if not target.is_file():
        return

    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()

        if value:
            os.environ.setdefault(key, value)


load_dotenv()


class Config:
    SECRET_KEY = os.getenv("MOODIFY_SECRET_KEY", "development-only-change-me")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
