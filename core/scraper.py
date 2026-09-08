import asyncio
import io
import json
import logging
import random
import re
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any, Callable
from urllib.parse import urljoin
import httpx


from thefuzz import fuzz
from playwright.async_api import async_playwright, Page, BrowserContext, Browser, TimeoutError as PlaywrightTimeoutError

try:
    from camoufox.async_api import AsyncCamoufox
    CAMOUFOX_AVAILABLE = True
except ImportError:
    CAMOUFOX_AVAILABLE = False

from config import (
    BASE_URLS,
    HEADLESS,
    FALLBACK_MAX_RETRIES,
    PROJECT_DIR,
    BROWSER_TYPE,
    AUDIO_PREFERENCE,
    PREFERRED_RESOLUTION,
)
from constants import (
    POSTER_CSS_SELECTOR,
    POSTER_FILENAME,
    DEFAULT_PREFERRED_RESOLUTION,
    VALID_RESOLUTIONS,
    RESOLUTION_PRIORITY_MAP,
)
from core.ai_helper import AIHelper
from core.state_manager import StateManager


logger = logging.getLogger("anime_refresher.scraper")

@dataclass
class AnimepaheItem:
    title: str
    episode_num: int
    play_url: str
    anime_session: str = ""

class AnimepaheScraper:
    def __init__(
        self,
        state_manager: StateManager,
        base_urls: List[str] = None,
        headless: bool = HEADLESS,
        browser_type: str = BROWSER_TYPE,
        audio_preference: str = AUDIO_PREFERENCE,
        preferred_resolution: str = PREFERRED_RESOLUTION
    ):
        self.state_manager = state_manager
        self.base_urls = base_urls or BASE_URLS
        self.headless = headless
        self.browser_type = browser_type.lower()
        self.audio_preference = audio_preference.lower()
        self.preferred_resolution = preferred_resolution.lower().rstrip("p")
        self.active_base_url = self.base_urls[0]
        self.ai_helper = AIHelper()
        self.profile_dir = PROJECT_DIR / ".browser_profile"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.debug_dir = PROJECT_DIR / "debug_screenshots"
        self.debug_dir.mkdir(parents=True, exist_ok=True)

        
        self.camoufox_cm = None

        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def start(self):
        logger.debug(f"Initializing scraper browser (Engine: {self.browser_type}, Headless: {self.headless})...")
        
        if self.browser_type in ("firefox", "camoufox") and CAMOUFOX_AVAILABLE:
            logger.info("Launching Camoufox stealth anti-detect engine...")
            self.camoufox_cm = AsyncCamoufox(headless=self.headless)
            self.browser = await self.camoufox_cm.__aenter__()
            self.page = await self.browser.new_page()
            self.context = self.page.context
        else:
            self.playwright = await async_playwright().start()
            if self.browser_type == "firefox":
                self.browser = await self.playwright.firefox.launch(
                    headless=self.headless,
                    firefox_user_prefs={
                        "dom.webdriver.enabled": False,
                        "useAutomationExtension": False,
                        "general.useragent.override": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0"
                    }
                )
                self.context = await self.browser.new_context(
                    viewport={"width": 1920, "height": 1080},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
                    locale="en-US"
                )
                self.page = await self.context.new_page()
            else:
                self.context = await self.playwright.chromium.launch_persistent_context(
                    str(self.profile_dir.resolve()),
                    headless=self.headless,
                    channel="chrome",
                    ignore_default_args=["--enable-automation"],
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-infobars",
                        "--disable-dev-shm-usage",
                        "--window-size=1920,1080"
                    ],
                    viewport={"width": 1920, "height": 1080},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                    locale="en-US"
                )
                self.page = await self.context.new_page()

        logger.info(f"Browser started successfully (Engine: {self.browser_type.capitalize()}, Headless: {self.headless})")

    async def close(self):
        logger.debug("Closing browser session...")
        if hasattr(self, "page") and self.page:
            try:
                await self.page.close()
            except Exception:
                pass
        if self.context:
            try:
                await self.context.close()
            except Exception:
                pass
        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
        if self.camoufox_cm:
            try:
                await self.camoufox_cm.__aexit__(None, None, None)
            except Exception:
                pass
        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass

    async def _create_page(self) -> Page:
        if hasattr(self, "page") and self.page and not self.page.is_closed():
            return self.page
        if self.context:
            self.page = await self.context.new_page()
            return self.page
        raise RuntimeError("Browser context is not initialized")

    async def jitter(self, min_sec: float = 1.0, max_sec: float = 2.5):
        """Randomized human-like jitter delay."""
        delay = random.uniform(min_sec, max_sec)
        await asyncio.sleep(delay)

    async def _handle_cloudflare_if_present(self, page: Page, max_wait: int = 40) -> bool:
        """Detects and waits for Cloudflare Turnstile / Managed challenge clearance."""
        for sec in range(0, max_wait, 2):
            try:
                title = await page.title()
            except Exception:
                title = ""

            title_clean = title.strip()
            is_cf_challenge = (
                not title_clean
                or "Just a moment" in title
                or title.startswith("Loading")
                or "Attention Required" in title
                or "Turnstile" in title
                or "Cloudflare" in title
                or "502" in title
                or "503" in title
                or "520" in title
                or "403" in title
            )

            if not is_cf_challenge:
                # Double check DOM has rendered content
                try:
                    has_content = await page.evaluate('''() => {
                        return Boolean(document.querySelector('nav, .navbar, .theatre, .episode, #search, .theatre-info, h1, body') && document.body && document.body.innerText.length > 50);
                    }''')
                    if has_content:
                        logger.debug(f"Cloudflare verification cleared (Title: '{title}')")
                        return True
                except Exception:
                    pass

            logger.debug(f"Cloudflare wait ({sec+2}s/{max_wait}s): Title = '{title}'")
            
            # Check frames for Turnstile checkbox
            try:
                for frame in page.frames:
                    if "cloudflare" in frame.url or "turnstile" in frame.url or "challenge" in frame.url:
                        box = await frame.query_selector("input[type='checkbox'], .ctp-checkbox-label, #cf-stage, #challenge-stage")
                        if box:
                            logger.debug("Found Cloudflare Turnstile checkbox. Clicking...")
                            await box.click()
            except Exception:
                pass

            await asyncio.sleep(2)

        try:
            title = await page.title()
            title_clean = title.strip()
            is_valid = (
                title_clean != ""
                and "Just a moment" not in title
                and not title.startswith("Loading")
                and "Attention Required" not in title
                and "Turnstile" not in title
                and "Cloudflare" not in title
            )
            return is_valid
        except Exception:
            return False

    async def find_active_mirror(self) -> str:
        """Tests base URLs and returns the first responsive Animepahe mirror."""
        page = await self._create_page()
        for url in self.base_urls:
            try:
                logger.info(f"Testing mirror connection: {url}")
                await page.goto(url, wait_until="commit", timeout=25000)
                passed = await self._handle_cloudflare_if_present(page, max_wait=30)
                if passed:
                    self.active_base_url = url
                    logger.info(f"Selected active Animepahe mirror: {self.active_base_url}")
                    return url
            except Exception as e:
                logger.debug(f"Mirror {url} failed: {e}")

        logger.warning("No Animepahe mirror passed Cloudflare challenge verification.")
        self.active_base_url = self.base_urls[0]
        return self.base_urls[0]

    async def scrape_recent_releases(self, max_pages: int = 3) -> List[Dict[str, Any]]:
        """Scrapes recent episode release cards across pages 1 to max_pages."""
        page = await self._create_page()
        releases: List[Dict[str, Any]] = []

        try:
            for page_num in range(1, max_pages + 1):
                url = f"{self.active_base_url}/?page={page_num}" if page_num > 1 else self.active_base_url
                logger.info(f"Scraping recent releases (Page {page_num}/{max_pages}): {url}")
                await page.goto(url, wait_until="commit", timeout=30000)
                await self._handle_cloudflare_if_present(page, max_wait=35)
                await self.jitter(1.0, 2.0)

                # Strategy 1: Fetch internal airing API
                api_items = await page.evaluate(f'''async () => {{
                    try {{
                        const res = await fetch('/api?m=airing&page={page_num}');
                        if (res.ok) {{
                            const json = await res.json();
                            return json.data || [];
                        }}
                    }} catch (e) {{}}
                    return [];
                }}''')

                if api_items:
                    logger.info(f"Page {page_num}: Retrieved {len(api_items)} releases via internal API.")
                    for item in api_items:
                        title = item.get("anime_title") or item.get("title", "")
                        ep_num = item.get("episode", 0)
                        session = item.get("session", "")
                        anime_session = item.get("anime_session", "")
                        
                        if anime_session and session:
                            play_url = urljoin(self.active_base_url, f"/play/{anime_session}/{session}")
                        else:
                            play_url = urljoin(self.active_base_url, f"/play/{session}")

                        releases.append({
                            "title": title.strip(),
                            "episode_num": int(ep_num) if str(ep_num).isdigit() else 0,
                            "play_url": play_url,
                            "anime_session": anime_session
                        })
                    continue

                # Strategy 2: DOM fallback
                logger.debug("Parsing DOM for latest releases...")
                items = await page.evaluate('''() => {
                    const results = [];
                    const cards = document.querySelectorAll('.episode-wrap, .episode, .latest-release');
                    cards.forEach(card => {
                        const titleEl = card.querySelector('.episode-title, .title a, h2 a, a[title]');
                        const playEl = card.querySelector('.play, a.play, a[href*="/play/"]');
                        const epEl = card.querySelector('.episode-number, .episode-num');

                        let title = titleEl ? (titleEl.getAttribute('title') || titleEl.textContent.trim()) : '';
                        let playHref = playEl ? playEl.getAttribute('href') : (titleEl ? titleEl.getAttribute('href') : '');
                        let epText = epEl ? epEl.textContent.trim() : '';

                        if (title && playHref) {
                            results.push({
                                title: title,
                                play_href: playHref,
                                episode_text: epText
                            });
                        }
                    });
                    return results;
                }''')

                for it in items:
                    raw_title = it.get("title", "").strip()
                    play_href = it.get("play_href", "").strip()
                    ep_text = it.get("episode_text", "").strip()

                    ep_match = re.search(r'(\d+)', ep_text) or re.search(r'Episode\s*(\d+)', raw_title, re.IGNORECASE)
                    ep_num = int(ep_match.group(1)) if ep_match else 0

                    full_play_url = urljoin(self.active_base_url, play_href)
                    anime_session_match = re.search(r'/play/([a-zA-Z0-9\-]+)/', play_href)
                    anime_session = anime_session_match.group(1) if anime_session_match else ""

                    releases.append({
                        "title": raw_title,
                        "episode_num": ep_num,
                        "play_url": full_play_url,
                        "anime_session": anime_session
                    })

                await self.jitter(1.0, 2.0)

            logger.info(f"Total scraped releases across {max_pages} pages: {len(releases)}")
            return releases
        except Exception as e:
            logger.error(f"Error scraping recent releases: {e}", exc_info=True)
            return releases

    def match_local_anime(self, web_title: str, local_folder_names: List[str], threshold: int = 85) -> Optional[str]:
        """Fuzzy matching local folder names against web titles."""
        clean_web = re.sub(r'[^\w\s]', ' ', web_title).lower()
        best_match = None
        best_score = 0

        for local_folder in local_folder_names:
            clean_local = re.sub(r'[^\w\s]', ' ', local_folder).lower()
            score = fuzz.token_set_ratio(clean_web, clean_local)
            if score > best_score and score >= threshold:
                best_score = score
                best_match = local_folder

        if best_match:
            logger.debug(f"Fuzzy match: '{web_title}' -> '{best_match}' (score: {best_score}/100)")
        return best_match

    async def _ensure_on_mirror(self, page: Page) -> bool:
        """Ensures the page is currently navigated to the active Animepahe mirror with Cloudflare cleared."""
        try:
            current_url = page.url or ""
            current_title = ""
            try:
                current_title = await page.title()
            except Exception:
                pass

            needs_nav = (
                not current_url
                or current_url == "about:blank"
                or not current_url.startswith(self.active_base_url)
                or "__cf_chl" in current_url
                or "Loading" in current_title
                or "Just a moment" in current_title
                or "Attention Required" in current_title
            )

            if needs_nav:
                logger.debug(f"Ensuring page is on active mirror ({self.active_base_url}), currently at '{current_url}'")
                await page.goto(self.active_base_url, wait_until="commit", timeout=20000)
                passed = await self._handle_cloudflare_if_present(page, max_wait=25)
                return passed
            return True
        except Exception as e:
            logger.debug(f"Error ensuring mirror navigation: {e}")
            return False

    async def _execute_single_search_api_call(self, page: Page, query_str: str) -> List[Dict[str, Any]]:
        """Executes a single search API request against Animepahe via browser page evaluate."""
        try:
            await self._ensure_on_mirror(page)
            eval_result = await asyncio.wait_for(
                page.evaluate('''async (queryTitle) => {
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), 8000);
                    try {
                        const res = await fetch('/api?m=search&q=' + encodeURIComponent(queryTitle), {
                            signal: controller.signal,
                            headers: { 'Accept': 'application/json' }
                        });
                        clearTimeout(timeoutId);
                        if (res.ok) {
                            const json = await res.json();
                            return { status: res.status, data: json.data || [] };
                        }
                        return { status: res.status, error: 'HTTP ' + res.status };
                    } catch (e) {
                        clearTimeout(timeoutId);
                        return { status: 0, error: e.toString() };
                    }
                }''', query_str),
                timeout=12.0
            )

            if isinstance(eval_result, dict):
                status = eval_result.get("status", 0)
                if status in (403, 503, 520):
                    logger.warning(f"Search API returned status {status} (Cloudflare challenge suspected). Waiting for clearance...")
                    passed = await self._handle_cloudflare_if_present(page, max_wait=20)
                    if passed:
                        return await self._execute_single_search_api_call(page, query_str)
                data = eval_result.get("data")
                if data is not None:
                    return data
                if eval_result.get("error"):
                    logger.debug(f"Search API returned error for '{query_str}': {eval_result.get('error')}")
            elif isinstance(eval_result, list):
                return eval_result
            return []
        except Exception as e:
            logger.debug(f"Search API error for '{query_str}': {e}")
            return []

    async def _resolve_jikan_romaji_alias(self, english_title: str) -> Optional[str]:
        """Queries the free public Jikan/MAL API to resolve an English title to official Romaji title."""
        try:
            url = f"https://api.jikan.moe/v4/anime?q={urllib.parse.quote(english_title)}&limit=1"
            async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    data = res.json().get("data", [])
                    if data:
                        top = data[0]
                        romaji = top.get("title") or top.get("title_japanese")
                        if romaji and romaji.lower() != english_title.lower():
                            logger.info(f"[Alias Bridge] Resolved '{english_title}' -> Romaji: '{romaji}'")
                            return romaji
        except Exception as e:
            logger.debug(f"Jikan alias resolution unavailable: {e}")
        return None

    async def search_anime_title(self, title: str) -> List[Dict[str, Any]]:
        """
        Queries Animepahe's internal search API using a multi-tier progressive query strategy:
        1. Full cleaned title.
        2. Base franchise title (stripped of Roman numerals, Season X, arc subtitles).
        3. Significant keyword pruning (stopwords removed).
        4. Public metadata alias bridge (Jikan Romaji resolution).
        """
        page = await self._create_page()
        try:
            await self._ensure_on_mirror(page)

            # Tier 1 - 3: Progressive decomposed queries
            queries = self.ai_helper.decompose_search_queries(title)
            for idx, q in enumerate(queries, start=1):
                logger.debug(f"[Search Tier {idx}] Querying Animepahe: '{q}'")
                results = await self._execute_single_search_api_call(page, q)
                if results:
                    logger.debug(f"[Search Tier {idx}] Found {len(results)} candidate(s) for query: '{q}'")
                    return results

            # Tier 4: Jikan public open alias bridge
            romaji_alias = await self._resolve_jikan_romaji_alias(title)
            if romaji_alias:
                logger.debug(f"[Search Tier 4] Querying Animepahe with Romaji alias: '{romaji_alias}'")
                results = await self._execute_single_search_api_call(page, romaji_alias)
                if results:
                    return results

            logger.debug(f"All progressive search tiers yielded 0 results for '{title}'")
            return []
        except Exception as e:
            logger.error(f"Error executing search queries for '{title}': {e}")
            return []

    async def fetch_poster_for_anime(
        self,
        anime_session_or_id: str = "",
        title: str = "",
        poster_url: Optional[str] = None
    ) -> Optional[bytes]:
        """
        Downloads high-resolution anime poster image bytes.
        If poster_url is provided directly from search metadata, downloads it immediately.
        Otherwise navigates to the anime overview page to extract and download the poster.
        """
        # Fast-path: Direct poster download from URL
        if poster_url:
            try:
                full_url = urljoin(self.active_base_url, poster_url)
                logger.info(f"Downloading poster artwork from metadata URL: {full_url}")
                async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                    res = await client.get(full_url)
                    if res.status_code == 200 and len(res.content) > 1000:
                        return res.content
            except Exception as e:
                logger.debug(f"Direct poster download failed: {e}")

        page = await self._create_page()
        try:
            target_url = None
            if anime_session_or_id:
                target_url = urljoin(self.active_base_url, f"/anime/{anime_session_or_id}")
            elif title:
                # Search via search API
                search_results = await self.search_anime_title(title)
                if search_results:
                    session = search_results[0].get("session", "")
                    if session:
                        target_url = urljoin(self.active_base_url, f"/anime/{session}")

            if not target_url:
                logger.warning(f"Could not determine anime URL to fetch poster for '{title}'")
                return None

            logger.info(f"Fetching poster artwork from overview page: {target_url}")
            await page.goto(target_url, wait_until="commit", timeout=25000)
            await self._handle_cloudflare_if_present(page, max_wait=30)
            await self.jitter(1.0, 1.5)

            # Extract poster URL from .anime-poster a, .anime-poster img
            extracted_poster_url = await page.evaluate('''() => {
                const posterContainer = document.querySelector('.anime-poster');
                if (posterContainer) {
                    const a = posterContainer.querySelector('a');
                    if (a && a.href && !a.href.includes('youtube')) return a.href;
                    const img = posterContainer.querySelector('img');
                    if (img) {
                        return img.getAttribute('data-src') || img.src || '';
                    }
                }
                const fallbackImg = document.querySelector('.poster-image img, img.poster, .anime-cover img');
                if (fallbackImg) {
                    return fallbackImg.getAttribute('data-src') || fallbackImg.src || '';
                }
                return null;
            }''')

            if not extracted_poster_url:
                logger.warning(f"No poster URL found in DOM for '{title}' at {target_url}")
                return None

            full_poster_url = urljoin(self.active_base_url, extracted_poster_url)
            logger.info(f"Downloading poster image: {full_poster_url}")

            # Download poster image bytes using browser context cookies
            cookies_list = await self.context.cookies()
            cookies_dict = {c["name"]: c["value"] for c in cookies_list}
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
                "Referer": target_url
            }

            async with httpx.AsyncClient(headers=headers, cookies=cookies_dict, follow_redirects=True, timeout=30.0) as client:
                res = await client.get(full_poster_url)
                if res.status_code == 200 and len(res.content) > 1000:
                    logger.info(f"Successfully retrieved poster bytes ({len(res.content)} bytes)")
                    return res.content

            # Fallback: fetch via page context evaluate
            logger.debug("Fetching poster bytes via browser page context...")
            b64_data = await page.evaluate(f'''async () => {{
                try {{
                    const r = await fetch('{full_poster_url}');
                    if (r.ok) {{
                        const blob = await r.blob();
                        return new Promise((resolve) => {{
                            const reader = new FileReader();
                            reader.onloadend = () => resolve(reader.result);
                            reader.readAsDataURL(blob);
                        }});
                    }}
                }} catch (e) {{}}
                return null;
            }}''')

            if b64_data and "," in b64_data:
                import base64
                header, encoded = b64_data.split(",", 1)
                img_bytes = base64.b64decode(encoded)
                if len(img_bytes) > 1000:
                    return img_bytes

            return None

        except Exception as e:
            logger.error(f"Error fetching poster for '{title}': {e}")
            return None


    def _select_preferred_source(
        self,
        options: List[Dict[str, str]],
        anime_title: str,
        episode_num: int,
        preferred_resolution: Optional[str] = None
    ) -> Optional[Dict[str, str]]:
        """
        Selects download option based on AUDIO_PREFERENCE ('sub', 'dub', 'sub_strict', 'dub_strict')
        and PREFERRED_RESOLUTION ('1080', '720', '480', '360') with closest-resolution fallback routing.
        """
        if not options:
            return None

        subbed_options = [
            opt for opt in options
            if not re.search(r'\b(eng|dub|english)\b', opt["text"], re.IGNORECASE)
        ]
        dubbed_options = [
            opt for opt in options
            if re.search(r'\b(eng|dub|english)\b', opt["text"], re.IGNORECASE)
        ]

        # Strict modes
        if self.audio_preference == "sub_strict":
            usable_options = subbed_options
            if not usable_options:
                logger.info(f"Strict Subbed active: Skipping '{anime_title}' Ep {episode_num} (No subbed release available)")
                return None
        elif self.audio_preference == "dub_strict":
            usable_options = dubbed_options
            if not usable_options:
                logger.info(f"Strict Dubbed active: Skipping '{anime_title}' Ep {episode_num} (No dubbed release available)")
                return None
        elif self.audio_preference == "dub":
            usable_options = dubbed_options if dubbed_options else subbed_options
        else:
            # Default "sub"
            usable_options = subbed_options if subbed_options else dubbed_options

        if not usable_options:
            usable_options = options

        target_res = (preferred_resolution or self.preferred_resolution).lower().rstrip("p")
        if target_res not in RESOLUTION_PRIORITY_MAP:
            target_res = DEFAULT_PREFERRED_RESOLUTION

        exact_res_tag = f"{target_res}p"
        priority_list = RESOLUTION_PRIORITY_MAP.get(target_res, ["1080p", "720p", "480p", "360p"])

        # Check for exact preferred resolution
        has_exact = any(exact_res_tag in opt["text"] for opt in usable_options)
        if has_exact:
            for opt in usable_options:
                if exact_res_tag in opt["text"]:
                    self.state_manager.reset_viewed_count(anime_title, episode_num)
                    logger.info(f"Selected exact preferred {exact_res_tag} ({self.audio_preference.upper()}): '{opt['text']}'")
                    return opt

        # Exact preferred resolution missing -> Execute Wait & Retry Protocol
        viewed_count = self.state_manager.increment_viewed_count(anime_title, episode_num)
        logger.info(f"{exact_res_tag} missing for '{anime_title}' Ep {episode_num}. Retry count: {viewed_count}/{FALLBACK_MAX_RETRIES}")

        if viewed_count < FALLBACK_MAX_RETRIES:
            logger.info(f"Skipping episode {episode_num} for this run awaiting {exact_res_tag} release.")
            return None

        # Threshold reached -> Closest resolution fallback routing
        logger.info(f"Threshold reached ({viewed_count} runs). Falling back to closest available resolution.")
        for res_tag in priority_list:
            match = next((opt for opt in usable_options if res_tag in opt["text"]), None)
            if match:
                logger.info(f"Selected closest fallback resolution '{res_tag}': '{match['text']}'")
                return match

        # Final fallback to first usable option
        if usable_options:
            return usable_options[0]

        return None


    async def get_show_episodes(self, play_url: str) -> Tuple[str, Dict[int, str]]:
        """
        Retrieves all available episode numbers and play URLs for a series using API and DOM.
        """
        page = await self._create_page()
        try:
            logger.info(f"Accessing episode catalog for: {play_url}")
            await page.goto(play_url, wait_until="commit", timeout=30000)
            await self._handle_cloudflare_if_present(page, max_wait=35)
            await self.jitter(1.0, 2.0)

            # Extract anime session and title
            show_info = await page.evaluate('''() => {
                const infoContainer = document.querySelector('.theatre-info');
                let showTitle = '';
                let showHref = '';

                if (infoContainer) {
                    const anchor = infoContainer.querySelector('h1 a, h2 a, a[href*="/anime/"]');
                    if (anchor) {
                        showTitle = anchor.getAttribute('title') || anchor.textContent.trim();
                        showHref = anchor.getAttribute('href') || '';
                    }
                }
                if (!showHref) {
                    const fallbackAnchor = document.querySelector('h1 a, .nav-item a[href*="/anime/"]');
                    if (fallbackAnchor) {
                        showTitle = fallbackAnchor.getAttribute('title') || fallbackAnchor.textContent.trim();
                        showHref = fallbackAnchor.getAttribute('href') || '';
                    }
                }
                return { title: showTitle, href: showHref };
            }''')

            show_title = show_info.get("title", "")
            show_href = show_info.get("href", "")
            
            anime_session = ""
            if show_href:
                m = re.search(r'/anime/([a-zA-Z0-9\-]+)', show_href)
                if m:
                    anime_session = m.group(1)
            
            if not anime_session:
                m = re.search(r'/play/([a-zA-Z0-9\-]+)/', play_url)
                if m:
                    anime_session = m.group(1)

            episodes: Dict[int, str] = {}

            # Fetch via release API if anime_session exists
            if anime_session:
                logger.debug(f"Fetching complete episode list via release API for session: {anime_session}")
                current_p = 1
                while current_p <= 10:
                    api_data = await asyncio.wait_for(
                        page.evaluate(f'''async () => {{
                            const controller = new AbortController();
                            const timeoutId = setTimeout(() => controller.abort(), 8000);
                            try {{
                                const res = await fetch('/api?m=release&id={anime_session}&sort=episode_asc&page={current_p}', {{
                                    signal: controller.signal,
                                    headers: {{ 'Accept': 'application/json' }}
                                }});
                                clearTimeout(timeoutId);
                                if (res.ok) return await res.json();
                            }} catch (e) {{
                                clearTimeout(timeoutId);
                            }}
                            return null;
                        }}'''),
                        timeout=12.0
                    )

                    if not api_data or not api_data.get("data"):
                        break

                    for ep_item in api_data.get("data", []):
                        ep_val = ep_item.get("episode", 0)
                        session_val = ep_item.get("session", "")
                        if str(ep_val).isdigit() and session_val:
                            ep_num = int(ep_val)
                            ep_play_url = urljoin(self.active_base_url, f"/play/{anime_session}/{session_val}")
                            episodes[ep_num] = ep_play_url

                    last_p = api_data.get("last_page", 1)
                    if current_p >= last_p:
                        break
                    current_p += 1

            if episodes:
                logger.info(f"Retrieved {len(episodes)} total episodes for '{show_title or anime_session}' via API.")
                return show_title, episodes

            # DOM Parsing fallback
            if show_href:
                show_url = urljoin(self.active_base_url, show_href)
                logger.debug(f"Navigating to show catalog page: {show_url}")
                await page.goto(show_url, wait_until="commit", timeout=30000)
                await self._handle_cloudflare_if_present(page, max_wait=35)
                await self.jitter(1.0, 2.0)

            episodes_dom = await page.evaluate('''() => {
                const epMap = {};
                const epElements = document.querySelectorAll('.episode-list .episode, .episode-wrap, .episode, a[href*="/play/"]');
                epElements.forEach(el => {
                    const numEl = el.querySelector('.episode-number, .episode-num, .episode-title');
                    const playLink = el.tagName === 'A' ? el : el.querySelector('a[href*="/play/"]');

                    let numText = numEl ? numEl.textContent.trim() : el.textContent.trim();
                    let href = playLink ? playLink.getAttribute('href') : '';

                    if (href) {
                        const m = numText.match(/(\\d+)/);
                        if (m) {
                            const epNum = parseInt(m[1], 10);
                            epMap[epNum] = href;
                        }
                    }
                });
                return epMap;
            }''')

            episodes = {int(k): urljoin(self.active_base_url, v) for k, v in episodes_dom.items()}
            logger.info(f"Retrieved {len(episodes)} total episodes for '{show_title}' via DOM.")
            return show_title, episodes

        except Exception as e:
            logger.error(f"Error fetching show episodes from {play_url}: {e}", exc_info=True)
            return "", {}

    async def download_episode_to_temp(
        self,
        anime_title: str,
        episode_num: int,
        play_url: str,
        temp_target_file: Path,
        preferred_resolution: Optional[str] = None,
        progress_callback: Optional[Callable[[float, int, int, float], None]] = None
    ) -> bool:
        """
        Resolves stream and downloads video directly into temp_target_file using the browser session.
        Guarantees 100% authorization and cookie alignment with Kwik / CDN.
        """
        page = await self._create_page()
        try:
            logger.info(f"Resolving download stream for '{anime_title}' Ep {episode_num}: {play_url}")
            await page.goto(play_url, wait_until="commit", timeout=30000)
            await self._handle_cloudflare_if_present(page, max_wait=35)
            await self.jitter(1.0, 2.0)

            # Click #downloadMenu button to open #pickDownload
            btn = await page.wait_for_selector("#downloadMenu, button.dropdown-toggle, .download", timeout=12000)
            logger.debug("Clicking #downloadMenu dropdown button...")
            await btn.click()
            await asyncio.sleep(1.5)

            # Extract resolution options from #pickDownload
            options = await page.evaluate('''() => {
                const container = document.querySelector('#pickDownload');
                if (!container) return [];
                return Array.from(container.querySelectorAll('a')).map(a => ({
                    text: a.textContent.trim(),
                    href: a.getAttribute('href')
                }));
            }''')

            if not options:
                logger.warning(f"No download options found in dropdown for '{anime_title}' Ep {episode_num}")
                return False

            # Select target option using audio preference and resolution rules
            target_option = self._select_preferred_source(
                options=options,
                anime_title=anime_title,
                episode_num=episode_num,
                preferred_resolution=preferred_resolution
            )
            if not target_option:
                return False

            target_href = target_option["href"]
            logger.info(f"Selected resolution link: '{target_option['text']}' -> {target_href}")


            # Navigate to redirect page
            logger.debug(f"Navigating to redirect page: {target_href}")
            await page.goto(target_href, wait_until="commit", timeout=30000)
            await self._handle_cloudflare_if_present(page, max_wait=30)
            await self.jitter(1.5, 2.5)

            # Extract kwik link
            html_content = await page.content()
            m = re.search(r'https?://(?:kwik\.[a-z]+|pahe\.win)/f/([a-zA-Z0-9]+)', html_content)
            kwik_url = m.group(0) if m else page.url

            if "kwik" in kwik_url or "/f/" in kwik_url:
                logger.debug(f"Navigating to Kwik page: {kwik_url}")
                await page.goto(kwik_url, wait_until="commit", timeout=30000)
                await self._handle_cloudflare_if_present(page, max_wait=30)
                await self.jitter(1.5, 2.5)

            if temp_target_file.exists():
                temp_target_file.unlink()

            logger.info(f"Triggering browser download to temporary path: {temp_target_file}")
            dl_submit = await page.wait_for_selector("form button, button[type='submit'], .button.is-success", timeout=15000)
            if not dl_submit:
                logger.error("Download submit button not found on Kwik page")
                return False

            start_dl_time = time.time()
            async with page.expect_download(timeout=60000) as download_info:
                await dl_submit.click()
            download = await download_info.value

            logger.info(f"Browser download streaming from CDN: {download.url[:80]}...")
            
            # Save download to temp target file
            await download.save_as(str(temp_target_file))

            elapsed = time.time() - start_dl_time
            if temp_target_file.exists() and temp_target_file.stat().st_size > 1024 * 1024:
                file_size = temp_target_file.stat().st_size
                file_mb = file_size / (1024 * 1024)
                speed = file_mb / elapsed if elapsed > 0 else 0
                logger.info(f"Download complete: {file_mb:.2f} MB in {elapsed:.1f}s ({speed:.2f} MB/s)")
                
                if progress_callback:
                    progress_callback(100.0, file_size, file_size, speed)
                return True
            else:
                logger.error(f"Download finished but file {temp_target_file} is missing or too small")
                if temp_target_file.exists():
                    temp_target_file.unlink()
                return False

        except Exception as e:
            logger.error(f"Failed to download '{anime_title}' Ep {episode_num}: {e}", exc_info=True)
            if temp_target_file.exists():
                try:
                    temp_target_file.unlink()
                except Exception:
                    pass
            return False
