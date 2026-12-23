# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# OntoBot (가칭) — 온톨로지 기반 챗봇

게시된 온톨로지(객체 타입·속성·링크 타입) 위에서 자연어 질문을 **검증된 조회 계획**으로 바꿔 실행하고,
답변 문장마다 조회 결과와 **정확 일치로 대조한 인용**을 붙여 등급(①②③)을 매기는 서비스다.

정본 문서: [TRD](docs/trd/OntoBot_project-trd.md)(현재 v1.4.2) · [PRD](docs/prd/OntoBot_project-prd.md) ·
[구현 계획·진행 기록](docs/plan/OntoBot_project-implementation-plan.md)(MVP, Phase 0~8) ·
[v1 구현 계획](docs/plan/OntoBot_project-v1-implementation-plan.md)(Phase 9~) · [도입 지원 계획](docs/plan/OntoBot_project-adoption-implementation-plan.md)(Phase 20~) · [ADR](docs/adr/).
구현 결정이 TRD 와 달라지면 TRD 를 고치고 개정 이력(22절)에 남긴다. 현재 진행: MVP(Phase 0~8) 완료(실제 폐쇄망 장비
설치는 미검증), v1 착수 결정(TRD 17.1), Phase 9(편집 레이어·값 계보)·10(Action·메일·SMS)·11(채팅에서 Action)·
G1(스키마 그래프 편집기, [제안서](docs/plan/OntoBot_project-graph-editing-proposal.md))·12(Function)·13 일부(운영 지표·목표)·14(데이터 그룹·속성·행 권한·감사 해시 체인)·15(피드백·객체 탐색·트레이스 화면)·16a(문서 등록·색인)·16b(임베딩 측정, ADR-0016)·16c(문서 ↔ 객체 링크)·16d(문서 질문·문서 인용) 완료 — 다음은
v1(P1) 구현 확정(Phase 19, TRD v1.0 20.1 — 실제 폐쇄망 장비 설치·대상 OS 0단계 점검은 미검증). 17(게시 영향·공개 REST API)·18(워크숍 확장형)·19(게이트·부하·설치 → 업그레이드 → 롤백 왕복 — Phase 13 에서 남은 왕복도 여기서) 완료.
도입 지원은 착수 전 결정 A1~A11 확정(TRD 17.17), Phase 20(도입 작업 공간 — 양식 16종 저장·편집·인쇄)·21(양식 → 제품 보내기)·22(파일럿 판단·자산화 zip) 완료 — Phase 23(용어집 동의어 → 플래너)은 실제 도입에서 동의어 오답이 골든으로 확인될 때만. 설치 정본은
[deploy/INSTALL.md](deploy/INSTALL.md). 비개발자용 [운영자 매뉴얼](docs/manual/operator-manual.md)·
[사용자 매뉴얼](docs/manual/user-manual.md)은 화면·운영 절차를 바꾸면 함께 고친다.

## 운영 전제

- **폐쇄망 온프레미스 — Windows Server 2022+ 의 WSL2 배포판 안 Docker Engine 으로 돈다**(ADR-0013, ADR-0007 대체).
  설치본은 서명된 이미지 번들(`scripts/build_bundle.py`), 절차의 정본은 `deploy/docker/ontobotctl`, 업그레이드·롤백·
  백업은 배포 콘솔(`deployer/`, ADR-0014) 화면으로. 통합 테스트·평가·CI 도 같은 이미지의 컨테이너를 쓴다.
  실행 중 외부 네트워크를 호출하는 코드를 넣지 않는다(예외는 외부 LLM 공급자와, v1 Phase 10 부터 운영자가 설정한
  사내 메일·SMS 게이트웨이뿐 — TRD 17.1-4). 외부 서버를 부르는 화면 기능(음성 입력)은 `ONTOBOT_CLOSED_NETWORK` 면 끈다(판정은
  `ontobot.features` 하나, 화면은 `GET /config/features` 로 받아 꺼진 기능의 단추를 그리지 않는다).
- LLM 은 로컬 Ollama. 역할별 모델은 [config/llm.yaml](config/llm.yaml) 에만 적는다(코드에 모델 ID 금지).
  planner·answerer 기본값 `gemma4:e4b` 는 ADR-0004 의 측정 결과다 — 바꾸려면 다시 잰다.
- 저장소: PostgreSQL 이 **기록의 원본**, Neo4j Community 는 링크 **투영**(언제든 PostgreSQL 에서 재구축).
- 개발 PC: Docker Desktop(WSL2). 통합 테스트·평가는 `deploy/docker/compose.test.yaml`(PG 55432·Neo4j 57687,
  고정 테스트 값)을 `task.py` 가 띄운다. 개발 DB 는 네이티브 PostgreSQL 18(`ontobot_db`)·Neo4j 7687 을 계속 쓰거나
  `task.py dev-up`(compose.dev). 상세는 [deploy/windows/README.md](deploy/windows/README.md). 비밀값은 루트 `.env` 에만.

## 명령

명령의 정본은 [scripts/task.py](scripts/task.py) 다(Windows 에 make 가 없다. `Makefile` 은 이것을 부르기만 한다).
가상환경은 uv 가 `backend/.venv` 에 만든다.

