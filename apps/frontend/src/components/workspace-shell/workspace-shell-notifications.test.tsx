import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Popover } from "@/components/ui/popover";
import { agentService } from "@/services/agent/agent-service";
import type { AgentPoolInvitation } from "@/services/agent/agent-types";
import { organizationsService } from "@/services/organizations/organizations-service";
import type { OrganizationInvitation } from "@/services/organizations/organizations-types";
import createQueryClient from "@/utils/utils.query-client";

import WorkspaceShellNotifications from "./workspace-shell-notifications";
import WorkspaceShellSessionContext from "./workspace-shell-session-context";

const userId = "11111111-1111-4111-8111-111111111111";
const invitations: OrganizationInvitation[] = [
  {
    createdAt: "2026-09-25T00:00:00Z",
    id: "66666666-6666-4666-8666-666666666666",
    invitedByUsername: "linh",
    organizationId: "77777777-7777-4777-8777-777777777777",
    organizationName: "Team Gió",
  },
  {
    createdAt: "2026-09-26T00:00:00Z",
    id: "88888888-8888-4888-8888-888888888888",
    invitedByUsername: null,
    organizationId: "99999999-9999-4999-8999-999999999999",
    organizationName: "Team Sông",
  },
];

const poolInvitation: AgentPoolInvitation = {
  agent: "Claude",
  id: "55555555-5555-4555-8555-555555555555",
  invitedAt: "2026-09-27T00:00:00Z",
  ownerUsername: "lan",
};

beforeEach(() => {
  vi.spyOn(agentService, "listInvitations").mockResolvedValue([]);
});

afterEach(() => vi.restoreAllMocks());

function Location() {
  const location = useLocation();
  return (
    <output>
      Location: {location.pathname}
      {location.search}
    </output>
  );
}

interface RenderNotificationsOptions {
  initialEntry?: string;
  onNavigate?: () => void;
}

function renderNotifications({
  initialEntry = "/tools",
  onNavigate,
}: RenderNotificationsOptions = {}) {
  const queryClient = createQueryClient();
  render(
    <QueryClientProvider client={queryClient}>
      <WorkspaceShellSessionContext.Provider
        value={{
          openAuth: vi.fn(),
          signOut: vi.fn(),
          status: "authenticated",
          user: { id: userId, recoveryEmail: null, username: "minh" },
        }}
      >
        <MemoryRouter initialEntries={[initialEntry]}>
          <Popover>
            <WorkspaceShellNotifications onNavigate={onNavigate} />
          </Popover>
          <Location />
        </MemoryRouter>
      </WorkspaceShellSessionContext.Provider>
    </QueryClientProvider>,
  );
  return queryClient;
}

function invitationsObserver(queryClient: QueryClient) {
  return queryClient.getQueryCache().find({
    queryKey: [...organizationsService.queryKey, "invitations", userId],
  })?.observers[0];
}

