# SmartProBono Counsel. See LICENSE and NOTICE.md.
"""Collect actual Python license/notice files from an installed candidate.

Write a gzip-compressed tar archive to stdout. No packages are imported, no
network requests are made, and no files are written to the installed tree.
The manifest is review evidence, not a license-compliance certification.
"""

import csv
import hashlib
import importlib.metadata as metadata
import io
import json
import re
import sys
import tarfile
from pathlib import Path, PurePosixPath

NOTICE_NAME = re.compile(r"^(?:licen[cs]e|copying|notice|copyright|authors)(?:[._-].*)?$", re.I)
MAX_NOTICE_BYTES = 8 * 1024 * 1024


def is_notice(path):
    """Recognize metadata license directories and conventional notice names."""
    if any(part.endswith((".dist-info", ".egg-info")) for part in path.parts):
        if "licenses" in path.parts:
            return True
    return bool(NOTICE_NAME.fullmatch(path.name)) and path.suffix.lower() not in {
        ".py", ".pyc", ".pyo", ".so", ".dll", ".exe", ".dylib", ".pyd",
    }


def add_bytes(archive, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o644
    archive.addfile(info, io.BytesIO(data))


def recorded_paths(dist):
    # importlib.metadata.files can omit missing RECORD entries depending on
    # Python version. Keep them visible in the review manifest.
    record = dist.read_text("RECORD")
    if record is not None:
        return True, {row[0] for row in csv.reader(io.StringIO(record)) if row}
    files = dist.files
    return files is not None, {str(path) for path in files or []}


def collect(distributions, output):
    ordered = sorted(
        distributions,
        key=lambda d: (d.metadata.get("Name", "").lower(), d.version),
    )
    manifest = []
    with tarfile.open(fileobj=output, mode="w|gz") as archive:
        for index, dist in enumerate(ordered):
            available, records = recorded_paths(dist)
            row = {
                "name": dist.metadata.get("Name", ""),
                "version": dist.version,
                "record_available": available,
                "notice_files": [],
                "uncollected_notices": [],
                "native_files": [],
            }
            root = Path(dist.locate_file("")).resolve()
            for record in sorted(records):
                relative = PurePosixPath(str(record))
                if not is_notice(relative):
                    if not relative.is_absolute() and ".." not in relative.parts:
                        if re.search(r"\.so(?:\..*)?$|\.(?:dll|dylib|pyd)$", relative.name, re.I):
                            row["native_files"].append(str(relative))
                    continue
                path = Path(dist.locate_file(record))
                reason = None
                if (
                    relative.is_absolute()
                    or ".." in relative.parts
                    or not path.resolve().is_relative_to(root)
                ):
                    reason = "outside distribution root"
                elif not path.is_file():
                    reason = "missing or not a regular file"
                elif path.stat().st_size > MAX_NOTICE_BYTES:
                    reason = "notice exceeds size limit"
                if reason:
                    row["uncollected_notices"].append({"path": str(relative), "reason": reason})
                    continue
                data = path.read_bytes()
                if not data:
                    row["uncollected_notices"].append({"path": str(relative), "reason": "empty"})
                    continue
                if len(data) > MAX_NOTICE_BYTES:
                    row["uncollected_notices"].append({"path": str(relative), "reason": "notice exceeds size limit"})
                    continue
                member = f"notices/{index:04d}/{relative}"
                add_bytes(archive, member, data)
                row["notice_files"].append({
                    "path": str(relative),
                    "archive_path": member,
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
            manifest.append(row)
        add_bytes(archive, "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
    return manifest


if __name__ == "__main__":
    collect(metadata.distributions(), sys.stdout.buffer)
