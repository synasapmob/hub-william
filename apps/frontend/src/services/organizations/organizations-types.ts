import type { AgentPoolUsageMetric } from "@/services/agent/agent-types";

export interface Organization {
  createdAt: string;
  description: string | null;
  id: string;
  // The organization the viewer's Organization pages open with. Creating or
  // joining one, or choosing it, makes it the default; none is until then.
  isDefault: boolean;
  name: string;
  role: "owner" | "member";
}

// An organization as My organizations lists it: its owner, and the agent and
// member counts its Overview reports.
export interface OrganizationSummary extends Organization {
  agentCount: number;
  memberCount: number;
  ownerUsername: string;
}

export interface CreateOrganizationInput {
  description: string;
  name: string;
}

export interface OrganizationInvitation {
  createdAt: string;
  id: string;
  invitedByUsername: string | null;
  organizationId: string;
  organizationName: string;
}

export interface OrganizationAgent {
  accountLabel: string | null;
  availabilityStatus: string;
  createdAt: string;
  id: string;
  ownerUsername: string;
  provider: string;
  rateLimitedUntil: string | null;
  validationUrl?: string;
}

export interface OrganizationAgentDetails extends OrganizationAgent {
  plan: string;
  usage: AgentPoolUsageMetric[];
}

export interface OrganizationMember {
  id: string;
  invitedAt: string;
  invitedByUsername: string | null;
  joinedAt: string | null;
  role: "owner" | "member";
  status: "accepted" | "pending";
  username: string;
}

// All the models of one provider, within a day or an hour.
export interface OrganizationUsageDayProvider {
  knownTotalTokens: number;
  provider: string;
  requests: number;
  tokenKnownRequests: number;
}

export interface OrganizationUsageDay {
  // The UTC day, "2026-12-31". In an hourly report, the start of the hour,
  // "2026-12-31T05:00:00Z".
  date: string;
  knownTotalTokens: number;
  // Empty in a row without usage.
  providers: OrganizationUsageDayProvider[];
  requests: number;
  tokenKnownRequests: number;
}

export interface OrganizationOverview {
  agentCount: number;
  agents: OrganizationAgent[];
  dailyUsage: OrganizationUsageDay[];
  knownCachedTokens: number;
  knownInputTokens: number;
  knownOutputTokens: number;
  memberCount: number;
  organization: Organization;
  periodDays: number;
  requests: number;
  tokenKnownRequests: number;
}

export interface OrganizationUsageBreakdown {
  connectionId: string | null;
  knownCachedTokens: number;
  knownInputTokens: number;
  knownOutputTokens: number;
  memberId: string;
  model: string | null;
  provider: string;
  requests: number;
  tokenKnownRequests: number;
  username: string;
}

export interface OrganizationUsage {
  breakdown: OrganizationUsageBreakdown[];
  dailyUsage: OrganizationUsageDay[];
  knownCachedTokens: number;
  knownInputTokens: number;
  knownOutputTokens: number;
  periodDays: number;
  requests: number;
  tokenKnownRequests: number;
}

export interface OrganizationUsageFilters {
  connectionId?: string;
  days: number;
  // One row per hour, counted back from the current one, instead of per UTC day.
  // The API takes it for 1 or 2 days.
  hourly?: boolean;
  memberId?: string;
  model?: string;
}
