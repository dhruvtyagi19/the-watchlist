# Optional service integrations

The local Watchlist works with its fictional JSON catalog and local persistence. A catalog guide quotes the retrieved entries when an LLM is not configured. It is labelled as a catalog guide, rather than an AI answer. No account is needed for that mode.

These adapters are implemented, but live cloud requests need your own credentials. Configuration status reports settings and installed packages; it is not a successful connection check. Importing the app does not sync or create cloud data.

## Install and configure

From the project root with the virtual environment active:

```sh
python -m pip install -r requirements.txt
python -m pip install -r requirements-integrations.txt
python -m scripts.integrations status
```

Create a local `.env` using `.env.example` as a reference. Keep real keys out of Git. Restart the app after changing environment settings. Choose the integrations you want to enable; the optional SDKs do not require you to configure every service.

## Grounded answers with OpenAI

Set `WATCHLIST_LLM_PROVIDER=openai` (the default) and `OPENAI_API_KEY`. `OPENAI_MODEL` defaults to `gpt-6-luna` and can be changed to a Responses API model that supports structured outputs and is enabled for your account. Model access and billing belong to your API account.

An explicit guide request runs retrieval, selects at most four entries, and supplies their catalog fields to the model through the Responses API. User profiles, watchlist state, and activity history are excluded from the prompt. Response storage is disabled with `store=False`. The model returns an answer and cited record IDs; the app checks that every cited ID came from the retrieved entries. It skips the model for an empty result set and falls back to original catalog descriptions on network, refusal, incomplete response, or validation errors.

Citation checks do not prove every generated claim is correct. The prompt asks the model to use only the evidence and say when matches are weak; review answers against the original catalog. All sample titles, people, plots, scores, and availability are fictional.

## Grounded answers with OpenRouter

OpenRouter is a gateway to model providers. It uses the existing OpenAI Python SDK with a different API address and its own key; no additional package is needed beyond `requirements-integrations.txt`.

Add these settings to your local `.env` and restart the server:

```dotenv
WATCHLIST_LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=your-key-here
OPENROUTER_MODEL=openrouter/free
WATCHLIST_EMBEDDINGS=none
```

`openrouter/free` selects an available free model that supports the request's features. Selection can change between requests, and free routes can have rate limits or higher latency. You can choose a specific OpenRouter model ID instead; its endpoint must support structured outputs, and paid models use your OpenRouter balance. The app requires parameter support when routing and does not configure a fallback to paid models.

Search still runs locally with the settings above. Search for `space`, then click **Explain these picks** to send the retrieved catalog evidence and question through OpenRouter's Responses API. The evidence selection, structured answer parsing, citation validation, and catalog fallback are the same as the direct OpenAI path. The result reports `generated_by: "openrouter"` only after generation and validation succeed. No model request runs when retrieval finds no evidence.

The key stays on the backend. Requests use `store=False`; OpenRouter and the selected model provider's own logging/privacy settings still apply. An OpenRouter key does not configure the separate OpenAI embedding adapter. Keep `WATCHLIST_EMBEDDINGS=none` while learning the first retrieval-and-generation flow.

Run `python -m scripts.integrations status` to inspect local configuration without a model request. Then verify one deliberate guide request in the browser; configured status alone does not prove live access. If generation fails or exceeds the request timeout, the app displays a warning and the original catalog descriptions.

## Embedding retrieval without a vector database

Set `WATCHLIST_EMBEDDINGS=openai` and `OPENAI_API_KEY`. `OPENAI_EMBEDDING_MODEL` defaults to `text-embedding-3-small`.

The app embeds each title's description and discovery metadata, caches the catalog vectors in `.data/embeddings.json`, and compares query vectors with cosine similarity. Cache identity includes the model and embedded content, so editing that text or changing the model rebuilds the vectors. Query embeddings are generated per semantic request. This performs actual model embedding retrieval; local keyword/theme matching is labelled separately.

Embedding and answer requests use your API account and can incur charges. This cache is intended for the local demo, not a coordinated multi-worker embedding job.

## Pinecone vector storage

