import { useState } from "react";
import { tv } from "tailwind-variants";

import { useOrganizationContext } from "@/hooks/use-organization-context";
import {
  useOrganizationAgentsQuery,
  useOrganizationMembersQuery,
  useOrganizationUsageQuery,
} from "@/hooks/use-organization-queries";
import OrganizationError from "@/routes/organization/components/organization-error";
import { formatDate } from "@/routes/organization/utils/organization-format";
import type { OrganizationMember } from "@/services/organizations/organizations-types";
import {
  organizationMembersUsage,
  organizationRowTotals,
} from "@/utils/utils.organization-usage";

import OrganizationInvitedRow from "./organization-invited-row";
import OrganizationMemberChart from "./organization-member-chart";
import OrganizationMemberMenu from "./organization-member-menu";
import OrganizationMemberRemoveDialog from "./organization-member-remove-dialog";
import OrganizationMembersSkeleton from "./organization-members-skeleton";
import OrganizationUsageRow from "./organization-usage-row";
import OrganizationUsageSplit from "./organization-usage-split";

// Member ids are UUIDs, so this can stand in the URL next to them.
const FORMER_ID = "former";

// The list owns the columns and every row takes them over, so they line up at
// the width their longest value needs.
const list = tv({
  base: "grid grid-cols-[minmax(0,1fr)_auto_auto] gap-x-4 divide-y divide-zinc-100 overflow-hidden rounded-xl border border-zinc-200 bg-white text-xs shadow-xs transition-opacity lg:grid-cols-[fit-content(16rem)_auto_minmax(5rem,1fr)_auto_auto_auto_auto]",
  // The numbers of the last range stay, dimmed, until the new ones arrive.
  variants: { stale: { true: "opacity-60" } },
});

interface OrganizationMembersListProps {
  connectionId?: string;
  model?: string;
  onOpen: (id: string | null) => void;
  // The row that is open.
  openId: string | null;
}

export default function OrganizationMembersList({
  connectionId,
  model,
  onOpen,
  openId,
}: OrganizationMembersListProps) {
  const { organization } = useOrganizationContext();
  const [removing, setRemoving] = useState<OrganizationMember | null>(null);
  const agentsQuery = useOrganizationAgentsQuery();
  const membersQuery = useOrganizationMembersQuery();
  const usageQuery = useOrganizationUsageQuery();
  const failedQueries = [agentsQuery, membersQuery, usageQuery].filter(
    (query) => query.isLoadingError,
  );
  const rows = (usageQuery.data?.breakdown ?? []).filter(
    (row) =>
      (!connectionId || row.connectionId === connectionId) &&
      (!model || row.model === model),
  );
  const total = organizationRowTotals(rows).requests;
  const { formerRows, members } = organizationMembersUsage(
    membersQuery.data ?? [],
    rows,
  );

  if (failedQueries[0]?.error) {
    return (
      <OrganizationError
        error={failedQueries[0].error}
        onRetry={() => {
          for (const query of failedQueries) void query.refetch();
        }}
      />
    );
  }

  if (
    !organization ||
    !agentsQuery.data ||
    !membersQuery.data ||
    !usageQuery.data
  ) {
    return <OrganizationMembersSkeleton />;
  }

  return (
    <>
      <ul
        aria-busy={usageQuery.isPlaceholderData}
        className={list({ stale: usageQuery.isPlaceholderData })}
      >
        {members.map(({ member, ...usage }) => (
          <OrganizationUsageRow
            key={member.id}
            action={
              organization.role === "owner" && member.role !== "owner" ? (
                <OrganizationMemberMenu
                  member={member}
                  onRemove={() => setRemoving(member)}
                />
              ) : null
            }
            name={`@${member.username}`}
            onOpenChange={(open) => onOpen(open ? member.id : null)}
            open={openId === member.id}
            role={member.role}
            total={total}
            usage={usage}
          >
            <div className="grid gap-6 xl:grid-cols-2">
              <OrganizationMemberChart
                connectionId={connectionId}
                memberId={member.id}
                model={model}
              />

              <OrganizationUsageSplit
                agents={agentsQuery.data}
                rows={rows.filter((row) => row.memberId === member.id)}
              />
            </div>

            {member.joinedAt ? (
              <p className="mt-4 text-[11px] text-zinc-500">
                Joined {formatDate(member.joinedAt)}
              </p>
            ) : null}
          </OrganizationUsageRow>
        ))}

        {membersQuery.data
          .filter((member) => member.status === "pending")
          .map((member) => (
            <OrganizationInvitedRow
              key={member.id}
              member={member}
              organization={organization}
            />
          ))}

        {formerRows.length > 0 ? (
          <OrganizationUsageRow
            name="Former members"
            onOpenChange={(open) => onOpen(open ? FORMER_ID : null)}
            open={openId === FORMER_ID}
            total={total}
            usage={organizationRowTotals(formerRows)}
          >
            <OrganizationUsageSplit
              agents={agentsQuery.data}
              named
              rows={formerRows}
            />
          </OrganizationUsageRow>
        ) : null}
      </ul>

      <OrganizationMemberRemoveDialog
        member={removing}
        onClose={() => setRemoving(null)}
        organizationId={organization.id}
      />
    </>
  );
}
