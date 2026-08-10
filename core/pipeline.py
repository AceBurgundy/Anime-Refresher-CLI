import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any

from config import (
    TARGET_DIR,
    TEMP_DIR,
    AUDIO_PREFERENCE,
    PREFERRED_RESOLUTION,
    ERROR_REPORT_PATH,
    HEADLESS,
    BROWSER_TYPE,
    REQUEST_DELAY_SECONDS,
    MODELS_DIR,
    MODEL_PATH,
    setup_logging,
)
from core.ai_helper import AIHelper
from core.downloader import ResilientDownloader
from core.model_manager import model_manager
from core.poster_manager import PosterManager
from core.safety import safety_guard
from core.scanner import LocalScanner
from core.scraper import AnimepaheScraper
from core.state_manager import StateManager

logger = logging.getLogger("anime_refresher.pipeline")

def emit_stream_event(
    anime_name: str,
    episode_num: int,
    filename: str,
    status: str,
    progress_percentage: float = 0.0,
    downloaded_bytes: int = 0,
    total_bytes: int = 0,
    speed_mbps: float = 0.0,
    short_error_message: str = "",
    error_log_message: str = ""
) -> None:
    """Emits a single-line type-prepended JSON event object directly to stdout with auto-flush."""
    payload = {
        "string_event": "download_update",
        "string_timestamp": datetime.now(timezone.utc).isoformat(),
        "string_anime_name": str(anime_name),
        "int_episode_number": int(episode_num),
        "string_filename": str(filename),
        "string_download_status": str(status),
        "float_progress_percentage": round(float(progress_percentage), 2),
        "int_downloaded_bytes": int(downloaded_bytes),
        "int_total_bytes": int(total_bytes),
        "float_speed_mbps": round(float(speed_mbps), 2),
        "string_short_error_message": str(short_error_message),
        "string_error_log_message": str(error_log_message),
    }
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()

