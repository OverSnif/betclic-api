"""
Minimal protobuf encoder/decoder and gRPC-web frame helpers.

No generated .proto files needed — Betclic's gRPC-web API is used
directly via manual field encoding.
"""

import struct


# ─── Encoding ────────────────────────────────────────────────────────────────

def encode_varint(value: int) -> bytes:
    result = bytearray()
    while value > 0x7F:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.append(value & 0x7F)
    return bytes(result)


def encode_field_varint(field_number: int, value: int) -> bytes:
    tag = (field_number << 3) | 0  # wire type 0
    return encode_varint(tag) + encode_varint(value)


def encode_field_string(field_number: int, value) -> bytes:
    tag = (field_number << 3) | 2  # wire type 2
    encoded = value.encode("utf-8") if isinstance(value, str) else value
    return encode_varint(tag) + encode_varint(len(encoded)) + encoded


def grpc_frame(payload: bytes) -> bytes:
    """Wrap a protobuf payload in a 5-byte gRPC-web frame header."""
    return b"\x00" + struct.pack(">I", len(payload)) + payload


# ─── Decoding ────────────────────────────────────────────────────────────────

def decode_varint(data: bytes, pos: int):
    result, shift = 0, 0
    while pos < len(data):
        byte = data[pos]
        result |= (byte & 0x7F) << shift
        pos += 1
        if not (byte & 0x80):
            break
        shift += 7
    return result, pos


def decode_protobuf(data: bytes) -> dict:
    """Decode raw protobuf bytes into {field_number: [values]}."""
    fields: dict = {}
    pos = 0
    while pos < len(data):
        tag, pos = decode_varint(data, pos)
        field_number = tag >> 3
        wire_type = tag & 0x07

        if wire_type == 0:
            value, pos = decode_varint(data, pos)
        elif wire_type == 1:
            if pos + 8 > len(data):
                break
            value = data[pos : pos + 8]
            pos += 8
        elif wire_type == 2:
            length, pos = decode_varint(data, pos)
            if pos + length > len(data):
                break
            value = data[pos : pos + length]
            pos += length
        elif wire_type == 5:
            if pos + 4 > len(data):
                break
            value = data[pos : pos + 4]
            pos += 4
        else:
            break

        fields.setdefault(field_number, []).append(value)

    return fields


def try_decode_string(data) -> str | None:
    try:
        s = data.decode("utf-8")
        if all(c.isprintable() or c in "\n\r\t" for c in s):
            return s
    except (UnicodeDecodeError, AttributeError):
        pass
    return None


def decode_fixed64_as_double(data: bytes) -> float | None:
    if len(data) == 8:
        return struct.unpack("<d", data)[0]
    return None
