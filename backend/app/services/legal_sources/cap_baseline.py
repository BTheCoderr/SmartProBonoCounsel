"""Offline lexical retrieval baseline for CAP experiments, not legal advice."""

import re
from collections import Counter
from math import log


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def rank_cases(query: str, cases: list[dict], limit: int = 10) -> list[dict]:
    if not 1 <= limit <= 100 or len(cases) > 1000:
        raise ValueError("Research corpus or result limit exceeded")
    terms = set(tokens(query))
    if not terms or not cases:
        return []
    counts = [Counter(tokens(case["text"])) for case in cases]
    df = {term: sum(term in count for count in counts) for term in terms}
    avg = sum(sum(count.values()) for count in counts) / len(counts) or 1
    ranked = []
    for case, count in zip(cases, counts, strict=True):
        length = sum(count.values())
        score = 0.0
        for term in sorted(terms):
            freq = count[term]
            if freq:
                idf = log(1 + (len(cases) - df[term] + 0.5) / (df[term] + 0.5))
                score += idf * freq * 2.2 / (freq + 1.2 * (0.25 + 0.75 * length / avg))
        if score:
            ranked.append({"case": case, "score": score})
    ranked.sort(key=lambda hit: (-hit["score"], hit["case"]["source_id"]))
    return ranked[:limit]
