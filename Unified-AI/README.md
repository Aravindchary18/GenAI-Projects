# Unified AI Workspace

**An agentic AI workspace for document intelligence, research, and personal workflow automation.**

Unified AI turns natural-language requests into multi-step workflows by combining **multi-document Retrieval-Augmented Generation (RAG)**, **hybrid retrieval and neural reranking**, and an **LLM agent orchestrated with LangGraph** that discovers and executes tools through the **Model Context Protocol (MCP)**.

Built with Python, FastAPI, Streamlit, LangChain, LangGraph, MCP, Qdrant, and Ollama. The workspace brings private-document question answering, web research, persistent memory, browser automation, career assistance, and approval-gated Gmail actions into one extensible application.

> **Engineering focus:** practical Applied AI / GenAI engineering—retrieval pipelines, agent state and routing, MCP client/server integration, tool execution, persistence, API design, containerization, and automated verification.

---

## Recruiter snapshot

| Area | Implemented capabilities |
|---|---|
| Applied AI / GenAI | LLM-powered assistant, natural-language task handling, local-model support |
| Advanced RAG | Multi-PDF ingestion, embeddings, Qdrant vector search, BM25, hybrid retrieval, BGE reranking, source-grounded answers |
| Agentic AI | LangGraph stateful workflows, LLM-driven tool selection, sequential tool execution, bounded agent loop |
| MCP | MCP Python SDK v2, custom MCP server/client, tool discovery, schema-based calls, LLM-to-MCP adapter |
| AI automation | Browser tools, optional web research, persistent memory, Gmail drafts and human approval |
| Backend engineering | FastAPI, authenticated APIs, owner-scoped document access, SQLite persistence |
| Testing | Backend tests, agent/MCP tests, retrieval tests, live local-model agent run, Docker Compose smoke test |
| Deployment | Dockerfiles and Docker Compose for backend, frontend, Qdrant, and Ollama |

## Core capabilities

### 1. Multi-document RAG and document intelligence
- Ingest and query PDF documents.
- Generate semantic embeddings and store chunks in Qdrant.
- Retrieve passages using dense vector search and BM25 keyword search.
- Combine retrieval signals through hybrid retrieval and rerank candidates with `BAAI/bge-reranker-base`.
- Generate answers grounded in retrieved document context.
- Scope document listing and retrieval to the authenticated owner.

### 2. Stateful LLM agents and LangGraph
- Interpret natural-language requests and select tools dynamically through LLM tool calling.
- Orchestrate execution with graph state, nodes, conditional routing, and checkpointing.
- Execute sequential tool calls, return results to the model, and synthesize a final response.
- Apply bounded execution limits to prevent unbounded agent loops.
- Persist graph state with the LangGraph SQLite checkpointer.

### 3. Model Context Protocol (MCP)
- Implement an MCP server that exposes application capabilities as tools.
- Implement an MCP client for tool discovery, input schemas, and execution.
- Connect LLM-facing tool calls to MCP through a dedicated adapter.
- Separate reasoning, orchestration, tool interoperability, and service implementation.

### 4. Personal AI automation
- Save, search, update, and delete persistent user memories.
- Open public websites, download public PDFs, and fill public form fields through browser automation.
- Integrate optional fresh web research through Tavily.
- Create Gmail drafts and route sending through a human approval gate.
- Validate approval against the exact pending operation and draft before execution.

### 5. Career intelligence
- Resume analysis.
- Skill-gap identification.
- Structured career roadmap generation.

---

## System architecture

```text
                         USER
                           |
                  Natural-language request
                           |
                           v
                     ASSISTANT LLM
                    (tool selection)
                           |
                           v
                    LANGGRAPH AGENT
                state • routing • checkpoints
                           |
                           v
                    MCP TOOL ADAPTER
                           |
                           v
                       MCP CLIENT
                    discovery / calls
                           |
                           v
                       MCP SERVER
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
     Document RAG      Memory tools     Automation tools
          |                |             /          \
          v                v            v            v
   Qdrant + BM25        SQLite       Browser       Gmail
          |                           tools      approval gate
          v
   Hybrid retrieval
          |
          v
     BGE reranker
          |
          v
   Grounded context
          |
          +---------------------> Assistant LLM
                                      |
                                      v
                                Final response
```

