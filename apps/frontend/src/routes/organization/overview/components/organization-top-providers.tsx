import { tv } from "tailwind-variants";

import OrganizationProviderName from "@/routes/organization/components/organization-provider-name";
import {
  formatCount,
  formatShare,
  providerLabel,
} from "@/routes/organization/utils/organization-format";
import type { OrganizationUsageBreakdown } from "@/services/organizations/organizations-types";
import {
  organizationProvidersUsage,
  organizationRowTotals,
  organizationShare,
} from "@/utils/utils.organization-usage";

import OrganizationTile from "./organization-tile";

// As many as fit next to the numbers of the other tiles.
const TOP_COUNT = 3;

const line = tv({ base: "flex h-5 items-center justify-between gap-2" });

interface OrganizationTopProvidersProps {
  rows: OrganizationUsageBreakdown[];
}

/** The most used providers, each with all of its models added up. */
export default function OrganizationTopProviders({
  rows,
}: OrganizationTopProvidersProps) {
  const total = organizationRowTotals(rows).requests;
  const providers = organizationProvidersUsage(rows).slice(0, TOP_COUNT);

  return (
    <OrganizationTile label="Top providers">
      <ol className="mt-1.5 text-xs">
        {providers.length > 0 ? (
          providers.map(({ provider, requests }) => (
            <li
              key={provider}
              className={line({ className: "font-medium text-zinc-900" })}
              title={`${providerLabel(provider)}: ${formatCount(requests)} of ${formatCount(total)} requests`}
            >
              <OrganizationProviderName provider={provider} />

              <p className="font-normal text-zinc-500 tabular-nums">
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
