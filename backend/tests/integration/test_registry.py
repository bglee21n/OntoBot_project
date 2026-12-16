"""게시 버전 캐시 — 다른 프로세스(API)가 게시한 새 버전을 워커가 본다.

워커는 기동 때 읽은 게시본을 들고 있다가, 게시가 API 에서 일어나도 소식을 받지 못했다.
그래서 게시 직후 동기화가 "게시 버전에 객체 타입이 없다"로 실패했다(매뉴얼 촬영에서 실측).
``registry.fresh`` 가 게시 버전 id 를 DB 에서 확인한다.
"""

from __future__ import annotations

import pytest

from ontobot.db.session import session_scope
from ontobot.jobs import handlers
from ontobot.ontology import registry, versioning

pytestmark = pytest.mark.integration


async def _republish_elsewhere() -> int:
    """지금 게시본과 같은 내용의 새 버전을 게시하되 캐시는 건드리지 않는다(다른 프로세스의 게시)."""
    async with session_scope() as db:
        published = await versioning.published_version_id(db)
        assert published is not None
        doc = versioning.to_document(await versioning.get_version(db, published))
        draft = await versioning.create_draft(db, actor_id=None, parent_id=published)
        await versioning.replace_document(db, draft.id, doc, actor_id=None)
        await versioning.publish(db, draft.id, actor_id=None)
        await db.commit()
        return draft.id


async def test_fresh_keeps_cache_while_version_is_unchanged(sample_published: None) -> None:
    async with session_scope() as db:
        loaded = await registry.reload(db)
        again = await registry.fresh(db)
    assert loaded is not None
    assert again is loaded  # 같은 버전이면 다시 읽지 않는다


async def test_fresh_picks_up_version_published_by_another_process(
    sample_published: None,
) -> None:
    async with session_scope() as db:
        stale = await registry.reload(db)
    assert stale is not None

    new_id = await _republish_elsewhere()
    assert registry.current() is stale  # 캐시만 보면 옛 게시본이다 — 고치기 전 워커의 상태

    async with session_scope() as db:
        seen = await registry.fresh(db)
    assert seen is not None
    assert seen.version_id == new_id
    assert registry.current() is seen


async def test_worker_job_schema_follows_new_publish(sample_published: None) -> None:
    """작업 처리기(그래프 재구축·대사)가 쓰는 게시본도 새 버전이다."""
    async with session_scope() as db:
        await registry.reload(db)
    new_id = await _republish_elsewhere()

    schema = await handlers._schema()
    assert schema.version_id == new_id
