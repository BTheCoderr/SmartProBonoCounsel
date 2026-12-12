"""Regression coverage for live CourtListener opinion formats."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.courtlistener import CourtListenerService
from app.services.courtlistener_client import resolve_court_ids


def test_rhode_island_jurisdiction():
    assert resolve_court_ids(["Rhode Island", "ri"]) == ["ri"]


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["xml_scan", "html_anon_2020"])
async def test_opinion_body_fallback(field):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "id": 123,
        "cluster": "https://www.courtlistener.com/api/rest/v4/clusters/456/",
        "plain_text": "",
        field: "<opinion><p>Fictional &amp; illustrative opinion.</p></opinion>",
    }
    client = MagicMock()
    client.get = AsyncMock(return_value=response)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=client)
    context.__aexit__ = AsyncMock(return_value=False)
    with patch("app.services.courtlistener.cl_client", return_value=context):
        opinion = await CourtListenerService().get_opinion(123)
    assert opinion is not None
    assert opinion.cluster_id == 456
    assert opinion.text == "Fictional & illustrative opinion."
    client.get.assert_awaited_once()
