import { Skeleton } from "@/components/ui/skeleton";
import { TableCell, TableRow } from "@/components/ui/table";

import OrganizationMembersTable from "./organization-members-table";

const skeletonRows = [0, 1, 2];

// Mirrors OrganizationUsageRow under the real column heads.
export default function OrganizationMembersSkeleton() {
  return (
    <>
      <p role="status" className="sr-only">
        Loading members
      </p>

      <OrganizationMembersTable>
        {skeletonRows.map((key) => (
          <TableRow
            key={key}
            aria-hidden="true"
            className="hover:bg-transparent"
          >
            <TableCell className="h-12 pl-4">
              <Skeleton className="h-3 w-24 bg-zinc-200" />
            </TableCell>

            <TableCell>
              <Skeleton className="h-5 w-36 rounded-full bg-zinc-100" />
            </TableCell>

            <TableCell>
              <Skeleton className="h-3 w-8 bg-zinc-200" />
            </TableCell>

            <TableCell>
              <Skeleton className="h-3 w-10 bg-zinc-200" />
            </TableCell>

            <TableCell>
              <Skeleton className="h-3 w-16 bg-zinc-200" />
            </TableCell>

            <TableCell className="pr-4">
              <Skeleton className="ml-auto h-7 w-20 rounded-lg bg-zinc-100" />
            </TableCell>
          </TableRow>
        ))}
      </OrganizationMembersTable>
    </>
  );
}
