"""Catalog retrieval: literal/fuzzy search, weighted keywords, and optional vectors."""

import math
import re
from collections import Counter


STOP_WORDS = set("a an the and or of to for in on with about from me i want something find recommend please watch like story stories set that is it some looking feel feels today tonight show shows movie movies film films series tv very more give would could can do see any".split())
THEME_GROUPS = [
    "space cosmos cosmic astronomy astronomer satellite satellites planet interstellar stars astronaut",
    "mystery mysterious secrets secret detective investigation investigate clues disappearance signal signals",
    "romance romantic love relationship relationships couple lovers",
    "family siblings grandmother parents child children home reunion",
    "food restaurant cooking diner chef kitchen",
    "comedy funny humor humorous laugh lighthearted",
    "thriller tense suspense suspenseful danger crime",
    "adventure journey quest exploration exploring rescue",
    "fantasy magical magic enchanted memories",
    "quiet gentle calm cozy comforting warm heartfelt hopeful",
    "ocean marine sea coastal harbor vessel underwater",
    "music musician musical song songs",
    "future tomorrow prediction predicts prophetic",
]


def tokens(text):
    return re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE)


def searchable_text(title):
    fields = [title["title"], title["type"], str(title["year"]),
              " ".join(title["genres"]), title["overview"]]
    return " ".join(fields).casefold()


def document_text(title):
    extra = [" ".join(title.get(field, [])) for field in ("moods", "themes", "cast")]
    return " ".join([searchable_text(title), *extra, title.get("director", ""), title.get("franchise") or ""])


def is_one_typo_away(query, candidate):
    if abs(len(query) - len(candidate)) > 1:
        return False
    if len(query) == len(candidate):
        mismatches = [i for i, (a, b) in enumerate(zip(query, candidate)) if a != b]
        if len(mismatches) <= 1:
            return True
        if len(mismatches) == 2:
            first, second = mismatches
            return (second == first + 1 and query[first] == candidate[second]
                    and query[second] == candidate[first])
        return False
    shorter, longer = (query, candidate) if len(query) < len(candidate) else (candidate, query)
    short_index = long_index = 0
    skipped = False
    while short_index < len(shorter) and long_index < len(longer):
        if shorter[short_index] == longer[long_index]:
            short_index += 1
            long_index += 1
        elif skipped:
            return False
        else:
            skipped = True
            long_index += 1
    return True


def has_typo_match(title, query):
    return any(is_one_typo_away(query, word) for word in tokens(document_text(title)))


def _weighted_tokens(title):
    text = " ".join([title["title"]] * 3 + [" ".join(title["genres"])] * 2
                    + [" ".join(title.get("themes", []))] * 2 + [document_text(title)])
    return Counter(word for word in tokens(text) if word not in STOP_WORDS)


def _cosine(first, second):
    norm = math.sqrt(sum(x*x for x in first.values()) * sum(x*x for x in second.values()))
    return sum(value * second.get(word, 0) for word, value in first.items()) / norm if norm else 0.0


