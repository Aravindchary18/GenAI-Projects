import os

from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

# Native Python uses localhost on every OS; Docker Compose provides the service
# hostname. Do not probe Ollama during API module import/startup.
ollama_url = (os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").strip()
local_llm = ChatOllama(
    model="qwen2.5-coder:3b-instruct",
    base_url=ollama_url,
    temperature=0,
    validate_model_on_init=False,
    timeout=180,
)

bharat_api_key = (
    os.getenv("bharat_akey", "").strip()
    or os.getenv("BHARATCODE_API_KEY", "").strip()
)
if bharat_api_key:
    bharath_llm = ChatOpenAI(
        model="qwen-3.8-27b",
        api_key=bharat_api_key,
        base_url="https://bharatcode.ai/api/model/v1",
        temperature=0,
        timeout=180,
        max_retries=0,
    )
    llm = bharath_llm.with_fallbacks([local_llm])
else:
    # Local Ollama remains usable without a hosted-provider key. An offline
    # Ollama endpoint fails on request, not while importing the FastAPI app.
    llm = local_llm


def ans_call(prompt):
    for chunk in llm.stream(prompt):
        if chunk.content:
            yield chunk.content
