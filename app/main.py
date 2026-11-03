import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


APP_DIR = Path(__file__).resolve().parent
CATALOG_PATH = APP_DIR / "catalog.json"
STATIC_DIR = APP_DIR / "static"

app = FastAPI(title="The Watchlist")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def load_catalog() -> list[dict]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def searchable_text(title: dict) -> str:
    fields = [
        title["title"],
        title["type"],
        str(title["year"]),
        " ".join(title["genres"]),
        title["overview"],
    ]
    return " ".join(fields).casefold()


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/catalog")
def get_catalog():
    titles = load_catalog()
    return {"count": len(titles), "results": titles}


@app.get("/api/search")
def search_catalog(q: str = ""):
    query = q.strip().casefold()
    titles = load_catalog()

    if not query:
        results = titles
    else:
        results = [
            title for title in titles
            if query in searchable_text(title)
        ]

    return {
        "query": q,
        "count": len(results),
        "results": results,
    }