### Request lifecycle
1. The user submits a natural-language task.
2. The assistant LLM interprets intent and selects an available tool when needed.
3. LangGraph manages shared state, routing, execution limits, and tool-result handoff.
4. The MCP adapter and client discover and invoke the selected tool.
5. The MCP server delegates to the corresponding backend service.
6. Results return to the graph; the model can request another tool call when appropriate.
7. LangGraph persists checkpoint state and the assistant generates a final response.

This supports sequential tool execution instead of relying on one hard-coded workflow for every request.

## Retrieval pipeline

```text
PDF files
   |
Text extraction and chunking
   |
   +--------------------------+
   |                          |
   v                          v
Embedding generation      BM25 indexing
   |                          |
   v                          v
Qdrant vector search      Keyword retrieval
   |                          |
   +------------+-------------+
                |
                v
          Hybrid retrieval
                |
                v
       BGE cross-encoder reranking
                |
                v
       Top-ranked document context
                |
                v
          LLM answer + sources
```

**Retrieval components:** Qdrant, Sentence Transformers, BM25 (`rank_bm25`), hybrid retrieval, and `BAAI/bge-reranker-base`.

## LangGraph and MCP implementation

### LangGraph responsibilities
- Shared assistant state and graph construction.
- LLM invocation and tool selection.
- Conditional routing between model and tool nodes.
- Sequential tool execution and result handoff.
- Error handling and bounded execution.
- Approval pause/resume flow.
- SQLite-backed graph checkpoint persistence.

Current execution limits:

| Limit | Configuration |
|---|---:|
| Maximum LLM turns | 12 |
| Maximum tool calls | 16 |
| Tool calls per assistant turn | 1 |

### MCP tool surface

| Tool | Capability |
|---|---|
| `list_uploaded_documents` | List uploaded documents |
| `search_uploaded_documents` | Search uploaded documents |
| `research_web_fresh` | Run fresh web research |
| `remember_user_fact` | Save a user fact |
| `search_user_memory` | Retrieve saved memories |
| `update_user_memory` | Update a saved memory |
| `forget_user_memory` | Delete a saved memory |
| `open_public_website` | Open a public website |
| `play_youtube_video` | Open/play a YouTube video |
| `download_public_pdf` | Download a public PDF |
| `fill_public_form_fields` | Fill public form fields |
| `create_gmail_draft` | Create a Gmail draft |
| `send_gmail_draft_after_approval` | Send a specifically approved draft |

### Important implementation files

| File | Responsibility |
|---|---|
| `backend/agents/graph.py` | Graph construction, routing, invocation, resumption, checkpointing |
| `backend/agents/llm_nodes.py` | LLM execution, tool selection, routing, tool execution |
| `backend/agents/state.py` | Shared agent state |
| `backend/agents/mcp_client.py` | MCP communication and tool calls |
| `backend/agents/mcp_tool_adapter.py` | LLM-facing MCP tool interface |
| `backend/agents/tool_registry.py` | Tool registration |
| `backend/mcp_server.py` | MCP server and tool definitions |
| `backend/services/rag_service.py` | RAG workflow |
| `backend/services/hybrid_retrieval_service.py` | Hybrid retrieval |
| `backend/services/bm25_service.py` | BM25 retrieval |
| `backend/services/reranker_service.py` | Neural reranking |
| `backend/services/approval_service.py` | Approval validation |
| `backend/tools/browser_tools.py` | Browser automation tools |

## Human-in-the-loop safety

Gmail sending is treated as a sensitive side effect. The agent cannot send a message merely because the model selected a send tool.

1. The model requests a send operation.
2. The graph pauses for user approval.
3. The user reviews and approves or rejects the pending operation.
4. Resumed execution validates approval against the exact tool call and draft.
5. Only a matching approved operation can proceed.

The approval layer is designed to prevent unapproved sends, rejected-operation execution, approval reuse for another draft, and mismatched approval data.

