# The Watchlist

A Netflix-inspired movie and TV discovery app for learning search, RAG, LLMs, and connected data systems. Browse an original fictional collection, find stories by title or mood, save a watchlist, and follow how each recommendation was made.

All 12 titles, descriptions, artwork, people, scores, and availability labels are fictional. This local discovery demo does not stream content and is not affiliated with Netflix.

## Run the app

Python 3.10 or newer is required. This machine uses Python 3.13; its default `python3` is older, so use the explicit version when creating an environment.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Stop the app with Ctrl+C in its server terminal.

The Understand Anything dashboard uses **port 5173** independently. The Watchlist uses one FastAPI server on port 8000 for both the page and API.

## What works locally

- Cinematic discovery page with original SVG posters, a featured story, and curated collections.
- Search titles, genres, cast, descriptions, moods, and themes.
- Literal, one-typo, and combined keyword/theme retrieval, with visible match reasons.
- Filter by movie/series, genre, and fictional availability; sort by relevance, year, or demo score.
- Title details, people and franchise connections, and related stories.
- Saved watchlist and a local profile with favorite genres and preferences.
- Recommendations based on genres, saved titles, likes, and watched activity. A later like can reverse a dislike; watched titles are excluded from recommendations.
- Catalog guide quoting retrieved descriptions when an LLM is not configured.
- “Behind the search” view showing retrieval steps, workflow selection, and evidence.

SQLite stores one shared local demo profile, saved IDs, and up to 500 activity events in `.data/watchlist.sqlite3`. The catalog remains the source of truth. This version has no authentication or isolated accounts and is intended for local use.

## Optional integrations

These adapters are implemented and need service credentials for live use. Installed/configured status does not prove a successful remote connection.

| Integration | Role |
| --- | --- |
| OpenAI | Grounded Responses API answers and real text embeddings |
| OpenRouter | Grounded Responses API answers through an OpenAI-compatible endpoint |
| Pinecone | Retrieval from a dedicated namespace in an existing vector index |
| LangChain | Composes the retrieval and answer stages as a chain |
| LangGraph | Routes through retrieval and generation or the no-match branch |
| LangSmith | Opt-in traces for the pipeline and its stages |
| Neo4j | Traverses fictional title, person, genre, and franchise relationships |

```sh
python -m pip install -r requirements-integrations.txt
python -m scripts.integrations status
```

Use [.env.example](.env.example) to create a local `.env` with only the settings you need. Restart Uvicorn after changing it. For OpenRouter, set `WATCHLIST_LLM_PROVIDER=openrouter` and `OPENROUTER_API_KEY`; `OPENROUTER_MODEL` defaults to `openrouter/free`. Direct OpenAI answers use `WATCHLIST_LLM_PROVIDER=openai` (the default) and `OPENAI_API_KEY`. Embedding retrieval is separate: set `WATCHLIST_EMBEDDINGS=openai` with an OpenAI key to enable it. Pinecone and Neo4j uploads use explicit CLI commands; starting the app does not sync cloud data.

See [docs/integrations.md](docs/integrations.md) for configuration, sync commands, costs, limitations, and official references.

## Search and RAG behavior

Default local search uses weighted keywords and a small explicit theme vocabulary. For example, “cosmos” can expand to space-related catalog terms. This is local text retrieval, not model embedding inference.

`literal` mode uses a case-insensitive substring check. `fuzzy` tries literal matches first, then allows one insertion, deletion, replacement, or neighboring-letter swap for one-word queries of at least four characters. Search includes discovery metadata.

`hybrid` combines local ranking with real vector scores when embeddings are enabled. `semantic` requires the configured embedding provider and returns a setup error when unavailable. `WATCHLIST_SIMILARITY_THRESHOLD` controls a relevance cutoff, not a probability.

“Explain these picks” uses the current mode and filters, selects at most four records, and builds an answer from that evidence. With a configured OpenAI or OpenRouter provider, the model returns structured text and cited IDs. The app rejects citations outside the retrieved records. Without a model or after a model failure, it shows original catalog descriptions as a Catalog guide. Empty results make no model request.

Manual, LangChain, and LangGraph engines use the same evidence rules. Choosing an uninstalled engine returns a setup error. Citation checks do not prove every generated claim is grounded.

## Project structure

```text
app/
  main.py             HTTP routes and request validation
  retrieval.py        Ranking, typo helpers, recommendations, related titles
  services.py         RAG engines, embeddings, and optional service adapters
  storage.py          SQLite profile, watchlist, and activity
  catalog.json        Twelve enriched fictional title records
  static/             Browser UI and SVG artwork
scripts/
  evaluate.py         Offline search evaluation
  integrations.py     Status and explicit Pinecone/Neo4j sync
evals/
  search-cases.json    Queries and expected retrieval behavior
tests/                API, retrieval, storage, and mocked service checks
docs/
  integrations.md     Service setup and limitations
  learning-log.md     Actual decisions, issues, and verification
  tomorrow.md         Suggested reverse traversal for the next session
plan.md               Learning roadmap and implementation progress
.ua/                  Understand Anything analysis data
```

## API

Interactive reference: **http://127.0.0.1:8000/docs**.

| Route | Behavior |
| --- | --- |
| `GET /api/health` | Local readiness and catalog count |
| `GET /api/status` | Configuration and installed SDKs; never returns keys |
| `GET /api/catalog` | Full catalog and genres |
| `GET /api/home` | Featured title, collections, profile |
| `GET /api/search` | Query, filters, mode, sort, limit, retrieval trace |
| `GET /api/titles/{id}` | Details, connections, related titles |
| `GET /api/watchlist` | Saved titles |
| `PUT /api/watchlist/{id}` | Save/remove with `{"saved": true}` |
| `GET /api/profile`, `PUT /api/profile` | Read/update preferences |
| `POST /api/activity` | Record view, like, dislike, or watched |
| `GET /api/activity`, `DELETE /api/activity` | Read/clear recent activity |
| `GET /api/recommendations` | Preference-ranked titles |
| `POST /api/ask` | Grounded answer, retrieved evidence, citations, trace |

Search accepts `q`, `genre`, `type`, `available`, `sort`, `mode`, and `limit`. Guide requests accept `query` and the relevant filters plus `engine` (`manual`, `langchain`, or `langgraph`). Inputs and catalog IDs are validated.

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m scripts.evaluate
node --check app/static/app.js
```

The evaluation covers local keyword/theme retrieval using a small curated query set. Its scores are regression signals for this fictional catalog, not a benchmark of semantic or LLM quality. Automated service calls are mocked; live checks need credentials.

For the optional browser check, install `requirements-browser.txt` and run `python -m scripts.check_browser`. It uses installed Google Chrome (or `WATCHLIST_CHROME_PATH`), starts a temporary isolated server/database, and stops that server after testing. It checks desktop/mobile layouts and saves screenshots in ignored `.data/browser-check/`. The regular app on port 8000 is unaffected.

## Learning and Git

Follow [plan.md](plan.md) for the roadmap and [docs/tomorrow.md](docs/tomorrow.md) to trace the app backward. Record real decisions and observations in [docs/learning-log.md](docs/learning-log.md).

This repository is separate from the preserved SchoolAI project. Keep credentials and runtime data out of Git. Ignore rules exclude environments, local secrets, SQLite data, and temporary analysis files. Saved Understand Anything data remains under `.ua/`.

Update this README when behavior or setup changes. Distinguish implemented features from services awaiting credentials, and keep provenance and usage conditions beside future imported data.
