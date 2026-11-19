"""The Watchlist API: discovery, one local profile, and grounded catalog answers."""

import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import services, storage
from .retrieval import recommendations, related_titles, retrieve


APP_DIR = Path(__file__).resolve().parent
CATALOG_PATH = APP_DIR / "catalog.json"
STATIC_DIR = APP_DIR / "static"
load_dotenv(APP_DIR.parent / ".env", override=False)


def load_catalog():
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


@asynccontextmanager
async def lifespan(app):
    storage.init_db()
    catalog = load_catalog()
    if len({title["id"] for title in catalog}) != len(catalog):
        raise ValueError("Catalog title IDs must be unique")
    yield


app = FastAPI(title="The Watchlist", version="0.2.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SaveRequest(RequestBody):
    saved: bool


class ProfileRequest(RequestBody):
    name: str = Field(default="Movie lover", min_length=1, max_length=40)
    favorite_genres: list[str] = Field(default_factory=list, max_length=20)
    preferred_type: Literal["", "Movie", "Series"] = ""
    hide_unavailable: bool = False

    @field_validator("name")
    @classmethod
    def trim_name(cls, value):
        if not value.strip():
            raise ValueError("Name cannot be blank")
        return value.strip()


class ActivityRequest(RequestBody):
    title_id: str = Field(min_length=1, max_length=100)
    action: Literal["view", "like", "dislike", "watched"]


class AskRequest(RequestBody):
    query: str = Field(min_length=1, max_length=500)
    genre: str = Field(default="", max_length=64)
    type: Literal["", "Movie", "Series"] = ""
    available: bool | None = None
    engine: Literal["manual", "langchain", "langgraph"] = "manual"
    mode: Literal["hybrid", "literal", "fuzzy", "semantic"] = "hybrid"
    sort: Literal["relevance", "year", "rating"] = "relevance"

    @field_validator("query")
    @classmethod
    def trim_query(cls, value):
        if not value.strip():
            raise ValueError("Query cannot be blank")
        return value.strip()


def find_title(title_id, catalog=None):
    title = next((title for title in (catalog if catalog is not None else load_catalog())
                    if title["id"] == title_id), None)
    if title is None:
        raise HTTPException(404, "Title not found in the fictional catalog")
    return title


def decorate(titles):
    saved = set(storage.get_watchlist_ids())
    return [{**title, "saved": title["id"] in saved} for title in titles]


def genres(catalog):
    return sorted({genre for title in catalog for genre in title["genres"]})


def validate_genre(genre, catalog):
    if genre and genre.casefold() not in {name.casefold() for name in genres(catalog)}:
        raise HTTPException(422, "Unknown catalog genre")


def search_response(q="", *, genre="", kind="", available=None, sort="relevance", mode="hybrid", limit=50):
    start = time.perf_counter()
    catalog = load_catalog()
    validate_genre(genre, catalog)
    vector_scores = None
    warnings = []
    configured = services.service_status()["embeddings"]["configured"]
    if mode == "semantic" and not configured:
        raise HTTPException(503, "Semantic search requires an embedding provider. See docs/integrations.md.")
    if q.strip() and mode in {"hybrid", "semantic"} and configured:
        try:
            vector_scores = services.semantic_scores(q, catalog)
        except services.IntegrationError:
            if mode == "semantic":
                raise HTTPException(503, "The embedding service is unavailable. Check its configuration or use local search.")
            warnings.append("The embedding service is unavailable. Results use local keyword and theme matching.")
    try:
        threshold = float(os.getenv("WATCHLIST_SIMILARITY_THRESHOLD", "0.25"))
        if not 0 <= threshold <= 1:
            raise ValueError
    except ValueError:
        threshold = 0.25
    profile = storage.get_profile()
    # The browser initializes its availability control from the profile, then sends the active filter.
    profile["hide_unavailable"] = False
    response = retrieve(catalog, q, genre=genre, kind=kind, available=available,
                        sort=sort, mode=mode, limit=limit, profile=profile,
                        vector_scores=vector_scores, threshold=threshold)
    response["query"] = q
    response["results"] = decorate(response["results"])
    response["warnings"] = warnings
    response["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 1)
    return response


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "catalog_count": len(load_catalog())}


@app.get("/api/status")
def status():
    return {**services.service_status(), "version": app.version, "catalog_count": len(load_catalog()),
            "profile_mode": "single local demo profile",
            "local_retrieval": "weighted keywords, theme vocabulary, and typo tolerance"}


@app.get("/api/catalog")
def get_catalog():
    catalog = load_catalog()
    return {"count": len(catalog), "results": decorate(catalog), "genres": genres(catalog)}


@app.get("/api/search")
def search_catalog(q: str = Query("", max_length=500), genre: str = Query("", max_length=64),
                    type: Literal["", "Movie", "Series"] = "", available: bool | None = None,
                    sort: Literal["relevance", "year", "rating"] = "relevance",
                    mode: Literal["hybrid", "literal", "fuzzy", "semantic"] = "hybrid",
                    limit: int = Query(50, ge=1, le=50)):
    return search_response(q, genre=genre, kind=type, available=available, sort=sort, mode=mode, limit=limit)


@app.get("/api/profile")
def get_profile():
    return storage.get_profile()


@app.put("/api/profile")
def update_profile(profile: ProfileRequest):
    known = genres(load_catalog())
    if any(genre not in known for genre in profile.favorite_genres):
        raise HTTPException(422, "Choose genres from the catalog")
    values = profile.model_dump()
    values["favorite_genres"] = list(dict.fromkeys(values["favorite_genres"]))
    return storage.save_profile(values)


@app.get("/api/watchlist")
def get_watchlist():
    catalog = {title["id"]: title for title in load_catalog()}
    saved = [catalog[identity] for identity in storage.get_watchlist_ids() if identity in catalog]
    return {"count": len(saved), "results": decorate(saved)}


@app.put("/api/watchlist/{title_id}")
def save_title(title_id: str, body: SaveRequest):
    find_title(title_id)
    storage.set_saved(title_id, body.saved)
    return {"id": title_id, "saved": body.saved, "count": len(storage.get_watchlist_ids())}


@app.post("/api/activity")
def add_activity(activity: ActivityRequest):
    find_title(activity.title_id)
    storage.record_activity(activity.title_id, activity.action)
    return {"ok": True}


@app.get("/api/activity")
def recent_activity():
    return {"results": storage.get_recent_activity()}


@app.delete("/api/activity")
def clear_activity():
    storage.clear_activity()
    return {"ok": True}


@app.get("/api/recommendations")
def get_recommendations():
    picks = recommendations(load_catalog(), storage.get_profile(), storage.get_recent_activity(500),
                            set(storage.get_watchlist_ids()))
    return {"count": len(picks), "results": decorate(picks)}


@app.get("/api/home")
def get_home():
    catalog = load_catalog()
    profile = storage.get_profile()
    visible = [title for title in catalog if title["available"] or not profile.get("hide_unavailable")]
    picks = recommendations(visible, profile, storage.get_recent_activity(500), set(storage.get_watchlist_ids()))
    featured = next((title for title in visible if title["id"] == "last-signal"), visible[0])
    sections = [
        {"id": "for-you", "title": "Picked for your next chapter", "description": "A little inspiration for tonight.", "results": decorate(picks[:6])},
        {"id": "mystery", "title": "Beyond the ordinary", "description": "Strange signals. Hidden worlds. One more episode.", "results": decorate([t for t in visible if set(t["genres"]) & {"Science Fiction", "Mystery", "Fantasy"}])},
        {"id": "series", "title": "Stay a little longer", "description": "Stories worth spending a few evenings with.", "results": decorate([t for t in visible if t["type"] == "Series"])},
        {"id": "heart", "title": "A little heart, a little hope", "description": "For a softer kind of escape.", "results": decorate([t for t in visible if set(t["genres"]) & {"Romance", "Family", "Comedy"}])},
    ]
    return {"featured": decorate([featured])[0], "sections": [s for s in sections if s["results"]], "profile": profile}


@app.get("/api/titles/{title_id}")
def get_title(title_id: str):
    catalog = load_catalog()
    title = find_title(title_id, catalog)
    related = related_titles(title, catalog)
    warnings = []
    if services.service_status()["neo4j"]["configured"]:
        try:
            ids = services.neo4j_related(title_id)
            if ids:
                lookup = {entry["id"]: entry for entry in catalog}
                related = [{**lookup[identity], "match_reason": "Connected through catalog relationships in Neo4j"}
                            for identity in ids if identity in lookup and identity != title_id]
        except services.IntegrationError:
            warnings.append("Graph service unavailable; showing local catalog relationships.")
    connections = []
    relationships = [("director", title.get("director"))] + [("cast", name) for name in title.get("cast", [])] + [("genre", name) for name in title["genres"]]
    if title.get("franchise"):
        relationships.append(("franchise", title["franchise"]))
    for kind, name in relationships:
        if not name:
            continue
        def connected(entry):
            return name in entry.get("cast", []) if kind == "cast" else name in entry["genres"] if kind == "genre" else entry.get(kind) == name
        connections.append({"kind": kind, "name": name, "title_ids": [entry["id"] for entry in catalog if connected(entry)]})
    return {"title": decorate([title])[0], "related": decorate(related), "connections": connections, "warnings": warnings}


@app.post("/api/ask")
def ask_catalog(request: AskRequest):
    retrieval_details = {}

    def retrieve_for_answer(query):
        response = search_response(query, genre=request.genre, kind=request.type,
                                   available=request.available, mode=request.mode,
                                   sort=request.sort, limit=4)
        retrieval_details.update(response)
        return response["results"]

    try:
        response = services.run_rag(request.query, retrieve_for_answer, engine=request.engine)
    except services.IntegrationError as error:
        raise HTTPException(503, str(error))
    response["trace"] = retrieval_details.get("trace", []) + response.get("trace", [])
    response["warnings"] = retrieval_details.get("warnings", []) + response.get("warnings", [])
    response["results"] = decorate(response.get("results", []))
    return response
