from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes import upload as upload_module

TEST_TOKEN = "U" * 40


class UploadCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp_dir.name)
        os.makedirs("uploads", exist_ok=True)
        app = FastAPI()
        app.include_router(upload_module.router)
        self.client = TestClient(app)
        self.headers = {"X-Assistant-Token": TEST_TOKEN}
        self.auth_environment = patch.dict(
            os.environ,
            {"ASSISTANT_API_TOKEN": TEST_TOKEN, "ASSISTANT_API_TOKENS": ""},
            clear=False,
        )
        self.auth_environment.start()

    def tearDown(self):
        self.auth_environment.stop()
        os.chdir(self.previous_cwd)
        self.temp_dir.cleanup()

    def test_qdrant_failure_before_file_creation_preserves_original_error(self):
        with patch.object(
            upload_module,
            "_ensure_collection",
            side_effect=RuntimeError("Qdrant is unavailable"),
        ):
            response = self.client.post(
                "/upload",
                headers=self.headers,
                files={"file": ("sample.pdf", b"not read", "application/pdf")},
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"], "Upload failed: Qdrant is unavailable")
        self.assertNotIn("UnboundLocalError", response.text)
        self.assertEqual(os.listdir("uploads"), [])

    def test_non_pdf_is_rejected_before_qdrant_or_file_creation(self):
        with patch.object(upload_module, "_ensure_collection") as ensure_collection:
            response = self.client.post(
                "/upload",
                headers=self.headers,
                files={"file": ("notes.txt", b"plain text", "text/plain")},
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "only pdf's are allowed")
        ensure_collection.assert_not_called()
        self.assertEqual(os.listdir("uploads"), [])

    def test_corrupt_pdf_is_removed_after_processing_failure(self):
        with (
            patch.object(upload_module, "_ensure_collection"),
            patch.object(upload_module.pdfplumber, "open", side_effect=ValueError("invalid PDF")),
        ):
            response = self.client.post(
                "/upload",
                headers=self.headers,
                files={"file": ("broken.pdf", b"not a real PDF", "application/pdf")},
            )
        self.assertEqual(response.status_code, 500)
        self.assertIn("invalid PDF", response.json()["detail"])
        self.assertEqual(os.listdir("uploads"), [])


if __name__ == "__main__":
    unittest.main()
