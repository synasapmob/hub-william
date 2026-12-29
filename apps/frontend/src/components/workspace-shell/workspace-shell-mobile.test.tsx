import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";

import WorkspaceShellMobile from "./workspace-shell-mobile";

// The sidebar has tests of its own; here only the drawer around it matters.
vi.mock("./workspace-shell-sidebar", () => ({ default: () => null }));

it("opens and closes the drawer with the same header button", async () => {
  const user = userEvent.setup();
  render(
    <MemoryRouter>
      <WorkspaceShellMobile />
    </MemoryRouter>,
  );

  const button = screen.getByRole("button", { name: "Open navigation" });
  await user.click(button);
  expect(screen.getByRole("dialog", { name: "Navigation" })).toBeVisible();
  expect(button).toHaveAccessibleName("Close navigation");

  await user.click(button);
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(button).toHaveAccessibleName("Open navigation");
});
