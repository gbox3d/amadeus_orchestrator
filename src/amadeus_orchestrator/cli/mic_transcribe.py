from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from amadeus_orchestrator.client.asr_client import MiracleAsrClient
from amadeus_orchestrator.client.protocol import (
    FORMAT_CODE_MP3,
    FORMAT_CODE_MP4,
    FORMAT_CODE_WAV,
    FORMAT_CODE_WEBM,
)
from amadeus_orchestrator.input.microphone import list_input_devices, record_wav_bytes

PROJECT_ROOT = Path(__file__).resolve().parents[3]
LAST_CAPTURE_PATH = PROJECT_ROOT / "last_capture.wav"

FORMAT_CODE_BY_SUFFIX = {
    ".wav": FORMAT_CODE_WAV,
    ".mp3": FORMAT_CODE_MP3,
    ".webm": FORMAT_CODE_WEBM,
    ".mp4": FORMAT_CODE_MP4,
    ".m4a": FORMAT_CODE_MP4,
}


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


def _guess_format_code(path: Path) -> int:
    format_code = FORMAT_CODE_BY_SUFFIX.get(path.suffix.lower())
    if format_code is None:
        supported = ", ".join(sorted(FORMAT_CODE_BY_SUFFIX))
        raise ValueError(f"지원하지 않는 파일 형식입니다: {path.suffix or '(없음)'} / 지원: {supported}")
    return format_code


def _print_devices() -> None:
    for item in list_input_devices():
        print(
            f"[{item['index']}] {item['name']} | "
            f"default_sr={item['samplerate']} | max_in={item['channels']}"
        )


def _print_server_info(
    client: MiracleAsrClient,
    *,
    samplerate: int,
    channels: int,
    device: int | None,
    connect_timeout: float,
    read_timeout: float,
) -> None:
    print()
    print("[amadeus_orchestrator] 서버 정보")
    print(f"  host: {client.host}")
    print(f"  port: {client.port}")
    print(f"  checkcode: {client.checkcode}")
    print(f"  connect_timeout_sec: {connect_timeout}")
    print(f"  read_timeout_sec: {read_timeout}")
    print(f"  samplerate: {samplerate}")
    print(f"  channels: {channels}")
    print(f"  device: {device if device is not None else 'default'}")


def _send_audio(
    client: MiracleAsrClient,
    audio_bytes: bytes,
    *,
    format_code: int,
    source_label: str,
) -> None:
    print(f"[amadeus_orchestrator] sending {source_label} ({len(audio_bytes)} bytes)")
    text = client.transcribe_audio_bytes(audio_bytes, format_code=format_code)
    print("[amadeus_orchestrator] transcript:")
    print(text or "(빈 결과)")


def _main_menu_prompt() -> str:
    print()
    print("[amadeus_orchestrator] 메뉴")
    print("  1. 서버 정보 보기")
    print("  2. 연결하기")
    print("  3. 종료하기")
    return input("선택> ").strip()


