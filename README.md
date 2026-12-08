# GenAI Projects

A portfolio of practical AI and Generative AI engineering projects.

## Featured project — Unified AI Workspace

**A personal AI workspace combining document intelligence, hybrid RAG, LLM agents, MCP tool integration, and approval-controlled automation.**

The application brings document Q&A, web research, persistent memory, browser tools, Gmail workflows, and career assistance into one interface.

### Core engineering capabilities

- Multi-document PDF question answering.
- Dense vector retrieval with Qdrant and sparse keyword retrieval with BM25.
- Hybrid retrieval and BGE cross-encoder reranking.
- LangGraph orchestration and sequential LLM tool calling.
- MCP client/server integration for reusable tools.
- Authenticated document ownership and cross-user isolation.
- Gmail draft sending guarded by explicit approval.
- FastAPI backend and Streamlit frontend.
- SQLite persistence and Docker Compose services.

### Start here

- [Unified AI documentation](Unified-AI/README.md) — architecture, setup, environment variables, run commands, and tests.
- [Unified AI source code](Unified-AI/)

### Windows quick start

From PowerShell, run `cd Unified-AI`, `Set-ExecutionPolicy -Scope Process Bypass`, `./install.ps1`, then `./start.ps1`. The native launcher runs the backend and Streamlit frontend on Windows and uses a persistent Qdrant service container. See the [Windows setup and verification notes](Unified-AI/README.md#windows-installation-and-launch) for prerequisites, model storage, credentials, and troubleshooting.

### Technology stack

Python · FastAPI · Streamlit · LangChain · LangGraph · MCP · Qdrant · BM25 · Sentence Transformers · BGE Reranker · SQLite · Playwright · Docker Compose

> Some capabilities require local services and/or API credentials. The README distinguishes automated tests from integrations that require live external services.
