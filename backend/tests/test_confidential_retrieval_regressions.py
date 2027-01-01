"""Confidential document retrieval must remain scoped across search modes."""

import pytest

from app.services.sqlite_vector_index import SQLiteVectorIndex


def test_retrieval_isolation_after_ownership_transfer_and_restart(tmp_path):
    path = tmp_path / "confidential.sqlite3"
    index = SQLiteVectorIndex(path)
    collection = "legal"
    index.add(
        collection,
        [
            {
                "id": "restricted",
                "text": "confidential settlement marker",
                "embedding": [1.0, 0.0],
                "metadata": {
                    "user_id": "former-member",
                    "matter_id": "restricted-matter",
                    "document_id": "restricted-document",
                },
            },
            {
                "id": "allowed",
                "text": "confidential settlement marker",
                "embedding": [0.9, 0.1],
                "metadata": {
                    "user_id": "former-member",
                    "matter_id": "allowed-matter",
                    "document_id": "allowed-document",
                },
            },
        ],
    )
    before = {"user_id": "former-member"}
    assert {h["id"] for h in index.search(collection, [1.0, 0.0], before)} == {
        "restricted", "allowed"
    }
    index.retag(collection, "restricted-document", owner="matter-owner")
    index = SQLiteVectorIndex(path)
    scope = {
        "$or": [
            {"user_id": "former-member"},
            {"matter_id": {"$in": ["allowed-matter"]}},
        ]
    }
    assert [h["id"] for h in index.search(collection, [1.0, 0.0], scope)] == ["allowed"]
    assert [h["id"] for h in index.keyword_search(collection, "settlement", scope)] == [
        "allowed"
    ]
    assert index.document_chunks(collection, "restricted-document", scope) == []
    owner = {"user_id": "matter-owner"}
    assert [h["id"] for h in index.search(collection, [1.0, 0.0], owner)] == ["restricted"]
    assert [h["id"] for h in index.keyword_search(collection, "settlement", owner)] == [
        "restricted"
    ]
    chunks = index.document_chunks(collection, "restricted-document", owner)
    assert len(chunks) == 1
    assert chunks[0]["metadata"]["user_id"] == "matter-owner"


@pytest.mark.parametrize(
    "scope",
    [
        {},
        {"matter_id": {"$in": []}},
        {"$or": [{"user_id": "authorized"}, {"document_id": "restricted"}]},
    ],
)
def test_unscoped_retrieval_rejected(tmp_path, scope):
    index = SQLiteVectorIndex(tmp_path / "scope.sqlite3")
    with pytest.raises(ValueError, match="scope required"):
        index.search("legal", [1.0, 0.0], scope)
    with pytest.raises(ValueError, match="scope required"):
        index.keyword_search("legal", "settlement", scope)
    with pytest.raises(ValueError, match="scope required"):
        index.document_chunks("legal", "restricted", scope)
