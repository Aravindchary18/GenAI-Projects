from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def main() -> int:
    os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    os.environ.setdefault("ASSISTANT_OWNER_ID", "live-agent-ci")

    with tempfile.TemporaryDirectory(prefix="unified-ai-live-agent-") as temporary:
        database = str(Path(temporary) / "assistant.sqlite3")
        os.environ["UNIFIED_AI_DB_PATH"] = database
        os.environ["UNIFIED_AI_CACHE_DB_PATH"] = str(Path(temporary) / "cache.sqlite3")

        from agents.graph import invoke_assistant
        from services.memory_service import list_memories

        request = (
            "Remember and store this preference using your remember_user_fact MCP tool: "
            "my preferred editor is VS Code. Use category 'preference', memory_key "
            "'preferred_editor', and memory_value 'VS Code'. After that tool succeeds, "
            "use your search_user_memory MCP tool with query 'preferred_editor' to retrieve "
            "the saved fact. You must call both tools sequentially, inspect both tool results, "
            "and only then tell me the preferred editor. Do not claim either action succeeded "
            "without its MCP result."
        )

        result = invoke_assistant(
            request,
            owner_id=os.environ["ASSISTANT_OWNER_ID"],
        )

        history = result.get("tool_history") or []
        names = [str(item.get("tool_name") or "") for item in history]
        failed = [item for item in history if item.get("status") != "success"]

        print(json.dumps({
            "task_status": result.get("task_status"),
            "tool_history": history,
            "final_response": result.get("final_response"),
            "errors": result.get("errors") or [],
        }, ensure_ascii=False, indent=2, default=str))

        required = ["remember_user_fact", "search_user_memory"]
        for tool_name in required:
            if tool_name not in names:
                raise RuntimeError(f"The real LLM/LangGraph flow did not call required MCP tool: {tool_name}.")
        if failed:
            raise RuntimeError(f"One or more live MCP tools failed: {failed}")
        if result.get("task_status") != "completed":
            raise RuntimeError(f"Live assistant task did not complete: {result.get('task_status')}")
        final_response = str(result.get("final_response") or "")
        if "vs code" not in final_response.casefold():
            raise RuntimeError("Final LLM response did not report the value returned by memory search.")

        saved = list_memories(
            query="preferred_editor",
            limit=5,
            owner_id=os.environ["ASSISTANT_OWNER_ID"],
            db_path=database,
        )
        if not saved or saved[0].get("memory_value") != "VS Code":
            raise RuntimeError("The MCP memory write was not persisted in SQLite.")

        print("LIVE_LANGGRAPH_MCP_PASS: real Ollama tool selection, two sequential MCP calls, final synthesis, and SQLite persistence verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
