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
    from services.rag_service import rag_pipeline

    with authenticated_identity(owner_id):
        yield from rag_pipeline(question, document_id)
