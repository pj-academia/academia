"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";

import { type ConversationSummary, listConversations } from "@/lib/api/chat";

type ConversationsStatus = "loading" | "error" | "loaded";

interface ConversationsContextValue {
  status: ConversationsStatus;
  conversations: ConversationSummary[];
  /** Reload the list, e.g. after a message creates or updates a conversation. */
  refresh: () => Promise<void>;
}

const ConversationsContext = createContext<ConversationsContextValue | null>(null);

/** Shares the conversation history between the sidebar and the chat. */
export function ConversationsProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ConversationsStatus>("loading");
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);

  const refresh = useCallback(async () => {
    try {
      setConversations(await listConversations());
      setStatus("loaded");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    let active = true;
    listConversations()
      .then((items) => {
        if (!active) return;
        setConversations(items);
        setStatus("loaded");
      })
      .catch(() => active && setStatus("error"));
    return () => {
      active = false;
    };
  }, []);

  return (
    <ConversationsContext value={{ status, conversations, refresh }}>
      {children}
    </ConversationsContext>
  );
}

export function useConversations(): ConversationsContextValue {
  const value = useContext(ConversationsContext);
  if (!value) {
    throw new Error("useConversations must be used inside <ConversationsProvider>");
  }
  return value;
}
