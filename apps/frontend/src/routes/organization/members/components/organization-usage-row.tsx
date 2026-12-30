import type { PropsWithChildren, ReactNode } from "react";

import Flex from "@/components/ui/flex";
import { TableCell, TableRow } from "@/components/ui/table";
import {
  formatCount,
  formatDate,
  formatUsageTokens,
} from "@/routes/organization/utils/organization-format";
import {
  organizationShare,
  type OrganizationUsageTotals,
} from "@/utils/utils.organization-usage";

import OrganizationMemberAction from "./organization-member-action";
import OrganizationMemberName from "./organization-member-name";
import OrganizationShareBar from "./organization-share-bar";

interface OrganizationUsageRowProps extends PropsWithChildren {
  // A button that goes before View usage.
  action?: ReactNode;
  badge?: string;
  // Missing for a line that is not one member.
  joinedAt?: string | null;
  name: string;
  onOpenChange: (open: boolean) => void;
  open: boolean;
  // The requests every share is a part of.
  total: number;
  usage: OrganizationUsageTotals;
}

/** A line of usage in the members table. Its View usage button shows its children. */
export default function OrganizationUsageRow({
  action,
  badge,
  children,
  joinedAt,
  name,
  onOpenChange,
  open,
  total,
  usage,
}: OrganizationUsageRowProps) {
  return (
    <>
      <TableRow>
        <TableCell className="h-12 pl-4 font-medium text-zinc-900">
          <OrganizationMemberName badge={badge} name={name} />
        </TableCell>

        <TableCell>
          <OrganizationShareBar
            share={organizationShare(usage.requests, total)}
          />
        </TableCell>

        <TableCell className="text-zinc-900 tabular-nums">
          {formatCount(usage.requests)}
        </TableCell>

        <TableCell className="text-zinc-600 tabular-nums">
          {formatUsageTokens(usage)}
        </TableCell>

        <TableCell className="text-zinc-600 tabular-nums">
          {joinedAt ? formatDate(joinedAt) : "—"}
        </TableCell>

        <TableCell className="pr-4">
          {/* View usage comes last, so it lines up in rows with nothing else. */}
          <Flex className="justify-end gap-1.5">
            {action}

            <OrganizationMemberAction
              aria-expanded={open}
              label="View usage"
              onClick={() => onOpenChange(!open)}
              target={`of ${name}`}
            />
          </Flex>
        </TableCell>
      </TableRow>

      {open ? (
        <TableRow className="hover:bg-transparent">
          <TableCell className="p-4 whitespace-normal" colSpan={6}>
            {/* What is inside may not widen the columns above it. */}
            <div className="contain-inline-size">{children}</div>
          </TableCell>
        </TableRow>
      ) : null}
    </>
  );
}
