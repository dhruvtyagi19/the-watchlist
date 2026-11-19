import copy
import json
import math
import unittest
from pathlib import Path

from app.retrieval import has_typo_match, is_one_typo_away, recommendations, related_titles, retrieve


CATALOG = json.loads((Path(__file__).resolve().parents[1] / "app" / "catalog.json").read_text())


def ids(result):
    return [title["id"] for title in result["results"]]


class TypoTests(unittest.TestCase):
    def test_one_allowed_edit_or_identical_word_is_accepted(self):
        for query, candidate in [
            ("space", "space"), ("spase", "space"), ("spcae", "space"),
            ("spce", "space"), ("spacce", "space"), ("space", "spce"),
        ]:
            with self.subTest(query=query, candidate=candidate):
                self.assertTrue(is_one_typo_away(query, candidate))

    def test_two_changes_or_non_neighboring_swap_are_rejected(self):
        for query, candidate in [
            ("spxye", "space"), ("cbade", "abcde"),
            ("abc", "xbcd"), ("space", "sce"),
        ]:
            with self.subTest(query=query, candidate=candidate):
                self.assertFalse(is_one_typo_away(query, candidate))


class RetrievalTests(unittest.TestCase):
    def test_literal_title_query_is_precise(self):
        self.assertEqual(ids(retrieve(CATALOG, "  PAPER SATELLITES  ", mode="literal")), ["paper-satellites"])

    def test_fuzzy_query_recovers_missing_and_swapped_letters(self):
        self.assertIn("paper-satellites", ids(retrieve(CATALOG, "spcae", mode="fuzzy")))
        self.assertEqual(ids(retrieve(CATALOG, "restarant", mode="fuzzy")), ["table-for-tomorrow"])

    def test_short_query_does_not_use_fuzzy_fallback(self):
        title = {**CATALOG[0], "id": "map", "title": "Map", "overview": "", "genres": [],
                 "moods": [], "themes": [], "cast": [], "director": "", "franchise": None}
        self.assertTrue(has_typo_match(title, "mqp"))
        self.assertEqual(ids(retrieve([title], "mqp", mode="fuzzy")), [])

    def test_theme_query_ranks_quiet_space_romance_first(self):
        result = retrieve(CATALOG, "a quiet love story among the stars")
        self.assertEqual(ids(result)[0], "paper-satellites")
        self.assertEqual(result["method"], "hybrid-local")

    def test_combined_filters_apply_before_matching(self):
        result = retrieve(CATALOG, "space", genre="Science Fiction", kind="Movie", available=True)
        self.assertEqual(set(ids(result)), {"last-signal", "paper-satellites"})
        self.assertNotIn("red-weather", ids(result))

    def test_unrecognized_query_returns_no_results(self):
        self.assertEqual(ids(retrieve(CATALOG, "zxqvkrakenflorb")), [])

    def test_exclusion_only_query_browses_remaining_titles(self):
        result = retrieve(CATALOG, "no romance")
        self.assertTrue(result["results"])
        self.assertTrue(all("Romance" not in title["genres"] for title in result["results"]))

    def test_negated_genre_is_excluded_from_positive_query(self):
        result = retrieve(CATALOG, "mystery without thriller")
        self.assertIn("last-signal", ids(result))
        self.assertIn("harbor-of-echoes", ids(result))
        self.assertTrue(all("Thriller" not in title["genres"] for title in result["results"]))

    def test_semantic_mode_uses_only_finite_supplied_scores_at_threshold(self):
        result = retrieve(CATALOG, "mystery", mode="semantic", threshold=0.5, vector_scores={
            "paper-satellites": 0.9, "harbor-of-echoes": 0.5, "northbound": 0.4999,
            "last-signal": math.nan, "red-weather": math.inf, "unknown-id": 1.0,
        })
        self.assertEqual(ids(result), ["paper-satellites", "harbor-of-echoes"])
        self.assertEqual(result["method"], "semantic")

    def test_semantic_mode_does_not_substitute_lexical_matches(self):
        self.assertEqual(ids(retrieve(CATALOG, "space", mode="semantic")), [])

    def test_retrieval_does_not_mutate_catalog_profile_or_scores(self):
        titles = copy.deepcopy(CATALOG)
        profile = {"favorite_genres": ["Romance"], "preferred_type": "Movie"}
        scores = {"paper-satellites": 0.8}
        before = copy.deepcopy((titles, profile, scores))
        retrieve(titles, "space", profile=profile, vector_scores=scores)
        self.assertEqual((titles, profile, scores), before)

    def test_sort_and_result_limit_are_honored(self):
        by_year = retrieve(CATALOG, sort="year", limit=2)
        self.assertEqual(ids(by_year), ["red-weather", "borrowed-summer"])
        self.assertEqual(by_year["count"], 2)
        self.assertEqual(by_year["total"], 12)
        self.assertEqual(ids(retrieve(CATALOG, sort="rating", limit=1)), ["paper-satellites"])


class RecommendationTests(unittest.TestCase):
    def test_watched_titles_inform_preferences_but_are_not_recommended_again(self):
        activity = [{"id": 1, "title_id": "last-signal", "action": "watched"}]
        result = recommendations(CATALOG, {}, activity, [])
        self.assertNotIn("last-signal", [title["id"] for title in result])
        self.assertTrue(any("Mystery" in title["genres"] for title in result[:3]))

    def test_latest_like_overrides_older_dislike(self):
        activity = [
            {"id": 2, "title_id": "last-signal", "action": "like"},
            {"id": 1, "title_id": "last-signal", "action": "dislike"},
        ]
        result = recommendations(CATALOG, {}, activity, [])
        self.assertIn("last-signal", [title["id"] for title in result])

    def test_latest_dislike_excludes_previously_liked_title(self):
        activity = [
            {"id": 2, "title_id": "last-signal", "action": "dislike"},
            {"id": 1, "title_id": "last-signal", "action": "like"},
        ]
        result = recommendations(CATALOG, {}, activity, [])
        self.assertNotIn("last-signal", [title["id"] for title in result])

    def test_profile_filters_unavailable_recommendations(self):
        result = recommendations(CATALOG, {"hide_unavailable": True}, [], [])
        self.assertTrue(all(title["available"] for title in result))

    def test_related_titles_exclude_self_and_use_real_connections(self):
        result = related_titles(CATALOG[0], CATALOG)
        self.assertNotIn("last-signal", [title["id"] for title in result])
        self.assertIn("silent-current", [title["id"] for title in result])


if __name__ == "__main__":
    unittest.main()
