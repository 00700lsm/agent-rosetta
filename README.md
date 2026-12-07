<!--
  agent-rosetta
  README: concise, intent-first, and evidence-aware.
-->

<div align="center">

# 🧭 agent-rosetta

### 사람의 의도를 코드까지 잃지 않고 전달하는 AI 코딩 하네스

자연어 요구사항을 **검토 가능한 설계 명세**로 바꾸고,
승인된 의도와 기존 시스템의 맥락을 바탕으로 구현 컨텍스트를 구성합니다.

<br/>

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-0.1.0-blue)](https://github.com/00700lsm/agent-rosetta)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-prototype-orange)](docs/v0.1-design.md)

<br/>

[시작하기](#-시작하기) · [작동 방식](#-작동-방식) · [프로젝트 구조](#-프로젝트-구조) · [설계 원칙](#-설계-원칙)

</div>

---

## 💡 왜 필요한가

AI가 코드를 작성하는 능력과 **사용자가 원한 동작을 정확히 구현하는 능력**은 다릅니다.

테스트가 통과해도 업무 흐름의 일부가 빠질 수 있고, 요청하지 않은 동작까지 바뀔 수 있습니다. 문제는 코드 생성 자체보다 요구사항이 구현으로 옮겨지는 과정에서 의미가 달라지는 데 있습니다.

agent-rosetta는 이 간극을 줄이기 위해 다음 과정을 둡니다.

1. 사용자의 자연어 요구사항을 해석합니다.
2. 업무 흐름과 예외 조건을 설계 명세로 정리합니다.
3. 모호하거나 결정되지 않은 내용은 질문으로 남깁니다.
4. 사용자가 설계를 승인한 뒤 구현 컨텍스트를 구성합니다.
5. 구현 결과가 승인된 의도와 맞는지 검증할 근거를 남깁니다.

> **핵심 목표:** 코드를 많이 생성하는 것이 아니라, 처음 의도와 최종 동작 사이의 의미 손실을 줄이는 것.

## ✨ 설계 원칙

| 원칙 | 적용 방식 |
|---|---|
| 🎯 **의도 보존** | 요구사항의 목적과 업무 흐름을 유지하고, 임의로 의미를 바꾸지 않습니다. |
| 🔎 **근거 우선** | 확인되지 않은 시스템 구조나 기술 제약을 사실처럼 가정하지 않습니다. |
| 🧩 **맥락 분리와 연결** | 업무 도메인과 기술 명세를 분리하고 필요한 참조로 연결합니다. |
| 🙋 **명시적 승인** | AI가 만든 설계 초안과 사용자가 승인한 설계를 구분합니다. |
| 🛡️ **과도한 확신 금지** | 구조 검증을 의미적 정확성이나 형식적 증명으로 포장하지 않습니다. |

## 🔄 작동 방식

`Requirement → Design → Route → Context → Implement → Verify → Record`

| 단계 | 역할 |
|---|---|
| 📝 **Requirement** | 원본 요구사항과 사용자 의도를 보존합니다. |
| 🧠 **Design** | BDD 시나리오와 설계 명세로 번역하고 미결 사항을 드러냅니다. |
| 🧭 **Route** | 변경 범위와 관련 도메인·기술 명세를 선택합니다. |
| 📦 **Context** | 승인된 설계와 선택된 자료를 결정론적으로 묶습니다. |
| 🛠️ **Implement** | 구성된 컨텍스트를 바탕으로 실제 코드를 구현합니다. |
| 🧪 **Verify** | 구조와 참조를 확인하고 구현이 의도에 부합하는지 검토합니다. |
| 📚 **Record** | 승인·실행·검증 이력을 기록합니다. |

`scan`은 별도의 개발 단계가 아닙니다. Design, Route, Context, Verify가 공통으로 활용하는 코드 분석 기능입니다.

### 무엇을 구분하나?

- **Domain Flow**: 제품이나 업무 시스템이 어떻게 동작해야 하는가
- **Development Rail**: 그 동작을 구현하기 위해 개발 작업을 어떤 순서로 수행하는가

두 흐름은 서로 다른 문제를 다룹니다. 하나로 섞지 않습니다.

## 🚀 시작하기

### 요구 사항

- Python 3.10 이상
- [uv](https://docs.astral.sh/uv/)

별도 서버나 AI API 키는 필요하지 않습니다. 현재 v0.1은 CLI 기반의 명세·분석·컨텍스트 구성 도구입니다.

### 설치 없이 실행

`uvx`로 저장소의 CLI를 바로 실행할 수 있습니다.

```bash
# 프로젝트에 .harness/ 기본 구조 생성
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here

# Python 코드 정적 분석
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta scan
```

### 작업 명세 검증 및 컨텍스트 구성

먼저 `.harness/03_work/<work_id>/`에 작업별 `requirements.md`, `design_spec.json`, `impact_brief.json`을 준비합니다.

```bash
# 설계 명세의 구조 검증
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design validate --work-id work-001

# 검토한 설계 승인
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design approve --work-id work-001 --by "your-id"

# 영향 범위와 참조 검증
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta impact validate --work-id work-001

# 승인된 설계를 바탕으로 컨텍스트 구성
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta context --work-id work-001
```

특정 브랜치나 릴리스 태그를 실행하려면 `--from` 뒤에 `@<ref>`를 붙입니다. 재현성이 중요하다면 태그 또는 커밋 SHA를 고정하세요.

## 🗂️ 프로젝트 구조

프로젝트 루트에 생성되는 `.harness/`는 정적 기준, 기술 명세, 도메인 지식, 분석 결과, 작업별 산출물을 분리합니다.

```text
.harness/
├── 00_static/       # rail.md, invariants.md
├── 01_specs/        # stack.md, db.md, backend.md, frontend.md ...
├── 01_domains/      # 업무 flow.md, contracts.yaml, relations/
├── 02_generated/    # symbols.json, deps.json, interfaces.json
└── 03_work/         # 작업별 요구사항·설계·영향·컨텍스트·이력
```

### 작업별 산출물

| 파일 | 목적 |
|---|---|
| `requirements.md` | 사용자가 전달한 원본 요구사항 |
| `design_spec.json` | BDD 기반 설계 초안과 승인 정보 |
| `impact_brief.json` | 변경 대상, 관련 명세·도메인, 검증 범위 |
| `context_manifest.json` | 컨텍스트에 포함된 파일과 Hash·토큰 정보 |
| `ledger.jsonl` | 실행·승인·검증 이벤트 기록 |

기술 명세(`01_specs`)와 업무 도메인(`01_domains`)은 별도 축으로 관리합니다. `contracts.yaml`의 `spec_refs`를 통해 필요한 기술 명세를 연결할 수 있습니다.

## 🧰 v0.1 기능 범위

| 기능 | 현재 역할 |
|---|---|
| `rosetta init` | 하네스 기본 디렉터리와 템플릿 생성 |
| `rosetta scan` | Python AST 기반 정적 정보 추출 |
| `rosetta design validate` | 설계 명세의 구조·참조 검증 |
| `rosetta design approve` | 설계 본문 Revision에 연결된 승인 기록 |
| `rosetta impact validate` | 영향 분석 자료의 참조 유효성 검증 |
| `rosetta context` | 승인된 설계 기반 컨텍스트 직렬화 및 Manifest 생성 |

### 현재 범위에서 하지 않는 일

- AI 모델을 직접 호출하거나 코드를 자동 수정하지 않습니다.
- Python 이외의 언어를 분석하지 않습니다.
- React, DB 스키마, 디자인 토큰을 분석하지 않습니다.
- 도메인 문서를 자동으로 동기화하지 않습니다.
- 컨텍스트를 토큰 예산에 맞춰 자동으로 잘라내지 않습니다.
- 요구사항과 구현의 의미적 일치를 완전히 자동 판정하지 않습니다.

## ⚠️ 검증의 한계

검증 결과를 해석할 때 다음 경계를 지킵니다.

- **구조 검증 통과 ≠ 요구사항의 의미적 정확성 보장**  
  명세가 사용자 의도와 일치하는지는 사람이 검토하고 승인해야 합니다.
- **승인 Hash ≠ 디지털 서명**  
  승인 이후 설계 본문이 바뀌었는지 감지하기 위한 무결성 확인 수단입니다.
- **AST 분석 결과 ≠ 런타임 동작 전체**  
  동적 호출이나 런타임 DI처럼 정적으로 확인할 수 없는 정보는 추측하지 않습니다.
- **결정론적 직렬화 ≠ KV Cache 적중 보장**  
  동일한 입력을 같은 순서로 구성한다는 의미이지, 모델 내부 캐시 동작을 보장하지 않습니다.
- **토큰 근사치 ≠ 실제 토큰 수**  
  토크나이저가 없으면 UTF-8 바이트 기반 근사치를 기록합니다.

## 🧪 개발 및 테스트

```bash
git clone https://github.com/00700lsm/agent-rosetta.git
cd agent-rosetta

uv sync --extra dev
uv run pytest -q
uv run rosetta --help
```

## 🛣️ 다음 방향

v0.1은 설계 명세와 컨텍스트 구성의 구조적 기반을 확인하는 프로토타입입니다. 이후 확장은 실제 사용 과정에서 드러나는 누락과 오류를 기준으로 결정합니다.

우선 확인할 것은 세 가지입니다.

1. 자연어 요구사항을 중간 명세로 옮길 때 업무 흐름 누락이 줄어드는가?
2. 기존 시스템 분석이 영향 범위 판단에 도움이 되는가?
3. 필요한 컨텍스트만 제공했을 때 불필요한 수정과 의미 왜곡이 줄어드는가?

이 가설은 비교 실험으로 확인해야 합니다. 아직 성능 개선이 입증된 것은 아닙니다.

---

<div align="center">

**Built around intent. Verified against behavior.**

[Repository](https://github.com/00700lsm/agent-rosetta) · [Design](docs/v0.1-design.md) · [MIT License](LICENSE)

</div>
