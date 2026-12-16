# OntoBot (가칭) — 온톨로지 기반 챗봇 서비스

| 문서 | 위치 |
| --- | --- |
| PRD v0.6 · 검토 의견 | [docs/prd/](docs/prd/) |
| TRD v1.4.1 | [docs/trd/OntoBot_project-trd.md](docs/trd/OntoBot_project-trd.md) |
| 구현 계획 — MVP(Phase 0~8) · v1(Phase 9~19) · 도입 지원(Phase 20~) | [docs/plan/](docs/plan/) |
| 결정 기록 | [docs/adr/](docs/adr/) |
| 설치(폐쇄망 운영) | [deploy/INSTALL.md](deploy/INSTALL.md) |
| 운영자·사용자 매뉴얼 | [docs/manual/](docs/manual/) |

현재 단계: **MVP·v1(P1) 구현 확정, 도입 지원 Phase 20~22 완료**(진행의 정본은 [CLAUDE.md](CLAUDE.md) 머리말과 각 계획
문서). 실제 폐쇄망 장비 설치는 아직 검증하지 않았다. 플래너 측정은 [ADR-0004](docs/adr/0004-planner-structured-output.md).

## 개발 환경

처음부터 끝까지의 순서(준비물 → 저장소 → 시드·계정 → 실행 → 테스트·평가)는
[docs/dev/local-run-and-test.md](docs/dev/local-run-and-test.md) 에 있다.

- Python 3.12 — 가상환경은 **uv**가 만든다(`backend/.venv`). 전체 고정은 `backend/uv.lock`.
- Node 22 — 프론트 의존성은 `frontend/package-lock.json`에 고정.
- 개발 DB — 개발 PC의 PostgreSQL(`ontobot_db` / 계정 `ontobot`)·Neo4j(7687)를 쓰거나 `task.py dev-up`(compose.dev).
  절차는 [deploy/windows/README.md](deploy/windows/README.md).
- 운영은 **WSL2 + Docker** 컨테이너, 배포는 배포 콘솔 화면([ADR-0013](docs/adr/0013-docker-on-wsl2.md)·[ADR-0014](docs/adr/0014-deploy-console.md)). 통합 테스트·평가는 Docker(Desktop) 의 테스트 컨테이너를 쓴다(`task.py test-int`).

```bash
cp deploy/env.example .env           # 비밀번호를 채운다. .env 는 커밋하지 않는다
cd backend && uv sync                # backend/.venv 생성
cd ../frontend && npm ci
```

## 처음 한 번

```bash
uv run --project backend python scripts/task.py migrate        # DB 마이그레이션(.env 의 DB)
cd backend
uv run python -m ontobot.security.cli create-user --username alice --display-name 앨리스 --role modeler --role user
uv run python -m ontobot.security.cli grant-type --group user --type Facility   # 데이터 권한은 데이터 그룹이 준다
```

비밀번호는 대화형으로 입력한다(인자로 받지 않는다).

샘플 데이터와 스파이크(로컬 Ollama 필요, 모델은 [config/llm.yaml](config/llm.yaml)):

```bash
uv run --project backend python scripts/seed_domain_pack.py --pack sample
uv run --project backend python scripts/spike_plan.py --models gemma4:e4b
```

샘플 온톨로지는
[domain-packs/sample/ontology.yaml](domain-packs/sample/ontology.yaml) — 화면의 '임포트'로 넣고 게시한다.

## 자주 쓰는 작업

명령의 정본은 [scripts/task.py](scripts/task.py)다(Windows에는 make가 없으므로 직접 부른다).

```bash
uv run --project backend python scripts/task.py lint        # ruff·format·mypy·import-linter(+deployer)·eslint·tsc
uv run --project backend python scripts/task.py test-unit
uv run --project backend python scripts/task.py test-int    # compose.test 의 PG·Neo4j 컨테이너(없으면 띄운다)
uv run --project backend python scripts/task.py eval-replay # 녹화 응답으로 평가 게이트(CI 와 같다)
uv run --project backend python scripts/task.py dev-api     # http://localhost:8000/healthz
uv run --project backend python scripts/task.py dev-web     # http://localhost:5173
uv run --project backend python scripts/task.py worker      # 동기화·그래프 투영·주기 작업(따로 띄운다)
uv run --project backend python scripts/graph_rebuild.py    # Neo4j 재구축 + 대사(--check 는 대사만)
uv run --project backend python scripts/task.py openapi     # API 가 바뀌면 프론트 타입 재생성(계약 테스트가 확인)
```

같은 작업을 화면으로 하려면 **개발 콘솔**([ADR-0015](docs/adr/0015-dev-console.md))을 띄운다 — 검사·테스트, 평가·카세트,
번들 만들기·서명·반출, 개발 서버 켜기/끄기, git 커밋·브랜치·푸시, GitHub PR·CI(`gh` 필요)를 버튼으로 하고
대시보드에서 "배포할 수 있는 상태인가"(dirty·OpenAPI·카세트 경고)를 본다. 이 PC 의 127.0.0.1 에서만 열린다.

```bash
uv run --project backend python scripts/task.py devconsole  # 화면 빌드 후 http://127.0.0.1:8200
```

## 의존 규칙 (TRD 16.3)

`import-linter`(패키지 단위)와 `backend/tests/unit/test_dependency_rules.py`(파일 단위)가 함께 막는다.
어떤 모듈도 `api`를 import하지 않고, `grounding`은 LLM·DB를 모르며, Neo4j 드라이버는 `graph/client.py`,
LLM SDK는 `llm/adapters/`, object 테이블 읽기는 `objects/reader.py`, 권한 판정은 `security/rbac.py`에서만 한다.
