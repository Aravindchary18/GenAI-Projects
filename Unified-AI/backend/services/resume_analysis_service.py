import os

from langchain_core.output_parsers import JsonOutputParser
from services.llm_provider import build_local_first_llm

ollama_url = (
    "http://ollama:11434"
    if os.name != "nt"
    else "http://localhost:11434"
)

llm = build_local_first_llm(ollama_url=ollama_url)

def analyze_resume(resume_text):

    prompt = f"""
you are an expert AI career mentor.

Analyze the resume below.

Return only valid json. Do not add explainations or texts.

Json Format : 
{{
    "skills": [],
    "level":"",
    "projects": [],
    "education": [],
    "experience": [],
    "strengths": [],
    "weaknesses": [],
    "resume improvements": [],   
    "score": 0
}}

Resume :
{resume_text}
"""
    

    llm = local_llm.with_fallbacks([bllm])

    response = llm.invoke(prompt)

    return response.content