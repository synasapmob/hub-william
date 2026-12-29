import type { PropsWithChildren, ReactNode } from "react";
import { ChevronRight } from "lucide-react";
import { tv } from "tailwind-variants";

import {
  formatRequests,
  formatShare,
  formatUsageTokens,
} from "@/routes/organization/utils/organization-format";
import type { OrganizationMember } from "@/services/organizations/organizations-types";
import {
  organizationShare,
  type OrganizationUsageTotals,
} from "@/utils/utils.organization-usage";

import OrganizationShareBar from "./organization-share-bar";

const usageRow = tv({
  slots: {
    row: "relative col-span-full grid grid-cols-subgrid items-center gap-y-2 px-3 py-2.5 hover:bg-zinc-50 sm:px-4",
    chevron: "size-3.5 shrink-0 text-zinc-400 transition-transform",
  },
  variants: {
    open: { true: { row: "bg-zinc-50", chevron: "rotate-90" } },
  },
});

interface OrganizationUsageRowProps extends PropsWithChildren {
  // The menu at the end of the row.
  action?: ReactNode;
  name: string;
  onOpenChange: (open: boolean) => void;
  open: boolean;
  // People who left have none.
  role?: OrganizationMember["role"];
  // The requests every share is a part of.
  total: number;
  usage: OrganizationUsageTotals;
}

/** A line of usage in the members list. Opening it shows its children. */
export default function OrganizationUsageRow({
  action,
  children,
  name,
  onOpenChange,
  open,
  role,
  total,
  usage,
}: OrganizationUsageRowProps) {
  const { chevron, row } = usageRow({ open });
  const share = organizationShare(usage.requests, total);

  return (
    <li className="col-span-full grid grid-cols-subgrid">
      <div className={row()}>
        <button
          aria-expanded={open}
          className="flex min-w-0 cursor-pointer items-center gap-1.5 text-left font-medium text-zinc-900 outline-hidden after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-ring focus-visible:after:ring-inset"
          onClick={() => onOpenChange(!open)}
          title={name}
        >
          <ChevronRight aria-hidden="true" className={chevron()} />

          <span className="truncate">{name}</span>
        </button>

        <p className="text-zinc-500 capitalize">{role}</p>

        <div className="col-span-2 lg:col-span-1">
          <OrganizationShareBar share={share} />
        </div>

        <p className="text-right text-zinc-900 tabular-nums">
          {formatShare(share)}
        </p>

        <p className="text-zinc-600 tabular-nums lg:text-right">
          {formatRequests(usage.requests)}
        </p>

        <p className="col-span-2 text-right text-zinc-600 tabular-nums lg:col-span-1">
          {formatUsageTokens(usage)} tokens
        </p>

        {/* As tall as the menu, so a row without one is not shorter. */}
        <div className="relative z-10 col-start-3 row-start-1 min-h-7 justify-self-end lg:col-start-7">
          {action}
        </div>
      </div>

      {open ? (
        <div className="col-span-full min-w-0 border-t border-zinc-100 px-3 py-4 sm:px-4">
          {children}
        </div>
      ) : null}
    </li>
  );
}
