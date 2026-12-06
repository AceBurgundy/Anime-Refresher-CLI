/**
 * Navigation item specification: CLI Commands & Setup.
 */
window.DOCUMENTATION_ITEMS = window.DOCUMENTATION_ITEMS || {};
window.DOCUMENTATION_ITEMS["data/navigation-items/cli-commands-and-setup.js"] = {
  "item_title": "CLI Commands & Setup",
  "icon_name": "terminal",
  "header_container": {
    "title": "Installation & CLI Command Reference",
    "description": "Complete guide to environment installation, configuration flags, ignore list controls, and Windows Task Scheduler integration.",
    "badge_list": [
      { "icon_name": "terminal", "badge_label": "main.py Entrypoint" },
      { "icon_name": "schedule", "badge_label": "Task Scheduler Ready" }
    ]
  },
  "tab_list": [
    {
      "tab_title": "CLI Flags",
      "icon_name": "flag",
      "section_blocks": [
        {
          "heading_title": "Core Execution & Configuration Commands",
          "block_type": "code_block",
          "header_label": "PowerShell \u2022 CLI Usage",
          "language_identifier": "powershell",
          "code_content": "# Run on-demand synchronization\npython main.py --start-automation\n\n# Stream real-time NDJSON updates for GUI controllers\npython main.py --start-automation-stream\n\n# Bound a run to specific resolution, download count, and folder count\npython main.py --start-automation --single-cycle --preferred-resolution 720 --max-downloads 5 --folder-limit 10\n\n# Persist directory, audio, and resolution defaults to .env\npython main.py --set-target-directory \"D:\\Videos\\Anime Unwatched\"\npython main.py --set-audio-preference sub\npython main.py --set-preferred-resolution 1080\n\n# Manage SQLite ignore list\npython main.py --ignore Others\npython main.py --list-ignored\npython main.py --unignore Others"
        }
      ]
    }
  ]
};
