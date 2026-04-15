"""
Synchronous NFCP streaming client for NeuroFlow ASR server.

Designed to run inside a background thread. The caller sends PCM chunks
and receives StreamEvent responses (ACK / PARTIAL / FINAL) via NFCP frames.
"""

from __future__ import annotations

import socket
from typing import NamedTuple

from amadeus_orchestrator.client.protocol import (
    END_OF_STREAM,
    CommandCode,
    Frame,
    MessageType,
    StatusCode,
    build_request_frame,
    read_response_frame,
    HEADER_SIZE,
)

# Event codes emitted by this client (kept for backward compat with UI)
STREAM_EVENT_ACK = 0
STREAM_EVENT_PARTIAL = 1
STREAM_EVENT_FINAL = 2


class StreamEvent(NamedTuple):
    """Single response from the server during a streaming session."""
    status: int       # 0 = success (mapped from NFCP StatusCode)
    event_code: int   # STREAM_EVENT_ACK / PARTIAL / FINAL
    sequence_no: int
    text: str


def _status_ok(code: int) -> bool:
    return code in (
        int(StatusCode.NONE),
        int(StatusCode.ACCEPTED),
        int(StatusCode.PARTIAL),
        int(StatusCode.COMPLETED),
    )


class NfcpStreamClient:
    """Blocking TCP client that drives one NFCP streaming session at a time."""

    def __init__(
        self,
        host: str,
        port: int,
        connect_timeout: float = 10.0,
        read_timeout: float = 60.0,
    ):
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self._sock: socket.socket | None = None

    # ------------------------------------------------------------------
    # Low-level helpers
    # ------------------------------------------------------------------

    def _recv_exact(self, size: int) -> bytes:
        assert self._sock is not None
        chunks: list[bytes] = []
        remaining = size
        while remaining > 0:
            chunk = self._sock.recv(remaining)
            if not chunk:
                raise ConnectionError("Connection closed by server")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _send(self, data: bytes) -> None:
        assert self._sock is not None
        self._sock.sendall(data)

    def _read_frame(self) -> Frame:
        return read_response_frame(self._recv_exact)

    def _to_stream_event(self, frame: Frame) -> StreamEvent:
        status_code = frame.header.status_code
        meta = frame.meta or {}

        if not _status_ok(status_code):
            error_msg = meta.get("error", f"server error (status={status_code})")
            return StreamEvent(status=1, event_code=-1, sequence_no=-1, text=error_msg)

        # Map NFCP status to event code
        if status_code == int(StatusCode.ACCEPTED):
            event_code = STREAM_EVENT_ACK
        elif status_code == int(StatusCode.COMPLETED):
            event_code = STREAM_EVENT_FINAL
        else:
            event_code = STREAM_EVENT_PARTIAL

        # Also check meta.event for explicit override
        event_str = meta.get("event", "")
        if event_str == "final":
            event_code = STREAM_EVENT_FINAL
        elif event_str == "partial":
            event_code = STREAM_EVENT_PARTIAL

        text = str(meta.get("text", ""))
        seq = int(meta.get("sequence_no", frame.header.sequence_no))

        return StreamEvent(status=0, event_code=event_code, sequence_no=seq, text=text)

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    def connect(self) -> None:
        self._sock = socket.create_connection(
            (self.host, self.port), timeout=self.connect_timeout,
        )
        self._sock.settimeout(self.read_timeout)

    def close(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

    @property
    def connected(self) -> bool:
        return self._sock is not None

    def ping(self) -> bool:
        self._send(build_request_frame(int(CommandCode.PING)))
        frame = self._read_frame()
        return _status_ok(frame.header.status_code)

    # ------------------------------------------------------------------
    # Streaming session
    # ------------------------------------------------------------------

    def stream_start(
        self,
        samplerate: int = 16000,
        channels: int = 1,
    ) -> StreamEvent:
        self._send(build_request_frame(
            int(CommandCode.ASR_TRANSCRIBE_STREAM),
            meta={
                "action": "start",
                "samplerate": samplerate,
                "channels": channels,
                "format": "pcm_s16le",
            },
        ))
        return self._to_stream_event(self._read_frame())

    def stream_chunk(self, audio_bytes: bytes) -> StreamEvent:
        self._send(build_request_frame(
            int(CommandCode.ASR_TRANSCRIBE_STREAM),
            data=audio_bytes,
        ))
        return self._to_stream_event(self._read_frame())

    def stream_end(self) -> StreamEvent:
        self._send(build_request_frame(
            int(CommandCode.ASR_TRANSCRIBE_STREAM),
            meta={"action": "end"},
            flags=END_OF_STREAM,
        ))
        return self._to_stream_event(self._read_frame())

    def stream_cancel(self) -> StreamEvent:
        """Cancel is the same as end for NFCP."""
        return self.stream_end()
