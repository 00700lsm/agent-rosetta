# agent-rosetta

Cursor나 Codex에서 사용자 요청을 받아 코드를 수정할 때 쓰는 **바이브 코딩 하네스**다. 자연어 요청을 작업 범위와 완료 조건으로 정리하고, 실제 변경본을 확인한 뒤 결과를 남긴다.

## 사용법

Python 3.10 이상과 Git이 필요하다. CLI는 한 번 설치하고, 적용할 저장소마다 `rosetta init`을 실행한다.

```bash
python3 -m pip install 'git+https://github.com/00700lsm/agent-rosetta.git'
cd /path/to/your-repo
rosetta init
```

새로 만든 디렉터리라면 `git init`을 먼저 실행한다. 다른 위치에 있는 저장소는 `rosetta init /path/to/your-repo`로 지정할 수 있다.

| 설치 파일 | 역할 |
|---|---|
| `AGENTS.md` | Rosetta 작업 규칙. 기존 문서가 있으면 규칙을 한 번만 덧붙인다. |
| `.rosetta/task-template.md` | 완료 조건과 작업·검증 결과 기록 양식. |
| `.rosetta/verify.json` | 대상 프로젝트의 완료 조건과 검사 명령을 연결하는 계획. |

기존 검증 계획과 작업 템플릿은 그대로 사용한다. 처음 생성된 검증 계획의 `requirements`와 `checks`는 비어 있다. 프로젝트에서 실제로 실행하는 검사 명령을 연결한 뒤 검증할 변경과 함께 커밋한다. Cursor나 Codex에서 대상 프로젝트를 열고 평소처럼 작업을 요청하면 된다.

| 단계 | 작업 |
|---|---|
| **Route** | 수정 범위와 완료 조건을 정하고 확인 방법을 연결한다. |
| **Implement** | 기존 프로젝트 구조에 맞춰 코드를 수정한다. |
| **Verify** | 검증 계획에 지정한 필수 검사를 선택된 커밋에서 실행한다. |
| **Record** | CLI가 자동 검사 결과와 판정을 저장한다. 작업 기록에 남은 수동 확인을 적는다. |

## 로컬 검증

대상 저장소에서 실행한다.

```bash
rosetta verify
rosetta verify --ref <commit-sha> --plan .rosetta/verify.json
```

이 저장소에서는 설치 없이 `python3 -m agent_rosetta init <path>`와 `python3 -m agent_rosetta verify`를 실행할 수 있다. [Rosetta 자체 검증 계획](.rosetta/verify.json)은 작성 예제로 볼 수 있다.

검증 계획의 `requirements`에 완료 조건별 필수 검사 ID를 연결한다. `checks`에는 각 검사의 명령과 인자를 배열로 적는다. 명령은 프로젝트 루트에서 실행되므로 신뢰하는 커밋의 검증 계획을 사용한다.

기본 검증 대상은 `HEAD`다. CLI는 지정한 커밋과 그 안의 계획을 임시 Git 작업 트리에서 검증한다. 원래 작업 트리의 미커밋 파일과 로컬 전용 설정은 복사하지 않는다. 검사 전후에 체크아웃을 확인하므로 테스트가 소스 파일을 수정하면 실패로 기록한다. 빌드 캐시 같은 Git 무시 파일은 생성할 수 있다.

결과는 Git 공용 디렉터리 아래 `rosetta/runs/<attempt-id>/`에 보관한다. CLI가 출력한 `attempt.json`에는 커밋 SHA, 검증 계획 해시, 실행 명령, 검사 판정과 로그 파일명이 들어 있다. 종료 코드 0은 `DONE`, 1은 `FAILED`, 2는 검증을 시작하거나 기록할 수 없는 오류다.

CI에서 쓰려면 검증할 커밋을 체크아웃한 뒤 같은 명령을 실행한다. 머지 차단은 저장소에서 해당 CI 검사를 필수로 지정해야 적용된다.
