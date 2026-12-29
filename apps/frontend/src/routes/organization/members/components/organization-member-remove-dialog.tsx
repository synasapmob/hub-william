import { useMutation, useQueryClient } from "@tanstack/react-query";

import FocusReturnDialogContent from "@/components/focus-return-dialog-content";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { organizationsService } from "@/services/organizations/organizations-service";
import type { OrganizationMember } from "@/services/organizations/organizations-types";

interface OrganizationMemberRemovePanelProps {
  member: OrganizationMember;
  onClose: () => void;
  organizationId: string;
}

// Keyed by member so a failed attempt never leaks into the next one.
function OrganizationMemberRemovePanel({
  member,
  onClose,
  organizationId,
}: OrganizationMemberRemovePanelProps) {
  const queryClient = useQueryClient();
  const removeMutation = useMutation({
    mutationFn: () =>
      organizationsService.removeMember(organizationId, member.username),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: [...organizationsService.queryKey, organizationId],
      });
      onClose();
    },
  });

  return (
    <FocusReturnDialogContent className="sm:max-w-md">
      <DialogHeader>
        <DialogTitle>Remove @{member.username}?</DialogTitle>

        <DialogDescription>
          They lose access to this organization and its shared agents. Accounts
          they shared here are unlinked but stay connected in their Workspace.
          Their past usage stays in the totals.
        </DialogDescription>
      </DialogHeader>

      {removeMutation.error ? (
        <p role="alert" className="text-sm text-destructive">
          {removeMutation.error.message}
        </p>
      ) : null}

      <DialogFooter>
        <Button
          disabled={removeMutation.isPending}
          onClick={onClose}
          variant="outline"
        >
          Cancel
        </Button>

        <Button
          disabled={removeMutation.isPending}
          onClick={() => removeMutation.mutate()}
          variant="destructive"
        >
          {removeMutation.isPending ? "Removing…" : "Remove member"}
        </Button>
      </DialogFooter>
    </FocusReturnDialogContent>
  );
}

interface OrganizationMemberRemoveDialogProps {
  // The member to confirm, or null while the dialog is closed.
  member: OrganizationMember | null;
  onClose: () => void;
  organizationId: string;
}

export default function OrganizationMemberRemoveDialog({
  member,
  onClose,
  organizationId,
}: OrganizationMemberRemoveDialogProps) {
  return (
    <Dialog
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      open={member !== null}
    >
      {member ? (
        <OrganizationMemberRemovePanel
          key={member.id}
          member={member}
          onClose={onClose}
          organizationId={organizationId}
        />
      ) : null}
    </Dialog>
  );
}
