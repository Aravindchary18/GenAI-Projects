from __future__ import annotations

import importlib
import json
import os
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from security.assistant_auth import require_assistant_token


TOKEN_A = "A" * 40
TOKEN_B = "B" * 40
TOKEN_MAP = json.dumps({
    TOKEN_A: "tenant-a",
    TOKEN_B: "tenant-b",
})


class DocumentIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The upload module checks its Qdrant collection at import time.
        with patch("qdrant_client.QdrantClient") as client_factory:
            client_factory.return_value.collection_exists.return_value = True
            cls.upload_route = importlib.import_module("routes.upload")
        cls.chat_route = importlib.import_module("routes.chat")

    def test_authenticated_identity_comes_from_token_not_user_header(self):
        app = FastAPI()

        @app.get("/identity")
        def identity(owner_id: str = Depends(require_assistant_token)):
            return {"owner_id": owner_id}

        with patch.dict(
            os.environ,
            {"ASSISTANT_API_TOKENS": TOKEN_MAP},
            clear=False,
        ):
            response = TestClient(app).get(
                "/identity",
                headers={
                    "X-Assistant-Token": TOKEN_A,
                    "X-User-ID": "tenant-b",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"owner_id": "tenant-a"})

    def test_upload_records_owner_from_authenticated_token(self):
        app = FastAPI()
        app.include_router(self.upload_route.router)
        qdrant = MagicMock()
        self.upload_route.qdrant = qdrant

        page = MagicMock()
        page.extract_text.return_value = "Synthetic upload text"
        pdf = MagicMock()
        pdf.pages = [page]
        pdf_context = MagicMock()
        pdf_context.__enter__.return_value = pdf

        splitter = MagicMock()
        splitter.split_text.return_value = ["Synthetic upload text"]
        self.upload_route.get_text_splitter = MagicMock(
            return_value=splitter
        )
        self.upload_route.generate_embeddings = MagicMock(
            return_value=[np.asarray([0.1] * 384)]
        )

        with (
            patch.dict(
                os.environ,
                {"ASSISTANT_API_TOKENS": TOKEN_MAP},
                clear=False,
            ),
            patch.object(
                self.upload_route.pdfplumber,
                "open",
                return_value=pdf_context,
            ),
        ):
            response = TestClient(app).post(
                "/upload",
                headers={
                    "X-Assistant-Token": TOKEN_A,
                    "X-User-ID": "tenant-b",
                },
                files={"file": ("sample.pdf", b"fake pdf bytes", "application/pdf")},
            )

        self.assertEqual(response.status_code, 200, response.text)
        points = qdrant.upsert.call_args.kwargs["points"]
        self.assertTrue(points)
        self.assertEqual(
            {point.payload["owner_id"] for point in points},
            {"tenant-a"},
        )

    def test_upload_requires_authentication(self):
        app = FastAPI()
        app.include_router(self.upload_route.router)
        qdrant = MagicMock()
        self.upload_route.qdrant = qdrant
        with patch.dict(
            os.environ,
            {"ASSISTANT_API_TOKENS": TOKEN_MAP},
            clear=False,
        ):
            response = TestClient(app).post(
                "/upload",
                files={"file": ("sample.pdf", b"fake", "application/pdf")},
            )
        self.assertEqual(response.status_code, 401)
        qdrant.upsert.assert_not_called()

    def test_chat_cannot_read_another_tenants_document(self):
        from qdrant_client import QdrantClient, models

        client = QdrantClient(":memory:")
        client.create_collection(
            "documents",
            vectors_config=models.VectorParams(
                size=2,
                distance=models.Distance.COSINE,
            ),
        )
        client.upsert(
            "documents",
            [
                models.PointStruct(
                    id="00000000-0000-0000-0000-0000000000bb",
                    vector=[1.0, 0.0],
                    payload={
                        "document_id": "tenant-b-doc",
                        "owner_id": "tenant-b",
                        "source": "private.pdf",
                        "text": "private text",
                        "chunk_index": 0,
                    },
                )
            ],
        )
        app = FastAPI()
        app.include_router(self.chat_route.router)
        self.chat_route.qdrant = client
        with patch.dict(
            os.environ,
            {"ASSISTANT_API_TOKENS": TOKEN_MAP},
            clear=False,
        ):
            response = TestClient(app).post(
                "/chat",
                headers={
                    "X-Assistant-Token": TOKEN_A,
                    "X-User-ID": "tenant-b",
                },
                json={
                    "question": "read private text",
                    "document_id": "tenant-b-doc",
                },
            )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
