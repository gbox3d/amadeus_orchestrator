# Memo

## 버전 관리

- `pyproject.toml` 기준 현재 버전은 `0.2.0`
- `major.minor.patch`를 유지
- protocol/API 호환이 깨지면 `major`
- 기능 확장이나 허브 범위 확대는 `minor`
- 버그 수정과 내부 정리는 `patch`

## 현재 판단 메모

- `amadeus_orchestrator`의 장기 목표는 오케스트레이터지만, 현재 코드는 ASR 클라이언트다.
- `NeuroFlow`는 베이스 AI 시스템이고, 현재 `amadeus_orchestrator`는 `NeuroFlow`에 직접 붙는 것이 아니라 `MiracleASRServer`를 통해 간접 사용한다.
- 지금 단계에서 MCP를 "반드시 써야 하는 전제"로 고정할 필요는 없다.
- 다만 여러 엔진과 여러 AI 기능을 공통 인터페이스로 묶으려면 MCP가 유력 후보가 될 수 있다.

## 열린 질문

- 아바타 쪽이 붙는 최종 진입점은 TCP 서버인가, HTTP/WebSocket API인가, MCP 서버인가?
- 허브가 직접 세션을 관리할 것인가, 아니면 각 AI 서비스 앞단 라우터 역할만 할 것인가?
- realtime stop 시 `STREAM_CANCEL`을 쓸지 `STREAM_END`만 쓸지 명확히 정할 필요가 있다.
- CLI와 UI의 env 파싱을 공통 `config.py`로 올릴지 여부
- LLM, TTS가 붙을 때 공통 request/response 모델을 둘지 서비스별 어댑터를 둘지 여부

## 판단 기준

- `MiracleASRServer` 프로토콜 호환성은 계속 유지되어야 한다.
- 같은 머신 / 원격 머신 모두에서 동일한 경계로 동작해야 한다.
- transport와 protocol parsing은 실제 오디오 장치 없이도 테스트 가능해야 한다.
- 문서에서 장기 비전과 현재 구현을 섞지 않는다.
- `NeuroFlow` 내부 구현에 직접 결합해야만 되는 기능이라면 허브 경계 재검토가 필요하다.

## 짧은 메모

- request code: `PING=99`, `TRANSCRIBE=1`, `STREAM_START=17`, `STREAM_CHUNK=18`, `STREAM_END=19`, `STREAM_CANCEL=20`
- streaming event code: `ACK=0`, `PARTIAL=1`, `FINAL=2`
- partial payload는 incremental diff가 아니라 누적 전체 텍스트
- 현재 스트리밍 입력 경로는 `pcm_s16le`, `16000Hz`, `mono`
- realtime chunk 전송 주기는 `ui/realtime_window.py`에서 현재 `0.3초`
- CLI는 선택적 `--env`를 읽고, UI는 프로젝트 루트 `.env`를 읽는다
- 같이 볼 문서:
  - `E:\work\Aurora\NeuroFlow\README.md`
  - `E:\work\Aurora\MiracleASRServer\README.md`
  - `E:\work\Aurora\MiracleASRServer\asr_protocol.md`
