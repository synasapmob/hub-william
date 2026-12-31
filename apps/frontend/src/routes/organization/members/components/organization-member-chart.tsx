import { useOrganizationUsageQuery } from "@/hooks/use-organization-queries";
import OrganizationError from "@/routes/organization/components/organization-error";
import OrganizationUsageChart from "@/routes/organization/components/organization-usage-chart";
import OrganizationUsageChartSkeleton from "@/routes/organization/components/organization-usage-chart-skeleton";

interface OrganizationMemberChartProps {
  memberId: string;
}

/** A member's requests by day or hour, within the range of the page. */
export default function OrganizationMemberChart({
  memberId,
}: OrganizationMemberChartProps) {
  const usageQuery = useOrganizationUsageQuery({ memberId });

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
