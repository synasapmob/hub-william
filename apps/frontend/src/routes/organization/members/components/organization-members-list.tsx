import { useState } from "react";
import { UserX } from "lucide-react";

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
import OrganizationMemberAction from "./organization-member-action";
import OrganizationMemberChart from "./organization-member-chart";
import OrganizationMemberRemoveDialog from "./organization-member-remove-dialog";
import OrganizationMembersSkeleton from "./organization-members-skeleton";
import OrganizationMembersTable from "./organization-members-table";
import OrganizationUsageRow from "./organization-usage-row";
import OrganizationUsageSplit from "./organization-usage-split";

// Member ids are UUIDs, so this cannot be one of them.
const FORMER_ID = "former";

export default function OrganizationMembersList() {
  const { organization } = useOrganizationContext();
  // The row that shows its usage. Leaving the page closes it.
  const [openId, setOpenId] = useState<string | null>(null);
  const [removing, setRemoving] = useState<OrganizationMember | null>(null);
  const agentsQuery = useOrganizationAgentsQuery();
  const membersQuery = useOrganizationMembersQuery();
  const usageQuery = useOrganizationUsageQuery();
  const failedQueries = [agentsQuery, membersQuery, usageQuery].filter(
    (query) => query.isLoadingError,
  );
  const rows = usageQuery.data?.breakdown ?? [];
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
      <OrganizationMembersTable stale={usageQuery.isPlaceholderData}>
        {members.map(({ member, ...usage }) => (
          <OrganizationUsageRow
            key={member.id}
            action={
              organization.role === "owner" && member.role !== "owner" ? (
                <OrganizationMemberAction
                  className="text-destructive hover:text-destructive"
                  icon={UserX}
                  label="Remove"
                  onClick={() => setRemoving(member)}
                  target={`@${member.username}`}
                />
              ) : null
            }
            badge={member.role === "owner" ? "Owner" : undefined}
            name={`@${member.username}`}
            onOpenChange={(open) => setOpenId(open ? member.id : null)}
            open={openId === member.id}
            total={total}
            usage={usage}
          >
            <div className="grid gap-6 xl:grid-cols-2">
              <OrganizationMemberChart memberId={member.id} />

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
            onOpenChange={(open) => setOpenId(open ? FORMER_ID : null)}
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
      </OrganizationMembersTable>

      <OrganizationMemberRemoveDialog
        member={removing}
        onClose={() => setRemoving(null)}
        organizationId={organization.id}
      />
    </>
  );
}
