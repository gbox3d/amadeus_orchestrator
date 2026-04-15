"""
CLI real-time microphone -> ASR streaming transcription.

Captures audio from the microphone continuously and streams PCM chunks
to the NeuroFlow ASR server via NFCP, printing partial and final results
to the terminal in real time.

Usage:
    amadeus-orchestrator-realtime-cli
    amadeus-orchestrator-realtime-cli --host 127.0.0.1 --port 8070
    amadeus-orchestrator-realtime-cli --device 3 --list-devices
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

from amadeus_orchestrator.client.streaming_client import (
    NfcpStreamClient,
    STREAM_EVENT_FINAL,
    STREAM_EVENT_PARTIAL,
)
from amadeus_orchestrator.input.microphone import (
    MicrophoneStream,
    float32_to_pcm_s16le,
    list_input_devices,
)

# ---------------------------------------------------------------------------
# Defaults from environment
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)

_DEFAULT_HOST = os.getenv("AMADEUS_ASR_HOST", "127.0.0.1")
_DEFAULT_PORT = int(os.getenv("AMADEUS_ASR_PORT", "8070"))
_DEFAULT_SAMPLERATE = int(os.getenv("AMADEUS_MIC_SAMPLERATE", "16000"))
_DEFAULT_CHANNELS = int(os.getenv("AMADEUS_MIC_CHANNELS", "1"))
_CHUNK_INTERVAL_SEC = 0.3


def _print_devices() -> None:
    import sounddevice as sd

    for item in list_input_devices():
        api_name = sd.query_hostapis(item["hostapi"])["name"]
        print(
            f"  [{item['index']}] {item['name']}  "
            f"(sr={item['samplerate']}, ch={item['channels']}, {api_name})"
        )


def _run_streaming(
    host: str,
    port: int,
    samplerate: int,
    channels: int,
    device: int | None,
) -> None:
    client = NfcpStreamClient(
        host=host,
        port=port,
        connect_timeout=10.0,
        read_timeout=60.0,
    )
    mic = MicrophoneStream(
        samplerate=samplerate,
        channels=channels,
        blocksize=1024,
        device=device,
    )

    stop_event = threading.Event()

    def _signal_handler(sig, frame):
        stop_event.set()

    signal.signal(signal.SIGINT, _signal_handler)

    # 1) connect + ping
    print(f"[realtime-cli] 서버 연결 중... {host}:{port}")
    try:
        client.connect()
    except ConnectionRefusedError:
        print(f"[realtime-cli] 연결 거부: {host}:{port} 에 서버가 없습니다.")
        return
    except Exception as e:
        print(f"[realtime-cli] 연결 실패: {e}")
        return

    if not client.ping():
        print("[realtime-cli] PING 실패 - 서버가 비정상입니다.")
        client.close()
        return
    print("[realtime-cli] PING 성공")

    # 2) stream start
    ev = client.stream_start(samplerate=samplerate, channels=channels)
    if ev.status != 0:
        print(f"[realtime-cli] STREAM_START 실패: {ev.text}")
        client.close()
        return
    print("[realtime-cli] 스트리밍 시작 - 말씀하세요 (Ctrl+C로 종료)")
    print("-" * 60)

    # 3) mic start
    mic.start()

    samples_per_send = int(samplerate * _CHUNK_INTERVAL_SEC)
    accumulated: list[np.ndarray] = []
    acc_samples = 0
    last_partial = ""
    finalized_count = 0

    try:
        while not stop_event.is_set():
            chunks = mic.drain(timeout=0.05)
            for chunk in chunks:
                flat = chunk.flatten()
                accumulated.append(flat)
                acc_samples += flat.size

            if acc_samples < samples_per_send:
                continue

            audio = np.concatenate(accumulated)
            pcm_bytes = float32_to_pcm_s16le(audio)
            accumulated = []
            acc_samples = 0

            ev = client.stream_chunk(pcm_bytes)
            if ev.status != 0:
                print(f"\n[realtime-cli] STREAM_CHUNK 오류: {ev.text}")
                break

            if ev.event_code == STREAM_EVENT_PARTIAL and ev.text:
                # 터미널에서 partial 결과를 덮어쓰기
                display = ev.text
                clear_len = max(len(last_partial), len(display))
                sys.stdout.write(f"\r\033[K  \033[36m[인식 중]\033[0m {display}")
                sys.stdout.flush()
                last_partial = display

            elif ev.event_code == STREAM_EVENT_FINAL and ev.text:
                finalized_count += 1
                ts = time.strftime("%H:%M:%S")
                sys.stdout.write(f"\r\033[K  \033[32m[{ts}]\033[0m {ev.text}\n")
                sys.stdout.flush()
                last_partial = ""

    except Exception as e:
        print(f"\n[realtime-cli] 오류: {e}")

    # 4) cleanup
    print()
    print("-" * 60)
    print("[realtime-cli] 마이크 중지 중...")
    mic.stop()

    if client.connected:
        # 남은 오디오 전송
        if accumulated:
            audio = np.concatenate(accumulated)
            pcm_bytes = float32_to_pcm_s16le(audio)
            try:
                client.stream_chunk(pcm_bytes)
            except Exception:
                pass

        # stream end
        try:
            ev = client.stream_end()
            if ev.status == 0 and ev.event_code == STREAM_EVENT_FINAL and ev.text:
                finalized_count += 1
                ts = time.strftime("%H:%M:%S")
                print(f"  \033[32m[{ts}]\033[0m {ev.text}")
        except Exception:
            pass

    client.close()
    print(f"[realtime-cli] 종료 (확정 문장 {finalized_count}개)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Real-time microphone STT streaming via NFCP",
    )
    parser.add_argument("--host", default=None, help=f"ASR server host (default: {_DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=None, help=f"ASR server port (default: {_DEFAULT_PORT})")
    parser.add_argument("--samplerate", type=int, default=None, help=f"Mic samplerate (default: {_DEFAULT_SAMPLERATE})")
    parser.add_argument("--channels", type=int, default=None, help=f"Mic channels (default: {_DEFAULT_CHANNELS})")
    parser.add_argument("--device", type=int, default=None, help="Mic device index")
    parser.add_argument("--list-devices", action="store_true", help="List input devices and exit")
    args = parser.parse_args()

    if args.list_devices:
        print("[realtime-cli] 입력 장치 목록:")
        _print_devices()
        return

    host = args.host or _DEFAULT_HOST
    port = args.port or _DEFAULT_PORT
    samplerate = args.samplerate or _DEFAULT_SAMPLERATE
    channels = args.channels or _DEFAULT_CHANNELS

    _run_streaming(
        host=host,
        port=port,
        samplerate=samplerate,
        channels=channels,
        device=args.device,
    )


if __name__ == "__main__":
    main()
