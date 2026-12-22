import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ProfileMenu } from "./ProfileMenu";

const profile = { displayName: "Ana López", level: "B1" as const };

describe("ProfileMenu", () => {
  it("opens with the level and the memories link", () => {
    render(<ProfileMenu profile={profile} />);
    const button = screen.getByRole("button", { name: "Menú de perfil" });

    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveTextContent("AL");

    fireEvent.click(button);

    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Nivel estimado: B1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Lo que recuerdo de ti" })).toHaveAttribute(
      "href",
      "/memories",
    );
  });

  it("closes on Escape and returns focus to the button", () => {
    render(<ProfileMenu profile={profile} />);
    const button = screen.getByRole("button", { name: "Menú de perfil" });

    fireEvent.click(button);
    fireEvent.keyDown(document, { key: "Escape" });

    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
    expect(screen.queryByText("Nivel estimado: B1")).not.toBeInTheDocument();
  });

  it("explains a pending level", () => {
    render(<ProfileMenu profile={{ displayName: "Ana", level: null }} />);
    fireEvent.click(screen.getByRole("button", { name: "Menú de perfil" }));
    expect(screen.getByText("Nivel pendiente de la prueba")).toBeInTheDocument();
  });
});
