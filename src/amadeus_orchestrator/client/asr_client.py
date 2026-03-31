from __future__ import annotations

import socket
from dataclasses import dataclass

from amadeus_orchestrator.client.protocol import (
    FORMAT_CODE_WAV,
    LENGTH_FIELD,
    REQUEST_CODE_PING,
    REQUEST_CODE_TRANSCRIBE,
    REQUEST_HEADER,
    RESPONSE_HEADER,
    SUCCESS,
)


@dataclass(slots=True)
class MiracleAsrClient:
    host: str
    port: int
    checkcode: int
    connect_timeout_sec: float = 10.0
    read_timeout_sec: float = 30.0

    def _recv_exact(self, sock: socket.socket, size: int) -> bytes:
        chunks: list[bytes] = []
        remaining = size
        while remaining > 0:
            chunk = sock.recv(remaining)
            if not chunk:
                raise ConnectionError(f"Connection closed while reading {size} bytes")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _open(self) -> socket.socket:
        sock = socket.create_connection((self.host, self.port), timeout=self.connect_timeout_sec)
        sock.settimeout(self.read_timeout_sec)
        return sock

    def ping(self) -> bool:
        with self._open() as sock:
            sock.sendall(REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_PING))
            raw = self._recv_exact(sock, RESPONSE_HEADER.size)
            _checkcode, _request_code, status_code = RESPONSE_HEADER.unpack(raw)
            return status_code == SUCCESS

    def transcribe_audio_bytes(self, audio_bytes: bytes, *, format_code: int = FORMAT_CODE_WAV) -> str:
        with self._open() as sock:
            sock.sendall(REQUEST_HEADER.pack(self.checkcode, REQUEST_CODE_TRANSCRIBE))
            sock.sendall(bytes([format_code]))
            sock.sendall(LENGTH_FIELD.pack(len(audio_bytes)))
            sock.sendall(audio_bytes)

            raw = self._recv_exact(sock, RESPONSE_HEADER.size)
            _checkcode, _request_code, status_code = RESPONSE_HEADER.unpack(raw)
            if status_code != SUCCESS:
                raise RuntimeError(f"MiracleASRServer returned status_code={status_code}")

            payload_size = LENGTH_FIELD.unpack(self._recv_exact(sock, LENGTH_FIELD.size))[0]
            payload = self._recv_exact(sock, payload_size) if payload_size > 0 else b""
            return payload.decode("utf-8").strip()
