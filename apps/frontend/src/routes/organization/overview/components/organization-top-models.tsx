import { Link } from "react-router";
import { tv } from "tailwind-variants";

import {
  formatCount,
  formatShare,
} from "@/routes/organization/utils/organization-format";
import type { OrganizationUsageBreakdown } from "@/services/organizations/organizations-types";
import {
  organizationModelsUsage,
  organizationRowTotals,
  organizationShare,
} from "@/utils/utils.organization-usage";

import OrganizationTile from "./organization-tile";

// As many as fit next to the numbers without making their row taller.
const TOP_COUNT = 3;

// Taller where a finger has to hit it.
const line = tv({
  base: "relative flex h-4 items-center justify-between gap-2 pointer-coarse:h-6",
});

interface OrganizationTopModelsProps {
  rows: OrganizationUsageBreakdown[];
}

/** The most used models, each leading to the members who used it. */
export default function OrganizationTopModels({
  rows,
}: OrganizationTopModelsProps) {
  const total = organizationRowTotals(rows).requests;
  const models = organizationModelsUsage(rows).slice(0, TOP_COUNT);

  return (
    <OrganizationTile label="Top models">
      <ol className="mt-2 text-xs">
        {models.length > 0 ? (
          models.map(({ model, requests }) => (
            <li
              key={model ?? ""}
              className={line()}
              title={`${model ?? "Unknown model"}: ${formatCount(requests)} of ${formatCount(total)} requests`}
            >
              {model ? (
                <Link
                  className="truncate font-medium text-zinc-900 outline-hidden after:absolute after:inset-0 after:rounded-sm hover:underline focus-visible:after:ring-2 focus-visible:after:ring-ring"
                  to={`/organization/members?model=${encodeURIComponent(model)}`}
                >
                  {model}
                </Link>
              ) : (
                <p className="truncate text-zinc-500">Unknown model</p>
              )}

              <p className="text-zinc-500 tabular-nums">
                {formatShare(organizationShare(requests, total))}
              </p>
            </li>
          ))
        ) : (
          <li className={line({ className: "text-zinc-500" })}>
            <p>—</p>

            <p>0%</p>
          </li>
        )}
      </ol>
    </OrganizationTile>
  );
}