```bash
uv run --project backend python scripts/task.py lint          # ruff·format·mypy·import-linter(+deployer)·eslint·tsc
uv run --project backend python scripts/task.py test-unit
uv run --project backend python scripts/task.py test-int      # compose.test 의 PG·Neo4j 컨테이너(없으면 띄운다)
uv run --project backend python scripts/task.py test-down     # 테스트 컨테이너 지우기
uv run --project backend python scripts/task.py test-contract # OpenAPI 스냅샷
uv run --project backend python scripts/task.py migrate       # alembic upgrade head (.env 의 DB)
uv run --project backend python scripts/task.py openapi       # API 를 바꾸면 반드시 — 프론트 타입 재생성
uv run --project backend python scripts/task.py dev-api       # :8000
uv run --project backend python scripts/task.py dev-web       # :5173 (/api 를 :8000 으로 프록시)
uv run --project backend python scripts/task.py worker        # 동기화·그래프 투영·주기 작업·평가 실행
uv run --project backend python scripts/task.py devconsole    # 개발 콘솔 http://127.0.0.1:8200 (ADR-0015)
# 평가(TRD 13절) — compose.test 의 평가 전용 DB(ontobot_eval)·테스트 Neo4j 를 task.py 가 가리킨다:
uv run --project backend python scripts/task.py eval-prepare  # 마이그레이션·샘플 팩 시드(FK 링크)·그래프 재구축
uv run --project backend python scripts/task.py eval          # 실제 모델 게이트
uv run --project backend python scripts/task.py eval-record   # 실제 모델 게이트 + 카세트 녹화(커밋한다)
uv run --project backend python scripts/task.py eval-replay   # 녹화 응답 회귀(CI 와 같다)
# 운영 패키징(ADR-0013·0014) — 이미지·서명 번들. PYTHONUTF8=1
uv run --project backend python scripts/task.py image                   # ontobot-app:dev·ontobot-deployer:dev
uv run --project backend python scripts/bundle_sign.py keygen --out <경로>   # 서명 키(한 번)
uv run --project backend python scripts/build_bundle.py --signing-key <키>   # 전체(최초 설치) — --app-only --zip 은 업그레이드용
# 부하 측정(API 가 떠 있어야 한다, 비밀번호는 환경변수 ONTOBOT_LOAD_PASSWORD — .env 에 개발 DB loadtest 계정):
uv run --project backend python scripts/load_test.py --username loadtest --users 1,4,8,16 --rounds 8
```

평가 환경은 `task.py` 의 `EVAL_ENV`(compose.test 의 `ontobot_eval` + 테스트 Neo4j)다. 개발 DB 로 돌리면 시드가
개발 데이터를 덮고, 카세트 키(데이터 블록 포함)가 CI 와 달라진다.

테스트 하나만(backend 에서):

```bash
cd backend && uv run pytest tests/unit/test_grounding.py::test_grade_one_when_every_fact_is_cited -q
cd backend && uv run pytest tests/integration/test_sync_graph.py -q -m integration
```

그 밖: `scripts/seed_domain_pack.py --pack sample`(샘플 온톨로지 게시 + 시드 객체),
`scripts/spike_plan.py --models <모델…>`(골든 문항으로 모델 측정, 결과는 `docs/adr/data/`),
`scripts/spike_workshop.py --models <모델…>`(인터뷰 대본 `domain-packs/sample/interview.yaml` 으로 면담자·추출기 측정),
`scripts/graph_rebuild.py [--check]`(Neo4j 재구축/대사), 사용자 생성
`cd backend && uv run python -m ontobot.security.cli create-user --username … --display-name … --role modeler`.

- 통합 테스트는 세션 시작 때 `test_db_name`(이름에 `test` 필수) 의 public 스키마를 지우고 마이그레이션을 다시 건다.
  `audit_log` 가 추가 전용(트리거)이라 테스트 사이에 데이터를 지우지 않는다 — 각 테스트가 uuid 로 고유 데이터를 만든다.
- 테스트 Neo4j(compose.test 의 `neo4j` 컨테이너, 57687)가 없으면 그래프 테스트만 건너뛴다.
- `alembic.ini` 는 **ASCII 만**(configparser 가 cp949 로 읽는다). 새 마이그레이션은 `alembic revision --autogenerate`
  후 검토, `test_schema.py::test_migration_matches_models` 가 모델과 어긋남을 잡는다.
- 한국어 Windows 콘솔(cp949) 때문에 스크립트 출력이 깨지면 `PYTHONUTF8=1`.

## 아키텍처

