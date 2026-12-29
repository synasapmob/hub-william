import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  formatCount,
  formatTokenCount,
  providerLabel,
} from "@/routes/organization/utils/organization-format";
import type {
  OrganizationAgent,
  OrganizationUsageBreakdown,
} from "@/services/organizations/organizations-types";

interface OrganizationUsageSplitProps {
  agents: OrganizationAgent[];
  // Names the member of each row, for a table that covers several people.
  named?: boolean;
  rows: OrganizationUsageBreakdown[];
}

/** Usage split by model and agent. */
export default function OrganizationUsageSplit({
  agents,
  named = false,
  rows,
}: OrganizationUsageSplitProps) {
  const ownerById = new Map(
    agents.map((agent) => [agent.id, agent.ownerUsername]),
  );

  return (
    <Table className="text-xs">
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          {named ? (
            <TableHead className="h-8 text-[11px]">Member</TableHead>
          ) : null}

          <TableHead className="h-8 text-[11px]">Model and agent</TableHead>

          <TableHead className="h-8 text-right text-[11px]">Requests</TableHead>

          <TableHead className="h-8 text-right text-[11px]">Input</TableHead>

          <TableHead className="h-8 text-right text-[11px]">Output</TableHead>
        </TableRow>
      </TableHeader>

      <TableBody className="tabular-nums">
        {rows.length > 0 ? (
          rows.map((row) => (
            <TableRow
              key={`${row.memberId}:${row.connectionId}:${row.provider}:${row.model}`}
            >
              {named ? (
                <TableCell className="wrap-anywhere whitespace-normal">
                  @{row.username}
                </TableCell>
              ) : null}

              <TableCell className="wrap-anywhere whitespace-normal">
                <p className="font-mono">{row.model ?? "Unknown model"}</p>

                <p className="mt-0.5 text-[11px] text-zinc-500">
                  {providerLabel(row.provider)}
                  {row.connectionId && ownerById.has(row.connectionId)
                    ? ` · @${ownerById.get(row.connectionId)}`
                    : null}
                </p>
              </TableCell>

              <TableCell className="text-right">
                {formatCount(row.requests)}
              </TableCell>

              <TableCell className="text-right">
                {row.tokenKnownRequests > 0
                  ? formatTokenCount(row.knownInputTokens)
                  : "—"}
              </TableCell>

              <TableCell className="text-right">
                {row.tokenKnownRequests > 0
                  ? formatTokenCount(row.knownOutputTokens)
                  : "—"}
              </TableCell>
            </TableRow>
          ))
        ) : (
          <TableRow>
            <TableCell>—</TableCell>

            <TableCell className="text-right">0</TableCell>

            <TableCell className="text-right">0</TableCell>

            <TableCell className="text-right">0</TableCell>
          </TableRow>
        )}
      </TableBody>
    </Table>
  );
}
