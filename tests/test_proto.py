"""Unit tests for protobuf encoder/decoder."""

import struct
import pytest
from betclic_api.proto import (
    encode_varint, encode_field_varint, encode_field_string,
    grpc_frame, decode_varint, decode_protobuf,
    try_decode_string, decode_fixed64_as_double,
)


def test_encode_decode_varint_small():
    for v in [0, 1, 127, 128, 300, 16383, 2**21]:
        encoded = encode_varint(v)
        decoded, pos = decode_varint(encoded, 0)
        assert decoded == v
        assert pos == len(encoded)


def test_encode_field_string_roundtrip():
    payload = encode_field_string(1, "hello")
    fields = decode_protobuf(payload)
    assert 1 in fields
    assert try_decode_string(fields[1][0]) == "hello"


def test_encode_field_varint_roundtrip():
    payload = encode_field_varint(2, 42)
    fields = decode_protobuf(payload)
    assert 2 in fields
    assert fields[2][0] == 42


def test_grpc_frame_structure():
    payload = b"hello"
    frame = grpc_frame(payload)
    assert frame[0] == 0x00
    assert struct.unpack(">I", frame[1:5])[0] == len(payload)
    assert frame[5:] == payload


def test_decode_fixed64_double():
    val = 1.85
    encoded = struct.pack("<d", val)
    decoded = decode_fixed64_as_double(encoded)
    assert abs(decoded - val) < 1e-10


def test_try_decode_string_valid():
    assert try_decode_string(b"hello") == "hello"
    assert try_decode_string(b"Paris SG - Aston Villa") == "Paris SG - Aston Villa"


def test_try_decode_string_binary():
    assert try_decode_string(b"\x00\x01\x02") is None


def test_decode_protobuf_multiple_fields():
    payload = encode_field_string(1, "football") + encode_field_varint(2, 100)
    fields = decode_protobuf(payload)
    assert try_decode_string(fields[1][0]) == "football"
    assert fields[2][0] == 100
