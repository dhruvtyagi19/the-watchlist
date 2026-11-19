# The Watchlist — Learning and Build Plan

## Goal

Build a Netflix-inspired movie and TV discovery app while learning how search, RAG pipelines, LLMs, vector databases, and related tools work. The Watchlist is a discovery demo; it does not stream real content and is not affiliated with Netflix.

## How we’ll learn

Use a reverse-traversal approach: start with a feature a person can see, then trace how it works through the browser, API, data, retrieval, and model. Learn each concept when the next feature needs it.

For each milestone:

1. Start with a user-facing behavior or problem.
2. Trace the current flow through the app.
3. Learn the concept and the design choices before changing code.
4. Build one small version and observe its behavior.
5. Evaluate it, document what was learned, and only then add a framework or service that helps.

Keep the fictional catalog as the source of truth. Introduce external services only when their role is clear, and explain the reason for each dependency, account, or cost before adding it.

## Current foundation

- FastAPI serves a static browser interface and a local JSON catalog of 12 fictional titles.
- Search uses case-insensitive literal matching, followed by a one-typo fallback for eligible single-word queries.
- The browser sends queries to the API and renders returned catalog records.
- Discovery now includes illustrated collections, filters, details, and related titles, with SQLite watchlists, profiles, and recommendation activity.
- Manual, LangChain, and LangGraph RAG execution is implemented. OpenAI, Pinecone, Neo4j, and LangSmith connections are optional and await credentials for live verification.
- The Understand Anything graph and guided tour are available under `.ua/`.

## Roadmap

Implementation has moved ahead of lessons at your request. The app now includes local discovery, persisted watchlists/preferences, ranked retrieval, catalog-grounded answers, and manual/LangChain/LangGraph execution. Real OpenAI, Pinecone, Neo4j, and LangSmith adapters are implemented; live operation still needs credentials. Use these milestones to trace the pieces backward and evaluate them one at a time. See [docs/tomorrow.md](docs/tomorrow.md) for a starting path.

### 1. Search behavior and evaluation

**Learn:** Exact matching, normalization, typo tolerance, ranking, and the difference between a search result and a recommendation.

**Build:** Keep the existing search as a baseline. Define a small set of realistic queries and expected results so later retrieval methods can be compared against it.

**Complete when:** We can explain why each result appears and identify searches that return irrelevant or missing titles.

### 2. First RAG feature using the current search

**Learn:** What retrieval and generation each do; prompts, context, grounding, no-result behavior, model limits, and why an LLM can still make unsupported claims.

**Build:** Retrieve catalog entries with the current search, pass only those entries and the question to an LLM, and return a grounded explanation with the matched titles.

**Complete when:** The app can explain a match, identify which catalog records support the answer, and respond safely when retrieval finds nothing. This first RAG version does not require semantic search or a vector database.

### 3. Semantic retrieval in memory

**Learn:** Embeddings, similarity scores, top-k selection, thresholds, ranking, and how semantic retrieval differs from spelling correction.

**Build:** Represent each fictional title with its title, genres, and overview; compare an embedded query with those records in a small local experiment. Compare results with the existing literal and typo-tolerant search.

**Complete when:** We can inspect why a title ranked highly and measure where semantic retrieval helps or hurts on the query set from Milestone 1.

### 4. Vector databases with Pinecone

**Learn:** What a vector database stores, indexes, and returns; dimensions, metadata filters, namespaces, updates, deletion, latency, and service cost.

**Build:** Move the working semantic retrieval into Pinecone while keeping `catalog.json` as the source of truth. Learn how records are embedded and upserted, then retrieved by query and metadata.

**Complete when:** We can trace a catalog edit through re-embedding/updating Pinecone and explain when a managed vector database is useful compared with in-memory search.

### 5. Hybrid retrieval and recommendations

**Learn:** Combining lexical, fuzzy, and semantic results; ranking and filtering; availability and preference signals; alternatives when no close match exists.

