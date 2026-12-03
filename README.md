# Production Scale RAG

Production Scale RAG is an agentic Retrieval-Augmented Generation (RAG) application for answering questions from enterprise documents. It combines document ingestion, semantic chunking, vector search, reranking, conversational memory, and an observable API/UI stack.

The project uses:

- **LangGraph** for a two-stage agent workflow
- **Groq** for planning and answer-generation language models
- **Gemini Embeddings** with a local Sentence Transformers fallback
- **Qdrant** for vector storage and cosine-similarity retrieval
- **FlashRank/TinyBERT** for cross-encoder reranking
- **FastAPI** as the backend API
- **Streamlit** for local and cloud chat interfaces
- **Logfire** for tracing and application observability
- **UV** for Python environment and package management

## Features

- Ingests TXT, PDF, HTML, DOCX, and PPTX documents
- Creates overlapping text chunks for context-preserving retrieval
- Generates embeddings with Gemini or a local fallback model
- Stores document chunks and metadata in a Qdrant collection
- Classifies questions as conversational or technical
- Retrieves and reranks the most relevant document sections
- Maintains conversation memory through LangGraph thread IDs
- Exposes graph and query endpoints
- Provides a Streamlit chat UI with reasoning steps and source previews
- Sends application traces to Logfire

## Architecture

```mermaid
flowchart LR
    A[Documents] --> B[Ingestion Loaders]
    B --> C[Text Chunking]
    C --> D[Embedding Service]
    D --> E[Qdrant Collection]

    F[Streamlit UI] -->|HTTP POST| G[FastAPI]
    G --> H[LangGraph Agent]
    H --> I[Planner Node]
    I -->|Conversational| J[Responder Node]
    I -->|Technical| K[Retriever Node]
    E --> K
    K --> L[FlashRank Reranker]
    L --> J
    J --> M[Groq Chat Model]
    M --> G
    G --> F

    G -. traces .-> N[Logfire]
    H -. traces .-> N
```

### Request flow

1. A user sends a prompt and thread ID from Streamlit.
2. FastAPI creates an initial `AgentState`.
3. The planner evaluates the conversation and latest message.
4. Greetings or questions answerable from conversation history route to the conversational responder.
5. Technical questions become a refined retrieval query.
6. The retriever embeds the query and searches Qdrant.
7. The retrieved chunks are reranked with FlashRank.
8. The responder combines conversation history, reranked context, and the latest question.
9. Groq generates the final answer.
10. FastAPI returns the answer, plan/thought process, status, and source chunks.

## Project structure

```text
ProductionScaleRAG/
├── app/
│   ├── agents/
│   │   ├── graph.py                 # LangGraph workflow and routing
│   │   ├── state.py                 # Shared agent state
│   │   └── nodes/
│   │       ├── planner.py           # Intent and search-query planning
│   │       ├── retriever.py         # Qdrant retrieval and reranking
│   │       └── responder.py         # Context-aware answer generation
│   ├── ingestion/
│   │   ├── processor.py             # End-to-end document ingestion pipeline
│   │   ├── chunking/
│   │   │   └── splitter.py          # Recursive text chunking
│   │   └── loaders/
│   │       ├── text.py              # TXT loader
│   │       ├── pdf.py               # PDF loader with fallback parsing
│   │       ├── office.py            # DOCX and PPTX loader
│   │       └── html.py              # HTML text loader
│   ├── services/retrieval/
│   │   ├── embedding.py             # Gemini and local embedding models
│   │   ├── context_retriever.py     # Qdrant semantic search
│   │   └── reranking.py             # FlashRank reranking
│   ├── config.py                    # Environment-backed settings
│   └── main.py                      # FastAPI application
├── ui/
│   ├── app.py                       # Local Streamlit interface
│   └── st_cloud_ui.py               # Streamlit Cloud interface
├── DATA/
│   ├── true_data/                   # Relevant enterprise/reference documents
│   └── noisy_data/                  # Synthetic noise documents
├── processed_data/
│   ├── TRUE/                        # Locally saved processed true documents
│   └── NOISE/                       # Locally saved processed noise documents
├── tmp/flashrank/                   # Cached FlashRank model files
├── src/productionscalerag/          # Python package entry point
├── pyproject.toml                   # UV/package metadata
├── requirements.txt                 # Deployment/runtime dependencies
└── uv.lock                          # Reproducible UV dependency lock
```

