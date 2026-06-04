import json
import logging
from pathlib import Path
from typing import Set

logger = logging.getLogger("anime_refresher.safety")

class SafetyViolationError(RuntimeError):
    """Raised when an operation attempts to modify a protected existing file."""
    pass

class SafetyGuard:
    def __init__(self, snapshot_path: Path = None):
        if snapshot_path is None:
            snapshot_path = Path(__file__).resolve().parent.parent / "anime_unwatched_snapshot.json"
        self.snapshot_path = snapshot_path
        self.protected_paths: Set[str] = set()
        self._load_snapshot()

    def _load_snapshot(self):
        if not self.snapshot_path.exists():
            logger.warning(f"Safety snapshot not found at {self.snapshot_path}. Safety guard active in permissive fallback.")
            return
        try:
            with open(self.snapshot_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for item in data.get("files", []):
                p = item.get("path")
                if p:
                    self.protected_paths.add(str(Path(p).resolve()).lower())
            logger.info(f"SafetyGuard armed: {len(self.protected_paths)} existing files strictly protected.")
        except Exception as e:
            logger.error(f"Failed to load safety snapshot: {e}")
