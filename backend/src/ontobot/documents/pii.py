"""문서 청크 속 선언된 PII 값 찾기 — 문서 질문의 답변 호출·트레이스에서 가리려고(TRD 9.2).

문서에는 PII 선언이 없다. 그래도 청크 글에 **PII 제목**(사람 이름 같은, 제목 속성에
``pii_kind`` 가 있는 타입의 객체 제목)이 그대로 들어 있으면 그 값은 PII 다 — 조회 답과 같게
``LLMGateway.protect`` 로 알린다.
전화·메일·주민번호 같은 패턴은 게이트웨이가 이미 가린다(``security.pii``).

판정은 정확 포함뿐이다(유사도 없음, ``documents.matching`` 과 같은 NFC·최소 길이). 가리기는 넓을수록
안전하므로 보는 사람의 권한으로 거르지 않는다 — 찾은 값은 밖으로 내보내지 않고 가리는 데만 쓴다.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from ontobot.documents.matching import MIN_TITLE
from ontobot.objects.reader import iter_titles
from ontobot.ontology.models import OntologyDocument


async def mentioned_pii_titles(
    db: AsyncSession, doc: OntologyDocument, texts: Sequence[str]
) -> list[str]:
    """``texts`` 에 그대로 든 PII 제목."""
    bodies = [unicodedata.normalize("NFC", t) for t in texts if t]
    if not bodies:
        return []
    found: set[str] = set()
    for t in doc.object_types:
        prop = t.property(t.title_property)
        if prop is None or not prop.pii_kind:
            continue
        async for batch in iter_titles(db, t.api_name, t.title_property):
            for _, title in batch:
                if not title:
                    continue
                name = unicodedata.normalize("NFC", title)
                if len(name) >= MIN_TITLE and any(name in b for b in bodies):
                    found.add(title)
    return sorted(found)
