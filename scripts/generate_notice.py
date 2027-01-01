#!/usr/bin/env python3
# Modified from CaseCite by SmartProBono Counsel.
# Upstream copyright 2026 Thomas Unise. See LICENSE and NOTICE.md.
"""
Regenerate NOTICE.md from the dependency sets that actually ship.

Python: every package pinned in backend/requirements.lock (the hash-pinned set
the Docker image installs), with license metadata from the PyPI JSON API.
Frontend and Word add-in: production (non-dev) packages in their npm lockfiles.

Run after any dependency change:
    python3 scripts/generate_notice.py            # rewrite NOTICE.md
    python3 scripts/generate_notice.py --check    # exit 1 if NOTICE.md is stale

Needs network access to pypi.org. Standard library only.
"""

import argparse
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "backend" / "requirements.lock"
PACKAGE_LOCK = ROOT / "frontend" / "package-lock.json"
WORD_PACKAGE_LOCK = ROOT / "word-addin" / "package-lock.json"
NOTICE = ROOT / "NOTICE.md"

# Licences that cannot be redistributed inside an Apache-2.0 program: copyleft
# that would impose its own terms on the combination, and source-available or
# non-commercial-only terms.
FORBIDDEN = (
    "AGPL",
    "GPL",
    "SSPL",
    "BUSL",
    "BSL-1",
    "COMMONS CLAUSE",
    "NONCOMMERCIAL",
    "NON-COMMERCIAL",
    "-NC",
)
# ...except these, which contain "GPL" but are acceptable: LGPL libraries used
# unmodified as dynamically linked dependencies.
ALLOWED_GPL_FAMILY = ("LGPL",)

# Packages whose PyPI `license` field is the full license text rather than a
# name, so nothing short can be derived from the metadata.
LICENSE_OVERRIDES = {
    "tiktoken": "MIT",
}

HEADER = """# Third-party notices

SmartProBono Counsel, derived from CaseCite
Copyright 2026 Thomas Unise (upstream CaseCite)

Counsel modifies the Apache-2.0 CaseCite baseline. See
`docs/counsel-independence-audit.md` for provenance and change inventory.
Retain upstream notices.

The project is licensed under the Apache License 2.0 (see `LICENSE`). It is built
on the open-source packages below, each distributed under its own license.
This file inventories runtime package license metadata. It does not reproduce
all license texts. Many Python and system package notices are supplied with
packages; frontend and Word package repositories are linked below. Package
metadata alone does not establish notice completeness. Verify and include all
required license texts in distributed artifacts.

This file is generated — do not edit it by hand. Regenerate it whenever
`backend/requirements.lock`, `frontend/package-lock.json`, or
`word-addin/package-lock.json` changes:

```bash
python3 scripts/generate_notice.py
```

The application lockfile license policy rejects GPL, AGPL, SSPL, BUSL, Commons
Clause and non-commercial terms. This is not a claim about all software in
the container's Debian/base-image layers. `psycopg2-binary` is LGPL and is used unmodified as a
dynamically linked library. PyMuPDF (AGPL) is deliberately not a dependency
(see `backend/requirements.txt`).
"""

FOOTER = """
## System packages (Docker image)

The image is built on `python:3.11-slim` (Debian) and installs nginx, curl,
gosu, libmagic, libffi and tesseract-ocr from the Debian archive. Each is
distributed under its own license; the copyright and license files are inside
the image at `/usr/share/doc/<package>/copyright`.

## Tokenizer encoding

The build caches `cl100k_base` from the upstream tiktoken encoding source.
The [upstream maintainer clarification](https://github.com/openai/tiktoken/issues/92)
confirms the encoding files are covered by the [MIT license](https://github.com/openai/tiktoken/blob/main/LICENSE).
Preserve the applicable tiktoken copyright and license notice with the encoding;
verify its checksum and notice inclusion for the exact candidate before distributing.

## Fonts

Inter, JetBrains Mono and Source Serif 4 are distributed under the SIL Open
Font License 1.1.
"""


def locked_python_packages() -> list[tuple[str, str]]:
    """(name, version) for every pin in requirements.lock."""
    pins = []
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;\\]+)", line)
        if match:
            pins.append((match.group(1), match.group(2)))
    return pins


def _short(text: str | None) -> str | None:
    """A license field is usable only if it is a name, not a pasted license text."""
    if not text:
        return None
    text = text.strip()
    if not text or "\n" in text or len(text) > 60:
        return None
    return text


def pypi_metadata(pin: tuple[str, str]) -> tuple[str, str, str, str]:
    name, version = pin
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310  # nosec B310 - fixed https host
        info = json.load(response)["info"]
    classifiers = [
        c.split(" :: ")[-1] for c in info.get("classifiers") or [] if c.startswith("License ::")
    ]
    license_name = (
        LICENSE_OVERRIDES.get(name)
        or _short(info.get("license_expression"))
        or _short(info.get("license"))
        or (" AND ".join(classifiers) if classifiers else None)
        or "See project page"
    )
    urls = info.get("project_urls") or {}
    homepage = (
        info.get("home_page")
        or urls.get("Homepage")
        or urls.get("Repository")
        or urls.get("Source")
        or f"https://pypi.org/project/{name}/"
    )
    return name, version, license_name, homepage