```
backend/src/ontobot/
  main.py·config.py·health.py(/healthz·/readyz)·features.py(기능 켜짐)·logs.py(로그 꾸미기의 유일한 자리)
  db/         session.py(session_scope)·models/(ORM — 마이그레이션은 backend/alembic)
  api/        라우터 — 검증과 위임만(업무 규칙 금지). deps.py(세션·현재 사용자·require_role), errors.py(RFC 7807)
  ontology/   정의 문서 모델·임포트/익스포트·버전 비교·draft→게시(versioning)·게시 버전 캐시(registry)·플래너 요약
  objects/    reader.py = object 표의 유일한 읽기 경로 / store.py = 쓰기·스테이징 병합 / indexes.py = 속성 인덱스 DDL
              demo_store.py = 워크숍 시연 격리 스키마(search_path 주입 하나)
  sync/       커넥터(MVP 는 postgres) · mapping(검증·행 변환) · runner(스테이징 → 한 트랜잭션 병합 → 아웃박스)
  graph/      client.py(neo4j import 는 여기만) · outbox(쓰기) · projector(아웃박스 → Neo4j) · reconcile(대사·재구축)
  query/      plan(QueryPlan) → planner(LLM) → validator → references(FK 값 실재) → compiler → executor, conditions·records
              retrievers/vector(문서 청크 벡터 검색 — 보는 사람의 그룹 안)·coverage(질문 숫자 누락)
              visibility(개별 객체 단위 권한 — 충돌·편집 해제·Action 실행 기록이 질의와 같은 권한을 쓴다)
  grounding/  인용 파싱·정규화·사실 문장 판정·등급·document(문서 인용 대조) — 순수 함수(LLM·DB 를 모른다)
  chat/       pipeline(7.1 단계 오케스트레이션)·answerer·templates(사용자 문구의 정본)·stream(SSE 이벤트 정본)
              context(맥락 객체)·history(대화 기록)·feedback(답 피드백 → 골든 후보, 보는 사람 권한으로 거름)
  llm/        gateway(역할 → 공급자·모델) · structured(스키마 검증·1회 재시도) · adapters/(SDK·HTTP 는 여기만)
  security/   auth(로컬 계정 argon2 + 서버 세션)·oidc(Code + PKCE)·rbac(권한 판정의 유일한 자리)·audit·pii·secrets
              admin(관리 규칙)·api_keys(공개 API 키)·audit_chain(해시 체인 검증)·cli(계정·그룹 명령)
  tracing/    recorder(트레이스 저장 — PII 마스킹)·retention(보존 기간)·views
  jobs/       queue(job 표 + SKIP LOCKED)·handlers·schedules·worker
  evaluation/ golden(팩 ↔ DB)·runner(파이프라인 인프로세스)·faults(실행기 주입)·metrics·gate(+gate.yaml)·replay(카세트)
  workshop/   topics(주제 상태기계, 순수)·interviewer·extractor·evidence(순수)·elements(payload 검증)·sessions(턴)·review·publish
              merge(세션 간 병합 후보 — 이름 정확 일치, 순수)
  actions/    rules(파라미터·사전 조건·바뀔 값·템플릿, 순수) · params(채팅 Action 제안 대조) · runner(미리보기 → 승인 = 실행 → 거부 → 롤백)
  notify/     config(notify.yaml, 채널 꺼짐이 기본) · channels(SMTP·SMS 게이트웨이 — 네트워크는 여기만) · delivery(아웃박스)
  functions/  binding(인자·내부 계획 검증, 순수) · evaluator(식 트리·근거 행·조건 문장, 순수) · runner(파이프라인 실행기로 내부 조회)
  explorer/   객체 탐색(검색·1홉 이웃 — graph/traversal 의 Cypher, 제목은 reader) · limits(관리자 확장 한도)
  documents/  extract(txt·md·PDF 글자 층) · chunking(겹침 없는 청크, 순수) · store(그룹 소유·등록·삭제) · indexing(임베딩 작업) · vector_index(모델별 부분 HNSW)
              matching(본문의 객체 제목·pk 정확 일치, 순수) · links(링크 후보·확정, 찾는/보는 사람 권한)
  adoption/   sheets(매뉴얼 36장 양식 16종 선언·검증, 순수) · progress(단계별 넘길 것, 순수) · store(도입·구성원·판 비교 저장)
              bridges(양식 → 제품 미리보기, 순수) · send(지문 확인 뒤 기존 서비스 함수로 적용)
              pilot(36.14 판단 근거·고를 수 있는 판단) · export(36.15 zip — 객체 행·사람 정보 없음)
frontend/src/ React + TanStack Query. api/schema.d.ts 는 생성물(손대지 말 것), features/<화면>/
domain-packs/sample/  ontology.yaml · seed/*.csv(합성) · golden.yaml(기대값은 시드에서 계산)
```

### 질의 한 건 (chat/pipeline.py)

계획(LLM 구조화 출력: `query` / `not_query` / `cannot_answer`) → 검증(속성 자료형으로 값 변환, 권한) →
참조 값 대조 → 실패면 오류를 붙여 **1회 재계획** → 컴파일(값·속성 키 전부 바인드) → 실행(타임아웃) →
결정론적 조회 조건 문장 → `ok` 일 때만 답변 LLM → 근거 대조·등급. 상태(`ok/empty/failed/not_query`)와
등급은 다른 축이다 — `failed` 를 `empty` 처럼 보이게 하지 않는다. `traverse` 는 대상에서 1홉 조건의 AND:
끝 객체 조건은 PG 에서 pk 집합 → Neo4j `EXISTS` 로 대상 pk → PG 대상 조회(Neo4j 불가면 `graph_unavailable`,
PG `link` 로 대체하지 않는다). API(`api/chat.py`)가 메시지·트레이스·맥락을 저장하고, 파이프라인은 저장하지 않는다
(평가가 같은 함수를 인프로세스로 돈다). SSE 이벤트 순서와 모양의 정본은 `chat/stream.py`(`ChatEvents`).

### 쓰기 경로 (sync/runner.py → graph/projector.py)

동기화는 `sync_run(running)` 을 따로 커밋한 뒤, 스테이징 임시 표 → row_hash 변경 판별 → upsert →
(전체 모드) 원천별 삭제 표시 → FK 링크 규칙 → **같은 트랜잭션에서** `graph_outbox` → `succeeded`.
워커의 투영기가 아웃박스를 id 순서로 묶음 반영한다(묶음 = Neo4j 트랜잭션 = 처리 표시 하나, 실패하면 다시).

