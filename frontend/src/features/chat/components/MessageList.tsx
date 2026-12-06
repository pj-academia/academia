import type { ChatMessage } from "@/lib/api/chat";

import styles from "./MessageList.module.css";

interface MessageListProps {
  messages: ChatMessage[];
  waitingForTutor: boolean;
}

const AUTHOR_LABEL = { student: "Tú", tutor: "Tutor" } as const;

export function MessageList({ messages, waitingForTutor }: MessageListProps) {
  return (
    <ol className={styles.list} role="log" aria-live="polite" aria-label="Mensajes">
      {messages.map((message) => (
        <li key={message.id} className={styles.item} data-role={message.role}>
          <span className={styles.author}>{AUTHOR_LABEL[message.role]}</span>
          <p className={styles.bubble} lang={message.role === "tutor" ? "en" : undefined}>
            {message.content}
          </p>
        </li>
      ))}
      {waitingForTutor && (
        <li className={styles.item} data-role="tutor">
          <span className={styles.author}>Tutor</span>
          <p className={`${styles.bubble} ${styles.typing}`}>Escribiendo…</p>
        </li>
      )}
    </ol>
  );
}
