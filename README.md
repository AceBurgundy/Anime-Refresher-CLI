# ⚡ Anime Refresher CLI ⚡

💻 **Autonomous, change-agnostic anime library tracking and download automation engine for Windows.**

Built specifically for Python CLI automation and desktop UI controllers, **Anime Refresher CLI** brings hands-free episode discovery, season-guarded title resolution, and stall-protected chunked streaming to your unwatched anime library! Whether you run unattended daily checks via Windows Task Scheduler, invoke `anime-refresher` from the terminal, or stream real-time NDJSON events into **Kyaa!!**, Anime Refresher CLI keeps every series synchronized right out of the box. 🚀

**Homepage & Documentation**: [Anime Refresher CLI Documentation](./documentation/index.html)

## 📦 Requirements & Installation

Before installing, ensure your environment meets the minimum version constraints defined in the `requirements.txt` manifest:

* **Python (`>= 3.10`):** Core runtime required for asynchronous scraping, SQLite WAL state management, and CLI orchestration.
* **Playwright (`>= 1.40.0`) & Camoufox (`>= 0.5.6`):** Stealth browser automation engine driving change-agnostic semantic DOM resolution.
* **HTTPX (`>= 0.27.0`):** Asynchronous HTTP client powering chunked video streaming with inactivity stall watchdogs and AniList/Jikan alias lookups.
* **TheFuzz (`>= 0.22.1`) & Levenshtein (`>= 0.25.0`):** Fuzzy token scoring and similarity heuristics alongside deterministic season/act/part guards.
* **Python-Dotenv (`>= 1.0.0`) & Rich (`>= 13.0.0`):** Environment configuration loading and formatted terminal dashboards.

Clone the repository and install dependencies into a virtual environment:

```powershell
git clone https://github.com/AceBurgundy/Anime-Refresher-CLI.git
cd Anime-Refresher-CLI
python -m venv env
.\env\Scripts\activate
pip install -r requirements.txt
playwright install firefox
```

## 🚀 Core Features

* 🧭 **Change-Agnostic Semantic Scraper:** Resolves episodes, download menus, interstitial redirects, and final Kwik form triggers using URL patterns, accessible roles, and semantic controls in `core/scraper.py` — zero reliance on brittle CSS IDs or class names.
* 🎯 **Season-Guarded Multi-Tier Search & Alias Bridge:** Combines progressive query decomposition (`core/ai_helper.py`), AniList/Jikan Romaji alias resolution, and strict season/act/part compatibility guards so English folders match Romaji titles without cross-season collisions.
* 🌊 **Stall-Protected Chunked Streaming:** Streams verified episodes through `core/downloader.py` and `HTTPX` with an active inactivity watchdog (`STALL_TIMEOUT_SECONDS`), aborting only on genuine stalls rather than fixed wall-clock limits.
* 🛡️ **SafetyGuard Immutability:** Captures pre-run snapshots in `core/safety.py` to guarantee existing unwatched episodes are never overwritten, renamed, or deleted.
* 📡 **Real-Time NDJSON Event Streaming:** Emits structured single-line JSON updates on `stdout` via `--start-automation-stream` for seamless integration with GUI controllers like **Kyaa!!**.
* 🗄️ **SQLite WAL State & Interactive HTML Reports:** Tracks series caches, ignore lists, download history, and unresolved errors in `core/database.py`, auto-generating `errors.html` via `core/reporter.py`.

## 💻 Quick Start & Usage Examples

Below is a step-by-step breakdown of how to initialize `main.py` and run each core automation workflow.

### 1️⃣ Initialization & Setup ⚙️

Configure your local unwatched anime folder, preferred resolution, and audio mode. These settings persist directly in `.env`.

```powershell
python main.py --set-target-directory "D:\Videos\Anime Unwatched"
python main.py --set-preferred-resolution 1080
python main.py --set-audio-preference sub
python main.py --download-model
```

### 2️⃣ Run On-Demand Synchronization 🎬

Run a full synchronization pass (or invoke your global `anime-refresher` shortcut). Use `--max-downloads` or `--folder-limit` to bound a single run.

