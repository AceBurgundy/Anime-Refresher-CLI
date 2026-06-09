import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from config import STATE_FILE

logger = logging.getLogger("anime_refresher.state")

class StateManager:
    def __init__(self, state_file: Path = STATE_FILE):
        self.state_file = state_file
        self.data: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read state file {self.state_file}: {e}. Creating new state.")
        return {
            "fallback_retries": {},
            "history": []
        }

    def save(self) -> None:
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to write state file {self.state_file}: {e}")

    def get_viewed_count(self, anime_title: str, episode_num: int) -> int:
        retries = self.data.get("fallback_retries", {})
        anime_retries = retries.get(anime_title, {})
        return anime_retries.get(str(episode_num), 0)

    def increment_viewed_count(self, anime_title: str, episode_num: int) -> int:
        if "fallback_retries" not in self.data:
            self.data["fallback_retries"] = {}
        if anime_title not in self.data["fallback_retries"]:
            self.data["fallback_retries"][anime_title] = {}
        
        current = self.data["fallback_retries"][anime_title].get(str(episode_num), 0)
        new_count = current + 1
        self.data["fallback_retries"][anime_title][str(episode_num)] = new_count
        self.save()
        return new_count

    def reset_viewed_count(self, anime_title: str, episode_num: int) -> None:
        if "fallback_retries" in self.data and anime_title in self.data["fallback_retries"]:
            if str(episode_num) in self.data["fallback_retries"][anime_title]:
                del self.data["fallback_retries"][anime_title][str(episode_num)]
                self.save()

    def record_run(self, downloaded: int, errors: int, notes: str = "") -> None:
        if "history" not in self.data:
            self.data["history"] = []
        
        self.data["history"].append({
            "timestamp": datetime.now().isoformat(),
            "downloaded": downloaded,
            "errors": errors,
            "notes": notes
        })
        # Keep only the last 50 runs in history
        self.data["history"] = self.data["history"][-50:]
        self.save()
