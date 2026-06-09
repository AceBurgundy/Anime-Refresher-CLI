import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Set
from config import TARGET_DIR, VIDEO_EXTENSIONS
from core.ai_helper import AIHelper

logger = logging.getLogger("anime_refresher.scanner")

@dataclass
class AnimeLocalState:
    folder_name: str
    folder_path: Path
    existing_files: List[str]
    downloaded_episodes: Set[int]

class LocalScanner:
    def __init__(self, target_dir: Path = TARGET_DIR, ai_helper: AIHelper = None):
        self.target_dir = target_dir
        self.ai_helper = ai_helper or AIHelper()

    def scan(self) -> Dict[str, AnimeLocalState]:
        """Scans the unwatched anime target directory and returns mapping of folder name to state."""
        if not self.target_dir.exists():
            logger.error(f"Target directory {self.target_dir} does not exist!")
            return {}

        results: Dict[str, AnimeLocalState] = {}
        for entry in self.target_dir.iterdir():
            if not entry.is_dir():
                continue
            
            # Skip hidden or system folders
            if entry.name.startswith(".") or entry.name.lower() in ("temp", "$recycle.bin"):
                continue

            # Gather video files
            video_files = [
                f.name for f in entry.iterdir()
                if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS
            ]

            # Parse episode numbers
            episodes = self.ai_helper.parse_episode_numbers(video_files)
            
            state = AnimeLocalState(
                folder_name=entry.name,
                folder_path=entry,
                existing_files=video_files,
                downloaded_episodes=episodes
            )
            results[entry.name] = state
            logger.debug(f"Scanned '{entry.name}': {len(video_files)} files, episodes found: {sorted(episodes)}")

        logger.info(f"Scanned {len(results)} local anime directories in {self.target_dir}")
        return results
