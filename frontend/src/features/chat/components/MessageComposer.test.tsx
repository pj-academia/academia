import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MessageComposer } from "./MessageComposer";

function setup(disabled = false) {
  const onSend = vi.fn();
  render(<MessageComposer onSend={onSend} disabled={disabled} />);
  const input = screen.getByLabelText("Mensaje para el tutor");
  const button = screen.getByRole("button", { name: "Enviar mensaje" });
  return { onSend, input, button };
}

describe("MessageComposer", () => {
  it("sends the trimmed message on Enter and clears the input", () => {
    const { onSend, input } = setup();

    fireEvent.change(input, { target: { value: "  Hello tutor  " } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(onSend).toHaveBeenCalledWith("Hello tutor");
    expect(input).toHaveValue("");
  });

  it("does not send on Shift+Enter", () => {
    const { onSend, input } = setup();

    fireEvent.change(input, { target: { value: "First line" } });
    fireEvent.keyDown(input, { key: "Enter", shiftKey: true });

    expect(onSend).not.toHaveBeenCalled();
  });

  it("keeps the button disabled while the message is blank", () => {
    const { button, input } = setup();
    expect(button).toBeDisabled();

    fireEvent.change(input, { target: { value: "   " } });
    expect(button).toBeDisabled();

    fireEvent.change(input, { target: { value: "Hi" } });
    expect(button).toBeEnabled();
  });

  it("does not send while disabled", () => {
    const { onSend, input, button } = setup(true);

    fireEvent.change(input, { target: { value: "Hi" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(button).toBeDisabled();
    expect(onSend).not.toHaveBeenCalled();
  });
});
