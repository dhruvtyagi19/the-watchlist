# Next learning session: trace the app backward

Start the app on port 8000 with `python -m uvicorn app.main:app --reload`. The Understand Anything dashboard on port 5173 is a separate tool.

The saved `.ua/` graph predates this larger build. Refresh it with Understand Anything before relying on it to map the new modules.

## 1. Start with what you can see

Browse a collection, open a title, save it, then visit My list and reload. Choose favorite genres in your profile and compare the For you page.

Trace the save action backward: `app/static/app.js` → the watchlist route in `app/main.py` → SQLite in `app/storage.py`. Catalog records stay in `app/catalog.json`; the database stores saved IDs and preferences.

## 2. Follow a search

Try `space`, `spcae`, and `a quiet love story among the stars`. Inspect match reasons and Behind the search. Compare Literal text, Typo tolerant, and Combined search.

Trace `performSearch` to `search_response`, then `retrieve` in `app/retrieval.py`. Local theme expansion uses an explicit vocabulary, rather than embedding inference. The cases in `evals/search-cases.json` record expected behavior.

## 3. Follow one RAG request

Click Explain these picks. Without an API key, the Catalog guide quotes original descriptions. Compare Manual, LangChain, and LangGraph in the workflow selector.

Trace `explainPicks` → `POST /api/ask` → `run_rag` in `app/services.py`. Follow retrieval, evidence selection, generation, and citation validation. Inspect LangGraph's no-match branch when retrieval returns nothing.

## 4. Activate one real service at a time

Read `docs/integrations.md` and `.env.example`. Add credentials locally, restart the server, and make one deliberate request. First verify a generated answer and its sources; next compare real embeddings with local retrieval. Pinecone, LangSmith, and Neo4j can follow after their roles are clear.

The adapters are present; a configured flag does not prove live access works. Compare actual results rather than treating SDK installation as evidence of quality.

## 5. Record what you learned

Run `python -m unittest discover -s tests -v` and `python -m scripts.evaluate`. Read one meaningful test, such as latest feedback, persistence, or an unknown citation. Update `docs/learning-log.md` with real observations and the next experiment.
