"""Integration-style tests using mocked HTTP responses."""

import struct
import pytest
from unittest.mock import patch, MagicMock

from betclic_api.client import BetclicClient
from betclic_api.proto import encode_field_string, encode_field_varint, grpc_frame


def _make_frame(proto_bytes: bytes, flags: int = 0x00) -> bytes:
    return bytes([flags]) + struct.pack(">I", len(proto_bytes)) + proto_bytes


def _trailer() -> bytes:
    trailer_payload = b"grpc-status: 0\r\n"
    return _make_frame(trailer_payload, flags=0x80)


def _mock_response(body: bytes):
    resp = MagicMock()
    resp.status_code = 200
    resp.iter_content.return_value = [body]
    resp.close = MagicMock()
    return resp


def test_get_matches_empty_response():
    """Should return empty matches list without raising."""
    empty_body = _make_frame(b"") + _trailer()
    client = BetclicClient()
    with patch.object(client._session, "post", return_value=_mock_response(empty_body)):
        result = client.get_matches("football")
    assert isinstance(result["matches"], list)
    assert result["total"] == 0


def test_get_live_filters_correctly():
    """get_live should only return matches with is_live=True."""
    client = BetclicClient()
    from betclic_api.models import Match
    fake_matches = [
        Match(name="A - B", is_live=True),
        Match(name="C - D", is_live=False),
    ]
    with patch.object(client, "get_matches", return_value={"matches": fake_matches, "total": 2}):
        live = client.get_live("football")
    assert len(live) == 1
    assert live[0].name == "A - B"


def test_search_returns_empty_on_error():
    """search() should return [] on network error."""
    client = BetclicClient()
    with patch.object(client._session, "post", side_effect=Exception("network error")):
        result = client.search("PSG")
    assert result == []


def test_get_match_raises_on_http_error():
    """get_match should raise on non-200 response."""
    resp = MagicMock()
    resp.status_code = 403
    resp.raise_for_status.side_effect = Exception("403 Forbidden")
    client = BetclicClient()
    with patch.object(client._session, "post", return_value=resp):
        with pytest.raises(Exception):
            client.get_match(123456)
