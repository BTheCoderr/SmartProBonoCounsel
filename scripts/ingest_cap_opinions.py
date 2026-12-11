#!/usr/bin/env python3
"""Import a reviewed Rhode Island CAP JSONL batch into a separate local archive."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.legal_sources.case_archive import ingest, normalize_ri_opinions


def records(path, corpus):
    with path.open("rb") as stream:
        for index in range(1001):
            line = stream.readline(8 * 1024 * 1024 + 1)
            if not line:
                break
            if index == 1000 or len(line) > 8 * 1024 * 1024:
                raise ValueError("Split export into batches of at most 1000 cases and 8 MiB per line")
            for opinion in normalize_ri_opinions(json.loads(line)):
                opinion["corpus"] = corpus
                yield opinion


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--corpus", required=True, help="Operator-assigned reviewed export version")
    parser.add_argument("--apply", required=True, action="store_true", help="Explicitly write local archive")
    args = parser.parse_args()
    if not args.corpus.strip() or len(args.corpus) > 120:
        parser.error("Corpus version must be nonempty and at most 120 characters")
    if args.input.resolve() == args.archive.resolve():
        parser.error("Input and archive must be different files")
    print(json.dumps(ingest(args.archive, records(args.input, args.corpus)), indent=2))
