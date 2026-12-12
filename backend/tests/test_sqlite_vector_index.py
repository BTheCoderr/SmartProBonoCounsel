"""Real file-backed storage tests; run without Chroma or provider credentials."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.services.sqlite_vector_index import SQLiteVectorIndex


def chunk(chunk_id, owner, document, vector, matter=""):
    return {
        "id": chunk_id,
        "text": "Example legal passage " + chunk_id,
        "metadata": {
            "user_id": owner,
            "document_id": document,
            "matter_id": matter,
            "chunk_index": 0,
        },
        "embedding": vector,
    }


class SQLiteVectorIndexTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "vectors.sqlite3"
        self.store = SQLiteVectorIndex(self.path)
        self.store.add("model-a", [
            chunk("a", "alice", "doc-a", [1, 0]),
            chunk("b", "bob", "doc-b", [1, 0]),
            chunk("shared", "bob", "doc-shared", [0, 1], "matter-1"),
        ])

    def test_scoped_cosine_and_rank(self):
        result = self.store.search("model-a", [1, 0], {
            "$or": [{"user_id": "alice"}, {"matter_id": {"$in": ["matter-1"]}}],
        })
        self.assertEqual([x["id"] for x in result], ["a", "shared"])
        self.assertEqual([x["rank"] for x in result], [1, 2])
        self.assertAlmostEqual(result[0]["similarity"], 1.0)
        self.assertAlmostEqual(result[1]["similarity"], 0.0)

    def test_unscoped_and_unsafe_filters_rejected(self):
        for scope in [None, {}, {"document_id": "doc-b"},
                      {"user_id": {"$ne": "alice"}},
                      {"$or": [{"user_id": "alice"}, {"document_id": "doc-b"}]}]:
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.store.search("model-a", [1, 0], scope)
        with self.assertRaises(ValueError):
            self.store.search("model-a", [1, 0], {"user_id": "alice", "unknown": "x"})
        self.assertEqual(self.store.search("model-a", [1, 0], {"user_id": "' OR 1=1 --"}), [])

    def test_document_fetch_requires_scope(self):
        self.assertEqual(self.store.document_chunks("model-a", "doc-b", {"user_id": "alice"}), [])
        with self.assertRaises(ValueError):
            self.store.document_chunks("model-a", "doc-b", {})

    def test_collection_separation_and_restart(self):
        self.store.add("model-b", [chunk("a", "alice", "doc-a", [1, 0, 0])])
        reopened = SQLiteVectorIndex(self.path)
        self.assertEqual(reopened.count("model-a"), 3)
        self.assertEqual(reopened.count("model-b"), 1)
        self.assertEqual(reopened.search("model-b", [1, 0, 0], {"user_id": "alice"})[0]["id"], "a")
        with self.assertRaises(ValueError):
            reopened.search("model-b", [1, 0], {"user_id": "alice"})

    def test_duplicate_batch_rolls_back(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add("model-a", [
                chunk("new", "alice", "new-doc", [1, 0]),
                chunk("a", "bob", "other-doc", [1, 0]),
            ])
        self.assertEqual(self.store.count("model-a"), 3)

    def test_invalid_vectors_rejected(self):
        for vector in ([float("nan"), 1], [float("inf"), 1], [1, 0, 0], []):
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                self.store.add("model-a", [chunk("invalid", "alice", "doc", vector)])
        self.assertEqual(self.store.count("model-a"), 3)

    def test_transfer_and_matter_removal_persist(self):
        self.store.retag("model-a", "doc-shared", owner="alice", matter="")
        reopened = SQLiteVectorIndex(self.path)
        self.assertEqual(reopened.document_chunks("model-a", "doc-shared", {"user_id": "bob"}), [])
        self.assertEqual(reopened.document_chunks("model-a", "doc-shared", {"matter_id": "matter-1"}), [])
        result = reopened.document_chunks("model-a", "doc-shared", {"user_id": "alice"})
        self.assertEqual(result[0]["metadata"]["user_id"], "alice")
        self.assertEqual(result[0]["metadata"]["matter_id"], "")

    def test_delete_is_collection_local(self):
        self.store.add("model-b", [chunk("a", "alice", "doc-a", [1, 0])])
        self.store.delete_document("model-a", "doc-a")
        self.assertEqual(self.store.count("model-a"), 2)
        self.assertEqual(self.store.count("model-b"), 1)


if __name__ == "__main__":
    unittest.main()