## 깨면 조용히 틀리는 규칙

TRD 16.3 의존 규칙은 import-linter(`backend/pyproject.toml`)와 `tests/unit/test_dependency_rules.py` 가 막는다:
어떤 모듈도 `api` 를 import 하지 않는다 · `grounding` 은 llm·db·graph·sync·sqlalchemy 금지 ·
`neo4j` 는 `graph/client.py` 만 · LLM SDK 는 `llm/adapters/` 만 · `object` 표 SQL 은 `objects/` 안에서만 ·
권한 판정 함수는 `security/rbac.py` 만.

- **DB 세션은 `async with session_scope() as db:` 로만 연다.** 비동기 제너레이터를 `async for` 로 돌리고 본문에서
  `return` 하면 트랜잭션이 열린 채 남는다 — 워커가 그 상태로 `CREATE INDEX CONCURRENTLY` 를 실행해 자기 자신을 기다렸다.
  워커는 작업을 집은 세션을 닫은 뒤 처리기를 돌린다(`queue.claim` 은 ORM 이 아니라 값을 돌려준다).
- **근거 대조에 유사도를 넣지 않는다.** 정규화는 NFC·공백·천 단위 구분·날짜 ISO 뿐이고 판정은 "그대로 포함". 등급은 LLM 이
  매기지 않는다. 사실 문장 판정 전에 조회 조건 값을 걷어 낸다(TRD 8.2-2 v0.5). 인용 값 대조도 조건 값을 값마다 한 번씩
  걷어 낸 뒤 본다 — 인용 속성이 대상 필터의 속성일 때만 그 조건 값을 남긴다(`field_conditions`, 8.2-3 v1.0.1). 이 예외를
  넓히면 "2 이하인 철탑은 1개"처럼 조건 값이 틀린 숫자를 증명한다.
- **LLM 은 SQL·Cypher 를 쓰지 않는다.** 값·속성 키는 바인드, 라벨·관계 타입은 바인드할 수 없으므로 식별자 정규식
  (`ontology/models.py` 의 `TYPE_NAME`/`MEMBER_NAME`)을 **조립 직전에 다시** 확인한다. 정규식을 느슨하게 하지 말 것.
- 데이터 블록은 줄마다 `인용키 | 이름 | 값` 이다(ADR-0004). 라벨을 키 옆에 괄호로 적으면 모델이 인용에 베낀다.
  평균은 서버가 반올림한다. 깨진 인용도 `removed_citations` 에 남긴다.
- 플래너가 표현할 수 없는 조건은 **빼지 말고** `cannot_answer` → `failed(plan_invalid)`. 코드 속성에 이름을 넣는 계획은
  `query/references.py` 가 막는다(값이 모두 그 타입 제목과 **정확히** 같으면 `traverse` 로 옮기고, 아니면 재계획).
  질문의 숫자가 계획에 없으면 `query/coverage.py` 가 재계획시킨다. 그 밖의 조건 누락은 결정론적으로 막을 수 없다
  (골든 `required_conditions` 로 감시). 재계획은 1회뿐이니 오류는 **한꺼번에** 붙인다.
- **플래너 프롬프트 예시의 키 순서는 `QueryPlan` 필드 순서와 같아야 한다.** 구조화 출력은 스키마 순서대로 생성돼,
  예시가 순서를 어기면 모델이 앞 필드(`filters`)를 비운 채 지나간다(측정 0/6 → 6/6, 단위 테스트가 고정).
- 답변 모델은 레코드를 스스로 다시 거르지 않는다(프롬프트 규칙). 걸러 버리면 조건 누락이 감춰진다.
- 프롬프트·스키마 요약을 바꾸면 `scripts/spike_plan.py --models gemma4:e4b` 로 다시 잰다(골든 50문항 중 `test_role`·`fault` 없는 38문항, 근거는
  `docs/adr/data/`). 측정 결과를 ADR-0004 에 남긴다.
- 동기화에서 행 하나라도 변환 실패면 **실행 전체 실패**(건너뛰지 않는다). Neo4j 노드에는 `pk`·`title`·`stub` 만
  (속성 값·PII 금지, PII 제목은 null). 링크 끝점이 없으면 `stub` 노드, 대사가 수를 보고한다.
- 게시본은 불변(편집은 draft 만, `ontology/versioning.py`). 게시 버전은 부분 유일 인덱스로 하나뿐, 번호 발급·게시는
  advisory lock 으로 직렬화. 레지스트리는 **커밋 뒤** reload 한다. 게시는 API 에서 일어나므로 워커 쪽 코드(동기화·
  작업 처리기·투영·평가 실행)는 `registry.current()` 가 아니라 `registry.fresh(db)`(게시 버전 id 확인)를 쓴다 — 캐시만 보면
  게시 직후 동기화가 옛 설계도로 돈다. 타입·속성 `api_name` 은 바꾸지 않는다.
- `audit.record` 는 호출자 트랜잭션에 넣는다(변경과 기록이 함께). payload 는 마스킹된다. 감사 로그는 DB 트리거로 추가 전용
  (보존 기간 작업도 지우지 않는다). 해시 체인(`seq`·`hash`)도 트리거가 매긴다 — 앱에서 해시를 계산하거나 체인 컬럼을
  넣지 말 것. 감사 기록이 든 트랜잭션은 커밋까지 체인 잠금을 쥐므로 그 뒤에 LLM 호출 같은 오래 걸리는 일을 두지 않는다. 관리 규칙(자기 잠금 방지·세션 폐기)은 `security/admin.py` 에만.
