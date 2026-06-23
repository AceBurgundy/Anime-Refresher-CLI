import asyncio
import logging
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any
from urllib.parse import urljoin

from thefuzz import fuzz
from playwright.async_api import async_playwright, Page, BrowserContext, Browser, TimeoutError as PlaywrightTimeoutError

try:
    from camoufox.async_api import AsyncCamoufox
    CAMOUFOX_AVAILABLE = True
except ImportError:
    CAMOUFOX_AVAILABLE = False

from config import BASE_URLS, HEADLESS, FALLBACK_MAX_RETRIES, PROJECT_DIR, BROWSER_TYPE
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
        browser_type: str = BROWSER_TYPE
    ):
        self.state_manager = state_manager
        self.base_urls = base_urls or BASE_URLS
        self.headless = headless
        self.browser_type = browser_type.lower()
        self.active_base_url = self.base_urls[0]
        self.profile_dir = PROJECT_DIR / ".browser_profile"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.debug_dir = PROJECT_DIR / "debug_screenshots"
        self.debug_dir.mkdir(parents=True, exist_ok=True)
        
        self.camoufox_cm = None
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None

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

            # pahe.win uses a decoy title 'Attention Required! | Cloudflare - Pahewin' but is actually loaded
            is_cf_challenge = "Just a moment" in title or title.startswith("Loading")
            if not is_cf_challenge and title.strip():
                logger.debug(f"Cloudflare verification cleared (Title: '{title}')")
                return True

            logger.debug(f"Cloudflare wait ({sec+2}s/{max_wait}s): Title = '{title}'")
            
            # Check frames for Turnstile checkbox
            try:
                for frame in page.frames:
                    if "cloudflare" in frame.url or "turnstile" in frame.url:
                        box = await frame.query_selector("input[type='checkbox']") or await frame.query_selector(".ctp-checkbox-label")
                        if box:
                            logger.debug("Found Cloudflare Turnstile checkbox. Clicking...")
                            await box.click()
            except Exception:
                pass

            await asyncio.sleep(2)

        title = await page.title()
        return "Just a moment" not in title and not title.startswith("Loading")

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
                while current_p <= 10:  # Safety cap at 10 pages (~300+ episodes)
                    api_data = await page.evaluate(f'''async () => {{
                        try {{
                            const res = await fetch('/api?m=release&id={anime_session}&sort=episode_asc&page={current_p}');
                            if (res.ok) return await res.json();
                        }} catch (e) {{}}
                        return null;
                    }}''')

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

    async def resolve_download_stream(
        self,
        anime_title: str,
        episode_num: int,
        play_url: str
    ) -> Optional[Tuple[str, Dict[str, str], Dict[str, str]]]:
        """
        Resolves the 1080p stream URL for the episode:
        1. Opens play page.
        2. Clicks #downloadMenu to reveal #pickDownload.
        3. Filters English/Dub options, selects 1080p (or handles fallback threshold).
        4. Navigates to pahe.win redirect link and extracts Kwik link.
        5. Submits Kwik form and captures direct CDN download URL.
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

            logger.debug(f"Available download options: {[o['text'] for o in options]}")

            if not options:
                logger.warning(f"No download options found in dropdown for '{anime_title}' Ep {episode_num}")
                return None

            # Filter out English / Dub options strictly
            subbed_options = [
                opt for opt in options
                if not re.search(r'\b(eng|dub|english)\b', opt["text"], re.IGNORECASE)
            ]
            if not subbed_options:
                subbed_options = options

            # Check for 1080p
            target_option = None
            has_1080p = any("1080p" in opt["text"] for opt in subbed_options)

            if has_1080p:
                for opt in subbed_options:
                    if "1080p" in opt["text"]:
                        target_option = opt
                        self.state_manager.reset_viewed_count(anime_title, episode_num)
                        logger.info(f"Selected 1080p: '{target_option['text']}'")
                        break
            else:
                # 1080p missing -> Execute Fallback Protocol
                viewed_count = self.state_manager.increment_viewed_count(anime_title, episode_num)
                logger.info(f"1080p missing for '{anime_title}' Ep {episode_num}. Retry count: {viewed_count}/{FALLBACK_MAX_RETRIES}")
                if viewed_count >= FALLBACK_MAX_RETRIES:
                    logger.info(f"Threshold reached ({viewed_count} runs). Falling back to next available resolution.")
                    for res in ["720p", "480p", "360p"]:
                        match = next((opt for opt in subbed_options if res in opt["text"]), None)
                        if match:
                            target_option = match
                            break
                    if not target_option and subbed_options:
                        target_option = subbed_options[0]
                else:
                    logger.info(f"Skipping episode {episode_num} for this run awaiting 1080p release.")
                    return None

            if not target_option:
                logger.warning(f"Could not select a resolution for '{anime_title}' Ep {episode_num}")
                return None

            target_href = target_option["href"]
            logger.info(f"Selected resolution link: '{target_option['text']}' -> {target_href}")

            # Resolve through pahe.win -> kwik -> CDN stream
            direct_stream = await self._bypass_kwik_and_get_stream(page, target_href)
            return direct_stream

        except Exception as e:
            logger.error(f"Failed to resolve download stream for '{anime_title}' Ep {episode_num}: {e}", exc_info=True)
            return None

    async def _bypass_kwik_and_get_stream(
        self,
        page: Page,
        target_href: str
    ) -> Optional[Tuple[str, Dict[str, str], Dict[str, str]]]:
        """Navigates through Pahe intermediate redirect and Kwik form submission to capture CDN stream URL."""
        logger.debug(f"Navigating to redirect page: {target_href}")
        await page.goto(target_href, wait_until="commit", timeout=30000)
        await self._handle_cloudflare_if_present(page, max_wait=30)
        await self.jitter(1.5, 2.5)

        # Extract kwik link directly from scripts or DOM on pahe.win
        kwik_url = None
        html_content = await page.content()
        m = re.search(r'https?://(?:kwik\.[a-z]+|pahe\.win)/f/([a-zA-Z0-9]+)', html_content)
        if m:
            kwik_url = m.group(0)
            logger.debug(f"Extracted direct Kwik URL from page scripts: {kwik_url}")
        else:
            # Fallback: wait for countdown and click redirect button
            try:
                logger.debug("Awaiting 6s countdown redirect timer...")
                await asyncio.sleep(6)
                continue_btn = await page.query_selector("a.redirect, a:has-text('Continue'), a.btn-primary, a.btn-secondary")
                if continue_btn:
                    href = await continue_btn.get_attribute("href")
                    if href and ("kwik" in href or "/f/" in href):
                        kwik_url = href
                    else:
                        await continue_btn.click()
                        await asyncio.sleep(3)
                        kwik_url = page.url
            except Exception as e:
                logger.debug(f"Countdown wait result: {e}")

        if not kwik_url:
            kwik_url = page.url

        # Navigate to Kwik download page
        if "kwik" in kwik_url or "/f/" in kwik_url:
            logger.debug(f"Navigating to Kwik page: {kwik_url}")
            await page.goto(kwik_url, wait_until="commit", timeout=30000)
            await self._handle_cloudflare_if_present(page, max_wait=30)
            await self.jitter(1.5, 2.5)

        direct_url = None

        # Submit Kwik download form and capture stream
        try:
            logger.debug("Submitting Kwik download form...")
            dl_submit = await page.wait_for_selector("form button, button[type='submit'], .button.is-success", timeout=12000)
            if dl_submit:
                async with page.expect_download(timeout=20000) as download_info:
                    await dl_submit.click()
                download = await download_info.value
                direct_url = download.url
                logger.info(f"Captured direct video download stream: {direct_url}")
        except Exception as form_err:
            logger.debug(f"Form submission download capture: {form_err}")

        # Fallback: check video tags or download links in DOM
        if not direct_url:
            try:
                direct_url = await page.evaluate('''() => {
                    const video = document.querySelector('video source, video');
                    if (video && video.src) return video.src;
                    const a = document.querySelector('a.btn-download, a[href*=".mp4"]');
                    if (a && a.href) return a.href;
                    return null;
                }''')
            except Exception:
                pass

        if not direct_url and (page.url.endswith(".mp4") or "owocdn" in page.url):
            direct_url = page.url

        if not direct_url:
            logger.error(f"Could not resolve direct CDN video stream from {page.url}")
            return None

        cookies_list = await self.context.cookies()
        cookies_dict = {c["name"]: c["value"] for c in cookies_list}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0",
            "Referer": page.url
        }

        return direct_url, headers, cookies_dict

    async def download_episode_to_temp(
        self,
        anime_title: str,
        episode_num: int,
        play_url: str,
        temp_target_file: Path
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

            # Filter out English / Dub options strictly
            subbed_options = [
                opt for opt in options
                if not re.search(r'\b(eng|dub|english)\b', opt["text"], re.IGNORECASE)
            ]
            if not subbed_options:
                subbed_options = options

            # Check for 1080p
            target_option = None
            has_1080p = any("1080p" in opt["text"] for opt in subbed_options)

            if has_1080p:
                for opt in subbed_options:
                    if "1080p" in opt["text"]:
                        target_option = opt
                        self.state_manager.reset_viewed_count(anime_title, episode_num)
                        logger.info(f"Selected 1080p: '{target_option['text']}'")
                        break
            else:
                # 1080p missing -> Execute Fallback Protocol
                viewed_count = self.state_manager.increment_viewed_count(anime_title, episode_num)
                logger.info(f"1080p missing for '{anime_title}' Ep {episode_num}. Retry count: {viewed_count}/{FALLBACK_MAX_RETRIES}")
                if viewed_count >= FALLBACK_MAX_RETRIES:
                    logger.info(f"Threshold reached ({viewed_count} runs). Falling back to next available resolution.")
                    for res in ["720p", "480p", "360p"]:
                        match = next((opt for opt in subbed_options if res in opt["text"]), None)
                        if match:
                            target_option = match
                            break
                    if not target_option and subbed_options:
                        target_option = subbed_options[0]
                else:
                    logger.info(f"Skipping episode {episode_num} for this run awaiting 1080p release.")
                    return False

            if not target_option:
                logger.warning(f"Could not select a resolution for '{anime_title}' Ep {episode_num}")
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

            start_dl_time = asyncio.get_event_loop().time()
            async with page.expect_download(timeout=60000) as download_info:
                await dl_submit.click()
            download = await download_info.value

            logger.info(f"Browser download streaming from CDN: {download.url[:80]}...")
            await download.save_as(str(temp_target_file))

            elapsed = asyncio.get_event_loop().time() - start_dl_time
            if temp_target_file.exists() and temp_target_file.stat().st_size > 1024 * 1024:
                file_mb = temp_target_file.stat().st_size / (1024 * 1024)
                speed = file_mb / elapsed if elapsed > 0 else 0
                logger.info(f"Download complete: {file_mb:.2f} MB in {elapsed:.1f}s ({speed:.2f} MB/s)")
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
