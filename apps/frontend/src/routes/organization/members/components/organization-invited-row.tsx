import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { organizationsService } from "@/services/organizations/organizations-service";
import type {
  Organization,
  OrganizationMember,
} from "@/services/organizations/organizations-types";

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
    <li className="col-span-full grid min-h-12 grid-cols-subgrid items-center px-3 py-2.5 text-zinc-500 sm:px-4">
      <div className="col-span-2 min-w-0 pl-5 lg:col-span-6">
        <p className="truncate" title={`@${member.username}`}>
          @{member.username}
        </p>

        <p className="mt-0.5 text-[11px] text-zinc-400">
          Invited · waiting for them to accept
        </p>
      </div>

      {organization.role === "owner" ? (
        <Button
          className="justify-self-end text-xs lg:col-start-7"
          disabled={cancelMutation.isPending}
          onClick={() => cancelMutation.mutate()}
          size="sm"
          variant="outline"
        >
          {cancelMutation.isPending ? "Canceling…" : "Cancel"}
          <span className="sr-only"> invitation of @{member.username}</span>
        </Button>
      ) : null}
    </li>
  );
}
