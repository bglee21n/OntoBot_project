"""답에 대한 피드백(PRD 5.6 P1, Phase 15).

사용자는 자기 대화의 답에만 좋아요·싫어요를 남긴다(같은 답에 다시 누르면 고친다). 의견은 마스킹해
저장한다. 싫어요는 골든 문항 후보다 — 옮기기는 ``evaluation.golden.promote_feedback`` 가 하고,
기대값은 사람이 적는다(피드백은 답이 틀렸다는 신호일 뿐 맞는 답을 모른다).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ontobot.chat import history
from ontobot.db.models.chat import Conversation, Feedback, Message, Trace
from ontobot.ontology import registry
from ontobot.ontology.models import OntologyDocument
from ontobot.security import audit, rbac
from ontobot.security.pii import mask_text

Rating = Literal["up", "down"]
FeedbackStatus = Literal["open", "promoted", "dismissed"]
LIST_LIMIT = 200


class MessageNotFound(Exception):
    pass


class FeedbackNotFound(Exception):
    pass


class AlreadyHandled(Exception):
    """이미 옮겼거나 넘긴 피드백이다."""


async def submit(
    db: AsyncSession, *, user_id: int, message_id: int, rating: Rating, comment: str | None
) -> Feedback:
    msg = await db.get(Message, message_id)
    conv = await db.get(Conversation, msg.conversation_id) if msg is not None else None
    if msg is None or conv is None or conv.user_id != user_id or msg.role != "assistant":
        # 남의 대화의 답은 없는 답과 같은 말로 거른다.
        raise MessageNotFound(message_id)
    text = mask_text(comment.strip()) if comment and comment.strip() else None
    fb = await db.scalar(
        select(Feedback).where(Feedback.message_id == message_id, Feedback.user_id == user_id)
    )
    if fb is None:
        fb = Feedback(message_id=message_id, user_id=user_id, rating=rating, comment=text)
        db.add(fb)
    else:
        fb.rating = rating
        fb.comment = text
    await db.flush()
    return fb


async def mine(db: AsyncSession, user_id: int, message_ids: list[int]) -> dict[int, str]:
    """메시지 id → 내가 남긴 평가."""
    if not message_ids:
        return {}
    rows = await db.execute(
        select(Feedback.message_id, Feedback.rating).where(
            Feedback.user_id == user_id, Feedback.message_id.in_(message_ids)
        )
    )
    return {m: r for m, r in rows.all()}


@dataclass(frozen=True)
class FeedbackView:
    id: int
    message_id: int
    rating: str
    comment: str | None
    status: str
    golden_item_id: int | None
    question: str | None
    answer: str
    answer_status: str | None
    grade: int | None
    conditions: str | None
    trace_id: int | None
    created_at: datetime


async def listing(
    db: AsyncSession, *, status: FeedbackStatus | None, rating: Rating | None, viewer_id: int
) -> list[FeedbackView]:
    """보는 사람의 데이터 권한으로 거른 피드백(``_visible_messages``). 걸러진 뒤라 ``LIST_LIMIT``
    보다 적게 올 수 있다."""
    q = (
        select(Feedback, Message)
        .join(Message, Message.id == Feedback.message_id)
        .order_by(Feedback.id.desc())
        .limit(LIST_LIMIT)
    )
    if status is not None:
        q = q.where(Feedback.status == status)
    if rating is not None:
        q = q.where(Feedback.rating == rating)
    rows = [(fb, msg) for fb, msg in (await db.execute(q)).all()]
    allowed = await _visible_messages(db, [msg for _, msg in rows], viewer_id)
    rows = [(fb, msg) for fb, msg in rows if msg.id in allowed]
    questions = await history.questions_for(db, [msg.id for _, msg in rows])
    return [
        FeedbackView(
            id=fb.id,
            message_id=fb.message_id,
            rating=fb.rating,
            comment=fb.comment,
            status=fb.status,
            golden_item_id=fb.golden_item_id,
            question=questions.get(msg.id),
            answer=msg.content,
            answer_status=msg.status,
            grade=msg.grade,
            conditions=(msg.meta or {}).get("conditions"),
            trace_id=msg.trace_id,
            created_at=fb.created_at,
        )
        for fb, msg in rows
    ]


def _plan_reads(
    record: dict[str, Any] | None, doc: OntologyDocument | None
) -> tuple[set[str], bool] | None:
    """트레이스의 계획 기록 → (읽은 객체 타입, 문서를 읽었는가). 모르는 모양이면 None. 순수 함수."""
    plan = (record or {}).get("plan")
    if not plan:
        return set(), False
    if not isinstance(plan, dict):
        return None
    if "document" in plan:
        return set(), True
    if "action" in plan:
        a = doc.action_type(str(plan["action"].get("action_type"))) if doc else None
        return ({a.target_type}, False) if a is not None else None
    if "function" in plan:
        f = doc.function(str(plan["function"].get("name"))) if doc else None
        if f is None:
            return None
        return {t for q in f.queries for t in (q.target, *(tr.to for tr in q.traverse))}, False
    if "target" in plan:
        types = {str(plan["target"])}
        types.update(str(t.get("to")) for t in plan.get("traverse") or [])
        types.update(str(r.get("type")) for r in plan.get("context_refs") or [])
        return types, False
    return None


async def _visible_messages(db: AsyncSession, msgs: list[Message], viewer_id: int) -> set[int]:
    """피드백에 실린 질문·답을 이 사람이 봐도 되는 메시지 id(점검 2026-12-16).

    답에는 질문한 사람의 권한으로 읽은 값이 있다 — 빌더라고 전부 보면 데이터 그룹을 건너뛴다.
    - 질문한 본인의 것, 데이터를 읽지 않은 답(계획 없음 — 인사·실패)은 보인다.
    - 조회·Function·Action 답은 계획이 읽은 타입을 모두 **제한 없이**(숨긴 속성·읽기 행 정책
      없이) 읽을 수 있어야 한다 — 질문한 사람이 더 넓게 봤을 수 있다.
    - 문서 답은 질문한 사람의 문서 그룹을 보는 사람도 모두 가져야 한다.
    판정할 수 없는 것(트레이스·계획을 모름)은 숨긴다(닫힌 쪽).
    """
    if not msgs:
        return set()
    asked = await db.execute(
        select(Message.id, Conversation.user_id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.id.in_([m.id for m in msgs]))
    )
    askers: dict[int, int] = {mid: uid for mid, uid in asked}
    trace_ids = [m.trace_id for m in msgs if m.trace_id is not None]
    plans: dict[int, dict[str, Any] | None] = {}
    if trace_ids:
        traced = await db.execute(select(Trace.id, Trace.plan).where(Trace.id.in_(trace_ids)))
        plans = {tid: plan for tid, plan in traced}
    schema = registry.current()
    doc = schema.document if schema is not None else None
    viewer = await rbac.access(db, viewer_id)
    viewer_docs = await rbac.document_groups(db, viewer_id)
    asker_docs: dict[int, frozenset[int]] = {}
    out: set[int] = set()
    for m in msgs:
        asker = askers.get(m.id)
        if asker == viewer_id:
            out.add(m.id)
            continue
        if m.trace_id is None or m.trace_id not in plans:
            if m.status in {"not_query", "failed"}:
                out.add(m.id)
            continue
        reads = _plan_reads(plans[m.trace_id], doc)
        if reads is None:
            continue
        types, documents = reads
        unrestricted = all(
            t in viewer.readable and not viewer.of(t).hidden and viewer.of(t).read_rows is None
            for t in types
        )
        if not unrestricted:
            continue
        if documents:
            if asker is None:
                continue
            if asker not in asker_docs:
                asker_docs[asker] = await rbac.document_groups(db, asker)
            if not asker_docs[asker] <= viewer_docs:
                continue
        out.add(m.id)
    return out


async def get_open(db: AsyncSession, feedback_id: int, viewer_id: int) -> Feedback:
    fb = await db.get(Feedback, feedback_id)
    msg = await db.get(Message, fb.message_id) if fb is not None else None
    if fb is None or msg is None or msg.id not in await _visible_messages(db, [msg], viewer_id):
        raise FeedbackNotFound(feedback_id)
    if fb.status != "open":
        raise AlreadyHandled(feedback_id)
    return fb


def mark(
    db: AsyncSession,
    fb: Feedback,
    status: FeedbackStatus,
    *,
    actor_id: int,
    golden_item_id: int | None = None,
) -> None:
    fb.status = status
    fb.golden_item_id = golden_item_id
    fb.handled_by = actor_id
    fb.handled_at = datetime.now(UTC)
    audit.record(
        db,
        audit.FEEDBACK_HANDLED,
        actor_id=actor_id,
        target=f"feedback:{fb.id}",
        payload={"status": status, "golden_item_id": golden_item_id},
    )


async def dismiss(db: AsyncSession, feedback_id: int, *, actor_id: int) -> Feedback:
    fb = await get_open(db, feedback_id, actor_id)
    mark(db, fb, "dismissed", actor_id=actor_id)
    await db.flush()
    return fb
