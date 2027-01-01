"""Integration checks of the real configured vector service interface."""

import asyncio
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DEBUG", "true")

from app.services import vectordb
from app.services.vectordb import SQLiteDB, VectorDBBase, VectorStoreCorruptError


class SQLiteAdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_existing_legacy_store_requires_migration(self):
        with tempfile.TemporaryDirectory() as root:
            legacy = Path(root) / "chroma"
            legacy.mkdir()
            source = legacy / "chroma.sqlite3"
            source.write_bytes(b"legacy sentinel")
            target = Path(root) / "vectors.sqlite3"
            with (
                patch.object(vectordb, "_db_instance", None),
                patch.object(vectordb, "settings", vectordb.settings.model_copy(update={
                    "vector_db": "sqlite",
                    "chroma_persist_dir": str(legacy),
                    "sqlite_vector_path": str(target),
                })),
            ):
                with self.assertRaisesRegex(VectorStoreCorruptError, "offline migration"):
                    vectordb.get_vector_db()
                self.assertFalse(target.exists())
                self.assertEqual(source.read_bytes(), b"legacy sentinel")
                SQLiteDB(str(target))
                self.assertIsInstance(vectordb.get_vector_db(), SQLiteDB)

    async def test_slow_search_does_not_block_event_loop(self):
        with tempfile.TemporaryDirectory() as root:
            db = SQLiteDB(str(Path(root) / "vectors.sqlite3"))
            loop = asyncio.get_running_loop()
            started = asyncio.Event()
            release = threading.Event()

            def slow_search(*args):
                loop.call_soon_threadsafe(started.set)
                if not release.wait(timeout=3):
                    raise AssertionError("Search blocked the event loop")
                return []

            with patch.object(db.index, "search", side_effect=slow_search):
                task = asyncio.create_task(db.search([1, 0], filter={"user_id": "owner"}))
                try:
                    await asyncio.wait_for(started.wait(), timeout=2)
                    self.assertFalse(task.done())
                finally:
                    release.set()
                    await task
                self.assertEqual(task.result(), [])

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
