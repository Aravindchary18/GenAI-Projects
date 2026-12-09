from __future__ import annotations

import os

from langchain_ollama import ChatOllama


def build_local_first_llm(
    *,
    ollama_url: str,
    model: str = "qwen3:4b",
    temperature: float = 0,
    timeout: int = 180,
):
    """Build a local Ollama model, adding the hosted provider only when configured."""
    local_llm = ChatOllama(
        model=model,
        base_url=ollama_url,
        temperature=temperature,
        validate_model_on_init=False,
        reasoning=False,
        num_predict=768,
        num_ctx=8192,
        timeout=timeout,
    )

    hosted_api_key = (
        os.getenv("bharat_akey", "").strip()
        or os.getenv("BHARATCODE_API_KEY", "").strip()
    )
    if not hosted_api_key:
        return local_llm

    # Import the optional client lazily. An unset hosted key must never prevent
    # FastAPI from importing the career routes in local-only/Ollama mode.
    from langchain_openai import ChatOpenAI

    hosted_llm = ChatOpenAI(
        model="qwen-3.8-27b",
        api_key=hosted_api_key,
        base_url="https://bharatcode.ai/api/model/v1",
        temperature=temperature,
        timeout=timeout,
        max_retries=0,
    )
    return local_llm.with_fallbacks([hosted_llm])
