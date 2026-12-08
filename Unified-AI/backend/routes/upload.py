from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
import logging
import os
import uuid

import pdfplumber
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance

from utils.chunking import get_text_splitter
from services.embedding_service import generate_embeddings
from utils.logging_utils import log_latency
from security.assistant_auth import require_assistant_token

logger = logging.getLogger(__name__)
router = APIRouter()

# Native Python uses localhost on every OS. Docker Compose overrides this
# inside the backend container with http://qdrant:6333.
qdrant = QdrantClient(url=(os.getenv("QDRANT_URL") or "http://localhost:6333"))
COLLECTION_NAME = "documents"


def _ensure_collection():
    """Create the document collection on first upload, not during app import."""
    if not qdrant.collection_exists(COLLECTION_NAME):
        qdrant.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=384, distance=Distance.COSINE),
        )


os.makedirs("uploads", exist_ok=True)


@router.post("/upload")
@log_latency
async def upload_file(
    file: UploadFile = File(...),
    owner_id: str = Depends(require_assistant_token),
):
    # Failures before the first write must not leave file_path unbound in finally.
    file_path = None

    try:
        filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="only pdf's are allowed")

        _ensure_collection()

        file_path = os.path.join("uploads", f"{uuid.uuid4()}_{filename}")
        with open(file_path, "wb") as output_file:
            while chunk := await file.read(1024 * 1024):
                output_file.write(chunk)

        full_text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    full_text += page_text + "\n"

        if not full_text.strip():
            raise HTTPException(status_code=400, detail="pdf does not contain text")

        chunks = get_text_splitter().split_text(full_text)
        embeddings = generate_embeddings(chunks)
        document_id = str(uuid.uuid4())

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding.tolist(),
                payload={
                    "text": chunk,
                    "source": filename,
                    "document_id": document_id,
                    "owner_id": owner_id,
                    "chunk_index": index,
                },
            )
            for index, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        qdrant.upsert(collection_name=COLLECTION_NAME, points=points)
        return {
            "message": "file uploaded successfully",
            "filename": filename,
            "document_id": document_id,
            "chunks length": len(chunks),
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(exc)}") from exc
    finally:
        if file_path is not None:
            try:
                if os.path.isfile(file_path):
                    os.remove(file_path)
            except OSError:
                logger.warning("Could not remove temporary upload file %s", file_path, exc_info=True)
