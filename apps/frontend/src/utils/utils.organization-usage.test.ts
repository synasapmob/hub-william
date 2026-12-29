import { describe, expect, it } from "vitest";

import type {
  OrganizationMember,
  OrganizationUsageBreakdown,
} from "@/services/organizations/organizations-types";

import {
  organizationAxisTop,
  organizationDayTotals,
  organizationMembersUsage,
  organizationModelsUsage,
  organizationRowTotals,
  organizationShare,
  organizationTokensKnown,
} from "./utils.organization-usage";

function member(
  username: string,
  status: OrganizationMember["status"] = "accepted",
): OrganizationMember {
  return {
    id: `id-${username}`,
    invitedAt: "2026-09-20T00:00:00Z",
    invitedByUsername: null,
    joinedAt: status === "accepted" ? "2026-09-21T00:00:00Z" : null,
    role: "member",
    status,
    username,
  };
}

function row(
  username: string,
  model: string | null,
  requests: number,
  tokenKnownRequests = requests,
): OrganizationUsageBreakdown {
  return {
    connectionId: null,
    knownCachedTokens: 0,
    knownInputTokens: tokenKnownRequests * 100,
    knownOutputTokens: tokenKnownRequests * 10,
    memberId: `id-${username}`,
    model,
    provider: "claude",
    requests,
    tokenKnownRequests,
    username,
  };
}

describe("organizationMembersUsage", () => {
  it("adds up each member's rows and puts the busiest first", () => {
    const { members } = organizationMembersUsage(
      [member("huy"), member("minh"), member("lan")],
      [row("minh", "a", 3), row("lan", "a", 2), row("lan", "b", 4)],
    );

    expect(
      members.map(({ member: { username }, requests, tokens }) => [
        username,
        requests,
        tokens,
      ]),
    ).toEqual([
      ["lan", 6, 660],
      ["minh", 3, 330],
      ["huy", 0, 0],
    ]);
  });

  it("orders members with the same usage by username", () => {
    const { members } = organizationMembersUsage(
      [member("minh"), member("an"), member("lan")],
      [],
    );

    expect(members.map((item) => item.member.username)).toEqual([
      "an",
      "lan",
      "minh",
    ]);
  });

  it("keeps the usage of people who left or were only invited again apart", () => {
    const former = [row("quang", "a", 5), row("thao", "a", 1)];
    const { formerRows, members } = organizationMembersUsage(
      [member("lan"), member("thao", "pending")],
      [row("lan", "a", 2), ...former],
    );

    expect(formerRows).toEqual(former);
    expect(members.map((item) => item.member.username)).toEqual(["lan"]);
  });
});

describe("organizationModelsUsage", () => {
  it("adds up each model across members and keeps an unnamed model", () => {
    expect(
      organizationModelsUsage([
        row("lan", "a", 1),
        row("minh", "a", 2),
        row("lan", null, 5),
      ]).map(({ model, requests }) => [model, requests]),
    ).toEqual([
      [null, 5],
      ["a", 3],
    ]);
  });
});

describe("usage totals", () => {
  it("counts the requests that reported tokens apart from all requests", () => {
    expect(
      organizationRowTotals([row("lan", "a", 4, 1), row("minh", "a", 2, 0)]),
    ).toEqual({ requests: 6, tokenKnownRequests: 1, tokens: 110 });
  });

  it("adds up days", () => {
    expect(
      organizationDayTotals([
        {
          date: "2026-12-28",
          knownTotalTokens: 30,
          requests: 3,
          tokenKnownRequests: 2,
        },
        {
          date: "2026-12-29",
          knownTotalTokens: 0,
          requests: 1,
          tokenKnownRequests: 0,
        },
      ]),
    ).toEqual({ requests: 4, tokenKnownRequests: 2, tokens: 30 });
  });

  it("is zero without any usage", () => {
    expect(organizationRowTotals([])).toEqual({
      requests: 0,
      tokenKnownRequests: 0,
      tokens: 0,
    });
  });
});

describe("organizationTokensKnown", () => {
  it("tells a real zero from a count nobody reported", () => {
    expect(organizationTokensKnown(organizationRowTotals([]))).toBe(true);
    expect(
      organizationTokensKnown(organizationRowTotals([row("lan", "a", 4, 1)])),
    ).toBe(true);
    expect(
      organizationTokensKnown(organizationRowTotals([row("lan", "a", 4, 0)])),
    ).toBe(false);
  });
});

describe("organizationShare", () => {
  it("is a percentage, and 0 when there is nothing to share", () => {
    expect(organizationShare(1, 4)).toBe(25);
    expect(organizationShare(0, 4)).toBe(0);
    expect(organizationShare(0, 0)).toBe(0);
  });
});

describe("organizationAxisTop", () => {
  it.each([
    [0, 2],
    [1, 2],
    [3, 4],
    [9, 10],
    [10, 10],
    [11, 12],
    [21, 30],
    [47, 50],
    [84, 100],
    [100, 100],
    [102, 120],
    [201, 250],
    [1_240, 1_400],
    [12_800_000, 14_000_000],
  ])("rounds %i up to %i", (maximum, top) => {
    expect(organizationAxisTop(maximum)).toBe(top);
    expect(Number.isInteger(top / 2)).toBe(true);
  });
});
