import os
import sys
import tempfile
import logging
from pathlib import Path
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

TARGET_DIR = Path(os.getenv("TARGET_DIR", r"D:\Videos\Anime Unwatched"))

_custom_temp = os.getenv("TEMP_DIR", "").strip()
if _custom_temp:
    TEMP_DIR = Path(_custom_temp)
else:
    TEMP_DIR = Path(tempfile.gettempdir()) / "anime-refresher"

TEMP_DIR.mkdir(parents=True, exist_ok=True)

_raw_urls = os.getenv("BASE_URLS", "https://animepahe.pw,https://animepahe.ru,https://animepahe.org,https://animepahe.com")
BASE_URLS = [url.strip().rstrip("/") for url in _raw_urls.split(",") if url.strip()]

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma_2B_basic")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

FALLBACK_MAX_RETRIES = int(os.getenv("FALLBACK_MAX_RETRIES", "3"))
REQUEST_DELAY_SECONDS = int(os.getenv("REQUEST_DELAY_SECONDS", "60"))
HEADLESS = os.getenv("HEADLESS", "true").lower() in ("true", "1", "yes")
BROWSER_TYPE = os.getenv("BROWSER_TYPE", "firefox").lower()

STATE_FILE = PROJECT_DIR / "state.json"
LOG_FILE = PROJECT_DIR / "anime_refresher.log"
VIDEO_EXTENSIONS = {".mkv", ".mp4", ".ts", ".avi", ".mov", ".m4v"}
