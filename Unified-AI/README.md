# Unified AI — Enterprise Document Intelligence & Career Assistant

An end-to-end **Applied AI platform** combining advanced **Retrieval-Augmented Generation (RAG), hybrid search, cross-encoder reranking, LLM orchestration, and agentic web search**.

Built with FastAPI, LangChain, Qdrant, BM25, Sentence Transformers, and multiple LLM providers, the platform brings document intelligence, career analysis, and web research into one workspace.

## Key Features

- **Advanced RAG:** PDF ingestion, semantic chunking, vector retrieval, and context-grounded generation.
- **Hybrid Retrieval:** Combines Qdrant vector search with BM25 keyword search.
- **Cross-Encoder Reranking:** Uses `BAAI/bge-reranker-base` to improve retrieval relevance.
- **LLM Fallbacks:** BharatCode as the primary provider with local Ollama fallback for RAG generation.
- **Agentic Web Search:** LLM-powered agent with Tavily search tool integration.
- **Career Intelligence:** Resume analysis, job-description skill-gap analysis, and personalized career roadmaps.
- **Semantic Caching:** SQLite-backed cache for semantically similar web-search queries.
- **Streaming Responses:** FastAPI streaming for incremental LLM responses.
- **Containerized Architecture:** Docker Compose integration for backend, frontend, Qdrant, and Ollama.

## Architecture

```text
                   ┌──────────────────────┐
                   │   Streamlit Frontend │
                   └──────────┬───────────┘
                              │
                   ┌──────────▼───────────┐
                   │     FastAPI Backend  │
                   └──────────┬───────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
  ┌───────▼────────┐  ┌───────▼────────┐  ┌───────▼────────┐
  │  Document RAG  │  │ Career Mentor  │  │  Web Research  │
  └───────┬────────┘  └────────────────┘  └───────┬────────┘
          │                                       │
  ┌───────▼────────┐                     ┌────────▼────────┐
  │ PDF Extraction │                     │  LLM Agent      │
  │ & Chunking     │                     │  + Tavily Tool  │
  └───────┬────────┘                     └────────┬────────┘
          │                                       │
  ┌───────▼────────┐                     ┌────────▼────────┐
  │ MiniLM         │                     │ SQLite Semantic │
  │ Embeddings     │                     │ Cache           │
  └───────┬────────┘                     └─────────────────┘
          │
  ┌───────▼────────┐
  │ Qdrant + BM25  │
  │ Hybrid Search  │
  └───────┬────────┘
          │
  ┌───────▼────────┐
  │ Cross-Encoder  │
  │ Reranking      │
  └───────┬────────┘
          │
  ┌───────▼────────┐
  │ Relevant       │
  │ Context        │
  └───────┬────────┘
          │
  ┌───────▼────────┐
  │ LLM Generation │
  │ + Streaming    │
  └────────────────┘
```

## 1. Advanced RAG Pipeline

The document Q&A system uses a hybrid retrieval pipeline to retrieve relevant information from uploaded PDFs.

### Document Processing

1. Extract text from PDFs using `pdfplumber`.
2. Split extracted text using `RecursiveCharacterTextSplitter`.
3. Generate embeddings using `sentence-transformers/all-MiniLM-L6-v2`.
4. Store vectors and document metadata in Qdrant.

| Configuration | Value |
|---|---|
| Embedding model | `all-MiniLM-L6-v2` |
| Embedding dimensions | 384 |
| Chunk size | 500 characters |
| Chunk overlap | 100 characters |
| Vector database | Qdrant |
| Keyword retrieval | BM25 |

### Hybrid Retrieval & Reranking

The retrieval pipeline combines two complementary search methods:

- **Dense retrieval:** Qdrant vector similarity search retrieves semantically relevant chunks.
- **Sparse retrieval:** BM25 retrieves keyword-relevant chunks.
- **Reranking:** `BAAI/bge-reranker-base` scores retrieved candidates based on query-document relevance.
- **Context selection:** The top 5 reranked chunks are passed to the generation model.

Document-level filtering uses owner and document identifiers in Qdrant payloads.

### LLM Generation

- BharatCode is configured as the primary LLM provider.
- Local Ollama provides a fallback.
- LangChain's fallback mechanism handles provider failures.
- Responses are streamed through FastAPI's `StreamingResponse`.

Production LLM configuration:

```python
llm = bharath_llm.with_fallbacks([local_llm])
```

## 2. Agentic Web Research

A tool-using LLM agent performs web research through Tavily.

### Workflow

