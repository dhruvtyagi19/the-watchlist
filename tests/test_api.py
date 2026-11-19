"""User-visible API contracts, with isolated demo data and no cloud requests."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import services
from app.main import app


class APITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = patch.dict(os.environ, {
            "WATCHLIST_DB_PATH": str(Path(self.directory.name) / "watchlist.sqlite3"),
            "OPENAI_API_KEY": "", "WATCHLIST_EMBEDDINGS": "none", "LANGSMITH_TRACING": "false",
            "OPENROUTER_API_KEY": "", "WATCHLIST_LLM_PROVIDER": "openai",
            "PINECONE_API_KEY": "", "NEO4J_URI": "", "NEO4J_PASSWORD": "",
        })
        self.settings.start()
        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.settings.stop()
        self.directory.cleanup()

    def test_home_and_all_posters_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        home = self.client.get("/api/home").json()
        self.assertEqual(home["featured"]["id"], "last-signal")
        self.assertTrue(home["sections"])
        catalog = self.client.get("/api/catalog").json()
        self.assertEqual(catalog["count"], 12)
        for title in catalog["results"]:
            with self.subTest(title=title["id"]):
                asset = self.client.get(title["poster"])
                self.assertEqual(asset.status_code, 200)
                self.assertIn("image/svg+xml", asset.headers["content-type"])

    def test_query_filters_and_validation(self):
        response = self.client.get("/api/search", params={"q": "mystery", "type": "Series", "available": "true"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["results"])
        self.assertTrue(all(title["type"] == "Series" and title["available"] for title in response.json()["results"]))
        for params in [{"q": "x" * 501}, {"mode": "pretend-ai"}, {"limit": 0}, {"genre": "Not a genre"}]:
            self.assertEqual(self.client.get("/api/search", params=params).status_code, 422)

    def test_save_is_idempotent_and_unknown_titles_are_rejected(self):
        for _ in range(2):
            saved = self.client.put("/api/watchlist/last-signal", json={"saved": True})
            self.assertEqual(saved.json()["count"], 1)
        self.assertTrue(self.client.get("/api/watchlist").json()["results"][0]["saved"])
        self.assertTrue(self.client.get("/api/titles/last-signal").json()["title"]["saved"])
        self.assertEqual(self.client.put("/api/watchlist/missing", json={"saved": True}).status_code, 404)
        self.client.put("/api/watchlist/last-signal", json={"saved": False})
        self.assertEqual(self.client.get("/api/watchlist").json()["count"], 0)

    def test_profile_and_feedback_change_recommendations(self):
        response = self.client.put("/api/profile", json={"name": "Reader", "favorite_genres": ["Romance"], "hide_unavailable": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/profile").json()["name"], "Reader")
        picks = self.client.get("/api/recommendations").json()["results"]
        self.assertIn("Romance", picks[0]["genres"])
        self.assertTrue(all(title["available"] for title in picks))
        title_id = picks[0]["id"]
        self.client.post("/api/activity", json={"title_id": title_id, "action": "dislike"})
        self.assertNotIn(title_id, [title["id"] for title in self.client.get("/api/recommendations").json()["results"]])
        self.client.post("/api/activity", json={"title_id": title_id, "action": "like"})
        self.assertIn(title_id, [title["id"] for title in self.client.get("/api/recommendations").json()["results"]])
        self.assertEqual(self.client.put("/api/profile", json={"favorite_genres": ["Made up"]}).status_code, 422)
        self.assertEqual(self.client.put("/api/profile", json={"name": "   "}).status_code, 422)

    def test_related_results_are_real_other_titles(self):
        detail = self.client.get("/api/titles/glass-orchard").json()
        self.assertTrue(detail["connections"])
        ids = {title["id"] for title in self.client.get("/api/catalog").json()["results"]}
        self.assertTrue(all(title["id"] in ids and title["id"] != "glass-orchard" for title in detail["related"]))
        self.assertEqual(self.client.get("/api/titles/unknown").status_code, 404)

    def test_catalog_guide_is_honest_and_cites_retrieved_evidence(self):
        result = self.client.post("/api/ask", json={"query": "space"}).json()
        self.assertEqual(result["generated_by"], "catalog")
        self.assertTrue(result["answer"])
        retrieved = {title["id"] for title in result["results"]}
        self.assertTrue({citation["id"] for citation in result["citations"]}.issubset(retrieved))
        self.assertLessEqual(len(result["results"]), 4)
        empty = self.client.post("/api/ask", json={"query": "zzzzquux"}).json()
        self.assertEqual(empty["results"], [])
        self.assertEqual(empty["citations"], [])
        self.assertEqual(self.client.post("/api/ask", json={"query": "  "}).status_code, 422)

    def test_semantic_search_requires_a_real_provider(self):
        self.assertEqual(self.client.get("/api/search", params={"q": "space", "mode": "semantic"}).status_code, 503)
        state = services.service_status()
        state["embeddings"]["configured"] = True
        with patch.object(services, "service_status", return_value=state), patch.object(services, "semantic_scores", side_effect=services.IntegrationError("offline")):
            result = self.client.get("/api/search", params={"q": "space"}).json()
            self.assertTrue(result["results"])
            self.assertTrue(result["warnings"])
            self.assertNotEqual(result["method"], "semantic")

    def test_guide_uses_the_same_mode_filters_and_order_as_search(self):
        params = {"q": "space", "mode": "literal", "sort": "year", "available": "true", "limit": 4}
        search = self.client.get("/api/search", params=params).json()
        guide = self.client.post("/api/ask", json={"query": "space", "mode": "literal", "sort": "year", "available": True}).json()
        self.assertEqual([title["id"] for title in guide["results"]], [title["id"] for title in search["results"]])

    def test_no_secrets_in_status_and_activity_can_be_cleared(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "never-display-this-key", "WATCHLIST_LLM_PROVIDER": "openrouter", "OPENROUTER_API_KEY": "never-display-this-key"}):
            self.assertNotIn("never-display-this-key", self.client.get("/api/status").text)
        self.client.post("/api/activity", json={"title_id": "last-signal", "action": "view"})
        self.assertTrue(self.client.get("/api/activity").json()["results"])
        self.client.delete("/api/activity")
        self.assertEqual(self.client.get("/api/activity").json()["results"], [])


if __name__ == "__main__":
    unittest.main()
