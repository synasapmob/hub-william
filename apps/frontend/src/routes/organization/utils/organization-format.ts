import type {
  AgentPoolAvailabilityStatus,
  AgentProvider,
} from "@/services/agent/agent-types";
import type { OrganizationAgentDetails } from "@/services/organizations/organizations-types";
import { agentPoolAvailabilityLabel } from "@/utils/utils.agent-pools";
import {
  organizationTokensKnown,
  type OrganizationUsageTotals,
} from "@/utils/utils.organization-usage";

export function formatCount(value: number) {
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatTokenCount(value: number) {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 1,
    notation: "compact",
  }).format(value);
}

export function formatRequests(value: number) {
  return `${formatCount(value)} ${value === 1 ? "request" : "requests"}`;
}

export function formatUsageTokens(usage: OrganizationUsageTotals) {
  return organizationTokensKnown(usage) ? formatTokenCount(usage.tokens) : "—";
}

// A small share is not no share.
export function formatShare(share: number) {
  return share > 0 && share < 1 ? "<1%" : `${Math.round(share)}%`;
}

export function providerLabel(value: string) {
  const labels: Record<string, string> = {
    chatgpt: "ChatGPT",
    claude: "Claude",
    deepseek: "DeepSeek",
    gemini: "Gemini",
    grok: "Grok",
  };
  return labels[value.toLowerCase()] ?? value;
}

/**
 * A model's name next to its provider's icon: "claude-opus-5-6" is "opus-5.6".
 *
 * Only Claude's own models lose the prefix. Another provider can serve a Claude
 * model too, and its icon would not say so.
 */
export function modelLabel(provider: string, model: string | null) {
  if (model === null) return "Unknown model";
  if (provider.toLowerCase() !== "claude") return model;

  return model
    .replace(/^claude-/, "")
    .replace(/-(\d+)-(\d{1,2})(?=-|$)/, "-$1.$2");
}

/** The same status label the account has in Workspace, "Exhausted" included. */
export function availabilityLabel(
  agent: Pick<
    OrganizationAgentDetails,
    "availabilityStatus" | "provider" | "usage"
  >,
) {
  return agentPoolAvailabilityLabel({
    agent: providerLabel(agent.provider) as AgentProvider,
    availability: {
      status: agent.availabilityStatus as AgentPoolAvailabilityStatus,
    },
    usage: agent.usage,
  });
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

/** Whether a usage row is an hour, "2026-12-31T05:00:00Z", rather than a day. */
export function isUsageHour(value: string) {
  return value.includes("T");
}

// Usage days are UTC calendar days, so they are read in UTC too: the viewer's
// own time zone could name the day before. An hour is a moment, so it is read on
// the viewer's own clock.
export function formatUsageDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    ...(isUsageHour(value)
      ? { hour: "2-digit", hourCycle: "h23", minute: "2-digit" }
      : { timeZone: "UTC" }),
  }).format(new Date(value));
}

/** The first letters of a name's first and last words: "Team Demo" is "TD". */
export function organizationInitials(name: string) {
  const words = name.normalize("NFC").trim().split(/\s+/);
  const ends = words.length > 1 ? [words[0], words[words.length - 1]] : words;

  return ends
    .map((word) => Array.from(word)[0] ?? "")
    .join("")
    .toUpperCase();
}
