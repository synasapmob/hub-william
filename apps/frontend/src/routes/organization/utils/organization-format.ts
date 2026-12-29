import {
  AGENT_PROVIDERS,
  agentAvailabilityStatusLabel,
} from "@/utils/utils.agent-pools";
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

/** Whether the website lists the accounts of a provider, named as the API names it. */
export function isListedProvider(value: string) {
  return AGENT_PROVIDERS.some((label) => label === providerLabel(value));
}

export function availabilityLabel(value: string) {
  return agentAvailabilityStatusLabel(value);
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

// Usage days are UTC calendar days, so they are read in UTC too: the viewer's
// own time zone could name the day before.
export function formatUsageDay(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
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