def frontend_packages(lock: Path = PACKAGE_LOCK) -> list[tuple[str, str, str, str]]:
    """Production packages from package-lock.json (lockfile v3 carries licenses)."""
    packages = json.loads(lock.read_text(encoding="utf-8"))["packages"]
    rows = set()
    for path, meta in packages.items():
        if not path or meta.get("dev"):
            continue
        name = path.rsplit("node_modules/", 1)[-1]
        rows.add(
            (
                name,
                meta.get("version", ""),
                meta.get("license") or "See project page",
                f"https://www.npmjs.com/package/{name}",
            )
        )
    return sorted(rows, key=lambda r: (r[0].lower(), r[1]))


def table(rows: list[tuple[str, str, str, str]]) -> str:
    lines = ["| Package | Version | License |", "|---|---|---|"]
    for name, version, license_name, url in rows:
        license_name = license_name.replace("|", "/")
        lines.append(f"| [{name}]({url}) | {version} | {license_name} |")
    return "\n".join(lines)


def forbidden(rows: list[tuple[str, str, str, str]]) -> list[str]:
    bad = []
    for name, version, license_name, _ in rows:
        upper = license_name.upper()
        for marker in ALLOWED_GPL_FAMILY:
            upper = upper.replace(marker, "")
        if any(marker in upper for marker in FORBIDDEN):
            bad.append(f"{name} {version}: {license_name}")
    return bad



def supplemental_python_notices(pins: list[tuple[str, str]]) -> str:
    """Return reviewed attribution only for the exact installed-release pins."""
    active = set(pins)
    rows = []
    if ("opentelemetry-util-http", "0.66b2") in active:
        rows.append(
            "- **opentelemetry-util-http 0.66b2** — Copyright The OpenTelemetry Authors;\n"
            "  Apache-2.0. [Source release](https://github.com/open-telemetry/opentelemetry-python-contrib/tree/v0.66b2/util/opentelemetry-util-http) and\n"
            "  [license](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.66b2/LICENSE)."
        )
    if ("pinecone-plugin-interface", "0.0.7") in active:
        rows.append(
            "- **pinecone-plugin-interface 0.0.7** — Author: Pinecone Systems, Inc.\n"
            "  (Apache-2.0, [version-specific PyPI metadata](https://pypi.org/project/pinecone-plugin-interface/0.0.7/)).\n"
            "  Original source notice completeness remains to be verified."
        )
    if not rows:
        return ""
    return (
        "\n\n## Supplemental Python attribution\n\n"
        "The following reviewed releases did not include a standalone license or\n"
        "notice file in their installed Python distribution records. The Apache-2.0\n"
        "license text is supplied in `LICENSE`. These attributions supplement, rather\n"
        "than replace, any required upstream notices.\n\n"
        + "\n".join(rows)
    )


def build() -> tuple[str, list[str]]:
    pins = locked_python_packages()
    with ThreadPoolExecutor(max_workers=8) as pool:
        python_rows = sorted(pool.map(pypi_metadata, pins), key=lambda r: r[0].lower())
    npm_rows = frontend_packages()
    word_rows = frontend_packages(WORD_PACKAGE_LOCK)
    text = (
        HEADER
        + "\n## Python (backend image)\n\n"
        + f"{len(python_rows)} packages pinned in `backend/requirements.lock`. The lock is\n"
        + "universal, so it includes a few packages that install only on some platforms.\n\n"
        + table(python_rows)
        + supplemental_python_notices(pins)
        + "\n\n## JavaScript (frontend bundle)\n\n"
        + f"{len(npm_rows)} production packages in `frontend/package-lock.json`.\n\n"
        + table(npm_rows)
        + "\n\n## JavaScript (Word add-in bundle)\n\n"
        + f"{len(word_rows)} production packages in `word-addin/package-lock.json`.\n\n"
        + table(word_rows)
        + "\n"
        + FOOTER
    )
    return text, forbidden(python_rows) + forbidden(npm_rows) + forbidden(word_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate NOTICE.md from the lock files")
    parser.add_argument(
        "--check", action="store_true", help="Do not write; exit 1 if NOTICE.md is out of date"
    )
    args = parser.parse_args()

    text, bad = build()
    if bad:
        print("ERROR: dependencies with a license that cannot ship inside an Apache-2.0 program:")
        for entry in bad:
            print(f"  - {entry}")
        sys.exit(1)

    if args.check:
        current = NOTICE.read_text(encoding="utf-8") if NOTICE.exists() else ""
        if current != text:
            print("NOTICE.md is out of date - run: python3 scripts/generate_notice.py")
            sys.exit(1)
        print("NOTICE.md is up to date")
        return

    NOTICE.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {NOTICE}")


if __name__ == "__main__":
    main()
