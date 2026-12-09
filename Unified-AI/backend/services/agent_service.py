from langchain.agents import create_agent 
from tools.web_search import web_search_tool
from utils.prompts import WEB_SEARCH_SYSTEM_PROMPT
from services.cache_service import ( get_cached_answer , add_to_cache )
from services.llm_provider import build_local_first_llm
import os

ollama_url = (
    "http://ollama:11434"
    if os.name != "nt"
    else "http://localhost:11434"
)

llm = build_local_first_llm(ollama_url=ollama_url)

agent = (
    create_agent(
        model=llm,
        tools=[web_search_tool],
        system_prompt=WEB_SEARCH_SYSTEM_PROMPT,
    )
    if web_search_tool is not None
    else None
)

def ask_agent(question: str) -> str:
    if web_search_tool is None:
        raise RuntimeError(
            "Web research is not configured. Add TAVILY_AKEY to Unified-AI/.env and restart the backend."
        )
    cached = get_cached_answer(question)
    if cached:
        return cached
   
    try:
        response = agent.invoke(
                    {
                        "messages": [
                            {
                                "role": "user",
                                "content": question,
                            }
                        ]
                    },
                    config={
                        "recursion_limit": 6
                    }
        
                )
        messages = response.get("messages",[])

        if not messages:
        
            raise ValueError("No response generated.")
        
                
        answer = None

        for msg in reversed(messages):
            if msg.type =="ai" and msg.content:
                answer = msg.content
                break
        
        if not answer:
            raise ValueError("No AI response generated.")
        
                
        add_to_cache(question, answer)
        
        return answer
        
    except Exception:
        
        raise 