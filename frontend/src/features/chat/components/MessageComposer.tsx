"use client";

import { type FormEvent, type KeyboardEvent, useState } from "react";

import styles from "./MessageComposer.module.css";

interface MessageComposerProps {
  onSend: (content: string) => void;
  disabled?: boolean;
}

/** Enter sends; Shift+Enter inserts a new line. */
export function MessageComposer({ onSend, disabled = false }: MessageComposerProps) {
  const [draft, setDraft] = useState("");
  const content = draft.trim();
  const canSend = content.length > 0 && !disabled;

  function submit() {
    if (!canSend) return;
    onSend(content);
    setDraft("");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <label htmlFor="message-input" className={styles.visuallyHidden}>
        Mensaje para el tutor
      </label>
      <textarea
        id="message-input"
        name="message"
        className={styles.input}
        rows={1}
        placeholder="Escribe en inglés o en español…"
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={handleKeyDown}
        autoComplete="off"
      />
      <button type="submit" className={styles.send} disabled={!canSend} aria-label="Enviar mensaje">
        <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18">
          <path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2" />
        </svg>
      </button>
    </form>
  );
}