Create an existing **dense vector index** with cosine similarity and the dimensions of your embedding model. The default `text-embedding-3-small` model returns 1536 dimensions; changing models may require a separate index. This adapter supplies its own OpenAI vectors rather than relying on Pinecone integrated embedding.

Set `OPENAI_API_KEY`, `PINECONE_API_KEY`, and either `PINECONE_INDEX_HOST` (preferred) or `PINECONE_INDEX`. Use a dedicated `PINECONE_NAMESPACE` for the demo, then explicitly upload the catalog:

```sh
python -m scripts.integrations pinecone
```

The command upserts stable catalog IDs and metadata into the named namespace. It creates or deletes no indexes and deletes no records. A repeated sync updates the current IDs; removed IDs remain in Pinecone, but the application only accepts IDs and record hashes that match the current catalog. After catalog edits, sync again. Pinecone updates may take time to become visible.

Then set `WATCHLIST_EMBEDDINGS=pinecone` and restart the app. Query vectors are generated with the configured OpenAI embedding model. Remote matches are checked against the current local catalog and returned metadata before being used.

## LangChain and LangGraph

Install `requirements-integrations.txt`, then choose the pipeline engine in the app's search explanation controls, or supply `engine` in a request to `POST /api/ask`:

```json
{"query": "space mystery", "engine": "langgraph"}
```

`manual` calls retrieval and grounded answering directly. `langchain` composes those same operations as actual LangChain `RunnableLambda` stages. `langgraph` builds a `StateGraph` with shared state, a retrieval node, and a conditional branch to generation or a no-match node. The no-match branch makes no model request. All three paths preserve the same evidence and citation rules. Selecting a framework without its SDK produces an explicit setup error.

The graph is a small request workflow. It does not currently persist conversation checkpoints or hold a multi-turn chat history.

## LangSmith traces

Set `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and optionally `LANGSMITH_PROJECT`, then restart the app. The `traceable` integration creates parent RAG runs and nested retrieval/answer runs. LangChain and LangGraph can also supply their own child runs.

Tracing is opt-in because it sends queries, retrieved records, and generated outputs to LangSmith. Profile records and activity history are not passed to the tracing function; returned title records can include their local saved flag and match reason. Installed/configured status does not confirm that the remote tracing account accepted a run; check the configured LangSmith project after a request.

## Neo4j relationships

Set `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, and optionally `NEO4J_DATABASE` (default `neo4j`) and `WATCHLIST_GRAPH_NAMESPACE`. Upload the fictional catalog explicitly:

```sh
python -m scripts.integrations neo4j
```

The adapter uses parameterized Cypher and idempotent `MERGE` operations for `Title`, `Person`, `Genre`, and `Franchise` nodes. Titles connect through `IN_GENRE`, `DIRECTED_BY`, `CAST_MEMBER`, and `IN_FRANCHISE` relationships. Each synced title's outgoing discovery relationships are refreshed so removed cast/genre links do not remain current. The operation is scoped by the configured project namespace; it does not clear the database or delete unrelated nodes.

Related-title reads follow shared people and genres and return catalog IDs. The app resolves those IDs against local records before displaying them. Neo4j adds connected discovery; it does not replace the original catalog records.

## Official references

- [OpenRouter OpenAI SDK setup](https://openrouter.ai/docs/quickstart#using-the-openai-sdk), [structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs), and [free models router](https://openrouter.ai/docs/guides/routing/routers/free-router).
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) and [embeddings API](https://developers.openai.com/api/reference/resources/embeddings/methods/create).
- [GPT-6 Luna model](https://developers.openai.com/api/docs/models/gpt-6-luna).
- [LangChain RunnableLambda](https://reference.langchain.com/python/langchain-core/runnables/base/RunnableLambda).
- [LangGraph state, nodes, and edges](https://docs.langchain.com/oss/python/langgraph/graph-api).
- [LangSmith custom instrumentation](https://docs.langchain.com/langsmith/annotate-code).
- [Pinecone Python SDK](https://docs.pinecone.io/reference/sdks/python/overview) and [upserting/querying vectors](https://sdk.pinecone.io/python/how-to/vectors/upsert-and-query.html).
- [Neo4j parameterized queries](https://neo4j.com/docs/python-manual/current/query-simple/).
