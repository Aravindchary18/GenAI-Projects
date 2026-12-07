from __future__ import annotations

import json
import uuid
from typing import Any

from services.assistant_llm import get_assistant_chat_model
from services.assistant_store import database_connection

# Replace these explicit placeholders with the team's real assignees.
ROUTES = {
    "account_access": "[Assign account access employee]",
    "technical": "[Assign technical support employee]",
    "billing": "[Assign billing employee]",
    "general": "[Assign general support employee]",
}

LANGUAGE_ALIASES = {
    "hindi": "hindi",
    "हिंदी": "hindi",
    "bangla": "bangla",
    "bengali": "bangla",
    "বাংলা": "bangla",
    "english": "english",
}


def classification_prompt(question: str) -> str:
    categories = ", ".join(ROUTES)
    return (
        "Classify this customer help request for employee routing. Do not answer, "
        "solve, or otherwise respond to the customer. Detect its language and "
        "return one canonical value: hindi, bangla, or english (Bangla may also "
        "be called Bengali). Select exactly one problem_type from these "
        f"permitted categories: {categories}. Return only a JSON object with "
        'exactly these fields: {"language":"...","problem_type":"..."}. '
        "Do not include an employee name.\nCustomer request:\n" + question
    )


def _classification_content(value: Any) -> str:
    content = getattr(value, "content", value)
    if isinstance(content, dict):
        content = json.dumps(content)
    if not isinstance(content, str):
        raise ValueError("The classifier did not return JSON text.")
    text = content.strip()
    if text.startswith("```"):
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return text


def classify_request(question: str, *, llm: Any | None = None) -> dict[str, str]:
    if not isinstance(question, str) or not question.strip():
        raise ValueError("A help request is required.")
    model = llm or get_assistant_chat_model()
    raw = model.invoke(classification_prompt(question))
    try:
        parsed = json.loads(_classification_content(raw))
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("The classifier returned invalid JSON.") from exc
    if not isinstance(parsed, dict) or set(parsed) != {"language", "problem_type"}:
        raise ValueError("The classifier must return language and problem_type only.")
    language = parsed["language"]
    problem_type = parsed["problem_type"]
    if not isinstance(language, str):
        raise ValueError("The classifier returned an unsupported language.")
    language = LANGUAGE_ALIASES.get(language.strip().casefold())
    if language is None:
        raise ValueError("The classifier returned an unsupported language.")
    if not isinstance(problem_type, str) or problem_type not in ROUTES:
        raise ValueError("The classifier returned an unknown problem type.")
    return {"language": language, "problem_type": problem_type}


def submit_help_request(question: str, *, db_path: str | None = None,
                        llm: Any | None = None) -> dict[str, str]:
    classification = classify_request(question, llm=llm)
    employee = ROUTES[classification["problem_type"]]
    ticket_id = str(uuid.uuid4())
    with database_connection(db_path, immediate=True) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS helpdesk_requests (
                ticket_id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                language TEXT NOT NULL,
                problem_type TEXT NOT NULL,
                assigned_employee TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """INSERT INTO helpdesk_requests
               (ticket_id, question, language, problem_type, assigned_employee, status)
               VALUES (?, ?, ?, ?, ?, 'open')""",
            (ticket_id, question, classification["language"],
             classification["problem_type"], employee),
        )
    return {
        "ticket_id": ticket_id,
        "status": "open",
        **classification,
        "assigned_employee": employee,
    }