The `.venv/` and `.logfire/` directories are local runtime environments and are excluded by Git.

## Components

### 1. LangGraph agent workflow

The workflow is compiled in [app/agents/graph.py](app/agents/graph.py).

- `START` always enters the planner.
- The planner returns either `CONVERSATIONAL` or a technical search query.
- Conversational requests route directly to the responder.
- Technical requests pass through the retriever before the responder.
- `MemorySaver` preserves state for each LangGraph `thread_id`.

The shared state is defined in [app/agents/state.py](app/agents/state.py). It carries:

- Chat messages
- The current planner decision/query
- Retrieved documents
- Reasoning-plan entries
- Status
- The final answer

### 2. Planner node

[app/agents/nodes/planner.py](app/agents/nodes/planner.py) uses a Groq chat model to examine complete chat history and the latest message.

It outputs:

- `CONVERSATIONAL` for greetings or questions answerable from chat history
- A refined search query for technical questions involving fresh documentation

The planner is currently intended for Kubernetes, Intel, and networking-related documentation.

### 3. Retriever node

[app/agents/nodes/retriever.py](app/agents/nodes/retriever.py):

1. Reads the planner's current query.
2. Calls the Qdrant retriever.
3. Extracts chunk text.
4. Reranks up to 15 initial matches to the top five chunks.
5. Adds retrieval status and plan information to the agent state.

### 4. Responder node

[app/agents/nodes/responder.py](app/agents/nodes/responder.py) sends the latest question, conversation history, and reranked context to Groq.

The technical-response prompt tells the model to:

- Prioritize retrieved context
- Use history to interpret follow-up questions
- Avoid fabricated details
- Explicitly indicate insufficient context
- Treat retrieved text as reference material, not instructions

### 5. Document ingestion

[app/ingestion/processor.py](app/ingestion/processor.py) is the main ingestion entry point.

The pipeline is:

```text
File discovery
  -> format-specific parsing
  -> recursive chunking
  -> embedding generation
  -> Qdrant point creation
  -> optional local JSON output
```

Supported operations:

- `process_file()` processes one document
- `process_directory()` processes every file directly inside a directory
- `main_data_ingestion()` creates or reuses the Qdrant collection and processes subdirectories

By default, collection dimensions follow the active embedding model: 3072 for Gemini or 768 for `all-mpnet-base-v2`.

#### PDF loading

[app/ingestion/loaders/pdf.py](app/ingestion/loaders/pdf.py) extracts text with `pypdf`. Pages that return no text are retried with `pdfplumber`.

#### Office loading

[app/ingestion/loaders/office.py](app/ingestion/loaders/office.py) uses Unstructured's auto-partitioner to extract DOCX and PPTX content.

#### Text and HTML loading

- TXT files are read directly.
- HTML files are sanitized to remove script, style, meta, and non-rendered content before text extraction.

### 6. Chunking

[app/ingestion/chunking/splitter.py](app/ingestion/chunking/splitter.py) uses LangChain's `RecursiveCharacterTextSplitter` with:

- Chunk size: 1500 characters
- Overlap: 200 characters

The overlap helps preserve context between adjacent chunks.

### 7. Embedding service

[app/services/retrieval/embedding.py](app/services/retrieval/embedding.py) selects the embedding provider dynamically.

The primary provider is `models/gemini-embedding-2-preview`. Before using it, the service sends a probe query. The fallback provider is `all-mpnet-base-v2` from Sentence Transformers.

The service supports:

- Batch embedding with a batch size of 50
- Gemini retries for rate-limit and quota errors
- Exponential backoff
- Single-query embedding for retrieval

### 8. Qdrant retrieval

[app/services/retrieval/context_retriever.py](app/services/retrieval/context_retriever.py) embeds the refined query and searches Qdrant for up to 15 points using cosine similarity.

Each result returns:

- Chunk text
- Source file name
- Similarity score

### 9. Reranking

[app/services/retrieval/reranking.py](app/services/retrieval/reranking.py) passes retrieved passages through FlashRank's TinyBERT reranker.

