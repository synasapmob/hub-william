import { keepPreviousData, skipToken, useQuery } from "@tanstack/react-query";
import { tv } from "tailwind-variants";

import Flex from "@/components/ui/flex";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useOrganizationContext } from "@/hooks/use-organization-context";
import {
  useOrganizationMembersQuery,
  useOrganizationUsageQuery,
} from "@/hooks/use-organization-queries";
import OrganizationError from "@/routes/organization/components/organization-error";
import OrganizationUsageChart from "@/routes/organization/components/organization-usage-chart";
import {
  formatCount,
  formatShare,
  formatTokenCount,
  formatUsageTokens,
} from "@/routes/organization/utils/organization-format";
import { organizationsService } from "@/services/organizations/organizations-service";
import {
  organizationDayTotals,
  organizationMembersUsage,
  organizationRangeHourly,
  organizationRowTotals,
  organizationShare,
  organizationTokensKnown,
} from "@/utils/utils.organization-usage";

import OrganizationMetric from "./organization-metric";
import OrganizationOverviewSkeleton from "./organization-overview-skeleton";
import OrganizationTopProviders from "./organization-top-providers";
import OrganizationTrend from "./organization-trend";

const report = tv({
  base: "space-y-4 transition-opacity",
  // The numbers of the last range stay, dimmed, until the new ones arrive.
  variants: { stale: { true: "opacity-60" } },
});

export default function OrganizationOverviewReport() {
  const { days, organization } = useOrganizationContext();
  const membersQuery = useOrganizationMembersQuery();
  const usageQuery = useOrganizationUsageQuery();
  // Twice the range, for its first half: the period to compare this one with.
  const previousQuery = useQuery({
    placeholderData: keepPreviousData,
    queryFn: organization
      ? () =>
          organizationsService.overview(organization.id, {
            days: days * 2,
            hourly: organizationRangeHourly(days),
          })
      : skipToken,
    queryKey: [
      ...organizationsService.queryKey,
      organization?.id ?? null,
      "overview",
      days * 2,
    ],
    select: (overview) =>
      organizationDayTotals(
        overview.dailyUsage.slice(0, overview.dailyUsage.length / 2),
      ),
  });
  const failedQueries = [membersQuery, usageQuery, previousQuery].filter(
    (query) => query.isLoadingError,
  );
  const previous = previousQuery.data;
  const usage = usageQuery.data;
  const rows = usage?.breakdown ?? [];
  const current = organizationRowTotals(rows);
  const { members } = organizationMembersUsage(membersQuery.data ?? [], rows);
  const activeMembers = members.filter((item) => item.requests > 0);
  // Follows the report on screen, which may still be the last range's.
  const hourly = usage ? organizationRangeHourly(usage.periodDays) : false;
  const stale = usageQuery.isPlaceholderData || previousQuery.isPlaceholderData;

  if (failedQueries[0]?.error) {
    return (
      <OrganizationError
        error={failedQueries[0].error}
        onRetry={() => {
          for (const query of failedQueries) void query.refetch();
        }}
      />
    );
  }

  if (!usage || !previous || !membersQuery.data) {
    return <OrganizationOverviewSkeleton />;
  }

  return (
    <div aria-busy={stale} className={report({ stale })}>
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-zinc-200 bg-zinc-200 shadow-xs lg:grid-cols-4">
        <OrganizationMetric
          label="Requests"
          title={`Compared with the ${hourly ? "24 hours" : `${usage.periodDays} days`} before`}
          value={formatCount(current.requests)}
        >
          <OrganizationTrend
            current={current.requests}
            format={formatCount}
            previous={previous.requests}
          />
        </OrganizationMetric>

        <OrganizationMetric
          label="Tokens"
          title={`Reported by ${formatCount(current.tokenKnownRequests)} of ${formatCount(current.requests)} requests`}
          value={formatUsageTokens(current)}
        >
          {organizationTokensKnown(current) &&
          organizationTokensKnown(previous) ? (
            <OrganizationTrend
              current={current.tokens}
              format={formatTokenCount}
              previous={previous.tokens}
            />
          ) : null}
        </OrganizationMetric>

        <OrganizationMetric
          label="Actives"
          value={formatShare(
            organizationShare(activeMembers.length, members.length),
          )}
        >
          {formatCount(activeMembers.length)} of {formatCount(members.length)}{" "}
          {members.length === 1 ? "member" : "members"}
        </OrganizationMetric>

        <OrganizationTopProviders rows={rows} />
      </div>

      <Tabs
        className="gap-5 rounded-xl border border-zinc-200 bg-white p-4 shadow-xs sm:p-5"
        defaultValue="requests"
      >
        <Flex className="items-center justify-between gap-3">
          <h2 className="font-heading text-sm font-semibold text-zinc-900">
            {hourly ? "Hourly activity" : "Daily activity"}
          </h2>

          <TabsList>
            <TabsTrigger className="px-2.5 text-xs" value="requests">
              Requests
            </TabsTrigger>

            <TabsTrigger className="px-2.5 text-xs" value="tokens">
              Tokens
            </TabsTrigger>
          </TabsList>
        </Flex>

        <TabsContent value="requests">
          <OrganizationUsageChart days={usage.dailyUsage} />
        </TabsContent>

        <TabsContent value="tokens">
          <OrganizationUsageChart days={usage.dailyUsage} metric="tokens" />
        </TabsContent>
      </Tabs>
    </div>
  );
}
