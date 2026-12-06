/**
 * TEMPORARY in-memory backend for the chat UI. Delete this file once the real chat endpoints
 * exist and lib/api/chat.ts calls them. State lives in memory and resets on page reload.
 */
import type { ChatMessage, Conversation, ConversationSummary, SendMessageResult } from "./chat";
import { ApiError } from "./client";

const DAY_MS = 24 * 60 * 60 * 1000;
const FAKE_LATENCY_MS = 600;

let nextId = 100;
const newId = (prefix: string) => `${prefix}-${nextId++}`;

function daysAgo(days: number): string {
  return new Date(Date.now() - days * DAY_MS).toISOString();
}

function seed(): Conversation[] {
  return [
    {
      id: "c-1",
      title: "Present perfect vs past simple",
      updatedAt: daysAgo(0),
      messages: [
        {
          id: "m-1",
          role: "student",
          content: "I always confuse 'I have seen' and 'I saw'. Can you explain it step by step?",
          createdAt: daysAgo(0),
        },
        {
          id: "m-2",
          role: "tutor",
          content:
            'Sure! Step 1: use the past simple when you say WHEN it happened: "I saw that film yesterday."\nStep 2: use the present perfect when the time is not important or not finished: "I have seen that film."\nTry it: complete "I ___ (visit) London last summer."',
          createdAt: daysAgo(0),
        },
      ],
    },
    {
      id: "c-2",
      title: "Phrasal verbs with 'get'",
      updatedAt: daysAgo(2),
      messages: [
        {
          id: "m-3",
          role: "student",
          content: "What is the difference between 'get up' and 'get on'?",
          createdAt: daysAgo(2),
        },
        {
          id: "m-4",
          role: "tutor",
          content:
            "'Get up' means to leave your bed. 'Get on' means to enter a bus or train, or to have a good relationship with someone.",
          createdAt: daysAgo(2),
        },
      ],
    },
    {
      id: "c-3",
      title: "Food vocabulary",
      updatedAt: daysAgo(12),
      messages: [
        {
          id: "m-5",
          role: "student",
          content: "Give me 5 words to order food in a restaurant.",
          createdAt: daysAgo(12),
        },
        {
          id: "m-6",
          role: "tutor",
          content:
            "Starter, main course, dessert, the bill, and a tip. Want to practise a dialogue?",
          createdAt: daysAgo(12),
        },
      ],
    },
  ];
}

let conversations: Conversation[] = seed();

const wait = () => new Promise((resolve) => setTimeout(resolve, FAKE_LATENCY_MS));

function summarize({ id, title, updatedAt }: Conversation): ConversationSummary {
  return { id, title, updatedAt };
}

function titleFrom(content: string): string {
  const firstLine = content.trim().split("\n")[0] ?? "";
  return firstLine.length > 40 ? `${firstLine.slice(0, 40).trimEnd()}…` : firstLine;
}

function fakeTutorReply(content: string): string {
  return `(Simulated tutor) Good question! You wrote: "${content.trim()}". When the real model is connected, I will adapt this answer to your level and the difficulties I remember.`;
}

export const fakeChatApi = {
  async listConversations(): Promise<ConversationSummary[]> {
    await wait();
    return conversations.map(summarize);
  },

  async getConversation(id: string): Promise<Conversation> {
    await wait();
    const conversation = conversations.find((c) => c.id === id);
    if (!conversation) {
      throw new ApiError(404, { detail: "Conversation not found" });
    }
    return { ...conversation, messages: [...conversation.messages] };
  },

  async sendMessage(conversationId: string | null, content: string): Promise<SendMessageResult> {
    await wait();
    const now = new Date().toISOString();

    let conversation = conversationId
      ? conversations.find((c) => c.id === conversationId)
      : undefined;
    if (conversationId && !conversation) {
      throw new ApiError(404, { detail: "Conversation not found" });
    }
    if (!conversation) {
      conversation = { id: newId("c"), title: titleFrom(content), updatedAt: now, messages: [] };
      conversations = [conversation, ...conversations];
    }

    const studentMessage: ChatMessage = {
      id: newId("m"),
      role: "student",
      content,
      createdAt: now,
    };
    const tutorMessage: ChatMessage = {
      id: newId("m"),
      role: "tutor",
      content: fakeTutorReply(content),
      createdAt: now,
    };
    conversation.messages.push(studentMessage, tutorMessage);
    conversation.updatedAt = now;

    return { conversation: summarize(conversation), studentMessage, tutorMessage };
  },

  /** Test helper: restore the seeded conversations. */
  reset() {
    conversations = seed();
  },
};
