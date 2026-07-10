import unittest
import tempfile
import shutil
from pathlib import Path
from core.state_manager import StateManager
from core.ai_helper import AIHelper
from core.scanner import LocalScanner
from core.downloader import ResilientDownloader
from core.scraper import AnimepaheScraper

class TestAnimeRefresherComponents(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        self.state_file = self.test_dir / "test_state.json"
        self.temp_download_dir = self.test_dir / "temp"

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_state_manager(self):
        sm = StateManager(state_file=self.state_file)
        self.assertEqual(sm.get_viewed_count("Test Anime", 1), 0)
        
        # Test increment
        c1 = sm.increment_viewed_count("Test Anime", 1)
        self.assertEqual(c1, 1)
        c2 = sm.increment_viewed_count("Test Anime", 1)
        self.assertEqual(c2, 2)
        
        # Test reset
        sm.reset_viewed_count("Test Anime", 1)
        self.assertEqual(sm.get_viewed_count("Test Anime", 1), 0)

        # Test history record
        sm.record_run(downloaded=2, errors=0, notes="Test run")
        self.assertEqual(len(sm.data["history"]), 1)
        self.assertEqual(sm.data["history"][0]["downloaded"], 2)

    def test_ai_helper_regex_extraction(self):
        ai = AIHelper()
        test_files = [
            "Classroom of the Elite Season 3 - 01.ts",
            "Classroom of the Elite Season 3 - 02.ts",
            "Classroom of the Elite Season 3 - 08.mp4",
            "[SubsPlease] Arifureta Season 3 - 15 (1080p) [ABCD1234].mkv",
            "Show.Name.S02E09.1080p.mkv",
            "Kaiju #8 S2 13.mp4",
            "Sakamoto Days Part 2 12.mp4",
            "Spy x Family Season 3 38.mp4"
        ]
        episodes = ai.parse_episode_numbers(test_files)
        self.assertIn(1, episodes)
        self.assertIn(2, episodes)
        self.assertIn(8, episodes)
        self.assertIn(15, episodes)
        self.assertIn(9, episodes)
        self.assertIn(13, episodes)
        self.assertIn(12, episodes)
        self.assertIn(38, episodes)

    def test_sequential_filename_formatting(self):
        ai = AIHelper()
        existing = [
            "Arifureta Shokugyou de Sekai Saikyou Season 3 - 01.ts",
            "Arifureta Shokugyou de Sekai Saikyou Season 3 - 02.ts",
            "Arifureta Shokugyou de Sekai Saikyou Season 3 - 15.ts"
        ]
        new_name = ai.format_sequential_filename(
            anime_folder_name="Arifureta Shokugyou de Sekai Saikyou Season 3",
            existing_filenames=existing,
            episode_num=16,
            downloaded_ext=".mp4"
        )
        self.assertEqual(new_name, "Arifureta Shokugyou de Sekai Saikyou Season 3 - 16.mp4")

    def test_fuzzy_matching(self):
        sm = StateManager(state_file=self.state_file)
        scraper = AnimepaheScraper(state_manager=sm)
        local_folders = [
            "365 Days to the Wedding; Kekkon suru tte, Hontou desu ka",
            "Arifureta Shokugyou de Sekai Saikyou Season 3",
            "Classroom of the Elite Season 3"
        ]
        
        # Test exact & fuzzy match with punctuation variation
        match1 = scraper.match_local_anime("Arifureta Shokugyou de Sekai Saikyou Season 3", local_folders)
        self.assertEqual(match1, "Arifureta Shokugyou de Sekai Saikyou Season 3")

        match2 = scraper.match_local_anime("365 Days to the Wedding: Kekkon suru tte, Hontou desu ka?", local_folders)
        self.assertEqual(match2, "365 Days to the Wedding; Kekkon suru tte, Hontou desu ka")

        match3 = scraper.match_local_anime("Classroom of the Elite 3rd Season", local_folders)
        self.assertEqual(match3, "Classroom of the Elite Season 3")

    def test_downloader_temp_cleanup(self):
        dl = ResilientDownloader(temp_dir=self.temp_download_dir)
        target_anime_dir = self.test_dir / "MyAnime"
        
        # Attempt downloading invalid URL to trigger failure & cleanup
        result = dl.download_file(
            url="http://127.0.0.1:59999/nonexistent.mp4",
            target_dir=target_anime_dir,
            final_filename="MyAnime - 01.mp4",
            timeout_seconds=2.0
        )
        self.assertFalse(result)
        # Verify no partial files left behind
        partial_files = list(self.temp_download_dir.glob("*.partial"))
        self.assertEqual(len(partial_files), 0)

if __name__ == "__main__":
    unittest.main()
