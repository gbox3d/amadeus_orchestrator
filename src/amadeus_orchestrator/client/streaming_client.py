"""
Synchronous streaming TCP client for MiracleASRServer.

Designed to run inside a background thread. The caller sends PCM chunks
and receives StreamEvent responses (ACK / PARTIAL / FINAL).
"""

from __future__ import annotations

import socket
from typing import NamedTuple

from amadeus_orchestrator.client.protocol import (
    LENGTH_FIELD,
    REQUEST_HEADER,
    RESPONSE_HEADER,
    STREAM_EVENT_ACK,
    STREAM_EVENT_FINAL,
    STREAM_EVENT_PARTIAL,
    STREAM_RESPONSE_EXT,
    STREAM_START_BODY,
    FORMAT_CODE_PCM_S16LE,
    REQUEST_CODE_PING,
    REQUEST_CODE_STREAM_CANCEL,
    REQUEST_CODE_STREAM_CHUNK,
    REQUEST_CODE_STREAM_END,
    REQUEST_CODE_STREAM_START,
    SUCCESS,
)


class StreamEvent(NamedTuple):
    """Single response from the server during a streaming session."""
    status: int
    event_code: int
    sequence_no: int
    text: str


class MiracleStreamClient:
    """Blocking TCP client that drives one streaming session at a time."""

    def __init__(
        self,
        host: str,
        port: int,
        checkcode: int,
        connect_timeout: float = 10.0,
        read_timeout: float = 60.0,
    ):
        self.host = host
        self.port = port
        self.checkcode = checkcode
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

    def _read_stream_response(self) -> StreamEvent:
        raw = self._recv_exact(RESPONSE_HEADER.size)
        _checkcode, _req, status = RESPONSE_HEADER.unpack(raw)

        if status != SUCCESS:
            return StreamEvent(status=status, event_code=-1, sequence_no=-1, text="")

        ext = self._recv_exact(STREAM_RESPONSE_EXT.size)
        event_code, seq, payload_len = STREAM_RESPONSE_EXT.unpack(ext)

        text = ""
        if payload_len > 0:
            text = self._recv_exact(payload_len).decode("utf-8")

        return StreamEvent(status=SUCCESS, event_code=event_code, sequence_no=seq, text=text)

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
        self._send(REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_PING))
        raw = self._recv_exact(RESPONSE_HEADER.size)
        _checkcode, _req, status = RESPONSE_HEADER.unpack(raw)
        return status == SUCCESS

    # ------------------------------------------------------------------
    # Streaming session
    # ------------------------------------------------------------------

    def stream_start(
        self,
        format_code: int = FORMAT_CODE_PCM_S16LE,
        samplerate: int = 16000,
        channels: int = 1,
    ) -> StreamEvent:
        self._send(
            REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_STREAM_START)
            + STREAM_START_BODY.pack(format_code, samplerate, channels)
        )
        return self._read_stream_response()

    def stream_chunk(self, audio_bytes: bytes) -> StreamEvent:
        self._send(
            REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_STREAM_CHUNK)
            + LENGTH_FIELD.pack(len(audio_bytes))
            + audio_bytes
        )
        return self._read_stream_response()

    def stream_end(self) -> StreamEvent:
        self._send(REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_STREAM_END))
        return self._read_stream_response()

    def stream_cancel(self) -> StreamEvent:
        self._send(REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_STREAM_CANCEL))
        return self._read_stream_response()
