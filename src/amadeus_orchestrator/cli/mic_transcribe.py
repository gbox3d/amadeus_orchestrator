from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from amadeus_orchestrator.client.asr_client import MiracleAsrClient
from amadeus_orchestrator.input.microphone import list_input_devices, record_wav_bytes


def _env_int(name: str, default: int) -> int:
    from os import getenv

    raw = getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    from os import getenv

    raw = getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_str(name: str, default: str) -> str:
    from os import getenv

    raw = getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip()


def _env_optional_int(name: str) -> int | None:
    from os import getenv

    raw = getenv(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Record microphone audio and send it to MiracleASRServer")
    parser.add_argument("--env", default=".env", help="optional .env file path")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--checkcode", type=int, default=None)
    parser.add_argument("--duration", type=float, default=None)
    parser.add_argument("--samplerate", type=int, default=None)
    parser.add_argument("--channels", type=int, default=None)
    parser.add_argument("--device", type=int, default=None)
    parser.add_argument("--list-devices", action="store_true")
    args = parser.parse_args()

    env_path = Path(args.env).expanduser()
    if env_path.exists():
        load_dotenv(env_path, override=False)

    if args.list_devices:
        for item in list_input_devices():
            print(
                f"[{item['index']}] {item['name']} | "
                f"default_sr={item['samplerate']} | max_in={item['channels']}"
            )
        return

    host = args.host or _env_str("AMADEUS_ASR_HOST", "127.0.0.1")
    port = args.port or _env_int("AMADEUS_ASR_PORT", 8070)
    checkcode = args.checkcode or _env_int("AMADEUS_ASR_CHECKCODE", 20250218)
    duration = args.duration or _env_float("AMADEUS_MIC_DURATION_SEC", 4.0)
    samplerate = args.samplerate or _env_int("AMADEUS_MIC_SAMPLERATE", 16000)
    channels = args.channels or _env_int("AMADEUS_MIC_CHANNELS", 1)
    device = args.device if args.device is not None else _env_optional_int("AMADEUS_MIC_DEVICE")

    connect_timeout = _env_float("AMADEUS_ASR_CONNECT_TIMEOUT_SEC", 10.0)
    read_timeout = _env_float("AMADEUS_ASR_READ_TIMEOUT_SEC", 30.0)

    client = MiracleAsrClient(
        host=host,
        port=port,
        checkcode=checkcode,
        connect_timeout_sec=connect_timeout,
        read_timeout_sec=read_timeout,
    )

    print(f"[amadeus_orchestrator] target={host}:{port} checkcode={checkcode}")
    if not client.ping():
        raise RuntimeError("MiracleASRServer ping failed")

    print(
        f"[amadeus_orchestrator] recording duration={duration:.1f}s samplerate={samplerate} "
        f"channels={channels} device={device if device is not None else 'default'}"
    )
    audio_bytes = record_wav_bytes(
        duration_sec=duration,
        samplerate=samplerate,
        channels=channels,
        device=device,
    )
    print(f"[amadeus_orchestrator] recorded {len(audio_bytes)} bytes, sending to server...")

    text = client.transcribe_audio_bytes(audio_bytes)
    print("[amadeus_orchestrator] transcript:")
    print(text)
