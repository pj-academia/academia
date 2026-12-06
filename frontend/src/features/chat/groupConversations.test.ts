import { describe, expect, it } from "vitest";

import { groupConversations } from "./groupConversations";

const now = new Date(2026, 11, 6, 12, 0); // 6 Dec 2026, 12:00 local time
const at = (day: number, hour = 10) => new Date(2026, 11, day, hour).toISOString();
const november = (day: number, hour = 10) => new Date(2026, 10, day, hour).toISOString();

describe("groupConversations", () => {
  it("groups by recency and sorts newest first within each group", () => {
    const groups = groupConversations(
      [
        { id: "old", title: "Old", updatedAt: november(20) },
        { id: "today-early", title: "Today early", updatedAt: at(6, 8) },
        { id: "today-late", title: "Today late", updatedAt: at(6, 11) },
        { id: "week", title: "This week", updatedAt: at(3) },
        { id: "ancient", title: "Ancient", updatedAt: november(2) },
      ],
      now,
    );

    expect(groups.map((g) => g.label)).toEqual(["Hoy", "Últimos 7 días", "Anteriores"]);
    expect(groups[0].conversations.map((c) => c.id)).toEqual(["today-late", "today-early"]);
    expect(groups[1].conversations.map((c) => c.id)).toEqual(["week"]);
    expect(groups[2].conversations.map((c) => c.id)).toEqual(["old", "ancient"]);
  });

  it("omits empty groups", () => {
    const groups = groupConversations([{ id: "a", title: "A", updatedAt: at(6) }], now);
    expect(groups.map((g) => g.label)).toEqual(["Hoy"]);
  });

  it("returns no groups for an empty history", () => {
    expect(groupConversations([], now)).toEqual([]);
  });
});
