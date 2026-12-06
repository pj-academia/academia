import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as chatApi from "@/lib/api/chat";
import { ApiError } from "@/lib/api/client";

import { ChatContainer } from "./ChatContainer";
import { ConversationsProvider } from "./ConversationsProvider";

const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useParams: () => ({}),
}));

vi.mock("@/lib/api/chat", () => ({
  listConversations: vi.fn(),
  getConversation: vi.fn(),
  sendMessage: vi.fn(),
}));
const api = vi.mocked(chatApi);

const message = (id: string, role: "student" | "tutor", content: string) => ({
  id,
  role,
  content,
  createdAt: "2026-12-06T10:00:00Z",
});

function renderChat(conversationId: string | null) {
  return render(
    <ConversationsProvider>
      <ChatContainer conversationId={conversationId} />
    </ConversationsProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  api.listConversations.mockResolvedValue([]);
});

describe("ChatContainer", () => {
  it("loads and shows an existing conversation", async () => {
    api.getConversation.mockResolvedValue({
      id: "c-1",
      title: "Present perfect",
      updatedAt: "2026-12-06T10:00:00Z",
      messages: [message("m-1", "student", "Explain it"), message("m-2", "tutor", "Step 1…")],
    });

    renderChat("c-1");

    expect(screen.getByText("Cargando conversación…")).toBeInTheDocument();
    expect(await screen.findByText("Step 1…")).toBeInTheDocument();
    expect(api.getConversation).toHaveBeenCalledWith("c-1");
  });

  it("shows a not-found message for an unknown conversation", async () => {
    api.getConversation.mockRejectedValue(new ApiError(404, null));

    renderChat("missing");

    expect(
      await screen.findByText("Esta conversación no existe o ya no está disponible."),
    ).toBeInTheDocument();
  });

  it("starts a new conversation and moves to its URL", async () => {
    api.sendMessage.mockResolvedValue({
      conversation: { id: "c-9", title: "Hello", updatedAt: "2026-12-06T10:00:00Z" },
      studentMessage: message("m-1", "student", "Hello"),
      tutorMessage: message("m-2", "tutor", "Hi there!"),
    });

    renderChat(null);
    expect(screen.getByText("¿Qué quieres practicar hoy?")).toBeInTheDocument();

    const input = screen.getByLabelText("Mensaje para el tutor");
    fireEvent.change(input, { target: { value: "Hello" } });
    fireEvent.keyDown(input, { key: "Enter" });

    // The student's message appears immediately, before the tutor answers.
    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("Escribiendo…")).toBeInTheDocument();

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/chat/c-9"));
    expect(api.sendMessage).toHaveBeenCalledWith(null, "Hello");
    expect(api.listConversations).toHaveBeenCalledTimes(2); // initial load + refresh
  });

  it("removes the optimistic message and shows an error when sending fails", async () => {
    api.getConversation.mockResolvedValue({
      id: "c-1",
      title: "T",
      updatedAt: "2026-12-06T10:00:00Z",
      messages: [message("m-1", "tutor", "Welcome back")],
    });
    api.sendMessage.mockRejectedValue(new Error("network"));

    renderChat("c-1");
    await screen.findByText("Welcome back");

    const input = screen.getByLabelText("Mensaje para el tutor");
    fireEvent.change(input, { target: { value: "Lost message" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(
      await screen.findByText("No se pudo enviar el mensaje. Inténtalo de nuevo."),
    ).toBeInTheDocument();
    expect(screen.queryByText("Lost message")).not.toBeInTheDocument();
  });
});
