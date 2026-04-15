# _forAI 안내

## 한 줄 요약

`amadeus_orchestrator`는 장기적으로 아바타/엔진 계층과 여러 AI 서비스 계층 사이에 놓이는 오케스트레이터를 목표로 한다. 현재 구현은 NeuroFlow ASR 서버에 NFCP 프로토콜로 연결하는 ASR 전용 클라이언트 패키지다.

## 목표 재정의

- 최종 방향: 아바타 애플리케이션이 `amadeus_orchestrator`를 통해 LLM, ASR, TTS, 각종 AI 기능을 사용하는 구조
- AI 베이스 시스템: `E:\work\Aurora\NeuroFlow`
- 현재 구현 범위: NeuroFlow ASR 서버(NFCP)에 붙는 ASR 전용 클라이언트 — 터미널 CLI, PySide6 UI
- 아직 없는 것: 아바타용 서버 API, MCP 서버/클라이언트, LLM/TTS 오케스트레이션, 엔진 SDK 계층

## 개념 정리

현재 생각하는 구조를 역할로 나누면 아래에 가깝다.

```text
북향 경계
  Unity / Unreal / 기타 엔진 기반 아바타
    -> amadeus_orchestrator

허브 코어
  세션 관리 / 상태 전달 / 서비스 라우팅 / 멀티모달 orchestration

남향 경계
  ASR / LLM / TTS / 기타 AI 서비스
  NeuroFlow 및 그 위에 놓인 각종 서버/어댑터
```

즉 `amadeus_orchestrator`의 개념은 단순 ASR 클라이언트보다 크고, "아바타용 AI gateway + orchestrator + service hub"에 더 가깝다.

## 이것이 MCP와 같은가

- 현재 코드베이스에는 공식 MCP 프로토콜 서버/클라이언트 구현이 없다.
- 따라서 지금의 `amadeus_orchestrator`를 "이미 MCP를 쓰는 시스템"이라고 정의하는 것은 부정확하다.
- 하지만 "여러 AI 기능을 공통 경계 뒤에 두고 표준화해서 쓰게 한다"는 발상 자체는 MCP적인 성격을 가진다.
- 차이는 범위다. MCP는 주로 모델과 도구/리소스 연결 규약이고, 지금 구상은 아바타 연동, 실시간 스트리밍, 세션, 상태, 멀티서비스 라우팅까지 포함한다.
- 결론적으로 이 개념은 `MCP 그 자체`라기보다 `MCP를 일부 계층으로 포함할 수도 있는 더 큰 오케스트레이터 개념`에 가깝다.
- 이후 여러 엔진이나 툴이 공통 방식으로 AI 기능을 호출해야 할 필요가 커지면, `amadeus_orchestrator` 내부 또는 외곽 경계에 MCP 어댑터/MCP 서버 계층을 얹는 방향을 검토할 수 있다.

## 현재 구현 위치

현재 동작 구조는 두 경로가 공존한다.

```text
[NFCP 경로 — 주 스트리밍]
마이크 -> MicrophoneStream -> PCM_S16LE -> NfcpStreamClient -> NeuroFlow ASR 서버
                                                            <- PARTIAL / FINAL text
실행: realtime_transcribe.py (CLI) 또는 realtime_window.py (PySide6 UI)

[레거시 경로 — one-shot]
마이크 -> WAV 녹음 -> MiracleAsrClient -> (구형 MiracleASR 프로토콜 TCP) -> ASR 서버
실행: mic_transcribe.py (대화형 CLI)
```

장기적으로 생각하는 구조는 아래다.

```text
Unity / Unreal / 기타 엔진 기반 아바타
  -> amadeus_orchestrator
  -> ASR / LLM / TTS / 기타 AI 서비스
  -> NeuroFlow 및 기타 백엔드
```

현재 문서에서 가장 중요한 원칙은 아래 하나다.

- 장기 비전과 현재 구현을 절대 같은 수준으로 서술하지 않는다.

## 읽는 순서

1. `readme.md`
2. `inventory.md`
3. `plan.md`
4. `memo.md`
5. `dev_log.md`

## 파일 역할

- `inventory.md`: 현재 저장소 구조, 구현된 모듈, 런타임 자산, 남은 공백
- `plan.md`: 새 목표 기준에서의 다음 정리 단계와 우선 작업
- `memo.md`: 경계 정의, 프로토콜 메모, 남은 질문
- `dev_log.md`: `_forAI` 문서 동기화 이력

## 저장소

- 이름: `amadeus_orchestrator`
- 경로: `E:\work\Aurora\amadeus_orchestrator`

## 중요한 형제 저장소

- `E:\work\Aurora\NeuroFlow`: AI 베이스 시스템. ASR core 포함, NFCP 프로토콜 서버(`nf-asr-server`) 제공

## `_forAI` 밖에서 같이 볼 문서

- `E:\work\Aurora\amadeus_orchestrator\README.md`: 공개용 사용 문서. 현재 실행 가능한 기능과 구조 설명
- `E:\work\Aurora\amadeus_orchestrator\pyproject.toml`: 패키지 메타데이터와 엔트리포인트
- `E:\work\Aurora\NeuroFlow\README.md`: AI 베이스 시스템의 canonical 경계와 실행 방식

## 현재 구현 기준 핵심 정리

- `amadeus_orchestrator`는 아직 자체 오케스트레이터 서버가 아니라 클라이언트 패키지다.
- 구현된 기능은 one-shot 마이크 녹음 전사, 실시간 스트리밍 ASR CLI, 실시간 스트리밍 ASR UI(PySide6)다.
- NFCP 경로(스트리밍)는 NeuroFlow ASR 서버에 직접 연결한다. 레거시 경로(one-shot)는 구형 TCP 프로토콜을 사용한다.
- `NeuroFlow`는 직접 import 대상이 아니라, 서버 뒤쪽의 AI 베이스 시스템으로 보는 편이 맞다.
- 현재 구현만 놓고 보면 `amadeus_orchestrator`는 "미래 오케스트레이터 구조를 향한 첫 번째 ASR 전용 접점"이다.
- 따라서 현재 repo를 설명할 때는 "오케스트레이터 후보" 또는 "오케스트레이터 방향의 초기 구현"이라고 쓰는 것이 가장 정확하다.

## 작업 가정

- 같은 PC에서 돌리더라도 `amadeus_orchestrator`는 네트워크 경계 너머의 서비스를 사용한다.
- `NeuroFlow` 코드를 직접 끌어다 쓰지 않는다.
- 부분 인식 결과는 delta patch가 아니라 "지금까지 누적된 전체 텍스트"로 해석한다.
- 문서와 코드 모두에서 "장기 목표"와 "현재 구현"을 명확히 분리해서 표현해야 한다.
- 현재 저장소에는 자동화 테스트가 없고, git 초기화도 되어 있지 않다.
