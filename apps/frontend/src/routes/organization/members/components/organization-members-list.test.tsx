import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Outlet, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import type { OrganizationContextValue } from "@/hooks/use-organization-context";
import { organizationsService } from "@/services/organizations/organizations-service";
import type {
  Organization,
  OrganizationMember,
  OrganizationUsageBreakdown,
} from "@/services/organizations/organizations-types";
import createQueryClient from "@/utils/utils.query-client";

import OrganizationMembersList from "./organization-members-list";

const owner: OrganizationMember = {
  id: "11111111-1111-4111-8111-111111111111",
  invitedAt: "2026-10-01T00:00:00Z",
  invitedByUsername: null,
  joinedAt: "2026-10-01T00:00:00Z",
  role: "owner",
  status: "accepted",
  username: "minh",
};
const member: OrganizationMember = {
  ...owner,
  id: "22222222-2222-4222-8222-222222222222",
  role: "member",
  username: "lan",
};
const invited: OrganizationMember = {
  ...member,
  id: "33333333-3333-4333-8333-333333333333",
  joinedAt: null,
  status: "pending",
  username: "linh",
};
const usage: OrganizationUsageBreakdown = {
  connectionId: null,
  knownCachedTokens: 0,
  knownInputTokens: 1000,
  knownOutputTokens: 500,
  memberId: owner.id,
  model: "demo-model",
  provider: "chatgpt",
  requests: 3,
  tokenKnownRequests: 3,
  username: owner.username,
};

beforeEach(() => {
  vi.spyOn(organizationsService, "agents").mockResolvedValue([]);
  vi.spyOn(organizationsService, "members").mockResolvedValue([
    owner,
    member,
    invited,
  ]);
  vi.spyOn(organizationsService, "usage").mockResolvedValue({
    breakdown: [
      usage,
      // Someone who left.
      { ...usage, memberId: "gone", requests: 1, username: "gone" },
    ],
    dailyUsage: [],
    knownCachedTokens: 0,
    knownInputTokens: 2000,
    knownOutputTokens: 1000,
    periodDays: 30,
    requests: 4,
    tokenKnownRequests: 4,
  });
});

afterEach(() => vi.restoreAllMocks());

function renderList(role: Organization["role"], days = 30) {
  const context: OrganizationContextValue = {
    days,
    onDaysChange: vi.fn(),
    organization: {
      createdAt: "2026-10-01T00:00:00Z",
      description: null,
      id: "44444444-4444-4444-8444-444444444444",
      isDefault: true,
      name: "Team Demo",
      role,
    },
  };

  render(
    <QueryClientProvider client={createQueryClient()}>
      <TooltipProvider>
        <MemoryRouter>
          <Routes>
            <Route element={<Outlet context={context} />}>
              <Route element={<OrganizationMembersList />} path="/" />
            </Route>
          </Routes>
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

describe("OrganizationMembersList", () => {
  it.each([
    [1, true],
    [60, false],
  ])("asks for a range of %i days with hourly %s", async (days, hourly) => {
    renderList("owner", days);

    await screen.findByRole("button", { name: "View usage of @minh" });
    expect(organizationsService.usage).toHaveBeenCalledWith(
      "44444444-4444-4444-8444-444444444444",
      { days, hourly },
    );
  });

  it("prints each person's part of the requests, people who left included", async () => {
    renderList("owner");

    const cells = (name: RegExp) =>
      within(screen.getByRole("row", { name }))
        .getAllByRole("cell")
        .map((cell) => cell.textContent);

    await screen.findByRole("button", { name: "View usage of @minh" });
    expect(cells(/@minh/).slice(0, 4)).toEqual([
      "@minhOwner",
      "75%",
      "3",
      "1.5K",
    ]);
    expect(cells(/@lan/).slice(0, 4)).toEqual(["@lan", "0%", "0", "0"]);
    expect(cells(/Former members/).slice(0, 3)).toEqual([
      "Former members",
      "25%",
      "1",
    ]);
  });

  it("lets the owner act on everyone but themselves", async () => {
    renderList("owner");

    await screen.findByRole("button", { name: "Remove @lan" });
    expect(
      screen.getByRole("button", { name: "Cancel invitation of @linh" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Remove @minh" }),
    ).not.toBeInTheDocument();
  });

  it("lets a member only read", async () => {
    renderList("member");

    await screen.findByRole("button", { name: "View usage of @minh" });
    expect(
      screen.queryByRole("button", { name: /Remove|Cancel/ }),
    ).not.toBeInTheDocument();
  });

  it("shows the usage of one member at a time", async () => {
    renderList("member");

    const lan = await screen.findByRole("button", {
      name: "View usage of @lan",
    });
    const minh = screen.getByRole("button", { name: "View usage of @minh" });

    await userEvent.click(lan);
    expect(lan).toHaveAttribute("aria-expanded", "true");

    await userEvent.click(minh);
    expect(lan).toHaveAttribute("aria-expanded", "false");
    expect(await screen.findByText("demo-model")).toBeVisible();

    await userEvent.click(minh);
    expect(screen.queryByText("demo-model")).not.toBeInTheDocument();
  });
});
