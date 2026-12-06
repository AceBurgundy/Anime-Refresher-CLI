from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from json import dumps as json_dumps
from logging import Logger, getLogger
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from core.safety import safety_guard

logger: Logger = getLogger("anime_refresher.reporter")


@dataclass
class AnimeErrorEntry:
    """
    Data container representing a single recorded pipeline error or title mismatch.

    Attributes
    ----------
    folder_name : str
        Local directory name of the anime.
    search_query : str
        Search phrase dispatched to Animepahe.
    closest_candidate : str
        Best matched catalog candidate title found.
    similarity_score : float
        Calculated string similarity ratio (0.0 to 100.0).
    error_type : str
        Category identifier for the error.
    human_message : str
        Readable diagnostic description.
    suggested_action : str
        Recommended user remediation step.
    animepahe_search_url : str
        Direct hyperlink to the mirror search page.
    timestamp : str
        ISO 8601 UTC timestamp of occurrence.
    """

    folder_name: str
    search_query: str
    closest_candidate: str
    similarity_score: float
    error_type: str
    human_message: str
    suggested_action: str
    animepahe_search_url: str
    timestamp: str


class ErrorReporter:
    """
    Manages collection of automation errors and renders an interactive modern errors.html report.

    Attributes
    ----------
    errors : List[AnimeErrorEntry]
        In-memory sequence of accumulated error records.
    """

    errors: List[AnimeErrorEntry]

    def __init__(self) -> None:
        """
        Initialize an empty ErrorReporter collection.
        """
        self.errors: List[AnimeErrorEntry] = []

    def clear(self) -> None:
        """Clear all in-memory error records."""
        self.errors.clear()

    def has_errors(self) -> bool:
        """
        Check if any errors have been recorded.

        Returns
        -------
        bool
            True if one or more error entries exist, False otherwise.
        """
        return len(self.errors) > 0

    def add_title_mismatch_error(
        self,
        folder_name: str,
        search_query: str,
        closest_candidate: str,
        similarity_score: float,
        base_url: str = "https://animepahe.pw",
    ) -> None:
        """
        Record a title mismatch or low-confidence search result error.

        Parameters
        ----------
        folder_name : str
            Name of the local anime folder.
        search_query : str
            Query string submitted to the search provider.
        closest_candidate : str
            Best match candidate found on the site.
        similarity_score : float
            Fuzzy similarity ratio between 0.0 and 1.0.
        base_url : str, default="https://animepahe.pw"
            Base URL of the active search mirror.
        """
        score_percentage: int = int(similarity_score * 100)
        search_url: str = f"{base_url.rstrip('/')}/?q={quote_plus(folder_name)}"

        if closest_candidate:
            message: str = (
                f"Search for '{folder_name}' returned '{closest_candidate}' as the closest result "
                f"(Match Confidence: {score_percentage}%), which did not meet the required matching threshold."
            )
            suggestion: str = (
                f"Please rename the folder to '{closest_candidate}' or check the official site title."
            )
        else:
            message: str = f"Search query '{search_query}' yielded 0 search results on Animepahe."
            suggestion: str = (
                "Please check Animepahe to find the exact official Japanese or English title and rename the folder."
            )

        entry: AnimeErrorEntry = AnimeErrorEntry(
            folder_name=folder_name,
            search_query=search_query,
            closest_candidate=closest_candidate or "None found",
            similarity_score=round(similarity_score, 2),
            error_type="title_mismatch" if closest_candidate else "not_found",
            human_message=message,
            suggested_action=suggestion,
            animepahe_search_url=search_url,
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )
        self.errors.append(entry)

    def add_generic_error(
        self,
        folder_name: str,
        error_type: str,
        message: str,
        suggestion: str = "",
        base_url: str = "https://animepahe.pw",
    ) -> None:
        """
        Record a general download, network, or extraction failure.

        Parameters
        ----------
        folder_name : str
            Name of the local anime folder.
        error_type : str
            Categorical identifier for the error.
        message : str
            Human-readable message describing the failure.
        suggestion : str, default=""
            Suggested remediation step.
        base_url : str, default="https://animepahe.pw"
            Base URL of the active mirror.
        """
        search_url: str = f"{base_url.rstrip('/')}/?q={quote_plus(folder_name)}"
        entry: AnimeErrorEntry = AnimeErrorEntry(
            folder_name=folder_name,
            search_query=folder_name,
            closest_candidate="N/A",
            similarity_score=0.0,
            error_type=error_type,
            human_message=message,
            suggested_action=suggestion or "Retry during the next automated cycle.",
            animepahe_search_url=search_url,
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )
        self.errors.append(entry)

    def sync_unresolved_errors(
        self, unresolved_list: List[Dict[str, Any]], base_url: str = "https://animepahe.pw"
    ) -> None:
        """
        Synchronize cumulative persistent unresolved errors from database into the report.

        Parameters
        ----------
        unresolved_list : List[Dict[str, Any]]
            List of unresolved error dictionaries from DatabaseManager.
        base_url : str, default "https://animepahe.pw"
            Base URL of the active search mirror.
        """
        self.errors.clear()
        for item in unresolved_list:
            folder: str = item.get("folder_name", "")
            err_type: str = item.get("error_type", "unknown")
            msg: str = item.get("message", "")
            details: str = item.get("details", "")
            last_seen: str = item.get("last_seen", "")
            count: int = item.get("occurrence_count", 1)
            search_url: str = f"{base_url.rstrip('/')}/?q={quote_plus(folder)}"

            if err_type == "download_failed":
                suggestion: str = "Check storage space or retry downloading."
            elif err_type in ("search_timeout", "catalog_fetch_error"):
                suggestion: str = "Mirror or network was delayed/blocked. Will retry automatically."
            elif err_type == "title_mismatch":
                suggestion: str = f"Please rename the folder to '{details}' or check the official site title."
            else:
                suggestion: str = "Please check Animepahe to find the exact official Japanese or English title and rename the folder."

            display_msg: str = msg
            if count > 1 and f"(Seen {count} times)" not in msg:
                display_msg = f"{msg} (Seen {count} times)"

            entry: AnimeErrorEntry = AnimeErrorEntry(
                folder_name=folder,
                search_query=folder,
                closest_candidate=details or ("N/A" if err_type != "title_mismatch" else "None found"),
                similarity_score=0.0,
                error_type=err_type,
                human_message=display_msg,
                suggested_action=suggestion,
                animepahe_search_url=search_url,
                timestamp=last_seen or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )
            self.errors.append(entry)

    def write_html_report(self, output_path: Path) -> bool:
        """
        Render errors.html with an interactive dashboard and embedded JSON data.

        Parameters
        ----------
        output_path : Path
            File destination path for the generated HTML report.

        Returns
        -------
        bool
            True if report was generated or cleaned successfully, False on error.
        """
        try:
            safety_guard.verify_write_safety(output_path)
        except Exception as safety_error:
            logger.error(f"Safety violation writing error report: {safety_error}")
            return False

        # If no errors, render a clean state dashboard rather than unlinking
        if not self.errors:
            now_str: str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            clean_html: str = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Anime Refresher - All Series Synchronized</title>
    <style>
        :root {{
            --bg: #0f172a;
            --surface: #1e293b;
            --border: #334155;
            --text: #f8fafc;
            --text-muted: #94a3b8;
            --primary: #38bdf8;
            --success: #10b981;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        }}
        body {{
            background-color: var(--bg);
            color: var(--text);
            padding: 2rem 1.5rem;
            line-height: 1.5;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 3rem 2.5rem;
            max-width: 600px;
            text-align: center;
            box-shadow: 0 10px 25px rgba(0,0,0,0.3);
        }}
        .icon {{
            font-size: 3.5rem;
            margin-bottom: 1rem;
        }}
        h1 {{
            font-size: 1.75rem;
            font-weight: 700;
            color: var(--success);
            margin-bottom: 0.75rem;
        }}
        p {{
            color: var(--text-muted);
            font-size: 1rem;
            margin-bottom: 1.5rem;
        }}
        .badge {{
            display: inline-block;
            background: rgba(16, 185, 129, 0.15);
            color: var(--success);
            border: 1px solid rgba(16, 185, 129, 0.3);
            padding: 0.35rem 0.85rem;
            border-radius: 9999px;
            font-size: 0.85rem;
            font-weight: 600;
            margin-bottom: 1.5rem;
        }}
        .btn-reload {{
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            margin-bottom: 1.5rem;
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--primary);
            padding: 0.55rem 1.25rem;
            border-radius: 8px;
            font-size: 0.9rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .btn-reload:hover {{
            background: var(--primary);
            color: #000;
            border-color: var(--primary);
        }}
        .meta {{
            font-size: 0.85rem;
            color: var(--text-muted);
            border-top: 1px solid var(--border);
            padding-top: 1rem;
        }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">✨</div>
        <h1>All Series Synchronized</h1>
        <div class="badge">0 Errors &bull; Status: Healthy</div>
        <p>No attention required. All anime series matched catalog records cleanly without unresolved errors or title mismatches.</p>
        <div>
            <button class="btn-reload" onclick="location.reload(true)">↻ Refresh Status</button>
        </div>
        <div class="meta">
            Last Synchronized: {now_str}
        </div>
    </div>
</body>
</html>
"""
            try:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(clean_html, encoding="utf-8")
                logger.info(f"Generated clean status report (0 errors) at: {output_path}")
                return True
            except Exception as write_error:
                logger.error(f"Failed to write clean status report: {write_error}")
                return False

        errors_json: str = json_dumps(
            [asdict(error_entry) for error_entry in self.errors],
            ensure_ascii=False,
            indent=2,
        )

        html_content: str = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Anime Refresher - Attention Required</title>
    <style>
        :root {{
            --bg: #0f172a;
            --surface: #1e293b;
            --surface-hover: #334155;
            --border: #334155;
            --text: #f8fafc;
            --text-muted: #94a3b8;
            --primary: #38bdf8;
            --primary-hover: #0ea5e9;
            --danger: #f43f5e;
            --warning: #f59e0b;
            --success: #10b981;
            --badge-bg: rgba(56, 189, 248, 0.1);
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        }}
        body {{
            background-color: var(--bg);
            color: var(--text);
            padding: 2rem 1.5rem;
            line-height: 1.5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 1rem;
            margin-bottom: 2rem;
            padding-bottom: 1.5rem;
            border-bottom: 1px solid var(--border);
        }}
        .header-title h1 {{
            font-size: 1.75rem;
            font-weight: 700;
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }}
        .header-title p {{
            color: var(--text-muted);
            font-size: 0.95rem;
            margin-top: 0.25rem;
        }}
        .stats {{
            display: flex;
            gap: 1rem;
        }}
        .stat-badge {{
            background-color: var(--surface);
            border: 1px solid var(--border);
            padding: 0.5rem 1rem;
            border-radius: 8px;
            font-size: 0.9rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        .stat-badge .count {{
            font-weight: 700;
            color: var(--danger);
        }}
        .controls {{
            display: flex;
            gap: 1rem;
            margin-bottom: 1.5rem;
            flex-wrap: wrap;
        }}
        .search-box {{
            flex: 1;
            min-width: 260px;
            position: relative;
        }}
        .search-box input {{
            width: 100%;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 0.65rem 1rem;
            color: var(--text);
            font-size: 0.95rem;
            outline: none;
            transition: border-color 0.2s;
        }}
        .search-box input:focus {{
            border-color: var(--primary);
        }}
        .filter-pills {{
            display: flex;
            gap: 0.5rem;
        }}
        .pill {{
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-muted);
            padding: 0.5rem 0.85rem;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.85rem;
            transition: all 0.2s;
        }}
        .pill:hover, .pill.active {{
            background: var(--primary);
            color: #000;
            font-weight: 600;
            border-color: var(--primary);
        }}
        .grid {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 1rem;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 1.25rem 1.5rem;
            transition: transform 0.15s, border-color 0.15s;
        }}
        .card:hover {{
            border-color: var(--surface-hover);
        }}
        .card-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 1rem;
            margin-bottom: 0.75rem;
        }}
        .folder-title {{
            font-size: 1.15rem;
            font-weight: 600;
            color: var(--primary);
            word-break: break-word;
        }}
        .type-tag {{
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            padding: 0.2rem 0.6rem;
            border-radius: 4px;
            font-weight: 700;
        }}
        .type-tag.title_mismatch {{ background: rgba(245, 158, 11, 0.2); color: var(--warning); }}
        .type-tag.not_found {{ background: rgba(244, 63, 94, 0.2); color: var(--danger); }}
        .type-tag.download_failed {{ background: rgba(244, 63, 94, 0.2); color: var(--danger); }}
        .card-body {{
            font-size: 0.95rem;
            color: var(--text);
            margin-bottom: 1rem;
        }}
        .suggestion-box {{
            background: rgba(15, 23, 42, 0.6);
            border-left: 3px solid var(--warning);
            padding: 0.75rem 1rem;
            border-radius: 0 6px 6px 0;
            margin-bottom: 1rem;
            font-size: 0.9rem;
        }}
        .suggestion-box strong {{
            color: var(--warning);
        }}
        .card-actions {{
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
        }}
        .btn {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.45rem 0.85rem;
            border-radius: 6px;
            font-size: 0.85rem;
            font-weight: 500;
            text-decoration: none;
            cursor: pointer;
            border: 1px solid transparent;
            transition: all 0.2s;
        }}
        .btn-primary {{
            background: var(--primary);
            color: #000;
        }}
        .btn-primary:hover {{
            background: var(--primary-hover);
        }}
        .btn-secondary {{
            background: var(--surface-hover);
            color: var(--text);
            border-color: var(--border);
        }}
        .btn-secondary:hover {{
            background: #475569;
        }}
        .empty-state {{
            text-align: center;
            padding: 4rem 1rem;
            color: var(--text-muted);
        }}
        .copy-toast {{
            position: fixed;
            bottom: 2rem;
            right: 2rem;
            background: var(--success);
            color: #fff;
            padding: 0.65rem 1.25rem;
            border-radius: 6px;
            font-size: 0.9rem;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            opacity: 0;
            transition: opacity 0.3s;
            pointer-events: none;
        }}
        .copy-toast.show {{
            opacity: 1;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="header-title">
                <h1>⚠ Anime Refresher - Action Required</h1>
                <p>The following folders could not be automatically processed and require attention.</p>
            </div>
            <div class="stats">
                <button class="btn btn-secondary" onclick="location.reload(true)">↻ Refresh Status</button>
                <div class="stat-badge">
                    <span>Pending Items:</span>
                    <span class="count" id="errorCount">{len(self.errors)}</span>
                </div>
            </div>
        </header>

        <div class="controls">
            <div class="search-box">
                <input type="text" id="searchInput" placeholder="Filter anime folders or errors...">
            </div>
            <div class="filter-pills">
                <button class="pill active" data-filter="all">All ({len(self.errors)})</button>
                <button class="pill" data-filter="title_mismatch">Title Mismatch</button>
                <button class="pill" data-filter="not_found">Not Found</button>
            </div>
        </div>

        <div class="grid" id="errorGrid">
            <!-- Rendered dynamically via JavaScript -->
        </div>

        <div class="empty-state" id="emptyState" style="display: none;">
            <h2>🎉 No matching error records found</h2>
            <p>Try adjusting your search filter.</p>
        </div>
    </div>

    <div class="copy-toast" id="copyToast">Copied to clipboard!</div>

    <script>
        const ERRORS_DATA = {errors_json};

        let currentFilter = 'all';
        let searchQuery = '';

        function renderErrors() {{
            const grid = document.getElementById('errorGrid');
            const emptyState = document.getElementById('emptyState');
            grid.innerHTML = '';

            const filtered = ERRORS_DATA.filter(item => {{
                const matchesFilter = currentFilter === 'all' || item.error_type === currentFilter;
                const matchesSearch = item.folder_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                                      item.closest_candidate.toLowerCase().includes(searchQuery.toLowerCase()) ||
                                      item.human_message.toLowerCase().includes(searchQuery.toLowerCase());
                return matchesFilter && matchesSearch;
            }});

            if (filtered.length === 0) {{
                emptyState.style.display = 'block';
                return;
            }} else {{
                emptyState.style.display = 'none';
            }}

            filtered.forEach(item => {{
                const card = document.createElement('div');
                card.className = 'card';

                const badgeText = item.error_type === 'title_mismatch' ? 'Title Mismatch' :
                                  item.error_type === 'not_found' ? 'Not Found' : 'Download Error';

                card.innerHTML = `
                    <div class="card-header">
                        <div class="folder-title">${{escapeHtml(item.folder_name)}}</div>
                        <span class="type-tag ${{item.error_type}}">${{badgeText}}</span>
                    </div>
                    <div class="card-body">
                        <p>${{escapeHtml(item.human_message)}}</p>
                    </div>
                    <div class="suggestion-box">
                        <strong>Action Needed:</strong> ${{escapeHtml(item.suggested_action)}}
                    </div>
                    <div class="card-actions">
                        <a href="${{item.animepahe_search_url}}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">
                            🔍 Search on Animepahe
                        </a>
                        ${{item.closest_candidate && item.closest_candidate !== 'None found' && item.closest_candidate !== 'N/A' ? `
                            <button class="btn btn-secondary" onclick="copyToClipboard('${{escapeHtml(item.closest_candidate)}}')">
                                📋 Copy Suggested Name
                            </button>
                        ` : ''}}
                    </div>
                `;
                grid.appendChild(card);
            }});
        }}

        function escapeHtml(str) {{
            return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        }}

        function copyToClipboard(text) {{
            navigator.clipboard.writeText(text).then(() => {{
                const toast = document.getElementById('copyToast');
                toast.textContent = `Copied "${{text}}" to clipboard!`;
                toast.classList.add('show');
                setTimeout(() => toast.classList.remove('show'), 2500);
            }});
        }}

        document.getElementById('searchInput').addEventListener('input', (e) => {{
            searchQuery = e.target.value;
            renderErrors();
        }});

        document.querySelectorAll('.pill').forEach(btn => {{
            btn.addEventListener('click', () => {{
                document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
                btn.classList.add('active');
                currentFilter = btn.dataset.filter;
                renderErrors();
            }});
        }});

        // Initial Render
        renderErrors();
    </script>
</body>
</html>
"""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html_content, encoding="utf-8")
            logger.info(f"Generated interactive error report at: {output_path}")
            return True
        except Exception as write_error:
            logger.error(f"Failed to write HTML error report: {write_error}")
            return False


# Global reporter instance
error_reporter: ErrorReporter = ErrorReporter()
