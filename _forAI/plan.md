# Plan

## 현재 목표

- `amadeus_orchestrator`를 장기적으로 아바타와 AI 서비스를 연결하는 오케스트레이터 계층으로 가져간다.
- 다만 당장 구현은 ASR 경계만 있으므로, 현재 코드가 보여주는 책임과 미래 허브 책임을 분리해서 확장한다.
- `NeuroFlow`는 베이스 AI 시스템으로 두고, `amadeus_orchestrator`는 그 위 서비스를 외부 소비자에게 연결하는 레이어로 키운다.

## 현재 구현 책임

- one-shot 마이크 캡처와 전사 (레거시 MiracleASR 프로토콜)
- 실시간 마이크 STT 스트리밍 CLI (NFCP)
- 실시간 마이크 STT 스트리밍 UI, PySide6 (NFCP)
- `PING`, `ASR_TRANSCRIBE_STREAM` 지원 NFCP 스트리밍 클라이언트
- 로컬 마이크 입력과 PCM 변환

## 다음 단계

### 1. 레거시 경로 정리

- `asr_client.py` / `mic_transcribe.py`의 레거시 MiracleASR 프로토콜을 NFCP로 마이그레이션할지 결정
- 마이그레이션한다면 one-shot NFCP 요청 방식 확인 (NeuroFlow ASR 서버 one-shot 지원 여부)
- 마이그레이션하지 않는다면 레거시 경로를 명시적으로 deprecated 표기

### 2. 현재 ASR 경계를 안정화

- 프로토콜 경계 테스트 추가
- fake socket 기반 클라이언트 테스트 추가
- 실제 NeuroFlow ASR 서버에 붙는 smoke test 경로 추가

### 3. 허브 방향의 경계 정의

- `amadeus_orchestrator`가 장기적으로 어떤 외부 API를 노출할지 정리
- Unity / Unreal / 기타 엔진 클라이언트가 붙는 방식 정의
- MCP를 도입할지, 별도 API 계층을 둘지 판단 기준 정리

### 4. 설정과 런타임 정리

- CLI와 UI의 env 파싱을 공통 config 계층으로 정리
- `.env.example` 추가
- timeout, samplerate, chunk interval 같은 기본값을 한 곳에서 관리

### 5. 허브 확장 전 준비

- ASR 외에 LLM, TTS 같은 기능을 어떻게 수용할지 책임 분리
- 단일 서비스 클라이언트 묶음인지, 실제 서버/API 프로세스로 갈지 결정
- 세션, 라우팅, 오류 전달, 상태 노출 규칙 설계

## 구조 원칙

- `amadeus_orchestrator`는 현재도 앞으로도 `NeuroFlow` 내부 구현을 직접 import 하지 않는다.
- 현재 주 프로토콜 경계는 NeuroFlow NFCP다.
- 입력 장치 처리와 네트워크 프로토콜 처리는 분리한다.
- UI / CLI는 orchestration layer로 두고, transport 로직을 흡수하지 않게 유지한다.
- 장기 목표를 문서에 적더라도, 구현되지 않은 범위를 이미 있는 것처럼 쓰지 않는다.

## 리스크

- 허브라는 목표만 앞서가고 실제 경계 정의가 늦어지면 문서와 코드가 계속 어긋난다.
- 테스트 부재로 인해 소켓 framing 회귀를 놓치기 쉽다.
- 레거시 경로가 정리되지 않으면 두 프로토콜 스택이 혼재해 유지 비용이 늘어난다.
- 현재 구현이 ASR 전용이라 LLM/TTS 확장 시 공통 세션 모델이 다시 필요할 수 있다.
- MCP를 너무 일찍 확정하면 실제 소비자 요구와 맞지 않을 수 있다.