**Build:** Combine retrieval signals and compare rankings using the same query set. Add a simple demo profile and recent activity only after the search ranking is understandable.

**Complete when:** The app can show why titles were selected and rank them consistently for a few example profiles.

### 6. LangChain after the manual RAG flow

**Learn:** How LangChain represents models, prompts, retrievers, documents, output parsers, and composed chains.

**Build:** Recreate the already-understood RAG flow with LangChain, mapping each framework component back to the manual version. Keep the framework only where it makes the pipeline clearer or easier to change.

**Complete when:** We can follow a request through the chain and explain what each abstraction does.

### 7. LangSmith for tracing and evaluation

**Learn:** Traces, run inputs and outputs, retrieval inspection, evaluation datasets, feedback, and regression comparisons.

**Build:** Trace the RAG request from query through retrieval and LLM response. Evaluate changes against saved example queries so prompt or ranking updates can be compared.

**Complete when:** We can find whether a bad answer came from retrieval, context construction, or generation, and compare a change against prior results.

### 8. LangGraph for conditional workflows

**Learn:** Stateful workflows, nodes, edges, branches, checkpoints, and when a graph workflow is more useful than a simple chain.

**Build:** Add only meaningful branches, such as exact match → semantic fallback, clarification for ambiguous requests, no-result handling, and grounded answer generation.

**Complete when:** We can explain the workflow state and why each branch ran for an example query.

### 9. Neo4j for title relationships

**Learn:** Graph databases, nodes, relationships, Cypher queries, and how graph retrieval complements text/vector retrieval.

**Build:** Extend the fictional catalog with connected entities such as actors, directors, genres, and franchises. Query relationships such as “more films by this director” and combine those results with other retrieval signals where useful.

**Complete when:** We can answer relationship-based discovery queries and explain why those connections belong in a graph.

### 10. Finish and share the learning project

**Learn:** Configuration, secrets, service boundaries, operational costs, and documenting tradeoffs.

**Build:** Review the full request flow, setup steps, evaluation examples, data provenance, and known limitations. Prepare a demo that shows literal, fuzzy, semantic, graph-based, personalized, and grounded LLM behavior where implemented.

**Complete when:** Another learner can run the app, follow its architecture, and understand which features are implemented versus planned.

## Tool order and guardrails

- Learn retrieval manually before adopting LangChain.
- Build a small semantic search before moving vectors to Pinecone.
- Add an LLM after retrieval can return useful catalog entries; an LLM does not replace retrieval.
- Add LangSmith once there is an LLM/RAG run to inspect, then use it to compare changes.
- Add LangGraph when the workflow has real branches or state to manage.
- Add Neo4j when the catalog has useful relationships to query.
- Introduce evaluation alongside retrieval and LLM milestones; use it to compare behavior, not just to confirm the app starts.
- Keep credentials out of Git and keep all sample titles and availability explicitly fictional.

## Progress

- [x] Starter app set up and running locally.
- [x] Trace the browser-to-API literal search flow.
- [x] Add a limited one-typo fallback and document its behavior.
- [x] Generate the Understand Anything graph and guided tour.
- [x] Define a small local search evaluation set and regression tests.
- [x] Verify desktop/mobile discovery flows and collection, filter, and explanation consistency in a browser.
- [x] Build local discovery, persisted watchlists, preferences, and recommendations.
- [x] Build retrieval and answering with an honest catalog fallback.
- [x] Implement optional OpenAI answers and real embedding retrieval.
- [x] Implement manual, LangChain, and LangGraph workflows.
- [x] Implement opt-in LangSmith tracing and explicit Pinecone/Neo4j sync.
- [ ] Configure credentials and verify live model/service behavior.
- [ ] Compare actual embedding retrieval and generated answers with the baseline.
- [ ] Trace the implementation backward and learn each concept.
- [ ] Continue through the roadmap above.
