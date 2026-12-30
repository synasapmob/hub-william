import { Fragment } from "react";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { stickyHead } from "@/routes/organization/components/organization-manage-column-head";
import OrganizationProviderName from "@/routes/organization/components/organization-provider-name";
import { modelLabel } from "@/routes/organization/utils/organization-format";
import type { OrganizationUsageBreakdown } from "@/services/organizations/organizations-types";
import { organizationProvidersUsage } from "@/utils/utils.organization-usage";

import OrganizationUsageSplitCounts from "./organization-usage-split-counts";

interface OrganizationUsageSplitProps {
  // Names the member of each model, for a table that covers several people.
  named?: boolean;
  rows: OrganizationUsageBreakdown[];
}

/** Usage split by provider, each with its total and then its models. */
export default function OrganizationUsageSplit({
  named = false,
  rows,
}: OrganizationUsageSplitProps) {
  return (
    <Table
      className="text-xs"
      // As tall as the chart next to it, legend and dates included. Models past
      // that scroll under the column heads.
      containerProps={{
        "aria-label": "Usage by model",
        className:
          "scroll-shadow-b max-h-53 overflow-y-auto rounded-sm outline-hidden focus-visible:ring-2 focus-visible:ring-ring",
        role: "region",
        tabIndex: 0,
      }}
    >
      <TableHeader className={stickyHead()}>
        <TableRow className="hover:bg-transparent">
          <TableHead className="h-8 text-[11px]">Models</TableHead>

          {named ? (
            <TableHead className="h-8 text-[11px]">Member</TableHead>
          ) : null}

          <TableHead className="h-8 text-right text-[11px]">Requests</TableHead>

          <TableHead className="h-8 text-right text-[11px]">Input</TableHead>

          <TableHead className="h-8 text-right text-[11px]">Output</TableHead>
        </TableRow>
      </TableHeader>

      <TableBody className="tabular-nums">
        {rows.length > 0 ? (
          organizationProvidersUsage(rows).map((group) => (
            <Fragment key={group.provider}>
              <TableRow className="border-t border-b-0 font-medium text-zinc-900 first:border-t-0">
                <TableCell>
                  <OrganizationProviderName provider={group.provider} />
                </TableCell>

                {named ? <TableCell /> : null}

                <OrganizationUsageSplitCounts usage={group} />
              </TableRow>

              {group.models.map((row) => (
                <TableRow
                  key={`${row.memberId}:${row.model}`}
                  className="border-0 text-zinc-500 *:pt-0"
                >
                  <TableCell className="pl-8">
                    <p
                      className="max-w-52 truncate font-mono"
                      title={row.model ?? undefined}
                    >
                      {modelLabel(row.provider, row.model)}
                    </p>
                  </TableCell>

                  {named ? (
                    <TableCell className="wrap-anywhere whitespace-normal">
                      @{row.username}
                    </TableCell>
                  ) : null}

                  <OrganizationUsageSplitCounts usage={row} />
                </TableRow>
              ))}
            </Fragment>
          ))
        ) : (
          <TableRow>
            <TableCell>—</TableCell>

            {named ? <TableCell /> : null}

            <TableCell className="text-right">0</TableCell>

            <TableCell className="text-right">0</TableCell>

            <TableCell className="text-right">0</TableCell>
          </TableRow>
        )}
      </TableBody>
    </Table>
  );
}
