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
        """Queries local AI/Ollama to parse episode numbers from filenames if available."""
        prompt = (
            "You are a file parser. Given these video filenames, extract all distinct episode numbers as a JSON array of integers.\n"
            "Return ONLY a JSON array, for example: [1, 2, 3, 4]. No explanations.\n\n"
            "Filenames:\n" + "\n".join(filenames[:50])
        )
        try:
            with httpx.Client(timeout=1.0) as client:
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
                        for val in parsed.values():
                            if isinstance(val, list):
                                return {int(x) for x in val if str(x).isdigit()}
        except Exception as e:
            logger.debug(f"AI episode extraction unavailable or timed out: {e}")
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
            # 1. Primary: Fast deterministic pattern matching against existing files
            sample = existing_filenames[0]
            ext = downloaded_ext if downloaded_ext else Path(sample).suffix
            stem = Path(sample).stem

            # Match Season/Episode format (e.g. S01E05, S1E05, 1x05)
            m_season = re.search(r'^(.*?)(S(\d+)E|(?:\b(\d+))x)(\d{1,4})(.*)$', stem, re.IGNORECASE)
            if m_season:
                prefix = m_season.group(1)
                season_prefix = m_season.group(2)
                sample_digits = len(m_season.group(5))
                suffix_extra = m_season.group(6).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                # If season prefix was S01E, rebuild with same season
                s_match = re.match(r'^(S\d+E|(?:\d+)x)', season_prefix, re.IGNORECASE)
                if s_match:
                    return f"{prefix}{s_match.group(1)}{formatted_ep}{suffix_extra}{ext}"

            # Match Episode / EP / E explicit tag (e.g. "Show - Episode 01", "Show EP01")
            m_ep_tag = re.search(r'^(.*?)(?:\s+-\s+|\s+)(Episode|EP|E)\s*(\d{1,4})(.*)$', stem, re.IGNORECASE)
            if m_ep_tag:
                prefix = m_ep_tag.group(1).strip()
                tag = m_ep_tag.group(2)
                sample_digits = len(m_ep_tag.group(3))
                suffix_extra = m_ep_tag.group(4).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                sep = " - " if " - " in stem else " "
                return f"{prefix}{sep}{tag} {formatted_ep}{suffix_extra}{ext}"

            # Match standard hyphen pattern: "{prefix} - {ep}{suffix}"
            m_hyphen = re.search(r'^(.*?)\s*-\s*(\d{1,4})(.*)$', stem)
            if m_hyphen:
                prefix = m_hyphen.group(1).strip()
                sample_digits = len(m_hyphen.group(2))
                suffix_extra = m_hyphen.group(3).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                return f"{prefix} - {formatted_ep}{suffix_extra}{ext}"

            # Match spaced pattern without hyphen: "{prefix} {ep}{suffix}"
            m_space = re.search(r'^(.*?)\s+(\d{1,4})(.*)$', stem)
            if m_space:
                prefix = m_space.group(1).strip()
                sample_digits = len(m_space.group(2))
                suffix_extra = m_space.group(3).rstrip()
                formatted_ep = f"{episode_num:0{max(sample_digits, 2)}d}"
                return f"{prefix} {formatted_ep}{suffix_extra}{ext}"

            # 2. Secondary: Fallback to AI helper if available
            suggested = self._ollama_format_name(existing_filenames, episode_num, downloaded_ext)
            if suggested:
                if downloaded_ext:
                    suggested = Path(suggested).with_suffix(downloaded_ext).name
                return suggested

        # Default standard format
        return f"{anime_folder_name} - {episode_num:02d}{downloaded_ext}"

    def is_title_match(self, folder_title: str, candidate_title: str) -> bool:
        """
        Determines whether a local anime folder title and a search result candidate title
        refer to the exact same anime franchise and season.
        Uses fast-path sanitized string comparison, falling back to local AI model deduction.
        """
        if not folder_title or not candidate_title:
            return False

        # 1. Fast Path: Normalized exact comparison
        norm_folder = re.sub(r'[^\w\s]', ' ', folder_title).strip().lower()
        norm_cand = re.sub(r'[^\w\s]', ' ', candidate_title).strip().lower()

        # Collapse whitespace
        norm_folder = re.sub(r'\s+', ' ', norm_folder)
        norm_cand = re.sub(r'\s+', ' ', norm_cand)

        if norm_folder == norm_cand:
            logger.debug(f"[Fast Match] '{folder_title}' == '{candidate_title}'")
            return True

        # Normalize common season shorthand (e.g. "s2" -> "season 2", "3rd season" -> "season 3")
        s_folder = re.sub(r'\bs(\d+)\b', r'season \1', norm_folder)
        s_cand = re.sub(r'\bs(\d+)\b', r'season \1', norm_cand)
        s_folder = re.sub(r'(\d+)(?:st|nd|rd|th)\s+season', r'season \1', s_folder)
        s_cand = re.sub(r'(\d+)(?:st|nd|rd|th)\s+season', r'season \1', s_cand)

        if s_folder == s_cand:
            logger.debug(f"[Fast Season Match] '{folder_title}' == '{candidate_title}'")
            return True

        # 2. AI Path: Consult local AI / Ollama for semantic deduction
        logger.debug(f"Titles differ. Consulting AI for match: '{folder_title}' vs '{candidate_title}'...")
        prompt = (
            f"You are an anime title comparator.\n"
            f"Folder Title: \"{folder_title}\"\n"
            f"Search Result Title: \"{candidate_title}\"\n\n"
            f"Do these two titles refer to the exact same anime series and season? "
            f"Consider alternative English/Japanese titles, Roman numerals, and season abbreviations (e.g. 'S3' = 'Season 3'), but differentiate separate franchises (e.g. 'Granblue Fantasy' is NOT 'Grand Blue').\n"
            f"Return ONLY a JSON object: {{\"match\": true}} or {{\"match\": false}}."
        )

        try:
            with httpx.Client(timeout=2.5) as client:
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
                    if isinstance(parsed, dict) and "match" in parsed:
                        is_matched = bool(parsed["match"])
                        logger.debug(f"AI match decision for '{folder_title}' vs '{candidate_title}': {is_matched}")
                        return is_matched
        except Exception as e:
            logger.debug(f"AI title matching unavailable or timed out: {e}")

        # Default to False if AI is unreachable or unsure to prevent downloading incorrect anime
        return False


