import Link from "next/link";

import type { ConversationGroup } from "../groupConversations";
import styles from "./ConversationList.module.css";

export type ConversationListState =
  { kind: "loading" } | { kind: "error" } | { kind: "loaded"; groups: ConversationGroup[] };

interface ConversationListProps {
  state: ConversationListState;
  activeId: string | null;
  onNavigate?: () => void;
}

export function ConversationList({ state, activeId, onNavigate }: ConversationListProps) {
  if (state.kind === "loading") {
    return <p className={styles.notice}>Cargando conversaciones…</p>;
  }
  if (state.kind === "error") {
    return <p className={styles.notice}>No se pudo cargar el historial.</p>;
  }
  if (state.groups.length === 0) {
    return <p className={styles.notice}>Aún no tienes conversaciones.</p>;
  }

  return (
    <div className={styles.groups}>
      {state.groups.map((group, index) => (
        <section key={group.label} aria-labelledby={`conversation-group-${index}`}>
          <h2 id={`conversation-group-${index}`} className={styles.groupLabel}>
            {group.label}
          </h2>
          <ul className={styles.list}>
            {group.conversations.map((conversation) => {
              const active = conversation.id === activeId;
              return (
                <li key={conversation.id}>
                  <Link
                    href={`/chat/${conversation.id}`}
                    className={styles.link}
                    aria-current={active ? "page" : undefined}
                    onClick={onNavigate}
                  >
                    {conversation.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}
