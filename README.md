# ⚡ Anime Refresher CLI — Automated Anime Library Tracking & Download Engine ⚡

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Playwright](https://img.shields.io/badge/Playwright-Stealth-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)](https://playwright.dev/python/)
[![Camoufox](https://img.shields.io/badge/Browser-Camoufox-FF7139?style=for-the-badge&logo=firefoxbrowser&logoColor=white)](https://camoufox.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite_WAL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![License: MPL 2.0](https://img.shields.io/badge/License-MPL_2.0-blue.svg?style=for-the-badge)](https://opensource.org/licenses/MPL-2.0)
[![Platform](https://img.shields.io/badge/Platform-Windows_10_%2F_11_x64-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://microsoft.com/windows)

<p align="center">
  <b>High-performance, stealth headless automation engine that monitors local anime libraries, inspects Animepahe mirrors, uses local AI & fuzzy token heuristics to track unwatched episodes, and streams resilient chunked downloads with active stall protection.</b>
</p>

[✨ Key Features](#-key-features) • [🏗️ Architecture](#️-system-architecture) • [🚀 Quick Start](#-installation--setup) • [📖 Command Guide](#-cli-command-reference) • [📡 Streaming Protocol](#-real-time-ndjson-streaming-protocol) • [🛡️ Safety Guard](#️-safetyguard-protection)

</div>

## 📖 Table of Contents

- [🌟 Overview](#-overview)
- [✨ Key Features](#-key-features)
- [🏗️ System Architecture](#️-system-architecture)
- [📥 Installation & Setup](#-installation--setup)
- [🚀 Quick Usage Workflows](#-quick-usage-workflows)
  - [1. Single Manual Check & Download](#1-single-manual-check--download)
  - [2. Dry-Run Simulation](#2-dry-run-simulation)
  - [3. Streaming Mode for GUIs & Frontends](#3-streaming-mode-for-guis--frontends)
  - [4. Automated Background Scheduling](#4-automated-background-scheduling)
- [📖 CLI Command Reference](#-cli-command-reference)
  - [1. Execution & Automation Flags](#1-execution--automation-flags)
  - [2. Configuration & State Flags](#2-configuration--state-flags)
  - [3. Ignore List Management](#3-ignore-list-management)
- [📡 Real-Time NDJSON Streaming Protocol](#-real-time-ndjson-streaming-protocol)
- [🤖 Local AI & Episode Extraction Pipeline](#-local-ai--episode-extraction-pipeline)
- [🛡️ SafetyGuard Protection](#️-safetyguard-protection)
- [⚙️ Configuration & Environment Variables (`.env`)](#️-configuration--environment-variables-env)
- [📊 SQLite Database Schema & Reporting](#-sqlite-database-schema--reporting)
- [🧪 Testing & Verification](#-testing--verification)
- [🔧 Troubleshooting & FAQ](#-troubleshooting--faq)
- [🤝 Contributing](#-contributing)
- [📄 License](#-license)
- [👤 Author & Maintainer](#-author--maintainer)

## 🌟 Overview

Keeping track of currently airing anime across dozens of simultaneous weekly releases is frustrating and time-consuming. Checking release schedules manually, comparing undownloaded episode integers, dealing with Cloudflare challenge captchas, navigating redirection layers, and handling stalled browser streams require constant manual effort.

**Anime Refresher CLI** is an autonomous, unattended background automation worker. It:
1. Scans your local anime directory (e.g. `D:\Videos\Anime Unwatched\`).
2. Discovers matching anime titles on the Animepahe mirror network using token fuzzy matching and romanized title normalizers.
3. Compares local episode integers against cataloged releases to isolate missing episodes.
4. Solves anti-bot challenges and negotiates direct CDN stream tokens.
5. Streams video chunks straight to a temporary staging path with an active inactivity stall watchdog.
6. Atomically moves the verified video file into the anime's directory with standardized naming.

It is designed to run completely standalone via Windows Task Scheduler or command line, while also powering desktop user interfaces (such as [Kyaa!!](https://github.com/AceBurgundy/anime-refresher)) through structured real-time NDJSON event streaming.

## ✨ Key Features

| Feature | Description |
| :--- | :--- |
| **🕵️ Camoufox & Stealth Automation** | Headless anti-detect Firefox/Playwright engine with Turnstile challenge solving, human-like mouse jitter, and decoy title bypass. |
| **🤖 In-Process AI Episode Parser** | Integrates local GGUF models (`Qwen/Qwen2.5-0.5B-Instruct`) and deterministic regex fallback for Roman numeral & season-aware integer extraction. |
| **🌊 Active Inactivity Watchdog** | Chunked streaming client (`HTTPX`) aborts only on true network stall (0 bytes received for 45s) without arbitrary wall-clock timeouts. |
| **🔊 Audio Track Routing** | Strict or prioritized audio selection supporting `sub`, `dub`, `sub_strict`, and `dub_strict`. |
| **🎛️ Resolution Prioritization & Fallbacks** | Configurable target resolution (`1080p`, `720p`, `480p`, `360p`) with retry tracking and automatic fallback degradation. |
| **📡 NDJSON Subprocess Streaming** | Emits single-line JSON events on `stdout` with byte counts, live download speed (MB/s), percentage, and error logs for GUI consumers. |
| **🛡️ SafetyGuard Integrity** | Pre-run snapshot hashing ensuring that existing unwatched video files are strictly immutable and never modified or deleted. |
| **🗄️ Thread-Safe SQLite State** | SQLite with WAL journal mode storing downloaded episodes, ignore rules, mirror stats, and per-series metadata. |
| **📑 Modern HTML Error Reporting** | Automatically compiles an interactive, visual `errors.html` diagnostic report on mismatched titles or failed mirrors. |
| **⏰ Native Windows Task Scheduler** | Built-in PowerShell automation scripts to schedule silent daily checks at custom hours (`06:00`, `12:00`, `22:00`). |

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph CLI_ENTRY["CLI Entrypoint & Runner"]
        A["main.py (CLI Routing)"] --> B["core/pipeline.py"]
    end

    subgraph SAFETY_LAYER["Safety & Verification"]
        B --> C["core/safety.py (SafetyGuard)"]
        C -- "Verify Existing Files" --> D[("Snapshot & Disk Integrity")]
    end

    subgraph DISCOVERY["Local Discovery & AI Normalization"]
        B --> E["core/scanner.py (LocalScanner)"]
        E --> F["core/ai_helper.py (AIHelper)"]
        F -- "Qwen GGUF / Regex" --> G["Extracted Local Episodes"]
    end

    subgraph SCRAPER_ENGINE["Stealth Web Scraper"]
        B --> H["core/scraper.py (AnimepaheScraper)"]
        H --> I["Camoufox / Playwright Stealth Engine"]
        I -- "Cloudflare / Decoy Bypass" --> J["Animepahe Mirror Catalog"]
        J -- "Resolve Play URL" --> K["Kwik Form / Direct CDN URL"]
    end

    subgraph STREAM_DOWNLOADER["Resilient Streaming Downloader"]
        K --> L["core/downloader.py & HTTPX Chunk Worker"]
        L -- "Active Stall Watchdog (45s)" --> M["%TEMP%/anime-refresher (.part)"]
        M -- "Validation > 1MB" --> N["Move to Local Anime Directory"]
    end

    subgraph EVENT_BUS["Real-Time Event Stream"]
        L -- "NDJSON stdout" --> O["External GUI (Kyaa!! Flutter / Electron)"]
        B -- "State & History" --> P[("anime_refresher.db (SQLite WAL)")]
        B -- "Failure Log" --> Q["errors.html Interactive Report"]
    end
```

## 📥 Installation & Setup

### Prerequisites
- **Operating System:** Windows 10 or Windows 11 (64-bit).
- **Python:** $\ge 3.10$ installed and available on `PATH`.
- **Git:** Installed for repository cloning.

### Step 1: Clone the Repository
```powershell
git clone https://github.com/AceBurgundy/anime-refresher.git
cd anime-refresher/anime-refresher-cli
```

### Step 2: Initialize Virtual Environment
```powershell
# Create virtual environment
python -m venv env

# Activate the virtual environment
.\env\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser binaries
playwright install firefox
```

### Step 3: Fetch the In-Process AI Model
Download and verify the embedded episode-parsing weights (`qwen2.5-0.5b-instruct-q4_k_m.gguf`):
```powershell
python main.py --download-model
```

### Step 4: Configure Storage Paths
Set your local anime collection root directory:
```powershell
python main.py --set-target-directory "D:\Videos\Anime Unwatched"
```

## 🚀 Quick Usage Workflows

### 1. Single Manual Check & Download
Runs a complete check across your library, scans Animepahe for missing episodes, downloads them, and exits:
```powershell
python main.py --start-automation --single-cycle
```

### 2. Dry-Run Simulation
Simulate the entire discovery, matching, and stream resolution pipeline without writing video files to disk:
```powershell
python main.py --start-automation --dry-run
```

### 3. Streaming Mode for GUIs & Frontends
Run the engine while emitting real-time NDJSON event objects to `stdout` with error output directed to `stderr`:
```powershell
python main.py --start-automation-stream
```

### 4. Automated Background Scheduling
Register automated daily background tasks in Windows Task Scheduler (runs by default at `06:00`, `12:00`, and `22:00`):
```powershell
python main.py --setup-task-scheduler
```
To inspect or trigger manually on demand:
```powershell
C:\shortcuts\anime-refresher.bat
```
To remove registered tasks:
```powershell
python main.py --remove-task-scheduler
```

## 📖 CLI Command Reference

Running `python main.py` with **no arguments** displays the active settings overview and full command guide:

```text
================================================================================
                    ANIME REFRESHER - CLI COMMAND GUIDE
================================================================================
CURRENT ACTIVE SETTINGS:
  Target Anime Directory:     D:\Videos\Anime Unwatched
  SQLite Database:            anime_refresher.db (Active)
  Filename Indexing:          ENABLED (Strict Folder As Title)
  Ignored Items:              0 item(s)
  Audio Preference:           SUB (sub, dub, sub_strict, dub_strict)
  Preferred Resolution:       1080p (1080, 720, 480, 360)
  AI Model File:              qwen2.5-0.5b-instruct-q4_k_m.gguf (374.3 MB) -> Ready
  Automated Schedule Times:   06:00, 12:00, 22:00
================================================================================
```

### 1. Execution & Automation Flags

| Flag | Description | Example |
| :--- | :--- | :--- |
| `(no arguments)` | Prints active settings summary, model health, and interactive guide. | `python main.py` |
| `--start-automation` | Executes the standard scrape, match, and download pipeline. | `python main.py --start-automation` |
| `--start-automation-stream` | Executes automation while outputting single-line NDJSON events on `stdout`. | `python main.py --start-automation-stream` |
| `--single-cycle` | Runs a single execution pass and exits immediately upon completion. | `python main.py --start-automation --single-cycle` |
| `--dry-run` | Simulates catalog lookups and matches without saving video files. | `python main.py --start-automation --dry-run` |
| `--preferred-resolution <RES>` | Overrides default download resolution for this specific run (`1080`, `720`, `480`, `360`). | `python main.py --start-automation --preferred-resolution 720` |

### 2. Configuration & State Flags

| Flag | Description | Example |
| :--- | :--- | :--- |
| `--set-target-directory "<PATH>"` | Updates target anime root directory in `.env`. | `python main.py --set-target-directory "D:\Videos\Anime Unwatched"` |
| `--set-audio-preference <PREF>` | Sets audio preference (`sub`, `dub`, `sub_strict`, `dub_strict`) in `.env`. | `python main.py --set-audio-preference dub` |
| `--set-preferred-resolution <RES>` | Updates default preferred resolution in `.env`. | `python main.py --set-preferred-resolution 1080` |
| `--download-model` | Downloads and verifies the GGUF model file into `models/`. | `python main.py --download-model` |
| `--setup-task-scheduler` | Registers automated daily runs in Windows Task Scheduler. | `python main.py --setup-task-scheduler` |
| `--remove-task-scheduler` | Unregisters Anime Refresher tasks from Windows Task Scheduler. | `python main.py --remove-task-scheduler` |

### 3. Ignore List Management

Folders or files on the ignore list are strictly skipped during scanning and will never be processed, renamed, or modified.

| Flag | Description | Example |
| :--- | :--- | :--- |
| `--ignore <ITEMS...>` | Adds folder names or paths to persistent SQLite ignore list. | `python main.py --ignore "Movies" "Others"` |
| `--list-ignored` | Displays all folders and files currently ignored. | `python main.py --list-ignored` |
| `--unignore <ITEMS...>` | Removes specified entries from the ignore list. | `python main.py --unignore "Movies"` |
| `--reset-ignored` | Clears all entries from the ignore list. | `python main.py --reset-ignored` |

## 📡 Real-Time NDJSON Streaming Protocol

When launched with `--start-automation-stream`, `anime-refresher-cli` directs normal human logs to `stderr` and outputs strictly formatted single-line JSON objects to `stdout` with automatic flushing. This allows external applications (e.g. Flutter, Electron, React Native, or Go) to ingest live updates without polling.

### Event Payload Schema

```json
{
  "string_event": "download_update",
  "string_timestamp": "2026-09-22T22:45:10.123456Z",
  "string_anime_name": "Sousou no Frieren",
  "int_episode_number": 28,
  "string_filename": "Sousou no Frieren 28.mp4",
  "string_download_status": "in-progress",
  "float_progress_percentage": 68.4,
  "int_downloaded_bytes": 482344960,
  "int_total_bytes": 705191936,
  "float_speed_mbps": 12.8,
  "string_short_error_message": "",
  "string_error_log_message": ""
}
```

### Download Status Enum Values
- `"queued"`: Episode identified as missing and queued for download.
- `"in-progress"`: File chunks currently transferring over HTTP stream.
- `"completed"`: File successfully downloaded, verified, and moved to anime folder.
- `"failed"`: Stream error, network drop, or stall detected (includes error message).
- `"skipped"`: Episode skipped due to ignore rule, dry-run mode, or quality unavailability.

### Dart / Flutter Integration Example
```dart
import 'dart:convert';
import 'dart:io';

Future<void> monitorAnimeRefresher() async {
  Process process = await Process.start(
    'env/Scripts/python.exe',
    ['main.py', '--start-automation-stream'],
    workingDirectory: r'D:\Documents\Programming\Languages\Python\Automation\anime-refresher-cli',
  );

  process.stdout
      .transform(utf8.decoder)
      .transform(const LineSplitter())
      .listen((String line) {
    if (line.trim().startsWith('{') && line.trim().endsWith('}')) {
      Map<String, dynamic> event = jsonDecode(line);
      String status = event['string_download_status'] ?? '';
      String anime = event['string_anime_name'] ?? '';
      double progress = (event['float_progress_percentage'] as num?)?.toDouble() ?? 0.0;
      double speed = (event['float_speed_mbps'] as num?)?.toDouble() ?? 0.0;

      print('[$status] $anime: ${progress.toStringAsFixed(1)}% at ${speed.toStringAsFixed(2)} MB/s');
    }
  });

  process.stderr
      .transform(utf8.decoder)
      .transform(const LineSplitter())
      .listen((String logLine) => stderr.writeln('[CLI Log] $logLine'));
}
```

## 🤖 Local AI & Episode Extraction Pipeline

Parsing episode numbers from arbitrary filenames and video releases is notoriously challenging due to inconsistent season suffixes, release group tags, and Roman numerals (e.g. `[SubsPlease] Show Name S2 - 04 [1080p].mkv` vs `Show Name Season IV 14.mp4`).

```mermaid
flowchart LR
    A["Raw Filename"] --> B{"Safety Regex Pass"}
    B -- "Clear match" --> C["Deterministic Episode Integer"]
    B -- "Ambiguous / Multi-number" --> D["AI Normalizer (Qwen 2.5 0.5B GGUF)"]
    D -- "Structured Schema Output" --> E["Validated Integer"]
    D -- "Timeout / Off-nominal" --> F["Fallback Token Fuzzy Matcher"]
    F --> E
```

1. **Pre-Processing Normalization:** Strips Windows-invalid characters, common stopwords, and resolves Roman numerals (`Season IV` $\to$ `Season 4`).
2. **Deterministic Regex:** Multi-pattern cascade matching absolute episode indices, season-prefixed numbering, and bracketed numbers.
3. **In-Process AI Fallback:** Evaluates complex multi-number titles against the embedded `Qwen2.5-0.5B` model weights with zero external cloud or network dependencies.

## 🛡️ SafetyGuard Protection

To prevent accidental modification, renaming, or data loss of your existing media collection:

- **Immutable Existing Files:** A programmatic barrier (`SafetyGuard`) validates existing video filenames against an initial snapshot.
- **Strict Read-Only Local Verification:** The automation engine will **never** delete, edit, or overwrite pre-existing video files in your library folders.
- **Atomic Move Staging:** New downloads stream exclusively to `%TEMP%\anime-refresher\`. Only after stream validation confirms a file size $> 1\text{ MB}$ is the file atomically moved to its destination folder.

## ⚙️ Configuration & Environment Variables (`.env`)

All configurable values are stored in `.env` in the CLI root directory:

```ini
# Target Anime Library Root
TARGET_DIR=D:\Videos\Anime Unwatched

# Preferred Stream Resolution (1080, 720, 480, 360)
PREFERRED_RESOLUTION=1080

# Audio Preference (sub, dub, sub_strict, dub_strict)
AUDIO_PREFERENCE=sub

# Browser Execution Engine (camoufox, firefox, chromium)
BROWSER_TYPE=firefox
HEADLESS=true

# Inactivity Stall Timeout Watchdog Window (seconds)
STALL_TIMEOUT_SECONDS=45

# Local AI Model Settings
MODEL_URL=https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf
MODEL_FILENAME=qwen2.5-0.5b-instruct-q4_k_m.gguf

# Scheduled Automation Run Times
SCHEDULE_TIMES=06:00, 12:00, 22:00
```

## 📊 SQLite Database Schema & Reporting

The engine maintains persistent operational state in `anime_refresher.db` with SQLite WAL (Write-Ahead Logging) mode:

- **`series`**: Monitored anime titles, folder names, total episode counts, poster status, and last checked timestamps.
- **`downloaded_episodes`**: Historical record of downloaded episodes per series, stored file paths, resolution, and audio track.
- **`settings`**: Dynamic runtime key-value store.
- **`ignored_items`**: Persistent list of excluded anime directory names and files.
- **`mirror_health`**: Mirror responsiveness statistics and failure counts for resilient mirror rotation.

### Interactive HTML Error Report (`errors.html`)
When title mismatches, 404 responses, or mirror challenge blocks occur, the reporter compiles an interactive `errors.html` diagnostic dashboard complete with:
- Fuzzy string distance breakdown.
- Direct hyperlinks to Animepahe search pages for quick manual validation.
- Clear suggested remediation steps.

## 🧪 Testing & Verification

The test suite covers unit components, safety safeguards, AI parsing accuracy, and stream downloaders:

```powershell
# Run component tests
python -m unittest discover -s tests -p "test_components.py"

# Verify SafetyGuard invariants
python -m unittest tests.test_components.TestAnimeRefresherComponents.test_safety_guard_protection
```

## 🔧 Troubleshooting & FAQ

<details>
<summary><b>Q: Animepahe mirror gets stuck on Cloudflare Turnstile challenge.</b></summary>
<p>Ensure you have Camoufox or Playwright properly installed with browser dependencies. If running headlessly encounters persistent blocks, run with visible browser mode to inspect challenge state:</p>
<pre><code>python main.py --start-automation --headful-browser</code></pre>
</details>

<details>
<summary><b>Q: How does the inactivity stall watchdog work?</b></summary>
<p>Unlike blunt wall-clock timeouts that kill legitimate slow downloads after 5 minutes, the Inactivity Watchdog tracks packet arrival. It streams chunks (256 KB) and only triggers an abort if 0 bytes have been received for <code>STALL_TIMEOUT_SECONDS</code> (45s). Large 600MB+ episodes will download uninterrupted regardless of total elapsed time.</p>
</details>

<details>
<summary><b>Q: A folder has a special title that fails fuzzy matching.</b></summary>
<p>Check <code>errors.html</code> in the CLI folder. It displays the exact search queries dispatched, similarity scores, and candidate titles. Ensure your local folder name closely matches Animepahe's canonical English or Romaji title.</p>
</details>

<details>
<summary><b>Q: How do I ignore non-anime folders (e.g. Movies, Backups)?</b></summary>
<p>Use the persistent ignore CLI flag:</p>
<pre><code>python main.py --ignore "Movies" "Backups" "Others"</code></pre>
</details>

## 🤝 Contributing

Contributions, bug reports, and enhancements are welcome!
1. Fork the Repository.
2. Create a Feature Branch (`git checkout -b feature/CoolFeature`).
3. Commit your Changes (`git commit -m "Add CoolFeature"`).
4. Push to the Branch (`git push origin feature/CoolFeature`).
5. Open a Pull Request.

## 📄 License

This project is licensed under the **Mozilla Public License 2.0 (MPL-2.0)**. See the [LICENSE.md](LICENSE.md) file for details.

## 👤 Author & Maintainer

**Sam Adrian Sabalo**  
*Full Stack Developer & Software Engineer*

- **GitHub:** [AceBurgundy](https://github.com/AceBurgundy)
- **Website:** [sam-sabalo.vercel.app](https://sam-sabalo.vercel.app)
- **Email:** [samadriansabalo99@gmail.com](mailto:samadriansabalo99@gmail.com)
