import type { PropsWithChildren } from "react";
import type { LucideIcon } from "lucide-react";

import Center from "@/components/ui/center";
import { TableCell, TableRow } from "@/components/ui/table";

interface OrganizationManageEmptyProps extends PropsWithChildren {
  columns: number;
  description: string;
  icon: LucideIcon;
  title: string;
}

/** The body of a My organizations table with nothing to list, and what to do. */
export default function OrganizationManageEmpty({
  children,
  columns,
  description,
  icon: Icon,
  title,
}: OrganizationManageEmptyProps) {
  return (
    <TableRow className="hover:bg-transparent">
      <TableCell className="py-10 whitespace-normal" colSpan={columns}>
        {/* As wide as what is visible: the columns may be wider than a phone. */}
        <Center className="sticky left-2 w-[calc(100cqw-1rem)] flex-col gap-3 text-center">
          <Center className="size-11 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600">
            <Icon aria-hidden="true" className="size-5" />
          </Center>

          <div className="max-w-xs space-y-1">
            <p className="text-sm font-semibold text-zinc-900">{title}</p>

            <p className="text-xs/relaxed text-zinc-500">{description}</p>
          </div>

          {children}
        </Center>
      </TableCell>
    </TableRow>
  );
}