def retrieve(titles, query="", *, genre="", kind="", available=None, sort="relevance",
             mode="hybrid", limit=50, profile=None, vector_scores=None, threshold=0.25):
    query = query.strip().casefold()
    profile = profile or {}
    all_genres = {g.casefold(): g for title in titles for g in title["genres"]}
    excluded = set()
    cleaned = query
    for name in all_genres:
        pattern = rf"\b(?:no|not|without)\s+(?:any\s+)?{re.escape(name)}\b"
        if re.search(pattern, cleaned):
            excluded.add(name)
            cleaned = re.sub(pattern, " ", cleaned)
    if not kind:
        movies = bool(re.search(r"\b(?:movies?|films?)\b", cleaned))
        series = bool(re.search(r"\b(?:series|tv|shows?)\b", cleaned))
        if movies != series:
            kind = "Movie" if movies else "Series"
    if available is None and re.search(r"\bavailable\b", cleaned):
        available = True
    if available is None and profile.get("hide_unavailable"):
        available = True
    candidates = [title for title in titles
                  if (not genre or genre.casefold() in {g.casefold() for g in title["genres"]})
                  and (not kind or title["type"] == kind)
                  and (available is None or title["available"] == available)
                  and not excluded.intersection(g.casefold() for g in title["genres"])]
    query_terms = [word for word in tokens(cleaned) if word not in STOP_WORDS and word not in {"no", "not", "without", "available"}]
    literal = {title["id"] for title in candidates if query and query in document_text(title)}
    fuzzy_eligible = len(query) >= 4 and len(tokens(query)) == 1 and len(query.split()) == 1
    fuzzy = {title["id"] for title in candidates if not literal and fuzzy_eligible and has_typo_match(title, query)}
    documents = {title["id"]: _weighted_tokens(title) for title in titles}
    frequencies = Counter(word for doc in documents.values() for word in doc)
    idf = {word: math.log((len(titles) + 1) / (count + 1)) + 1 for word, count in frequencies.items()}
    query_weights = {word: 1.0 for word in query_terms}
    for group in THEME_GROUPS:
        members = set(group.split())
        if members.intersection(query_terms):
            for word in members:
                query_weights.setdefault(word, 0.25)
    query_vector = {word: weight * idf.get(word, 1) for word, weight in query_weights.items()}
    matches = []
    for title in candidates:
        identity = title["id"]
        doc = documents[identity]
        direct = sorted(set(query_terms).intersection(doc))
        expanded = sorted((set(query_weights) - set(query_terms)).intersection(doc))
        sparse = _cosine(query_vector, {word: (1 + math.log(count)) * idf[word] for word, count in doc.items()})
        vector = (vector_scores or {}).get(identity, -1)
        vector_match = math.isfinite(vector) and vector >= threshold
        browse = not query or not query_terms
        if mode == "literal":
            keep = not query or identity in literal
        elif mode == "fuzzy":
            keep = not query or identity in literal or identity in fuzzy
        elif mode == "semantic":
            keep = not query or vector_match
        else:
            keep = browse or identity in literal or identity in fuzzy or bool(direct or expanded) or vector_match
        if not keep:
            continue
        score = sparse + (1.0 if identity in literal else 0) + (0.3 if identity in fuzzy else 0)
        if query and query in title["title"].casefold():
            score += 1
        if vector_match and mode in {"hybrid", "semantic"}:
            score = vector if mode == "semantic" else score + vector * 0.7
        favorites = set(profile.get("favorite_genres", []))
        score += 0.025 * len(favorites.intersection(title["genres"]))
        if profile.get("preferred_type") == title["type"]:
            score += 0.015
        if mode == "semantic" and query:
            reason = "Similar meaning based on catalog embeddings"
        elif identity in literal:
            reason = f'Contains “{query}” in its catalog details'
        elif identity in fuzzy:
            corrected = next(word for word in tokens(document_text(title)) if is_one_typo_away(query, word))
            reason = f'Similar spelling to “{corrected}”'
        elif direct:
            reason = "Matches " + ", ".join(direct[:3])
        elif expanded:
            reason = "Related catalog themes: " + ", ".join(expanded[:3])
        elif vector_match:
            reason = "Similar meaning based on catalog embeddings"
        else:
            reason = "From the fictional catalog"
        matches.append({**title, "score": round(score, 5), "match_reason": reason})
    if sort == "year":
        matches.sort(key=lambda title: (title["year"], title.get("rating", 0)), reverse=True)
    elif sort == "rating":
        matches.sort(key=lambda title: (title.get("rating", 0), title["year"]), reverse=True)
    elif query:
        matches.sort(key=lambda title: (title["score"], title.get("rating", 0)), reverse=True)
    method = "browse" if not query else "semantic" if mode == "semantic" else "hybrid-vector" if vector_scores else "literal" if literal and mode in {"literal", "fuzzy"} else "fuzzy" if fuzzy and not literal else "hybrid-local" if mode == "hybrid" else mode
    return {
        "query": query, "count": len(matches[:limit]), "total": len(matches), "results": matches[:limit],
        "method": method,
        "trace": [
            {"stage": "query", "status": "complete", "detail": f"Normalized query; {len(query_terms)} search terms."},
            {"stage": "retrieval", "status": "complete", "detail": f"Searched {len(candidates)} eligible titles using {method}."},
            {"stage": "ranking", "status": "complete", "detail": f"Returned {len(matches[:limit])} titles. Local ranking uses weighted keywords and explicit theme vocabulary; vector similarity is used only when configured."},
        ],
        "warnings": [],
    }


def recommendations(titles, profile, activity, saved_ids, limit=12):
    sentiment = {}
    watched = {event["title_id"] for event in activity if event["action"] == "watched"}
    for event in activity:
        if event["action"] in {"like", "dislike"}:
            sentiment.setdefault(event["title_id"], event["action"])
    liked = {identity for identity, action in sentiment.items() if action == "like"} | watched
    disliked = {identity for identity, action in sentiment.items() if action == "dislike"}
    affinity = Counter(profile.get("favorite_genres", []))
    for title in titles:
        if title["id"] in liked or title["id"] in saved_ids:
            affinity.update(title["genres"])
    results = []
    for title in titles:
        if title["id"] in disliked or title["id"] in watched or (profile.get("hide_unavailable") and not title["available"]):
            continue
        genres = [genre for genre in title["genres"] if affinity[genre]]
        score = sum(affinity[genre] for genre in title["genres"]) + title.get("rating", 7) / 10
        if profile.get("preferred_type") == title["type"]:
            score += 0.5
        if title["id"] in saved_ids:
            score -= 0.2
        reason = "Because you enjoy " + " and ".join(genres) if genres else "A highly rated pick from our fictional catalog"
        results.append({**title, "score": round(score, 3), "match_reason": reason})
    return sorted(results, key=lambda title: title["score"], reverse=True)[:limit]


def related_titles(title, titles, limit=6):
    results = []
    for other in titles:
        if other["id"] == title["id"]:
            continue
        shared_genres = set(title["genres"]).intersection(other["genres"])
        shared_cast = set(title.get("cast", [])).intersection(other.get("cast", []))
        shared_themes = set(title.get("themes", [])).intersection(other.get("themes", []))
        same_director = bool(title.get("director") and title["director"] == other.get("director"))
        same_franchise = bool(title.get("franchise") and title["franchise"] == other.get("franchise"))
        score = len(shared_genres) + len(shared_themes) * 0.5 + len(shared_cast) * 2 + same_director * 2 + same_franchise * 3
        if score:
            reason = "Same fictional franchise" if same_franchise else "Shared cast: " + ", ".join(sorted(shared_cast)) if shared_cast else "Same director" if same_director else "Shared genres: " + ", ".join(sorted(shared_genres)) if shared_genres else "Shared story themes"
            results.append({**other, "score": score, "match_reason": reason})
    return sorted(results, key=lambda item: item["score"], reverse=True)[:limit]
