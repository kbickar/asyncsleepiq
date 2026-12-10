"""Error messages report the status, not the response object or body."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from asyncsleepiq.api import SleepIQAPI
from asyncsleepiq.exceptions import SleepIQAPIException, SleepIQLoginException

SESSION_KEY = "session-key-value"


def _response(status: int) -> tuple[MagicMock, MagicMock]:
    resp = MagicMock()
    resp.status = status
    resp.text = AsyncMock(return_value=f"echo _k={SESSION_KEY}")
    resp.__repr__ = lambda self: f"<ClientResponse(https://example.invalid/rest/bed?_k={SESSION_KEY})>"
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=resp)
    context.__aexit__ = AsyncMock(return_value=False)
    return context, resp


def _api(method: str, context: MagicMock) -> SleepIQAPI:
    session = MagicMock()
    getattr(session, method).return_value = context
    api = SleepIQAPI(client_session=session)
    api.key = SESSION_KEY
    return api


def test_api_error_reports_status_only():
    context, resp = _response(400)
    api = _api("get", context)

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed/test-bed/sleepNumberFavorite"))

    assert err.value.code == 400
    assert err.value.message == "API call error response 400"
    assert SESSION_KEY not in str(err.value)
    resp.text.assert_not_awaited()


def test_login_error_reports_status_only():
    context, resp = _response(400)
    api = _api("put", context)

    with pytest.raises(SleepIQLoginException) as err:
        asyncio.run(api.login_key("user@example.invalid", "pw"))

    assert str(err.value) == "Unexpected response code: 400"
    resp.text.assert_not_awaited()
