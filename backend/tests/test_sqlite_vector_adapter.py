"""Integration checks of the real configured vector service interface."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DEBUG", "true")

from app.services.vectordb import SQLiteDB, VectorDBBase


class SQLiteAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_research_interface(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root) / "vectors.sqlite3")
            db = SQLiteDB(path)
            self.assertIsInstance(db, VectorDBBase)
            await db.add_documents([
                {"id": "a", "document_id": "d", "user_id": "owner",
                 "embedding": [1, 0], "text": "Patent claim construction",
                 "matter_id": "shared"},
                {"id": "b", "document_id": "other", "user_id": "other",
                 "embedding": [1, 0], "text": "Patent claim construction"},
            ])
            scope = {"user_id": "owner"}
            self.assertEqual([hit["id"] for hit in await db.search([1, 0], filter=scope)], ["a"])
            self.assertEqual([hit["id"] for hit in await db.keyword_search("patent", 10, scope)], ["a"])
            self.assertEqual(await db.get_embeddings(["a"]), {"a": [1, 0]})
            self.assertEqual((await db.get_stats())["db_type"], "sqlite")
            self.assertTrue(await db.has_document("d"))
            db.use_collection("second-model")
            await db.add_documents([
                {"id": "a", "document_id": "d", "user_id": "owner",
                 "embedding": [1, 0, 0], "text": "Patent claim construction",
                 "matter_id": "shared"},
            ])
            self.assertTrue(await db.update_document_owner("d", "new-owner"))
            self.assertTrue(await db.update_document_matter("d", None))
            db = SQLiteDB(path)
            for name in (db.collection_name, "second-model"):
                db.use_collection(name)
                self.assertEqual(await db.keyword_search("patent", 10, scope), [])
                self.assertEqual(await db.get_document_chunks("d", {"matter_id": "shared"}), [])
                self.assertTrue(await db.get_document_chunks("d", {"user_id": "new-owner"}))
            self.assertTrue(await db.delete_by_document("d"))
            self.assertFalse(await db.has_document("d"))


if __name__ == "__main__":
    unittest.main()
