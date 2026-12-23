import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api } from "../../api/client";
import type { EvalRunDetail, EvalRunOut, GoldenSetDetail, GoldenSetOut } from "../../api/types";
import { ErrorBox } from "../../components/ErrorBox";
import { ko } from "../../i18n/ko";
import { FeedbackPanel } from "./FeedbackPanel";
import { ItemsTable } from "./ItemsTable";
import { RunView } from "./RunView";
import { Pager, usePaged } from "../../components/Pager";
import { formatDateTime } from "../../app/format";
import { EmptyState, PageHeader, useRowLink } from "../../components/page";
import { CreateDialogButton, DialogActions } from "../../components/Dialog";

const t = ko.eval;

export function EvalPage() {
  const params = useParams();
  const setId = params.setId ? Number(params.setId) : null;
  const runId = params.runId ? Number(params.runId) : null;
  const navigate = useNavigate();
  const qc = useQueryClient();

  const sets = useQuery({
    queryKey: ["golden-sets"],
    queryFn: () => api.get<GoldenSetOut[]>("/golden-sets"),
  });
  const detail = useQuery({
    queryKey: ["golden-sets", setId],
    queryFn: () => api.get<GoldenSetDetail>(`/golden-sets/${setId}`),
    enabled: setId !== null,
  });
  const runs = useQuery({
    queryKey: ["eval-runs", setId],
    queryFn: () => api.get<EvalRunOut[]>(`/eval-runs?golden_set_id=${setId}`),
    enabled: setId !== null,
    // 실행 중이면 진행을 따라간다.
    refetchInterval: (q) => (q.state.data?.some((r) => r.status === "running") ? 3000 : false),
  });
  const start = useMutation({
    mutationFn: () => api.post<EvalRunDetail>("/eval-runs", { golden_set_id: setId }),
    onSuccess: (run) => {
      void qc.invalidateQueries({ queryKey: ["eval-runs", setId] });
      navigate(`/eval/${setId}/runs/${run.id}`);
    },
  });

  const { rows: pagedRows, pager } = usePaged(runs.data);
  const rowLink = useRowLink();
  return (
    <section className="stack">
      <PageHeader
        id="eval"
        title={t.title}
        intro={t.intro}
        actions={<CreateDialogButton label={`+ ${t.newSet}`}>{(close) => <NewSetForm onCancel={close} />}</CreateDialogButton>}
      />
      <div className="eval">
        <aside className="stack">
          <h2>{t.sets}</h2>
          {sets.isError && <ErrorBox error={sets.error} />}
          {sets.data?.length === 0 && <EmptyState message={t.noSets} />}
          <nav className="chat-list">
            {sets.data?.map((gs) => (
              <Link key={gs.id} to={`/eval/${gs.id}`} className={gs.id === setId ? "active" : ""}>
                {gs.name} <span className="muted">({gs.items})</span>
              </Link>
            ))}
          </nav>
        </aside>

        <div className="stack">
          {setId === null && <EmptyState message={t.pickSet} />}
          {detail.isError && <ErrorBox error={detail.error} />}
          {detail.data && (
            <>
              <div className="row">
                <h2>{detail.data.name}</h2>
                <span className="spacer" />
                <span className="muted">{t.runHint}</span>
                <button
                  type="button"
                  disabled={start.isPending || detail.data.items === 0}
                  onClick={() => start.mutate()}
                >
                  {t.run}
                </button>
              </div>
              {start.isError && <ErrorBox error={start.error} />}

              <h3>{t.runs}</h3>
              {runs.data?.length === 0 && <EmptyState message={t.noRuns} />}
              {runs.data && runs.data.length > 0 && (
                <>
                <table>
                  <thead>
                    <tr>
                      <th className="num">id</th>
                      <th>{ko.admin.ts}</th>
                      <th>{t.model}</th>
                      <th>{ko.admin.status}</th>
                      <th className="num">{t.accuracy}</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {pagedRows.map((r) => (
                      <tr key={r.id} className={r.id === runId ? "row-link selected-row" : "row-link"} onClick={rowLink(`/eval/${setId}/runs/${r.id}`)}>
                        <td className="num">{r.id}</td>
                        <td className="nowrap">{formatDateTime(r.started_at)}</td>
                        <td>{modelOf(r)}</td>
                        <td>
                          <span className={`badge ${r.status}`}>{t.runStatus[r.status]}</span>{" "}
                          {r.gate_passed !== null && (
                            <span className={`badge ${r.gate_passed ? "succeeded" : "failed"}`}>
                              {r.gate_passed ? t.gatePassed : t.gateFailed}
                            </span>
                          )}
                        </td>
                        <td className="num">{pct(r.metrics?.accuracy)}</td>
                        <td className="actions">
                          <Link to={`/eval/${setId}/runs/${r.id}`}>{t.open}</Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <Pager pager={pager} />
                </>
              )}
              {runId !== null && <RunView runId={runId} />}

              <h3>
                {t.items} <span className="muted">({detail.data.items})</span>
              </h3>
              <ItemsTable set={detail.data} />
              <FeedbackPanel set={detail.data} />
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function NewSetForm({ onCancel }: { onCancel: () => void }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const create = useMutation({
    mutationFn: () => api.post<GoldenSetOut>("/golden-sets", { name: name.trim() }),
    onSuccess: (gs) => {
      void qc.invalidateQueries({ queryKey: ["golden-sets"] });
      onCancel();
      navigate(`/eval/${gs.id}`);
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim()) create.mutate();
  };
  return (
    <form className="stack" onSubmit={submit}>
      <label>
        {t.setName}
        <input value={name} maxLength={128} onChange={(e) => setName(e.target.value)} required />
      </label>
      {create.isError && <ErrorBox error={create.error} />}
      <DialogActions onCancel={onCancel} pending={create.isPending} disabled={!name.trim()} submitLabel={t.create} />
    </form>
  );
}

function modelOf(r: EvalRunOut): string {
  const roles = (r.llm_config.roles ?? {}) as Record<string, { model?: string }>;
  const models = new Set(Object.values(roles).map((x) => x.model ?? "?"));
  const mode = typeof r.llm_config.mode === "string" && r.llm_config.mode !== "live" ? ` · ${r.llm_config.mode}` : "";
  return [...models].join(", ") + mode;
}

export function pct(v: unknown): string {
  return typeof v === "number" ? `${(v * 100).toFixed(1)}%` : "—";
}