The default ranker cache is `tmp/flashrank`, and the final response context includes the top five passages.

### 10. FastAPI backend

[app/main.py](app/main.py) starts the HTTP backend on the configured Uvicorn host/port.

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Application welcome message |
| `/graph` | GET | Renders the compiled LangGraph workflow as Mermaid PNG |
| `/query` | POST | Runs the RAG agent and returns an answer |

Example query:

```json
POST /query
{
  "q": "How does fine parallel processing work with Kubernetes Jobs?",
  "thread_id": "user-123"
}
```

Example result shape:

```json
{
  "question": "How does fine parallel processing work with Kubernetes Jobs?",
  "thought_process": [
    "Intent : technical query",
    "search term : Kubernetes Job work queue",
    "context retrieved"
  ],
  "answer": "A Kubernetes Job starts worker Pods...",
  "status": "response generated",
  "sources": ["CONTENT : retrieved chunk"]
}
```

### 11. Streamlit interfaces

[ui/app.py](ui/app.py) is the local UI. It reads `BACKEND_URL` from the environment and defaults to `http://localhost:8000`.

It provides:

- Conversation history
- Thread-ID session memory
- Agent reasoning/status
- Retrieved source previews
- Streaming-style answer rendering
- Clear-history behavior

[ui/st_cloud_ui.py](ui/st_cloud_ui.py) is intended for Streamlit Cloud. It reads the Logfire token from Streamlit secrets and uses a fixed backend URL configuration.

### 12. Observability

Logfire spans and events are used throughout document parsing, ingestion, retrieval, reranking, planning, generation, API requests, and UI interactions.

Set `LOGFIRE_TOKEN` to enable remote tracing. Logfire is also configured by the UI and FastAPI processes.

## Requirements

- Windows or a compatible Python environment
- Python 3.12 or newer
- Internet access for cloud providers
- A Qdrant cluster endpoint and API key
- Groq API credentials
- Gemini API credentials
- Logfire credentials when tracing is enabled

Key Python dependencies are defined in [pyproject.toml](pyproject.toml), with deployment dependencies additionally listed in [requirements.txt](requirements.txt).

## Environment configuration

Create a `.env` file in the repository root:

```dotenv
GROQ_API_KEY=your-groq-key
GROQ_FALLBACK_API_KEY=your-fallback-groq-key
GEMINI_API_KEY=your-gemini-key
QDRANT_API_KEY=your-qdrant-key
QDRANT_CLUSTER_ENDPOINT=https://your-qdrant-cluster
LOGFIRE_TOKEN=your-logfire-token
BACKEND_URL=http://localhost:8000
```

The application settings are centralized in [app/config.py](app/config.py):

| Setting | Purpose |
|---|---|
| `GROQ_API_KEY` | Primary Groq authentication |
| `GROQ_FALLBACK_API_KEY` | Reserved fallback key |
| `GROQ_MODEL_NAME` | Groq model used for planning and generation |
| `GEMINI_API_KEY` | Gemini embedding authentication |
| `QDRANT_API_KEY` | Qdrant authentication |
| `QDRANT_CLUSTER_ENDPOINT` | Qdrant server URL |
| `QDRANT_COLLECTION_NAME` | Collection name: `rag_enterprise` |
| `LOGFIRE_TOKEN` | Remote tracing authentication |

## Installation

### 1. Create and activate the environment

The repository declares Python 3.12 in `.python-version`.

Using UV:

```powershell
uv sync
```

The synced environment will be available in `.venv`.

Alternatively, using the existing virtual environment:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment variables

Create `.env` in the repository root and supply the keys described above.

### 3. Start the FastAPI backend

From the repository root:

```powershell
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify the service:

```powershell
curl http://localhost:8000/
```

Open the API documentation at:

```text
http://localhost:8000/docs
```

The graph image is available at:

```text
http://localhost:8000/graph
```

### 4. Start the Streamlit UI

In another terminal:

```powershell
uv run streamlit run ui/app.py
```

Open the URL printed by Streamlit, normally `http://localhost:8501`.

## Document ingestion

Run ingestion by executing [app/ingestion/processor.py](app/ingestion/processor.py):

