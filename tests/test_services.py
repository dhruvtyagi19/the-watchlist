"""Evidence boundaries and optional pipeline engines; every external call is mocked."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app import services


TITLES = json.loads((Path(__file__).resolve().parents[1] / "app/catalog.json").read_text())[:2]


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict(os.environ, {
            "OPENAI_API_KEY": "", "WATCHLIST_EMBEDDINGS": "none", "LANGSMITH_TRACING": "false",
            "OPENROUTER_API_KEY": "", "WATCHLIST_LLM_PROVIDER": "openai",
            "PINECONE_API_KEY": "", "PINECONE_INDEX": "", "PINECONE_INDEX_HOST": "",
            "NEO4J_URI": "", "WATCHLIST_DATA_DIR": self.directory.name,
        })
        self.environment.start()
        services._VECTOR_CACHE.clear()

    def tearDown(self):
        services._VECTOR_CACHE.clear()
        self.environment.stop()
        self.directory.cleanup()

    def test_every_installed_engine_produces_grounded_catalog_fallback(self):
        for engine in ("manual", "langchain", "langgraph"):
            if engine != "manual" and not services.service_status()[engine]["installed"]:
                continue
            with self.subTest(engine=engine):
                result = services.run_rag("mystery", lambda query: TITLES, engine=engine)
                self.assertEqual(result["engine"], engine)
                self.assertEqual(result["generated_by"], "catalog")
                self.assertEqual({item["id"] for item in result["citations"]}, {title["id"] for title in TITLES})

    def test_no_evidence_skips_model_even_with_credentials(self):
        for provider in ("openai", "openrouter"):
            with self.subTest(provider=provider), patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": provider, "OPENAI_API_KEY": "mock", "OPENROUTER_API_KEY": "mock"}), patch.object(services, "_llm_answer") as generate:
                result = services.run_rag("unknown", lambda query: [])
            generate.assert_not_called()
            self.assertEqual(result["citations"], [])

    def test_unknown_citations_are_rejected(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.responses.parse.return_value = SimpleNamespace(status="completed", output_parsed=services.GroundedAnswer(answer="Unsupported", cited_ids=["unknown-title"]))
        for provider in ("openai", "openrouter"):
            with self.subTest(provider=provider), patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": provider}), patch.object(services, "_llm_client", return_value=client), self.assertRaises(services.IntegrationError):
                services._llm_answer("mystery", TITLES)

    def test_valid_model_answer_uses_catalog_only_context(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.responses.parse.return_value = SimpleNamespace(status="completed", output_parsed=services.GroundedAnswer(answer="A grounded explanation.", cited_ids=[TITLES[0]["id"]]))
        contaminated = [{**TITLES[0], "saved": True, "profile_name": "PRIVATE"}]
        with patch.dict(os.environ, {"OPENAI_API_KEY": "mock"}), patch.object(services, "_openai_client", return_value=client):
            result = services.run_rag("mystery", lambda query: contaminated)
        self.assertEqual(result["generated_by"], "openai")
        payload = client.responses.parse.call_args.kwargs
        self.assertFalse(payload["store"])
        self.assertNotIn("PRIVATE", payload["input"][1]["content"])
        self.assertNotIn('"saved"', payload["input"][1]["content"])
        self.assertEqual(result["citations"], [{"id": TITLES[0]["id"], "title": TITLES[0]["title"]}])

    def test_provider_errors_fall_back_without_disclosing_exception(self):
        for provider in ("openai", "openrouter"):
            with self.subTest(provider=provider), patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": provider, "OPENAI_API_KEY": "mock", "OPENROUTER_API_KEY": "mock"}), patch.object(services, "_llm_answer", side_effect=RuntimeError("sensitive-detail")):
                result = services.run_rag("mystery", lambda query: TITLES)
            self.assertEqual(result["generated_by"], "catalog")
            self.assertTrue(result["warnings"])
            self.assertNotIn("sensitive-detail", str(result))

    def test_openrouter_configuration_does_not_enable_openai_embeddings(self):
        with patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": "openrouter", "OPENROUTER_API_KEY": "private-router-key", "OPENROUTER_MODEL": "openrouter/free", "WATCHLIST_EMBEDDINGS": "openai"}), patch.object(services, "_installed", return_value=True):
            status = services.service_status()
        self.assertTrue(status["llm"]["configured"])
        self.assertEqual(status["llm"]["provider"], "openrouter")
        self.assertEqual(status["llm"]["model"], "openrouter/free")
        self.assertFalse(status["embeddings"]["configured"])
        self.assertNotIn("private-router-key", str(status))

    def test_openrouter_uses_its_own_key_and_parses_structured_evidence(self):
        if not services._installed("openai"):
            self.skipTest("OpenAI-compatible SDK is optional")
        import httpx
        from openai import OpenAI

        requests = []

        def respond(request):
            requests.append(request)
            return httpx.Response(200, json={
                "id": "resp_mock", "object": "response", "created_at": 1,
                "status": "completed", "model": "mock/free-model",
                "output": [{"id": "msg_mock", "type": "message", "role": "assistant", "status": "completed",
                            "content": [{"type": "output_text", "annotations": [], "text": json.dumps({"answer": "A grounded explanation.", "cited_ids": [TITLES[0]["id"]]})}]}],
            })

        def client(**options):
            return OpenAI(**options, http_client=httpx.Client(transport=httpx.MockTransport(respond)))

        with patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": "openrouter", "OPENROUTER_API_KEY": "mock-router-key", "OPENAI_API_KEY": "different-openai-key", "OPENROUTER_MODEL": "openrouter/free"}), patch("openai.OpenAI", side_effect=client):
            result = services.run_rag("mystery", lambda query: [{**TITLES[0], "profile_name": "PRIVATE", "saved": True}])
        self.assertEqual(result["generated_by"], "openrouter")
        self.assertEqual(result["citations"], [{"id": TITLES[0]["id"], "title": TITLES[0]["title"]}])
        self.assertEqual(len(requests), 1)
        self.assertEqual(str(requests[0].url), "https://openrouter.ai/api/v1/responses")
        self.assertEqual(requests[0].headers["authorization"], "Bearer mock-router-key")
        payload = json.loads(requests[0].content)
        self.assertEqual(payload["model"], "openrouter/free")
        self.assertFalse(payload["store"])
        self.assertTrue(payload["provider"]["require_parameters"])
        self.assertEqual(payload["text"]["format"]["type"], "json_schema")
        self.assertNotIn("PRIVATE", payload["input"][1]["content"])
        self.assertNotIn('"saved"', payload["input"][1]["content"])

    def test_openrouter_without_its_key_does_not_use_the_openai_key(self):
        with patch.dict(os.environ, {"WATCHLIST_LLM_PROVIDER": "openrouter", "OPENAI_API_KEY": "mock-openai-key"}), patch.object(services, "_llm_answer") as generate:
            result = services.run_rag("mystery", lambda query: TITLES)
        generate.assert_not_called()
        self.assertEqual(result["generated_by"], "catalog")

    def test_framework_cannot_be_silently_substituted(self):
        with patch.object(services, "_installed", return_value=False):
            status = services.service_status()
            self.assertFalse(status["langgraph"]["installed"])
        with self.assertRaises(services.IntegrationError):
            services.run_rag("space", lambda query: TITLES, engine="invented")
        import builtins
        actual_import = builtins.__import__
        for engine, module in [("langchain", "langchain_core.runnables"), ("langgraph", "langgraph.graph")]:
            def unavailable(name, *args, **kwargs):
                if name == module:
                    raise ImportError("Optional dependency absent")
                return actual_import(name, *args, **kwargs)
            with self.subTest(engine=engine), patch("builtins.__import__", side_effect=unavailable), self.assertRaises(services.IntegrationError):
                services.run_rag("space", lambda query: TITLES, engine=engine)

    def test_pinecone_sync_upserts_namespaced_catalog_evidence(self):
        index = MagicMock()
        context = MagicMock()
        context.__enter__.return_value = index
        vectors = {title["id"]: [1.0, 0.5] for title in TITLES}
        with patch.dict(os.environ, {"PINECONE_API_KEY": "mock", "PINECONE_INDEX": "test", "PINECONE_NAMESPACE": "isolated-demo"}), patch.object(services, "_installed", return_value=True), patch.object(services, "_catalog_vectors", return_value=vectors), patch.object(services, "_pinecone_index", return_value=context):
            result = services.sync_pinecone(TITLES)
        request = index.upsert.call_args.kwargs
        self.assertEqual(request["namespace"], "isolated-demo")
        self.assertEqual({record["id"] for record in request["vectors"]}, {title["id"] for title in TITLES})
        self.assertTrue(all(record["metadata"]["record_hash"] for record in request["vectors"]))
        self.assertEqual(result["upserted"], len(TITLES))

    def test_pinecone_retrieval_rejects_unknown_or_stale_catalog_evidence(self):
        index = MagicMock()
        context = MagicMock()
        context.__enter__.return_value = index
        index.query.return_value = SimpleNamespace(matches=[
            SimpleNamespace(id=TITLES[0]["id"], score=0.9, metadata={"record_hash": services._record_hash(TITLES[0])}),
            SimpleNamespace(id=TITLES[1]["id"], score=0.95, metadata={"record_hash": "stale"}),
            SimpleNamespace(id="external-title", score=1.0, metadata={"record_hash": "unknown"}),
        ])
        with patch.dict(os.environ, {"WATCHLIST_EMBEDDINGS": "pinecone", "PINECONE_API_KEY": "mock", "PINECONE_INDEX": "test"}), patch.object(services, "_installed", return_value=True), patch.object(services, "_embed", return_value=[[1.0, 0.5]]), patch.object(services, "_pinecone_index", return_value=context):
            result = services.semantic_scores("space", TITLES)
        self.assertEqual(result, {TITLES[0]["id"]: 0.9})

    def test_neo4j_sync_keeps_record_values_in_parameters_and_scopes_namespace(self):
        if not services.service_status()["neo4j"]["installed"]:
            self.skipTest("Neo4j SDK is optional")
        driver = MagicMock()
        driver.__enter__.return_value = driver
        driver.execute_query.return_value = SimpleNamespace(summary=SimpleNamespace(counters=SimpleNamespace(relationships_created=3)))
        unusual = [{**TITLES[0], "title": "Value '; MATCH (n) DETACH DELETE n //"}]
        with patch.dict(os.environ, {"WATCHLIST_GRAPH_NAMESPACE": "isolated-demo"}), patch.object(services, "_neo4j_driver", return_value=driver):
            result = services.sync_neo4j(unusual)
        request = driver.execute_query.call_args
        self.assertEqual(request.kwargs["project"], "isolated-demo")
        self.assertEqual(request.kwargs["titles"][0]["title"], unusual[0]["title"])
        self.assertNotIn(unusual[0]["title"], str(request.args[0]))
        self.assertEqual(result["upserted"], 1)

    def test_embedding_cache_reuses_catalog_vectors_and_invalidates_on_content_change(self):
        def embed(texts):
            return [[1.0, 0.5] for _ in texts]
        with patch.dict(os.environ, {"WATCHLIST_EMBEDDINGS": "openai"}), patch.object(services, "_embed", side_effect=embed) as model:
            self.assertEqual(set(services.semantic_scores("space", TITLES)), {title["id"] for title in TITLES})
            services.semantic_scores("mystery", TITLES)
            self.assertEqual(model.call_count, 3)
            services._VECTOR_CACHE.clear()
            services.semantic_scores("sea", TITLES)
            self.assertEqual(model.call_count, 4)
            changed = [{**title, "overview": title["overview"] + " Changed."} for title in TITLES]
            services.semantic_scores("changed", changed)
            self.assertEqual(model.call_count, 6)

    def test_unconfigured_pinecone_fails_before_paid_embedding(self):
        with patch.dict(os.environ, {"WATCHLIST_EMBEDDINGS": "pinecone"}), patch.object(services, "_embed") as model:
            with self.assertRaises(services.IntegrationError):
                services.semantic_scores("space", TITLES)
        model.assert_not_called()

    def test_inconsistent_vector_dimensions_are_rejected(self):
        with self.assertRaises(services.IntegrationError):
            services._cosine([1.0, 0.0], [1.0])


if __name__ == "__main__":
    unittest.main()
