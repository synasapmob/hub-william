import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import AgentsProviderIcon from "@/components/agents-provider-icon";
import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import { agentService } from "@/services/agent/agent-service";
import type { AgentPoolInvitation } from "@/services/agent/agent-types";

interface WorkspaceShellPoolInvitationProps {
  invitation: AgentPoolInvitation;
}

/** An invitation to an agent account, which stays hidden until it is accepted. */
export default function WorkspaceShellPoolInvitation({
  invitation,
}: WorkspaceShellPoolInvitationProps) {
  const queryClient = useQueryClient();
  // Also after a failure: the owner may have canceled the invitation.
  const refreshInvitations = () =>
    queryClient.invalidateQueries({
      queryKey: agentService.invitationsQueryKey,
    });
  const acceptMutation = useMutation({
    mutationFn: () => agentService.acceptInvitation(invitation.id),
    onError: (error) => toast.error(error.message),
    onSettled: refreshInvitations,
    onSuccess: () => {
      toast.success(
        `You joined @${invitation.ownerUsername}'s ${invitation.agent} account.`,
      );

      return queryClient.invalidateQueries({
        queryKey: agentService.poolsQueryKey,
      });
    },
  });
  const declineMutation = useMutation({
    mutationFn: () => agentService.declineInvitation(invitation.id),
    onError: (error) => toast.error(error.message),
    onSettled: refreshInvitations,
  });
  const busy = acceptMutation.isPending || declineMutation.isPending;

  return (
    <li className="flex items-start gap-2.5 p-3">
      <AgentsProviderIcon provider={invitation.agent} />

      <div className="min-w-0 flex-1">
        <p className="text-xs font-semibold wrap-anywhere text-zinc-900">
          Invitation to a {invitation.agent} account
        </p>

        <p className="mt-0.5 text-[11px] wrap-anywhere text-zinc-500">
          @{invitation.ownerUsername} invited you. Accept to see and use it.
        </p>

        <Flex className="mt-2 gap-2">
          <Button
            disabled={busy}
            onClick={() => acceptMutation.mutate()}
            size="sm"
          >
            {acceptMutation.isPending ? "Accepting…" : "Accept"}
          </Button>

          <Button
            disabled={busy}
            onClick={() => declineMutation.mutate()}
            size="sm"
            variant="outline"
          >
            Decline
          </Button>
        </Flex>
      </div>
    </li>
  );
}
