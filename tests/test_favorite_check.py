"""has_favsleepnumber reports support without logging in again."""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from asyncsleepiq.api import SleepIQAPI
from asyncsleepiq.consts import Side
from asyncsleepiq.sleeper import SleepIQSleeper


def _sleeper(status: int) -> tuple[SleepIQSleeper, MagicMock]:
    resp = MagicMock()
    resp.status = status
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=resp)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.get.return_value = context
    api = SleepIQAPI(client_session=session)
    api.key = "key"
    return SleepIQSleeper(api, "test-bed", "sleeper", Side.LEFT), session


@pytest.mark.parametrize(("status", "expected"), [(200, True), (404, False)])
def test_has_favsleepnumber(status: int, expected: bool):
    sleeper, session = _sleeper(status)

    assert asyncio.run(sleeper.has_favsleepnumber()) is expected

    session.get.assert_called_once()
    assert session.get.call_args.args[0].endswith("/bed/test-bed/sleepNumberFavorite")
    session.put.assert_not_called()
    session.post.assert_not_called()
