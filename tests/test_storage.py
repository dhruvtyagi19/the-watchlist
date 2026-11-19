import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app import storage


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.directory.name) / "nested" / "watchlist.sqlite3"
        self.environment = patch.dict(os.environ, {"WATCHLIST_DB_PATH": str(self.db_path)})
        self.environment.start()
        storage.init_db()

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()

    def test_profile_defaults_and_persistence(self):
        self.assertEqual(storage.get_profile(), {
            "name": "Movie lover", "favorite_genres": [],
            "preferred_type": "", "hide_unavailable": False,
        })
        profile = {
            "name": "River", "favorite_genres": ["Mystery", "Science Fiction"],
            "preferred_type": "Movie", "hide_unavailable": True,
        }
        self.assertEqual(storage.save_profile(profile), profile)
        storage.init_db()
        self.assertEqual(storage.get_profile(), profile)

    def test_profile_returns_fresh_data_and_keeps_canonical_fields(self):
        profile = storage.get_profile()
        profile["favorite_genres"].append("Fantasy")
        self.assertEqual(storage.get_profile()["favorite_genres"], [])
        saved = storage.save_profile({"name": "New name", "unknown": "ignored"})
        self.assertNotIn("unknown", saved)
        self.assertEqual(saved["favorite_genres"], [])

    def test_watchlist_is_idempotent_and_orders_newest_first(self):
        storage.set_saved("last-signal", True)
        storage.set_saved("paper-satellites", True)
        storage.set_saved("last-signal", True)
        self.assertEqual(storage.get_watchlist_ids(), ["paper-satellites", "last-signal"])
        storage.set_saved("paper-satellites", False)
        storage.set_saved("paper-satellites", False)
        self.assertEqual(storage.get_watchlist_ids(), ["last-signal"])

    def test_title_ids_are_parameterized(self):
        identifier = "title'); DROP TABLE watchlist; --"
        storage.set_saved(identifier, True)
        storage.set_saved("last-signal", True)
        self.assertEqual(set(storage.get_watchlist_ids()), {identifier, "last-signal"})

    def test_activity_is_ordered_bounded_and_can_be_cleared(self):
        storage.set_saved("last-signal", True)
        for number in range(503):
            storage.record_activity(str(number), "view")
        activity = storage.get_recent_activity(1000)
        self.assertEqual(len(activity), 500)
        self.assertEqual(activity[0]["title_id"], "502")
        self.assertEqual(activity[-1]["title_id"], "3")
        self.assertEqual(set(activity[0]), {"id", "title_id", "action", "created_at"})
        self.assertEqual(storage.get_recent_activity(0), [])
        storage.clear_activity()
        self.assertEqual(storage.get_recent_activity(), [])
        self.assertEqual(storage.get_watchlist_ids(), ["last-signal"])

    def test_activity_rejects_invalid_actions(self):
        with self.assertRaises(ValueError):
            storage.record_activity("last-signal", "invented")
        self.assertEqual(storage.get_recent_activity(), [])

    def test_concurrent_saves_use_independent_connections(self):
        with ThreadPoolExecutor(max_workers=6) as executor:
            list(executor.map(lambda number: storage.set_saved(str(number), True), range(24)))
        self.assertEqual(set(storage.get_watchlist_ids()), {str(number) for number in range(24)})

    def test_database_selection_and_environment_resolution(self):
        storage.set_saved("original", True)
        explicit_path = Path(self.directory.name) / "other.sqlite3"
        storage.init_db(explicit_path)
        self.assertEqual(storage.get_watchlist_ids(), [])
        storage.set_saved("other", True)
        storage.init_db()
        self.assertEqual(storage.get_watchlist_ids(), ["original"])


class CatalogTests(unittest.TestCase):
    def test_fictional_catalog_has_complete_enriched_records(self):
        catalog_path = Path(__file__).resolve().parents[1] / "app" / "catalog.json"
        titles = json.loads(catalog_path.read_text())
        self.assertEqual(len(titles), 12)
        self.assertEqual(len({title["id"] for title in titles}), 12)
        for title in titles:
            with self.subTest(title=title["id"]):
                self.assertTrue(0 <= title["rating"] <= 10)
                self.assertTrue(title["moods"] and title["themes"] and title["cast"])
                self.assertTrue(title["director"])
                self.assertEqual(title["poster"], f"/static/art/{title['id']}.svg")
                if title["type"] == "Movie":
                    self.assertGreater(title["runtime_minutes"], 0)
                    self.assertIsNone(title["seasons"])
                else:
                    self.assertGreater(title["seasons"], 0)
                    self.assertIsNone(title["runtime_minutes"])


if __name__ == "__main__":
    unittest.main()
