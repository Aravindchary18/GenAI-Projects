from contextvars import Context
import unittest
from unittest.mock import patch

from routes.chat import _owned_rag_stream
from security.assistant_auth import current_owner_id
from services import rag_service


class OwnedRagStreamContextTests(unittest.TestCase):
    def test_identity_is_scoped_to_each_stream_iteration_context(self):
        def fake_rag_pipeline(_question, _document_id):
            yield current_owner_id()
            yield current_owner_id()

        with patch.object(rag_service, "rag_pipeline", side_effect=fake_rag_pipeline):
            stream = _owned_rag_stream("test question", "test-document", "tenant-a")

            # Starlette/AnyIO can call next() from different worker contexts.
            # Each chunk must set and reset the identity within that iteration.
            self.assertEqual(Context().run(next, stream), "tenant-a")
            self.assertEqual(Context().run(next, stream), "tenant-a")
            with self.assertRaises(StopIteration):
                Context().run(next, stream)


if __name__ == "__main__":
    unittest.main()
