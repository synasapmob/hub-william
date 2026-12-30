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

const line = tv({ base: "flex h-4 items-center justify-between gap-2" });

const name = tv({
  base: "truncate",
  variants: {
    known: { true: "font-medium text-zinc-900", false: "text-zinc-500" },
  },
});

interface OrganizationTopModelsProps {
  rows: OrganizationUsageBreakdown[];
}

/** The most used models. */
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
              <p className={name({ known: model !== null })}>
                {model ?? "Unknown model"}
              </p>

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
