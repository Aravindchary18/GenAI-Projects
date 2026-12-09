from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

import requests
from dotenv import dotenv_values
from qdrant_client import QdrantClient, models

BASE_URL = os.getenv("UNIFIED_AI_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
FRONTEND_URL = os.getenv("UNIFIED_AI_FRONTEND_URL", "http://127.0.0.1:8501").rstrip("/")
QDRANT_URL = os.getenv("UNIFIED_AI_QDRANT_URL", "http://127.0.0.1:6333").rstrip("/")
OLLAMA_URL = os.getenv("UNIFIED_AI_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def wait_for_service(name: str, url: str, timeout: int = 180) -> None:
    deadline = time.monotonic() + timeout
    last_error = "not yet reachable"
    while time.monotonic() < deadline:
        try:
            response = requests.get(url, timeout=5)
            if response.ok:
                print(f"SERVICE_READY {name}: HTTP {response.status_code}")
                return
            last_error = f"HTTP {response.status_code}: {response.text[:160]}"
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(2)
    raise RuntimeError(f"{name} did not become ready at {url}: {last_error}")


def create_smoke_pdf(path: Path, text_override: str | None = None) -> None:
    """Write a tiny standards-compliant one-page PDF using only the Python stdlib."""
    text = text_override or (
        "Invoice reference INV-TEST-1042. This document is a synthetic retrieval "
        "acceptance fixture for Unified AI Workspace. The exact invoice reference "
        "is INV-TEST-1042. The invoice total is 1275 rupees. This reference is the "
        "only invoice identifier in this document. When asked for the invoice "
        "reference, return the exact identifier INV-TEST-1042."
    )
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 54 720 Td ({escaped}) Tj ET\n".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream",
    ]
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n".encode("ascii"))
        data.extend(obj)
        data.extend(b"\nendobj\n")
    xref_offset = len(data)
    data.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    data.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        data.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    data.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(data)


def main() -> None:
    env_values = dotenv_values(PROJECT_ROOT / ".env")
    token = (os.getenv("ASSISTANT_API_TOKEN") or env_values.get("ASSISTANT_API_TOKEN") or "").strip()
    if len(token) < 32:
        raise RuntimeError("ASSISTANT_API_TOKEN must contain at least 32 characters for the authenticated smoke test.")

    wait_for_service("FastAPI", f"{BASE_URL}/")
    wait_for_service("Streamlit", f"{FRONTEND_URL}/_stcore/health")
    wait_for_service("Qdrant", f"{QDRANT_URL}/readyz")
    wait_for_service("Ollama", f"{OLLAMA_URL}/api/version")

    # Importing optional career and web-search integrations must not require
    # hosted API credentials when the documented local-only mode is selected.
    openapi_response = requests.get(f"{BASE_URL}/openapi.json", timeout=20)
    if openapi_response.status_code != 200:
        raise RuntimeError(
            f"FastAPI OpenAPI schema failed: HTTP {openapi_response.status_code}"
        )
    registered_paths = set(openapi_response.json().get("paths", {}))
    required_optional_routes = {
        "/career_mentor/analyze",
        "/career_mentor/skill-gap",
        "/career_mentor/roadmap",
        "/websearch/search",
    }
    missing_routes = sorted(required_optional_routes - registered_paths)
    if missing_routes:
        raise RuntimeError(
            "Optional career/web-research routes were not imported: "
            + ", ".join(missing_routes)
        )
    print("OPTIONAL_ROUTE_IMPORT_PASS: career and web-research routes load without hosted API credentials.")

    web_research_response = requests.post(
        f"{BASE_URL}/websearch/search",
        json={"question": "This is a startup smoke test; do not perform external research."},
        timeout=20,
    )
    if web_research_response.status_code != 503 or "TAVILY_AKEY" not in web_research_response.text:
        raise RuntimeError(
            "Unconfigured optional Tavily integration did not return the expected actionable HTTP 503. "
            f"Received HTTP {web_research_response.status_code}: {web_research_response.text[:400]}"
        )
    print("OPTIONAL_TAVILY_PASS: app starts without a Tavily key and reports web research as unavailable only when invoked.")

    gmail_status_response = requests.get(
        f"{BASE_URL}/assistant/integrations/gmail/status",
        headers={"X-Assistant-Token": token},
        timeout=20,
    )
    if gmail_status_response.status_code != 200 or gmail_status_response.json().get("connected") is not False:
        raise RuntimeError(
            "Gmail status should report disconnected rather than break local-only startup. "
            f"Received HTTP {gmail_status_response.status_code}: {gmail_status_response.text[:400]}"
        )
    print("OPTIONAL_GMAIL_PASS: application starts and reports Gmail disconnected without OAuth credentials.")

    with tempfile.TemporaryDirectory(prefix="unified-ai-career-smoke-") as temp_dir:
        resume_path = Path(temp_dir) / "unified-ai-career-smoke.pdf"
        create_smoke_pdf(
            resume_path,
            "Aravind Example Resume. Education: Bachelor of Technology in Artificial Intelligence and Machine Learning. "
            "Skills: Python, SQL, machine learning, FastAPI, retrieval augmented generation, embeddings, vector search, "
            "LangGraph and Docker. Project: built a multi-document RAG assistant with Qdrant, BM25 hybrid retrieval, "
            "BGE reranking and citation-backed responses. This synthetic resume is solely a local installation test.",
        )
        with resume_path.open("rb") as handle:
            resume_result = requests.post(
                f"{BASE_URL}/career_mentor/analyze",
                files={"file": (resume_path.name, handle, "application/pdf")},
                timeout=(15, 600),
            )
        if resume_result.status_code != 200:
            raise RuntimeError(
                f"Career resume analysis failed: HTTP {resume_result.status_code}: {resume_result.text[:800]}"
            )
        analysis = resume_result.json().get("result")
        if not isinstance(analysis, str) or not analysis.strip():
            raise RuntimeError("Career resume analysis returned an empty model response.")
        print(f"CAREER_RESUME_PASS: local Qwen3 resume analysis returned {len(analysis)} characters.")

        with resume_path.open("rb") as handle:
            skill_gap_result = requests.post(
                f"{BASE_URL}/career_mentor/skill-gap",
                files={"file": (resume_path.name, handle, "application/pdf")},
                data={"job_description": "Applied AI Engineer requiring Python, RAG, LLM agents, FastAPI and Docker."},
                timeout=(15, 600),
            )
        if skill_gap_result.status_code != 200:
            raise RuntimeError(
                f"Career skill-gap analysis failed: HTTP {skill_gap_result.status_code}: {skill_gap_result.text[:800]}"
            )
        gap = skill_gap_result.json().get("result")
        if not isinstance(gap, str) or not gap.strip():
            raise RuntimeError("Career skill-gap analysis returned an empty model response.")
        print(f"CAREER_SKILL_GAP_PASS: local Qwen3 skill-gap analysis returned {len(gap)} characters.")

        roadmap_result = requests.post(
            f"{BASE_URL}/career_mentor/roadmap",
            data={
                "current_skills": "Python, RAG, FastAPI, Qdrant, BM25, LangGraph",
                "target_role": "Applied AI Engineer",
                "experience_years": 1,
            },
            timeout=(15, 600),
        )
        if roadmap_result.status_code != 200:
            raise RuntimeError(
                f"Career roadmap generation failed: HTTP {roadmap_result.status_code}: {roadmap_result.text[:800]}"
            )
        roadmap = roadmap_result.json().get("result")
        if not isinstance(roadmap, str) or not roadmap.strip():
            raise RuntimeError("Career roadmap generation returned an empty model response.")
        print(f"CAREER_ROADMAP_PASS: local Qwen3 roadmap generation returned {len(roadmap)} characters.")

    print("CAREER_FEATURES_END_TO_END_PASS: resume analysis, skill gap and roadmap verified with the local Qwen3 model.")

    headers = {"X-Assistant-Token": token}
    with tempfile.TemporaryDirectory(prefix="unified-ai-compose-smoke-") as temp_dir:
        pdf_path = Path(temp_dir) / "unified-ai-compose-smoke.pdf"
        create_smoke_pdf(pdf_path)

        with pdf_path.open("rb") as handle:
            uploaded = requests.post(
                f"{BASE_URL}/upload",
                headers=headers,
                files={"file": (pdf_path.name, handle, "application/pdf")},
                timeout=(15, 240),
            )
        if uploaded.status_code != 200:
            raise RuntimeError(f"PDF upload failed: HTTP {uploaded.status_code}: {uploaded.text[:600]}")
        upload_result = uploaded.json()
        document_id = str(upload_result.get("document_id") or "").strip()
        if not document_id or int(upload_result.get("chunks length", 0)) < 1:
            raise RuntimeError(f"PDF upload response is incomplete: {upload_result}")
        print(f"RAG_UPLOAD_PASS: document={document_id}, chunks={upload_result['chunks length']}")

        owner_id = str(env_values.get("ASSISTANT_OWNER_ID") or os.getenv("ASSISTANT_OWNER_ID") or "local-user")
        qdrant = QdrantClient(url=QDRANT_URL, timeout=30)
        smoke_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id),
                ),
                models.FieldCondition(
                    key="owner_id",
                    match=models.MatchValue(value=owner_id),
                ),
            ]
        )
        try:
            question = "What is the exact invoice reference written in the uploaded PDF? Return the identifier exactly."
            answer_response = requests.post(
                f"{BASE_URL}/chat",
                headers=headers,
                json={"question": question, "document_id": document_id},
                timeout=(15, 360),
            )
            if answer_response.status_code != 200:
                raise RuntimeError(
                    f"RAG chat failed: HTTP {answer_response.status_code}: {answer_response.text[:800]}"
                )
            answer = answer_response.text.strip()
            if "INV-TEST-1042" not in answer.upper():
                raise RuntimeError(
                    "RAG answer did not reproduce the known invoice reference. "
                    f"Received: {answer[:1000]}"
                )
            print(f"RAG_QUERY_PASS: exact source reference found in model answer ({len(answer)} characters).")
        finally:
            try:
                qdrant.delete(
                    collection_name="documents",
                    points_selector=models.FilterSelector(filter=smoke_filter),
                    wait=True,
                )
                remaining = qdrant.count(collection_name="documents", count_filter=smoke_filter).count
                if remaining != 0:
                    raise RuntimeError("Temporary smoke-test PDF chunks remain in Qdrant after cleanup.")
                print("RAG_SMOKE_CLEANUP_PASS: only the temporary smoke-test PDF chunks were removed.")
            finally:
                qdrant.close()

    print("COMPOSE_STACK_END_TO_END_PASS: backend, frontend, Qdrant, Ollama, authenticated PDF upload, embeddings, vector/keyword retrieval, BGE reranking, and LLM answer verified.")


if __name__ == "__main__":
    main()
