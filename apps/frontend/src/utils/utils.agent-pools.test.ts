import { describe, expect, it } from "vitest";

import type {
  AgentPoolAvailability,
  AgentPoolUsageMetric,
} from "@/services/agent/agent-types";

import {
  AGENT_PROVIDERS,
  agentPoolAvailabilityLabel,
  agentPoolPrimaryUsage,
  agentPoolRemaining,
  agentPoolUsageAfterReset,
  agentPoolUsageSummary,
  agentPoolWarning,
} from "./utils.agent-pools";

function poolWithUsage(usage: AgentPoolUsageMetric[]) {
  const availability: AgentPoolAvailability = { status: "active" };
  return { agent: "ChatGPT" as const, usage, availability };
}

describe("agent providers", () => {
  it("lists the supported providers, without the hidden Gemini", () => {
    expect(AGENT_PROVIDERS).toEqual(["ChatGPT", "Claude", "Grok", "DeepSeek"]);
  });
});

describe("agent pool usage summaries", () => {
  it.each(["Weekly limit", "Monthly limit", "Usage limit", "Sonnet weekly"])(
    "uses the reported %s when 5-hour usage is unavailable",
    (label) => {
      const pool = poolWithUsage([
        { label: "5-hour limit", value: "Unavailable" },
        { label: "Prepaid balance", value: "$20.00" },
        { label, value: "60% remaining" },
      ]);
      expect(agentPoolPrimaryUsage(pool)).toEqual({
        label,
        value: "60% remaining",
      });
    },
  );

  it("prefers a reported 5-hour limit regardless of metric order", () => {
    const pool = poolWithUsage([
      { label: "Weekly limit", value: "40% remaining" },
      { label: "5-hour limit", value: "72% remaining" },
    ]);
    expect(agentPoolPrimaryUsage(pool)?.label).toBe("5-hour limit");
  });

  it.each([
    { usage: [] },
    { usage: [{ label: "Usage", value: "Unavailable" }] },
    { usage: [{ label: "Reset credits", value: "2 available" }] },
  ])(
    "does not invent a quota from unavailable or non-quota fields",
    ({ usage }) => {
      expect(agentPoolPrimaryUsage(poolWithUsage(usage))).toBeUndefined();
      expect(agentPoolWarning(poolWithUsage(usage))).toBeNull();
    },
  );

  it.each([
    ["68% used", 32],
    ["32% remaining", 32],
    ["100% used", 0],
    ["$20.00", null],
    ["2 available", null],
    ["Unavailable", null],
  ] as const)(
    "interprets %s without treating other units as percentages",
    (value, expected) => {
      expect(agentPoolRemaining({ label: "Usage", value })).toBe(expected);
    },
  );

  it("reports exhausted secondary limits and prioritizes connection recovery", () => {
    const pool = poolWithUsage([
      { label: "5-hour limit", value: "72% remaining" },
      { label: "Weekly limit", value: "0% remaining" },
    ]);
    expect(agentPoolWarning(pool)).toBe("Weekly limit exhausted");
    pool.availability.status = "reauth_required";
    expect(agentPoolWarning(pool)).toBe("Reconnect required");
    pool.availability.status = "rate_limited";
    expect(agentPoolWarning(pool)).toBe("Cooling down");
  });

  it.each([
    [[["5-hour limit", "100% remaining"]], "100% Usage (5h)"],
    [[["5-hour limit", "28% used"]], "72% Usage (5h)"],
    [
      [
        ["5-hour limit", "72% remaining"],
        ["Weekly limit", "0% remaining"],
      ],
      "0% Usage (weekly)",
    ],
    [[["Usage", "Unavailable"]], null],
  ])("summarizes %j as %s", (metrics, summary) => {
    expect(
      agentPoolUsageSummary(
        poolWithUsage(metrics.map(([label, value]) => ({ label, value }))),
      ),
    ).toBe(summary);
  });

  it("has no summary for a provider without quota numbers", () => {
    expect(
      agentPoolUsageSummary({
        agent: "Grok",
        usage: [{ label: "Weekly limit", value: "40% remaining" }],
      }),
    ).toBeNull();
  });

  it("treats a half-open account like an active one", () => {
    const pool = poolWithUsage([
      { label: "Weekly limit", value: "72% remaining" },
    ]);
    pool.availability.status = "half_open";
    expect(agentPoolWarning(pool)).toBeNull();
    expect(agentPoolAvailabilityLabel(pool)).toBe("Active");

    pool.usage = [{ label: "Weekly limit", value: "0% remaining" }];
    expect(agentPoolWarning(pool)).toBe("Weekly limit exhausted");
    expect(agentPoolAvailabilityLabel(pool)).toBe("Exhausted");
  });

  it("reflects a successful reset before the provider publishes new windows", () => {
    const usage = agentPoolUsageAfterReset([
      { detail: "Resets in 2h", label: "5-hour limit", value: "0% remaining" },
      { detail: "Resets in 4d", label: "Weekly limit", value: "18% remaining" },
      {
        detail: "Resets in 5d 13h",
        label: "Reset credits",
        value: "2 available",
      },
      { label: "Prepaid balance", value: "$20.00" },
    ]);

    expect(usage).toEqual([
      { detail: undefined, label: "5-hour limit", value: "100% remaining" },
      { detail: undefined, label: "Weekly limit", value: "100% remaining" },
      { detail: undefined, label: "Reset credits", value: "1 available" },
      { label: "Prepaid balance", value: "$20.00" },
    ]);
  });
});
