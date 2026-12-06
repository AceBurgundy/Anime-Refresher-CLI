/**
 * Navigation item specification: Dashboard Landing Page for Anime Refresher CLI.
 */
window.DOCUMENTATION_ITEMS = window.DOCUMENTATION_ITEMS || {};
window.DOCUMENTATION_ITEMS["data/dashboard.js"] = {
  "item_title": "Dashboard",
  "icon_name": "dashboard",
  "header_container": {
    "title": "Anime Refresher CLI",
    "description": "Autonomous, change-agnostic anime library tracking and download automation engine for Windows. Powered by semantic DOM resolution, season-guarded Romaji alias search, SQLite WAL state management, and stall-protected HTTPX chunk streaming.",
    "badge_list": [
      { "icon_name": "terminal",     "badge_label": "Python 3.10+ CLI" },
      { "icon_name": "security",     "badge_label": "Change-Agnostic Scraper" },
      { "icon_name": "psychology",   "badge_label": "Season-Guarded Search" },
      { "icon_name": "downloading",  "badge_label": "Stall-Protected Streamer" },
      { "icon_name": "storage",      "badge_label": "SQLite WAL + SafetyGuard" },
      { "icon_name": "verified",     "badge_label": "Version 1.3.0" }
    ]
  },
  "tab_list": [
    {
      "tab_title": "Dashboard",
      "icon_name": "dashboard",
      "section_blocks": [
        {
          "heading_title": "Core Engine Capabilities",
          "block_type": "cards_container",
          "description": "Explore the modular architecture behind Anime Refresher CLI and its companion Flutter controller Kyaa!!.",
          "layout_type": "two_cards",
          "cards": [
            {
              "title": "Overview & Pipeline Architecture",
              "description": "Understand the 4-step synchronization pipeline, SafetyGuard immutability snapshots, SQLite WAL persistence, and NDJSON streaming protocol.",
              "label": "Architecture",
              "link": "data/navigation-items/overview-and-architecture.js"
            },
            {
              "title": "Installation & CLI Command Reference",
              "description": "Complete reference for all execution flags, .env configuration keys, ignore list management, and Windows Task Scheduler triggers.",
              "label": "CLI Reference",
              "link": "data/navigation-items/cli-commands-and-setup.js"
            },
            {
              "title": "Change-Agnostic Semantic Scraper",
              "description": "Learn how URL-pattern and accessible-role DOM discovery survives website class/ID redesigns across Animepahe, pahe.win, and Kwik.",
              "label": "Semantic Scraper",
              "link": "data/navigation-items/change-agnostic-scraper.js"
            },
            {
              "title": "Season-Guarded Search & AI Parser",
              "description": "Deep dive into multi-tier query decomposition, AniList/Jikan Romaji alias resolution, and strict Season/Act/Part mismatch guards.",
              "label": "Search & AI",
              "link": "data/navigation-items/season-guarded-search-and-ai.js"
            }
          ]
        }
      ]
    }
  ]
};
