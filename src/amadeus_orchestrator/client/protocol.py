from __future__ import annotations

import struct

# ---------------------------------------------------------------------------
# Wire format structs (little-endian)
# ---------------------------------------------------------------------------
REQUEST_HEADER = struct.Struct("<ii")       # checkcode, request_code
RESPONSE_HEADER = struct.Struct("<iiB")     # checkcode, request_code, status_code
LENGTH_FIELD = struct.Struct("<i")          # payload length

# Streaming-specific
STREAM_START_BODY = struct.Struct("<Bii")   # format_code(u8), samplerate(i32), channels(i32)
STREAM_RESPONSE_EXT = struct.Struct("<Bii") # event_code(u8), sequence_no(i32), payload_length(i32)

# ---------------------------------------------------------------------------
# Request codes
# ---------------------------------------------------------------------------
REQUEST_CODE_PING = 99
REQUEST_CODE_TRANSCRIBE = 1
REQUEST_CODE_STREAM_START = 0x11   # 17
REQUEST_CODE_STREAM_CHUNK = 0x12   # 18
REQUEST_CODE_STREAM_END = 0x13     # 19
REQUEST_CODE_STREAM_CANCEL = 0x14  # 20

# ---------------------------------------------------------------------------
# Audio format codes
# ---------------------------------------------------------------------------
FORMAT_CODE_WAV = 1
FORMAT_CODE_MP3 = 2
FORMAT_CODE_WEBM = 3
FORMAT_CODE_MP4 = 4
FORMAT_CODE_PCM_S16LE = 5

# ---------------------------------------------------------------------------
# Status / event codes
# ---------------------------------------------------------------------------
SUCCESS = 0

STREAM_EVENT_ACK = 0
STREAM_EVENT_PARTIAL = 1
STREAM_EVENT_FINAL = 2
