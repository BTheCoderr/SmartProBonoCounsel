"""Operator/test retrieval of official Rhode Island record-relief statutes."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser

import httpx

SOURCES = {
    "12-1-12": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1/12-1-12.htm",
    "12-1-12.2": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1/12-1-12.2.htm",
    "12-1.3-1": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1.3/12-1.3-1.htm",
    "12-1.3-3": "https://webserver.rilegislature.gov/statutes/title12/12-1.3/12-1.3-3.htm",
    "12-1.3-4": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1.3/12-1.3-4.HTM",
    "12-1.3-5": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1.3/12-1.3-5.htm",
    "12-1-12.1": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1/12-1-12.1.htm",
    "12-1.3-2": "https://webserver.rilegislature.gov/Statutes/TITLE12/12-1.3/12-1.3-2.htm",
}
MAX_BYTES = 256 * 1024


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


@dataclass(frozen=True)
class Statute:
    section: str
    url: str
    text: str
    text_sha256: str
    fetched_at: str
    retrieval_mode: str = "live"


async def fetch_statute(section: str) -> Statute:
    """One request, fixed official URL, no redirects or automatic retries."""
    url = SOURCES[section]
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        async with client.stream("GET", url, headers={"User-Agent": "SmartProBono-Counsel/0.1 (statute research)"}) as response:
            response.raise_for_status()
            if "html" not in response.headers.get("content-type", "").lower():
                raise ValueError("Expected official HTML")
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise ValueError("Statute response exceeds size limit")
            encoding = response.encoding or "utf-8"
    parser = _Text()
    parser.feed(body.decode(encoding, errors="strict"))
    text = " ".join(" ".join(parser.parts).split())
    if section not in text or len(text) < 300:
        raise ValueError("Expected statute section missing")
    return Statute(section, url, text, sha256(text.encode()).hexdigest(), datetime.now(timezone.utc).isoformat())
