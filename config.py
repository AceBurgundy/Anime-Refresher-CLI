import os
import sys
import tempfile
import logging
from pathlib import Path
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

TARGET_DIR = Path(os.getenv("TARGET_DIR", r"D:\Videos\Anime Unwatched"))
