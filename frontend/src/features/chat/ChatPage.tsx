import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, type KeyboardEvent, useState } from "react";
import { NavLink, useNavigate, useParams } from "react-router-dom";

import { api } from "../../api/client";
import { type ChatEvent, streamChat } from "../../api/sse";
import type { ActionPreviewData, CitationData, ConversationOut, MessageOut } from "../../api/types";
import { ErrorBox } from "../../components/ErrorBox";
import { ko } from "../../i18n/ko";
import { ActionProposal } from "./ActionProposal";
import { FeedbackButtons } from "./Feedback";
import { AnswerView, ObjectCardPanel, type Selection, type Status } from "./AnswerView";
import { PageHeader } from "../../components/page";

const t = ko.chat;

/** 보내는 중인 한 턴. 답변 본문은 서버가 대조를 마친 뒤 한 번에 온다(TRD 8.3). */
interface Pending {
  // 보낸 대화(새 대화면 null). 다른 대화로 옮기면 끝난 턴은 그리지 않는다.
  conversation: number | null;
  question: string;
  stage: string | null;
  conditions: string | null;
  graphAsOf: string | null;
  answer: { text: string; status: Status; grade: number | null } | null;
  citations: CitationData[];
  // Action 요청 말 — 조회 답이 아니다(등급 없음).
  action: ActionPreviewData | null;
  error: { reason: string; message: string } | null;
}

function apply(p: Pending, e: ChatEvent): Pending {
  switch (e.event) {
    case "stage":
      return { ...p, stage: e.data.stage };
    case "conditions":
      return { ...p, conditions: e.data.text, graphAsOf: e.data.graph_as_of };
    case "answer":
      return { ...p, stage: null, answer: { text: e.data.text, status: "ok", grade: null } };
    case "citations":
      return { ...p, citations: e.data };
    case "grade":
      return p.answer
        ? { ...p, answer: { ...p.answer, status: e.data.status, grade: e.data.grade ?? null } }
        : p;
    case "action_preview":
      return { ...p, stage: null, action: e.data };
    case "error":
      return { ...p, stage: null, error: { reason: e.data.reason, message: e.data.message } };
    default:
      return p;
  }
}