- **PII 값은 `LLMGateway.protect` 로 알린다.** 외부 공급자(`external: true`)면 게이트웨이가 가역 토큰으로 바꿔 보내고
  되돌린다(호출부는 원값만 본다, 근거 대조도 원값). 호출 기록·트레이스는 그 값과 패턴으로 마스킹된다. 새 LLM 호출
  경로를 만들면 그 요청의 PII 값을 `protect` 하는 것을 잊지 말 것. 어댑터는 SDK 없이 HTTP 로 부른다.
- **워크숍: 다음 질문은 `workshop.topics` 가 고른다**(LLM 은 평가·되묻는 문장·추출만). 발언은 마스킹 저장하고
  추출·근거 확인 모두 저장본을 본다(원문과 갈라지면 근거가 안 맞는다). 근거 확인은 정확 포함뿐, 요소 병합·게시
  합치기도 이름 **정확 일치**뿐(유사도 금지). 골든 질의는 `queries` 주제에서만, 면담자 질문을 베낀 후보는
  `extractor.keep` 이 버린다(quote 가 맞아 근거 확인으로는 못 잡는다 — ADR-0008). 추출 프롬프트·스키마를 바꾸면
  `scripts/spike_workshop.py --models gemma4:e4b` 로 다시 잰다.
- **평가 게이트의 불변식(`evaluation/gate.yaml` invariants)을 느슨하게 하지 않는다.** 모델·프롬프트·추출 스키마를
  바꾸면 평가 DB 에서 `eval-record` 로 실제 모델 게이트를 통과시키고 `domain-packs/sample/llm_cassette.json` 을
  함께 커밋한다 — 안 하면 CI 재생이 카세트 놓침으로 실패한다(놓친 요청을 지어내지 않는 것이 의도). 파이프라인에
  장애 주입 말고 다른 주입 지점을 만들지 말 것(평가가 운영과 다른 코드를 돌게 된다). `graph_down` 문항은 끝 객체가
  실재하는 탐색 질문이어야 하고, 권한 위반은 객체 근거(`o:Type/pk`)만 본다(집계 `q:N` 은 타입이 없다).
- **`/healthz` 만 재시작 판단에 쓴다.** `/readyz` 는 PG·Neo4j·LLM 을 보므로 서비스 관리자에 물리면 DB 가 잠깐
  끊긴 것만으로 멀쩡한 프로세스를 죽인다. Neo4j 만 안 되면 `degraded`(200)이지 503 이 아니다. 외부 LLM 공급자는
  준비 확인에서 호출하지 않는다(키 설정만).
- **앱 이미지는 저장소 레이아웃(`/app/backend`·`/app/config`)과 편집 가능 설치를 유지한다** — `config.py` 가
  `.env`·`config/`·`VERSION` 을 패키지
  위치의 `parents[3]`(저장소 루트)에서 찾기 때문이다. 이 경로 규칙을 바꾸면 설치본이 설정을 못 찾는다.
  번들 wheelhouse 에는 hatchling 과 `editables` 가 함께 있어야 한다(오프라인 설치 시험에서 발견).
  **업그레이드는 설치의 `config/` 를 덮지 않는다** — 새 LLM 역할·모델을 더하면 `ontobotctl` 이 알릴 뿐이고(config_drift,
  `config/llm.yaml.new`) 운영자가 더한다. 새 Ollama 모델이 필요한 업그레이드는 `build_bundle.py --app-only --with-models`.
- **컨테이너·배포 규칙(ADR-0013·0014)**: PostgreSQL 클러스터는 `--locale-provider=builtin --builtin-locale=C.UTF-8`
  로 만든다(glibc 로캘은 한글 정렬이 달라 그룹 순서·카세트 키가 바뀐다 — 실측). WSL·컨테이너에서 도는 파일
  (`ontobotctl`·`*.sh`·systemd)은 **LF**(`.gitattributes`, 번들은 `copy_lf`). 배포 콘솔(`deployer/`)은 `ontobot` 을
  import 하지 않는다(테스트가 막는다 — 앱이 깨져도 롤백해야 한다). 콘솔은 절차를 직접 하지 않고 `ontobotctl --json
  --non-interactive` 를 부른다 — 절차를 바꾸면 ontobotctl 하나만 고친다. 번들은 서명 필수·`-dirty` 거부
  (`ONTOBOT_ALLOW_DIRTY`·`ONTOBOT_ALLOW_UNSIGNED` 는 개발 시험용). 번들 폴더 안에는 아무것도 쓰지 않는다(서명
  밖 파일이 되어 확인에 걸린다). 제3자 이미지는 `deploy/docker/images.lock` 에만 고정한다.
- `deploy/**/*.ps1` 은 **UTF-8 BOM** 으로 저장한다(PowerShell 5.1 은 BOM 없는 파일을 cp949 로 읽는다). 문자열에서
  변수 바로 뒤에 한글이 오면 `${n}개` 처럼 감싼다(`$n개` 는 변수 이름이 된다). 네이티브 명령 출력은 `| Out-Host`
  로 보낸다 — 함수 반환값에 섞인다.
