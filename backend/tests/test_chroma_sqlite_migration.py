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
    env = os.environ.copy()
    # Direct script execution puts scripts/, not backend/, on sys.path.
    # Mirror the documented migration environment in the child process.
    backend = str(SCRIPT.parent.parent / "backend")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [backend, env.get("PYTHONPATH")]))
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--source-backup", str(source),
         "--destination", str(destination)],
        capture_output=True, text=True, env=env, check=False,
    )


class PublicationTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("migration", SCRIPT)
        self.migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.migration)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.destination = self.root / "vectors.sqlite3"

    def test_dangling_link_cannot_redirect_publication(self):
        target = self.root / "unexpected"
        self.destination.symlink_to(target)
        with self.assertRaises(FileExistsError):
            self.migration.migrate(None, self.destination)
        self.assertFalse(target.exists())
        self.assertTrue(self.destination.is_symlink())

    def test_stale_sidecars_are_preserved(self):
        for suffix in ("-wal", "-shm", "-journal"):
            with self.subTest(suffix=suffix):
                sidecar = Path(str(self.destination) + suffix)
                sidecar.write_bytes(b"previous database")
                with self.assertRaises(FileExistsError):
                    self.migration.migrate(None, self.destination)
                self.assertEqual(sidecar.read_bytes(), b"previous database")
                self.assertFalse(self.destination.exists())
                sidecar.unlink()

    def test_late_sidecar_aborts_publication_and_cleans_staging(self):
        sidecar = Path(str(self.destination) + "-wal")

        class Client:
            def list_collections(self):
                sidecar.touch()
                return []

        with self.assertRaises(FileExistsError):
            self.migration.migrate(Client(), self.destination)
        self.assertEqual(list(self.root.iterdir()), [sidecar])

    def test_backup_link_rejected_before_opening_chroma(self):
        source = self.root / "legacy"
        source.mkdir()
        (source / "chroma.sqlite3").touch()
        (source / "segment").symlink_to(self.root / "outside")
        result = run_migration(source, self.destination)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must not contain symbolic links", result.stderr)
        self.assertFalse(self.destination.exists())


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
