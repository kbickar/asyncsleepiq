"""Error messages carry the response body, not the response object."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientPayloadError
import pytest

from asyncsleepiq.api import ERROR_BODY_LIMIT, SleepIQAPI
from asyncsleepiq.exceptions import SleepIQAPIException, SleepIQLoginException

SESSION_KEY = "session-key-value"


def _response(status: int, text: AsyncMock) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.text = text
    resp.__repr__ = lambda self: f"<ClientResponse(https://example.invalid/rest/bed?_k={SESSION_KEY})>"
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=resp)
    context.__aexit__ = AsyncMock(return_value=False)
    return context


def _api(method: str, context: MagicMock) -> SleepIQAPI:
    session = MagicMock()
    getattr(session, method).return_value = context
    api = SleepIQAPI(client_session=session)
    api.key = SESSION_KEY
    return api


def test_api_error_includes_body_without_session_key():
    api = _api("get", _response(400, AsyncMock(return_value='{"error": "bad"}')))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed/test-bed/sleepNumberFavorite"))

    assert err.value.code == 400
    assert '{"error": "bad"}' in err.value.message
    assert SESSION_KEY not in str(err.value)
    assert "bound method" not in str(err.value)


def test_api_error_truncates_long_body():
    api = _api("get", _response(400, AsyncMock(return_value="x" * (ERROR_BODY_LIMIT * 2))))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed"))

    assert err.value.message.endswith("x" * ERROR_BODY_LIMIT)
    assert "x" * (ERROR_BODY_LIMIT + 1) not in err.value.message


def test_api_error_with_unreadable_body():
    api = _api("get", _response(400, AsyncMock(side_effect=ClientPayloadError("broken"))))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed"))

    assert "<unreadable response body>" in err.value.message
    assert SESSION_KEY not in str(err.value)


def test_login_error_includes_body():
    api = _api("put", _response(400, AsyncMock(return_value="rejected")))

    with pytest.raises(SleepIQLoginException) as err:
        asyncio.run(api.login_key("user@example.invalid", "pw"))

    assert str(err.value) == "Unexpected response code: 400\nrejected"
