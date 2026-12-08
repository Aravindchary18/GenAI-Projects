import json
import os
import sqlite3
from pathlib import Path
from typing import Optional

import numpy as np
from sentence_transformers import SentenceTransformer

CACHE_DB_PATH = Path(os.getenv("UNIFIED_AI_CACHE_DB_PATH", "cache.db")).expanduser()
SIMILARITY_THRESHOLD = 0.85
_LOCAL_EMBEDDING_MODEL = Path("/models/all-MiniLM-L6-v2")
_EMBEDDING_MODEL_NAME = (
    str(_LOCAL_EMBEDDING_MODEL)
    if _LOCAL_EMBEDDING_MODEL.is_dir()
    else "sentence-transformers/all-MiniLM-L6-v2"
)
model = SentenceTransformer(_EMBEDDING_MODEL_NAME)


def create_cache_db():
    CACHE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(CACHE_DB_PATH, check_same_thread=False) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS cache (
                id INTEGER PRIMARY KEY,
                question TEXT,
                question_vec TEXT,
                answer TEXT
            )"""
        )
        conn.commit()


def embed_question(question: str) -> list:
    vector = model.encode([question], normalize_embeddings=True)[0]
    return vector.tolist()


def get_cached_answer(question: str) -> Optional[str]:
    q_vec = embed_question(question)
    with sqlite3.connect(CACHE_DB_PATH, check_same_thread=False) as conn:
        rows = conn.execute(
            "SELECT question, question_vec, answer FROM cache"
        ).fetchall()
    best_answer = None
    best_sim = 0.0
    q_np = np.array(q_vec)
    for _, stored_vec_str, stored_answer in rows:
        stored_vec = np.array(json.loads(stored_vec_str))
        sim = np.dot(q_np, stored_vec)
        if sim > best_sim:
            best_sim = sim
            best_answer = stored_answer
    return best_answer if best_sim >= SIMILARITY_THRESHOLD else None


def add_to_cache(question: str, answer: str):
    q_vec = embed_question(question)
    with sqlite3.connect(CACHE_DB_PATH, check_same_thread=False) as conn:
        conn.execute(
            "INSERT INTO cache (question, question_vec, answer) VALUES (?, ?, ?)",
            (question, json.dumps(q_vec), answer),
        )
        conn.commit()