describe("Invitation notifications", () => {
  it("counts pending invitations on the bell and lists them", async () => {
    vi.spyOn(organizationsService, "invitations").mockResolvedValue(
      invitations,
    );

    renderNotifications();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", {
        name: "Notifications, 2 pending invitations",
      }),
    );

    expect(
      screen.getByRole("link", { name: /Invitation to Team Gió/ }),
    ).toHaveTextContent("@linh invited you");
    expect(
      screen.getByRole("link", { name: /Invitation to Team Sông/ }),
    ).toHaveTextContent("@someone invited you");
  });

  it("opens the Invitations tab from a notification and closes the popover", async () => {
    vi.spyOn(organizationsService, "invitations").mockResolvedValue(
      invitations,
    );
    const onNavigate = vi.fn();

    renderNotifications({ onNavigate });
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: /^Notifications, 2/ }),
    );
    const link = screen.getByRole("link", { name: /Invitation to Team Gió/ });
    expect(link).toHaveAttribute("href", "/organization?tab=invitations");
    await user.click(link);

    expect(screen.getByText(/^Location:/)).toHaveTextContent(
      "Location: /organization?tab=invitations",
    );
    expect(onNavigate).toHaveBeenCalledTimes(1);
    expect(
      screen.queryByRole("link", { name: /Invitation to Team Gió/ }),
    ).not.toBeInTheDocument();
  });

  it("lists every one of a hundred invitations and counts them for screen readers", async () => {
    vi.spyOn(organizationsService, "invitations").mockResolvedValue(
      Array.from({ length: 100 }, (_, index) => ({
        ...invitations[0],
        id: `invitation-${index}`,
        organizationName: `Team ${index + 1}`,
      })),
    );

    renderNotifications();
    const bell = await screen.findByRole("button", {
      name: /Notifications, 100 pending invitations$/,
    });
    expect(bell).toHaveTextContent("99+");
    await userEvent.setup().click(bell);

    expect(screen.getAllByRole("listitem")).toHaveLength(100);
  });

  it("says the user is all caught up when nobody has invited them", async () => {
    vi.spyOn(organizationsService, "invitations").mockResolvedValue([]);

    renderNotifications();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Notifications" }),
    );

    expect(screen.getByText(/You're all caught up/)).toBeVisible();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("shows a skeleton while the invitations load, then the list", async () => {
    let resolve!: (value: OrganizationInvitation[]) => void;
    vi.spyOn(organizationsService, "invitations").mockReturnValue(
      new Promise((done) => {
        resolve = done;
      }),
    );

    renderNotifications();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Notifications" }),
    );

    expect(
      within(screen.getByRole("dialog")).getByText("Notifications"),
    ).toBeVisible();
    expect(screen.queryByText(/You're all caught up/)).not.toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();

    await act(async () => resolve(invitations));

    expect(
      await screen.findByRole("link", { name: /Invitation to Team Gió/ }),
    ).toBeVisible();
  });

  it("offers to try again when the invitations cannot be loaded", async () => {
    const load = vi
      .spyOn(organizationsService, "invitations")
      .mockRejectedValueOnce(new Error("Invitations are unavailable."))
      .mockResolvedValue(invitations);

    renderNotifications();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Notifications" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Notifications could not be loaded.",
    );
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(
      await screen.findByRole("link", { name: /Invitation to Team Gió/ }),
    ).toBeVisible();
    expect(load).toHaveBeenCalledTimes(2);
  });

  it.each([
    { path: "/tools", refetches: true },
    { path: "/playground", refetches: false },
  ])(
    "sets refetching on focus and reconnect to $refetches at $path",
    async ({ path, refetches }) => {
      vi.spyOn(organizationsService, "invitations").mockResolvedValue([]);

      const queryClient = renderNotifications({ initialEntry: path });
      await screen.findByRole("button", { name: "Notifications" });
      const options = invitationsObserver(queryClient)?.options;

      // Playground keeps its setup stable while a chat or call is running.
      expect(options?.refetchOnWindowFocus).toBe(refetches);
      expect(options?.refetchOnReconnect).toBe(refetches);
    },
  );
});

describe("Agent account invitations", () => {
  beforeEach(() => {
    vi.spyOn(organizationsService, "invitations").mockResolvedValue([]);
  });

  async function openInvitation(ui = userEvent.setup()) {
    renderNotifications();
    await ui.click(
      await screen.findByRole("button", {
        name: "Notifications, 1 pending invitation",
      }),
    );

    return ui;
  }

  it.each([
    ["Accept", "acceptInvitation"],
    ["Decline", "declineInvitation"],
  ] as const)(
    "answers with %s and drops the invitation",
    async (name, method) => {
      vi.spyOn(agentService, "listInvitations")
        .mockResolvedValueOnce([poolInvitation])
        .mockResolvedValue([]);
      const answer = vi.spyOn(agentService, method).mockResolvedValue();
      const user = await openInvitation();

      expect(screen.getByText("Invitation to a Claude account")).toBeVisible();
      expect(screen.getByText(/@lan invited you/)).toBeVisible();
      await user.click(screen.getByRole("button", { name }));

      expect(answer).toHaveBeenCalledWith(poolInvitation.id);
      expect(await screen.findByText(/You're all caught up/)).toBeVisible();
    },
  );

  it("drops an invitation the owner canceled meanwhile", async () => {
    vi.spyOn(agentService, "listInvitations")
      .mockResolvedValueOnce([poolInvitation])
      .mockResolvedValue([]);
    vi.spyOn(agentService, "acceptInvitation").mockRejectedValue(
      new Error("This invitation is no longer available."),
    );
    const user = await openInvitation();

    await user.click(screen.getByRole("button", { name: "Accept" }));

    expect(await screen.findByText(/You're all caught up/)).toBeVisible();
  });

  it("still lists them when organization invitations cannot be loaded", async () => {
    vi.spyOn(organizationsService, "invitations").mockRejectedValue(
      new Error("Invitations are unavailable."),
    );
    vi.spyOn(agentService, "listInvitations").mockResolvedValue([
      poolInvitation,
    ]);
    await openInvitation();

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Some notifications could not be loaded.",
    );
    expect(screen.getByRole("button", { name: "Accept" })).toBeVisible();
  });
});