**Integration status:** approval and message-validation behaviour are covered by tests. Gmail OAuth was not configured in the verification environment, and no real email delivery is claimed.

## Technology stack

| Layer | Technologies |
|---|---|
| Language | Python |
| API/backend | FastAPI, Uvicorn |
| UI | Streamlit |
| LLM application framework | LangChain |
| Agent orchestration | LangGraph |
| Tool interoperability | Model Context Protocol (MCP) Python SDK v2 |
| Vector database | Qdrant |
| Retrieval | Dense vector search, BM25, hybrid retrieval |
| Embeddings | Sentence Transformers |
| Reranking | BAAI/bge-reranker-base |
| Local inference | Ollama |
| Browser automation | Playwright |
| Web research | Tavily (optional integration) |
| Persistence/cache | SQLite |
| Email integration | Gmail API (OAuth configuration required) |
| Containers | Docker, Docker Compose |
| Testing | Python unittest, integration/smoke checks |

---

## Run with Docker Compose

**Docker Compose is the primary setup and recommended way to run the complete application.** It starts the FastAPI backend, Streamlit frontend, Qdrant, and Ollama, with named volumes for application data, vector data, and model data.

### Prerequisites
- Docker Desktop or Docker Engine with the Docker Compose plugin.
- Git.
- Internet access for initial image and model downloads.
- Sufficient disk space for dependencies, embedding/reranker models, and local LLM weights.

### 1. Clone the repository

```bash
git clone https://github.com/Aravindchary18/GenAI-Projects.git
cd GenAI-Projects/Unified-AI
```

### 2. Configure environment

```bash
cp .env.example .env
```

Set `ASSISTANT_API_TOKEN` in `.env` to a random secret of at least 32 characters. Keep real credentials in `.env`; never commit that file.

Optional integrations:
- `bharat_akey`: hosted LLM provider.
- `TAVILY_AKEY`: fresh web research.
- Gmail OAuth credentials: Gmail draft/send integration.
- `Gnani_apkey`: optional speech features.

The local Ollama path can run without hosted LLM credentials. Features requiring optional credentials remain unavailable until configured.

### 3. Build and start services

```bash
docker compose up --build -d
```

### 4. Download local models

Wait for Ollama to start, then run:

```bash
docker compose exec ollama ollama pull qwen2.5-coder:3b-instruct
docker compose exec ollama ollama pull qwen3:4b
```

### 5. Open the application

- **Streamlit workspace:** http://localhost:8501
- **FastAPI backend:** http://localhost:8000
- **Qdrant API:** http://localhost:6333

### 6. Verify the running stack

After model downloads complete, run from `Unified-AI/`:

```bash
python scripts/verify_compose_stack.py
```

This check exercises the running services, uploads a temporary synthetic PDF through the authenticated API, and verifies embeddings, vector/BM25 hybrid retrieval, BGE reranking, and a local-model answer. It removes only the temporary smoke-test chunks.

### Useful Docker commands

```bash
# Follow backend logs
docker compose logs -f backend

# Inspect service status
docker compose ps

# Stop services; named volumes are retained
docker compose down

# Destructive: stop services and remove persisted data/model volumes
docker compose down -v
```

## Testing and evaluation

### Automated tests

From `Unified-AI/`:

```bash
docker compose exec backend python -m compileall -q .
docker compose exec backend python -m unittest discover -s evals/tests -v
```

The backend test suite covers agent orchestration, MCP discovery and tool calls, memory and approval workflows, authenticated document ownership, multi-document retrieval, and upload failure/cleanup handling.

Tests use mocks or in-memory Qdrant fixtures where appropriate. They do not send real Gmail messages or require a live external LLM provider.

### Evaluation assets

Evaluation datasets and runners are maintained in `backend/evals/`, including agent task definitions and RAG/resume evaluation scripts. The agent evaluator checks expected tool selection, routing, completion, and approval requirements.

Evaluation scores should be interpreted with their dataset, model/provider, run date, and method. Lightweight keyword-based checks are not comprehensive factual-accuracy benchmarks.

