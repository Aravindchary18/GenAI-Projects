import os

from langchain_core.output_parsers import JsonOutputParser
from services.llm_provider import build_local_first_llm

ollama_url = (
    "http://ollama:11434"
    if os.name != "nt"
    else "http://localhost:11434"
)

llm = build_local_first_llm(ollama_url=ollama_url)

def analyze_skill_gap(resume_data, job_description):

    prompt =f"""
You are a strict JSON generator.

RULES:
- Output ONLY valid JSON
- No explanation
- No text before or after JSON

Return format:

{{
  "matched_skills": [],
  "missing_skills": [],
  "ats_score": 0,
  "resume_improvements": [],
  "learning_recommendations": []
}}

Resume:
{resume_data}

Job:
{job_description}
"""
    
    llm = local_llm.with_fallbacks([bllm])
        
    response = llm.invoke(prompt)
        
    return response.content