"""Structural authority metadata, not a binding-law determination.

Court identifiers are from trusted provider metadata. Never infer a target
forum from a search filter, and never infer holding, publication status,
precedential effect, or current validity from court hierarchy.
"""

STATE_HIGH = {"ri", "mass"}
FEDERAL_APPEALS = {"ca" + str(i) for i in range(1, 13)} | {"cadc", "cafc"}
# Deliberately small allowlist. Unknown courts remain unknown.
COURTS = {
    "scotus": ("federal", "highest"),
    "ri": ("US-RI", "highest"),
    "mass": ("US-MA", "highest"),
    "massappct": ("US-MA", "intermediate"),
    "rid": ("federal", "trial"),
    "mad": ("federal", "trial"),
}
COURTS.update({c: ("federal", "appellate") for c in FEDERAL_APPEALS})
FORUM_PARENT = {
    "rid": {"ca1", "scotus"},
    "mad": {"ca1", "scotus"},
    "massappct": {"mass"},
    "ca1": {"scotus"},
    "cafc": {"scotus"},
}


def authority_metadata(court_id, *, forum_id=None):
    court_id = court_id if isinstance(court_id, str) else ""
    forum_id = forum_id if isinstance(forum_id, str) else None
    system, level = COURTS.get(court_id, ("unknown", "unknown"))
    relationship = "unknown"
    if court_id in COURTS and forum_id in COURTS:
        if court_id == forum_id:
            relationship = "same_court"
        elif court_id in FORUM_PARENT.get(forum_id, set()):
            relationship = "higher_court_in_mapped_hierarchy"
        elif system != COURTS[forum_id][0]:
            relationship = "different_court_system"
        else:
            relationship = "other_court_same_system"
    return {
        "court_id": court_id or None,
        "court_system": system,
        "court_level": level,
        "forum_id": forum_id,
        "forum_relationship": relationship,
        "binding_status": "undetermined",
        "notice": "Court hierarchy only; issue, opinion type, publication status and current treatment require review.",
    }


def citation_relationships(target_cluster_id, flagged_passages):
    """Represent provider-reported citing relationships, not verified overruling."""
    if not isinstance(target_cluster_id, int) or target_cluster_id <= 0:
        return []
    edges = []
    seen = set()
    for item in flagged_passages[:10]:
        cid = item.get("id")
        if not isinstance(cid, int) or cid <= 0 or cid == target_cluster_id or cid in seen:
            continue
        if not item.get("context_found") or not item.get("snippet"):
            continue
        seen.add(cid)
        edges.append(
            {
                "from_cluster_id": cid,
                "to_cluster_id": target_cluster_id,
                "relationship": "provider_reported_citation",
                "treatment_signal": item.get("treatment"),
                "evidence": item["snippet"][:600],
                "validity": "undetermined",
            }
        )
    return edges


def classify_federal_authority(
    source_court: str,
    target_court: str,
    *,
    issue: str = "unknown",
    opinion_type: str = "unknown",
    precedential: bool | None = None,
) -> dict[str, str | bool]:
    """Assess hierarchy, not whether a particular holding controls."""
    classification = "unclassified"
    reason = "Federal issue and precedential majority must be established"
    ordinary_circuits = {f"ca{i}" for i in range(1, 12)} | {"cadc"}
    districts = {"rid": "ca1", "mad": "ca1"}
    known = ordinary_circuits | districts.keys() | {"scotus"}
    if issue == "federal" and opinion_type == "majority" and precedential is True:
        reason = "Court relationship not mapped"
        if source_court in known and target_court in known:
            if source_court == "scotus" or (
                source_court in ordinary_circuits
                and (source_court == target_court or districts.get(target_court) == source_court)
            ):
                classification = "potentially_binding"
                reason = "Same or superior federal appellate hierarchy"
            else:
                classification = "persuasive"
                reason = "Outside controlling appellate hierarchy"
    return {"classification": classification, "reason": reason, "treatment_verified": False}
