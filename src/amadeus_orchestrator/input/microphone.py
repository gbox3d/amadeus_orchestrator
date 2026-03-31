from __future__ import annotations

import io
import queue
from typing import Any

import numpy as np
import sounddevice as sd
import soundfile as sf


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def list_input_devices() -> list[dict]:
    devices = []
    for idx, dev in enumerate(sd.query_devices()):
        max_in = int(dev.get("max_input_channels", 0))
        if max_in <= 0:
            continue
        devices.append(
            {
                "index": idx,
                "name": dev.get("name", ""),
                "hostapi": int(dev.get("hostapi", -1)),
                "samplerate": dev.get("default_samplerate", 0),
                "channels": max_in,
            }
        )
    return devices


def record_wav_bytes(
    *,
    duration_sec: float,
    samplerate: int,
    channels: int,
    device: int | None = None,
) -> bytes:
    frames = max(1, int(duration_sec * samplerate))
    audio = sd.rec(
        frames,
        samplerate=samplerate,
        channels=channels,
        dtype="float32",
        device=device,
    )
    sd.wait()

    audio_np = np.asarray(audio, dtype=np.float32)
    buffer = io.BytesIO()
    sf.write(buffer, audio_np, samplerate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def float32_to_pcm_s16le(audio: np.ndarray) -> bytes:
    """float32 [-1.0, 1.0] -> signed 16-bit little-endian bytes."""
    pcm = np.clip(audio * 32767, -32768, 32767).astype("<i2")
    return pcm.tobytes()


# ---------------------------------------------------------------------------
# Continuous microphone stream  (NeuroFlow MicrophoneSource 패턴 기반)
# ---------------------------------------------------------------------------

class MicrophoneStream:
    """
    sounddevice callback 기반 연속 마이크 캡처.

    캡처된 오디오 블록은 내부 큐에 쌓이며, ``drain()`` 으로 꺼낸다.
    ``level`` 프로퍼티로 최근 RMS 레벨(0.0-1.0)을 읽을 수 있다.
    """

    def __init__(
        self,
        samplerate: int = 16000,
        channels: int = 1,
        blocksize: int = 1024,
        device: int | None = None,
    ):
        self.samplerate = samplerate
        self.channels = channels
        self.blocksize = blocksize
        self.device = device

        self._stream: sd.InputStream | None = None
        self._queue: queue.Queue[np.ndarray] = queue.Queue()
        self._running = False
        self._level: float = 0.0

    @property
    def level(self) -> float:
        return self._level

    # -- sounddevice callback (runs in its own C thread) -------------------

    def _callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: sd.CallbackFlags,
    ) -> None:
        if not self._running:
            return
        audio = indata.copy()
        rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))
        self._level = min(1.0, rms * 3.0)
        self._queue.put(audio)

    # -- public API --------------------------------------------------------

    def start(self) -> None:
        self._running = True
        self._stream = sd.InputStream(
            samplerate=self.samplerate,
            channels=self.channels,
            blocksize=self.blocksize,
            device=self.device,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> None:
        self._running = False
        if self._stream:
            try:
                self._stream.stop()
            except Exception:
                pass
            try:
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def drain(self, timeout: float = 0.05) -> list[np.ndarray]:
        """Return all queued audio blocks, waiting up to *timeout* if empty."""
        chunks: list[np.ndarray] = []
        # drain everything available first
        while True:
            try:
                chunks.append(self._queue.get_nowait())
            except queue.Empty:
                break
        # if nothing was available, block briefly
        if not chunks:
            try:
                chunks.append(self._queue.get(timeout=timeout))
            except queue.Empty:
                pass
        return chunks
