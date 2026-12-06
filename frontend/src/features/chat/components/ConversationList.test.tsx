import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ConversationList } from "./ConversationList";

const groups = [
  {
    label: "Hoy",
    conversations: [
      { id: "c-1", title: "Present perfect", updatedAt: "2026-12-06T10:00:00Z" },
      { id: "c-2", title: "Phrasal verbs", updatedAt: "2026-12-06T09:00:00Z" },
    ],
  },
];

describe("ConversationList", () => {
  it("links each conversation and marks the active one", () => {
    render(<ConversationList state={{ kind: "loaded", groups }} activeId="c-2" />);

    expect(screen.getByRole("heading", { name: "Hoy" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Present perfect" })).toHaveAttribute(
      "href",
      "/chat/c-1",
    );
    expect(screen.getByRole("link", { name: "Phrasal verbs" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Present perfect" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("shows an empty state", () => {
    render(<ConversationList state={{ kind: "loaded", groups: [] }} activeId={null} />);
    expect(screen.getByText("Aún no tienes conversaciones.")).toBeInTheDocument();
  });

  it("shows loading and error states", () => {
    const { rerender } = render(<ConversationList state={{ kind: "loading" }} activeId={null} />);
    expect(screen.getByText("Cargando conversaciones…")).toBeInTheDocument();

    rerender(<ConversationList state={{ kind: "error" }} activeId={null} />);
    expect(screen.getByText("No se pudo cargar el historial.")).toBeInTheDocument();
  });
});
