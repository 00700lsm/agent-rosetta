<!--
  agent-rosetta (v1.0.0 — Rosetta Disputatio)
  README: concise, philosopher-judge 2-layer architecture.
-->

<div align="center">

# 🧭 agent-rosetta

### 판단(철학·법학)과 구현(OS·결정론)을 분리한 2-Layer AI 코딩 하네스

코드명 **Rosetta Disputatio** — 무거운 사전 명세 문서를 걷어내고,<br/>
**전제 해체 · 5줄 판결문 · `mprotect` 심볼 잠금 · 블라인드 역-BDD · 악마의 대변인 · 영미법 판례집**으로<br/>
자연어 의도와 실행 코드 사이의 의미 손실과 궤변을 막습니다.

<br/>

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-1.0.0-blue)](https://github.com/00700lsm/agent-rosetta)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Architecture](https://img.shields.io/badge/architecture-2--Layer%20Disputatio-purple)](docs/v1.0-disputatio-design.md)

<br/>

[시작하기](#-시작하기) · [2-Layer 아키텍처](#-2-layer-아키텍처) · [에이전트 연동](#-에이전트-연동) · [CLI 명령어](#-v10-cli-명령어) · [프로젝트 구조](#-설치-후-대상-프로젝트-구조)

</div>

---

## 💡 왜 v1.0에서 구조를 전면 개편했는가

기존 하네스처럼 방대한 사전 스펙 문서(대륙법식 법전)를 미리 쌓아 올려도, LLM의 핵심 실패 원인은 문법 실수가 아니라 **숨겨진 전제를 임의로 가정하고, 그럴듯한 Mock 테스트로 스스로를 변호하는 궤변**에 있습니다.

`agent-rosetta v1.0`은 개발자의 역할을 코드 타이핑이나 문서 편찬이 아니라 **전제를 묻고, 인과를 묶고, 논증의 오류를 판결하는 철학자·판사(Philosopher-Judge)**로 재정의합니다.

- **초기 스펙 문서 0장**: 프로젝트 시작 시 `.rosetta/precedents.md`는 완전히 비어 있는 0줄 파일입니다.
- **실패 메커니즘 분리**: 의미 판단(Layer 1)과 결정론적 코드 경계·추적(Layer 2)을 물리적으로 분리합니다.
- **최종 판결은 항상 인간**: AI가 자동으로 승인하거나 병합하지 않습니다.

## ⚖️ 2-Layer 아키텍처

```text
┌─────────────────────────────────────────────────────────────────────────┐
│  Layer 1. 판단 레이어 (Judgment · 철학 / 수사학 / 영미법 / 인간 판사)      │
│  [1. 생략삼단논법 해체] ─▶ [2. 행위-기능 인과 사슬] ─▶ [5. 영미법 판례집]   │
│  [4. 블라인드 역-BDD]  ◀─ [3. 악마의 대변인 (7대 논증 오류 기소장)]          │
└───────────────────┬─────────────────────────────────▲───────────────────┘
                    │ [하향: 5줄 verdict.yaml]         │ [상향: evidence.json]
                    │ · 확정 전제 / 인과 사슬           │ · 최소 git diff
                    │ · W/R 권한표 / Keep 불변식       │ · 정적/동적 호출 Trace
                    ▼                                 │ · 테스트 통과 기록
┌─────────────────────────────────────────────────────────────────────────┐
│  Layer 2. 구현 레이어 (Implementation · OS / 컴파일러 / 결정론 기계)       │
│  [A. OS mprotect (lock/check)] · [B. 아퀴나스 반론 선행]                  │
│  [C. sys.settrace & 하드 게이트] · [D. 수치형 실패 농도 (heat.json)]       │
└─────────────────────────────────────────────────────────────────────────┘
```

| 구분 | Layer 1. 판단 레이어 (Judgment) | Layer 2. 구현 레이어 (Implementation) |
|---|---|---|
| 🎯 **다루는 문제** | 모호한 의도, 숨겨진 전제, 업무 행위 인과, 궤변 적발 | 결정론적 코드, 심볼 `W/R` 경계, AST·실행 트레이스, 테스트 |
| 🧩 **핵심 장치** | 생략삼단논법 해체, 5줄 판결문, 블라인드 역-BDD, 7대 논증 오류 기소장, 영미법 판례집 | OS `mprotect`(`lock`/`check`), 아퀴나스 반론 선행, `sys.settrace`, `heat.json` |
| 🙋 **인간 개입** | 전제 확정, 5초 역-BDD 대조, 최종 판결 및 판례 등재 | 줄 단위 코드 리뷰 최소화 (`SEGFAULT` 경계 확장 승인만 개입) |

## 🚀 시작하기

프로젝트 세팅 방식은 기존과 동일합니다.

### 요구 사항

- Python 3.10 이상
- [uv](https://docs.astral.sh/uv/)

### 프로젝트에 설치

대상 프로젝트 루트에서 실행합니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here
```

기본으로 `.rosetta/`(빈 `precedents.md`, `heat.json`), 공통 지침(`AGENTS.md`), 지원하는 에이전트 어댑터, 그리고 프로젝트 전용 격리 CLI(`.rosetta/.venv/bin/rosetta`)를 함께 설치합니다. 특정 도구만 골라 설치하려면 `--agents` 옵션을 줍니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --agents claude,cursor,codex
```

`.rosetta/.gitignore`가 `.venv/`를 자동 제외하므로 대상 프로젝트의 루트 `.gitignore`나 의존성에는 영향을 주지 않습니다. (로컬 CLI 생성을 건너뛰려면 `--no-local-cli` 옵션을 줍니다.)

### 작업 시작

설치를 마쳤다면 코딩 에이전트에서 아래 명령으로 2-Layer 루프를 시작합니다.

```text
/rosetta start
```

1. **전제 해체 & 5줄 판결문**: 코드를 쓰기 전에 숨겨진 대전제 3개와 선택지를 고백하고, 인간 판사 확정 후 `verdict.yaml`을 작성합니다.
2. **`mprotect` 잠금 & 아퀴나스 반론 선행**: `rosetta lock`으로 `perm: W` 심볼만 열고, 코드 작성 전에 반례 3개와 보상 조건을 먼저 출력합니다.
3. **경계 검증 & 트레이스**: `rosetta check`(`PROT_READ` 침범 시 `SEGFAULT` 즉시 차단)와 `rosetta trace`로 `evidence.json`을 뽑습니다.
4. **블라인드 역-BDD & 악마의 대변인**: 원문 프롬프트를 가린 `rosetta bundle-blind`로 역-BDD를 뽑고, 7대 논증 오류와 `.rosetta/precedents.md` 판례 위반 여부를 기소합니다.
5. **인간 판결 & 판례 기록**: 유죄 판결이나 영구 원칙이 확정되면 `rosetta precedent add`로 3줄 판례를 남깁니다.

개별 단계를 직접 호출할 수도 있습니다.

- `/rosetta blind` — 원문 격리 상태의 블라인드 역-BDD만 실행
- `/rosetta prosecute` — 악마의 대변인(7대 논증 오류 + 판례 대조) 감사 실행
- `/rosetta precedent` — 확정 판결을 `.rosetta/precedents.md`에 3줄 판례로 기록
- `/rosetta status` — 활성 세션, `mprotect` 잠금, Heat 경고, 판례 수 조회

## 🤖 에이전트 연동

공통 규칙은 `AGENTS.md`에, 2-Layer 절차는 Agent Skill(`SKILL.md` + `references/`)에 둡니다. 각 도구 전용 파일은 이 공통 규칙을 연결하는 얇은 어댑터입니다.

| 에이전트 | 프로젝트 지침 | Skill |
|---|---|---|
| Codex CLI / OpenCode | `AGENTS.md` | `.agents/skills/rosetta/` |
| Claude Code | `CLAUDE.md` → `AGENTS.md` | `.claude/skills/rosetta/` |
| Cursor | `AGENTS.md`, `.cursor/rules/rosetta.mdc` | `.cursor/skills/rosetta/` |
| Gemini CLI | `GEMINI.md` → `AGENTS.md` | 공통 지침 연결 |
| GitHub Copilot | `.github/copilot-instructions.md` | `.github/skills/rosetta/` |

도구마다 Skill을 자동으로 인식하는 방식과 지원 버전이 다릅니다. `/rosetta start`가 바로 동작하지 않는 환경이라면 에이전트에게 `.agents/skills/rosetta/SKILL.md`를 읽고 `start` 절차를 따르라고 지시하면 됩니다.

## 🧰 v1.0 CLI 명령어

| 명령어 | 소속 레이어 | 역할 |
|---|---|---|
| `rosetta init [--here]` | 공통 | `.rosetta/`(빈 `precedents.md`), 에이전트 어댑터, `.rosetta/.venv` 설치 |
| `rosetta update --root .` | 공통 | 해시 기반 안전 파일 갱신 + `.rosetta/.venv` 로컬 CLI 동기화 |
| `rosetta lock <verdict.yaml>` | Layer 2 | 판결문 검증 및 `perm: W` 심볼 잠금 활성화 (`lock.json`) |
| `rosetta check` | Layer 2 | `git diff` + Python `ast`로 `PROT_READ` 침범(`SEGFAULT`) 검사 |
| `rosetta trace <pytest_target>` | Layer 2 | `pytest` + `sys.settrace` 호출 시퀀스 수집 → `evidence.json` 생성 |
| `rosetta bundle-blind` | Layer 1 입력 | 원문 프롬프트·판결문을 완전히 제거한 블라인드 역-BDD 입력 출력 |
| `rosetta precedent add / list` | Layer 1 기억 | `.rosetta/precedents.md`에 3줄 판례 추가 및 조회 |
| `rosetta heat [show/bump/decay]` | Layer 2 신호 | 심볼별 수치형 실패 농도(`heat.json`) 조회 및 갱신 |
| `rosetta status` | 공통 | 활성 세션, 잠금 상태, 위험 심볼(HOT), 판례 수 요약 |

> CLI는 LLM API를 직접 호출하지 않고 결정론적 차단·추출·격리 번들 생성만 담당합니다.

## 🗂️ 설치 후 대상 프로젝트 구조

```text
project/
├── AGENTS.md
├── .agents/skills/rosetta/
│   ├── SKILL.md
│   └── references/
│       ├── judgment.md         # Layer 1: 생략삼단논법 해체 · 5줄 판결문
│       ├── implementation.md   # Layer 2: mprotect · 아퀴나스 반론 선행 · trace
│       ├── reverse-bdd.md      # Layer 1: 고정 짧은 블라인드 역-BDD 프롬프트
│       └── advocatus.md        # Layer 1: 7대 논증 오류 기소장 · 판례 대조
├── [tool-specific adapters]    # 선택한 에이전트 프로필만 생성
└── .rosetta/
    ├── .gitignore              # .venv/, active_session 제외
    ├── .venv/                  # 프로젝트 전용 격리 CLI (Git 미추적)
    ├── agent-install.json      # 어댑터/스킬 해시 매니페스트
    ├── precedents.md           # [Layer 1] 영미법 판례집 (초기 0줄 빈 파일)
    ├── heat.json               # [Layer 2] 심볼별 수치형 실패 농도
    └── sessions/
        └── <session_id>/
            ├── verdict.yaml    # [L1 -> L2] 5줄 판결문 (전제, 인과 사슬, W/R, Keep)
            ├── lock.json       # [Layer 2] 활성화된 W/R 심볼 잠금 스냅샷
            ├── evidence.json   # [L2 -> L1] 최소 git diff + 정적/동적 Trace + 테스트 결과
            ├── reverse_bdd.md  # [Layer 1] 블라인드 역-BDD 출력 (I')
            └── indictment.md   # [Layer 1] 악마의 대변인 기소장 (유죄 시)
```

## 📁 agent-rosetta 저장소 구조

```text
agent-rosetta/
├── src/agent_rosetta/
│   ├── cli.py              # v1.0 CLI 진입점과 명령 라우팅
│   ├── core.py             # .rosetta 경로, 세션, JSON, git 공통 유틸
│   ├── verdict.py          # 5줄 verdict.yaml 파서 및 검증 (파이프 구문 지원)
│   ├── mprotect.py         # OS mprotect 스타일 R/W 심볼 잠금 및 SEGFAULT 검사
│   ├── tracer.py           # sys.settrace + AST 정적 호출 수집 및 블라인드 번들 생성
│   ├── precedents.py       # 7대 논증 오류 기반 영미법 판례집 관리
│   ├── heat.py             # 심볼별 수치형 실패 농도(Heat + Decay)
│   ├── agent_setup.py      # Skill, 어댑터, .rosetta/.venv 설치·갱신
│   ├── templates.py        # .rosetta 초기 스캐폴드
│   └── init_project.py     # 대상 프로젝트 초기화
├── tests/                  # v1.0 단위·통합 테스트
├── docs/                   # 2-Layer 설계 명세 및 에이전트 연동 문서
├── README.md
└── pyproject.toml
```

## 🔁 업데이트

CLI 캐시 갱신과 프로젝트 안의 관리 파일 갱신은 별개입니다. 먼저 `--dry-run`으로 바뀔 내용을 확인한 뒤 적용하세요.

```bash
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root . --dry-run
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root .
```

설치 시 기록한 해시와 일치하는 관리 파일만 안전하게 갱신하며, 프로젝트 전용 로컬 CLI(`.rosetta/.venv/bin/rosetta`)도 함께 동기화합니다. 사용자가 수정한 파일이나 관리 블록은 `CONFLICT`로 표시하고 보존하며, `.rosetta/precedents.md`와 `heat.json`은 사용자 상태 파일이므로 절대 덮어쓰지 않습니다. 자세한 내용은 [docs/agent-integration.md](docs/agent-integration.md)를 참고하세요.

## ⚠️ 명시적 비목표와 한계

- **초기 법전 편찬 금지**: 프로젝트 시작 시 거대한 사전 스펙이나 온톨로지 그래프를 미리 작성하지 않습니다.
- **자동 판결 금지**: 블라인드 역-BDD나 악마의 대변인이 자동으로 코드를 승인·병합하지 않으며, 최종 판결은 항상 인간이 내립니다.
- **프롬프트 비대화 금지**: 판결문은 5~10줄, 판례는 사건당 3줄 이내를 원칙으로 합니다.
- `rosetta check`의 AST 심볼 경계 검사는 Python 파일 기준이며, 비-Python 파일은 파일 경로 단위 잠금을 적용합니다.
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

- **SemVer(`MAJOR.MINOR.PATCH`)**: 패러다임·호환성 변경 시 `MAJOR`, 기능·CLI 추가 시 `MINOR`, 버그 수정·문서 보완 시 `PATCH`를 올립니다.
- **동기화 대상**: 버전 변경 시 `pyproject.toml`, `src/agent_rosetta/__init__.py`(`__version__`), `README.md` 배지를 함께 갱신합니다(테스트에서 `pyproject.toml`과 `__version__` 일치를 검증합니다).
- **커밋 · 태그 규칙**: 커밋 메시지 맨 앞에 `[vX.Y.Z]` 접두사를 붙이고, 버전이 바뀔 때 `vX.Y.Z` Git 태그를 함께 푸시합니다.

---

<div align="center">

**Question premises. Lock boundaries. Judge with evidence.**

[Repository](https://github.com/00700lsm/agent-rosetta) · [2-Layer Design Spec](docs/v1.0-disputatio-design.md) · [Agent Integration](docs/agent-integration.md) · [MIT License](LICENSE)

</div>
