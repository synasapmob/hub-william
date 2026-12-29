import { useOrganizationUsageQuery } from "@/hooks/use-organization-queries";
import OrganizationError from "@/routes/organization/components/organization-error";
import OrganizationUsageChart from "@/routes/organization/components/organization-usage-chart";
import OrganizationUsageChartSkeleton from "@/routes/organization/components/organization-usage-chart-skeleton";

interface OrganizationMemberChartProps {
  connectionId?: string;
  memberId: string;
  model?: string;
}

/** A member's requests by day, within the filters of the page. */
export default function OrganizationMemberChart(
  filters: OrganizationMemberChartProps,
) {
  const usageQuery = useOrganizationUsageQuery(filters);

  if (usageQuery.isLoadingError) {
    return (
      <OrganizationError
        error={usageQuery.error}
        onRetry={() => void usageQuery.refetch()}
      />
    );
  }

  if (!usageQuery.data) return <OrganizationUsageChartSkeleton />;

  return <OrganizationUsageChart days={usageQuery.data.dailyUsage} />;
}
