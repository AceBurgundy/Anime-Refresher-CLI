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
