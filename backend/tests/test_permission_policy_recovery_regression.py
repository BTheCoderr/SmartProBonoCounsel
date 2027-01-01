"""Prevent partial role updates from silently restoring default grants."""
from unittest.mock import AsyncMock

import pytest

from app.services import instance_settings, permissions


@pytest.mark.asyncio
async def test_partial_role_update_rejects_missing_policy_and_snapshot(monkeypatch):
    read = AsyncMock(side_effect=permissions.PolicyUnavailableError("unreadable"))
    write = AsyncMock()
    monkeypatch.setattr(permissions, "_read_store", read)
    monkeypatch.setattr(permissions, "_read_snapshot", lambda: None)
    monkeypatch.setattr(instance_settings, "set_secret", write)

    with pytest.raises(permissions.PolicyUnavailableError, match="Cannot update permissions"):
        await permissions.set_role_permissions("viewer", ["documents.view"])

    write.assert_not_awaited()
