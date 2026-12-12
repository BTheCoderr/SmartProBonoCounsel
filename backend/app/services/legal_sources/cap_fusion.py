"""Combine independently ranked case IDs without mixing score scales."""


def fuse_rankings(rankings: list[list[str]], limit: int = 10) -> list[str]:
    if not 1 <= limit <= 100:
        raise ValueError("Invalid result limit")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, case_id in enumerate(dict.fromkeys(ranking), 1):
            scores[case_id] = scores.get(case_id, 0.0) + 1 / (60 + rank)
    return sorted(scores, key=lambda case_id: (-scores[case_id], case_id))[:limit]
