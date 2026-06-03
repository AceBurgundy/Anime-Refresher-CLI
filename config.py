import os
import sys
import tempfile
import logging
from pathlib import Path
from dotenv import load_dotenv

# Base project directory
PROJECT_DIR = Path(__file__).resolve().parent

# Load .env file
load_dotenv(PROJECT_DIR / ".env")

# Target anime unwatched directory
TARGET_DIR = Path(os.getenv("TARGET_DIR", r"D:\Videos\Anime Unwatched"))

# Temp directory defaults to Windows %TEMP%\anime-refresher
_custom_temp = os.getenv("TEMP_DIR", "").strip()
if _custom_temp:
    TEMP_DIR = Path(_custom_temp)
else:
    TEMP_DIR = Path(tempfile.gettempdir()) / "anime-refresher"

# Ensure TEMP_DIR exists
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Animepahe mirror URLs (failover list)
_raw_urls = os.getenv("BASE_URLS", "https://animepahe.pw,https://animepahe.ru,https://animepahe.org,https://animepahe.com")
BASE_URLS = [url.strip().rstrip("/") for url in _raw_urls.split(",") if url.strip()]

# Ollama configuration
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma_2B_basic")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Fallback & Retry settings
FALLBACK_MAX_RETRIES = int(os.getenv("FALLBACK_MAX_RETRIES", "3"))
REQUEST_DELAY_SECONDS = int(os.getenv("REQUEST_DELAY_SECONDS", "60"))
HEADLESS = os.getenv("HEADLESS", "true").lower() in ("true", "1", "yes")
BROWSER_TYPE = os.getenv("BROWSER_TYPE", "firefox").lower()

# State & Log files
STATE_FILE = PROJECT_DIR / "state.json"
LOG_FILE = PROJECT_DIR / "anime_refresher.log"

# Supported video extensions
VIDEO_EXTENSIONS = {".mkv", ".mp4", ".ts", ".avi", ".mov", ".m4v"}

def setup_logging(verbose: bool = False) -> logging.Logger:
    """Configures rotating/standard file logger and console logger."""
    logger = logging.getLogger("anime_refresher")
    logger.setLevel(logging.DEBUG)
    
    # Avoid duplicate handlers if called multiple times
    if logger.handlers:
        return logger
    
    # File handler (silent, complete logs)
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)
    console_formatter = logging.Formatter("[%(levelname)s] %(message)s")
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger
