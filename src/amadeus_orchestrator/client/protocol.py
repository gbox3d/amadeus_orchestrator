"""
NFCP/1.0 client-side protocol implementation.

Minimal synchronous (blocking) NFCP framing for use inside background threads.
Wire format is identical to NeuroFlow's common.protocols.nfcp.
"""

from __future__ import annotations

import json
import struct
import time
import zlib
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import Any

# ---------------------------------------------------------------------------
# Wire constants
# ---------------------------------------------------------------------------
MAGIC = b"NFCP"
VERSION_MAJOR = 1
VERSION_MINOR = 0
HEADER_STRUCT = struct.Struct("<4sBBHBBHHHQQIIIIQII")
HEADER_SIZE = HEADER_STRUCT.size  # 68 bytes


# ---------------------------------------------------------------------------
# Enums (subset needed by client)
# ---------------------------------------------------------------------------
class MessageType(IntEnum):
    REQUEST = 1
    ACK = 2
    EVENT = 3
    RESULT = 4
    ERROR = 5


class ServiceType(IntEnum):
    COMMON = 0
    ASR = 1


class CommandCode(IntEnum):
    PING = 99
    ASR_TRANSCRIBE_STREAM = 1002


class StatusCode(IntEnum):
    NONE = 0
    ACCEPTED = 100
    PARTIAL = 102
    COMPLETED = 103
    # errors
    BAD_REQUEST = 201


class HeaderFlags(IntFlag):
    NONE = 0
    ACK_REQUIRED = 0x0001
    MORE_FRAMES = 0x0002
    END_OF_STREAM = 0x0004
    BODY_CRC32_PRESENT = 0x0008


END_OF_STREAM = int(HeaderFlags.END_OF_STREAM)


# ---------------------------------------------------------------------------
# Frame helpers
# ---------------------------------------------------------------------------
def _now_ms() -> int:
    return int(time.time() * 1000)


def _encode_meta(meta: dict[str, Any] | None) -> bytes:
    if not meta:
        return b""
    return json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _decode_meta(raw: bytes) -> dict[str, Any]:
    if not raw:
        return {}
    return json.loads(raw.decode("utf-8"))


@dataclass(slots=True, frozen=True)
class Header:
    magic: bytes = MAGIC
    version_major: int = VERSION_MAJOR
    version_minor: int = VERSION_MINOR
    header_size: int = HEADER_SIZE
    message_type: int = int(MessageType.REQUEST)
    service_type: int = int(ServiceType.COMMON)
    command: int = 0
    status_code: int = int(StatusCode.NONE)
    flags: int = 0
    session_id: int = 0
    request_id: int = 0
    sequence_no: int = 0
    meta_length: int = 0
    data_length: int = 0
    timeout_ms: int = 30_000
    timestamp_ms: int = 0
    body_crc32: int = 0
    reserved: int = 0

    def to_bytes(self) -> bytes:
        return HEADER_STRUCT.pack(
            self.magic, self.version_major, self.version_minor,
            self.header_size, self.message_type, self.service_type,
            self.command, self.status_code, self.flags,
            self.session_id, self.request_id, self.sequence_no,
            self.meta_length, self.data_length, self.timeout_ms,
            self.timestamp_ms, self.body_crc32, self.reserved,
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> Header:
        return cls(*HEADER_STRUCT.unpack(data))


@dataclass(slots=True)
class Frame:
    header: Header
    meta: dict[str, Any] | None = None
    data: bytes = b""


def build_request_frame(
    command: int,
    *,
    meta: dict[str, Any] | None = None,
    data: bytes = b"",
    flags: int = 0,
    sequence_no: int = 0,
    session_id: int = 0,
) -> bytes:
    """Serialize a REQUEST frame to bytes (ready to send on wire)."""
    meta_bytes = _encode_meta(meta)
    header = Header(
        message_type=int(MessageType.REQUEST),
        service_type=int(ServiceType.ASR),
        command=int(command),
        flags=flags,
        session_id=session_id,
        sequence_no=sequence_no,
        meta_length=len(meta_bytes),
        data_length=len(data),
        timestamp_ms=_now_ms(),
    )
    return header.to_bytes() + meta_bytes + data


def read_response_frame(recv_exact) -> Frame:
    """Read one NFCP frame using a recv_exact(n) -> bytes callable."""
    raw_header = recv_exact(HEADER_SIZE)
    header = Header.from_bytes(raw_header)
    meta_bytes = recv_exact(header.meta_length) if header.meta_length else b""
    data = recv_exact(header.data_length) if header.data_length else b""
    meta = _decode_meta(meta_bytes)
    return Frame(header=header, meta=meta, data=data)


# ---------------------------------------------------------------------------
# Legacy MiracleStream compat (used by asr_client.py / mic_transcribe.py)
# ---------------------------------------------------------------------------
REQUEST_HEADER = struct.Struct("<ii")       # checkcode, request_code
RESPONSE_HEADER = struct.Struct("<iiB")     # checkcode, request_code, status_code
LENGTH_FIELD = struct.Struct("<i")          # payload length
STREAM_START_BODY = struct.Struct("<Bii")   # format_code(u8), samplerate(i32), channels(i32)
STREAM_RESPONSE_EXT = struct.Struct("<Bii") # event_code(u8), sequence_no(i32), payload_length(i32)

REQUEST_CODE_PING = 99
REQUEST_CODE_TRANSCRIBE = 1
REQUEST_CODE_STREAM_START = 0x11
REQUEST_CODE_STREAM_CHUNK = 0x12
REQUEST_CODE_STREAM_END = 0x13
REQUEST_CODE_STREAM_CANCEL = 0x14

FORMAT_CODE_WAV = 1
FORMAT_CODE_MP3 = 2
FORMAT_CODE_WEBM = 3
FORMAT_CODE_MP4 = 4
FORMAT_CODE_PCM_S16LE = 5

SUCCESS = 0
STREAM_EVENT_ACK = 0
STREAM_EVENT_PARTIAL = 1
STREAM_EVENT_FINAL = 2
