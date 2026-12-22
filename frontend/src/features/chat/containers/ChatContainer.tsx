"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { type ChatMessage, getConversation, sendMessage } from "@/lib/api/chat";
import { ApiError } from "@/lib/api/client";

import { ChatView, type ChatViewState } from "../components/ChatView";
import { useConversations } from "./ConversationsProvider";

type LoadStatus = "loading" | "ready" | "not-found" | "error";

/**
 * When the first message creates a conversation we navigate from /chat to /chat/{id}, which
 * mounts a new container. This hand-off passes the messages along so the new page does not
 * reload what is already on screen.
 */
let handoff: { conversationId: string; messages: ChatMessage[] } | null = null;

function takeHandoff(conversationId: string | null): ChatMessage[] | null {
  if (!conversationId || handoff?.conversationId !== conversationId) return null;
  const { messages } = handoff;
  handoff = null;
  return messages;
}

/** Renders the conversation in the URL (/chat/{id}) or a new one (/chat). */
export function ChatRoute() {
  const params = useParams<{ conversationId?: string }>();
  const conversationId = typeof params.conversationId === "string" ? params.conversationId : null;
  // A different conversation is a different screen: remounting resets all local state.
  return <ChatContainer key={conversationId ?? "new"} conversationId={conversationId} />;
}

export function ChatContainer({ conversationId }: { conversationId: string | null }) {
  const router = useRouter();
  const { refresh } = useConversations();

  const [initialMessages] = useState(() => takeHandoff(conversationId));
  const [status, setStatus] = useState<LoadStatus>(
    conversationId && !initialMessages ? "loading" : "ready",
  );
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages ?? []);
  const [waitingForTutor, setWaitingForTutor] = useState(false);
  const [sendFailed, setSendFailed] = useState(false);

  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (!conversationId || initialMessages) return;
    getConversation(conversationId)
      .then((conversation) => {
        if (!mounted.current) return;
        setMessages(conversation.messages);
        setStatus("ready");
      })
      .catch((error: unknown) => {
        if (!mounted.current) return;
        setStatus(error instanceof ApiError && error.status === 404 ? "not-found" : "error");
      });
  }, [conversationId, initialMessages]);

  async function handleSend(content: string) {
    const optimistic: ChatMessage = {
      id: `pending-${Date.now()}`,
      role: "student",
      content,
      createdAt: new Date().toISOString(),
    };
    setMessages((current) => [...current, optimistic]);
    setWaitingForTutor(true);
    setSendFailed(false);

    try {
      const result = await sendMessage(conversationId, content);
      const confirmed = (current: ChatMessage[]) => [
        ...current.filter((message) => message.id !== optimistic.id),
        result.studentMessage,
        result.tutorMessage,
      ];
      void refresh();

      if (!conversationId) {
        handoff = {
          conversationId: result.conversation.id,
          messages: confirmed(messages),
        };
        router.replace(`/chat/${result.conversation.id}`);
        return;
      }
      if (mounted.current) setMessages(confirmed);
    } catch {
      if (!mounted.current) return;
      setMessages((current) => current.filter((message) => message.id !== optimistic.id));
      setSendFailed(true);
    } finally {
      if (mounted.current) setWaitingForTutor(false);
    }
  }

  const state: ChatViewState =
    status === "ready"
      ? { kind: "ready", messages, waitingForTutor, sendFailed }
      : { kind: status };

  return <ChatView state={state} onSend={(content) => void handleSend(content)} />;
}
