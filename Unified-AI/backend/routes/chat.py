from fastapi import APIRouter, Depends, HTTPException

from pydantic import BaseModel

from fastapi.responses import StreamingResponse

from services.retrieval_service import COLLECTION_NAME, qdrant
from security.assistant_auth import authenticated_identity, require_assistant_token
from security.document_access import assert_documents_owned

# ==========================================
# ROUTER
# ==========================================

router = APIRouter()


# ==========================================
# REQUEST MODEL
# ==========================================

class ChatRequest(BaseModel):

    question : str

    document_id: str


# ==========================================
# CHAT ENDPOINT
# ==========================================

@router.post("/chat")

def chat(
    request: ChatRequest,
    owner_id: str = Depends(require_assistant_token),
):

    try:

        # EXTRACT QUESTION FROM OBJECT
    
        question = request.question

        document_id = request.document_id
        assert_documents_owned(
            qdrant,
            [document_id],
            owner_id,
            collection_name=COLLECTION_NAME,
        )

        return StreamingResponse(
            _owned_rag_stream(question, document_id, owner_id),
            media_type="text/plain"
        )


        
    except PermissionError as e:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        ) from e

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"chat failed: {str(e)}"
        )


def _owned_rag_stream(question: str, document_id: str, owner_id: str):
    """Stream RAG chunks without carrying a ContextVar token across yields.

    Starlette may advance a synchronous streaming iterator in different worker
    thread contexts. Keep the authenticated identity scoped to each call to
    next(), then reset it before yielding the chunk to the response iterator.
    """
    from services.rag_service import rag_pipeline

    # rag_pipeline performs retrieval eagerly before returning the model
    # iterator, so bind the owner for construction as well as iteration.
    with authenticated_identity(owner_id):
        source = iter(rag_pipeline(question, document_id))
    try:
        while True:
            try:
                with authenticated_identity(owner_id):
                    chunk = next(source)
            except StopIteration:
                return
            yield chunk
    finally:
        close = getattr(source, "close", None)
        if callable(close):
            with authenticated_identity(owner_id):
                close()