## Verified engineering results

**Verification snapshot: 9 December 2026**

The following GitHub Actions runs passed on the repository's merged `main` revision:

- [Unified AI verification run #78](https://github.com/Aravindchary18/GenAI-Projects/actions/runs/48306236931) — 72 backend tests, Python compilation, dependency consistency, Docker image builds, Compose configuration, and a complete Compose smoke test.
- [Live LangGraph/MCP agent run #4](https://github.com/Aravindchary18/GenAI-Projects/actions/runs/48295248919) — a real local `qwen2.5-coder:3b-instruct` model selected tools, executed two sequential MCP calls, generated a final synthesis, and persisted execution state in SQLite.

### End-to-end Compose smoke test

The Compose smoke test used real Qdrant and Ollama services and verified:
- FastAPI and Streamlit service availability.
- Authenticated upload of a synthetic PDF.
- Embedding generation and Qdrant storage.
- Dense/vector and BM25 hybrid retrieval.
- BGE reranking.
- A local-model answer reproducing the expected source reference `INV-TEST-1042`.
- Local Qwen3 resume analysis, skill-gap analysis, and roadmap generation against a synthetic resume.

### Verification boundaries

| Component | Status |
|---|---|
| Backend automated tests | 72 passed in the recorded CI run |
| Docker images and Compose configuration | Passed |
| Full Compose smoke test with real Qdrant and Ollama | Passed |
| Hybrid RAG and BGE reranking | Passed controlled end-to-end smoke test |
| Live local-model LangGraph/MCP execution | Passed; two sequential MCP calls and SQLite persistence |
| Resume analysis, skill-gap, roadmap | Passed local-model smoke test with synthetic resume |
| Gmail delivery | Not live-tested; OAuth not configured and no real email sent |
| Tavily live search | Not live-tested; API key not configured |
| Browser workflows | Limited public-page/PDF checks; YouTube playback not verified |
| Production-scale multi-user deployment | Not claimed; owner-scoped access and cross-owner rejection have automated coverage |

These are concrete CI checks, not claims of production deployment or broad model-accuracy performance.

## Repository layout

```text
Unified-AI/
├── backend/
│   ├── agents/          # LangGraph, agent state, MCP client and adapters
│   ├── services/        # RAG, retrieval, reranking, memory, approvals, APIs
│   ├── tools/           # Browser automation
│   ├── evals/           # Agent and RAG evaluation assets
│   ├── tests/           # Backend tests
│   └── mcp_server.py    # MCP server
├── frontend/            # Streamlit application
├── scripts/             # Compose verification utilities
├── docker-compose.yml
├── .env.example
└── README.md
```

## Engineering principles

- **Modular architecture:** separate LLM reasoning, graph orchestration, MCP communication, and service execution.
- **Reusable tools:** MCP tools call existing backend services rather than duplicating business logic.
- **Grounded generation:** retrieve and rerank document context before answering document questions.
- **Stateful workflows:** preserve graph state and checkpoints across execution.
- **Controlled side effects:** require explicit approval for sensitive Gmail operations.
- **Data isolation:** scope document operations to the authenticated owner.
- **Verifiability:** test core paths and distinguish automated coverage from live external integrations.

## Roadmap

- Expand retrieval evaluation with larger labelled datasets and ranking metrics.
- Improve agent observability, tracing, and failure recovery.
- Expand end-to-end testing for configured external integrations.
- Validate long-running graph resumption and multi-user deployment under realistic workloads.

## About this project

Unified AI Workspace is a hands-on exploration of **Applied AI Engineering, Generative AI, Retrieval-Augmented Generation, hybrid information retrieval, LLM agents, LangGraph orchestration, MCP tool integration, and AI workflow automation**.

It demonstrates the engineering behind a practical AI assistant: connecting models to retrieval, tools, APIs, persistence, and user-controlled actions—not simply prompting an LLM and displaying its response.

**Repository:** [Aravindchary18/GenAI-Projects](https://github.com/Aravindchary18/GenAI-Projects)  
**Project directory:** `Unified-AI/`
