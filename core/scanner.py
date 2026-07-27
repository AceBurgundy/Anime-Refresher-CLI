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

@dataclass
class AnimeFolder:
    name: str
    path: Path
    video_files: List[Path]
    episode_numbers: Set[int]

class LocalScanner:
    def __init__(self, target_dir: Path = TARGET_DIR, ai_helper: AIHelper = None):
        self.target_dir = target_dir
        self.ai_helper = ai_helper or AIHelper()

    def scan_unwatched(self) -> List[AnimeFolder]:
        """Scans the target directory and returns list of AnimeFolder instances."""
        if not self.target_dir.exists():
            logger.error(f"Target directory {self.target_dir} does not exist!")
            return []

        folders: List[AnimeFolder] = []
        for entry in self.target_dir.iterdir():
            if not entry.is_dir():
                continue
            
            if entry.name.startswith(".") or entry.name.lower() in ("temp", "$recycle.bin"):
                continue

            video_files = [
                f for f in entry.iterdir()
                if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS
            ]
            file_names = [f.name for f in video_files]
            episodes = self.ai_helper.parse_episode_numbers(file_names)

            folders.append(AnimeFolder(
                name=entry.name,
                path=entry,
                video_files=video_files,
                episode_numbers=episodes
            ))

        logger.info(f"Scanned {len(folders)} local anime directories in {self.target_dir}")
        return folders

    def scan(self) -> Dict[str, AnimeLocalState]:
        """Scans the unwatched anime target directory and returns mapping of folder name to state."""
        unwatched = self.scan_unwatched()
        results: Dict[str, AnimeLocalState] = {}
        for f in unwatched:
            results[f.name] = AnimeLocalState(
                folder_name=f.name,
                folder_path=f.path,
                existing_files=[vf.name for vf in f.video_files],
                downloaded_episodes=f.episode_numbers
            )
        return results
