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
        episodes_regex = self._regex_extract_episodes(filenames)
        if len(episodes_regex) == len(filenames):
            return episodes_regex
        episodes_ai = self._ollama_extract_episodes(filenames)
        return episodes_ai or episodes_regex

    def _ollama_extract_episodes(self, filenames: List[str]) -> Optional[Set[int]]:
        prompt = (
            "You are a file parser. Given these video filenames, extract all distinct episode numbers as a JSON array of integers.\n"
            "Return ONLY a JSON array, for example: [1, 2, 3, 4]. No explanations.\n\n"
            "Filenames:\n" + "\n".join(filenames[:50])
        )
        try:
            with httpx.Client(timeout=8.0) as client:
                res = client.post(
                    f"{self.host}/api/generate",
                    json={"model": self.model, "prompt": prompt, "stream": False, "format": "json"}
                )
                if res.status_code == 200:
                    parsed = json.loads(res.json().get("response", ""))
                    if isinstance(parsed, list):
                        return {int(x) for x in parsed if str(x).isdigit()}
        except Exception:
            pass
        return None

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
