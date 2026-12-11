#!/usr/bin/env python3
"""Archive selected GovInfo Title 35 sections from the fixed 2024 edition."""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


async def run(sections, apply):
    from app.database import AsyncSessionLocal
    from app.services.legal_sources.govinfo import archive_federal_section, fetch_federal_section

    snapshots = []
    for section in sections:
        snapshots.append(await fetch_federal_section(section))
        await asyncio.sleep(0.5)
    async with AsyncSessionLocal() as session:
        for snapshot in snapshots:
            await archive_federal_section(session, snapshot)
        if apply:
            await session.commit()
        else:
            await session.rollback()
    print(json.dumps({"applied": apply, "edition": "2024", "sections": [
        {"section": s.section, "sha256": s.text_sha256, "observed_at": s.fetched_at}
        for s in snapshots
    ]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections", nargs="+", choices=["101", "102", "103", "112"])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(list(dict.fromkeys(args.sections)), args.apply))
