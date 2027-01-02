import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { organizationsService } from "@/services/organizations/organizations-service";
import createQueryClient from "@/utils/utils.query-client";

import WorkspaceShellSessionContext from "./workspace-shell-session-context";
import WorkspaceShellSidebar from "./workspace-shell-sidebar";

afterEach(() => vi.restoreAllMocks());

describe("Navigation sections", () => {
  it("lists Extensions, Tools and Skills under Third-party, apart from Workspace", () => {
    vi.spyOn(organizationsService, "list").mockResolvedValue([]);
    vi.spyOn(organizationsService, "invitations").mockResolvedValue([]);

    render(
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceShellSessionContext.Provider
          value={{
            openAuth: vi.fn(),
            signOut: vi.fn(),
            status: "guest",
            user: null,
          }}
        >
          <MemoryRouter>
            <WorkspaceShellSidebar />
          </MemoryRouter>
        </WorkspaceShellSessionContext.Provider>
      </QueryClientProvider>,
    );

    const workspace = screen.getByRole("navigation", { name: "Workspace" });
    const thirdParty = screen.getByRole("navigation", { name: "Third-party" });
    for (const name of ["Agents", "Playground"]) {
      expect(within(workspace).getByRole("link", { name })).toBeVisible();
    }
    // The logo is the way home, so the section does not repeat it.
    expect(within(workspace).queryByRole("link", { name: "Home" })).toBeNull();
    expect(screen.getByRole("link", { name: /Hub-William/ })).toHaveAttribute(
      "href",
      "/",
    );
    for (const [name, href] of [
      ["Extensions", "/extensions"],
      ["Tools", "/tools"],
      ["Skills", "/skills"],
    ]) {
      expect(within(thirdParty).getByRole("link", { name })).toHaveAttribute(
        "href",
        href,
      );
      expect(within(workspace).queryByRole("link", { name })).toBeNull();
    }
  });
});

describe("Organization navigation", () => {
  it("keeps only Overview available when the user has no organization", async () => {
    vi.spyOn(organizationsService, "list").mockResolvedValue([]);
    vi.spyOn(organizationsService, "invitations").mockResolvedValue([]);
    const queryClient = createQueryClient();

    render(
      <QueryClientProvider client={queryClient}>
        <WorkspaceShellSessionContext.Provider
          value={{
            openAuth: vi.fn(),
            signOut: vi.fn(),
            status: "authenticated",
            user: {
              id: "11111111-1111-4111-8111-111111111111",
              recoveryEmail: null,
              username: "minh",
            },
          }}
        >
          <MemoryRouter>
            <WorkspaceShellSidebar />
          </MemoryRouter>
        </WorkspaceShellSessionContext.Provider>
      </QueryClientProvider>,
    );

    const navigation = screen.getByRole("navigation", {
      name: "Organization",
    });
    expect(
      within(navigation).getByRole("link", { name: "Overview" }),
    ).toHaveAttribute("href", "/organization");
    await waitFor(() =>
      expect(
        queryClient.getQueryData([
          ...organizationsService.queryKey,
          "11111111-1111-4111-8111-111111111111",
        ]),
      ).toEqual([]),
    );
    for (const name of ["Agents", "Members"]) {
      expect(within(navigation).getByRole("button", { name })).toBeDisabled();
      expect(within(navigation).queryByRole("link", { name })).toBeNull();
    }

    queryClient.setQueryData(
      [
        ...organizationsService.queryKey,
        "11111111-1111-4111-8111-111111111111",
      ],
      [
        {
          createdAt: "2026-09-24T00:00:00Z",
          description: null,
          id: "22222222-2222-4222-8222-222222222222",
          name: "Team Mây",
          role: "owner",
        },
      ],
    );
    await waitFor(() =>
      expect(
        within(navigation).getByRole("link", { name: "Agents" }),
      ).toBeVisible(),
    );
    expect(
      within(navigation).getByRole("link", { name: "Members" }),
    ).toBeVisible();
  });
});

describe("Account block", () => {
  it("puts the invitation bell beside Log out", async () => {
    vi.spyOn(organizationsService, "list").mockResolvedValue([]);
    vi.spyOn(organizationsService, "invitations").mockResolvedValue([
      {
        createdAt: "2026-09-25T00:00:00Z",
        id: "66666666-6666-4666-8666-666666666666",
        invitedByUsername: "linh",
        organizationId: "77777777-7777-4777-8777-777777777777",
        organizationName: "Team Gió",
      },
    ]);

    render(
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceShellSessionContext.Provider
          value={{
            openAuth: vi.fn(),
            signOut: vi.fn(),
            status: "authenticated",
            user: {
              id: "11111111-1111-4111-8111-111111111111",
              recoveryEmail: null,
              username: "minh",
            },
          }}
        >
          <MemoryRouter>
            <WorkspaceShellSidebar />
          </MemoryRouter>
        </WorkspaceShellSessionContext.Provider>
      </QueryClientProvider>,
    );

    const bell = await screen.findByRole("button", {
      name: "Notifications, 1 pending invitation",
    });
    expect(bell.parentElement).toBe(
      screen.getByRole("button", { name: "Log out" }).parentElement,
    );
  });
});
