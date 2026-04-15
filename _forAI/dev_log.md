# Dev Log

## Entries

- 2026-04-14: `cli/realtime_transcribe.py` 추가 — 터미널 기반 실시간 마이크 STT 스트리밍 CLI. 기존 `NfcpStreamClient` + `MicrophoneStream` 조합. 엔트리포인트: `amadeus-orchestrator-realtime-cli`. 로컬 NeuroFlow ASR 서버(NFCP, port 8070) 연결 테스트 완료
- 2026-04-14: `_forAI` 문서 전면 정리 — MiracleASRServer(디렉터리 없음) 참조 제거, NFCP/레거시 두 프로토콜 경로 명확히 분리, inventory/memo/plan/readme 일치 갱신

- 2026-03-31: 프로젝트명, 배포명, 패키지명, 엔트리포인트를 `amadeus_hub`에서 `amadeus_orchestrator` 계열로 변경
- 2026-03-31: 저장소를 허브보다 오케스트레이터 관점으로 재정의하고 문서와 코드 문자열을 새 이름 기준으로 정리
- 2026-03-31: 사용자 지정 새 목표에 맞춰 `amadeus_hub`를 "아바타와 AI 서비스를 연결하는 허브 후보"로 재정의하고, 현재 구현은 ASR 클라이언트 단계라고 문서에 분리 표기
- 2026-03-31: `_forAI/readme.md`, `inventory.md`, `plan.md`, `memo.md`, `README.md`를 한글 중심으로 재정리
- 2026-03-31: synced `_forAI` docs with the implemented package, CLI, realtime UI, and current repo structure
- 2026-03-31: replaced bootstrap-era notes that still described `amadeus_hub` as an empty planned repository
- 2026-03-31: recorded current gaps: no tests, no sample env file, no git metadata, and local/generated artifacts present in the repo directory
- 2026-03-27: initialized `_forAI` in `amadeus_hub` using the `forai-scaffold` skill script
- 2026-03-27: confirmed the repository is currently empty and has no package skeleton, tests, or git metadata
- 2026-03-27: added the first client-side plan for `amadeus_hub` as the dedicated `MiracleASRServer` client repository
- 2026-03-27: recorded protocol notes based on sibling `MiracleASRServer\README.md` and `MiracleASRServer\asr_protocol.md`
