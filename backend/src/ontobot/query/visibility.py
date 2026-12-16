"""(타입, pk, 속성) 단위로 "이 사람이 볼(편집할) 수 있는가"(Phase 14b 권한의 개별 객체 판정).

검색·질의가 아닌 화면(편집 충돌·Action 실행 기록·편집 해제)도 질의와 **같은** 권한을 따라야 한다 —
타입 권한만 보면 숨긴 속성 값과 행 정책 밖 객체가 그대로 보였다(점검 2026-12-16).

- 읽기: 타입 읽기 + 읽기 행 정책 + 속성이 숨겨지지 않음.
- 편집: 위 읽기에 더해 타입 편집 + 쓰기 행 정책.

판정 재료는 ``rbac.access`` 의 결과뿐이고, 행 정책은 ``check_scopes``(잘못된 정책은 닫힌 쪽)
→ ``in_scope`` 로만 본다(질의 컴파일러와 같은 경로).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from ontobot.ontology.models import OntologyDocument
from ontobot.query.executor import in_scope
from ontobot.query.validator import check_scopes
from ontobot.security.rbac import Access

Key = tuple[str, str]  # (타입, pk)


async def visible_keys(
    db: AsyncSession,
    doc: OntologyDocument,
    access: Access,
    keys: Iterable[Key],
    *,
    write: bool = False,
) -> set[Key]:
    """``keys`` 중 볼(``write`` 면 편집할) 수 있는 (타입, pk). ``doc`` 은 숨김 전 게시 문서다."""
    by_type: dict[str, set[str]] = defaultdict(set)
    for t, pk in keys:
        if t in access.readable and (not write or t in access.editable):
            by_type[t].add(pk)
    out: set[Key] = set()
    for t, pks in by_type.items():
        ta = access.of(t)
        allowed = set(pks)
        for policies in (ta.read_rows, ta.write_rows if write else None):
            if policies is None or not allowed:
                continue
            scope = check_scopes(doc, {t: policies})[t]
            allowed &= await in_scope(db, t, sorted(allowed), scope)
        out.update((t, pk) for pk in allowed)
    return out


def property_visible(access: Access, object_type: str, prop: str) -> bool:
    """속성이 이 사람에게 숨겨지지 않았는가."""
    return prop not in access.of(object_type).hidden
