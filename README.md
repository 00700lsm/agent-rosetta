<!--
  agent-rosetta
  README: concise, intent-first, and evidence-aware.
-->

<div align="center">

# 🧭 agent-rosetta

### 사람의 의도를 코드까지 잃지 않고 옮기는 AI 코딩 하네스

자연어 요구사항과 업무 흐름을 **검토 가능한 Markdown 명세**로 정리하고,<br/>
승인된 명세와 기존 코드 맥락을 바탕으로 구현 컨텍스트를 조립합니다.

<br/>

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-0.6.0-blue)](https://github.com/00700lsm/agent-rosetta)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-prototype-orange)](docs/specification-graph.md)

<br/>

[시작하기](#-시작하기) · [에이전트 연동](#-에이전트-연동) · [작동 방식](#-작동-방식) · [프로젝트 구조](#-설치-후-대상-프로젝트-구조)

</div>

---

## 💡 왜 필요한가

AI가 코드를 잘 짜는 것과 **사람이 원한 대로 동작하게 만드는 것**은 다릅니다.

테스트를 다 통과해도 정작 업무 흐름이 어색하거나, 요청하지 않은 동작까지 바뀌는 일이 흔합니다. 코드를 못 생성해서가 아니라, 요구사항을 구현으로 옮기는 사이에 의도가 조금씩 어긋나기 때문입니다.

agent-rosetta는 바로 코드를 쓰기 전에 몇 가지 장치를 둡니다.

1. 사용자의 자연어 요구사항과 프로젝트 기본 기준(PRD, 기술 스택, DB/마이그레이션)을 먼저 확인합니다.
2. 업무 흐름(BDD)과 필요한 계약·제약을 유형별 Markdown 명세로 나눕니다.
3. 모호하거나 결정되지 않은 내용은 임의로 가정하지 않고 질문으로 남깁니다.
4. 사용자가 명세를 검토하고 `status: approved`로 승인한 뒤에만 구현 컨텍스트를 조립합니다.
5. 구현이 승인된 의도와 맞는지 확인한 근거를 이력으로 남깁니다.

> 코드를 빨리 많이 뽑아내는 도구가 아닙니다. 처음 의도와 최종 동작 사이의 의미 손실을 줄이는 데 초점을 둡니다.

## ✨ 설계 원칙

| 원칙 | 적용 방식 |
|---|---|
| 🎯 **의도 보존** | 요구사항의 목적과 기대 동작을 그대로 유지하고, 임의로 해석을 바꾸지 않습니다. |
| 🔎 **근거 우선** | 확인하지 않은 시스템 구조나 기술 제약을 사실처럼 가정하지 않습니다. |
| 🧩 **맥락 분리와 연결** | 명세를 유형별로 나누고, `depends_on`·`references`·`implements`·`verifies` 관계로 연결합니다. |
| 🙋 **명시적 승인** | AI가 쓴 설계 초안과 사람이 승인한 명세를 구분합니다. |
| 🛡️ **과도한 확신 금지** | 구조 검증을 통과했다고 해서 내용의 의미까지 맞다고 포장하지 않습니다. |

## 🚀 시작하기

### 요구 사항

- Python 3.10 이상
- [uv](https://docs.astral.sh/uv/)

### 프로젝트에 설치

대상 프로젝트 루트에서 실행합니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here
```

기본으로 `.harness/` 디렉토리와 공통 지침, 지원하는 에이전트 어댑터를 함께 설치합니다. 특정 도구만 골라 설치하려면 `--agents` 옵션을 줍니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --agents claude,cursor,codex
```

필요한 지침과 스캐폴드 파일, 그리고 프로젝트 전용 격리 CLI(`.harness/.venv/bin/rosetta`)만 대상 프로젝트 안에 생성됩니다. `.harness/.gitignore`가 `.venv/`를 자동 제외하며, `agent-rosetta`는 프로젝트 의존성이나 전역 PATH에 추가되지 않습니다. (로컬 CLI 생성을 건너뛰려면 `--no-local-cli` 옵션을 줍니다.)

### 작업 시작

설치를 마쳤다면 코딩 에이전트에서 아래 한 줄로 작업을 시작합니다.

```text
/rosetta start
```

자연어로 요청을 넘기면 에이전트가 요구사항 정리, 베이스라인 확인, 명세 작성, 승인 요청, 컨텍스트 구성, 구현, 검증, 이력 기록까지 이어서 진행합니다. 중간에 설계 승인이나 중요한 의사결정이 필요할 때만 멈춥니다.

진행 중에는 다음 명령으로 상태를 이어서 관리할 수 있습니다.

- `/rosetta revise` — 추가·변경 요구사항을 기존 명세에 반영 (영향 분석 · 버전업 · 이력 기록)
- `/rosetta status` — 현재 작업 상태와 차단 사유 확인
- `/rosetta next` — 우선순위가 가장 높은 다음 작업 이어가기
- `/rosetta tasks` — 활성 태스크 목록 조회

`scan`, `spec validate/graph/impact/approve`, `impact validate`, `context`는 에이전트가 내부에서 호출하는 CLI 유틸리티입니다. 사용자가 직접 순서대로 입력할 필요는 없습니다.

## 🤖 에이전트 연동

공통 규칙은 `AGENTS.md`에, 반복 작업 절차는 Agent Skill(`SKILL.md`)에 둡니다. 각 도구 전용 파일은 이 공통 규칙을 연결하는 얇은 어댑터 역할만 합니다.

| 에이전트 | 프로젝트 지침 | Skill |
|---|---|---|
| Codex CLI / OpenCode | `AGENTS.md` | `.agents/skills/rosetta/` |
| Claude Code | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/rosetta/` |
| Cursor | `AGENTS.md`, `.cursor/rules/rosetta.mdc` | `.cursor/skills/rosetta/` |
| Gemini CLI | `GEMINI.md` → `AGENTS.md` | 공통 지침 연결 |
| GitHub Copilot | `.github/copilot-instructions.md` | `.github/skills/rosetta/` |

도구마다 Skill을 자동으로 인식하는 방식과 지원 버전이 다릅니다. `/rosetta start`가 바로 동작하지 않는 환경이라면 에이전트에게 `.agents/skills/rosetta/SKILL.md`를 읽고 `start` 절차를 따르라고 지시하면 됩니다.

## 🔄 작동 방식

```text
Requirement → Baseline → Specifications (BDD & Contracts) → Approval → Route → Context → Implement → Verify → Record
```

| 단계 | 역할 |
|---|---|
| 📝 **Requirement** | 사용자가 전달한 원본 요구사항 기록 |
| 🧱 **Baseline** | 초기 프로젝트의 전체 PRD, 기술 스택, DB/마이그레이션 기준 확인 |
| 🧠 **Specifications** | BDD 업무 흐름(`behavior`)과 필요한 계약·제약 명세 작성 |
| 🧭 **Route** | 명세 그래프에서 선행 조건과 하류 변경 영향 범위 파악 |
| 📦 **Context** | 승인된 명세(위상 정렬)와 1-hop 참고 명세를 결정론적으로 조립 |
| 🛠️ **Implement** | 조립된 컨텍스트 범위 안에서 코드 구현 |
| 🧪 **Verify** | 구조·참조 확인 및 승인된 의도와 실제 동작 비교 |
| 📚 **Record** | 승인·실행·검증 이력 누적 |

`scan`은 별도 개발 단계가 아니라 Specifications, Route, Context, Verify 단계에서 공통으로 쓰는 정적 코드 분석 기능입니다.

### Domain Flow와 Development Rail

- **Domain Flow**: 제품과 업무 시스템이 어떤 흐름으로 동작해야 하는가
- **Development Rail**: 그 동작을 구현하기 위해 개발 작업을 어떤 순서로 밟는가

두 흐름은 서로 다른 문제이므로 섞어 쓰지 않고 구분해 다룹니다.

## 🗂️ 설치 후 대상 프로젝트 구조

```text
project/
├── AGENTS.md
├── .agents/skills/rosetta/
│   ├── SKILL.md
│   └── references/             # start, revise, verify
├── [tool-specific adapters]    # 선택한 에이전트 프로필만 생성
└── .harness/
    ├── .gitignore              # .venv/ 및 generated/*.json 제외
    ├── .venv/                  # 프로젝트 전용 격리 CLI (Git 미추적)
    ├── agent-install.json
    ├── governance/
    │   ├── principles.md
    │   ├── collaboration.md
    │   └── workflow.md
    ├── specifications/
    │   ├── requirements/       # 전체 PRD(prd.md) 및 독립 정책
    │   ├── behavior/           # BDD 업무 프로세스·시나리오
    │   ├── data/               # 전체 DB 스키마·마이그레이션 기준(schema.md)
    │   ├── interface/          # API·이벤트·에러 계약
    │   ├── technical/          # 기술 스택·아키텍처 기준(stack.md)
    │   ├── quality/            # 보안·성능·UX 일관성 기준
    │   └── verification/       # 검증 기준과 근거
    ├── generated/
    ├── graph/
    │   └── graph.json          # frontmatter에서 자동 생성
    └── work/
        └── <work-id>/
            ├── task.json
            ├── requirements.md
            ├── impact_brief.json
            ├── context_manifest.json
            └── ledger.jsonl
```

## 📁 agent-rosetta 저장소 구조

이 저장소는 Python CLI 패키지이며, 위 디렉토리는 `rosetta init`을 실행했을 때 대상 프로젝트 쪽에 만들어집니다.

```text
agent-rosetta/
├── src/agent_rosetta/
│   ├── cli.py              # CLI 진입점과 명령 라우팅
│   ├── specs.py            # 명세 파싱, EdgePolicy, DependencyView/ImpactView, 일괄 승인
│   ├── core.py             # 영향 검증, 컨텍스트 조립, 이력 기록
│   ├── tasks.py            # 태스크 상태와 다음 행동 관리
│   ├── scanner.py          # Python AST 정적 코드 분석
│   ├── agent_setup.py      # Skill 및 에이전트 어댑터 설치·갱신
│   ├── templates.py        # .harness 기본 문서 템플릿
│   └── init_project.py     # 대상 프로젝트 초기화
├── tests/                  # 단위·설치·태스크·명세 그래프 테스트
├── docs/                   # 설계 및 연동 문서
├── README.md
└── pyproject.toml
```

## 🔁 업데이트

CLI 캐시 갱신과 프로젝트 안의 관리 파일 갱신은 별개입니다. 먼저 `--dry-run`으로 바뀔 내용을 확인한 뒤 적용하세요.

```bash
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root . --dry-run
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root .
```

설치할 때 기록한 해시와 현재 파일이 같을 때만 자동으로 갱신하며, 프로젝트 전용 로컬 CLI(`.harness/.venv/bin/rosetta`)도 함께 새 버전으로 동기화합니다. 사용자가 직접 수정한 파일이나 관리 블록은 `CONFLICT`로 표시하고 덮어쓰지 않습니다. 자세한 명령과 버전 고정 방법은 [docs/agent-integration.md](docs/agent-integration.md)를 참고하세요.

## 🧰 v0.6 프로토타입 범위

| 기능 | 역할 |
|---|---|
| `rosetta init` | `.harness/`와 에이전트 지침·Skill 설치 |
| `rosetta update` | 설치 해시를 기준으로 관리 파일 안전 갱신 |
| `rosetta scan` (내부) | Python AST 기반 정적 정보 추출 |
| `rosetta spec validate/graph/impact/approve` (내부) | 명세 메타데이터·관계·DAG 검증, 그래프 생성, 관계·도메인별 영향 조회, 일괄 승인 |
| `rosetta impact validate` (내부) | 영향 분석 참조 및 승인 상태 검증 |
| `rosetta context` (내부) | 승인된 명세(위상 정렬)와 1-hop 참고 명세 기반 컨텍스트 조립 |
| `rosetta status` / `tasks` / `next` | 현재 상태, 활성 태스크, 다음 진행 조회 |
| `rosetta task create/update` | 태스크 상태·우선순위·다음 행동·차단 사유 관리 |

## ⚠️ 검증의 한계

- 구조 검증을 통과했다고 해서 요구사항의 의미까지 맞다는 뜻은 아닙니다.
- 승인 해시는 전자서명이 아닙니다.
- 정적 AST 분석만으로는 런타임 동작 전체를 파악할 수 없습니다.
- 컨텍스트를 일정한 순서로 직렬화해도 LLM의 KV Cache 적중을 보장하지는 않습니다.
- 토크나이저가 없으면 토큰 수는 UTF-8 바이트 기준으로 근사 계산합니다.
- 설치된 Skill과 지침은 강제 실행 엔진이 아니므로, 실제 준수 여부는 사용하는 에이전트와 실행 환경에 달려 있습니다.

## 🧪 개발 및 테스트

```bash
git clone https://github.com/00700lsm/agent-rosetta.git
cd agent-rosetta
uv sync --extra dev
uv run pytest -q
uv run rosetta --help
```

### 버전 관리 규칙

- **SemVer(`0.MINOR.PATCH`)**: 새 기능·CLI·워크플로우 추가 시 `MINOR` 증가, 버그 수정·문서/문구 보완 시 `PATCH` 증가.
- **동기화 대상**: 버전을 올릴 때 `pyproject.toml`, `src/agent_rosetta/__init__.py`(`__version__`), `README.md` 배지를 함께 갱신합니다(테스트에서 `pyproject.toml`과 `__version__` 일치를 검증합니다).
- **커밋 · 태그 규칙**: 커밋 메시지 맨 앞에 `[vX.Y.Z]` 접두사를 붙이고, 버전이 바뀔 때 `vX.Y.Z` Git 태그를 함께 푸시합니다.

---

<div align="center">

**Built around intent. Verified against behavior.**

[Repository](https://github.com/00700lsm/agent-rosetta) · [Agent Integration](docs/agent-integration.md) · [Specification Graph](docs/specification-graph.md) · [MIT License](LICENSE)

</div>
