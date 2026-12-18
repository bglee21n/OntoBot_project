# 폴더별 점검 보고서 (2026-12-16, main 1ddd7b3)

관점: ① 버그·CLAUDE.md 규칙 위반 ② 문서·코드 불일치 ③ 저장소 정리 ④ 보안. **보고만 — 코드·문서는 고치지 않았다.**
표시: ✔ = 코드를 직접 다시 읽어 확인 · (보고) = 하위 점검 보고, 재확인하지 않음 · (불확실) = 실측 못 함.

## 처리 현황 (2026-12-16 같은 날)

높음 4건(상위 표 #1~#4)은 고쳤다.
- #1·#2 `ontobotctl`: `do_backup` 가 실패를 돌려주고 부르는 쪽이 `|| die`. `restore_db` 는 `postgres-init` 과 같게
  extensions 스키마·검색 경로를 준비하고, 덤프 목록에서 그 스키마 항목을 뺀다. 테스트 컨테이너에서 **고치기 전·후 함수
  본문을 그대로** 돌려 비교했다. 고치기 전 복원은 `type "extensions.vector" does not exist` 로 `document_chunk` 를 잃었고,
  고친 뒤에는 청크 6/6·객체 39·감사 11·검색 경로·kNN 이 원본과 같았다. 복원한 DB 로 `eval-replay` 게이트도 통과했다.
  운영자 매뉴얼 21.4 에 백업 실패 동작을 적었다.
- #3 채팅: 받는 중 상태(`sending`)와 화면의 마지막 턴(`pending`)을 나눴다. 브라우저에서 응답을 흉내 내 `done` 없는 오류
  스트림 뒤에 입력이 다시 열리는 것을 확인했다.
- #4 Action 대조: `actions.params.mentions`(수·식별자 경계)를 값 파라미터·대상·Function 인자 대조에 썼다. 단위 테스트를
  추가했고, `eval-replay` 에서 카세트 놓침 0·`action_fabrications` 0 을 확인했다.

### 중간 항목 (브랜치 `fix/audit-medium`)

사용자 결정: 매뉴얼은 사진 재촬영 + 다시 빌드, "의도일 수 있음" 3건은 모두 고침, 재현이 어려운 것은 실측 가능한 것만.

**고침 — 근거·질의·Action·PII**
- 근거 대조·질문 숫자 검사의 숫자 경계: `normalize.echo_pattern` 을 인용 대조(`verifier`)와 사실 문장 판정(`facts`)이 함께
  쓴다(#8 — "위험등급 1 시설은 5개입니다. … 그 밖의 시설은 11개입니다."가 ① 을 받지 않는다). `query.coverage` 도 계획
  값의 숫자를 경계로 꺼낸다("2024-01-01" 의 1 이 질문의 "위험등급 1"을 덮지 않는다).
- Action 승인 = 실행 때 요청자의 **지금** 권한(요청 역할·타입 편집·쓰기 행 정책)을 다시 본다 — 미리보기 뒤 그룹에서 빠진
  사람 이름으로 편집이 생기지 않는다(`failed` 기록).
- PII: 문서 질문 경로(청크에 그대로 든 PII 제목, `documents.pii`)·Function 그룹 키와 PII 속성 값·집계 그룹 키를
  `protect`. 플래너 호출 기록처럼 **값을 알기 전에** 남은 호출 기록도 `protect` 가 소급 마스킹한다.

**고침 — 권한·보안·평가 백엔드**
- #5·#6: `query.visibility`(타입·행 정책·숨김 속성의 개별 객체 판정) — 충돌 목록·확인은 숨긴 속성·읽기 행 정책 밖이면
  안 보이고(볼 수 없으면 상태와 무관하게 404), 편집 해제는 타입 **편집** + 쓰기 행 정책(읽기만이면 403). Action 실행
  기록(공개 API 포함)도 읽기 행 정책으로 거르고 숨긴 속성의 지금 값·바뀔 값은 `—`(`rules.redact_preview`).
- #7: SSO `state` 를 `ontobot_oidc_state` 쿠키(HttpOnly·SameSite=Lax)에 묶고 콜백이 상수 시간 비교 — 다른 브라우저가
  연 콜백은 실패(통합 테스트).
- API 키 `last_used_at`: `FOR UPDATE SKIP LOCKED` — 같은 키의 동시 공개 질의가 줄 서지 않는다.
- 피드백 목록(빌더)은 보는 사람의 데이터 권한으로: 답이 읽은 타입(트레이스의 계획)을 **제한 없이** 읽어야 하고, 문서
  답은 질문한 사람의 문서 그룹을 모두 가져야 한다. 판정 못 하면 숨긴다. 옮기기·넘기기도 같은 판정(404).
- 골든셋 역할·**역할을 정한** 문항은 만드는 사람이 읽는 타입 안이어야 한다(403 `golden_out_of_reach`). 역할 없는 기본
  문항(정답률)은 게시된 모든 타입을 읽는 것이 정의라 막지 않았다 — 빌더 그룹이 모든 타입을 읽지 않으면 정답률 문항을
  못 만든다. 평가 결과의 답을 빌더가 보는 것은 그대로다(남은 위험, 운영 DB 평가는 관리 정책으로).
- DB 그룹 `test_role` 문항은 그 그룹의 숨김·행 정책까지(`runner.group_access`).
- 문서 링크 다시 찾기는 찾는 사람이 볼 수 있던 객체의 후보만 지운다(통합 테스트).
- "마지막 실제 실행"의 정의를 `targets.real_runs()` 하나로(파일럿 판단이 같은 식을 쓴다, 재생은 SQL 에서 제외).
- draft 편집은 버전 행 잠금(`FOR UPDATE`) 뒤 상태 확인 — 게시와 줄을 선다.
- PDF: 이벤트 루프 밖(`asyncio.to_thread`)·쪽 수 상한 2,000·글자 상한에서 중단·pypdf 의 그 밖의 예외도 422.
  `matching.py` O(H²) 는 그대로(선택 항목).
- #9: 도입 양식 `owner` 칸 4곳 `pii=True`, 사용자 매뉴얼 36장 문장.

**고침 — 화면**
- 받는 중에는 대화 목록 이동을 막는다. 탐색 화면은 늦게 끝난 앞 요청이 새 그래프를 덮지 않는다(차례 번호).
  Action 카드는 결정 응답을 그 결정의 기록에만 덧씌운다(남이 롤백하면 새 상태가 보인다). 계정 정지는 확인 창
  (`confirmDialog`, danger), 역할 이름은 `ko.roles`.
- 768px 표 넘침: 매뉴얼 DB 에서 13개 화면을 Edge 로 쟀다 — 시드 직후와 사용자 매뉴얼 촬영(계정·Action·감사·트레이스가
  쌓인 상태) 뒤 모두 문서 가로 넘침 0·본문보다 넓은 표 0. **확인되지 않아 고치지 않았다.** 375px 의 사용자 표만 표 안에서
  가로 스크롤(의도한 `display:block`).

**매뉴얼(#10)**: 사용자 매뉴얼 사진을 `capture_user.py` 로 다시 찍었다(404장, 실제 모델 답). 화면 개편에 맞춰 촬영 도구를
고쳤다 — 역할 체크 상자는 화면 이름(사용자·챗봇 빌더·현업 전문가)으로, 연락처 칸은 label 로, ⋯ 메뉴는 단추를 화면에
들인 뒤 누른다(클릭이 일으킨 늦은 scroll 이벤트가 `RowMenu` 를 닫았다). 게시 뒤 워커 재시작은 매뉴얼 절차대로 촬영을
14장 뒤에서 나눠 했다. 촬영 코드가 없는 사진 10장(그래프 편집기 4장·`sync-stale-schema` 등 따로 찍은 것, 모델 답에 따라
안 찍히는 분기)은 그대로 두었다. 사용자·운영자 매뉴얼 Word·PDF 를 지금 본문으로 다시 빌드했다(사용자 426쪽·그림 405장,
운영자 396쪽·그림 559장). 산출물을 git 에서 빼는 문제는 그대로(결정 필요).

**운영자 매뉴얼 사진(나중에 따로)**: 번들 `0.1.0-50e3ad4f5d-m1` 을 Docker Desktop VM 에 새로 설치해 웹 화면이 나오는
장(5.5~5.7·6~19·34~36·38장)을 `capture_ops.py` 로 다시 찍었다. 명령 화면 사진과 업그레이드·롤백·장애 장(20~33장)은
예전 판(`2098e81ffd`) 그대로다(00장 "촬영 환경" 5번). 촬영 도구를 화면 개편에 맞췄다(역할 화면 이름, 연락처 label,
데이터 그룹 화면, 숫자 표지가 붙은 메뉴, 전체 페이지 촬영 전 맨 위로 스크롤 — sticky 머리·메뉴가 중간에 찍혔다).
사진과 본문을 장별로 대조해 수치(평가 #1 정답률 0.7778·p95 10초, 갤러리 시간·17번 `plan_invalid`, 트레이스 지연·토큰)와
화면 설명(35장 메뉴 묶음, 36장 버전 탭, 17장 링크 위치·밝기 단추, 9장 `group:` 권한 기록)을 고쳤다. 운영자 매뉴얼을
다시 빌드했다(409쪽·그림 558장). 촬영 중 모델이 GPU·CPU 에 나뉘어 올라가(96% CPU) 답이 90초 제한에 걸린 것을 39.7 에
`ollama stop` 으로 다시 올리는 방법으로 적었다.

**새로 본 것 → 고침(화면)**: 데이터 소스 **접속 시험** 결과(서버 버전·오류 문장)가 `td.actions` 의 `nowrap` 때문에 줄을
바꾸지 못해 1280px 에서 이름·시크릿 참조 칸이 한 글자 폭으로 눌렸다. 결과를 단추 위 줄(`.test-result`, 최대 20rem)로
내렸다 — 1920·1280·768·375(768·375 다크) 가로 넘침 없음 확인. 시험 설치본에는 아직 없는 수정이라 매뉴얼 사진은 같은
규칙을 넣고 찍었다.

**새로 본 것 → 고침**: 워커가 기동 때 읽은 게시 버전을 계속 써서 게시 직후 동기화·평가가 옛 설계도로 돌았다
(`sync/runner.py`·`evaluation/runner.py`·`jobs/handlers.py`·`jobs/worker.py` 의 `registry.current()`). `registry.fresh(db)` 를
더해 게시 버전 id 를 확인하고 바뀌었으면 다시 읽게 했다(같으면 캐시 그대로, 조회 한 번). 통합 테스트
`test_registry.py`(다른 프로세스가 게시한 버전을 `fresh`·작업 처리기가 봄). 매뉴얼의 "워커 재시작" 안내(사용자 10개
파일·운영자 2개 파일)를 지우거나 "필요 없음"으로 고쳤고, 22.9 의 실패 장면과 사진 `sync-stale-schema.png` 를 뺐다.

**고침 — 배포**
- 번들에 일반 파일·폴더가 아닌 것(심볼릭 링크 등)이 있으면 거절(`verify_bundle`).
- 릴리스에 그 판의 `ontobotctl` 을 두고 `activate_release` 가 `$ONTOBOT_HOME/bin/ontobotctl` 로 깐다 —
  `/usr/local/bin/ontobotctl` 은 그것을 가리키는 링크(설치·업그레이드·롤백이 WSL 안에서 돌 때 건다). 배포 콘솔이 한
  업그레이드도 `$ONTOBOT_HOME` 은 같은 경로라 따라간다. **이 판 전에 설치한 곳은** 한 번 WSL 안에서 업그레이드하거나
  `ln -sfn /opt/ontobot/bin/ontobotctl /usr/local/bin/ontobotctl` 을 해야 링크가 된다.
- 종료 코드 2 는 준비 확인 실패만(그 밖의 새어 나온 코드는 1 로, EXIT 트랩). `install-host.ps1` 은 0·2 말고는 실패.
- 개발 콘솔 모델 비교는 `이름` = `이름:latest`.
- `config/` 변경 반영은 `docker compose restart api worker`(INSTALL.md·`ontobotctl`·운영자 매뉴얼 21장), `app.env.example`
  주석의 없는 "앱 재시작" 단추 안내를 뺌.

**고침 — 문서**: README(문서 판·현재 단계·명령), CLAUDE.md(구조도 빠진 모듈·골든 50문항 중 38·테스트 Neo4j 컨테이너),
TRD v1.4.1(22절 개정 이력 순서·작성일·기반 PRD v0.6·21절 ADR 표 0010·0011 과 번호 순서, 이번 변경 기록), 도입 계획 상태.

**고치지 않고 남김(재현 어려움 — 사용자 결정)**: 워커 2개 이상에서만 생기는 그래프 재구축 `upto`·작업 하트비트, NAT
portproxy 뒤 접속 주소(배포 콘솔 허용 대역·잠금 공유). 대상 OS 에서 확인할 것.

## 0. 자동 점검 — 모두 통과

| 명령 | 결과 |
|---|---|
| `task.py lint` (ruff·format·mypy·import-linter·deployer·devconsole·eslint·tsc) | 통과 |
| `task.py test-unit` | backend 359 · deployer 19 · devconsole 19 통과 |
| `task.py test-contract` | 12 통과 |
| `task.py test-int` (compose.test 컨테이너) | 199 통과, 경고 14 — `actions/metrics.py:56` `Result.tuples()` 폐기(SQLAlchemy 2.1) |
| 생략 | `eval-replay`(평가 DB·시간) |

deployer 단위 테스트에 `PytestUnraisableExceptionWarning`(unclosed transport, Windows asyncio 서브프로세스) 경고가 있다(낮음).

## 1. 우선 처리 상위 10건

| # | 심각도 | 위치 | 요지 |
|---|---|---|---|
| 1 | 높음 ✔ | `deploy/docker/ontobotctl:163-171, 354, 416` | `backup="$(do_backup …)"` — 명령 치환 안은 `set -e` 가 꺼진다(`inherit_errexit` 없음). `pg_dump` 가 실패해도 `printf` 로 성공 반환 → 백업 없이 업그레이드 진행, 매일 백업도 `ok`, 보관 정리가 성한 옛 백업을 지울 수 있다 |
| 2 | 높음 ✔ | `ontobotctl:184` `restore_db` | `CREATE EXTENSION IF NOT EXISTS vector` 를 스키마 지정 없이(public) 만들고, DROP/CREATE 로 `ALTER DATABASE … SET search_path` 도 잃는다. 초기화(`postgres-init/10-ontobot.sh:27-29`)는 `SCHEMA extensions`. v1 DB(`document_chunk.embedding`) 복원 시 `extensions.vector` 자료형이 없어 실패할 가능성이 크다 — 그때 DB 는 이미 DROP 됨. #1 과 겹치면 데이터 손실 |
| 3 | 높음 ✔ | `frontend/src/features/chat/ChatPage.tsx:102-113` | 서버가 `internal_error` 로 `done` 없이 스트림을 닫으면(`api/chat.py:204-217`) `pending` 이 남고, 입력칸·보내기·새 대화가 `disabled={!!pending}` — 화면을 벗어나기 전까지 채팅 불가 |
| 4 | 높음 ✔ | `backend/.../actions/params.py:111-114` | 값 파라미터 "질문에 그대로" 검사가 경계 없는 부분 문자열(`normalize.contains`). "F-0004 위험등급 올려줘"에 지어낸 `risk_grade=4` 가 통과 → 불변식 `action_fabrications = 0` 의 장치에 구멍. Function 인자 대조(`chat/pipeline.py:191`)도 같은 함수. 대상 확인 `:174` 도 같은 결(`F-1` ⊂ `F-10`) |
| 5 | 중간 ✔ | `backend/.../api/objects.py:422`(clear_edit) | 편집 해제(쓰기)를 `readable_types` 로만 판정 — 읽기만 가능한 curator 가 승인된 Action 편집을 되돌린다. `editable_types`·쓰기 행 정책 미적용 |
| 6 | 중간 ✔ | `api/objects.py:368-371`(충돌 목록) · `api/actions.py:257`(실행 기록, 공개 API 도) | 타입 읽기만 보고 **속성 숨김·읽기 행 정책 미적용** — 숨긴 속성 값(`edit_value`·`preview.changes.before/after`·알림 본문)과 범위 밖 객체가 보인다 |
| 7 | 중간 ✔ | `backend/.../security/oidc.py:121-165` | OIDC `state` 가 서버 DB 에만 있고 브라우저(쿠키)에 묶이지 않음 → 로그인 CSRF(공격자 계정으로 피해자 로그인) |
| 8 | 중간 ✔ | `grounding/facts.py:65-66` | `is_fact` 가 조건 값을 경계 없이 **모든 출현** 제거(`text.replace`) — `verifier._without_condition_echo` 는 경계·1회. 조건 값 1 이면 "11개" 문장이 사실 문장이 아니게 되어 인용 없는 숫자가 ① 등급으로 나갈 수 있다 |
| 9 | 중간 ✔ | `adoption/sheets.py:387, 483, 672, 888` | `col("owner", "담당…")` 에 `pii=True` 없음(950 `책임자`·1116 `승인자` 는 있음) → `export.strip_pii` 가 남겨 자산화 zip 에 사람 이름이 나간다 |
| 10 | 중간 ✔ | `docs/manual/*.docx·*.pdf` | 11-02 산출물 — 그 뒤 UI 1~3단계·Phase 20~22 로 장 md 31개가 바뀜. 매뉴얼 png 도 11-01 이 마지막(화면 개편 미반영). 산출물 4개 51MB 가 커밋돼 git 팩 137MiB(이력 4~6판씩). `build_manual.py:6` 은 "산출물은 dist/manual/(git 이 무시)"라고 적음 |

## 2. backend

### query·chat·grounding·llm·functions·actions
- 중간 ✔ `query/coverage.py:56` — 질문 숫자 대조가 계획 JSON 부분 문자열(`n in text`): "2024-01-01 이후 … 위험등급 4 이상"에서 등급 조건이 빠져도 "4" ⊂ "2024" 로 재계획 안 됨.
- 중간 ✔ `actions/runner.py:367-371` — 승인 때 요청자의 **행 쓰기 정책**만 재검증. 타입 편집 권한(`editable`)은 다시 보지 않는다(`_check_rows` 는 정책 없으면 통과) — 미리보기 뒤 그룹에서 빠진 요청자 이름으로 실행된다.
- 중간 (보고) `chat/pipeline.py:305 vs 495` — 플래너 호출이 `protect` 보다 먼저라 트레이스 `llm_calls` 에 PII 원값(이름 등 패턴에 안 걸리는 값)이 남는다. `trace.plan` 은 마스킹돼 불일치.
- 중간 (보고) `chat/pipeline.py:587` — Function 경로는 조건 값만 `protect`, 결과 행(PII 속성 그룹 키)은 안 함. 문서 질문 경로(`:630-667`)는 `protect` 없음(불확실 — 의도일 수 있음).
- 낮음 (보고) `functions/binding.py:197-202` "최소/최대" 낱말이 파라미터 설명과 섞여 오탐(안전한 실패) · `llm/gateway.py:153` 응답 모양 오류(`IndexError`)가 `llm_unavailable` 이 아닌 내부 오류 · `graph/client.py:60` `match`+`$` 는 끝 줄바꿈 허용(`fullmatch` 권장, 악용 경로 미확인).
- 정리(낮음): `query/records.py:24 _AGG_LABEL` = `query/conditions.py:150 _AGG`, 숫자 추출 함수 `coverage.py`·`actions/params.py` 중복, 파라미터 → `PropertyDef` 변환 3곳 중복.
- 이상 없음 확인(보고): 유사도 없음, 값·키 바인드, 식별자 재확인, 재계획 1회, `failed`≠`empty`, SDK 없음, 모델 ID 하드코딩 없음, 알림 아웃박스, `{name}` 치환, `mask_contact`, `_AGG_WORDS` 에 "합"·"최고" 없음.

### security·api·objects·sync·graph·db·jobs·notify·tracing
- 중간 (보고) `security/api_keys.py:92` — `last_used_at` 갱신이 요청 트랜잭션 안 행 잠금 → `/public/query` 동시 요청이 LLM 파이프라인 끝까지 직렬화·연결 풀 점유.
- 중간 (보고, 의도일 수 있음) `api/eval.py:335`·`evaluation/golden.py:232` — builder 가 전체 사용자 피드백(질문·답)을 보고, 골든셋 `roles` 에 아무 타입이나 적어 운영 DB 평가로 권한 밖 값을 볼 수 있다.
- 중간 (보고, 조건부: 워커 둘 이상) `graph/reconcile.py:95,137` rebuild 의 `upto=max(id)` 가 그 사이 커밋된 이벤트를 처리 완료로 표시, 투영기 lock 미사용 · `jobs/queue.py:26,91` 하트비트 없는 30분 stale 회수 + `complete`/`fail` 가 `locked_by` 미확인.
- 낮음 (보고): `sync/mapping.py:139,185` 변환 오류 메시지에 원천 원값(PII 포함 가능)이 `sync_run.error` 로 · `security/secrets.py:48` modeler 가 `file:` 임의 경로 존재 확인 가능, YAML 오류 500 · `api/auth.py:81` 로그인 실패 감사에 입력 username 원문(비밀번호 오입력 시 영구 기록) · acknowledge 가 남의 타입 충돌에 409/404 를 갈라 존재를 흘림.
- 정리·문서(낮음): `main.py:118 version="0.1.0"` 하드코딩(공개 API 는 `app_version()`) · 라우터의 업무 규칙(`eval.py:364`, `sources.py:96,133`) · `data_source.kind` 가 oracle·mysql·csv 를 받지만 커넥터는 postgres 뿐 · `rbac.can_decide_action` docstring 과 `allow_self` 동작 불일치 · 소유권 판정이 라우터에(`workshop.py:248`, `chat.py:94`).
- 이상 없음 확인(보고): `session_scope` 만, `_OBJECTS` 경유 읽기, neo4j import 한 곳, 노드 속성 제한, 동기화 전체 실패, 아웃박스 같은 트랜잭션, healthz/readyz, 로그인 잠금, 보안 헤더, `URL.create`, 공개 API Bearer·해시·`has_scope`. 인증 없는 라우트는 의도된 7개뿐. 마이그레이션 0001→0024 선형·downgrade 있음.

### documents·workshop·adoption·evaluation·explorer·ontology + tests
- 중간 ✔ `documents/links.py:142-149` — 다시 찾기의 오래된 후보 삭제가 타입 단위만 보고 행 정책은 안 봄 → 지역 A 만 보는 사람이 다시 찾으면 다른 사람이 찾아 둔 지역 B 후보가 지워진다.
- 중간 ✔ `evaluation/targets.py:132-139` vs `adoption/pilot.py:67-77` — "마지막 실제 실행" 정의가 다르다(targets: `metrics IS NOT NULL` + `limit 20` 후 파이썬에서 replay 제외 / pilot: SQL 에서 replay 제외, 둘 다 없음). CLAUDE.md 는 같아야 한다고 함. 최근 20건이 모두 재생이면 목표는 "측정 없음", 판단 패널은 옛 실행.
- 중간 (보고) `evaluation/runner.py:113-130,251` — DB 그룹 이름을 `test_role` 로 쓰는 문항이 속성 숨김·행 정책 없이 돈다(독스트링과 불일치).
- 중간 (보고, 빈도 불확실) `ontology/versioning.py:278-282` — draft 편집이 잠금 없이 상태를 읽어, 게시와 겹치면 게시본 행을 고칠 수 있다(트리거 방어 없음).
- 중간 (보고) `documents/extract.py:187-198` — 20MB PDF 를 async 요청 안에서 동기 파싱(워커 1개 → 앱 전체 정지 가능), 쪽 수 제한 없음, `PdfReadError` 외 예외는 500. `documents/matching.py:294-299` O(H²) 동기 루프.
- 낮음 (보고): `workshop/review.py:77-81` 같은 payload 를 보내면 근거 확인 없이 `edited` · `workshop/demo.py:92,107` 머리글 공백 다듬기와 값 조회 키 불일치(adoption.seeds 검사에도 쓰임) · `workshop/merge.py` 판정이 `publish` 와 다름 · `adoption/store.py:312-315` 다른 도입에 이어진 인터뷰를 확인 없이 옮김 · `adoption/seeds.py:339` 머리글 `split(",")` · `evaluation/gate.py:119` `skip` 이 불변식도 건너뛸 수 있음(현재 호출부는 p95 만).
- 정리(낮음): `adoption/send.py:277` 안 쓰는 `users` · `neo4j` 픽스처 중복(`test_chat.py:51`=`test_sync_graph.py:278`) · `test_admin_api.py:263-288` 전역 `ops_target` 복원이 `finally` 밖(순서 의존 위험).

## 3. frontend
- 중간 (보고) `features/chat/ChatPage.tsx:134-138` — 답을 받는 중 대화 목록 이동이 막히지 않아, 보내던 턴이 다른 대화 아래 그려지고 `done` 때 원래 대화로 끌려간다.
- 중간 (보고) `features/explorer/ExplorerPage.tsx:131-162` — `grow`/`open` 에 취소·순서 장치 없음, 늦게 끝난 A 가 B 그래프를 덮어씀.
- 중간 ✔ `features/actions/ActionsPage.tsx:202` — `decide.data ?? run` 이 한 번 결정한 뒤 새로 받은 `run` 을 영구히 가림(남이 롤백해도 "실행됨").
- 중간 (보고) `features/admin/AdminPage.tsx:398-404` — 계정 정지가 확인 없이 한 번에(세션도 끊김). 역할 이름이 `ko.roles` 를 거치지 않음.
- 중간 (보고, 불확실) `styles.css:456` — 표 가로 스크롤 규칙이 ≤720px 에만 → 768 폭에서 열 많은 표(사용자·골든·감사)가 화면 전체를 밀 수 있음.
- 낮음 (보고): `ConflictsPanel.tsx:95-108` 두 번째 행 동작("편집 해제")이 `RowMenu` 밖 · 하드코딩 한국어 9곳(`VersionsPage.tsx:40-43`, `ObjectTypeCard.tsx:101`, `SourcesPage.tsx:260,467` 등) · `PageHeader` 안 쓰는 화면 4곳(`EngagementPage`, `SheetPage`, `SessionPage`, `DemoPage`) · 색 리터럴(`styles.css:269,274-276,530,539`, 다크 `--danger` 위 흰 글자 대비 약 2.6:1) · 정의 안 된 토큰 `var(--text, inherit)`(`:348`) · `VoiceButton.tsx` 언마운트 시 `stop()` 없음 · 대화상자 안 `confirmDialog` 의 z-index/Esc 충돌(현재 호출처 없음) · 로그인 뒤 복귀 주소가 쿼리를 잃음(`app/auth.tsx:40`) · `api/sse.ts:51-65` 끝 블록 버림 · `.schema-panel{width:440px}` 1100~1199px 에서 캔버스 축소.
- 정리(낮음): 안 쓰는 i18n 키 10개(`admin.addUser`·`permissionsHint`(Phase 14 이전 설명)·`latency`, `ontology.objectTypes` 등) · 중복 CSS(`tr.selected-row td` 3번, `td.actions` 2번) · 파일 있는 폴더의 `.gitkeep` 4개.
- 문서(낮음): 사용자 매뉴얼 3.4 "약 1000px 미만" ↔ 실제 900px(`styles.css:217`) · 3.2 역할별 메뉴 표에 "도입" 행 없음.
- 보안: 문제 없음(`dangerouslySetInnerHTML`·외부 URL·CDN 없음, localStorage 는 화면 설정만).

## 4. deploy·deployer·devconsole·opsjobs·scripts·config
- 중간 (보고) `deployer/.../bundles.py:180` ↔ `ontobotctl:96,107-110` — 서명 밖 파일 검사가 `find -type f` 라 심볼릭 링크를 건너뛰고, 이미지 적재는 링크를 따라감 → 반입 폴더에 쓸 수 있는 사람이 서명 없는 이미지를 적재할 수 있다.
- 중간 (보고, 불확실 — 대상 OS 미실행) `install-host.ps1:183-185` + deployer `api.py:108`·`auth.py:65` — NAT WSL portproxy 뒤에서는 모든 접속이 같은 주소로 보여 `-AllowCidrs` 예시가 전원 403, 접속 주소 잠금이 관리자 전원 공유.
- 중간 (보고) `devconsole/.../envinfo.py:48` — 모델 비교가 `:latest` 를 처리 안 함(`bge-m3` vs `bge-m3:latest`) → 개발 콘솔 eval 거부. `ontobotctl:220` 은 처리함.
- 중간 (보고) `INSTALL.md:89`·`ontobotctl:213`·`app.env.example:3` — llm.yaml 변경 뒤 `docker compose up -d` 만 안내(바인드 마운트라 재생성 안 됨, restart 필요). 안내하는 "배포 콘솔의 앱 재시작" 작업은 없다.
- 중간 (보고) `ontobotctl:331` — WSL `/usr/local/bin/ontobotctl` 이 install 때만 깔리고 upgrade·deployer-update 가 갱신 안 함 → 매일 백업 타이머·비상 롤백 경로가 옛 절차(#1 을 고쳐도 반영 안 됨).
- 중간 (보고) 종료 코드 2 가 "준비 확인 실패"와 `set -e` 로 새어 나온 tar 오류를 겸함(`ontobotctl:18,115`, `install-host.ps1:168` 은 `-eq 1` 만 실패).
- 낮음 (보고): `compose.dev.yaml`·`compose.test.yaml` 의 `pgvector/pgvector:pg18` 등이 `images.lock` 밖·다이제스트 없음 · deployer `audit`/`status` 호출에 `--non-interactive`(audit 은 `--json` 도) 없음 · deployer 세션이 계정 상태를 다시 안 봄 · `config/*.yaml` 이 `.gitattributes` 밖(CRLF 로 이미지에 들어감), compose·Dockerfile 작업 트리 CRLF(`core.autocrlf=true`) · `deploy/env.example:2,21-24` 7688·ADR-0007 낡음 · INSTALL.md 준비물에 `bge-m3` 없음(`build_bundle.py:95` 에서 멈춤).
- 정리(낮음): `.gitignore:25`·`.dockerignore:20` 의 `deploy/offline/out` 없는 경로 · Makefile `.PHONY`/대상이 task 일부만 · devconsole `_host_ok` docstring(포트)과 동작 불일치 · 작업 로그 API·`read_env`·guard 미들웨어가 deployer/devconsole 중복(opsjobs 후보) · devconsole `git.py:19`·`github.py:14` 가 사람의 커밋·PR 에 Claude 공동 작성자 줄을 기본으로 붙임.
- 이상 없음 확인(보고): ps1 BOM·`${var}`·`Out-Host`, deployer 가 ontobot 미import, zip 해제 경로 검사, initdb builtin C.UTF-8, `--workers 1`, `shell=True` 없음, `.env` 무시.

## 5. docs·domain-packs·루트 문서
- 높음 ✔ `README.md:5-10,44,56` — "PRD v0.4 / TRD v0.2 / 현재 단계: Phase 2 완료", `spike_plan.py --models qwen3:8b`, "test-int … .env 의 PostgreSQL 이 필요" — 모두 낡음(현재 TRD v1.4·Phase 22·gemma4:e4b·compose.test).
- 중간 ✔ `CLAUDE.md:163` "골든 16문항" ↔ golden.yaml 50문항(spike_plan 은 test_role·fault 를 빼 38문항).
- 중간 (보고) `CLAUDE.md` 아키텍처 트리에 `db/`·`tracing/`·`features.py`·`health.py`·`main.py`·`config.py` 와 다수 모듈(`security/{admin,api_keys,audit_chain}`, `chat/{stream,context,history}` 등) 없음(반대 방향 오류는 없음). `CLAUDE.md:84` `Start-Service neo4j-ontobot-test` 는 컨테이너 전환 전 방식.
- 중간 (보고) TRD 22절 개정 이력 순서가 뒤섞임(누락은 없음), "작성일" 칸이 v0.3 일자, 머리글 "기반 PRD v0.5"(PRD 는 v0.6), 21절 ADR 표에 0010·0011 없음·순서 불규칙.
- 중간 (보고) 계획 문서: adoption 계획 제목 "초안"·상태 "착수(Phase 20)"(본문은 22 완료), v1 계획 진행 표가 14c 에서 끝남·"Phase 13 진행" 행 미종결·없어진 `-Mode Upgrade` 참조.
- 낮음 (보고): 고아 매뉴얼 사진 8장(capture 스크립트는 아직 찍음), 동일 해시 사진 28그룹 33장(0.6MB), 참조 없는 `docs/adr/data` 측정 파일 7개, `docs/prd/prd.v0.md` 옛 초안, `prd-review.md:3` 옛 파일명, ASCII 아닌 파일명 7개, CLAUDE.md 에 없는 task(`sync`·`test-up`·`build`·`dev-down`).
- 확인됨: md 122개 상대 링크·이미지 참조 깨짐 0, 매뉴얼 36장 ↔ `adoption/sheets.py` 16절 1:1, ADR 0001~0016 번호 빈칸·중복 없음.
- domain-packs/sample: 어긋남 없음(seed 머리글 ↔ ontology, golden 50문항 id·action 파라미터·대상 pk, doc_queries 34문항 파일, cassette 282KB).

## 6. 저장소 크기
추적 파일 약 87MB 중 docs 83MB(docx·pdf 4개 51MB, png 935장 30MB). git 팩 137MiB — 매뉴얼 산출물을 커밋에서 빼고(`dist/manual/` 로) 배포 때만 만드는 편이 이력 증가를 멈춘다(이미 쌓인 이력은 history 재작성 없이는 줄지 않는다).
