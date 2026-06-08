import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from config import STATE_FILE, FALLBACK_MAX_RETRIES

logger = logging.getLogger("anime_refresher.state")

class StateManager:
    def __init__(self, state_file: Path = STATE_FILE):
        self.state_file = state_file
        self.data: Dict[str, Any] = {"series": {}, "history": []}
        self.load()

    def load(self) -> None:
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                if "series" not in self.data:
                    self.data["series"] = {}
                if "history" not in self.data:
                    self.data["history"] = []
            except Exception as e:
                logger.error(f"Failed to load state file: {e}")
                self.data = {"series": {}, "history": []}

    def save(self) -> None:
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save state file: {e}")
