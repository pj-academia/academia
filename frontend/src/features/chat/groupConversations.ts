import type { ConversationSummary } from "@/lib/api/chat";

export interface ConversationGroup {
  label: string;
  conversations: ConversationSummary[];
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** Groups conversations by recency (newest first), as in the sidebar of ChatGPT or Claude. */
export function groupConversations(
  conversations: ConversationSummary[],
  now: Date = new Date(),
): ConversationGroup[] {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const startOfWeek = startOfToday - 6 * DAY_MS;

  const groups: ConversationGroup[] = [
    { label: "Hoy", conversations: [] },
    { label: "Últimos 7 días", conversations: [] },
    { label: "Anteriores", conversations: [] },
  ];

  const sorted = [...conversations].sort(
    (a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt),
  );
  for (const conversation of sorted) {
    const updated = Date.parse(conversation.updatedAt);
    const index = updated >= startOfToday ? 0 : updated >= startOfWeek ? 1 : 2;
    groups[index].conversations.push(conversation);
  }

  return groups.filter((group) => group.conversations.length > 0);
}
