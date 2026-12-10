import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import ExtensionsAutoGplxRoute from "./route";

describe("ExtensionsAutoGplxRoute", () => {
  it("shows the app, the command that installs it and how to use it", () => {
    const { origin } = window.location;

    render(
      <MemoryRouter initialEntries={["/extensions/auto-gplx"]}>
        <ExtensionsAutoGplxRoute />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "Auto GPLX" })).toBeVisible();

    expect(
      screen.getByRole("img", { name: /The Auto GPLX window/ }),
    ).toHaveAttribute("src", "/assets/auto-gplx-overview.png");

    expect(
      screen.getByText(
        `curl -fsSL ${origin}/auto-gplx.sh | bash -s -- --url=${origin}`,
      ),
    ).toBeVisible();

    expect(screen.getByText(/Press Esc to stop/)).toBeVisible();
    expect(
      screen.getByText(/Count says how many times the key was pressed/),
    ).toBeVisible();
    expect(
      screen.getByText(/Count says how many times it has clicked/),
    ).toBeVisible();
    expect(
      screen.getByText(/The steps cannot be moved, only added/),
    ).toBeVisible();
    expect(screen.getByText(/starts working as soon as you do/)).toBeVisible();
    expect(
      screen.getByText(/The Pointer tab works like the Keyboard tab/),
    ).toBeVisible();
    expect(
      screen.getByRole("img", { name: /Click, Keyboard and Pointer tabs/ }),
    ).toBeVisible();
    expect(screen.queryByText(/OCR|Screen Recording/)).toBeNull();
  });

  it("leads back to the list of extensions", () => {
    render(
      <MemoryRouter initialEntries={["/extensions/auto-gplx"]}>
        <ExtensionsAutoGplxRoute />
      </MemoryRouter>,
    );

    expect(screen.getByRole("link", { name: "Extensions" })).toHaveAttribute(
      "href",
      "/extensions",
    );
  });
});
