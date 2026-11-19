# Learning and problem log

This log records actual decisions and problems as the project develops. Each entry should say what happened, why it happened, what changed, and how we checked the result. Do not add hypothetical issues as if they occurred.

## Project setup

- **Decision:** Use a local JSON catalog for the first milestone.
- **Why:** It lets us learn the request flow and basic search before adding a database or hosted services.
- **Data:** The starter titles and their availability are fictional sample records created for this project.
- **Verification:** A Python 3.13 virtual environment was created and the local FastAPI app was started on port 8000.
- **Problems:** None recorded yet.

## 2026-11-05 — Local discovery and RAG foundation

- **Decision:** Build the working product ahead of the conceptual lessons, then trace each feature backward during the next learning session.
- **Implemented:** Discovery collections and original SVG posters, filtered search, title details, related titles, watchlists, preferences, feedback, and recommendations. Original catalog IDs, titles, plots, genres, years, and availability were preserved while fictional discovery metadata was added.
- **Data boundary:** JSON remains the catalog source of truth. SQLite stores one local demo profile, saved IDs, and bounded activity. Runtime data and real credentials are ignored by Git.
- **Retrieval:** Local ranking combines weighted keywords, a small explicit theme vocabulary, and the one-typo helper. This is labelled separately from actual model embeddings.
- **RAG:** Manual, LangChain, and LangGraph paths retrieve at most four records. With no model configured they return original catalog descriptions; configured OpenAI answers use structured output and validate cited IDs against the retrieved evidence. No-evidence requests skip generation.
- **Optional services:** OpenAI embeddings, Pinecone vector upserts/query, Neo4j relationship sync/query, and opt-in LangSmith tracing are implemented. No credentials were available, so live cloud calls were not verified. Pinecone/Neo4j writes require explicit CLI commands.
- **Actual issues fixed:** Collection links initially opened the full catalog; list filters switched to global Discover; editing an unsubmitted query could change the guide evidence. Collections now keep their own entries, filters stay in the current view, and the guide uses the completed search context. Latest feedback now supersedes old likes/dislikes, and watched titles are excluded from recommendations.
- **Verification:** 49 automated tests passed, including API validation, persistence, citation boundaries, vector cache invalidation, stale Pinecone evidence, and parameterized Neo4j requests. All 12 curated local retrieval cases passed. These small local cases do not establish real embedding or LLM quality.
- **Browser verification:** Isolated Chrome checks passed for desktop and 390px mobile, all original artwork, collection navigation, filters, saved/profile reload, submitted-query consistency, and all three offline workflow engines. No JavaScript errors were reported. The test database/server were temporary; existing app and dashboard ports were preserved.
- **Next:** Configure one service at a time, verify actual remote behavior, and follow `docs/tomorrow.md` for reverse traversal. Refresh the Understand Anything graph before using it to map the newly added modules.

## 2026-11-06 — First live LLM answer through OpenRouter

- **Decision:** Use the user's OpenRouter account for generation while keeping retrieval local. The model route is `openrouter/free`; this route can select different underlying models.
- **Implementation:** The existing Responses API flow now supports OpenRouter with its own backend key and API address. Evidence selection, structured parsing, citation validation, and catalog fallback are shared with the direct OpenAI path. OpenRouter configuration does not enable the separate OpenAI embedding adapter.
- **Verification:** The adapter changes passed 52 automated tests, including a mocked HTTP request through the real SDK. After the user added their key locally, a live `POST /api/ask` for `space mystery` returned `generated_by: "openrouter"` with no warnings.
- **Observed result:** Local retrieval selected The Last Signal, Paper Satellites, Silent Current, and Harbor of Echoes. The generated answer recommended The Last Signal and discussed the weaker matches. Every cited ID belonged to the four retrieved entries. Its central plot and mood descriptions were checked against the supplied catalog fields; ID validation alone does not establish that every generated claim is supported.
- **Learning artifact:** The request, retrieved IDs, answer, citations, and trace are saved locally in ignored `.data/openrouter-live-check.json`, without the API key.
- **Next:** Trace how the question and retrieved records become the model's input, then inspect the structured answer and citation checks. Embeddings, Pinecone, Neo4j, and LangSmith still await separate live verification.