```powershell
# Standard synchronization run
python main.py --start-automation

# Bounded single-cycle run with explicit resolution override
python main.py --start-automation --single-cycle --preferred-resolution 720 --max-downloads 5 --folder-limit 10
```

### 3️⃣ Manage Ignored Folders & Files 🚫

Exclude non-anime directories (such as `Others` or bonus folders) from scanning. Ignored entries persist in SQLite across every future run.

```powershell
python main.py --ignore Others "Bonus Clips"
python main.py --list-ignored
python main.py --unignore "Bonus Clips"
python main.py --reset-ignored
```

### 4️⃣ Stream NDJSON Events & Automate Scheduling 📡

Launch streaming mode for desktop GUI controllers or register silent Windows Task Scheduler triggers at your configured `SCHEDULE_TIMES`.

```powershell
# Stream real-time NDJSON progress events on stdout (logs routed to stderr)
python main.py --start-automation-stream

# Register or remove Windows Task Scheduler background runs
python main.py --setup-task-scheduler
python main.py --remove-task-scheduler
```

## ⚙️ Configuration & CLI Flags

Anime Refresher CLI leverages typed constants (`constants.py`), `.env` overrides (`config.py`), and SQLite persistence (`core/database.py`) for predictable configuration:

* **`--start-automation` / `--start-automation-stream`:** Launches the per-series synchronization pipeline in terminal mode or NDJSON event-stream mode.
* **`--preferred-resolution` / `--set-preferred-resolution`:** Controls resolution priority routing. Available options: `1080`, `720`, `480`, `360`.
* **`--set-audio-preference`:** Controls audio track selection. Available options: `sub`, `dub`, `sub_strict`, `dub_strict`.
* **`--max-downloads` / `--folder-limit` / `--single-cycle`:** Bounds downloads per run, caps processed directories, or exits after a single pass.
* **`.env` Runtime Keys:** Controls paths, mirrors, and resilience timing. Available keys: `TARGET_DIR`, `TEMP_DIR`, `BASE_URLS`, `AUDIO_PREFERENCE`, `PREFERRED_RESOLUTION`, `STALL_TIMEOUT_SECONDS`, `SCHEDULE_TIMES`, `HEADLESS`, `BROWSER_TYPE`.

## 🗂️ Project Architecture

For contributors, the codebase is modular and cleanly separated by responsibility:

* **`main.py`:** CLI argument parser, interactive guide menu, `.env` updater, and task scheduler router.
* **`config.py` & `constants.py`:** Centralized defaults, environment loading, mirror lists, and logging setup.
* **`core/pipeline.py`:** End-to-end asynchronous orchestration, stale-cache season validation, circuit breaker cooldowns, and NDJSON event emission.
* **`core/scraper.py`:** Change-agnostic semantic Animepahe scraper, multi-tier search with AniList/Jikan aliases, interstitial state observer, and Kwik download resolver.
* **`core/ai_helper.py`:** Episode number regex/LLM parser, season-guarded title similarity scorer, and sequential filename formatter.
* **`core/downloader.py` & `core/safety.py`:** Chunked streaming downloader with stall watchdog and pre-run filesystem immutability guard.
* **`core/database.py`, `core/scanner.py`, `core/reporter.py`:** SQLite WAL persistence, unwatched folder scanner, and interactive `errors.html` report generator.
* **`tests/test_components.py`:** Automated unit and regression test suite covering search matching, season guards, change-agnostic selectors, and downloader stall handling.

## 🔗 Links & Repository

* **Repository & Source Code**: [https://github.com/AceBurgundy/Anime-Refresher-CLI](https://github.com/AceBurgundy/Anime-Refresher-CLI)
* **Companion Desktop GUI (Kyaa!!)**: [https://github.com/AceBurgundy/Automatic-Anime-Updater-GUI](https://github.com/AceBurgundy/Automatic-Anime-Updater-GUI)
* **Issue Tracker**: [https://github.com/AceBurgundy/Anime-Refresher-CLI/issues](https://github.com/AceBurgundy/Anime-Refresher-CLI/issues)

## 📜 License

This project is licensed and distributed under the **Mozilla Public License (MPL)**.

## 👤 Author

* **Name:** AceBurgundy
* **Email:** samadriansabalo99@gmail.com