- **개발 콘솔(`devconsole/`, ADR-0015)은 명령을 갖지 않는다** — `task.py` 의 `TASKS` 를 읽어 부른다. 명령을 추가·변경하면
  `task.py` 에(화면 설명·묶음은 `devconsole/.../catalog.py` 의 `TASK_INFO`). 127.0.0.1 바인드·Host·Origin·`X-Ontobot-Dev`
  검사를 느슨하게 하지 말 것(로컬 콘솔을 다른 사이트가 부르는 길이 된다). 서명 개인키는 경로만 다루고 내용을 읽지 않는다.
  작업 실행기는 배포 콘솔과 공유(`opsjobs/`) — 바꾸면 두 콘솔 테스트를 함께 돌린다. 화면 부품은 `frontend/src/components/ops/`.
- **pgvector 는 `extensions` 스키마에 있다**(Phase 16, TRD 17.9). 슈퍼유저가 DB 초기화 때 만들고 `search_path` 에 넣는다 —
  통합 테스트가 `public` 을 지워도 남고, 앱 계정은 확장을 만들 수 없다. 테스트 컨테이너를 새로 만들지 않고 쓰던 것이면
  `postgres-init/10-ontobot.sh` 의 SQL 을 superuser 로 한 번 돌린다. 청크 글은 원문의 연속된 부분이어야 한다
  (`documents.chunking` — 문서 인용 근거 대조가 그대로 찾는다). 문서 권한은 `rbac.document_groups` 뿐.
  벡터 검색은 `documents.vector_index.distance_sql` 의 식과 `embedding_model = <설정 모델>` 조건으로만 한다 — 식이 다르면
  모델별 부분 HNSW 를 타지 않고, 모델 조건이 없으면 다른 모델의 벡터와 섞여 비교된다. 임베딩 모델을 바꾸면
  `scripts/spike_embed.py` 로 다시 잰다(ADR-0016). 임베딩 점수로 "답 없음"을 판정하지 않는다.
  문서 ↔ 객체 링크 후보는 제목·pk **정확 포함**뿐(유사도 금지)이고 찾는 사람의 권한으로 찾는다. 링크를 보여 줄 때는
  보는 사람의 권한으로 다시 거른다(`documents.links._visible`) — 링크 표에 있다고 객체를 보여 주지 않는다.
- **문서 질문(Phase 16d)**: 플래너 요약의 `documents`·`kind: document`·답변 문서 규칙은 보는 사람에게 색인된 문서가
  있을 때만이다 — 없을 때의 프롬프트·스키마(`PlannerOutput`·`FunctionPlannerOutput`)를 바꾸지 말 것(녹화 키·측정).
  검색어는 질문 문장 그대로(LLM 이 검색어를 쓰지 않는다). 문서 인용 `[[d:N/M]]` 대조는 `grounding.document` 의 정확
  일치뿐(숫자는 단위 글자까지, 6자 구간) — 유사도를 넣지 말 것. 평가는 실행마다 문서를 다시 임베딩한다(카세트에
  임베딩 응답이 있어야 CI 재생이 같은 벡터를 받는다) — 문서·청크·임베딩 모델을 바꾸면 `eval-record` 로 다시 녹화한다.
- 채팅 한 건은 답이 끝날 때까지 DB 연결을 쥔다. 연결 풀(`ONTOBOT_DB_POOL_SIZE`+`MAX_OVERFLOW`)이 동시 채팅 상한이다.
- 로그는 `ontobot.logs.setup` 으로만 꾸민다(JSON·마스킹·요청 ID). `logging.basicConfig` 를 새로 쓰지 말 것.
- **폐기(`deprecated`)는 정의 문서에서 거짓이면 빠진다**(`models.drop_default_flags`) — 그래야 기존 게시본 `content_hash`·
  카세트 키가 그대로다. 플래너 요약·계획 검증은 `schema.document.active()`(폐기 제외)를 본다. 그래프 노드 위치
  (`ontology_layout`)는 정의가 아니다 — 정의 문서·해시에 넣지 말 것. 영향 분석(`ontology/impact.py`)은 이름·개수만 낸다.
  게시는 행 정책이 지우는·자료형을 바꾸는 속성을 쓰면 막힌다(`impact.blocking_issues` — 닫힌 정책은 조용히 실패한다).
- `objects.reader` 가 삭제 표시 제외·**게시 버전에 선언된 속성만** 내보내기·**편집 레이어 덮어 읽기**를 맡는다.
  객체 값을 읽는 SQL 은 `FROM object` 가 아니라 reader 의 파생 행(`_OBJECTS`)에서 읽어야 한다 — 카드는 편집 값인데
  필터·집계가 원천 값이면 결과가 조용히 틀린다. P3 시나리오도 여기서 덮는다. 동기화는 `object_edit` 를 건드리지 않고
  `on_source_change` 훅(`objects.edits.record_source_changes`)이 충돌만 남긴다. 편집은 Action(Phase 10)만 만든다.
- **Action: 승인 = 실행, 한 트랜잭션에서 재검증**(게시 버전·대상·사전 조건). 재검증 실패는 예외가 아니라 `failed`
  기록이다. 메일·SMS 는 **트랜잭션 안에서 보내지 않는다** — `notification_delivery` 에 넣고 커밋 뒤 워커가 보낸다
  (롤백된 실행의 문자가 나가면 안 된다, 최소 한 번 발송 — ADR-0012). 설정하지 않은 채널은 꺼지고 그 Action 은
  미리보기에서 `blocked`(보낸 척 금지). 알림 문구는 `{이름}` 치환뿐(`str.format` 금지, LLM 이 쓰지 않는다).
  수신자 연락처는 API·감사·로그에 `mask_contact` 로만 낸다. Action 은 pk·제목·FK 속성을 바꾸지 못한다(게시 전 검사).
