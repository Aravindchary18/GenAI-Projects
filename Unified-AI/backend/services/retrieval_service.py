from fastapi import HTTPException
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, MatchValue, MatchAny

import os
from services.embedding_service import generate_embeddings
from security.assistant_auth import current_owner_id
from security.document_access import document_filter

# Native Python uses localhost on every OS; Compose overrides this in containers.
qdrant_url = (os.getenv("QDRANT_URL") or "http://localhost:6333")
qdrant = QdrantClient(url=qdrant_url)
COLLECTION_NAME = "documents"


def retrieve(query, document_id, top_k=5):
    try:
        query_embedding = generate_embeddings([query])[0]
        document_match = (
            MatchValue(value=document_id)
            if isinstance(document_id, str)
            else MatchAny(any=document_id)
        )
        results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding.tolist(),
            query_filter=document_filter(
                current_owner_id(),
                must=[FieldCondition(key="document_id", match=document_match)],
            ),
            limit=top_k,
        )
        return results.points
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(exc)}") from exc
