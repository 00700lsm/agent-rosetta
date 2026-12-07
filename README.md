# agent-rosetta

**사용자의 업무 의도를 실제 코드 동작까지 보존하기 위한 AI 코딩 하네스.**

자연어 요구사항을 BDD 기반 설계 명세로 번역하고, 사용자가 승인한 설계와 기존 시스템의 기술적 제약을 기준으로 구현 컨텍스트를 구성한다.

## 실행

Python 3.10 이상과 [uv](https://docs.astral.sh/uv/)가 필요하다. DD-AGENT와 같은 `uvx --from git+...` 방식으로 실행한다.

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta scan
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design validate --work-id work-001
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design approve --work-id work-001 --by "your-id"
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta impact validate --work-id work-001
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta context --work-id work-001
```

특정 개발 브랜치나 릴리스 태그는 `--from git+https://github.com/00700lsm/agent-rosetta.git@<ref>`로 지정한다. 재현 가능한 실행에는 태그 또는 커밋 고정을 권장한다.

## 목적과 원칙

- 자연어 의도와 업무 흐름을 BDD 시나리오로 번역한다.
- AI 초안과 사용자 승인 설계를 분리한다.
- 도메인 업무 흐름(`01_domains`)과 기술 명세(`01_specs`)를 분리한다.
- `contracts.yaml`의 `spec_refs`로 두 축을 연결한다.
- Python 표준 `ast`로 정적으로 관찰 가능한 코드 사실만 추출한다.
- CLI는 구조·참조 무결성을 검사하고 컨텍스트를 결정론적으로 직렬화한다.
- 구조 검증 성공을 의미적 정확성이나 형식적 증명으로 과장하지 않는다.

## 프로젝트 내부 구조

```text
.harness/
├── 00_static/       # rail.md, invariants.md
├── 01_specs/        # stack.md, db.md, backend.md, frontend.md, design.md
├── 01_domains/      # 업무 flow.md, contracts.yaml, relations/
├── 02_generated/    # symbols.json, deps.json, interfaces.json
└── 03_work/         # 작업별 요구사항·설계·영향·컨텍스트·이력
```

작업별 산출물은 `.harness/03_work/<work_id>/`에 둔다.

| 파일 | 역할 |
|---|---|
| `requirements.md` | 사용자 원본 요구사항 |
| `design_spec.json` | BDD 기반 작업 설계 초안 및 승인 정보 |
| `impact_brief.json` | 수정 대상, 도메인, 기술 명세 및 검증 범위 |
| `context_manifest.json` | 실제 포함 파일, Hash, 토큰 근사치 |
| `ledger.jsonl` | 실행·승인·검증 이벤트 |

## Development Rail

`Requirement → Design → Route → Context → Implement → Verify → Record`

`scan`은 독립 단계가 아니라 Design, Route, Context, Verify에서 사용하는 공통 분석 기능이다.

## v0.1 범위

포함: `init`, `scan`, `design validate`, `design approve`, `impact validate`, `context`, Python AST 분석, 승인 Revision 검사, 참조 검증, 결정론적 직렬화.

제외: AI 모델 직접 호출, 자동 코드 수정, React·DB·디자인 토큰 분석, 범용 다중 언어 파서, 자동 도메인 문서 Sync, 자동 컨텍스트 절단, 의미적 정확성의 완전 자동 판정.

## 검증의 한계

`design validate`는 구조적 유효성을 검사한다. 설계가 사용자 의도와 의미적으로 일치하는지는 사람이 검토해야 한다. 승인 Hash는 승인 이후 본문 변경을 감지하기 위한 무결성 장치이며 디지털 서명이나 악의적 변조 방지 수단은 아니다.

`scan`은 Python AST에서 관찰되는 정적 정보만 기록한다. 동적 호출과 런타임 DI는 추측하지 않는다. `context`는 토큰 예산 초과 시 경고만 출력하며 자동으로 자르지 않는다. 기본 구성은 정확한 토큰 수 대신 UTF-8 바이트 기반 근사치를 기록한다.

## 개발

```bash
uv sync --dev
uv run pytest
uv run rosetta --help
```

MIT License
