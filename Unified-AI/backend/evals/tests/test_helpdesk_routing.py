from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.assistant import router
from services import helpdesk_service as helpdesk


class HelpdeskRoutingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "helpdesk.sqlite3"
        self.llm = Mock()

    def tearDown(self):
        self.temp_dir.cleanup()

    def classify_and_submit(self, question, language, category):
        self.llm.invoke.return_value = Mock(content=json.dumps({
            "language": language, "problem_type": category,
        }))
        result = helpdesk.submit_help_request(
            question, db_path=str(self.db_path), llm=self.llm
        )
        prompt = self.llm.invoke.call_args.args[0]
        self.assertIn("Do not answer", prompt)
        self.assertIn(", ".join(helpdesk.ROUTES), prompt)
        return result

    def test_hindi_classification_and_routing(self):
        result = self.classify_and_submit("मेरा खाता नहीं खुल रहा है", "Hindi", "account_access")
        self.assertEqual(result["language"], "hindi")
        self.assertEqual(result["assigned_employee"], helpdesk.ROUTES["account_access"])

    def test_bangla_classification_and_routing(self):
        result = self.classify_and_submit("আমার বিল ভুল এসেছে", "Bengali", "billing")
        self.assertEqual(result["language"], "bangla")
        self.assertEqual(result["assigned_employee"], helpdesk.ROUTES["billing"])

    def test_english_classification_and_routing(self):
        result = self.classify_and_submit("The application keeps crashing", "English", "technical")
        self.assertEqual(result["language"], "english")
        self.assertEqual(result["assigned_employee"], helpdesk.ROUTES["technical"])

    def test_question_classification_assignment_and_open_status_are_stored(self):
        question = "Please explain the service hours"
        result = self.classify_and_submit(question, "English", "general")
        from services.assistant_store import database_connection
        with database_connection(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM helpdesk_requests WHERE ticket_id = ?",
                (result["ticket_id"],),
            ).fetchone()
        self.assertEqual(row["question"], question)
        self.assertEqual(row["language"], "english")
        self.assertEqual(row["problem_type"], "general")
        self.assertEqual(row["assigned_employee"], helpdesk.ROUTES["general"])
        self.assertEqual(row["status"], "open")

    def test_unknown_problem_type_is_rejected_without_storage(self):
        self.llm.invoke.return_value = Mock(content='{"language":"English","problem_type":"invented"}')
        with self.assertRaisesRegex(ValueError, "unknown problem type"):
            helpdesk.submit_help_request("I need help", db_path=str(self.db_path), llm=self.llm)
        self.assertFalse(self.db_path.exists())

    def test_endpoint_returns_confirmation_only_and_stores_ticket(self):
        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        with patch.dict("os.environ", {"ASSISTANT_API_TOKEN": "test-token-for-helpdesk-routing-32chars"}), \
             patch("routes.assistant.submit_help_request", return_value={"ticket_id": "ticket-1", "status": "open", "language": "english", "problem_type": "general"}):
            response = client.post(
                "/assistant/tasks/helpdesk",
                headers={"X-Assistant-Token": "test-token-for-helpdesk-routing-32chars"},
                json={"question": "Hello"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {
            "ticket_id": "ticket-1", "status": "open",
            "message": "Your request was submitted for employee review.",
        })
        self.assertNotIn("answer", response.json())


if __name__ == "__main__":
    unittest.main()
