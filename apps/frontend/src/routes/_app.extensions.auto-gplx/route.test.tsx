import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
    // A person who prefers less motion: the tour is paused, so nothing runs by itself.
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

  it("says what the app does, for macOS and Windows", () => {
    renderPage();

    expect(
      screen.getByRole("heading", {
        name: "Click, type and point on a schedule.",
      }),
    ).toBeVisible();
    expect(screen.getByText(/Auto GPLX · macOS and Windows/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Install" })).toHaveAttribute(
      "href",
      "#install",
    );
    expect(
      screen.getByRole("link", { name: "See how it works" }),
    ).toHaveAttribute("href", "#tour");
    expect(screen.queryByText(/OCR|Screen Recording/)).toBeNull();
  });

  it("shows the tour of each tab beside its name, the first tab first", () => {
    renderPage();

    const tabs = screen.getAllByRole("tab");

    expect(tabs.map((tab) => tab.textContent)).toEqual([
      expect.stringMatching(/^Click/),
      expect.stringMatching(/^Keyboard/),
      expect.stringMatching(/^Pointer/),
    ]);
    expect(screen.getByRole("tab", { name: /Click/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByText("click tab")).toBeVisible();
    expect(screen.getByText("Simulation · loops")).toBeVisible();
  });

  it("changes the tour and the guide when another tab is chosen", async () => {
    const user = userEvent.setup();

    renderPage();

    expect(
      screen.getByRole("heading", { name: "How to use the Click tab" }),
    ).toBeVisible();
    expect(screen.getByText(/starts working as soon as you do/)).toBeVisible();

    await user.click(screen.getByRole("tab", { name: /Keyboard/ }));

    expect(screen.getByText("keyboard tab")).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "How to use the Keyboard tab" }),
    ).toBeVisible();
    expect(
      screen.getByText(/Count says how many times the key was pressed/),
    ).toBeVisible();
    expect(
      screen.getByText(/The steps cannot be moved, only added/),
    ).toBeVisible();
    expect(screen.queryByText(/starts working as soon as you do/)).toBeNull();

    await user.click(screen.getByRole("tab", { name: /Pointer/ }));

    expect(screen.getByText("pointer tab")).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "How to use the Pointer tab" }),
    ).toBeVisible();
    expect(
      screen.getByText(/Count says how many times it has clicked/),
    ).toBeVisible();
    expect(
      screen.getByText(/Its Actions, shortcuts and positions are its own/),
    ).toBeVisible();
  });

  it("says in words what the tour shows: the waits, Done, and Esc", async () => {
    const user = userEvent.setup();

    renderPage();
    await user.click(screen.getByRole("tab", { name: /Keyboard/ }));

    const guide = screen.getByRole("heading", {
      name: "How to use the Keyboard tab",
    }).parentElement as HTMLElement;

    expect(
      within(guide).getByText(
        /Every wait is one of 1\.3, 1\.6 or 1\.9 seconds, picked at random each time/,
      ),
    ).toBeVisible();
    expect(within(guide).getByText(/it waits and clicks/)).toBeVisible();
    expect(within(guide).getByText("Esc")).toBeVisible();
    expect(within(guide).getByText(/Opt\+\/ is Done/)).toBeVisible();
  });

  it("follows the system chosen in the player: the keys, and what the app asks for", async () => {
    const user = userEvent.setup();

    renderPage();

    expect(
      screen.getByText(/macOS asks for the Accessibility permission/),
    ).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Windows" }));

    expect(screen.getByRole("button", { name: "Windows" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.queryByText(/Accessibility permission/)).toBeNull();
    expect(screen.getByText(/Open it from the Start menu/)).toBeVisible();

    await user.click(screen.getByRole("tab", { name: /Keyboard/ }));

    expect(screen.getByText(/Alt\+\/ is Done/)).toBeVisible();
    expect(screen.queryByText(/Opt\+\/ is Done/)).toBeNull();
  });

  it("gives the command that installs it on each system, from the site it is served from", () => {
    const { origin } = window.location;

    renderPage();

    expect(
      screen.getByText(
        `curl -fsSL ${origin}/auto-gplx.sh | bash -s -- --url=${origin}`,
      ),
    ).toBeVisible();
    expect(
      screen.getByText(
        `& ([scriptblock]::Create((irm ${origin}/auto-gplx-windows.ps1))) -Url ${origin}`,
      ),
    ).toBeVisible();
    expect(screen.getByText(/xcode-select --install/)).toBeVisible();
    expect(
      screen.getByText(/winget installs Python when it is missing/),
    ).toBeVisible();
  });

  it("says where the settings are kept, on both systems", () => {
    renderPage();

    expect(
      screen.getByText("~/Library/Application Support/Auto GPLX/state.json"),
    ).toBeVisible();
    expect(screen.getByText("%APPDATA%\\Auto GPLX\\state.json")).toBeVisible();
  });

  it("says that the tour is a simulation and not a recording", () => {
    renderPage();

    expect(screen.getByText(/not a screen recording/)).toBeVisible();
  });

  it("leads back to the list of extensions", () => {
    renderPage();

    expect(screen.getByRole("link", { name: "Extensions" })).toHaveAttribute(
      "href",
      "/extensions",
    );
  });
});
