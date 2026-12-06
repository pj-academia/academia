"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";

import type { ChatMessage } from "@/lib/api/chat";

import styles from "./ChatView.module.css";
import { ChatWelcome } from "./ChatWelcome";
import { MessageComposer } from "./MessageComposer";
import { MessageList } from "./MessageList";

export type ChatViewState =
  | { kind: "loading" }
  | { kind: "not-found" }
  | { kind: "error" }
  | { kind: "ready"; messages: ChatMessage[]; waitingForTutor: boolean; sendFailed: boolean };

interface ChatViewProps {
  state: ChatViewState;
  onSend: (content: string) => void;
}

export function ChatView({ state, onSend }: ChatViewProps) {
  const endRef = useRef<HTMLDivElement>(null);
  const messageCount = state.kind === "ready" ? state.messages.length : 0;
  const waiting = state.kind === "ready" && state.waitingForTutor;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messageCount, waiting]);

  if (state.kind === "loading") {
    return <p className={styles.notice}>Cargando conversación…</p>;
  }
  if (state.kind === "not-found") {
    return (
      <div className={styles.notice}>
        <p>Esta conversación no existe o ya no está disponible.</p>
        <Link href="/chat">Empezar una conversación nueva</Link>
      </div>
    );
  }
  if (state.kind === "error") {
    return (
      <p className={styles.notice} role="alert">
        No se pudo cargar la conversación. Comprueba tu conexión y recarga la página.
      </p>
    );
  }

  const empty = state.messages.length === 0 && !state.waitingForTutor;

  return (
    <div className={styles.chat}>
      <div className={styles.scroll}>
        <div className={styles.column}>
          {empty ? (
            <ChatWelcome onPick={onSend} disabled={state.waitingForTutor} />
          ) : (
            <MessageList messages={state.messages} waitingForTutor={state.waitingForTutor} />
          )}
          <div ref={endRef} />
        </div>
      </div>
      <div className={styles.composer}>
        <div className={styles.column}>
          {state.sendFailed && (
            <p className={styles.error} role="alert">
              No se pudo enviar el mensaje. Inténtalo de nuevo.
            </p>
          )}
          <MessageComposer onSend={onSend} disabled={state.waitingForTutor} />
          <p className={styles.hint}>
            El tutor puede equivocarse. Pulsa Intro para enviar y Mayús+Intro para saltar de línea.
          </p>
        </div>
      </div>
    </div>
  );
}
