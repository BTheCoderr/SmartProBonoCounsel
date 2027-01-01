"""Regression tests for the read-only distribution evidence collector."""

import hashlib
import importlib.metadata as metadata
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from collect_python_license_evidence import collect


class CollectEvidenceTests(unittest.TestCase):
    def test_installed_notices_and_native_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            root = parent / "site-packages"
            root.mkdir()
            (parent / "LICENSE-outside").write_bytes(b"not part of distribution")
            info = root / "example-1.0.dist-info"
            info.mkdir()
            (info / "METADATA").write_text("Name: example\nVersion: 1.0\n")
            (info / "licenses").mkdir()
            license_path = info / "licenses" / "MIT.txt"
            license_path.write_bytes(b"example license text\n")
            (info / "NOTICE").write_bytes(b"example notice\n")
            (info / "LICENSE-link").symlink_to(parent / "LICENSE-outside")
            (root / "example.libs").mkdir()
            (root / "example.libs" / "libexample.so.1").touch()
            (info / "RECORD").write_text(
                "example-1.0.dist-info/METADATA,,\n"
                "example-1.0.dist-info/licenses/MIT.txt,,\n"
                "example-1.0.dist-info/NOTICE,,\n"
                "example.libs/libexample.so.1,,\n"
                "example-1.0.dist-info/LICENSE-missing,,\n"
                "example-1.0.dist-info/LICENSE-link,,\n"
                "../LICENSE-outside,,\n"
            )
            buffer = io.BytesIO()
            manifest = collect(metadata.distributions(path=[str(root)]), buffer)
            self.assertEqual(len(manifest), 1)
            row = manifest[0]
            self.assertEqual(row["name"], "example")
            self.assertEqual(row["version"], "1.0")
            self.assertTrue(row["record_available"])
            self.assertEqual(row["native_files"], ["example.libs/libexample.so.1"])
            self.assertEqual(len(row["notice_files"]), 2)
            self.assertEqual(len(row["uncollected_notices"]), 3)
            buffer.seek(0)
            with tarfile.open(fileobj=buffer, mode="r:gz") as archive:
                self.assertEqual(json.load(archive.extractfile("manifest.json")), manifest)
                for notice in row["notice_files"]:
                    data = archive.extractfile(notice["archive_path"]).read()
                    self.assertEqual(hashlib.sha256(data).hexdigest(), notice["sha256"])
                    self.assertEqual(data, (root / notice["path"]).read_bytes())
                self.assertEqual(len(archive.getnames()), 3)

    def test_missing_record_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            info = Path(directory) / "example-1.0.dist-info"
            info.mkdir()
            (info / "METADATA").write_text("Name: example\nVersion: 1.0\n")
            buffer = io.BytesIO()
            row = collect(metadata.distributions(path=[directory]), buffer)[0]
            self.assertFalse(row["record_available"])
            self.assertEqual(row["notice_files"], [])


if __name__ == "__main__":
    unittest.main()
