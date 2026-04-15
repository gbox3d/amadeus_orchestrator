# Inventory

## 저장소

- 이름: `amadeus_orchestrator`
- 경로: `E:\work\Aurora\amadeus_orchestrator`

## 현재 최상위 구조

- `_forAI/`: AI용 정리 문서
- `.env`: 로컬 런타임 설정
- `.venv/`: 로컬 가상환경
- `README.md`: 공개용 사용 문서
- `pyproject.toml`: 패키지 메타데이터와 엔트리포인트
- `sample.wav`: 샘플 오디오 파일
- `src/`: 파이썬 패키지 소스
- `uv.lock`: 의존성 lock 파일

## 현재 코드 기준 역할

- 장기 역할: 아바타와 AI 서비스를 연결하는 오케스트레이터 계층
- 현재 역할: NeuroFlow ASR 서버에 NFCP 프로토콜로 연결하는 ASR 클라이언트 (레거시 one-shot 경로도 병존)
- 현재 주 연결 대상: NeuroFlow ASR 서버 (`nf-asr-server`, NFCP 프로토콜)
- 레거시 연결 대상: 구형 MiracleASR TCP 프로토콜 서버 (`asr_client.py`에 잔존)

## 런타임 패키지 구조

```text
src/amadeus_orchestrator/
  __init__.py
  client/
    __init__.py
    asr_client.py        # 레거시 one-shot TCP 클라이언트 (MiracleASR 프로토콜)
    protocol.py          # NFCP/1.0 wire struct + 레거시 MiracleASR compat 상수
    streaming_client.py  # NFCP blocking streaming 클라이언트 (NfcpStreamClient)
  cli/
    __init__.py
    mic_transcribe.py        # 마이크 녹음 -> 레거시 one-shot 전송 (대화형 메뉴)
    realtime_transcribe.py   # 실시간 마이크 STT 스트리밍 CLI (NFCP)
  input/
    __init__.py
    microphone.py        # 장치 조회, WAV 캡처, 연속 마이크 스트림 (MicrophoneStream)
  ui/
    __init__.py
    realtime_window.py   # PySide6 실시간 ASR UI (NFCP)
```

## 엔트리포인트

- `amadeus-orchestrator-mic-transcribe`: 마이크 녹음 후 레거시 MiracleASR 프로토콜로 one-shot 전사 요청 (대화형 메뉴)
- `amadeus-orchestrator-realtime`: PySide6 기반 실시간 스트리밍 ASR UI (NFCP)
- `amadeus-orchestrator-realtime-cli`: 터미널 기반 실시간 마이크 STT 스트리밍 CLI (NFCP)

## 현재 구현된 기능

**NFCP 경로 (스트리밍, 주 경로)**
- `PING` → `NfcpStreamClient.ping()`
- `STREAM_START` / `STREAM_CHUNK` / `STREAM_END` / `STREAM_CANCEL` 흐름 처리
- PARTIAL / FINAL 이벤트 수신 및 출력
- 터미널 실시간 STT: partial 덮어쓰기, final 줄바꿈 타임스탬프 출력
- PySide6 실시간 STT UI: 음량 레벨 게이지, partial/final 분리 표시

**레거시 경로 (one-shot)**
- `PING` / `TRANSCRIBE` 지원 동기 TCP 클라이언트 (`MiracleAsrClient`)
- 마이크 WAV 녹음 → 서버 전송 → 최종 텍스트 출력
- 파일 전송 (WAV, MP3, WebM, MP4/M4A)

**공통**
- `.env` 기반 호스트, 포트, checkcode, timeout, 마이크 기본값 관리
- float32 → PCM_S16LE 변환, sounddevice 기반 연속 마이크 스트림

## 아직 없는 것

- 아바타가 직접 붙는 서버 API
- MCP 프로토콜 구현
- LLM, TTS, 멀티서비스 오케스트레이션
- 자동화 테스트
- `.env.example`
- git 메타데이터

## 메모

- NFCP 스트리밍 경로가 주 경로다. 레거시 `asr_client.py`는 구형 프로토콜 잔존.
- 부분 인식 텍스트는 incremental diff가 아니라 누적 전체 텍스트다.
- 현재 스트리밍 입력 경로: `pcm_s16le`, `16000Hz`, `mono`, chunk 전송 주기 `0.3초`
- env 로딩이 각 모듈에 분산되어 있어, 나중에 공통 config 계층으로 정리할 여지가 있다.
