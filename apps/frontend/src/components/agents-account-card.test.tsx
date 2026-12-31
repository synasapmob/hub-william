import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import type { AgentPool } from "@/services/agent/agent-types";

import AgentsAccountCard from "./agents-account-card";

const account = {
  accountLabel: "de**mo@exa**.com",
  agent: "ChatGPT",
  availability: { status: "active" },
  id: "11111111-1111-4111-8111-111111111111",
  plan: "Plus",
  usage: [{ label: "Weekly limit", value: "40% remaining" }],
} satisfies Partial<AgentPool>;

beforeEach(() => {
  // jsdom has no ResizeObserver, which the tooltip measures itself with.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => vi.unstubAllGlobals());

function renderCard(state: Partial<AgentPool>) {
  render(
    <TooltipProvider>
      <AgentsAccountCard
        account={{ ...account, ...state }}
        dialogId="account-details"
        onOpen={vi.fn()}
        ownerUsername="minh"
        selected={false}
      />
    </TooltipProvider>,
  );
}

describe("AgentsAccountCard", () => {
  it.each<[string, Partial<AgentPool>]>([
    ["Active", {}],
    ["Active", { availability: { status: "half_open" } }],
    [
      "Exhausted",
      { usage: [{ label: "Weekly limit", value: "0% remaining" }] },
    ],
    ["Cooling down", { availability: { status: "rate_limited" } }],
  ])("shows the %s status without red", (label, state) => {
    renderCard(state);

    const badge = screen.getByText(label);

    expect(badge).toHaveAttribute("data-variant", "secondary");
    expect(screen.getByRole("button")).not.toHaveClass("border-red-300");
  });

  it("shows the account, its plan, and who linked it", () => {
    renderCard({});

    expect(screen.getByText("ChatGPT Plus")).toBeInTheDocument();
    expect(screen.getByText("Linked by @minh")).toBeInTheDocument();
  });

  it("shows the usage in a tooltip", async () => {
    renderCard({});

    // Focus opens the tooltip at once; hovering waits for its delay.
    await userEvent.tab();

    expect(screen.getByRole("tooltip")).toHaveTextContent(
      "Weekly limit: 40% remaining",
    );
  });

  it.each<[string, Partial<AgentPool>]>([
    ["needs a login", { availability: { status: "reauth_required" } }],
    [
      "has no usage to read",
      { usage: [{ label: "Usage", value: "Unavailable" }] },
    ],
  ])("has no tooltip when the account %s", async (_, state) => {
    renderCard(state);

    await userEvent.tab();

    expect(screen.getByRole("button")).toHaveFocus();
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
  });

  it("turns red when the login must be reconnected", () => {
    renderCard({ availability: { status: "reauth_required" } });

    expect(screen.getByText("Needs Login")).toHaveAttribute(
      "data-variant",
      "destructive",
    );
    expect(screen.getByRole("button")).toHaveClass("border-red-300");
  });
});
