import pytest

from app.services.legal_sources.authority import classify_federal_authority


@pytest.mark.parametrize(
    ("source", "target", "expected"),
    [
        ("scotus", "rid", "potentially_binding"),
        ("ca1", "mad", "potentially_binding"),
        ("ca1", "ca1", "potentially_binding"),
        ("ca9", "rid", "persuasive"),
        ("rid", "mad", "persuasive"),
        ("rid", "rid", "persuasive"),
        ("ca1", "scotus", "persuasive"),
        ("cafc", "rid", "unclassified"),
        ("ri", "rid", "unclassified"),
        ("scotus", "unknown", "unclassified"),
    ],
)
def test_hierarchy(source, target, expected):
    result = classify_federal_authority(
        source, target, issue="federal", opinion_type="majority", precedential=True
    )
    assert result["classification"] == expected
    assert result["treatment_verified"] is False


@pytest.mark.parametrize(
    ("issue", "opinion", "precedential"),
    [
        ("state", "majority", True),
        ("unknown", "majority", True),
        ("federal", "dissent", True),
        ("federal", "concurrence", True),
        ("federal", "majority", None),
        ("federal", "majority", False),
    ],
)
def test_missing_prerequisites(issue, opinion, precedential):
    result = classify_federal_authority(
        "scotus", "rid", issue=issue, opinion_type=opinion, precedential=precedential
    )
    assert result["classification"] == "unclassified"
    assert result["treatment_verified"] is False
