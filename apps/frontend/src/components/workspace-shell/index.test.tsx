import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";

import WorkspaceShell from "./index";

// The session, the sidebar and the mobile header have tests of their own; here
// only the box around the page matters.
vi.mock("./workspace-shell-session", () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));
vi.mock("./workspace-shell-desktop", () => ({ default: () => null }));
vi.mock("./workspace-shell-mobile", () => ({ default: () => null }));

function renderShell(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<WorkspaceShell />}>
          <Route path="*" element={<p>page</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );

  return screen.getByRole("main").parentElement!;
}

describe("WorkspaceShell", () => {
  it.each(["/agents", "/extensions/jobs"])(
    "fills the viewport on %s, where the page owns its scroll container",
    (path) => {
      expect(renderShell(path)).toHaveClass("h-svh", "overflow-hidden");
    },
  );

  it.each(["/", "/tools", "/extensions", "/playground"])(
    "lets the main content scroll with the page on %s",
    (path) => {
      expect(renderShell(path)).not.toHaveClass("h-svh");
    },
  );
});