export function ChatPage() {
  const { conversationId } = useParams();
  const current = conversationId ? Number(conversationId) : null;
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [question, setQuestion] = useState("");
  // pending = 화면에 그리는 마지막 턴, sending = 스트림을 받는 중. 둘을 나눠야 done 없이 끝난 턴(서버
  // 내부 오류)을 오류와 함께 보여 주면서도 입력을 다시 연다 — 한때 pending 하나로 입력까지 잠가, 오류
  // 한 번이면 화면을 떠나기 전까지 질문할 수 없었다.
  const [pending, setPending] = useState<Pending | null>(null);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<unknown>(null);
  const [selected, setSelected] = useState<Selection | null>(null);

  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: () => api.get<ConversationOut[]>("/conversations"),
  });
  const messages = useQuery({
    queryKey: ["conversations", current, "messages"],
    queryFn: () => api.get<MessageOut[]>(`/conversations/${current}/messages`),
    enabled: current !== null,
  });

  async function send(e?: FormEvent) {
    e?.preventDefault();
    const q = question.trim();
    if (!q || sending) {
      return;
    }
    setSendError(null);
    setSelected(null);
    let turn: Pending = {
      conversation: current,
      question: q,
      stage: null,
      conditions: null,
      graphAsOf: null,
      answer: null,
      citations: [],
      action: null,
      error: null,
    };
    setPending(turn);
    setSending(true);
    setQuestion("");
    let doneConversation: number | null = null;
    try {
      await streamChat({ question: q, conversation_id: current }, (ev) => {
        if (ev.event === "done") {
          doneConversation = ev.data.conversation_id;
        }
        turn = apply(turn, ev);
        setPending(turn);
      });
      if (doneConversation !== null) {
        await qc.invalidateQueries({ queryKey: ["conversations"] });
        if (doneConversation !== current) {
          navigate(`/chat/${doneConversation}`);
        }
        setPending(null);
      } else {
        // done 없이 끝났으면(서버 내부 오류) 보내던 턴을 오류와 함께 남긴다. 오류 이벤트도 없이
        // 끊겼으면 "만드는 중"으로 멈춰 보이지 않게 끊겼다고 적는다. 대화 목록은 새로 받는다 —
        // 서버가 대화를 만든 뒤 실패했을 수 있다.
        if (!turn.error && !turn.answer && !turn.action) {
          turn = { ...turn, stage: null, error: { reason: "internal_error", message: t.streamEnded } };
          setPending(turn);
        }
        void qc.invalidateQueries({ queryKey: ["conversations"] });
      }
    } catch (err) {
      setSendError(err);
      setPending(null);
      setQuestion(q);
    } finally {
      setSending(false);
    }
  }

  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void send();
    }
  }

  const history = current !== null ? (messages.data ?? []) : [];
  // 끝난 턴은 보낸 대화에서만 그린다(받는 중인 턴은 언제나).
  const shown = pending && (sending || pending.conversation === current) ? pending : null;

  return (
    <section className="chat">
      <nav className="chat-list" aria-label={t.conversations}>
        <button type="button" onClick={() => navigate("/chat")} disabled={sending}>
          {t.newConversation}
        </button>
        {conversations.isError && <ErrorBox error={conversations.error} />}
        {conversations.data?.length === 0 && <p className="muted">{t.noConversations}</p>}
        {conversations.data?.map((c) => (
          // 답을 받는 중에는 다른 대화로 옮기지 않는다 — 받던 턴이 다른 대화 아래 그려지고 끝날 때
          // 원래 대화로 끌려갔다(새 대화 단추와 같다).
          <NavLink
            key={c.id}
            to={`/chat/${c.id}`}
            title={c.title ?? ""}
            aria-disabled={sending || undefined}
            className={({ isActive }) => [isActive ? "active" : "", sending ? "disabled" : ""].join(" ").trim() || undefined}
            onClick={(e) => {
              if (sending) e.preventDefault();
            }}
          >
            {c.title || `#${c.id}`}
          </NavLink>
        ))}
      </nav>

      <div className="chat-thread">
        <PageHeader id="chat" title={t.title} />
        {messages.isError && <ErrorBox error={messages.error} />}
        {history.length === 0 && !shown && <p className="notice">{t.empty}</p>}
        {history.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="bubble-user">
              {m.content}
            </div>
          ) : m.status === "action_preview" && m.meta?.action ? (
            <ActionProposal key={m.id} data={m.meta.action} />
          ) : (
            <AnswerView
              key={m.id}
              status={m.status ?? "failed"}
              grade={m.grade}
              text={m.content}
              conditions={m.meta?.conditions ?? null}
              graphAsOf={m.meta?.graph_as_of ?? null}
              citations={m.meta?.citations ?? []}
              failureReason={m.meta?.failure_reason ?? null}
              selected={selected}
              onSelect={setSelected}
              feedback={
                m.status !== "not_query" && <FeedbackButtons messageId={m.id} rating={m.feedback ?? null} />
              }
            />
          ),
        )}
        {shown && <PendingTurn p={shown} selected={selected} onSelect={setSelected} />}
        {sendError !== null && <ErrorBox error={sendError} />}

        <form className="chat-input" onSubmit={send}>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={onKey}
            placeholder={t.placeholder}
            maxLength={1000}
            rows={2}
            disabled={sending}
            aria-label={t.placeholder}
          />
          <button type="submit" disabled={sending || !question.trim()}>
            {sending ? t.sending : t.send}
          </button>
        </form>
      </div>

      <div>
        {selected && <ObjectCardPanel selection={selected} onClose={() => setSelected(null)} />}
      </div>
    </section>
  );
}

function PendingTurn({
  p,
  selected,
  onSelect,
}: {
  p: Pending;
  selected: Selection | null;
  onSelect: (sel: Selection) => void;
}) {
  return (
    <>
      <div className="bubble-user">{p.question}</div>
      {p.action ? (
        <ActionProposal data={p.action} />
      ) : p.error ? (
        <AnswerView
          status="failed"
          grade={null}
          text={p.error.message}
          conditions={p.conditions}
          graphAsOf={p.graphAsOf}
          citations={[]}
          failureReason={p.error.reason}
          selected={selected}
          onSelect={onSelect}
        />
      ) : p.answer ? (
        <AnswerView
          status={p.answer.status}
          grade={p.answer.grade}
          text={p.answer.text}
          conditions={p.conditions}
          graphAsOf={p.graphAsOf}
          citations={p.citations}
          failureReason={null}
          selected={selected}
          onSelect={onSelect}
        />
      ) : (
        <div className="answer">
          {p.conditions && (
            <div className="conditions">
              {t.conditions}: {p.conditions}
            </div>
          )}
          <div className="stage">{p.stage ? t.stage[p.stage] : t.sending}</div>
        </div>
      )}
    </>
  );
}
