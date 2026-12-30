import type { PropsWithChildren } from "react";
import { tv } from "tailwind-variants";

import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { columnHead } from "@/routes/organization/components/organization-manage-column-head";

const membersTable = tv({
  base: "rounded-xl border border-zinc-200 bg-white shadow-xs transition-opacity",
  // The numbers of the last range stay, dimmed, until the new ones arrive.
  variants: { stale: { true: "opacity-60" } },
});

interface OrganizationMembersTableProps extends PropsWithChildren {
  stale?: boolean;
}

/**
 * The columns of the members list. Its children are the rows. A small screen
 * scrolls the same table sideways.
 */
export default function OrganizationMembersTable({
  children,
  stale,
}: OrganizationMembersTableProps) {
  return (
    <Table
      aria-busy={stale}
      className="text-xs"
      containerProps={{ className: membersTable({ stale }) }}
    >
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead
            className={columnHead({
              className: "w-[26%] pl-4",
            })}
          >
            Member
          </TableHead>

          <TableHead className={columnHead({ className: "w-[20%]" })}>
            <Tooltip>
              <TooltipTrigger className="cursor-help rounded-sm uppercase underline decoration-zinc-300 decoration-dotted underline-offset-4 outline-hidden focus-visible:ring-2 focus-visible:ring-ring">
                Traffic
              </TooltipTrigger>

              <TooltipContent>
                Share of all requests in this period
              </TooltipContent>
            </Tooltip>
          </TableHead>

          <TableHead className={columnHead({ className: "w-[12%]" })}>
            Requests
          </TableHead>

          <TableHead className={columnHead({ className: "w-[12%]" })}>
            Tokens
          </TableHead>

          <TableHead className={columnHead({ className: "w-[12%]" })}>
            Joined
          </TableHead>

          <TableHead
            className={columnHead({
              numeric: true,
              className: "pr-4",
            })}
          >
            Actions
          </TableHead>
        </TableRow>
      </TableHeader>

      <TableBody>{children}</TableBody>
    </Table>
  );
}
