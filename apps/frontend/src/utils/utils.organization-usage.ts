import type {
  OrganizationMember,
  OrganizationUsageBreakdown,
  OrganizationUsageDay,
} from "@/services/organizations/organizations-types";

// Tokens add up only the requests whose provider reported them, so a total
// carries how many did.
export interface OrganizationUsageTotals {
  requests: number;
  tokenKnownRequests: number;
  tokens: number;
}

interface OrganizationMemberUsage extends OrganizationUsageTotals {
  member: OrganizationMember;
}

interface OrganizationModelUsage extends OrganizationUsageTotals {
  // Null when the provider did not name the model.
  model: string | null;
}

const noUsage: OrganizationUsageTotals = {
  requests: 0,
  tokenKnownRequests: 0,
  tokens: 0,
};

function addRow(
  totals: OrganizationUsageTotals,
  row: OrganizationUsageBreakdown,
): OrganizationUsageTotals {
  return {
    requests: totals.requests + row.requests,
    tokenKnownRequests: totals.tokenKnownRequests + row.tokenKnownRequests,
    tokens: totals.tokens + row.knownInputTokens + row.knownOutputTokens,
  };
}

function groupRows<Key>(
  rows: OrganizationUsageBreakdown[],
  keyOf: (row: OrganizationUsageBreakdown) => Key,
) {
  const groups = new Map<Key, OrganizationUsageTotals>();
  for (const row of rows) {
    const key = keyOf(row);
    groups.set(key, addRow(groups.get(key) ?? noUsage, row));
  }

  return groups;
}

/** Requests of which none reported tokens leave the count unknown, not zero. */
export function organizationTokensKnown(usage: OrganizationUsageTotals) {
  return usage.requests === 0 || usage.tokenKnownRequests > 0;
}

export function organizationRowTotals(rows: OrganizationUsageBreakdown[]) {
  return rows.reduce(addRow, noUsage);
}

export function organizationDayTotals(days: OrganizationUsageDay[]) {
  return days.reduce<OrganizationUsageTotals>(
    (totals, day) => ({
      requests: totals.requests + day.requests,
      tokenKnownRequests: totals.tokenKnownRequests + day.tokenKnownRequests,
      tokens: totals.tokens + day.knownTotalTokens,
    }),
    noUsage,
  );
}

/**
 * Usage per person in the organization, busiest first and zero included.
 *
 * Usage outlives a membership, so the rows of people who left come back apart:
 * without them the shares would not add up to the organization's total.
 */
export function organizationMembersUsage(
  members: OrganizationMember[],
  rows: OrganizationUsageBreakdown[],
) {
  const accepted = members.filter((member) => member.status === "accepted");
  const acceptedIds = new Set(accepted.map((member) => member.id));
  const usageById = groupRows(rows, (row) => row.memberId);

  return {
    formerRows: rows.filter((row) => !acceptedIds.has(row.memberId)),
    members: accepted
      .map<OrganizationMemberUsage>((member) => ({
        ...(usageById.get(member.id) ?? noUsage),
        member,
      }))
      .sort(
        (a, b) =>
          b.requests - a.requests ||
          a.member.username.localeCompare(b.member.username),
      ),
  };
}

/** Usage per model, most used first. */
export function organizationModelsUsage(rows: OrganizationUsageBreakdown[]) {
  return Array.from(
    groupRows(rows, (row) => row.model),
    ([model, usage]): OrganizationModelUsage => ({ ...usage, model }),
  ).sort(
    (a, b) =>
      b.requests - a.requests || (a.model ?? "").localeCompare(b.model ?? ""),
  );
}

/** `part` as a percentage of `total`. Nothing out of nothing is 0%. */
export function organizationShare(part: number, total: number) {
  return total > 0 ? (part / total) * 100 : 0;
}

// Round numbers to end an axis on, in tenths of a power of ten.
const axisTops = [10, 12, 14, 16, 20, 25, 30, 40, 50, 60, 80];

/**
 * The top of a chart's axis: the first round number at or above `maximum` whose
 * half, the label in the middle, is a whole number too.
 */
export function organizationAxisTop(maximum: number) {
  const power = 10 ** Math.floor(Math.log10(Math.max(maximum, 1)));

  for (const tenths of axisTops) {
    const top = (tenths * power) / 10;
    if (top >= maximum && Number.isInteger(top / 2)) return top;
  }

  return power * 10;
}
