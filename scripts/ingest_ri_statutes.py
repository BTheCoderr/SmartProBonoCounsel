#!/usr/bin/env python3
"""Fetch and archive allowlisted RI statutes; run after database migrations."""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


async def run(sections, apply):
    from app.database import AsyncSessionLocal
    from app.services.legal_sources.ri_archive import archive_statute
    from app.services.legal_sources.ri_statutes import fetch_statute

    snapshots = [await fetch_statute(section) for section in sections]
    async with AsyncSessionLocal() as session:
        for snapshot in snapshots:
            await archive_statute(session, snapshot)
        if apply:
            await session.commit()
        else:
            await session.rollback()
    print(json.dumps({"applied": apply, "sections": [
        {"section": s.section, "sha256": s.text_sha256, "observed_at": s.fetched_at}
        for s in snapshots
    ]}, indent=2))


if __name__ == "__main__":
    from app.services.legal_sources.ri_statutes import SOURCES

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections", nargs="+", choices=sorted(SOURCES))
    parser.add_argument("--apply", action="store_true", help="persist; default is rollback")
    args = parser.parse_args()
    asyncio.run(run(list(dict.fromkeys(args.sections)), args.apply))
