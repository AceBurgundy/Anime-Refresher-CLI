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
        """Extracts unique episode integers from a list of filenames using regex with Ollama fallback."""
        if not filenames:
            return set()

        # Fast deterministic regex parsing
        episodes_regex = self._regex_extract_episodes(filenames)
        if len(episodes_regex) == len(filenames) or (len(episodes_regex) > 0 and len(filenames) <= len(episodes_regex) + 2):
            logger.debug(f"Regex extracted {len(episodes_regex)} episodes: {sorted(episodes_regex)}")
            return episodes_regex

        # If regex couldn't resolve all files, consult Ollama
        logger.debug(f"Ambiguous filenames detected ({len(episodes_regex)}/{len(filenames)} parsed). Consulting Ollama...")
        episodes_ai = self._ollama_extract_episodes(filenames)
        if episodes_ai:
            logger.debug(f"Ollama extracted episodes: {episodes_ai}")
            return episodes_ai

        return episodes_regex

    def _ollama_extract_episodes(self, filenames: List[str]) -> Optional[Set[int]]:
        """Queries local Ollama to parse episode numbers from filenames."""
        prompt = (
            "You are a file parser. Given these video filenames, extract all distinct episode numbers as a JSON array of integers.\n"
            "Return ONLY a JSON array, for example: [1, 2, 3, 4]. No explanations.\n\n"
            "Filenames:\n" + "\n".join(filenames[:50])
        )
        try:
            with httpx.Client(timeout=8.0) as client:
                res = client.post(
                    f"{self.host}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "format": "json"
                    }
                )
                if res.status_code == 200:
                    data = res.json()
                    raw_response = data.get("response", "").strip()
                    parsed = json.loads(raw_response)
                    if isinstance(parsed, list):
                        return {int(x) for x in parsed if isinstance(x, (int, float, str)) and str(x).isdigit()}
                    elif isinstance(parsed, dict):
                        # Some models return {"episodes": [1, 2]} or {"result": [1, 2]}
                        for val in parsed.values():
                            if isinstance(val, list):
                                return {int(x) for x in val if str(x).isdigit()}
        except Exception as e:
            logger.debug(f"Ollama request failed or timed out: {e}")
        return None

    def _regex_extract_episodes(self, filenames: List[str]) -> Set[int]:
        """Deterministic regex parsing for anime episode numbers."""
        episodes = set()
        for name in filenames:
            stem = Path(name).stem

            # 1. Hyphen delimiter: ' - 01' (greedy search for last hyphen delimiter)
            m = re.search(r'\s+-\s+(\d{1,4})(?:v\d)?(?:\s*\[|\s*\(|\s*$)', stem)
            if m:
                episodes.add(int(m.group(1)))
                continue

            # 2. Episode / EP / E prefix: 'Episode 01', 'EP 01', 'E01'
            m = re.search(r'(?:\bEpisode\s*|\bEP\s*|\bE)(\d{1,4})(?:v\d)?(?:\s*\[|\s*\(|\s*$)', stem, re.IGNORECASE)
            if m:
                episodes.add(int(m.group(1)))
                continue

            # 3. S01E05 or 1x05
            m = re.search(r'(?:S\d+E|(?:\b\d+)x)(\d{1,4})', stem, re.IGNORECASE)
            if m:
                episodes.add(int(m.group(1)))
                continue

            # 4. Trailing integer at the end of the stem (ignoring trailing tags like [1080p], (1080p), [HASH])
            clean = re.sub(r'\[.*?\]|\(.*?\)', '', stem).strip()
            m = re.search(r'(?:^|[\s_.])(\d{1,4})(?:v\d)?$', clean)
            if m:
                episodes.add(int(m.group(1)))
                continue

            # 5. Last standalone integer in clean string
            matches = re.findall(r'\b(\d{1,4})\b', clean)
            if matches:
                episodes.add(int(matches[-1]))

        return episodes

    def format_sequential_filename(
        self,
        anime_folder_name: str,
        existing_filenames: List[str],
        episode_num: int,
        downloaded_ext: str = ".mp4"
    ) -> str:
        """Generates a sequential filename matching the existing naming pattern in the folder."""
        if existing_filenames:
            # Try Ollama prompt first
            suggested = self._ollama_format_name(existing_filenames, episode_num, downloaded_ext)
            if suggested:
                if downloaded_ext:
                    suggested = Path(suggested).with_suffix(downloaded_ext).name
                return suggested

            # Deterministic Pattern Match Fallback
            # Check pattern of first existing video file
            sample = existing_filenames[0]
            ext = downloaded_ext if downloaded_ext else Path(sample).suffix
            
            # Match pattern: "{prefix} - {ep}{suffix}" (greedy prefix to catch the last ' - <digits>')
            m = re.search(r'^(.*?)\s*-\s*(\d{1,4})(.*)$', Path(sample).stem)
            if m:
                prefix = m.group(1).strip()
                sample_digits = len(m.group(2))
                suffix_extra = m.group(3).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                return f"{prefix} - {formatted_ep}{suffix_extra}{ext}"

            # Fallback pattern without hyphen: "{prefix} {ep}{suffix}"
            m = re.search(r'^(.*?)\s+(\d{1,4})(.*)$', Path(sample).stem)
            if m:
                prefix = m.group(1).strip()
                sample_digits = len(m.group(2))
                suffix_extra = m.group(3).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                return f"{prefix} {formatted_ep}{suffix_extra}{ext}"

        # Default standard format
        return f"{anime_folder_name} - {episode_num:02d}{downloaded_ext}"

    def _ollama_format_name(self, existing_filenames: List[str], episode_num: int, ext: str) -> Optional[str]:
        prompt = (
            f"Here are existing filenames in an anime folder:\n"
            + "\n".join(existing_filenames[:5]) +
            f"\n\nBased strictly on the naming pattern above, generate the exact filename for episode {episode_num}.\n"
            f"Output ONLY the filename (including the extension '{ext}'), with NO surrounding text or quotes."
        )
        try:
            with httpx.Client(timeout=15.0) as client:
                res = client.post(
                    f"{self.host}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False
                    }
                )
                if res.status_code == 200:
                    data = res.json()
                    name = data.get("response", "").strip().strip('"').strip("'").strip("`")
                    if name and not "\n" in name and str(episode_num) in name:
                        return name
        except Exception as e:
            logger.debug(f"Ollama filename format failed: {e}")
        return None
