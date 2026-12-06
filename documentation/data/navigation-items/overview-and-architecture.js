/**
 * Navigation item specification: Overview & Architecture.
 */
window.DOCUMENTATION_ITEMS = window.DOCUMENTATION_ITEMS || {};
window.DOCUMENTATION_ITEMS["data/navigation-items/overview-and-architecture.js"] = {
  "item_title": "Overview & Architecture",
  "icon_name": "architecture",
  "header_container": {
    "title": "Overview & Pipeline Architecture",
    "description": "End-to-end 4-step synchronization pipeline uniting SafetyGuard immutability, local episode scanning, change-agnostic scraping, and stall-protected chunked downloads.",
    "badge_list": [
      { "icon_name": "shield",   "badge_label": "SafetyGuard Immutability" },
      { "icon_name": "storage",  "badge_label": "SQLite WAL Persistence" },
      { "icon_name": "stream",   "badge_label": "NDJSON Event Bus" }
    ]
  },
  "tab_list": [
    {
      "tab_title": "Pipeline Flow",
      "icon_name": "account_tree",
      "section_blocks": [
        {
          "heading_title": "Four-Step Automation Lifecycle",
          "block_type": "diamond_list",
          "diamond_items": [
            {
              "highlighted_prefix": "Step 1 \u2014 SafetyGuard Snapshot Verification:",
              "item_description": "Arms pre-run filesystem guards in core/safety.py so existing unwatched video files can never be modified, overwritten, or deleted."
            },
            {
              "highlighted_prefix": "Step 2 \u2014 Model & Environment Validation:",
              "item_description": "Checks local GGUF AI weights in models/ and automatically falls back to deterministic regex + heuristic parsing when weights are absent."
            },
            {
              "highlighted_prefix": "Step 3 \u2014 Local Unwatched Collection Scan:",
              "item_description": "Scans TARGET_DIR via core/scanner.py, skipping SQLite-persisted ignored folders/files and extracting local episode integers."
            },
            {
              "highlighted_prefix": "Step 4 \u2014 Per-Series Dynamic Sync & Streaming:",
              "item_description": "Resolves live sessions on Animepahe, validates cached titles for season compatibility, queues missing episodes, streams via HTTPX with a 45s stall watchdog, and updates errors.html."
            }
          ]
        }
      ]
    }
  ]
};
