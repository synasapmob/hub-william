import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { OrganizationUsageDay } from "@/services/organizations/organizations-types";

import OrganizationUsageChart from "./organization-usage-chart";

const quiet: OrganizationUsageDay = {
  date: "2026-12-29",
  knownTotalTokens: 0,
  providers: [],
  requests: 0,
  tokenKnownRequests: 0,
};
const busy: OrganizationUsageDay = {
  date: "2026-12-30",
  knownTotalTokens: 900,
  providers: [
    {
      knownTotalTokens: 0,
      provider: "chatgpt",
      requests: 3,
      tokenKnownRequests: 0,
    },
    {
      knownTotalTokens: 900,
      provider: "claude",
      requests: 12,
      tokenKnownRequests: 12,
    },
  ],
  requests: 15,
  tokenKnownRequests: 12,
};

describe("OrganizationUsageChart", () => {
  it("reads out each provider's total, most used first", () => {
    render(<OrganizationUsageChart days={[quiet, busy]} />);

    const days = screen.getAllByRole("listitem").map((day) => day.textContent);

    expect(days).toContain("Dec 29: 0 requests, 0 tokens");
    expect(days).toContain(
      "Dec 30: 15 requests, 900 tokens; Claude: 12 requests, 900 tokens; ChatGPT: 3 requests, — tokens",
    );
  });

  it("names its rows hours when the report is hourly", () => {
    const { rerender } = render(<OrganizationUsageChart days={[busy]} />);
    expect(
      screen.getByRole("list", { name: "Requests by day" }),
    ).toBeInTheDocument();

    rerender(
      <OrganizationUsageChart
        days={[{ ...busy, date: "2026-12-30T17:00:00Z" }]}
        metric="tokens"
      />,
    );
    expect(
      screen.getByRole("list", { name: "Tokens by hour" }),
    ).toBeInTheDocument();
  });

  it("shows the latest day on focus, with unreported tokens as unknown", async () => {
    render(<OrganizationUsageChart days={[quiet, busy]} />);

    await userEvent.tab();

    expect(screen.getByText("15")).toBeInTheDocument();
    expect(screen.getAllByText("900")).toHaveLength(2);
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
