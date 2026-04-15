# Memo

## 버전 관리

- `pyproject.toml` 기준 현재 버전은 `0.2.0`
- `major.minor.patch`를 유지
- protocol/API 호환이 깨지면 `major`
- 기능 확장이나 허브 범위 확대는 `minor`
- 버그 수정과 내부 정리는 `patch`

## 현재 판단 메모

- `amadeus_orchestrator`의 장기 목표는 오케스트레이터지만, 현재 코드는 ASR 클라이언트다.
- 스트리밍 경로(`NfcpStreamClient`)는 NeuroFlow ASR 서버에 NFCP로 직접 연결한다.
- 레거시 one-shot 경로(`MiracleAsrClient`)는 구형 MiracleASR TCP 프로토콜을 사용하며, 현재 해당 서버가 별도 실행 중인지 별도 확인 필요.
- 지금 단계에서 MCP를 "반드시 써야 하는 전제"로 고정할 필요는 없다.
- 다만 여러 엔진과 여러 AI 기능을 공통 인터페이스로 묶으려면 MCP가 유력 후보가 될 수 있다.

## 프로토콜 메모

### NFCP/1.0 (주 스트리밍 경로)

- MAGIC: `NFCP`, 헤더 크기: 68 bytes, little-endian
- command code: `PING=99`, `ASR_TRANSCRIBE_STREAM=1002`
- status code: `NONE=0`, `ACCEPTED=100`, `PARTIAL=102`, `COMPLETED=103`
- streaming event: `ACK=0`, `PARTIAL=1`, `FINAL=2`
- meta는 JSON, action 필드: `"start"` / `"end"`
- partial payload는 incremental diff가 아니라 누적 전체 텍스트
- 스트리밍 입력: `pcm_s16le`, `16000Hz`, `mono`
- chunk 전송 주기: `0.3초` (CLI, UI 공통)

### 레거시 MiracleASR TCP (one-shot 경로)

- wire struct: `<ii` (checkcode, request_code) + `<iiB` (checkcode, request_code, status_code)
- request code: `PING=99`, `TRANSCRIBE=1`, `STREAM_START=0x11`, `STREAM_CHUNK=0x12`, `STREAM_END=0x13`, `STREAM_CANCEL=0x14`
- format code: `WAV=1`, `MP3=2`, `WEBM=3`, `MP4=4`, `PCM_S16LE=5`
- `asr_client.py`에만 사용. 스트리밍 경로는 NFCP로 전환 완료.

## 열린 질문

- 아바타 쪽이 붙는 최종 진입점은 TCP 서버인가, HTTP/WebSocket API인가, MCP 서버인가?
- 허브가 직접 세션을 관리할 것인가, 아니면 각 AI 서비스 앞단 라우터 역할만 할 것인가?
- 레거시 `asr_client.py` / `mic_transcribe.py`를 NFCP로 마이그레이션할지 여부
- CLI와 UI의 env 파싱을 공통 `config.py`로 올릴지 여부
- LLM, TTS가 붙을 때 공통 request/response 모델을 둘지 서비스별 어댑터를 둘지 여부

## 판단 기준

- 같은 머신 / 원격 머신 모두에서 동일한 경계로 동작해야 한다.
- transport와 protocol parsing은 실제 오디오 장치 없이도 테스트 가능해야 한다.
- 문서에서 장기 비전과 현재 구현을 섞지 않는다.
- `NeuroFlow` 내부 구현에 직접 결합해야만 되는 기능이라면 허브 경계 재검토가 필요하다.

## 환경 변수 기본값

| 변수 | 기본값 | 설명 |
|---|---|---|
| `AMADEUS_ASR_HOST` | `127.0.0.1` | ASR 서버 호스트 |
| `AMADEUS_ASR_PORT` | `8070` | ASR 서버 포트 |
| `AMADEUS_ASR_CHECKCODE` | `20250218` | 레거시 프로토콜 checkcode |
| `AMADEUS_MIC_SAMPLERATE` | `16000` | 마이크 샘플레이트 |
| `AMADEUS_MIC_CHANNELS` | `1` | 마이크 채널 수 |
| `AMADEUS_MIC_DEVICE` | (없으면 기본 장치) | sounddevice 장치 인덱스 |
