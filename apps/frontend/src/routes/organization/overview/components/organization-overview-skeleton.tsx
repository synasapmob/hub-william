import { Skeleton } from "@/components/ui/skeleton";
import OrganizationUsageChartSkeleton from "@/routes/organization/components/organization-usage-chart-skeleton";

import OrganizationTile from "./organization-tile";

const skeletonLines = [0, 1, 2];

// Mirrors OrganizationOverviewReport. Its labels never change, so they are here
// already and only the numbers are placeholders.
export default function OrganizationOverviewSkeleton() {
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

        <OrganizationTile label="Top models">
          <div aria-hidden="true" className="mt-2">
            {skeletonLines.map((key) => (
              <div
                key={key}
                className="flex h-4 items-center justify-between gap-2 pointer-coarse:h-6"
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
          Daily activity
        </h2>

        <OrganizationUsageChartSkeleton />
      </section>
    </div>
  );
}
