import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import type { AgentPool } from "@/services/agent/agent-types";

import AgentsAccountRow from "./agents-account-row";

const owner: AgentPool["owner"] = {
  avatarLabel: "MI",
  joinedAt: "2026-10-01T00:00:00Z",
  share: {
    availablePercent: 100,
    memberCount: 1,
    poolCachedTokens: 0,
    poolInputTokens: 0,
    poolOutputTokens: 0,
    poolUnits: 0,
    userCachedTokens: 0,
    userInputTokens: 0,
    userOutputTokens: 0,
    userUnits: 0,
  },
  usageAvailablePercent: 100,
  username: "minh",
};
const pool: AgentPool = {
  accountLabel: "de**mo@exa**.com",
  agent: "ChatGPT",
  availability: { status: "active" },
  capacity: 5,
  createdAt: "2026-10-01T00:00:00Z",
  id: "11111111-1111-4111-8111-111111111111",
  members: [owner],
  owner,
  plan: "Plus",
  requests: [],
  usage: [{ label: "Weekly limit", value: "40% remaining" }],
};

function renderRow(state: Partial<AgentPool>) {
  render(
    <TooltipProvider>
      <AgentsAccountRow
        onOpen={vi.fn()}
        pool={{ ...pool, ...state }}
        selected={false}
      />
    </TooltipProvider>,
  );
}

describe("AgentsAccountRow", () => {
  it.each<[string, Partial<AgentPool>]>([
    ["Active", {}],
    ["Active", { availability: { status: "half_open" } }],
    [
      "Exhausted",
      { usage: [{ label: "Weekly limit", value: "0% remaining" }] },
    ],
    ["Cooling down", { availability: { status: "rate_limited" } }],
  ])("shows the %s status without red", (label, state) => {
    renderRow(state);

    const badge = screen.getByText(label);

    expect(badge).toHaveAttribute("data-variant", "secondary");
    expect(screen.getByRole("button")).not.toHaveClass("border-red-300");
  });

  it("shows the account, its plan, who linked it and its usage", () => {
    renderRow({});

    expect(screen.getByText("ChatGPT Plus")).toBeInTheDocument();
    expect(screen.getByText("Linked by @minh")).toBeInTheDocument();
    expect(screen.getByText("40% Usage (weekly)")).toBeInTheDocument();
  });

  it("turns red when the login must be reconnected", () => {
    renderRow({ availability: { status: "reauth_required" } });

    expect(screen.getByText("Reconnect required")).toHaveAttribute(
      "data-variant",
      "destructive",
    );
    expect(screen.getByRole("button")).toHaveClass("border-red-300");
  });
});
