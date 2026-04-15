# amadeus_orchestrator

## 프로젝트 개요

`amadeus_orchestrator`는 장기적으로 Unity, Unreal 등 각종 게임 엔진으로 만든 아바타가 여러 AI 기능을 사용할 때 거치는 오케스트레이터 계층을 목표로 한다.  
현재 구현은 그 첫 단계이며, `NeuroFlow` 기반 `MiracleASRServer`에 연결하는 network-only ASR 클라이언트다.

지금 실제로 제공하는 기능은 아래와 같다.

- `MiracleASRServer`에 PCM 스트림을 보내는 실시간 ASR UI (PySide6)
- `MiracleASRServer`에 PCM 스트림을 보내는 터미널 실시간 ASR CLI
- 로컬 마이크 장치 조회와 오디오 캡처
- `.env` 기반 런타임 설정

## 현재 구성 관계

현재 프로젝트 관계는 아래처럼 보는 것이 가장 정확하다.

```text
amadeus_orchestrator
  -> MiracleASRServer
  -> NeuroFlow ASR core
```

역할을 나누면 다음과 같다.

- `NeuroFlow`
  - AI를 다루기 위한 베이스 시스템
  - ASR core와 멀티모달 런타임을 제공
- `MiracleASRServer`
  - `NeuroFlow` ASR 기능을 TCP 서버 형태로 노출하는 서버
- `amadeus_orchestrator`
  - 현재는 위 서버를 사용하는 ASR 클라이언트
  - 장기적으로는 아바타와 AI 서비스를 연결하는 오케스트레이터 계층으로 확장 예정

## 설치

```bash
uv sync
```

Python `>=3.11` 기준이다.

## 실행 전 준비

`amadeus_orchestrator`는 단독으로 ASR을 수행하지 않는다. 먼저 `MiracleASRServer`가 실행 중이어야 하고, 그 뒤에서 `NeuroFlow` ASR core가 동작해야 한다.

예시:

```bash
cd ../NeuroFlow
uv run nf-miracle-asr-server --env ../MiracleASRServer/.env
```

그 다음 `amadeus_orchestrator`를 실행한다.

## 사용법

### 1. 실시간 ASR UI 실행

마이크 입력을 실시간으로 서버에 스트리밍하고, 부분 인식과 최종 인식 텍스트를 화면에 표시한다.

```bash
uv run amadeus-orchestrator-realtime
```

### 2. 터미널 실시간 ASR CLI 실행

GUI 없이 터미널에서 마이크 입력을 실시간으로 스트리밍하고 인식 결과를 콘솔에 출력한다. Ctrl+C로 종료한다.

```bash
uv run amadeus-orchestrator-realtime-cli --host 127.0.0.1 --port 8070
```

- 서버에 연결 후 PING을 확인하고 스트리밍을 시작한다.
- 부분 인식(partial)은 같은 줄을 덮어쓰며 실시간으로 갱신된다.
- 확정 인식(final)은 타임스탬프와 함께 새 줄에 출력된다.
- Ctrl+C를 누르면 남은 오디오를 전송하고 스트림을 정상 종료한다.

### 3. 입력 장치 목록 확인

```bash
uv run amadeus-orchestrator-realtime-cli --list-devices
```

### 4. `.env` 기준 기본 실행

```bash
uv run amadeus-orchestrator-realtime
uv run amadeus-orchestrator-realtime-cli
```

## 환경 변수 예시

```env
AMADEUS_ASR_HOST=127.0.0.1
AMADEUS_ASR_PORT=8070
AMADEUS_ASR_CHECKCODE=20250218
AMADEUS_ASR_CONNECT_TIMEOUT_SEC=10
AMADEUS_ASR_READ_TIMEOUT_SEC=180
AMADEUS_MIC_SAMPLERATE=16000
AMADEUS_MIC_CHANNELS=1
# AMADEUS_MIC_DEVICE=
```

## 디렉터리 구조

```text
src/amadeus_orchestrator/
  client/
    protocol.py          # Miracle 프로토콜 상수와 wire struct
    asr_client.py        # 동기 one-shot TCP 클라이언트
    streaming_client.py  # 동기 스트리밍 클라이언트
  input/
    microphone.py        # 마이크 장치 조회, WAV 캡처, 연속 스트림 캡처
  ui/
    realtime_window.py      # PySide6 실시간 ASR 윈도우
  cli/
    realtime_transcribe.py  # 터미널 실시간 ASR CLI 엔트리포인트
```

## 참고 사항

- 이 저장소는 현재 `MiracleASRServer`와 오직 TCP 프로토콜로만 통신한다.
- `NeuroFlow`나 `MiracleASRServer` 코드를 직접 import 하지 않는다.
- 실시간 UI(`amadeus-orchestrator-realtime`)와 CLI(`amadeus-orchestrator-realtime-cli`) 모두 `STREAM_START`, `STREAM_CHUNK`, `STREAM_END` 흐름을 사용한다.
- 부분 인식 결과는 delta가 아니라 누적된 전체 텍스트로 취급한다.
- 현재 구현은 완성된 AI 오케스트레이터가 아니라, 오케스트레이터 방향으로 가는 첫 번째 ASR 클라이언트 계층이다.