async def _async_pipeline(
    start_automation: bool,
    synchronize_posters: bool,
    stream_events: bool,
    dry_run: bool,
    single_cycle: bool,
    maximum_downloads: Optional[int],
    preferred_resolution: str,
    headful_browser: bool,
    verbose: bool,
    exceptions: Optional[List[str]] = None
) -> int:
    """Core asynchronous automation pipeline implementation."""
    headless_mode = False if headful_browser else HEADLESS

    # Step 1: Arm SafetyGuard
    if not stream_events:
        logger.info("[Step 1/5] Arming SafetyGuard snapshot verification...")

    # Step 2: Verify models/ directory and AI Model presence
    if not stream_events:
        logger.info("[Step 2/5] Verifying models/ directory and AI model file integrity...")
    if not MODELS_DIR.exists() or not model_manager.is_model_present():
        logger.error("Automation halted: models/ directory or required AI model file does not exist.")
        print("\n[ERROR] Automation halted: models/ directory or required AI model file does not exist!")
        print(f"Target location: {MODEL_PATH}")
        print("Please run 'python main.py --download-model' to install the required model before running automation.\n")
        if stream_events:
            emit_stream_event(
                anime_name="System",
                episode_num=0,
                filename="",
                status="failed",
                short_error_message="models/ directory or required AI model file does not exist",
                error_log_message="Please run 'python main.py --download-model' to install the model before running automation."
            )
        return 1

    # Step 3: Scan Local Anime Collection
    if not stream_events:
        logger.info(f"[Step 3/5] Scanning local unwatched anime collection in: {TARGET_DIR}")
    scanner = LocalScanner(TARGET_DIR, exceptions=exceptions)
    local_folders = scanner.scan_unwatched()

    if not stream_events:
        logger.info(f"Found {len(local_folders)} local anime series directories.")

    # Initialize components
    state_manager = StateManager()
    ai_helper = AIHelper()
    downloader = ResilientDownloader(temp_dir=TEMP_DIR)
    poster_manager = PosterManager()

    total_downloads_completed = 0
    total_posters_saved = 0
    error_report_entries: List[str] = []

    # Reset error report file at the beginning of each run
    if ERROR_REPORT_PATH.exists():
        try:
            ERROR_REPORT_PATH.unlink()
        except Exception as e:
            logger.debug(f"Could not reset existing error report: {e}")

    # Start stealth browser session
    async with AnimepaheScraper(
        state_manager=state_manager,
        headless=headless_mode,
        browser_type=BROWSER_TYPE,
        audio_preference=AUDIO_PREFERENCE,
        preferred_resolution=preferred_resolution
    ) as scraper:
        await scraper.find_active_mirror()

        # Step 4: Poster Synchronization
        if synchronize_posters:
            if not stream_events:
                logger.info("\n[Step 4/5] Checking and synchronizing anime poster artwork...")
            folders_needing_posters = poster_manager.get_folders_needing_posters(local_folders)
            
            if not stream_events:
                logger.info(f"Folders lacking poster.png: {len(folders_needing_posters)} / {len(local_folders)}")

            for idx, folder in enumerate(folders_needing_posters, start=1):
                if not stream_events:
                    logger.info(f"[{idx}/{len(folders_needing_posters)}] Fetching poster for: {folder.name}")

                if dry_run:
                    if not stream_events:
                        logger.info(f"[DRY-RUN] Would download and convert poster.png for '{folder.name}'")
                    continue

                poster_bytes = await scraper.fetch_poster_for_anime(anime_session_or_id="", title=folder.name)
                if poster_bytes:
                    saved = poster_manager.save_poster_from_bytes(poster_bytes, folder.path)
                    if saved:
                        total_posters_saved += 1
                else:
                    if not stream_events:
                        logger.warning(f"Could not retrieve poster artwork for '{folder.name}'")

                await asyncio.sleep(1.0)

        # Step 5: Episode Download Automation (Search-by-Name Discovery)
        if start_automation:
            if not stream_events:
                logger.info("\n[Step 5/5] Searching Animepahe for series and cataloging missing episodes...")

            missing_queue: List[Dict[str, Any]] = []

            for idx, folder_obj in enumerate(local_folders, start=1):
                folder_name = folder_obj.name
                if not stream_events:
                    logger.info(f"[{idx}/{len(local_folders)}] Searching catalog for: '{folder_name}'")

                try:
                    search_results = await asyncio.wait_for(scraper.search_anime_title(folder_name), timeout=20.0)
                except asyncio.TimeoutError:
                    search_results = []
                    logger.warning(f"Search request timed out (20s) for '{folder_name}'.")

                await scraper.jitter(0.8, 1.5)

                if not search_results:
                    err_msg = (
                        f"The anime folder named \"{folder_name}\" was searched and no results were found on the website. "
                        f"Please check the spelling or rename the folder to the anime's official name."
                    )
                    error_report_entries.append(err_msg)
                    if not stream_events:
                        logger.warning(f"No search results found for '{folder_name}'.")
                    if stream_events:
                        emit_stream_event(
                            anime_name=folder_name,
                            episode_num=0,
                            filename="",
                            status="failed",
                            short_error_message="No search results found",
                            error_log_message=err_msg
                        )
                    continue

                first_candidate = search_results[0]
                candidate_title = first_candidate.get("title", "").strip()
                candidate_session = first_candidate.get("session", "").strip()

                is_match = ai_helper.is_title_match(folder_name, candidate_title)
                if not is_match:
                    err_msg = (
                        f"The anime folder named \"{folder_name}\" was searched and the first result returned was "
                        f"\"{candidate_title}\" which we consider different and skipped this anime. "
                        f"Search for \"{folder_name}\" gave \"{candidate_title}\" as its first result which is not the same anime. "
                        f"Please rename the folder to the anime's proper name based on the website to ensure it gets searched properly."
                    )
                    error_report_entries.append(err_msg)
                    if not stream_events:
                        logger.warning(f"Title mismatch: '{folder_name}' != '{candidate_title}'")
                    if stream_events:
                        emit_stream_event(
                            anime_name=folder_name,
                            episode_num=0,
                            filename="",
                            status="failed",
                            short_error_message="Title mismatch",
                            error_log_message=err_msg
                        )
                    continue

                # Matched anime -> Retrieve episode catalog
                if not stream_events:
                    logger.info(f"Matched: '{folder_name}' -> '{candidate_title}' (Session: {candidate_session})")

                play_url_target = f"{scraper.active_base_url}/play/{candidate_session}"
                catalog_episodes = {}
                try:
                    _, catalog_episodes = await asyncio.wait_for(scraper.get_show_episodes(play_url_target), timeout=45.0)
                except asyncio.TimeoutError:
                    logger.warning(f"Episode catalog retrieval timed out (45s) for '{folder_name}'.")
                except Exception as e:
                    logger.error(f"Failed to retrieve catalog for '{folder_name}': {e}")

                existing_eps = folder_obj.episode_numbers
                for ep_num, ep_play_url in sorted(catalog_episodes.items()):
                    if ep_num not in existing_eps:
                        missing_queue.append({
                            "anime_name": folder_name,
                            "episode_num": ep_num,
                            "play_url": ep_play_url,
                            "folder_obj": folder_obj
                        })
                        if stream_events:
                            emit_stream_event(
                                anime_name=folder_name,
                                episode_num=ep_num,
                                filename=f"{folder_name} - {ep_num:02d}.mp4",
                                status="queue"
                            )

            if not stream_events:
                logger.info(f"\nTotal missing episodes scheduled across library: {len(missing_queue)}")

            # Process Download Queue
            for item in missing_queue:
                if maximum_downloads is not None and total_downloads_completed >= maximum_downloads:
                    if not stream_events:
                        logger.info(f"Maximum download limit ({maximum_downloads}) reached. Concluding run.")
                    break

                anime_name = item["anime_name"]
                ep_num = item["episode_num"]
                play_url = item["play_url"]
                folder_obj = item["folder_obj"]

                # Generate formatted sequential filename
                existing_names = [f.name for f in folder_obj.video_files]
                final_filename = ai_helper.format_sequential_filename(
                    anime_folder_name=anime_name,
                    existing_filenames=existing_names,
                    episode_num=ep_num,
                    downloaded_ext=".mp4"
                )

                if not stream_events:
                    logger.info(f"\nProcessing: {anime_name} - Episode {ep_num} -> {final_filename}")

                if dry_run:
                    if not stream_events:
                        logger.info(f"[DRY-RUN] Would download: {final_filename} into {folder_obj.path}")
                    if stream_events:
                        emit_stream_event(
                            anime_name=anime_name,
                            episode_num=ep_num,
                            filename=final_filename,
                            status="in-progress",
                            progress_percentage=50.0,
                            downloaded_bytes=50000000,
                            total_bytes=100000000,
                            speed_mbps=5.0
                        )
                        emit_stream_event(
                            anime_name=anime_name,
                            episode_num=ep_num,
                            filename=final_filename,
                            status="completed",
                            progress_percentage=100.0,
                            downloaded_bytes=100000000,
                            total_bytes=100000000,
                            speed_mbps=5.0
                        )
                    total_downloads_completed += 1
                    continue

                temp_path = downloader.get_temp_path(final_filename)

                if stream_events:
                    emit_stream_event(
                        anime_name=anime_name,
                        episode_num=ep_num,
                        filename=final_filename,
                        status="in-progress",
                        progress_percentage=0.0
                    )

                # Execute browser streaming download
                dl_success = False
                error_msg = ""
                error_trace = ""

                try:
                    dl_success = await asyncio.wait_for(
                        scraper.download_episode_to_temp(
                            anime_title=anime_name,
                            episode_num=ep_num,
                            play_url=play_url,
                            temp_target_file=temp_path,
                            preferred_resolution=preferred_resolution
                        ),
                        timeout=300.0  # 5 minutes maximum per episode download
                    )
                except asyncio.TimeoutError:
                    dl_success = False
                    error_msg = "Download timed out after 300 seconds"
                except Exception as dl_err:
                    dl_success = False
                    error_msg = str(dl_err)
                    import traceback
                    error_trace = traceback.format_exc()

                if dl_success and temp_path.exists():
                    # Move to target series folder
                    move_success = downloader.move_temp_to_target(temp_path, folder_obj.path, final_filename)
                    if move_success:
                        total_downloads_completed += 1
                        state_manager.record_downloaded_episode(anime_name, ep_num, final_filename)
                        if not stream_events:
                            logger.info(f"[OK] Successfully saved: {final_filename}")
                        if stream_events:
                            file_size = (folder_obj.path / final_filename).stat().st_size
                            emit_stream_event(
                                anime_name=anime_name,
                                episode_num=ep_num,
                                filename=final_filename,
                                status="completed",
                                progress_percentage=100.0,
                                downloaded_bytes=file_size,
                                total_bytes=file_size
                            )
                    else:
                        err_entry = f"The anime folder named \"{anime_name}\" failed to move downloaded episode {ep_num} into the target folder under SafetyGuard validation."
                        error_report_entries.append(err_entry)
                        if stream_events:
                            emit_stream_event(
                                anime_name=anime_name,
                                episode_num=ep_num,
                                filename=final_filename,
                                status="failed",
                                short_error_message="Safety check or atomic move failed",
                                error_log_message="Failed to move temp file to target directory under SafetyGuard validation."
                            )
                else:
                    err_entry = f"The anime folder named \"{anime_name}\" encountered an error while downloading episode {ep_num}: {error_msg or 'Stream resolution or download timed out'}."
                    error_report_entries.append(err_entry)
                    if stream_events:
                        emit_stream_event(
                            anime_name=anime_name,
                            episode_num=ep_num,
                            filename=final_filename,
                            status="failed",
                            short_error_message=error_msg or "Stream resolution or download timed out",
                            error_log_message=error_trace or f"Failed to download {final_filename} from {play_url}"
                        )

                # Inter-download cooldown throttle
                if not dry_run and REQUEST_DELAY_SECONDS > 0:
                    if not stream_events:
                        logger.info(f"Cooldown delay ({REQUEST_DELAY_SECONDS}s)...")
                    await asyncio.sleep(min(REQUEST_DELAY_SECONDS, 5) if dry_run else REQUEST_DELAY_SECONDS)

    # Write or remove error.txt in TARGET_DIR
    if error_report_entries:
        try:
            report_text = "\n\n".join(error_report_entries) + "\n"
            with open(ERROR_REPORT_PATH, "w", encoding="utf-8") as f:
                f.write(report_text)
            if not stream_events:
                logger.info(f"\n[!] Error report saved ({len(error_report_entries)} entries): {ERROR_REPORT_PATH}")
        except Exception as e:
            logger.error(f"Failed to write error report to {ERROR_REPORT_PATH}: {e}")
    else:
        if ERROR_REPORT_PATH.exists():
            try:
                ERROR_REPORT_PATH.unlink()
            except Exception:
                pass

    if not stream_events:
        logger.info("\n=================================================================")
        logger.info("                  PIPELINE EXECUTION SUMMARY")
        logger.info("=================================================================")
        logger.info(f"Episodes Downloaded:  {total_downloads_completed}")
        logger.info(f"Posters Synchronized: {total_posters_saved}")
        logger.info(f"Errors Recorded:      {len(error_report_entries)}")
        logger.info("=================================================================\n")

    state_manager.record_run(
        downloaded=total_downloads_completed,
        errors=len(error_report_entries),
        notes=f"Posters: {total_posters_saved}"
    )

    return 0

def run_pipeline(
    start_automation: bool = True,
    synchronize_posters: bool = True,
    stream_events: bool = False,
    dry_run: bool = False,
    single_cycle: bool = False,
    maximum_downloads: Optional[int] = None,
    preferred_resolution: str = PREFERRED_RESOLUTION,
    headful_browser: bool = False,
    verbose: bool = False,
    exceptions: Optional[List[str]] = None
) -> int:
    """Synchronous entry point that sets up logging and runs the async pipeline."""
    setup_logging(verbose=verbose, stream_events=stream_events)
    return asyncio.run(
        _async_pipeline(
            start_automation=start_automation,
            synchronize_posters=synchronize_posters,
            stream_events=stream_events,
            dry_run=dry_run,
            single_cycle=single_cycle,
            maximum_downloads=maximum_downloads,
            preferred_resolution=preferred_resolution,
            headful_browser=headful_browser,
            verbose=verbose,
            exceptions=exceptions
        )
    )

