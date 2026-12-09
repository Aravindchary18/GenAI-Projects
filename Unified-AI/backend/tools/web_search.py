from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

_TAVILY_API_KEY = (
    os.getenv("TAVILY_AKEY", "").strip()
    or os.getenv("TAVILY_API_KEY", "").strip()
)

def build_web_search_tool(api_key: str | None):
    """Create Tavily only when credentials exist; local-only startup stays usable."""
    key = (api_key or "").strip()
    if not key:
        return None
    from langchain_tavily import TavilySearch

    return TavilySearch(
        tavily_api_key=key,
        max_results=3,
        topic="general",
        search_depth="fast",
        timeout=180,
    )


# Tavily is optional. Do not stop FastAPI startup because a local-only
# deployment has no search credential; the web-research route reports that
# this integration is unavailable when a user explicitly invokes it.
web_search_tool = build_web_search_tool(_TAVILY_API_KEY)


def require_web_search_tool():
    """Return the configured Tavily tool or explain how to enable web research."""
    if web_search_tool is None:
        raise RuntimeError(
            "Web research is not configured. Add TAVILY_AKEY to Unified-AI/.env and restart the backend."
        )
    return web_search_tool
