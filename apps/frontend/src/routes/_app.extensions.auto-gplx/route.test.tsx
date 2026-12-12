import { render, screen, within } from "@testing-library/react";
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
        name: "Click and point on a schedule.",
      }),
    ).toBeVisible();
    expect(
      screen.getByText(/Auto GPLX moves the mouse to a spot you save/),
    ).toBeVisible();
    expect(screen.getByText(/press Esc to stop, from any app/)).toBeVisible();
    // The page is the heading, the tour and the install: no buttons that lead down it, no guide, and the install has no heading of its own.
    expect(screen.queryByRole("link", { name: "Install" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Install" })).toBeNull();
    expect(screen.queryByText(/How to use/)).toBeNull();
    expect(screen.queryByText(/Your settings/)).toBeNull();
    expect(screen.queryByText(/OCR|Screen Recording/)).toBeNull();
  });

  it("shows the tour of the app, with a tab for each of its tabs", () => {
    renderPage();

    expect(
      screen.getByRole("tablist", { name: "Tabs of the app" }),
    ).toBeVisible();
    expect(
      within(screen.getByRole("tablist", { name: "Tabs of the app" }))
        .getAllByRole("tab")
        .map((tab) => tab.textContent),
    ).toEqual(["Click", "Pointer"]);
  });

  it("offers the app for both systems at once, with no tabs to choose between", () => {
    const { origin } = window.location;

    renderPage();

    expect(
      screen.getByRole("heading", { name: "Download Application for desktop" }),
    ).toBeVisible();
    expect(
      screen.getByRole("link", { name: "Download for Windows" }),
    ).toHaveAttribute(
      "href",
      "https://github.com/synasapmob/hub-william/releases/download/auto-gplx-windows/auto-gplx-windows.zip",
    );
    expect(screen.getByText("Download for macOS")).toBeVisible();
    expect(
      screen.getByText(
        `curl -fsSL ${origin}/extensions/@default/auto-gplx.sh | bash`,
      ),
    ).toBeVisible();
    // Nothing to choose, and no notes under the command or the button.
    expect(screen.queryByRole("tablist", { name: "Systems" })).toBeNull();
    expect(screen.queryByText(/xcode-select --install/)).toBeNull();
    expect(screen.queryByText(/winget installs Python/)).toBeNull();
  });

  it("leads back to the list of extensions", () => {
    renderPage();

    expect(screen.getByRole("link", { name: "Extensions" })).toHaveAttribute(
      "href",
      "/extensions",
    );
  });

  it("starts the breadcrumb at Extensions, with one arrow between it and the page", () => {
    renderPage();

    const crumbs = screen.getByRole("navigation", { name: "breadcrumb" });

    expect(crumbs.querySelector("ol")?.firstElementChild).toHaveAttribute(
      "data-slot",
      "breadcrumb-item",
    );
    expect(
      crumbs.querySelectorAll('[data-slot="breadcrumb-separator"]'),
    ).toHaveLength(1);
  });
});
