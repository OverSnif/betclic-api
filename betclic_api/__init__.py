"""
betclic-api — Unofficial Python client for the Betclic gRPC-web offering API.
"""

from .client import BetclicClient
from .proto import encode_varint, encode_field_varint, encode_field_string, grpc_frame
from .proto import decode_varint, decode_protobuf, try_decode_string, decode_fixed64_as_double

__version__ = "0.1.0"
__all__ = ["BetclicClient"]
