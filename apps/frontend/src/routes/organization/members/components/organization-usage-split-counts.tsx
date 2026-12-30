import { TableCell } from "@/components/ui/table";
import {
  formatCount,
  formatTokenCount,
} from "@/routes/organization/utils/organization-format";
import type { OrganizationUsageBreakdown } from "@/services/organizations/organizations-types";

interface OrganizationUsageSplitCountsProps {
  usage: Pick<
    OrganizationUsageBreakdown,
    "knownInputTokens" | "knownOutputTokens" | "requests" | "tokenKnownRequests"
  >;
}

/** The number cells of a line: requests, input and output. */
export default function OrganizationUsageSplitCounts({
  usage,
}: OrganizationUsageSplitCountsProps) {
  return (
    <>
      <TableCell className="text-right">
        {formatCount(usage.requests)}
      </TableCell>

      <TableCell className="text-right">
        {usage.tokenKnownRequests > 0
          ? formatTokenCount(usage.knownInputTokens)
          : "—"}
      </TableCell>

      <TableCell className="text-right">
        {usage.tokenKnownRequests > 0
          ? formatTokenCount(usage.knownOutputTokens)
          : "—"}
      </TableCell>
    </>
  );
}
