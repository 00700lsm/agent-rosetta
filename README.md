<!--
  agent-rosetta
  README: concise, intent-first, and evidence-aware.
-->

<div align="center">

# 🧭 agent-rosetta

### 사람의 의도를 코드까지 잃지 않고 전달하는 AI 코딩 하네스

자연어 요구사항을 **검토 가능한 유형별 Markdown 명세**로 바꾸고,
승인된 의도와 기존 시스템의 맥락을 바탕으로 구현 컨텍스트를 구성합니다.

<br/>

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-0.4.0-blue)](https://github.com/00700lsm/agent-rosetta)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-prototype-orange)](docs/v0.1-design.md)

<br/>

[시작하기](#-시작하기) · [에이전트 연동](#-에이전트-연동) · [작동 방식](#-작동-방식) · [프로젝트 구조](#-프로젝트-구조)

</div>

---

## 💡 왜 필요한가

AI가 코드를 작성하는 능력과 **사용자가 원한 동작을 정확히 구현하는 능력**은 다릅니다.

테스트가 통과해도 업무 흐름의 일부가 빠질 수 있고, 요청하지 않은 동작까지 바뀔 수 있습니다. 문제는 코드 생성 자체보다 요구사항이 구현으로 옮겨지는 과정에서 의미가 달라지는 데 있습니다.

agent-rosetta는 다음 과정을 둡니다.

1. 사용자의 자연어 요구사항을 해석합니다.
2. 업무 흐름과 예외 조건을 설계 명세로 정리합니다.
3. 모호하거나 결정되지 않은 내용은 질문으로 남깁니다.
4. 사용자가 명세를 검토하고 `status: approved`로 승인한 뒤 구현 컨텍스트를 구성합니다.
5. 구현 결과가 승인된 의도와 맞는지 검증할 근거를 남깁니다.

> **핵심 목표:** 코드를 많이 생성하는 것이 아니라, 처음 의도와 최종 동작 사이의 의미 손실을 줄이는 것.

## ✨ 설계 원칙

| 원칙 | 적용 방식 |
|---|---|
| 🎯 **의도 보존** | 요구사항의 목적과 기대 동작을 유지하고, 임의로 의미를 바꾸지 않습니다. |
| 🔎 **근거 우선** | 확인되지 않은 시스템 구조나 기술 제약을 사실처럼 가정하지 않습니다. |
| 🧩 **맥락 분리와 연결** | 명세 유형을 분리하고 DAG 관계로 필요한 연결을 명시합니다. |
| 🙋 **명시적 승인** | AI가 만든 설계 초안과 사용자가 승인한 설계를 구분합니다. |
| 🛡️ **과도한 확신 금지** | 구조 검증을 의미적 정확성이나 형식적 증명으로 포장하지 않습니다. |

## 🚀 시작하기

### 요구 사항

- Python 3.10 이상
- [uv](https://docs.astral.sh/uv/)

### 프로젝트에 설치

프로젝트 루트에서 실행합니다.

    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here

기본값으로 .harness/와 공통 지침, 지원되는 에이전트별 어댑터를 설치합니다. 일부 도구만 적용하려면:

    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --agents claude,cursor,codex

설치되는 파일은 대상 프로젝트 내부에 생성됩니다. agent-rosetta CLI 자체를 프로젝트 의존성으로 추가하지 않습니다.

### 작업 시작

프로젝트에 설치한 뒤 코딩 에이전트에서 다음 한 줄로 시작합니다.

    /rosetta start

사용자가 자연어로 작업을 설명하면 에이전트가 요구사항 정리 → 유형별 명세 작성 → 사용자 승인 → DAG 기반 영향 분석 → 컨텍스트 구성 → 구현 → 검증 → 기록을 이어서 진행합니다. 설계 승인처럼 사용자 판단이 필요한 지점에서만 멈춥니다. 후속 대화에서는 `/rosetta status`로 상태를 확인하고, `/rosetta next`로 다음 진행을 이어가며, `/rosetta tasks`로 활성 태스크를 조회할 수 있습니다.

`scan`, `spec validate/graph/impact`, `impact validate`, `context`는 에이전트가 내부적으로 사용하는 CLI 유틸리티입니다. 사용자가 순서대로 직접 실행할 필요는 없습니다.

## 🤖 에이전트 연동

공통 규칙은 AGENTS.md, 반복 작업 절차는 Agent Skill(SKILL.md)에 둡니다. 각 도구별 파일은 공통 규칙을 연결하는 얇은 어댑터입니다.

| 에이전트 | 프로젝트 지침 | Skill |
|---|---|---|
| Codex CLI / OpenCode | AGENTS.md | .agents/skills/rosetta/ |
| Claude Code | CLAUDE.md → AGENTS.md | .claude/skills/rosetta/ |
| Cursor | AGENTS.md, .cursor/rules/rosetta.mdc | .cursor/skills/rosetta/ |
| Gemini CLI | GEMINI.md → AGENTS.md | 공통 지침 연결 |
| GitHub Copilot | .github/copilot-instructions.md | .github/skills/rosetta/ |

도구별 지원 버전과 자동 발견 동작은 다릅니다. Skill 호출이 지원되는 환경에서는 `/rosetta start`로 시작합니다. 자동 발견이 되지 않는 환경에서는 에이전트에게 `.agents/skills/rosetta/SKILL.md`를 읽고 `start` 절차를 수행하도록 요청하세요.

## 🔄 작동 방식

Requirement → Specifications → Review/Approval → Route → Context → Implement → Verify → Record

| 단계 | 역할 |
|---|---|
| 📝 **Requirement** | 사용자가 전달한 원본 요구사항 |
| 🧠 **Specifications** | 요구사항·행위·데이터·인터페이스·기술·품질·검증 명세 |
| 🧭 **Route** | DAG에서 선행 명세와 변경 영향 범위 선택 |
| 📦 **Context** | 승인된 명세와 선행 명세의 결정론적 구성 |
| 🛠️ **Implement** | 구성된 컨텍스트를 바탕으로 코드 구현 |
| 🧪 **Verify** | 구조·참조 확인 및 의도와 동작 비교 |
| 📚 **Record** | 승인·실행·검증 이력 |

scan은 별도의 개발 단계가 아닙니다. Design, Route, Context, Verify가 공통으로 활용하는 코드 분석 기능입니다.

### Domain Flow와 Development Rail

- **Domain Flow**: 제품이나 업무 시스템이 어떻게 동작해야 하는가
- **Development Rail**: 그 동작을 구현하기 위해 개발 작업을 어떤 순서로 수행하는가

두 흐름은 서로 다른 문제를 다룹니다.

## 🗂️ 설치 후 대상 프로젝트 구조

    project/
    ├── AGENTS.md
    ├── .agents/skills/rosetta/
    │   ├── SKILL.md
    │   └── references/             # start, verify
    ├── [tool-specific adapters]    # only selected agent profiles
    └── .harness/
        ├── agent-install.json
        ├── governance/
        │   ├── principles.md
        │   ├── collaboration.md
        │   └── workflow.md
        ├── specifications/
        │   ├── requirements/
        │   ├── behavior/
        │   ├── data/
        │   ├── interface/
        │   ├── technical/
        │   ├── quality/
        │   └── verification/
        ├── generated/
        ├── graph/
        │   └── graph.json          # generated from frontmatter
        └── work/
            └── <work-id>/
                ├── task.json
                ├── requirements.md
                ├── design_spec.json # transitional approval snapshot
                ├── impact_brief.json
                ├── context_manifest.json
                └── ledger.jsonl

## 📁 agent-rosetta 저장소 구조

저장소 자체는 Python CLI 패키지이며, 위 구조는 `rosetta init` 실행 후 대상 프로젝트에 생성되는 구조입니다.

    agent-rosetta/
    ├── src/agent_rosetta/
    │   ├── cli.py              # CLI 진입점과 명령 라우팅
    │   ├── core.py             # 설계·영향·컨텍스트 검증과 기록
    │   ├── tasks.py            # 태스크 상태와 다음 행동 관리
    │   ├── scanner.py          # 정적 코드 분석
    │   ├── agent_setup.py      # Skill 및 에이전트 어댑터 설치·갱신
    │   ├── templates.py        # .harness 기본 문서
    │   └── init_project.py    # 대상 프로젝트 초기화
    ├── tests/                  # 단위·설치·태스크 테스트
    ├── docs/                   # 설계 및 연동 문서
    ├── README.md
    └── pyproject.toml

## 🔁 업데이트

CLI 캐시 갱신과 프로젝트 내부 파일 갱신은 별개입니다. 먼저 변경 계획을 확인하세요.

    uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root . --dry-run
    uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root .

설치 시 기록한 해시와 현재 파일이 일치하는 경우에만 자동 갱신합니다. 사용자가 수정한 파일이나 관리 블록은 CONFLICT로 표시하고 보존합니다. 전체 명령과 버전 고정 방법은 docs/agent-integration.md를 참고하세요.

## 🧰 v0.4 프로토타입 범위

| 기능 | 역할 |
|---|---|
| rosetta init | .harness/와 에이전트 지침/Skill 설치 |
| rosetta update | 설치 해시를 기반으로 안전한 관리 파일 갱신 |
| rosetta scan (내부) | Python AST 기반 정적 정보 추출 |\n| rosetta spec validate/graph/impact (내부) | 명세 메타데이터·참조·DAG 검증, 그래프 생성, 하위 영향 명세 조회 |
| rosetta design validate/approve (내부) | 설계 구조 검증 및 명시적 승인 |
| rosetta impact validate (내부) | 영향 분석 참조 검증 |
| rosetta context (내부) | 승인된 명세와 선행 명세 기반 컨텍스트 구성 |\n| rosetta status / tasks / next | 현재 상태, 활성 태스크, 다음 진행 조회 |\n| rosetta task create/update | 태스크 상태·우선순위·다음 행동·차단 사유 관리 |

## ⚠️ 검증의 한계

- 구조 검증 통과가 요구사항의 의미적 정확성을 보장하지 않습니다.
- 승인 Hash는 디지털 서명이 아닙니다.
- AST 분석은 런타임 동작 전체를 보여주지 않습니다.
- 결정론적 직렬화가 KV Cache 적중을 보장하지 않습니다.
- 토크나이저가 없으면 토큰 수는 UTF-8 바이트 기반 근사치입니다.
- 설치된 Skill과 지침은 실행 엔진이 아닙니다. 실제 준수 여부는 에이전트와 실행 환경에 달려 있습니다.

## 🧪 개발 및 테스트

    git clone https://github.com/00700lsm/agent-rosetta.git
    cd agent-rosetta
    uv sync --extra dev
    uv run pytest -q
    uv run rosetta --help

---

<div align="center">

**Built around intent. Verified against behavior.**

[Repository](https://github.com/00700lsm/agent-rosetta) · [Agent Integration](docs/agent-integration.md) · [Design](docs/v0.1-design.md) · [Specification Graph](docs/specification-graph.md) · [MIT License](LICENSE)

</div>
