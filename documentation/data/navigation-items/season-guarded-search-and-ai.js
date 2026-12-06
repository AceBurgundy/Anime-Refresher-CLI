/**
 * Navigation item specification: Season-Guarded Search & AI Parser.
 */
window.DOCUMENTATION_ITEMS = window.DOCUMENTATION_ITEMS || {};
window.DOCUMENTATION_ITEMS["data/navigation-items/season-guarded-search-and-ai.js"] = {
  "item_title": "Season-Guarded Search & AI",
  "icon_name": "psychology",
  "header_container": {
    "title": "Season-Guarded Multi-Tier Search & AI Parser",
    "description": "Eliminating false 'not found' errors and wrong-season collisions via multi-tier query accumulation, AniList/Jikan Romaji aliases, and strict Season/Act/Part guards.",
    "badge_list": [
      { "icon_name": "search",       "badge_label": "4-Tier Query Accumulator" },
      { "icon_name": "translate",    "badge_label": "AniList & Jikan Aliases" },
      { "icon_name": "verified",     "badge_label": "Strict Season Guards" }
    ]
  },
  "tab_list": [
    {
      "tab_title": "Matching Engine",
      "icon_name": "tune",
      "section_blocks": [
        {
          "heading_title": "How Anime Resolution Works",
          "block_type": "diamond_list",
          "diamond_items": [
            {
              "highlighted_prefix": "Pronoun-Safe Roman Numeral Normalization:",
              "item_description": "Normalizes sequel numerals (II through X) without corrupting the English pronoun 'I' in titles like 'Hello, I Am a Witch' or 'I'm Dating a Dark Summoner'."
            },
            {
              "highlighted_prefix": "Strict Season/Act/Part Compatibility:",
              "item_description": "extract_season_number() and are_seasons_compatible() prevent Season 2, Season 3, Act.2, or IV folders from colliding with Season 1 or another season — and auto-invalidate stale wrong-season SQLite caches."
            },
            {
              "highlighted_prefix": "Multi-Tier Candidate Accumulation:",
              "item_description": "search_anime_title() no longer aborts early when Tier 1 returns unrelated results; it accumulates deduplicated candidates across punctuation-free, base-title, prefix, and AniList/Jikan Romaji alias queries until a high-confidence match is found."
            },
            {
              "highlighted_prefix": "Alias-Aware Candidate Scoring:",
              "item_description": "rank_and_score_candidates() evaluates candidates against both the local English folder name and resolved AniList/Jikan Romaji aliases while enforcing folder_title season compatibility."
            }
          ]
        }
      ]
    }
  ]
};
