from functools import lru_cache

from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=1)
def _model():
    """Load the embedding model only when an embedding operation is requested."""
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

def generate_embeddings(texts):
    return _model().encode(
        
        texts,
        batch_size=32,
        show_progress_bar=False

    )
