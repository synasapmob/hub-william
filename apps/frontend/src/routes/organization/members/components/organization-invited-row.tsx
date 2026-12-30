import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { toast } from "sonner";

import { TableCell, TableRow } from "@/components/ui/table";
import { organizationsService } from "@/services/organizations/organizations-service";
import type {
  Organization,
  OrganizationMember,
} from "@/services/organizations/organizations-types";

import OrganizationMemberAction from "./organization-member-action";
import OrganizationMemberName from "./organization-member-name";

interface OrganizationInvitedRowProps {
  member: OrganizationMember;
  organization: Organization;
}

/** Someone who has not accepted yet, whose invitation the owner can cancel. */
export default function OrganizationInvitedRow({
  member,
  organization,
}: OrganizationInvitedRowProps) {
  const queryClient = useQueryClient();
  const cancelMutation = useMutation({
    mutationFn: () =>
      organizationsService.removeMember(organization.id, member.username),
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: [...organizationsService.queryKey, organization.id],
      }),
    onError: (error) => toast.error(error.message),
  });

  return (
    <TableRow className="text-zinc-500 hover:bg-transparent">
      <TableCell className="h-12 pl-4">
        <OrganizationMemberName badge="Invited" name={`@${member.username}`} />
      </TableCell>

      <TableCell>—</TableCell>

      <TableCell>—</TableCell>

      <TableCell>—</TableCell>

      <TableCell>—</TableCell>

      <TableCell className="pr-4 text-right">
        {organization.role === "owner" ? (
          <OrganizationMemberAction
            disabled={cancelMutation.isPending}
            icon={X}
            label={cancelMutation.isPending ? "Canceling…" : "Cancel"}
            onClick={() => cancelMutation.mutate()}
            target={`invitation of @${member.username}`}
          />
        ) : null}
      </TableCell>
    </TableRow>
  );
}
