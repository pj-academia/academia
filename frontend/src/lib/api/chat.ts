/**
 * Chat contract used by the UI. Until the backend exposes these endpoints, the functions
 * delegate to an in-memory fake with the same shapes (see chat.fake.ts). Swapping to the real
 * API means replacing the bodies below with apiGet/apiPost calls; no feature code changes.
 *
 * Proposed endpoints:
 *   GET  /conversations                      -> ConversationSummary[]
 *   GET  /conversations/{id}                 -> Conversation
 *   POST /conversations/messages             -> SendMessageResult   (starts a new conversation)
 *   POST /conversations/{id}/messages        -> SendMessageResult
 */
import { fakeChatApi } from "./chat.fake";

export type MessageRole = "student" | "tutor";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  createdAt: string; // ISO 8601
}

export interface ConversationSummary {
  id: string;
  title: string;
  updatedAt: string; // ISO 8601
}

export interface Conversation extends ConversationSummary {
  messages: ChatMessage[];
}

export interface SendMessageResult {
  conversation: ConversationSummary;
  studentMessage: ChatMessage;
  tutorMessage: ChatMessage;
}

export function listConversations(): Promise<ConversationSummary[]> {
  return fakeChatApi.listConversations();
}

/** Rejects with ApiError(404) when the conversation does not exist. */
export function getConversation(id: string): Promise<Conversation> {
  return fakeChatApi.getConversation(id);
}

/** Pass `null` to start a new conversation with this message. */
export function sendMessage(
  conversationId: string | null,
  content: string,
): Promise<SendMessageResult> {
  return fakeChatApi.sendMessage(conversationId, content);
}
