/**
 * Navigation item specification: Change-Agnostic Semantic Scraper.
 */
window.DOCUMENTATION_ITEMS = window.DOCUMENTATION_ITEMS || {};
window.DOCUMENTATION_ITEMS["data/navigation-items/change-agnostic-scraper.js"] = {
  "item_title": "Change-Agnostic Scraper",
  "icon_name": "security",
  "header_container": {
    "title": "Change-Agnostic Semantic Scraper",
    "description": "Process-driven web automation engineered to survive CSS class and element ID redesigns across Animepahe, pahe.win, and Kwik.",
    "badge_list": [
      { "icon_name": "hub",        "badge_label": "Zero Brittle CSS IDs" },
      { "icon_name": "link",       "badge_label": "URL-Pattern Driven" },
      { "icon_name": "touch_app",  "badge_label": "Accessible Role Controls" }
    ]
  },
  "tab_list": [
    {
      "tab_title": "Semantic Workflow",
      "icon_name": "route",
      "section_blocks": [
        {
          "heading_title": "Why Process-Driven Scraping Beats CSS Selectors",
          "block_type": "paragraph",
          "paragraph_text": "Hardcoded CSS selectors like #downloadMenu, #pickDownload, #redirect-link, or .button.is-success break whenever a site owner refactors stylesheets or renames DOM IDs. Anime Refresher CLI v1.3.0 eliminates site-specific class and ID dependencies in core/scraper.py, relying exclusively on stable workflow invariants: API endpoints, URL path structures, accessible button/link semantics, and standard HTML form submission."
        },
        {
          "heading_title": "End-to-End Change-Agnostic Stages",
          "block_type": "diamond_list",
          "diamond_items": [
            {
              "highlighted_prefix": "1. Semantic Page Readiness:",
              "item_description": "Detects cleared pages via structural landmarks (nav, header, main, form, play/anime anchor patterns, search inputs) instead of theme classes."
            },
            {
              "highlighted_prefix": "2. Play-Page Download Discovery:",
              "item_description": "Scans all a[href] links matching download hosts (pahe.win, kwik, /f/) or resolution text (\\d{3,4}p). If hidden behind a toggle, clicks accessible button/[role=button]/a elements matching 'Download'."
            },
            {
              "highlighted_prefix": "3. Interstitial State Observer:",
              "item_description": "Monitors URL transitions for /f/ or kwik, extracts destination URLs from anchors or script tags, and clicks visible Continue/Proceed/Download/Skip controls semantically."
            },
            {
              "highlighted_prefix": "4. Kwik Form Submission & Chunk Streaming:",
              "item_description": "Triggers form button[type='submit'], form input[type='submit'], or visible Download controls, then streams the authenticated CDN URL via HTTPX with a 45-second stall watchdog and native browser fallback."
            }
          ]
        }
      ]
    }
  ]
};
