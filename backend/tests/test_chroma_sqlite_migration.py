"""Real Chroma fixture migration tests; no production data."""
import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from app.services.sqlite_vector_index import SQLiteVectorIndex

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "migrate_chroma_to_sqlite.py"


def manifest(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file()
    }


def run_migration(source, destination):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--source-backup", str(source),
         "--destination", str(destination)],
        capture_output=True, text=True, env=os.environ.copy(), check=False,
    )


@unittest.skipUnless(importlib.util.find_spec('chromadb'), 'Legacy migration environment only')
class MigrationTests(unittest.TestCase):
    def test_real_chroma_backup_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "legacy"
            destination = root / "vectors.sqlite3"
            # Create the legacy fixture in a child process so every writer
            # has stopped before the copy begins.
            code = """
import sys
import chromadb
from chromadb.config import Settings
c = chromadb.PersistentClient(path=sys.argv[1], settings=Settings(anonymized_telemetry=False))
for name, vectors in [('model-one', [[1,0],[0,1]]), ('model-two', [[1,0,0],[0,1,0]])]:
    col = c.get_or_create_collection(name)
    col.add(ids=['a','b'], embeddings=vectors, documents=['Patent claim', 'Private document'],
        metadatas=[{'user_id':'alice','document_id':'doc-a','matter_id':'shared','chunk_index':0},
                   {'user_id':'bob','document_id':'doc-b','chunk_index':0}])
"""
            subprocess.run([sys.executable, "-c", code, str(source)], check=True)
            before = manifest(source)
            result = run_migration(source, destination)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(manifest(source), before)
            db = SQLiteVectorIndex(destination)
            for name, vector in (("model-one", [1,0]), ("model-two", [1,0,0])):
                self.assertEqual(db.count(name), 2)
                self.assertEqual(db.embeddings(name, ["a"])["a"], vector)
                self.assertEqual([x["id"] for x in db.search(name, vector, {"user_id":"alice"})], ["a"])
                self.assertEqual([x["id"] for x in db.keyword_search(name,"patent",{"matter_id":"shared"})], ["a"])
                self.assertEqual(db.document_chunks(name,"doc-b",{"user_id":"alice"}), [])
            destination_before = manifest(root)
            result = run_migration(source, destination)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(manifest(root), destination_before)

    def test_invalid_source_does_not_publish_partial_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "legacy"
            destination = root / "vectors.sqlite3"
            code = """
import sys
import chromadb
c = chromadb.PersistentClient(path=sys.argv[1])
col = c.get_or_create_collection('model-one')
col.add(ids=['bad'], embeddings=[[1,0]], documents=['No owner'],
    metadatas=[{'document_id':'bad'}])
"""
            subprocess.run([sys.executable, "-c", code, str(source)], check=True)
            before = manifest(source)
            result = run_migration(source, destination)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(destination.exists())
            self.assertEqual(manifest(source), before)


if __name__ == "__main__":
    unittest.main()
