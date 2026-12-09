# Unified AI Workspace

**An LLM-driven personal AI assistant powered by LangGraph and MCP.**

Unified AI Workspace brings document intelligence, web research, persistent memory, browser automation, and Gmail operations into one assistant. Users interact through natural language, while the LLM determines which tools are needed and LangGraph manages their execution.

The project focuses on building an extensible agent architecture that separates reasoning, workflow orchestration, tool interoperability, and service execution.

---

## Overview

For Windows users, follow [Windows installation and launch](#windows-installation-and-launch). The PowerShell scripts are the simplest local workflow. Docker Compose remains available for a fully containerized setup.

Traditional AI applications often implement individual capabilities as separate workflows. Unified AI Workspace takes a different approach: a single assistant can understand a request, select the appropriate tools, execute multiple operations, inspect their results, and formulate a response.

For example, a user can ask the assistant to research a topic, inspect uploaded documents, remember information, open websites, or prepare an email without manually selecting individual tools.

The system uses:

- **LangGraph** for stateful agent orchestration.
- **LLM tool calling** for dynamic tool selection and decision-making.
- **MCP (Model Context Protocol)** for standardized tool integration.
- **FastAPI** for backend APIs.
- **SQLite** for persistent application data and graph checkpointing.

## Key Capabilities

### 1. Document Intelligence
- PDF document processing and question answering.
- Retrieval-Augmented Generation (RAG).
- Multi-document retrieval capabilities.
- Dense vector retrieval using Qdrant.
- BM25 keyword retrieval.
- Hybrid retrieval and reranking.

### 2. Web Research
- Fresh web research through Tavily.
- Retrieval of external information.
- Research results returned to the assistant for further reasoning.

### 3. Persistent Personal Memory
- Save user information.
- Retrieve stored memories.
- Update existing memories.
- Delete memories.
- SQLite-backed persistence.

### 4. Browser Automation
- Open public websites.
- Play YouTube videos.
- Download public PDF files.
- Fill public form fields.

Form submission is not performed automatically.

### 5. Gmail Integration
- Create Gmail drafts.
- Send drafts through an approval-controlled workflow.
- Validate approval against the exact pending tool call and draft.

Email sending is not permitted without the required approval.

### 6. Career Assistance
- Resume analysis.
- Skill-gap identification.
- Career roadmap generation.

These capabilities reuse the existing backend services.

---

## Architecture

The system follows an LLM-driven agent architecture.

```text
                   USER
                     |
                     v
            Natural Language Request
                     |
                     v
               ASSISTANT LLM
                     |
              Tool Selection
                     |
                     v
              LANGGRAPH AGENT
                     |
              Workflow Routing
                     |
                     v
              MCP TOOL ADAPTER
                     |
                     v
                 MCP CLIENT
                     |
                     v
                 MCP SERVER
                     |
          +----------+----------+
          |          |          |
          v          v          v
       Document    Research   Memory
       Services    Services   Services
          |
          +----------+----------+
                     |
          +----------+----------+
          |                     |
          v                     v
     Browser Tools         Gmail Tools
          |                     |
          |               Approval Gate
          |                     |
          |                     v
          |                 Gmail Send
          |
          v
       Tool Results
          |
          v
       LANGGRAPH
          |
          v
       ASSISTANT LLM
          |
          v
       FINAL RESPONSE
```

### How It Works

1. The user submits a natural-language request.
2. The assistant LLM interprets the request and selects an appropriate tool.
3. LangGraph manages the execution workflow and shared state.
4. The MCP adapter exposes and validates tool calls.
5. The MCP client communicates with the MCP server.
6. The MCP server invokes the corresponding existing backend service.
7. The tool result returns to the assistant.
8. The LLM evaluates the result and decides whether another tool call is necessary.
9. The assistant generates the final response.

This supports sequential tool execution rather than relying on a fixed, predefined workflow for every request.

---

## LangGraph Orchestration

LangGraph manages the assistant's execution lifecycle.

Its responsibilities include:

- Maintaining shared assistant state.
- Invoking the assistant LLM.
- Routing between LLM and tool execution nodes.
- Supporting sequential tool calls.
- Returning tool results to the LLM.
- Handling execution errors.
- Managing Gmail approval workflows.
- Persisting graph checkpoints.

The implementation supports a bounded execution loop:

| Configuration | Limit |
|---|---:|
| Maximum LLM turns | 12 |
| Maximum tool calls | 16 |
| Tool calls per assistant turn | 1 |

The graph also retains a legacy specialist workflow for structured automation requests.

### Important Graph Files

| File | Responsibility |
|---|---|
| `agents/graph.py` | Graph construction, routing, invocation, resumption, checkpointing |
| `agents/llm_nodes.py` | LLM execution, tool selection, routing, tool execution |
| `agents/state.py` | Shared assistant state |
| `agents/nodes.py` | Workflow nodes |
| `agents/specialists.py` | Specialist workflows |
| `agents/tool_registry.py` | Tool registry |
| `agents/mcp_tool_adapter.py` | LLM-facing MCP tool interface |
| `agents/mcp_client.py` | MCP client implementation |

---

## MCP Integration

The project uses the official MCP Python SDK v2.

MCP separates the assistant's tool-selection logic from the actual implementation of individual tools.

### MCP Components

**MCP Server — `backend/mcp_server.py`**

Exposes the assistant's available tools and connects them to existing backend services.

**MCP Client — `backend/agents/mcp_client.py`**

Handles MCP communication, tool discovery, input schemas, and tool execution.

**MCP Tool Adapter — `backend/agents/mcp_tool_adapter.py`**

Connects the LLM-facing tool interface to MCP execution.

### Exposed Tool Interfaces

| Tool | Purpose |
|---|---|
| `list_uploaded_documents` | List uploaded documents |
| `search_uploaded_documents` | Search uploaded documents |
| `research_web_fresh` | Perform fresh web research |
| `remember_user_fact` | Store a user fact |
| `search_user_memory` | Retrieve stored memories |
| `update_user_memory` | Update a stored memory |
| `forget_user_memory` | Delete a stored memory |
| `open_public_website` | Open a public website |
| `play_youtube_video` | Play a YouTube video |
| `download_public_pdf` | Download a public PDF |
| `fill_public_form_fields` | Fill public form fields |
| `create_gmail_draft` | Create a Gmail draft |
| `send_gmail_draft_after_approval` | Send an approved Gmail draft |

The MCP server is designed to reuse existing project services instead of duplicating their implementations.

---

## Human-in-the-Loop Gmail Approval

Email sending is treated as a sensitive operation.

The assistant cannot simply select the Gmail sending tool and execute it immediately.

The approval workflow is:

1. The LLM requests a Gmail send operation.
2. LangGraph detects the sensitive tool call.
3. The graph routes execution to the approval workflow.
4. An approval record is prepared.
5. The user reviews and approves or rejects the operation.
6. The graph resumes after approval.
7. The execution layer validates the approval against the exact tool call and draft.
8. Only a matching approved operation can proceed.

The system also prevents:
- Sending without approval.
- Executing rejected requests.
- Reusing approval for a different draft.
- Executing a tool call with mismatched approval information.

---

## Persistence

SQLite is used for application persistence.

The project includes persistence for:

- Assistant-related data.
- Personal memory.
- Approval records.
- LangGraph execution checkpoints.

The LangGraph SQLite checkpointer supports saving and restoring graph execution state.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Frontend | Streamlit |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| Tool interoperability | MCP Python SDK v2 |
| Vector database | Qdrant |
| Keyword retrieval | BM25 |
| Embeddings | Sentence Transformers |
| Reranking | BAAI/bge-reranker-base |
| Web research | Tavily |
| Browser automation | Playwright |
| Persistence | SQLite |
| Email integration | Gmail API |
| Graph checkpointing | LangGraph SQLite Checkpointer |
| Deployment | Docker / Docker Compose |

---

## Project Structure

```text
Unified-AI/
│
├── backend/
│   │
│   ├── agents/
│   │   ├── graph.py
│   │   ├── llm_nodes.py
│   │   ├── mcp_client.py
│   │   ├── mcp_tool_adapter.py
│   │   ├── nodes.py
│   │   ├── specialists.py
│   │   ├── state.py
│   │   └── tool_registry.py
│   │
│   ├── services/
│   │   ├── agent_service.py
│   │   ├── approval_service.py
│   │   ├── assistant_llm.py
│   │   ├── assistant_store.py
│   │   ├── bm25_service.py
│   │   ├── cache_service.py
│   │   ├── embedding_service.py
│   │   ├── fresh_research_service.py
│   │   ├── gmail_service.py
│   │   ├── hybrid_retrieval_service.py
│   │   ├── memory_service.py
│   │   ├── rag_service.py
│   │   ├── reranker_service.py
│   │   ├── retrieval_service.py
│   │   ├── roadmap_service.py
│   │   ├── skill_gap_service.py
│   │   └── streaming_service.py
│   │
│   ├── tools/
│   │   └── browser_tools.py
│   │
│   ├── evals/
│   │   ├── results/
│   │   ├── tests/
│   │   ├── agent_evaluator.py
│   │   ├── agent_tasks.jsonl
│   │   ├── rag_evaluation.py
│   │   └── resume_evaluation.py
│   │
│   ├── mcp_server.py
│   └── tests/
│
└── README.md
```

---

## Installation

### Windows installation and launch

Requirements: Windows 10/11, PowerShell 5.1 or PowerShell 7, Python 3.11+, Docker Desktop (used only to host the Qdrant database service), and Ollama. The installer installs Ollama with the official `Ollama.Ollama` winget package when it is missing. Keep at least 12 GB free for Python/PyTorch dependencies and the configured models. The configured models are `qwen2.5-coder:3b-instruct` (workspace chat and agent workflows), `qwen3:4b` (career mentor, skill-gap and roadmap), `sentence-transformers/all-MiniLM-L6-v2` (embeddings), and `BAAI/bge-reranker-base` (reranking). First installation downloads these models; later runs reuse them.

From the repository root:

```powershell
cd Unified-AI
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1
.\start.ps1
```

Open `http://127.0.0.1:8501`. The backend is at `http://127.0.0.1:8000`. The launcher starts Qdrant in a named Docker volume so documents survive restarts, starts Ollama if needed, then launches FastAPI and Streamlit. `.\stop.ps1` stops only processes recorded as started by this project; it leaves Qdrant's named data volume intact. `.env` is created from the example only if missing; existing settings are preserved, and a blank API token is filled with a generated local secret. To prepare dependencies and local services without downloading model weights, use `.\install.ps1 -SkipModelDownloads`.

Set `TAVILY_AKEY` only for fresh web research. Gmail OAuth needs a configured OAuth client and a user authorization flow; sending remains gated by approval. The installer generates a random local `ASSISTANT_API_TOKEN` if it is blank; `ASSISTANT_OWNER_ID` selects the local data owner. Hosted BharatCode credentials are optional; local Ollama is selected when no hosted key is configured. Missing credentials affect only the dependent feature.

Troubleshooting:

- **Python not found:** install Python 3.11+ from python.org and ensure the Python launcher or `python` is on `PATH`.
- **Docker unavailable / Qdrant timeout:** start Docker Desktop with Linux containers enabled, then rerun `.\start.ps1`; inspect `docker logs unified-ai-qdrant`.
- **Ollama timeout:** open Ollama or run `ollama serve`, then check `ollama list` and the `.run\ollama.err.log` file.
- **Backend/frontend port in use:** close the process already listening on 8000/8501 and rerun the launcher. Existing unrelated processes are not terminated.
- **Model download failure:** confirm internet access and free disk space, then rerun `.\install.ps1`; cached model downloads are reused.
- **Python install failure:** inspect the first pip error, rerun `.\install.ps1`, and run `.\.venv\Scripts\python.exe -m pip check`.
- **Browser install failure:** run `.\.venv\Scripts\python.exe -m playwright install chromium` and inspect the reported missing Windows runtime dependencies.

### Prerequisites

- Python 3.11
- Docker Desktop or Docker Engine with the Compose plugin
- API credentials for any hosted services you intend to use

From the repository root:

```bash
cd Unified-AI
```

Create the local environment file:

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

**macOS/Linux**
```bash
cp .env.example .env
```

Edit `.env`. Set a random `ASSISTANT_API_TOKEN` of at least 32 characters. Add the BharatCode and Tavily keys for their respective features. Never commit the real `.env` file.

### Option A — Run the complete application with Docker Compose

From `Unified-AI/`:

```bash
docker compose up --build -d
```

Compose starts FastAPI, Streamlit, Qdrant, and Ollama. It configures the backend to use the Docker service addresses `http://qdrant:6333` and `http://ollama:11434`, plus a persistent named volume for SQLite databases.

Pull both local models after Ollama starts. Qwen 2.5 powers workspace chat and the LangGraph agent; Qwen3 powers the career mentor, skill-gap and roadmap endpoints:

```bash
docker compose exec ollama ollama pull qwen2.5-coder:3b-instruct
docker compose exec ollama ollama pull qwen3:4b
```

Open [http://localhost:8501](http://localhost:8501). The API health endpoint is [http://localhost:8000/](http://localhost:8000/).

After the model download completes, run the end-to-end stack check from `Unified-AI/`:

```powershell
python scripts/verify_compose_stack.py
```

The check verifies FastAPI, Streamlit, Qdrant and Ollama; uploads a temporary synthetic PDF through the authenticated API; exercises embeddings, hybrid vector/BM25 retrieval, BGE reranking and a real local-model answer; then removes only that temporary PDF's Qdrant chunks. It does not send email or alter user documents.

View backend logs:

```bash
docker compose logs -f backend
```

### Option B — Run FastAPI and Streamlit with local Python

Create and activate an environment from `Unified-AI/`:

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
source .venv/bin/activate
```

Install the backend and frontend dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
python -m playwright install chromium
```

Start Qdrant and Ollama (for example, using the Compose services only):

```bash
docker compose up -d qdrant ollama
```

For native Python runs, `QDRANT_URL` and `OLLAMA_BASE_URL` must point to `http://localhost` endpoints. The supplied `.env.example` already sets these values. The backend loads `Unified-AI/.env` before importing client modules.

In terminal 1:

```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000
```

In terminal 2, activate the same environment and run:

```bash
cd frontend
streamlit run streamlit_app.py
```

Open the local URL printed by Streamlit.

### External integrations

Qdrant is required for document upload and retrieval. Ollama is used as the local LLM fallback. Hosted LLM, Tavily, and Gmail workflows require their respective credentials and configuration. Browser automation additionally requires the Playwright browser binary. Application startup and offline tests do not prove that these external integrations are connected.

---

## Testing

Run from `Unified-AI/backend/` after installing the backend requirements:

```bash
python -m compileall -q .
python -m unittest discover -s evals/tests -v
python -m pip check
```

The tests cover agent orchestration, MCP tool discovery and calls, memory and approval workflows, authenticated document ownership, multi-document retrieval, and upload failure/cleanup handling.

Tests use mocks or in-memory Qdrant fixtures where appropriate. They do not send real Gmail messages or require a live LLM provider. Validate full integration behaviour separately with the required services and credentials.

---

## Evaluation

Repeatable evaluation datasets and runners are stored under `backend/evals/`. The agent evaluator checks recorded workflow results against expected tool selection, routing, completion, approval requirements, and configured criteria. Retrieval tests cover dense and BM25 retrieval with owner-scoped filtering.

Do not interpret lightweight expected-keyword evaluation scores as comprehensive factual-accuracy benchmarks. Report model/provider, dataset size, run date, and evaluation method with any results.

---

## Design Principles

1. **Separation of concerns:** LLM reasoning, graph orchestration, MCP communication, and service execution remain separate.
2. **Reusable services:** Agent tools reuse existing backend capabilities rather than duplicating them.
3. **Dynamic tool selection:** The LLM selects tools based on the current request.
4. **Stateful execution:** LangGraph maintains execution state and SQLite checkpoints.
5. **Controlled side effects:** Sensitive Gmail actions require explicit approval.
6. **Tenant isolation:** Document listing and retrieval are scoped to authenticated ownership.
7. **Testability:** Agent routing, error handling, isolation, and approval behaviour have dedicated tests.

---

## Current Development Status

Implemented components include LangGraph orchestration, the MCP client/server and adapter, sequential tool execution, approval-controlled Gmail operations, SQLite persistence/checkpointing, hybrid multi-document retrieval, authenticated document ownership, and FastAPI/Streamlit interfaces.

### CI verification snapshot — 9 December 2026

The following checks passed on the merged `main` revision:

- [Unified AI verification run #78](https://github.com/Aravindchary18/GenAI-Projects/actions/runs/48306236931): 72 backend tests, Python compilation, dependency consistency, Docker image builds, Compose configuration, and a complete Compose smoke test.
- [Windows installer run #14](https://github.com/Aravindchary18/GenAI-Projects/actions/runs/48306236938): the README PowerShell installer completed; the launcher started FastAPI and Streamlit headlessly; API routes and optional-integration behaviour passed against disposable Qdrant/Ollama health stubs.
- [Live LangGraph/MCP agent run #4](https://github.com/Aravindchary18/GenAI-Projects/actions/runs/48295248919): the real local `qwen2.5-coder:3b-instruct` model selected tools, executed two sequential MCP calls, produced a final synthesis, and persisted state in SQLite with no reported errors.

The Compose smoke test used real Qdrant and Ollama services. It verified FastAPI, Streamlit, Qdrant and Ollama health; authenticated upload of a synthetic PDF; embeddings; dense/vector and BM25 hybrid retrieval; BGE reranking; and a local-model answer containing the exact source reference `INV-TEST-1042`. It removed only the temporary smoke-test chunks afterwards. The same run exercised local Qwen3 resume analysis, skill-gap analysis and roadmap generation against a synthetic resume.

| Area | Verification state | Evidence / limitation |
|---|---|---|
| Windows installation and launch | CI passed | The actual PowerShell installer and start scripts ran on a clean Windows runner. Docker/Ollama were disposable service stubs for this test; it is not a claim that every Windows machine has compatible drivers or local model weights. |
| Docker / Compose | CI passed | Backend and frontend images built; Compose configuration validated; the full application stack started with real Qdrant and Ollama services. |
| RAG / hybrid retrieval / reranking | End-to-end smoke test passed | A synthetic one-page PDF was uploaded and queried through the running app. Dense/vector retrieval, BM25 hybrid retrieval, BGE reranking and exact source-reference reproduction passed. This is a controlled smoke test, not a broad retrieval-accuracy benchmark. |
| Career workflows | Live local-model smoke test passed | Qwen3 resume analysis, skill-gap analysis and roadmap generation returned non-empty results for a synthetic resume. |
| Backend / agent / MCP / persistence | Automated and live-agent checks passed | 72 backend tests passed. Separate live CI used the real local Qwen2.5-Coder model for LangGraph tool selection, two sequential MCP calls, final synthesis and SQLite persistence. Tests also cover memory CRUD, approval pause/resume, checkpoint persistence, upload cleanup and owner filtering. |
| Streamed tenant identity | Regression test passed | RAG streaming is exercised across separate execution contexts; each iteration and eager retrieval receive the authenticated owner identity. |
| Gmail | Not live connected | Approval-gate and message-validation tests passed, but OAuth credentials were not provided and no real email was sent. |
| Tavily web research | Not live connected | The optional route loads without a key and returns an actionable configuration error when invoked. A live search was not claimed. |
| Browser / Playwright | Limited public-workflow checks | Public-page interactions and a PDF download were exercised in the documented test environment. YouTube playback was not verified; private URL rejection has automated coverage. |
| Multi-user deployment | Partially verified | Owner-scoped retrieval and cross-owner rejection have automated coverage. The Compose smoke test verifies an authenticated single-owner request, not a multi-user production deployment. |

These checks demonstrate the specific paths exercised by CI. They do not prove live Gmail delivery, live Tavily search, YouTube playback, broad model accuracy, or production deployment readiness.

---

## Future Improvements

- Expand end-to-end tests against configured external services.
- Improve retrieval evaluation datasets and reporting.
- Strengthen tool execution observability and recovery.
- Validate persistent graph resumption across real sessions.
- Continue deployment and production-readiness checks.

---

## Project Goal

Unified AI Workspace aims to provide a unified personal AI assistant that understands user intent, coordinates tools through LangGraph and MCP, retrieves information from private documents, and executes useful workflows while keeping sensitive actions under user control.
