import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSessionContext, {
  type WorkspaceSessionContextValue,
} from "@/components/workspace-shell/workspace-shell-session-context";
import {
  AgentServiceError,
  agentService,
} from "@/services/agent/agent-service";
import type { AgentPool, AgentPoolPerson } from "@/services/agent/agent-types";
import createQueryClient from "@/utils/utils.query-client";

import AgentsRoute from "./route";

function person(username: string): AgentPoolPerson {
  return {
    avatarLabel: username.slice(0, 3),
    joinedAt: "2026-03-05T10:00:00Z",
    username,
  } as AgentPoolPerson;
}

function pool(id: string, accountLabel: string, members: string[]): AgentPool {
  return {
    accountLabel,
    agent: "ChatGPT",
    availability: { status: "active" },
    capacity: 6,
    createdAt: "2026-03-05T10:00:00Z",
    id,
    invitees: [],
    members: members.map(person),
    owner: person(members[0]),
    plan: "Plus",
    usage: [],
  };
}

const guest: WorkspaceSessionContextValue = {
  openAuth: vi.fn(),
  signOut: vi.fn(),
  status: "guest",
  user: null,
};

const signedIn: WorkspaceSessionContextValue = {
  ...guest,
  status: "authenticated",
  user: { id: "user-1", username: "minh" },
} as WorkspaceSessionContextValue;

