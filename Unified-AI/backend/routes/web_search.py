from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.agent_service import ask_agent

router = APIRouter(
    prefix="/websearch",
    tags=["web search"]
)

class WebSearchRequest(BaseModel):
    question : str

@router.post("/search")
def web_search(request: WebSearchRequest):
    try:
        answer = ask_agent(request.question)

        return {
            "message": "Web search completed successfully.",
            "result": answer
        }
    
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Web search failed: {str(exc)}",
        ) from exc