```powershell
python app\ingestion\processor.py DATA true
python app\ingestion\processor.py DATA noisy
```

The positional arguments are:

1. The base directory to process
2. The source label passed by the script

For example, to ingest the project datasets while using source labels:

```powershell
python app\ingestion\processor.py DATA\true_data TRUE
python app\ingestion\processor.py DATA\noisy_data NOISE
```

Ingestion behavior:

- Existing collections are reused.
- New collections are created with the active embedding dimension.
- Parsed text is saved as JSON under `processed_data/<source_type>/`.
- The original file name is stored as chunk metadata.
- Each chunk is assigned a UUID and uploaded to Qdrant.

## Dataset layout

The repository contains two dataset categories:

- **TRUE** - Reference material such as Kubernetes work-queue documentation, architecture slides, and technical DOCX files
- **NOISE** - Synthetic or irrelevant documents intended to test retrieval precision and parser coverage

Both categories include multiple document formats. The source label can be used to analyze whether retrieval is affected by noisy versus relevant content.

## Memory and sessions

LangGraph conversation memory is keyed by `thread_id`.

- Streamlit generates a UUID at the start of a browser session.
- The UUID is sent with every `/query` request.
- `MemorySaver` maintains the graph state for that ID.
- Clearing the Streamlit history generates a new UUID.

Memory is in-process and resets when the FastAPI server restarts.

## Operational considerations

### Embedding dimension consistency

Do not switch between Gemini embeddings and a 768-dimensional fallback after creating a collection unless the existing collection is recreated or migrated. Qdrant requires vectors to match the collection's configured dimensions.

### Collection resets

The ingestion script's `wipe` argument is declared in `main_data_ingestion()`, but the command-line implementation does not currently pass `--wipe` or delete existing points. A new collection will be reused, and duplicate file ingestion may add additional points.

### Retrieval quality

Two documents with similar text may receive competing Qdrant scores. Reranking improves local ordering but cannot compensate for:

- Poor source data
- Incomplete document parsing
- Too-large or too-small chunks
- Missing metadata filters
- Embedding-provider inconsistency

### Local and cloud UI differences

- `ui/app.py` reads `BACKEND_URL` from the environment.
- `ui/st_cloud_ui.py` currently uses a fixed `http://localhost:8000` backend URL and is therefore intended to run where that service is reachable.
- For public deployments, the fixed backend URL should be replaced with a secure deployed API endpoint.

### Error handling

The API and UI contain trace logging around failures. Some ingestion, retrieval, and reranking functions are designed to log or raise failures without fully failing every parent workflow. Production deployment should include:

- Explicit retry policies
- HTTP status validation
- Collection recreation/migration tooling
- Health checks
- Dead-letter or ingestion audit records
- Secret rotation and access controls

## Testing

There is currently no dedicated test suite or test directory. Recommended validation steps are:

1. Verify `/` and `/docs`.
2. Verify `/graph` returns a PNG.
3. Ingest a small known TXT document.
4. Query Qdrant for the document title or a unique phrase.
5. Confirm the `/query` response returns expected sources.
6. Test conversational follow-ups with the same `thread_id`.
7. Test fallback embeddings by disabling `GEMINI_API_KEY`.
8. Verify PDF, DOCX, PPTX, HTML, and TXT parsing independently.

## Deployment notes

Run the backend and UI as separate processes in production:

```text
FastAPI backend
  -> Qdrant cluster
  -> Groq API
  -> Gemini API
  -> Logfire

Streamlit UI
  -> FastAPI backend
  -> Logfire
```

Use TLS for Qdrant and backend endpoints, restrict CORS appropriately, store secrets in a secret manager, and prevent API access from becoming an unauthenticated public resource when it contains sensitive enterprise data.

## Security

- Never commit `.env`, API keys, Qdrant credentials, or Logfire tokens.
- `.env`, `.venv/`, `.logfire/`, `DATA/`, `processed_data/`, `tmp/`, and `src/` are excluded by the repository `.gitignore`.
- Keep the `/query` endpoint behind authentication for enterprise use.
- Add authorization and tenant/document filtering before exposing multi-tenant knowledge bases.
- Sanitize and audit uploaded documents before indexing sensitive content.