# Anime Refresher

Automated anime tracking and episode downloader for local unwatched collections and Animepahe mirrors, featuring stealth Playwright browser automation, local Ollama LLM integration, resolution fallback logic, and silent chunked streaming downloads.

---

## Features

- **Stealth Automation**: Built with Playwright and `playwright-stealth` with human-like jitter, headers, and anti-bot evasion.
- **Mirror Failover**: Automatically discovers active Animepahe domains (`animepahe.pw`, `animepahe.ru`, `animepahe.org`, `animepahe.com`).
- **AI-Powered Matching & Formatting**: Integrates with local Ollama (`gemma_2B_basic`) for intelligent episode number extraction and sequential filename generation matching existing directory patterns.
- **Deterministic Regex Fallback**: Zero-failure parsing even if Ollama is offline or busy.
- **Resolution Fallback Engine**: Prefers 1080p subbed releases, filters dubs, and automatically drops to 720p if 1080p is unavailable across 3 consecutive runs (`FALLBACK_MAX_RETRIES`).
- **Safe & Silent Downloads**: Downloads to Windows `%TEMP%\anime-refresher` before moving to destination; cleans up partial files on network errors or timeouts.
- **Windows Task Scheduler & Shortcut Launcher**: Integrated shortcut at `C:\shortcuts\anime-refresher.bat` and PowerShell task registrar for daily runs at `06:00`, `12:00`, and `22:00`.

---

## Installation & Setup

1. **Clone/Open Project**:
   ```powershell
   cd D:\Documents\Programming\Languages\Python\Automation\anime-refresher
   ```

2. **Setup Virtual Environment & Dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   .\.venv\Scripts\playwright install chromium
   ```

3. **Verify Ollama**:
   Ensure Ollama is running locally with the configured model:
   ```powershell
   ollama list
   ```

---

## CLI Usage

Run an on-demand scan:
```powershell
# Interactive run
.\.venv\Scripts\python.exe main.py

# Dry-run (scrapes and checks missing episodes without downloading)
.\.venv\Scripts\python.exe main.py --dry-run

# Verbose debug output
.\.venv\Scripts\python.exe main.py -v

# Limit max downloads in a single session
.\.venv\Scripts\python.exe main.py --max-downloads 2
```

Using the global shortcut:
```cmd
C:\shortcuts\anime-refresher.bat --dry-run
```

---

## Register Windows Scheduled Tasks

Run the PowerShell script as Administrator:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_task.ps1
```
