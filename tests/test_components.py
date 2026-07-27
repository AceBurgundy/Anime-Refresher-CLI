import io
import unittest
import tempfile
import shutil
from pathlib import Path
from PIL import Image

from core.state_manager import StateManager
from core.ai_helper import AIHelper
from core.scanner import LocalScanner, AnimeFolder
from core.downloader import ResilientDownloader
from core.scraper import AnimepaheScraper
from core.poster_manager import PosterManager
from core.model_manager import ModelManager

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

    def test_poster_manager_png_conversion(self):
        pm = PosterManager()
        anime_folder = self.test_dir / "Solo Leveling"
        anime_folder.mkdir(parents=True, exist_ok=True)

        self.assertFalse(pm.has_poster(anime_folder))

        # Create a synthetic test image in memory
        img = Image.new("RGB", (200, 300), color=(73, 109, 137))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        raw_bytes = buf.getvalue()

        # Save and verify conversion to PNG
        saved = pm.save_poster_from_bytes(raw_bytes, anime_folder)
        self.assertTrue(saved)
        self.assertTrue(pm.has_poster(anime_folder))
        
        poster_file = anime_folder / "poster.png"
        self.assertTrue(poster_file.exists())
        
        # Verify saved format is true PNG
        with Image.open(poster_file) as opened_img:
            self.assertEqual(opened_img.format, "PNG")

    def test_audio_preference_selection(self):
        sm = StateManager(state_file=self.state_file)
        
        sample_options = [
            {"text": "1080p (English)", "href": "http://example.com/1080p-eng"},
            {"text": "720p (English)", "href": "http://example.com/720p-eng"},
            {"text": "1080p (Subbed)", "href": "http://example.com/1080p-sub"},
            {"text": "720p (Subbed)", "href": "http://example.com/720p-sub"}
        ]

        # 1. Test SUB preference (default)
        scraper_sub = AnimepaheScraper(state_manager=sm, audio_preference="sub")
        opt_sub = scraper_sub._select_preferred_source(sample_options, "Test Series", 1)
        self.assertIsNotNone(opt_sub)
        self.assertEqual(opt_sub["href"], "http://example.com/1080p-sub")

        # 2. Test DUB preference
        scraper_dub = AnimepaheScraper(state_manager=sm, audio_preference="dub")
        opt_dub = scraper_dub._select_preferred_source(sample_options, "Test Series", 1)
        self.assertIsNotNone(opt_dub)
        self.assertEqual(opt_dub["href"], "http://example.com/1080p-eng")

        # 3. Test STRICT SUB preference
        dub_only_options = [{"text": "1080p (English)", "href": "http://example.com/1080p-eng"}]
        opt_strict_sub = scraper_sub._select_preferred_source(dub_only_options, "Test Series", 2)
        # In strict sub mode, dub-only options return None
        scraper_strict_sub = AnimepaheScraper(state_manager=sm, audio_preference="sub_strict")
        opt_strict = scraper_strict_sub._select_preferred_source(dub_only_options, "Test Series", 2)
        self.assertIsNone(opt_strict)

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
