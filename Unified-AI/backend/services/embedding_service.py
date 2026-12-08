from pathlib import Path

from sentence_transformers import SentenceTransformer

_LOCAL_MODEL = Path("/models/all-MiniLM-L6-v2")
_MODEL_NAME = str(_LOCAL_MODEL) if _LOCAL_MODEL.is_dir() else "sentence-transformers/all-MiniLM-L6-v2"
model = SentenceTransformer(_MODEL_NAME)

def generate_embeddings(texts):
   
    return model.encode(
        
        texts,
        batch_size=32,
        show_progress_bar=False

    )