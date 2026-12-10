"""Error messages carry a bounded, redacted body, not the response object."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientPayloadError
import pytest

from asyncsleepiq.api import ERROR_BODY_LIMIT, SleepIQAPI
from asyncsleepiq.exceptions import (
    SleepIQAPIException,
    SleepIQLoginException,
    SleepIQTimeoutException,
)

SESSION_KEY = "session-key-value"


def _response(status: int, read: AsyncMock) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.content.read = read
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
    api = _api("get", _response(400, AsyncMock(return_value=b'{"error": "bad"}')))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed/test-bed/sleepNumberFavorite"))

    assert err.value.code == 400
    assert err.value.message == 'API call error response 400\n{"error": "bad"}'
    assert SESSION_KEY not in str(err.value)


def test_api_error_reads_a_bounded_body():
    read = AsyncMock(return_value=b"x" * ERROR_BODY_LIMIT)
    api = _api("get", _response(400, read))

    with pytest.raises(SleepIQAPIException):
        asyncio.run(api.get("bed"))

    read.assert_awaited_once_with(ERROR_BODY_LIMIT)


def test_api_error_redacts_echoed_session_key():
    body = f"not found: /rest/bed?_k={SESSION_KEY}".encode()
    api = _api("get", _response(400, AsyncMock(return_value=body)))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed"))

    assert SESSION_KEY not in str(err.value)
    assert "_k=<redacted>" in err.value.message


def test_api_error_escapes_control_characters():
    api = _api("get", _response(400, AsyncMock(return_value=b"bad\nFAKE LOG LINE\x1b[31m")))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed"))

    assert err.value.message == "API call error response 400\nbad\\nFAKE LOG LINE\\x1b[31m"


def test_api_error_with_unreadable_body():
    api = _api("get", _response(400, AsyncMock(side_effect=ClientPayloadError("broken"))))

    with pytest.raises(SleepIQAPIException) as err:
        asyncio.run(api.get("bed"))

    assert err.value.message == "API call error response 400\n<unreadable response body>"


def test_api_error_body_timeout_is_a_timeout():
    api = _api("get", _response(400, AsyncMock(side_effect=asyncio.TimeoutError)))

    with pytest.raises(SleepIQTimeoutException):
        asyncio.run(api.get("bed"))


def test_login_error_omits_body():
    read = AsyncMock(return_value=b'{"login": "user@example.invalid"}')
    api = _api("put", _response(400, read))

    with pytest.raises(SleepIQLoginException) as err:
        asyncio.run(api.login_key("user@example.invalid", "pw"))

    assert str(err.value) == "Unexpected response code: 400"
    read.assert_not_awaited()
