# Inventory

## 저장소

- 이름: `amadeus_orchestrator`
- 경로: `E:\work\Aurora\amadeus_orchestrator`

## 현재 최상위 구조

- `_forAI/`: AI용 정리 문서
- `.env`: 로컬 런타임 설정
- `.venv/`: 로컬 가상환경
- `README.md`: 공개용 사용 문서
- `last_capture.wav`: 로컬 캡처 산출물
- `pyproject.toml`: 패키지 메타데이터와 엔트리포인트
- `src/`: 파이썬 패키지 소스
- `uv.lock`: 의존성 lock 파일

## 현재 코드 기준 역할

- 장기 역할: 아바타와 AI 서비스를 연결하는 오케스트레이터 계층
- 현재 역할: `MiracleASRServer`에 연결하는 ASR 클라이언트
- 현재 직접 연결 대상: `MiracleASRServer`
- 현재 간접 의존 대상: `NeuroFlow` ASR core

## 런타임 패키지 구조

```text
src/amadeus_orchestrator/
  __init__.py
  client/
    __init__.py
    asr_client.py        # one-shot TCP 클라이언트
    protocol.py          # 요청 코드, 상태 코드, wire struct
    streaming_client.py  # blocking streaming session 클라이언트
  cli/
    __init__.py
    mic_transcribe.py    # 마이크 녹음 -> 전송 CLI
  input/
    __init__.py
    microphone.py        # 장치 조회, WAV 캡처, 연속 마이크 스트림
  ui/
    __init__.py
    realtime_window.py   # PySide6 실시간 ASR UI
```

## 엔트리포인트

- `amadeus-orchestrator-mic-transcribe`: 마이크를 녹음해 `MiracleASRServer`로 보내고 최종 텍스트를 출력
- `amadeus-orchestrator-realtime`: PySide6 기반 실시간 스트리밍 ASR UI 실행

## 현재 구현된 기능

- request code `1` 기반 one-shot 전사
- request code `99` 기반 서버 ping
- `STREAM_START`, `STREAM_CHUNK`, `STREAM_END`, `STREAM_CANCEL` 흐름 처리
- one-shot WAV 캡처와 연속 float32 마이크 입력 처리
- `.env` 기반 호스트, 포트, checkcode, timeout, 마이크 기본값 관리

## 아직 없는 것

- 아바타가 직접 붙는 서버 API
- MCP 프로토콜 구현
- LLM, TTS, 멀티서비스 오케스트레이션
- 자동화 테스트
- `.env.example`
- git 메타데이터

## 메모

- 지금 저장소를 완성된 허브라고 보기보다, 허브 구조를 향한 ASR 전용 첫 구현으로 보는 편이 맞다.
- 프로토콜 기준 문서는 `E:\work\Aurora\MiracleASRServer\asr_protocol.md`에 있다.
- 부분 인식 텍스트는 누적 전체 텍스트로 해석해야 한다.
- 현재 스트리밍 입력 경로는 `pcm_s16le`, `16000Hz`, `mono`다.
- env 로딩이 CLI와 UI에 나뉘어 있어, 나중에 공통 config 계층으로 정리할 여지가 있다.
