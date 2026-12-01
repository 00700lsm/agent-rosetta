<!-- rosetta:begin -->
## Rosetta 작업 흐름

저장소의 기존 규칙을 따르면서 각 변경을 Route → Implement → Verify → Record 순서로 진행한다.

1. **Route** — 요청의 범위와 확인 가능한 완료 조건을 정한다. 완료 조건별 필수 자동 검사를 `.rosetta/verify.json`의 `requirements`에 연결하고, 프로젝트에서 쓰는 명령을 `checks`에 등록한다. 작업을 이어서 진행해야 하면 `.rosetta/task-template.md`에 계획을 기록한다.
2. **Implement** — 프로젝트의 구조와 관례에 맞춰 수정한다. 사용자가 작업 중인 변경을 보존한다.
3. **Verify** — 변경과 검증 계획이 들어 있는 커밋을 `rosetta verify --ref <commit>`으로 검사한다. 수동 확인은 결과를 작업 기록에 남긴다.
4. **Record** — 검증한 커밋, CLI 판정, 검사 로그, 남은 확인 사항을 기록한다. 필수 수동 확인이 남아 있으면 전체 작업을 진행 중으로 표시한다.
<!-- rosetta:end -->
