import { providerCatalogueService } from "@/services/provider-catalogue/provider-catalogue-service";
import type {
  AgentPool,
  AgentPoolAvailabilityStatus,
  AgentPoolUsageMetric,
  AgentProvider,
} from "@/services/agent/agent-types";

export const AGENT_PROVIDERS: AgentProvider[] = providerCatalogueService
  .list("agents")
  .map((provider) => provider.label);

export function agentProviderShowsUsage(provider: AgentProvider) {
  return providerCatalogueService.byLabel(provider).usage_metrics;
}

const quotaLabels = [
  "5-hour limit",
  "Weekly limit",
  "Monthly limit",
  "Usage limit",
  "Sonnet weekly",
];

export type AgentPoolAccess =
  "owner" | "joined" | "pending" | "rejected" | "request";

export const agentPoolAccessLabels: Record<AgentPoolAccess, string> = {
  owner: "Owner",
  joined: "Joined",
  pending: "Request pending",
  rejected: "Rejected",
  request: "Open to join",
};

export const agentPoolAvailabilityLabels: Record<
  AgentPoolAvailabilityStatus,
  string
> = {
  active: "Active",
  half_open: "Active",
  rate_limited: "Cooling down",
  reauth_required: "Reconnect required",
};

export function agentAvailabilityStatusLabel(status: string) {
  return (
    agentPoolAvailabilityLabels[status as AgentPoolAvailabilityStatus] ?? status
  );
}

export function agentPoolAccess(pool: AgentPool, username: string | null) {
  if (username === pool.owner.username) return "owner";
  if (pool.members.some((member) => member.username === username))
    return "joined";
  const request = pool.requests.find((item) => item.username === username);
  if (request?.status === "accepted") return "joined";
  if (request) return request.status;
  return "request";
}

export function agentPoolPrimaryUsage(pool: Pick<AgentPool, "usage">) {
  return quotaLabels
    .map((label) => pool.usage.find((metric) => metric.label === label))
    .find((metric) => metric && metric.value !== "Unavailable");
}

export function agentPoolResetCreditCount(metric: AgentPoolUsageMetric) {
  if (metric.label !== "Reset credits") return null;
  const match = /^(\d+)\s+available$/i.exec(metric.value);
  return match ? Number(match[1]) : null;
}

/**
 * The provider takes a moment to publish cleared usage windows, so reflect a
 * successful reset immediately: quota windows restart at 100% and one banked
 * credit is spent. Their reset times and the next credit's expiry are refreshed
 * on the next provider read.
 */
export function agentPoolUsageAfterReset(
  usage: AgentPoolUsageMetric[],
): AgentPoolUsageMetric[] {
  return usage.map((metric) => {
    const creditCount = agentPoolResetCreditCount(metric);
    if (creditCount !== null) {
      return {
        ...metric,
        detail: undefined,
        value: `${Math.max(0, creditCount - 1)} available`,
      };
    }
    if (!quotaLabels.includes(metric.label)) return metric;
    return { ...metric, detail: undefined, value: "100% remaining" };
  });
}

export function agentPoolRemaining(metric: AgentPoolUsageMetric) {
  const match = /^(\d+(?:\.\d+)?)%\s+(remaining|used)$/i.exec(metric.value);
  if (!match) return null;
  const percent = Number(match[1]);
  return Math.max(
    0,
    Math.min(100, match[2].toLowerCase() === "used" ? 100 - percent : percent),
  );
}

// A half-open account has finished cooling down and takes requests again, so
// people see it as active.
function agentPoolIsActive(pool: Pick<AgentPool, "availability">) {
  return ["active", "half_open"].includes(pool.availability.status);
}

export function agentPoolWarning(
  pool: Pick<AgentPool, "agent" | "usage" | "availability">,
) {
  if (!agentPoolIsActive(pool))
    return agentAvailabilityStatusLabel(pool.availability.status);
  const exhausted = agentPoolUsageIssues(pool).find(
    (metric) => agentPoolRemaining(metric) === 0,
  );
  return exhausted ? `${exhausted.label} exhausted` : null;
}

export function agentPoolUsageIssues(pool: Pick<AgentPool, "agent" | "usage">) {
  if (!agentProviderShowsUsage(pool.agent)) return [];
  return pool.usage.filter(
    (metric) =>
      agentPoolRemaining(metric) === 0 || metric.value === "Unavailable",
  );
}

export function agentPoolUsageValue(metric: AgentPoolUsageMetric) {
  const remaining = agentPoolRemaining(metric);
  return remaining === null
    ? metric.value
    : `${Number(remaining.toFixed(1))}% remaining`;
}

const quotaWindows: Record<string, string> = {
  "5-hour limit": "5h",
  "Weekly limit": "weekly",
  "Monthly limit": "monthly",
};

/**
 * What is left of an account's quota in a few words: "72% Usage (5h)". A limit
 * that ran out comes first, so that it explains an Exhausted status.
 */
export function agentPoolUsageSummary(
  pool: Pick<AgentPool, "agent" | "usage">,
) {
  if (!agentProviderShowsUsage(pool.agent)) return null;

  const metric =
    pool.usage.find((item) => agentPoolRemaining(item) === 0) ??
    agentPoolPrimaryUsage(pool);
  if (!metric) return null;

  const remaining = agentPoolRemaining(metric);
  const value =
    remaining === null ? metric.value : `${Number(remaining.toFixed(1))}%`;

  return `${value} Usage (${quotaWindows[metric.label] ?? metric.label})`;
}

export function agentPoolAvailabilityLabel(
  pool: Pick<AgentPool, "agent" | "usage" | "availability">,
) {
  return agentPoolIsActive(pool) && agentPoolWarning(pool)
    ? "Exhausted"
    : agentAvailabilityStatusLabel(pool.availability.status);
}
