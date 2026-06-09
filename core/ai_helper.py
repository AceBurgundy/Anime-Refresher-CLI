import json
import logging
import re
from pathlib import Path
from typing import List, Set, Optional
import httpx
from config import OLLAMA_HOST, OLLAMA_MODEL

logger = logging.getLogger("anime_refresher.ai")

class AIHelper:
    def __init__(self, host: str = OLLAMA_HOST, model: str = OLLAMA_MODEL):
        self.host = host.rstrip("/")
        self.model = model

    def parse_episode_numbers(self, filenames: List[str]) -> Set[int]:
        if not filenames:
            return set()
        return self._regex_extract_episodes(filenames)

    def _regex_extract_episodes(self, filenames: List[str]) -> Set[int]:
        episodes = set()
        for name in filenames:
            stem = Path(name).stem
            m = re.search(r'\s+-\s+(\d{1,4})(?:v\d)?(?:\s*\[|\s*\(|\s*$)', stem)
            if m:
                episodes.add(int(m.group(1)))
                continue
            m = re.search(r'(?:\bEpisode\s*|\bEP\s*|\bE)(\d{1,4})', stem, re.IGNORECASE)
            if m:
                episodes.add(int(m.group(1)))
                continue
            m = re.search(r'(?:S\d+E|(?:\b\d+)x)(\d{1,4})', stem, re.IGNORECASE)
            if m:
                episodes.add(int(m.group(1)))
                continue
            clean = re.sub(r'\[.*?\]|\(.*?\)', '', stem).strip()
            matches = re.findall(r'\b(\d{1,4})\b', clean)
            if matches:
                episodes.add(int(matches[-1]))
        return episodes