def _connected_menu_prompt(record_duration: float, *, has_capture: bool) -> str:
    print()
    print("[amadeus_orchestrator] 연결됨")
    print(f"  현재 녹음본: {'있음' if has_capture else '없음'}")
    print(f"  1. {record_duration:g}초 녹음")
    print("  2. 전송하기")
    print("  3. 파일전송하기")
    print("  4. 핑 확인")
    print("  5. 연결 종료")
    return input("선택> ").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive menu for recording and sending audio to MiracleASRServer")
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
        _print_devices()
        return

    host = args.host or _env_str("AMADEUS_ASR_HOST", "127.0.0.1")
    port = args.port or _env_int("AMADEUS_ASR_PORT", 8070)
    checkcode = args.checkcode or _env_int("AMADEUS_ASR_CHECKCODE", 20250218)
    duration = args.duration if args.duration is not None else 5.0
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

    latest_audio: bytes | None = None
    latest_label = ""
    connected = False

    print("[amadeus_orchestrator] Ctrl+C로 언제든 종료할 수 있습니다.")

    while True:
        try:
            if connected:
                choice = _connected_menu_prompt(duration, has_capture=latest_audio is not None)
            else:
                choice = _main_menu_prompt()
        except KeyboardInterrupt:
            print()
            print("[amadeus_orchestrator] 종료합니다.")
            return

        if not connected and choice == "1":
            _print_server_info(
                client,
                samplerate=samplerate,
                channels=channels,
                device=device,
                connect_timeout=connect_timeout,
                read_timeout=read_timeout,
            )
            continue

        if not connected and choice == "2":
            print(f"[amadeus_orchestrator] 연결 확인 중... target={host}:{port}")
            try:
                if not client.ping():
                    print("[amadeus_orchestrator] 연결 실패: 서버 ping 응답이 비정상입니다.")
                    continue
                connected = True
                print("[amadeus_orchestrator] 연결 성공")
            except Exception as exc:
                print(f"[amadeus_orchestrator] 연결 실패: {exc}")
            continue

        if not connected and choice == "3":
            print("[amadeus_orchestrator] 종료합니다.")
            return

        if connected and choice == "1":
            try:
                print(f"[amadeus_orchestrator] {duration:g}초 녹음을 시작합니다...")
                latest_audio = record_wav_bytes(
                    duration_sec=duration,
                    samplerate=samplerate,
                    channels=channels,
                    device=device,
                )
                LAST_CAPTURE_PATH.write_bytes(latest_audio)
                latest_label = f"마이크 {duration:g}초 녹음"
                print(
                    f"[amadeus_orchestrator] 녹음 완료: {len(latest_audio)} bytes "
                    f"-> {LAST_CAPTURE_PATH}"
                )
            except Exception as exc:
                print(f"[amadeus_orchestrator] 녹음 실패: {exc}")
            continue

        if connected and choice == "2":
            if latest_audio is None:
                if LAST_CAPTURE_PATH.exists():
                    latest_audio = LAST_CAPTURE_PATH.read_bytes()
                    latest_label = LAST_CAPTURE_PATH.name
                    print(f"[amadeus_orchestrator] 메모리 녹음본이 없어 {LAST_CAPTURE_PATH.name} 를 사용합니다.")
                else:
                    print("[amadeus_orchestrator] 먼저 1번으로 녹음하거나 3번으로 파일을 선택하세요.")
                    continue
            try:
                _send_audio(
                    client,
                    latest_audio,
                    format_code=FORMAT_CODE_WAV,
                    source_label=latest_label or "최근 녹음본",
                )
            except Exception as exc:
                print(f"[amadeus_orchestrator] 전송 실패: {exc}")
            continue

        if connected and choice == "3":
            try:
                raw_path = input("파일 경로> ").strip().strip('"')
            except KeyboardInterrupt:
                print()
                print("[amadeus_orchestrator] 파일 전송을 취소했습니다.")
                continue

            if not raw_path:
                print("[amadeus_orchestrator] 파일 경로가 비어 있습니다.")
                continue

            file_path = Path(raw_path).expanduser()
            if not file_path.is_absolute():
                file_path = Path.cwd() / file_path
            if not file_path.exists() or not file_path.is_file():
                print(f"[amadeus_orchestrator] 파일을 찾을 수 없습니다: {file_path}")
                continue

            try:
                format_code = _guess_format_code(file_path)
                audio_bytes = file_path.read_bytes()
                _send_audio(
                    client,
                    audio_bytes,
                    format_code=format_code,
                    source_label=str(file_path),
                )
            except Exception as exc:
                print(f"[amadeus_orchestrator] 파일 전송 실패: {exc}")
            continue

        if connected and choice == "4":
            print(f"[amadeus_orchestrator] ping 확인 중... target={host}:{port}")
            try:
                if client.ping():
                    print("[amadeus_orchestrator] ping 성공")
                else:
                    print("[amadeus_orchestrator] ping 실패")
                    connected = False
            except Exception as exc:
                print(f"[amadeus_orchestrator] ping 실패: {exc}")
                connected = False
            continue

        if connected and choice == "5":
            connected = False
            print("[amadeus_orchestrator] 연결을 종료했습니다.")
            continue

        if connected:
            print("[amadeus_orchestrator] 1, 2, 3, 4, 5 중 하나를 입력하세요.")
        else:
            print("[amadeus_orchestrator] 1, 2, 3 중 하나를 입력하세요.")