function renderRoute(session: WorkspaceSessionContextValue) {
  render(
    <MemoryRouter>
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceShellSessionContext.Provider value={session}>
          <TooltipProvider>
            <AgentsRoute />
          </TooltipProvider>
        </WorkspaceShellSessionContext.Provider>
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  // jsdom has no ResizeObserver, which the tooltip and the links measure with.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("AgentsRoute", () => {
  it("asks a guest to sign in without requesting any account", async () => {
    const listPools = vi.spyOn(agentService, "listPools");
    renderRoute(guest);

    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(guest.openAuth).toHaveBeenCalledOnce();
    expect(listPools).not.toHaveBeenCalled();
  });

  it("tells a user without accounts how to get one", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([]);
    renderRoute(signedIn);

    expect(
      await screen.findByRole("heading", { name: "No accounts yet" }),
    ).toBeVisible();
  });

  it("does not claim there are no accounts when the list fails to load", async () => {
    vi.spyOn(agentService, "listPools").mockRejectedValue(new Error("offline"));
    renderRoute(signedIn);

    expect(
      await screen.findByText("The account pools could not be loaded."),
    ).toBeVisible();
    expect(screen.queryByText("No accounts yet")).toBeNull();
  });

  it("filters between all accounts and the joined ones", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([
      pool("pool-1", "ow**ed@exa**.com", ["minh"]),
      pool("pool-2", "sh**ed@exa**.com", ["lan", "minh"]),
    ]);
    renderRoute(signedIn);

    expect(await screen.findByText("ow**ed@exa**.com")).toBeVisible();
    expect(screen.getByText("sh**ed@exa**.com")).toBeVisible();

    await userEvent.click(
      screen.getByRole("combobox", { name: "Filter accounts" }),
    );
    expect(
      screen.getAllByRole("option").map((option) => option.textContent),
    ).toEqual(["All", "Joined"]);
    await userEvent.click(screen.getByRole("option", { name: "Joined" }));

    expect(screen.getByText("sh**ed@exa**.com")).toBeVisible();
    expect(screen.queryByText("ow**ed@exa**.com")).toBeNull();
  });

  it("keeps the order the API lists the accounts in", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([
      pool("pool-2", "la**st@exa**.com", ["lan", "minh"]),
      pool("pool-1", "ol**er@exa**.com", ["minh"]),
    ]);
    renderRoute(signedIn);

    await screen.findByText("la**st@exa**.com");
    expect(
      screen
        .getAllByRole("button", { name: /^Open ChatGPT account/ })
        .map((button) => button.getAttribute("aria-label")),
    ).toEqual([
      "Open ChatGPT account la**st@exa**.com",
      "Open ChatGPT account ol**er@exa**.com",
    ]);
  });

  it("lets the owner invite and remove people under Members", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([
      {
        ...pool("pool-1", "ow**ed@exa**.com", ["minh", "lan"]),
        invitees: [
          {
            avatarLabel: "Hoa",
            invitedAt: "2026-03-06T10:00:00Z",
            username: "hoa",
          },
        ],
      },
    ]);
    vi.spyOn(agentService, "getConnection").mockRejectedValue(new Error());
    const inviteMember = vi
      .spyOn(agentService, "inviteMember")
      .mockRejectedValueOnce(new AgentServiceError("That user is unknown."))
      .mockResolvedValue({
        avatarLabel: "Nam",
        invitedAt: "",
        username: "nam",
      });
    const removeMember = vi
      .spyOn(agentService, "removeMember")
      .mockResolvedValue();
    renderRoute(signedIn);

    await userEvent.click(await screen.findByText("ow**ed@exa**.com"));
    expect(screen.queryByRole("button", { name: "Manage" })).toBeNull();
    await userEvent.click(screen.getByText("Members · 2"));

    expect(screen.getByText("Invited")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Remove minh" })).toBeNull();

    const username = screen.getByRole("textbox", { name: "Invite member" });
    await userEvent.type(username, "nam{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "That user is unknown.",
    );
    expect(username).toHaveValue("nam");

    await userEvent.type(username, "{Enter}");
    await waitFor(() => expect(username).toHaveValue(""));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(inviteMember).toHaveBeenLastCalledWith("pool-1", "nam");

    await userEvent.click(
      screen.getByRole("button", { name: "Cancel invitation of hoa" }),
    );
    expect(removeMember).toHaveBeenLastCalledWith("pool-1", "hoa");
    await userEvent.click(
      await screen.findByRole("button", { name: "Remove lan" }),
    );
    expect(removeMember).toHaveBeenLastCalledWith("pool-1", "lan");
  });

  it("closes the card of an account its owner deleted", async () => {
    // The list is read again after the deletion, which can take seconds.
    vi.spyOn(agentService, "listPools")
      .mockResolvedValueOnce([
        pool("pool-1", "ow**ed@exa**.com", ["minh"]),
        pool("pool-2", "ot**er@exa**.com", ["minh"]),
      ])
      .mockReturnValue(new Promise(() => {}));
    vi.spyOn(agentService, "getConnection").mockRejectedValue(new Error());
    const disconnect = vi
      .spyOn(agentService, "disconnect")
      .mockRejectedValueOnce(new AgentServiceError("Try again later."))
      .mockResolvedValue();
    renderRoute(signedIn);

    await userEvent.click(await screen.findByText("ow**ed@exa**.com"));
    expect(screen.getByRole("button", { name: "Refresh" })).toBeVisible();

    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Try again later.",
    );

    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(disconnect).toHaveBeenLastCalledWith("pool-1");
    expect(screen.queryByText("ow**ed@exa**.com")).toBeNull();
    expect(screen.getByText("ot**er@exa**.com")).toBeVisible();
  });

  it("gives a member no way to change the account", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([
      pool("pool-1", "sh**ed@exa**.com", ["lan", "minh"]),
    ]);
    const getConnection = vi.spyOn(agentService, "getConnection");
    renderRoute(signedIn);

    await userEvent.click(await screen.findByText("sh**ed@exa**.com"));
    await userEvent.click(screen.getByText("Members · 2"));

    expect(screen.getByText("Owner", { selector: "span" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Joined" })).toBeDisabled();
    expect(screen.queryByRole("textbox", { name: "Invite member" })).toBeNull();
    expect(
      screen.queryByRole("button", { name: /Refresh|Delete|Remove/ }),
    ).toBeNull();
    expect(getConnection).not.toHaveBeenCalled();
  });
});