1. Receives a user research query.
2. Uses the web-search tool to retrieve external information.
3. Processes search results through the LLM.
4. Generates a response based on retrieved information.
5. Checks the semantic cache to reuse previously generated answers for sufficiently similar queries.

### Semantic Caching

SQLite stores cached queries, embeddings, and responses.

- Embeddings generated using `all-MiniLM-L6-v2`.
- Normalized embeddings are compared using dot-product similarity.
- Similarity threshold: `0.85`.
- Cache matches can avoid redundant LLM inference.

## 3. Career Intelligence

The Career Mentor module provides three AI-powered workflows.

### Resume Analysis

Extracts and evaluates:

- Technical and soft skills
- Experience and education
- Projects and strengths
- Weaknesses and improvement areas
- Resume score and recommendations

### Job Description Skill-Gap Analysis

Compares a resume against a target job description to identify:

- Matching skills
- Missing skills
- Skill gaps
- ATS-oriented feedback
- Recommended improvements and learning areas

### Personalized Career Roadmap

Generates a structured learning roadmap containing:

- Current skill assessment
- Foundation, intermediate, and job-ready phases
- Recommended projects
- Interview preparation
- Learning resources

## 4. Evaluation Results

The project includes lightweight evaluation scripts for RAG and web-agent workflows.

### RAG Evaluation

15 test cases evaluated using expected-keyword coverage.

| LLM Provider | Passed | Pass Rate |
|---|---:|---:|
| BharatCode | 11/15 | 73.33% |
| Ollama — Qwen2.5 Coder 3B | 6/15 | 40.00% |

### Web-Agent Evaluation

12 test cases evaluating tool invocation and expected-keyword coverage.

| Metric | BharatCode | Ollama — Qwen3 4B |
|---|---:|---:|
| Passed tests | 9/12 | 10/12 |
| Pass rate | 75.00% | 83.33% |
| Tool invocation rate | 83.33% | 100% |
| Expected-keyword coverage | 75.00% | 80.56% |
| Average latency | 22.71s | 26.79s |

**Evaluation notes:**
- These are lightweight functional and expected-keyword evaluations, not comprehensive factual-accuracy benchmarks.
- RAG pass rates measure expected-keyword coverage.
- Web-agent tests also evaluate whether the agent invokes its search tool.
- BharatCode web-agent tests `web_004` and `web_005` encountered provider HTTP 503 errors.
- Ollama web-agent tests `web_008` and `web_012` failed.

## 5. API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Backend health check |
| POST | `/upload` | Upload and process PDF documents |
| POST | `/chat` | Ask questions about uploaded documents |
| POST | `/websearch/search` | Perform agentic web research |
| POST | `/career_mentor/analyze` | Analyze a resume |
| POST | `/career_mentor/skill-gap` | Compare resume against a job description |
| POST | `/career_mentor/roadmap` | Generate a personalized career roadmap |

### Document ownership and authenticated access

The `/upload` and `/chat` endpoints require the `X-Assistant-Token` credential. The Streamlit UI also accepts a user-specific token. The backend maps authenticated tokens to stable owner IDs; it ignores arbitrary user-ID headers. The same identity scopes document upload, MCP listing/search and dense/BM25 retrieval.

For existing single-user deployments, keep `ASSISTANT_API_TOKEN` and optionally set a stable `ASSISTANT_OWNER_ID` (defaults to `local-user`). For multiple users, configure `ASSISTANT_API_TOKENS` as a JSON object mapping each random token (at least 32 characters) to a stable owner ID, for example `{"replace-with-a-random-token-of-32-or-more-chars":"user-a"}`. When this mapping is set, only its tokens are accepted. Keep token values in the backend environment or secret store; never place them in source control or logs.

Owner-less documents from older single-user data remain available only in single-user mode. In multi-user mode they are hidden until an administrator assigns ownership after verifying who owns them.

## 6. Technology Stack

| Category | Technologies |
|---|---|
| Languages | Python, SQL |
| Backend | FastAPI, Pydantic |
| Frontend | Streamlit |
| LLM Integration | LangChain, BharatCode, Ollama |
| Local LLMs | Qwen2.5 Coder 3B, Qwen3 4B |
| Vector Database | Qdrant |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 |
| Retrieval | Dense Vector Search, BM25 |
| Reranking | BAAI/bge-reranker-base |
| Web Search | Tavily |
| Caching | SQLite, Semantic Similarity |
| Document Processing | pdfplumber, RecursiveCharacterTextSplitter |
| Deployment | Docker, Docker Compose |

