import logging
import shutil
import time
from pathlib import Path
from typing import Dict, Optional
import httpx
from config import TEMP_DIR
from core.safety import safety_guard, SafetyViolationError

logger = logging.getLogger("anime_refresher.downloader")

class ResilientDownloader:
    def __init__(self, temp_dir: Path = TEMP_DIR):
        self.temp_dir = temp_dir
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def download_file(
        self,
        url: str,
        target_dir: Path,
        final_filename: str,
        headers: Optional[Dict[str, str]] = None,
        cookies: Optional[Dict[str, str]] = None,
        timeout_seconds: float = 300.0
    ) -> bool:
        temp_file = self.temp_dir / f"{final_filename}.partial"
        target_file = target_dir / final_filename

        try:
            safety_guard.verify_write_safety(target_file)
        except SafetyViolationError as e:
            logger.error(str(e))
            return False

        target_dir.mkdir(parents=True, exist_ok=True)
        try:
            if temp_file.exists():
                temp_file.unlink()
            with httpx.Client(headers=headers or {}, cookies=cookies or {}, follow_redirects=True, timeout=timeout_seconds) as client:
                with client.stream("GET", url) as response:
                    if response.status_code not in (200, 206):
                        return False
                    with open(temp_file, "wb") as f:
                        for chunk in response.iter_bytes(chunk_size=256 * 1024):
                            if chunk:
                                f.write(chunk)
            if temp_file.exists() and temp_file.stat().st_size > 1024 * 1024:
                shutil.move(str(temp_file), str(target_file))
                return True
            return False
        except Exception:
            if temp_file.exists():
                temp_file.unlink()
            return False
