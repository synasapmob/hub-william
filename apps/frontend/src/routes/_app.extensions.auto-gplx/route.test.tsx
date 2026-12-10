import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ExtensionsAutoGplxRoute from "./route";

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/extensions/auto-gplx"]}>
      <ExtensionsAutoGplxRoute />
    </MemoryRouter>,
  );
}

describe("ExtensionsAutoGplxRoute", () => {
  beforeEach(() => {
    // A person who prefers less motion: the tour is still, so nothing runs by itself.
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockImplementation((query: string) => ({
        addEventListener: vi.fn(),
        matches: query.includes("prefers-reduced-motion"),
        removeEventListener: vi.fn(),
      })),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("says what the app does, and nothing more", () => {
    renderPage();

    expect(
      screen.getByRole("heading", {
        name: "Click, type and point on a schedule.",
      }),
    ).toBeVisible();
    expect(
      screen.getByText(/Auto GPLX moves the mouse to a spot you save/),
    ).toBeVisible();
    expect(screen.getByText(/press Esc to stop, from any app/)).toBeVisible();
    // The page is the heading, the tour and the install: no buttons that lead down it, no guide.
    expect(screen.queryByRole("link", { name: "Install" })).toBeNull();
    expect(screen.queryByText(/How to use/)).toBeNull();
    expect(screen.queryByText(/Your settings/)).toBeNull();
    expect(screen.queryByText(/OCR|Screen Recording/)).toBeNull();
  });

  it("shows the tour of the app, with a tab for each of its tabs", () => {
    renderPage();

    expect(
      screen.getByRole("tablist", { name: "Tabs of the app" }),
    ).toBeVisible();
    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Click",
      "Keyboard",
      "Pointer",
    ]);
    expect(screen.getByText("Simulation · loops")).toBeVisible();
  });

  it("gives the command that installs it on each system, from the site it is served from", () => {
    const { origin } = window.location;

    renderPage();

    expect(screen.getByRole("heading", { name: "Install" })).toBeVisible();
    expect(screen.getByText("macOS")).toBeVisible();
    expect(screen.getByText("One command, in the Terminal")).toBeVisible();
    expect(
      screen.getByText(
        `curl -fsSL ${origin}/auto-gplx.sh | bash -s -- --url=${origin}`,
      ),
    ).toBeVisible();
    expect(screen.getByText("Windows")).toBeVisible();
    expect(screen.getByText("One command, in PowerShell")).toBeVisible();
    expect(
      screen.getByText(
        `& ([scriptblock]::Create((irm ${origin}/auto-gplx-windows.ps1))) -Url ${origin}`,
      ),
    ).toBeVisible();
  });

  it("says in one line what each command needs", () => {
    renderPage();

    expect(screen.getByText(/xcode-select --install/)).toBeVisible();
    expect(
      screen.getByText(/winget installs Python 3\.10 or newer/),
    ).toBeVisible();
  });

  it("leads back to the list of extensions", () => {
    renderPage();

    expect(screen.getByRole("link", { name: "Extensions" })).toHaveAttribute(
      "href",
      "/extensions",
    );
  });
});
