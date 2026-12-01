"""A pairing credential is exchanged; a ready bearer token is used as it is. Both must pass the shell read."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.t3code.errors import T3ClientError
from custom_components.t3code.t3_client import BEARER_TOKEN_MIN_LENGTH, T3Client

BASE = "https://pc.example.ts.net"
BEARER = "b" * 310


def test_short_credential_is_exchanged_then_validated() -> None:
    with (
        patch.object(T3Client, "exchange_pairing_credential", AsyncMock(return_value="exchanged")) as exchange,
        patch.object(T3Client, "shell_snapshot", AsyncMock(return_value={})) as snapshot,
    ):
        token = asyncio.run(T3Client.access_token_for(None, BASE, "  ABCDEF123456  "))

    assert token == "exchanged"
    exchange.assert_awaited_once_with(None, BASE, "ABCDEF123456")
    snapshot.assert_awaited_once()


def test_bearer_token_is_used_as_is_without_exchange() -> None:
    with (
        patch.object(T3Client, "exchange_pairing_credential", AsyncMock()) as exchange,
        patch.object(T3Client, "shell_snapshot", AsyncMock(return_value={})) as snapshot,
    ):
        token = asyncio.run(T3Client.access_token_for(None, BASE, BEARER + "\n"))

    assert token == BEARER
    exchange.assert_not_awaited()
    snapshot.assert_awaited_once()


def test_rejected_bearer_token_is_not_accepted() -> None:
    with patch.object(
        T3Client, "shell_snapshot", AsyncMock(side_effect=T3ClientError("rejected"))
    ), pytest.raises(T3ClientError):
        asyncio.run(T3Client.access_token_for(None, BASE, BEARER))


def test_threshold_separates_pairing_codes_from_bearer_tokens() -> None:
    assert len("ABCDEF123456") < BEARER_TOKEN_MIN_LENGTH <= len(BEARER)
