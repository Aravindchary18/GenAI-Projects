import os
from pathlib import Path

from dotenv import load_dotenv

# Load Unified-AI/.env before importing modules that initialise clients/config.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.upload import router as upload_router
from routes.chat import router as chat_router
from routes.career_mentor import router as career_router
from routes.web_search import router as web_search_router
from routes.memory import router as memory_router
from routes.approvals import router as approvals_router
from routes.integrations import router as integrations_router
from services.cache_service import create_cache_db
from services.memory_service import init_memory_db
from services.approval_service import init_approval_db
from routes.assistant import router as assistant_router

app = FastAPI()
app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(career_router)
app.include_router(web_search_router)
app.include_router(memory_router)
app.include_router(approvals_router)
app.include_router(integrations_router)
app.include_router(assistant_router)


@app.on_event("startup")
def startup():
    create_cache_db()
    init_memory_db()
    init_approval_db()


DEFAULT_CORS_ORIGINS = "http://localhost:8501,http://127.0.0.1:8501"
origins_setting = (
    os.getenv("UNIFIED_AI_CORS_ORIGINS", DEFAULT_CORS_ORIGINS).strip()
    or DEFAULT_CORS_ORIGINS
)
allowed_origins = [origin.strip() for origin in origins_setting.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Assistant-Token"],
)


@app.get("/")
def root():
    return {"message": "Unified AI Workspace is running"}
