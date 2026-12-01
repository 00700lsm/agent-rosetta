# agent-rosetta

코딩 에이전트가 제출한 변경본을 검증하고, 검사 결과로 작업 완료를 판정하는 하네스다.

`Route → Implement → Verify → Record`

- **Route**에서 작업 범위와 완료 조건을 정의하고 각 조건에 필요한 검사를 연결한다.
- **Implement**에서 구현 콜백이 변경본을 제출한다.
- **Verify**에서 검사 콜백들이 같은 변경본을 검사한다.
- **Record**에서 실행기가 결과를 확인한다. 시도 ID, 변경본 ID, 검증 계획 버전이 일치하고 필수 검사가 모두 통과하면 `DONE`을 기록한다. 다시 실행하면 새 시도 ID를 발급한다.

## 실행

Python 3.10 이상이 필요하다. 프로젝트 루트에서 실행한다.

```bash
python3 -m agent_rosetta
python3 -m agent_rosetta --fail
python3 -m unittest discover -s tests -v
```

예제는 실행 결과를 JSON으로 출력한다. 성공 시 종료 코드는 0, 검증 실패 시 1이다.

## 초기 구현 범위

`agent_rosetta/harness.py`에 단일 작업 실행기, 상태 전이, 검증 증거를 둔다. 구현과 검사는 파이썬 콜백으로 연결한다. 시연에는 불변 바이트 스냅샷을 사용하고 SHA-256으로 변경본을 식별한다. 시도 이력은 실행 중 메모리에 기록하며 예제에서 JSON으로 확인할 수 있다.

실제 모델·저장소 연결, 실행 이력 영속화, 작업 DAG와 Agent Loop는 후속 설계 범위다.