## 7. Project Structure

```text
Unified-AI/
│
├── backend/
│   ├── data/
│   ├── evals/
│   ├── routes/
│   │   └── upload.py
│   │
│   ├── services/
│   │   ├── agent_service.py
│   │   ├── bm25_service.py
│   │   ├── rag_service.py
│   │   ├── retrieval_service.py
│   │   ├── reranker_service.py
│   │   ├── resume_analysis_service.py
│   │   ├── skill_gap_service.py
│   │   ├── roadmap_service.py
│   │   └── streaming_service.py
│   │
│   ├── tools/
│   │   ├── web_search.py
│   │   └── voice.py
│   │
│   ├── main.py
│   └── requirements.txt
│
├── frontend/
│   └── streamlit_app.py
│
├── docker-compose.yml
└── README.md
```

## 8. Engineering Focus

This project explores practical engineering challenges in building LLM-powered applications:

- Designing hybrid retrieval pipelines instead of relying exclusively on vector similarity.
- Improving retrieved-context relevance through cross-encoder reranking.
- Integrating hosted and local LLM providers with fallback handling.
- Building tool-using agents for external information retrieval.
- Reducing repeated inference through semantic caching.
- Exposing AI workflows through structured REST APIs and streaming responses.
- Evaluating model behavior using repeatable test cases.

## 9. Agent Workflows and Integrations

The LangGraph assistant coordinates multi-step tasks using the available agent and specialist workflows. It discovers tools from the project's MCP server, validates tool availability and policy, and executes supported actions through MCP. Workflow state and checkpoints are persisted with SQLite so a task can be inspected and resumed.

The MCP server exposes document and memory tools alongside browser and Gmail integrations. Browser automation supports constrained public-site operations. Gmail can create drafts, while sending a draft requires explicit approval for that specific action. These integrations are also available through the existing authenticated API routes.

## 10. Installation

### Python

Use Python 3.11. From the `Unified-AI` directory, create and activate a virtual environment, then install the backend and frontend dependencies:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
```

Set `bharat_akey` and `TAVILY_AKEY` in the backend environment, along with an `ASSISTANT_API_TOKEN` of at least 32 characters. Start Qdrant and Ollama separately, and set `QDRANT_URL` if Qdrant is not available at the default local address. From `backend/`, start the API with `uvicorn main:app --host 127.0.0.1 --port 8000`. In another terminal, activate the same environment, set `ASSISTANT_API_TOKEN` and `FASTAPI_URL=http://127.0.0.1:8000`, then from `frontend/` run `streamlit run streamlit_app.py`. Open the local URL printed by Streamlit.

### Docker Compose

The existing `docker-compose.yml` builds and starts the FastAPI backend and Streamlit frontend, and starts Qdrant and Ollama using their published container images. It exposes the frontend at port `8501`, the API at `8000`, Qdrant at `6333`, and Ollama at `11434`. Qdrant and Ollama data are kept in the named `qdrant_data` and `ollama_data` volumes. The backend image installs the Python requirements and downloads `BAAI/bge-reranker-base` during its build.

Create `Unified-AI/.env` before starting Compose. Compose passes this file to both the backend and frontend. At minimum, configure the BharatCode key, Tavily key, and a random assistant token of at least 32 characters:

```dotenv
bharat_akey=your_bharatcode_api_key
TAVILY_AKEY=your_tavily_api_key
ASSISTANT_API_TOKEN=replace_with_a_random_token_at_least_32_characters
```

You can also set `ASSISTANT_OWNER_ID` for a stable single-user identity, or `ASSISTANT_API_TOKENS` to configure multiple token-to-owner mappings. Keep real credentials out of source control. From the `Unified-AI` directory, start the services with:

```bash
docker compose up --build -d
```

The backend uses Ollama models `qwen2.5-coder:3b-instruct` and `qwen3:4b`. After the Ollama container is running, fetch both models into its persistent volume:

```bash
docker compose exec ollama ollama pull qwen2.5-coder:3b-instruct
docker compose exec ollama ollama pull qwen3:4b
```

Then open [http://localhost:8501](http://localhost:8501). The API is available at [http://localhost:8000](http://localhost:8000), and Qdrant's HTTP endpoint at [http://localhost:6333](http://localhost:6333). Use `docker compose logs -f backend` to follow backend startup logs.

---

**Built as a hands-on Applied AI engineering project focused on RAG systems, LLM applications, retrieval pipelines, and agentic workflows.**
