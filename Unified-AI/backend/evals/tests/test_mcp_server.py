
from __future__ import annotations

import json
import os
import sys
import types
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mcp import Client
from qdrant_client import QdrantClient, models

from agents.mcp_client import call_tool, call_tool_sync, discover_tools
import mcp_server as server
from mcp_server import mcp_server
from security.assistant_auth import authenticated_identity
from services import retrieval_service

EXPECTED_TOOLS = {
    "list_uploaded_documents",
    "search_uploaded_documents",
    "research_web_fresh",
    "remember_user_fact",
    "search_user_memory",
    "update_user_memory",
    "forget_user_memory",
    "open_public_website",
    "play_youtube_video",
    "download_public_pdf",
    "fill_public_form_fields",
    "create_gmail_draft",
    "send_gmail_draft_after_approval",
}


class MCPServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_exposes_expected_tools_and_v2_schemas(self):
        async with Client(mcp_server) as client:
            page = await client.list_tools(cache_mode="bypass")

        tools_by_name = {tool.name: tool for tool in page.tools}
        self.assertTrue(EXPECTED_TOOLS.issubset(tools_by_name))
        self.assertIn("type", tools_by_name["search_uploaded_documents"].input_schema)
        self.assertIn("properties", tools_by_name["search_uploaded_documents"].input_schema)

    async def test_client_helper_returns_current_v2_input_schema(self):
        tools = await discover_tools()
        tools_by_name = {tool["name"]: tool for tool in tools}
        self.assertTrue(EXPECTED_TOOLS.issubset(tools_by_name))
        self.assertIn("input_schema", tools_by_name["search_uploaded_documents"])
        self.assertNotIn("inputSchema", tools_by_name["search_uploaded_documents"])

    async def test_tool_call_is_made_through_mcp_client(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "assistant.sqlite3")
            with patch.dict(
                os.environ,
                {
                    "UNIFIED_AI_DB_PATH": db_path,
                    "ASSISTANT_OWNER_ID": "mcp-test-owner",
                },
            ):
                result = await call_tool(
                    "search_user_memory",
                    {"query": "", "limit": 10},
                )
                self.assertEqual(result["tool_name"], "search_user_memory")
                payload = json.loads(result["text"])
                self.assertEqual(payload["memories"], [])

    async def test_memory_save_update_search_and_forget_via_protocol(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = str(Path(temp_dir) / "assistant.sqlite3")
            environment = {
                "UNIFIED_AI_DB_PATH": db_path,
                "ASSISTANT_OWNER_ID": "mcp-memory-test-owner",
            }
            with patch.dict(os.environ, environment):
                async with Client(mcp_server) as client:
                    saved_result = await client.call_tool(
                        "remember_user_fact",
                        {
                            "category": "preference",
                            "memory_key": "preferred_editor",
                            "memory_value": "VS Code",
                        },
                    )
                    self.assertFalse(saved_result.is_error)
                    saved = json.loads(saved_result.content[0].text)
                    memory_id = saved["memory"]["memory_id"]

                    updated_result = await client.call_tool(
                        "update_user_memory",
                        {
                            "memory_id": memory_id,
                            "memory_key": "preferred_editor",
                            "memory_value": "PyCharm",
                            "category": "preference",
                        },
                    )
                    self.assertFalse(updated_result.is_error)
                    updated = json.loads(updated_result.content[0].text)
                    self.assertEqual(updated["memory"]["memory_value"], "PyCharm")

                    search_result = await client.call_tool(
                        "search_user_memory",
                        {"query": "PyCharm", "limit": 10},
                    )
                    searched = json.loads(search_result.content[0].text)
                    self.assertEqual(len(searched["memories"]), 1)

                    forgotten_result = await client.call_tool(
                        "forget_user_memory",
                        {"memory_id": memory_id},
                    )
                    forgotten = json.loads(forgotten_result.content[0].text)
                    self.assertTrue(forgotten["deleted"])

    async def test_client_refuses_undiscovered_tool(self):
        from agents.mcp_client import call_tool

        with self.assertRaisesRegex(ValueError, "was not discovered"):
            await call_tool("arbitrary_unregistered_tool", {})

    def _document_store(self):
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
                    id="00000000-0000-0000-0000-00000000000a",
                    vector=[1.0, 0.0],
                    payload={
                        "document_id": "doc-a",
                        "owner_id": "owner-a",
                        "source": "a.pdf",
                        "text": "alpha evidence",
                        "chunk_index": 0,
                    },
                ),
                models.PointStruct(
                    id="00000000-0000-0000-0000-00000000000b",
                    vector=[0.0, 1.0],
                    payload={
                        "document_id": "doc-b",
                        "owner_id": "owner-a",
                        "source": "b.pdf",
                        "text": "beta evidence",
                        "chunk_index": 0,
                    },
                ),
                models.PointStruct(
                    id="00000000-0000-0000-0000-00000000000c",
                    vector=[0.5, 0.5],
                    payload={
                        "document_id": "doc-c",
                        "owner_id": "owner-b",
                        "source": "c.pdf",
                        "text": "private evidence",
                        "chunk_index": 0,
                    },
                ),
            ],
        )
        return client

    def test_document_listing_is_filtered_by_authenticated_owner(self):
        client = self._document_store()
        with patch.object(retrieval_service, "qdrant", client):
            with authenticated_identity("owner-a"):
                documents = server._get_uploaded_documents()
        self.assertEqual(
            {item["document_id"] for item in documents},
            {"doc-a", "doc-b"},
        )

    async def test_identity_context_reaches_in_process_mcp_tool(self):
        client = self._document_store()
        with patch.object(retrieval_service, "qdrant", client):
            with authenticated_identity("owner-a"):
                result = call_tool_sync("list_uploaded_documents", {})
        payload = json.loads(result["text"])
        self.assertEqual(
            {item["document_id"] for item in payload["documents"]},
            {"doc-a", "doc-b"},
        )

    def test_multi_document_search_calls_rag_once_and_deduplicates_ids(self):
        client = self._document_store()
        rag_module = types.ModuleType("services.rag_service")
        rag_module.rag_pipeline = MagicMock(
            return_value=iter(["one ", "combined answer"])
        )
        with (
            patch.object(retrieval_service, "qdrant", client),
            patch.dict(sys.modules, {"services.rag_service": rag_module}),
        ):
            with authenticated_identity("owner-a"):
                result = server.search_uploaded_documents(
                    "  compare these files  ",
                    ["doc-a", "doc-b", "doc-a"],
                )

        payload = json.loads(result)
        rag_module.rag_pipeline.assert_called_once_with(
            "compare these files",
            ["doc-a", "doc-b"],
        )
        self.assertEqual(
            payload,
            {
                "answer": "one combined answer",
                "document_ids": ["doc-a", "doc-b"],
            },
        )

    def test_search_rejects_another_owners_document_before_rag(self):
        client = self._document_store()
        with patch.object(retrieval_service, "qdrant", client):
            with authenticated_identity("owner-a"):
                with self.assertRaisesRegex(
                    PermissionError, "unavailable"
                ):
                    server.search_uploaded_documents(
                        "read this", ["doc-a", "doc-c"]
                    )

    def test_dense_and_bm25_retrieval_are_owner_scoped(self):
        client = self._document_store()
        with (
            patch.object(retrieval_service, "qdrant", client),
            patch("services.bm25_service.qdrant", client),
            patch(
                "services.retrieval_service.generate_embeddings",
                return_value=[type("Vector", (), {"tolist": lambda self: [1.0, 0.0]})()],
            ),
        ):
            from services import bm25_service

            bm25_service._INDEX_CACHE.clear()
            with authenticated_identity("owner-a"):
                dense = retrieval_service.retrieve(
                    "alpha", ["doc-a", "doc-b", "doc-c"], top_k=10
                )
                sparse = bm25_service.bm25_search(
                    "alpha", ["doc-a", "doc-b", "doc-c"], top_R=10
                )
            with authenticated_identity("owner-b"):
                other_owner = bm25_service.bm25_search(
                    "alpha", ["doc-a"], top_R=10
                )

        self.assertEqual(
            {point.payload["owner_id"] for point in dense},
            {"owner-a"},
        )
        self.assertEqual(
            {point.payload["document_id"] for point in dense},
            {"doc-a", "doc-b"},
        )
        self.assertEqual(
            {point.payload["owner_id"] for point in sparse},
            {"owner-a"},
        )
        self.assertEqual(
            {point.payload["document_id"] for point in sparse},
            {"doc-a", "doc-b"},
        )
        self.assertEqual(other_owner, [])


if __name__ == "__main__":
    unittest.main()
