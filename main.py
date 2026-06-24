import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path
from typing import Set

from config import (
    setup_logging,
    TARGET_DIR,
    TEMP_DIR,
    REQUEST_DELAY_SECONDS,
    OLLAMA_MODEL,
    HEADLESS,
    BASE_URLS
)
from core.state_manager import StateManager
from core.ai_helper import AIHelper
from core.scanner import LocalScanner
from core.scraper import AnimepaheScraper
from core.downloader import ResilientDownloader

logger = logging.getLogger("anime_refresher")

async def run_pipeline(dry_run: bool = False, max_downloads: int = 0, verbose: bool = False, headless: bool = HEADLESS):
    """Executes the full Anime Refresher automation pipeline."""
    logger.info("=" * 65)
    logger.info("           ANIME REFRESHER AUTOMATION ENGINE")
    logger.info("=" * 65)
    logger.info(f"Target Directory:      {TARGET_DIR}")
    logger.info(f"Temp Directory:        {TEMP_DIR}")
    logger.info(f"Ollama Model:          {OLLAMA_MODEL}")
    logger.info(f"Browser Mode:          {'Headless' if headless else 'Visible (Headful)'}")
    logger.info(f"Dry Run Mode:          {dry_run}")
    logger.info(f"Max Downloads Allowed: {max_downloads if max_downloads > 0 else 'Unlimited'}")
    logger.info("=" * 65)

    state_mgr = StateManager()
    ai_helper = AIHelper()
    scanner = LocalScanner(target_dir=TARGET_DIR, ai_helper=ai_helper)
    downloader = ResilientDownloader(temp_dir=TEMP_DIR)

    # 1. Scan local library
    logger.info("[Step 1/5] Scanning local unwatched anime collection...")
    local_state = scanner.scan()
    if not local_state:
        logger.warning(f"No local anime folders found in {TARGET_DIR}. Exiting.")
        return

    local_folder_names = list(local_state.keys())
    logger.info(f"[Step 1/5] Scanned {len(local_folder_names)} anime series folders successfully.")

    # 2. Scrape Animepahe releases
    logger.info("\n[Step 2/5] Connecting to Animepahe mirror network...")
    async with AnimepaheScraper(state_manager=state_mgr, base_urls=BASE_URLS, headless=headless) as scraper:
        active_mirror = await scraper.find_active_mirror()
        logger.info(f"[Step 2/5] Active mirror established: {active_mirror}")

        logger.info("\n[Step 3/5] Scraping latest release pages...")
        recent_releases = await scraper.scrape_recent_releases(max_pages=3)
        logger.info(f"[Step 3/5] Discovered {len(recent_releases)} recent episode entries on {active_mirror}.")

        # 3. Match against local library
        logger.info("\n[Step 4/5] Cross-referencing web releases against local anime library...")
        processed_shows: Set[str] = set()
        matched_queue = []

        for release in recent_releases:
            web_title = release["title"]
            play_url = release["play_url"]

            matched_folder = scraper.match_local_anime(web_title, local_folder_names)
            if not matched_folder or matched_folder in processed_shows:
                continue

            processed_shows.add(matched_folder)
            matched_queue.append((matched_folder, web_title, play_url))

        logger.info(f"[Step 4/5] Matched {len(matched_queue)} series needing status verification.")

        # 4. Process each matched anime
        logger.info("\n[Step 5/5] Checking episode gaps and executing downloads...")
        total_downloaded = 0
        total_errors = 0

        for matched_folder, web_title, play_url in matched_queue:
            anime_info = local_state[matched_folder]
            logger.info(f"\n" + "-" * 55)
            logger.info(f"ANIME: '{matched_folder}' (Web Title: '{web_title}')")
            logger.info(f"Local Episodes Found: {sorted(anime_info.downloaded_episodes)}")

            show_title, web_episodes = await scraper.get_show_episodes(play_url)
            if not web_episodes:
                logger.warning(f"Could not retrieve web episode catalog for '{matched_folder}'. Skipping.")
                continue

            available_eps = set(web_episodes.keys())
            missing_eps = sorted(list(available_eps - anime_info.downloaded_episodes))
            logger.info(f"Web Episodes Available: {sorted(available_eps)}")
            logger.info(f"Missing Episodes to Download: {missing_eps}")

            if not missing_eps:
                logger.info(f"Status: UP-TO-DATE. No new episodes missing.")
                continue

            for ep_num in missing_eps:
                if max_downloads > 0 and total_downloaded >= max_downloads:
                    logger.info(f"Reached max download limit ({max_downloads}). Stopping execution.")
                    break

                ep_play_url = web_episodes[ep_num]
                logger.info(f"\n>>> Preparing Episode {ep_num} for '{matched_folder}'...")

                final_filename = ai_helper.format_sequential_filename(
                    anime_folder_name=matched_folder,
                    existing_filenames=anime_info.existing_files,
                    episode_num=ep_num,
                    downloaded_ext=".mp4"
                )
                logger.info(f"Destination Filename: {final_filename}")

                if dry_run:
                    logger.info(f"[DRY-RUN] Would download to: {anime_info.folder_path / final_filename}")
                    continue

                temp_target_file = downloader.get_temp_path(final_filename)
                success = await scraper.download_episode_to_temp(
                    anime_title=matched_folder,
                    episode_num=ep_num,
                    play_url=ep_play_url,
                    temp_target_file=temp_target_file
                )

                if success:
                    moved = downloader.move_temp_to_target(
                        temp_file=temp_target_file,
                        target_dir=anime_info.folder_path,
                        final_filename=final_filename
                    )
                    if moved:
                        total_downloaded += 1
                        anime_info.downloaded_episodes.add(ep_num)
                        anime_info.existing_files.append(final_filename)
                        state_mgr.reset_viewed_count(matched_folder, ep_num)
                        logger.info(f"[SUCCESS] Successfully saved '{final_filename}' to '{anime_info.folder_path}'")

                        logger.info(f"Cooling down for {REQUEST_DELAY_SECONDS}s before next operation...")
                        await asyncio.sleep(REQUEST_DELAY_SECONDS)
                    else:
                        total_errors += 1
                        logger.error(f"[FAILED] Failed to move temp file for Episode {ep_num}")
                else:
                    total_errors += 1
                    logger.error(f"[FAILED] Download stream failed for Episode {ep_num}")

        if not dry_run:
            state_mgr.record_run(
                downloaded=total_downloaded,
                errors=total_errors,
                notes=f"Processed {len(matched_queue)} matched anime series"
            )

        logger.info("\n" + "=" * 65)
        logger.info(f"Pipeline Complete. Downloaded: {total_downloaded} | Errors: {total_errors}")
        logger.info("=" * 65)

def main():
    parser = argparse.ArgumentParser(description="Anime Refresher Automation Engine")
    parser.add_argument("--dry-run", action="store_true", help="Scan and match without downloading files")
    parser.add_argument("--once", action="store_true", help="Execute once and exit (default)")
    parser.add_argument("--max-downloads", type=int, default=0, help="Limit number of episode downloads per run")
    parser.add_argument("--headful", action="store_true", help="Run browser in visible window mode")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose debug logging")
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)
    headless_mode = False if args.headful else HEADLESS

    asyncio.run(run_pipeline(
        dry_run=args.dry_run,
        max_downloads=args.max_downloads,
        verbose=args.verbose,
        headless=headless_mode
    ))

if __name__ == "__main__":
    main()
