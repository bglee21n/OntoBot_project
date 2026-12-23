// 비밀번호 변경 대화상자 — 관리자의 재설정(관리 → 사용자)과 본인의 변경(사용자 메뉴)이 함께 쓴다.
// 본인 변경만 현재 비밀번호를 묻는다. 길이 규칙의 정본은 서버(weak_password)다.
import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useId, useState } from "react";

import { ko } from "../i18n/ko";
import { Dialog, DialogActions } from "./Dialog";
import { ErrorBox } from "./ErrorBox";
import { toast } from "./feedback";

const t = ko.password;

export function PasswordDialog({
  title,
  note,
  askCurrent = false,
  save,
  onClose,
}: {
  title: string;
  note: string;
  askCurrent?: boolean;
  save: (next: string, current: string) => Promise<void>;
  onClose: () => void;
}) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const mismatchId = useId();
  const mismatch = again !== "" && next !== again;
  const change = useMutation({
    mutationFn: () => save(next, current),
    onSuccess: () => {
      toast(t.changed);
      onClose();
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (next === again) change.mutate();
  };
  return (
    <Dialog title={title} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <p className="muted">{note}</p>
        {askCurrent && (
          <label>
            {t.current}
            <input
              type="password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              autoComplete="current-password"
              maxLength={256}
              required
            />
          </label>
        )}
        <label>
          {t.next}
          <input
            type="password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            autoComplete="new-password"
            maxLength={256}
            required
          />
        </label>
        <label>
          {t.again}
          <input
            type="password"
            value={again}
            onChange={(e) => setAgain(e.target.value)}
            autoComplete="new-password"
            maxLength={256}
            aria-invalid={mismatch}
            aria-describedby={mismatch ? mismatchId : undefined}
            required
          />
        </label>
        {mismatch && (
          <p id={mismatchId} className="error-text" role="alert">
            {t.mismatch}
          </p>
        )}
        {change.isError && <ErrorBox error={change.error} />}
        <DialogActions onCancel={onClose} pending={change.isPending} disabled={mismatch} submitLabel={t.submit} />
      </form>
    </Dialog>
  );
}
