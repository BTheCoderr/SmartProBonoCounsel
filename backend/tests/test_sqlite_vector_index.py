"""Real file-backed storage tests; run without Chroma or provider credentials."""
import os
import sqlite3
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import sqlite_vector_index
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

    @unittest.skipUnless(os.name == "posix", "POSIX file mode semantics")
    def test_new_store_is_owner_only_with_permissive_umask(self):
        path = Path(self.temp.name) / "private.sqlite3"
        old_umask = os.umask(0o022)
        try:
            store = SQLiteVectorIndex(path)
            store.add("model-a", [chunk("private", "alice", "doc", [1, 0])])
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(SQLiteVectorIndex(path).count("model-a"), 1)
        finally:
            os.umask(old_umask)

    def test_scoped_cosine_and_rank(self):
        result = self.store.search("model-a", [1, 0], {
            "$or": [{"user_id": "alice"}, {"matter_id": {"$in": ["matter-1"]}}],
        })
        self.assertEqual([x["id"] for x in result], ["a", "shared"])
        self.assertEqual([x["rank"] for x in result], [1, 2])
        self.assertAlmostEqual(result[0]["similarity"], 1.0)
        self.assertAlmostEqual(result[1]["similarity"], 0.0)

    def test_search_only_scores_indexed_tenant_candidates(self):
        self.store.add("model-a", [
            chunk(f"foreign-{i}", f"foreign-user-{i}", f"foreign-doc-{i}", [1, 0])
            for i in range(200)
        ])
        checked = []
        original = sqlite_vector_index._scope_predicate

        def tracked(scope):
            predicate = original(scope)

            def allowed(user, matter, document, metadata):
                checked.append(user)
                return predicate(user, matter, document, metadata)

            return allowed

        scope = {"$or": [{"user_id": "alice"}, {"matter_id": {"$in": ["matter-1"]}}]}
        with patch.object(sqlite_vector_index, "_scope_predicate", side_effect=tracked):
            result = self.store.search("model-a", [1, 0], scope)
        self.assertEqual([hit["id"] for hit in result], ["a", "shared"])
        self.assertCountEqual(checked, ["alice", "bob"])

    def test_nested_scope_keeps_full_predicate(self):
        scope = {"$and": [
            {"$or": [{"user_id": {"$eq": "alice"}}, {"matter_id": "matter-1"}]},
            {"document_id": {"$in": ["doc-a", "doc-b"]}},
        ]}
        result = self.store.search("model-a", [1, 0], scope)
        self.assertEqual([hit["id"] for hit in result], ["a"])
        scope = {"user_id": "alice", "$or": [
            {"document_id": "doc-a"}, {"document_id": "doc-b"}
        ]}
        self.assertEqual(
            [hit["id"] for hit in self.store.search("model-a", [1, 0], scope)], ["a"]
        )

    def test_unscoped_and_unsafe_filters_rejected(self):
        for scope in [None, {}, {"document_id": "doc-b"},
                      {"user_id": {"$ne": "alice"}},
                      {"$or": [{"user_id": "alice"}, {"document_id": "doc-b"}]}]:
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.store.search("model-a", [1, 0], scope)
        with self.assertRaises(ValueError):
            self.store.search("model-a", [1, 0], {"user_id": "alice", "unknown": "x"})
        self.assertEqual(self.store.search("model-a", [1, 0], {"user_id": "' OR 1=1 --"}), [])

    def test_all_read_paths_reject_malicious_filters(self):
        readers = [
            lambda scope: self.store.search("model-a", [1, 0], scope),
            lambda scope: self.store.document_chunks("model-a", "doc-b", scope),
            lambda scope: self.store.keyword_search("model-a", "legal", scope),
        ]
        for read in readers:
            for scope in [
                {"user_id": "alice", "user_id) OR 1=1 --": "bob"},
                {"user_id": "alice", "document_id": {"$ne": "doc-a"}},
                {"$or": [{"user_id": "alice"}, {"document_id": "doc-b"}]},
            ]:
                with self.assertRaises(ValueError):
                    read(scope)
            self.assertEqual(read({"user_id": "' OR 1=1 --"}), [])
            self.assertEqual(read({"user_id": "alice", "document_id": "doc-b"}), [])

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


    def test_keyword_matches_are_collection_and_tenant_scoped(self):
        self.store.add("model-b", [chunk("other", "alice", "doc-other", [1, 0])])
        hits = self.store.keyword_search("model-a", "legal passage", {"user_id": "alice"})
        self.assertEqual([hit["id"] for hit in hits], ["a"])
        with self.assertRaises(ValueError):
            self.store.keyword_search("model-a", "legal", None)
        self.store.delete_ids("model-a", ["a"])
        self.assertEqual(
            self.store.keyword_search("model-a", "legal", {"user_id": "alice"}), []
        )
        self.assertEqual(
            self.store.keyword_search("model-b", "legal", {"user_id": "alice"})[0]["id"],
            "other",
        )

    def test_revocation_and_deletion_apply_to_all_models(self):
        self.store.add("model-b", [chunk("shared", "bob", "doc-shared", [1, 0], "matter-1")])
        self.store.retag_everywhere("doc-shared", owner="alice", matter="")
        for name in ("model-a", "model-b"):
            self.assertEqual(
                self.store.keyword_search(name, "legal", {"matter_id": "matter-1"}), []
            )
            self.assertEqual(
                self.store.document_chunks(name, "doc-shared", {"user_id": "bob"}), []
            )
            self.assertTrue(self.store.document_chunks(name, "doc-shared", {"user_id": "alice"}))
        self.store.delete_document_everywhere("doc-shared")
        for name in ("model-a", "model-b"):
            self.assertFalse(self.store.has_document(name, "doc-shared"))
            self.assertNotIn("shared", self.store.embeddings(name, ["shared"]))

    def test_embeddings_and_dimensions(self):
        self.assertEqual(self.store.dimensions("model-a"), 2)
        self.assertIsNone(self.store.dimensions("missing"))
        self.assertEqual(self.store.embeddings("model-a", ["a", "missing"]), {"a": [1, 0]})


if __name__ == "__main__":
    unittest.main()