- **채팅 Action 은 미리보기까지만**(TRD 17.3). 플래너 `kind: action` 의 제안은 `actions.params` 가 대조한다: 대상을
  가리키는 말이 질문에 **그대로** 있거나 맥락 pk 여야 하고(실재하는 다른 객체도 지어낸 것), pk → 제목 **정확 일치**,
  값 파라미터는 질문에 그대로(enum·bool 만 자료형 변환). 이 규칙을 느슨하게 하지 말 것 — 평가 불변식
  `action_fabrications` = 0 이 기댄다. 미리보기 기록은 파이프라인이 아니라 `api/chat.py` 가 만든다(`origin=chat`).
  Action 이 요약에 없으면 플래너 프롬프트에 Action 규칙도 없다(측정한 프롬프트 유지) — 요약에 싣는 조건을 바꾸면 재측정.
- **Function 은 선언형뿐**(TRD 17.4) — 사용자 코드를 받지 않는다. 내부 조회는 `QueryPlan` 으로 바꿔 `validate` 를
  그대로 지나야 한다(값 바인드·호출자 권한 — 읽을 수 없는 타입이면 `forbidden`). 내부 조회는 파이프라인의 실행기로만
  돈다(장애 주입 지점을 따로 만들지 말 것). 인자 값(enum·bool 제외)은 질문에 **그대로** 있어야 한다 — 기본값을 채워
  넣으며 질문 조건을 빼는 계획을 막는 유일한 결정론적 장치다(ADR-0004 Phase 12). 질문이 묻는 평균·합계·최대·최소를 그 Function 이 계산하지
  않으면 재계획(`binding.aggregate_mismatch`, 낱말 정확 포함 — 짧은 낱말 "합"·"최고"를 넣지 말 것, 다른 말에 섞인다). Function 이 요약에 없으면 플래너
  스키마는 `PlannerOutput` 그대로다(녹화 키) — `FunctionPlannerOutput` 을 기본으로 바꾸지 말 것.
- **데이터 권한은 데이터 그룹이 준다**(Phase 14 — 역할은 화면·기능). 판정은 `security/rbac.py` 의 `readable_types`·
  `editable_types` 뿐이고 소속 그룹의 합집합이다(거부 규칙 없음). Action 요청에는 대상 타입 **편집**이 필요하다.
  SSO 소속 맞추기는 `external_id` 정확 일치뿐(유사도·접두어 금지). 통합 테스트는 `conftest.add_group` 으로 권한을
  만든다(역할과 같은 이름 그룹이면 `make_user` 가 구성원으로 넣는다).
- **속성 숨김·행 정책은 `rbac.access` 의 결과로만 적용한다**(Phase 14b). 숨김은 "보이는 문서"
  (`OntologyDocument.without_properties`)로 — 요약·검증·데이터 블록·카드가 같은 문서를 봐야 한다. 행 정책은
  `check_scopes` → `ValidatedPlan.scopes` → 컴파일러 주입뿐이다(값 바인드). **잘못된 정책은 닫힌 쪽**(볼 행 없음)으로
  실패해야 한다 — 정책 오류로 제한이 풀리는 경로를 만들지 말 것. 평가 역할도 같은 `rbac.merge` 로 만든다.
- **공개 REST API(Phase 17b)는 `Authorization: Bearer` API 키만 받는다** — 세션 쿠키로 부르는 길을 열지 말 것(다른 사이트가
  로그인한 브라우저로 부른다). 키는 서비스 계정에만, DB 에는 해시만(원문을 로그·감사·응답 목록에 내지 말 것). 스코프는
  `rbac.has_scope` 로만 보고 데이터 권한을 **좁히기만** 한다. 공개 경로는 화면과 같은 함수(파이프라인·카드·`runner.preview`)를
  부른다 — 공개용 우회 경로를 만들지 말 것. Action 은 요청까지만(승인은 사람).
- **워크숍 시연(Phase 18c)은 `objects.demo_store.use` 의 `search_path` 하나로 저장소를 바꾼다** — 객체 SQL 에 스키마를
  적지 말 것(`public.object` 처럼 적으면 시연이 운영 표를 읽는다). 파이프라인에 시연용 분기·주입을 넣지 말 것.
- **도입 양식(Phase 20, TRD 17.17)**: 양식의 정본은 `adoption/sheets.py` 하나다 — 화면은 그 선언을 그리고 서버는 같은
  선언으로 검증한다. 칸·표를 바꾸면 매뉴얼 36장도 함께 고친다(`test_adoption.py` 가 머리글·고정 행을 매뉴얼과 대조한다).
  양식 내용은 LLM 에 보내지 않고, 감사 payload 에 양식 값을 넣지 않는다(사람 정보 칸이 있다 — 종류·판·바뀐 묶음 이름만).
  권한은 `rbac.engagement_access`(그 도입의 구성원 역할) 하나이고 구성원이 아니면 404(관리자도). 저장은 판 비교 —
  판이 다르면 409 이지 덮어쓰지 않는다. 자산화 내보내기에 객체 행을 넣지 않는다.
