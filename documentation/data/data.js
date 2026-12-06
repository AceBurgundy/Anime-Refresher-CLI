/**
 * Anime Refresher CLI - Documentation Master Data Registry.
 * @type {Object}
 */
const documentationData = {
  brand_name: "Anime Refresher CLI",
  dashboard_path: "data/dashboard.js",
  footer_path: "data/footer.js",
  category_groups: [
    {
      category_name: "Get Started",
      navigation_item_paths: [
        "data/navigation-items/overview-and-architecture.js",
        "data/navigation-items/cli-commands-and-setup.js"
      ]
    },
    {
      category_name: "Core Engine",
      navigation_item_paths: [
        "data/navigation-items/change-agnostic-scraper.js",
        "data/navigation-items/season-guarded-search-and-ai.js"
      ]
    }
  ]
};

export default documentationData;
