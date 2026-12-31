import { Skeleton } from "@/components/ui/skeleton";
import { useOrganizationContext } from "@/hooks/use-organization-context";
import OrganizationUsageChartSkeleton from "@/routes/organization/components/organization-usage-chart-skeleton";
import { organizationRangeHourly } from "@/utils/utils.organization-usage";

import OrganizationTile from "./organization-tile";

const skeletonLines = [0, 1, 2];

// Mirrors OrganizationOverviewReport. Its labels are known before the numbers, so
// they are here already and only the numbers are placeholders.
export default function OrganizationOverviewSkeleton() {
  const { days } = useOrganizationContext();

  return (
    <div className="space-y-4">
      <p role="status" className="sr-only">
        Loading overview
      </p>

      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-zinc-200 bg-zinc-200 shadow-xs lg:grid-cols-4">
        {["Requests", "Tokens", "Actives"].map((label) => (
          <OrganizationTile key={label} label={label}>
            <Skeleton className="mt-1.5 h-5 w-16 bg-zinc-200 sm:h-[1.65rem]" />

            <Skeleton className="mt-2 h-4 w-24 max-w-full bg-zinc-100" />
          </OrganizationTile>
        ))}

        <OrganizationTile label="Top providers">
          <div aria-hidden="true" className="mt-1.5">
            {skeletonLines.map((key) => (
              <div
                key={key}
                className="flex h-5 items-center justify-between gap-2"
              >
                <Skeleton className="h-2.5 w-20 bg-zinc-200" />

                <Skeleton className="h-2.5 w-6 bg-zinc-100" />
              </div>
            ))}
          </div>
        </OrganizationTile>
      </div>

      <section className="rounded-xl border border-zinc-200 bg-white p-4 shadow-xs sm:p-5">
        <h2 className="mb-5 flex h-8 items-center font-heading text-sm font-semibold text-zinc-900">
          {organizationRangeHourly(days) ? "Hourly activity" : "Daily activity"}
        </h2>

        <OrganizationUsageChartSkeleton />
      </section>
    </div>
  );
}