- **양식 → 제품 보내기(Phase 21)**: 미리보기 → 적용이고 적용은 미리보기 **지문**이 같아야 한다(`preview_stale`). 맞추기는
  이름 정확 일치뿐(유사도 금지), 지우기·자료형 바꾸기·역할 빼기는 보내기로 하지 않는다. 적용은 받는 곳의 **기존 서비스
  함수**만 부른다(`versioning`·`golden`·`targets`·`security.admin`) — 우회 쓰기 경로를 만들지 말 것. 권한은
  `rbac.can_send`(도입 editor + 받는 곳 역할). 골든 후보는 도입 전용 골든셋에만(운영 게이트에 기대 값 없는 문항을 섞지
  않는다). 새 계정 임시 비밀번호는 적용 응답에만 — 저장·감사·로그에 넣지 말 것. SSO 그룹 ID 는 비었을 때만 넣는다(덮어쓰지
  말 것 — SSO 로그인의 그룹 맞추기가 그 값에 기댄다). 36.8 설계도 후보는 참고(`op=note`)뿐이다 — 만들기로 바꾸지 말 것.
- **파일럿 판단(Phase 22)**: 불변식 위반·게이트 실패·실제 모델 평가 없음이면 보류만 — 판단하는 순간 서버가 근거를 다시
  읽는다(`pilot.allowed`). 이 규칙을 화면에만 두지 말 것. "마지막 실제 실행"은 `targets._measured` 와 같은 정의(replay 제외,
  id 순서)다 — 둘이 갈라지면 패널과 목표가 다른 실행을 본다. 자산화 zip 에는 객체 행·원천 데이터를 넣지 않고, 양식은
  `export.strip_pii` 로 선언의 `pii` 칸을 뺀다(사람 정보 칸을 새로 만들면 `pii=True` 를 잊지 말 것). 합성 CSV(`adoption.seeds`)는
  운영 `object` 표에 넣지 않고 zip 의 `seed/` 로만 나간다 — 검사는 `workshop.demo.parse_rows` 하나를 쓴다.
- **로컬 로그인 실패 잠금**(`security.auth.login_throttle`, 5분 안에 아이디별 5회·접속 주소별 30회 → 429 — 주소 기준을 아이디와 같게 조이면
  사내 프록시 뒤 전원이 한 사람 실수로 막힌다)은 프로세스 메모리다 — 앱은
  워커 하나(`app.Dockerfile` `--workers 1`)라서 맞다. 워커를 늘리면 잠금을 DB 로 옮겨야 한다. 통합 테스트는 `client`
  픽스처가 비운다(모든 테스트가 같은 접속 주소). 보안 응답 헤더는 `main._SECURITY_HEADERS` 하나에서 붙인다.
- 설정의 비밀번호는 `URL.create` 로만 조립한다(문자열 조립 금지 — `!@` 가 구분자로 읽힌다). 시크릿 참조는
  `env:PREFIX`(프로세스 환경 → `.env`) 또는 `file:경로`.
- **화면 기준 해상도는 FHD(1920×1080)** 다 — 본문은 왼쪽 메뉴(200px)를 뺀 폭에서 최대 1600px. 화면을 바꾸면 **1920·1280·768·375**
  네 폭(768·375 는 다크 모드도)에서 단추·입력칸 겹침과 가로 넘침이 없는지 본다. 1100px 미만은 왼쪽 메뉴가 ☰ 서랍, 720px 미만은
  휴대폰 배치다. 낱말이 중간에서 끊기지 않는지도 본다(`body` 가 `keep-all` — 날짜 칸은 `.nowrap`, 긴 JSON 칸만 `.wrap-any`, 열이 많은 표는 `.table-scroll` 로 감싼다). 색은 `styles.css` 토큰으로만(다크 모드), 날짜 표기는 `app/format.ts` 하나, 목록 표는 `components/Pager`.
  확인은 `window.confirm` 이 아니라 `components/feedback` 의 `confirmDialog`(지우기는 `danger`), 결과 알림은 `toast`, 화면 머리는
  `components/page` 의 `PageHeader`, 빈 목록은 `EmptyState`, 표 행의 두 번째 이후 동작·지우기는 `RowMenu`(⋯). 매뉴얼 촬영은 화면 안
  확인 창을 `shots.py` 가 자동 수락한다(`row_action` 으로 ⋯ 메뉴를 고른다). 매뉴얼 사진은 **밝은 화면(화이트 모드)·1280×800** 으로만 찍는다.
  가끔 하는 만들기는 목록 위에 펼쳐 두지 않고 `PageHeader` actions 의 `components/Dialog` `CreateDialogButton`(대화상자)으로,
  상세로 가는 목록 행은 `useRowLink`(`tr.row-link`, 안의 단추·⋯ 는 열지 않음), 숫자 열은 `td.num`. 하위 화면이 여럿인 화면은
  URL 로 연다(관리 `/admin/<하위>`, 버전 상세 `?view=<탭>`) — 촬영은 `shots.py` 의 `admin`·`tab`·`open_dialog`.
- 프론트는 OpenAPI 생성 타입만 쓴다. API 를 바꾸고 `task.py openapi` 를 빼먹으면 계약 테스트가 실패한다.
  화면 문구는 `frontend/src/i18n/ko/index.ts`, 서버 안내 문구는 `chat/templates.py` 가 정본.
- TypeScript 는 5.9.3 고정(openapi-typescript·typescript-eslint 호환). 프롬프트·안내 문구 파일
  (`chat/templates.py`·`chat/answerer.py`·`query/planner.py`)만 줄 길이 규칙(E501)에서 뺐다.
