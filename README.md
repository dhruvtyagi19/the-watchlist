# The Watchlist

A beginner-friendly learning project for building a movie and TV discovery app. It uses a small fictional catalog and a simple browser interface so we can add search, recommendations, LLMs, and RAG one concept at a time.

This project is inspired by streaming search experiences. It is not affiliated with Netflix and does not stream real content.

## Current version

The first milestone is a local web app that:

- Serves a small catalog from a JSON file.
- Searches by literal text in a title, type, year, genre, or description.
- Shows fictional availability labels.
- Uses a small browser UI and a FastAPI backend.

The search is currently basic text matching. It does not yet understand meaning, correct spelling mistakes, personalize results, or recommend alternatives. Those are later learning milestones.

## How one search works

1. The browser sends the text to the API at /api/search.
2. FastAPI reads the local catalog file.
3. The backend checks whether the entered text appears in each title's searchable fields.
4. The backend returns matching catalog entries as JSON.
5. The browser creates a card for each result.

The browser uses textContent when displaying catalog values so text is inserted as text rather than interpreted as HTML.

## Project structure

    app/
      main.py             FastAPI routes and the first search implementation
      catalog.json        Fictional sample titles
      static/
        index.html        Browser page structure
        styles.css        Browser styling
        app.js            Search requests and result rendering
    docs/
      learning-log.md     Real decisions, issues, causes, fixes, and checks
    requirements.txt      Python packages for the starter app

## Requirements

- Python 3.10 or newer
- Git

No database, LLM account, vector database, or external dataset is needed for this first milestone.

## Run locally

From the project folder:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m uvicorn app.main:app --reload

Open http://127.0.0.1:8000 in a browser.

On Windows PowerShell, activate the virtual environment with:

    .venv\Scripts\Activate.ps1

Then run the same pip and uvicorn commands.

## API routes

### GET /

Serves the browser interface.

### GET /api/catalog

Returns the whole sample catalog:

    {
      "count": 12,
      "results": [ ... ]
    }

### GET /api/search?q=space

Searches the title, type, year, genres, and overview with a case-insensitive substring check. An empty query returns all titles.

The response includes the original query, result count, and matching records:

    {
      "query": "space",
      "count": 2,
      "results": [ ... ]
    }

## Sample data

All twelve titles, plot descriptions, and availability values are invented for this learning project. They are not a statement about real services or licensing availability. The data is stored locally in app/catalog.json and can be edited without an API key.

Each record contains:

- id: a stable local identifier.
- title: the displayed title.
- type: Movie or Series.
- year: the sample release year.
- genres: searchable genre labels.
- overview: a short invented description, searchable as text.
- available: a fictional availability flag shown in the UI.

## Learning roadmap

1. Understand the current browser-to-API request and literal text search.
2. Add and compare title normalization and typo-tolerant matching.
3. Move catalog and profile data into a database when persistence is useful.
4. Create embeddings and add semantic retrieval with Pinecone.
5. Combine lexical and vector results, then improve ranking and alternatives.
6. Add a demo profile and use preferences and recent activity in ranking.
7. Add LLM query interpretation and grounded explanations over retrieved titles.
8. Learn LangChain after the manual retrieval flow is clear.
9. Use LangGraph if search needs meaningful conditional steps.
10. Use LangSmith for traces and evaluation.
11. Explore Neo4j for relationships such as actors, directors, genres, and franchises.

These tools will be introduced only when they help explain a concept or solve a real project need.

## Git workflow

This folder is its own Git repository and is separate from SchoolAI. Check the current state with:

    git status
    git log --oneline

Make a focused commit when a learning milestone works. Keep API keys and local environment files out of Git. The .gitignore excludes virtual environments, secrets, caches, and temporary Understand Anything analysis files.

## Tests and evaluation

No automated tests have been added for this first milestone. We will introduce tests as part of a later learning step and document what each test teaches.

## Documentation policy

- Update this README when the app's behavior, setup, data, or architecture changes.
- Record actual issues and fixes in docs/learning-log.md.
- Explain why each new dependency or service is introduced.
- Keep dataset source and usage conditions beside any future imported data.
- Distinguish implemented features from planned features.
