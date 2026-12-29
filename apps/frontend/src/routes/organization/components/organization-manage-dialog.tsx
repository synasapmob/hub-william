import { useRef, useState } from "react";

import FocusReturnDialogContent from "@/components/focus-return-dialog-content";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type {
  OrganizationInvitation,
  OrganizationSummary,
} from "@/services/organizations/organizations-types";

import { badgeCount } from "@/utils/utils.badge-count";
import {
  MY_ORGANIZATION_TAB,
  ORGANIZATION_INVITATIONS_TAB,
  type OrganizationManageTab,
} from "@/utils/utils.organization-tabs";

import { ORGANIZATION_NAME_FIELD_ID } from "./organization-create-form";
import OrganizationInvitationCount from "./organization-invitation-count";
import OrganizationManageInvitations from "./organization-manage-invitations";
import OrganizationManageRemoveDialog from "./organization-manage-remove-dialog";
import OrganizationManageTable from "./organization-manage-table";

interface OrganizationManageDialogProps {
  invitations: OrganizationInvitation[];
  invitationsError: Error | null;
  invitationsLoading: boolean;
  onChosen: (organization: OrganizationSummary) => void;
  onClose: () => void;
  // The viewer joined an organization, which is now their default.
  onJoined: () => void;
  onRetryInvitations: () => void;
  onRetryOrganizations: () => void;
  onTabChange: (tab: OrganizationManageTab) => void;
  organizations: OrganizationSummary[];
  organizationsError: Error | null;
  organizationsLoading: boolean;
  selectedId: string | null;
  // Null while the dialog is closed.
  tab: OrganizationManageTab | null;
}

export default function OrganizationManageDialog({
  invitations,
  invitationsError,
  invitationsLoading,
  onChosen,
  onClose,
  onJoined,
  onRetryInvitations,
  onRetryOrganizations,
  onTabChange,
  organizations,
  organizationsError,
  organizationsLoading,
  selectedId,
  tab,
}: OrganizationManageDialogProps) {
  const [removing, setRemoving] = useState<OrganizationSummary | null>(null);
  // Set when New organization closes the dialog, to say where focus goes next.
  const creatingRef = useRef(false);

  // Closing clears the tab, but the dialog keeps showing it while it fades out.
  const [shownTab, setShownTab] = useState<OrganizationManageTab>(
    tab ?? MY_ORGANIZATION_TAB,
  );
  if (tab && tab !== shownTab) setShownTab(tab);

  return (
    <Dialog
      onOpenChange={(open) => {
        if (open) return;

        setRemoving(null);
        onClose();
      }}
      open={tab !== null}
    >
      <FocusReturnDialogContent
        className="flex flex-col gap-5 sm:max-w-4xl"
        onCloseAutoFocus={(event) => {
          if (!creatingRef.current) return;

          creatingRef.current = false;
          event.preventDefault();
          document.getElementById(ORGANIZATION_NAME_FIELD_ID)?.focus();
        }}
      >
        <DialogHeader>
          <DialogTitle>My organizations</DialogTitle>
          <DialogDescription>
            The organizations you belong to, and the ones that invited you.
          </DialogDescription>
        </DialogHeader>

        <Tabs
          className="min-h-0 min-w-0 gap-4"
          onValueChange={(value) => onTabChange(value as OrganizationManageTab)}
          value={shownTab}
        >
          <TabsList className="shrink-0 group-data-horizontal/tabs:h-9">
            <TabsTrigger className="px-3" value={MY_ORGANIZATION_TAB}>
              Joined
              {organizations.length > 0 ? (
                <Badge className="h-4 min-w-4 bg-zinc-200 px-1 text-[10px] text-zinc-700">
                  {badgeCount(organizations.length)}
                </Badge>
              ) : null}
            </TabsTrigger>

            <TabsTrigger className="px-3" value={ORGANIZATION_INVITATIONS_TAB}>
              Invitations
              <OrganizationInvitationCount count={invitations.length} />
            </TabsTrigger>
          </TabsList>

          <TabsContent
            className="flex min-h-48 min-w-0 flex-col"
            value={MY_ORGANIZATION_TAB}
          >
            <OrganizationManageTable
              error={organizationsError}
              loading={organizationsLoading}
              onChosen={onChosen}
              onCreate={() => {
                // Without an organization the page behind is the create form,
                // so closing the dialog on its first field is enough.
                creatingRef.current = true;
                onClose();
              }}
              onRemove={setRemoving}
              onRetry={onRetryOrganizations}
              organizations={organizations}
              selectedId={selectedId}
            />
          </TabsContent>

          <TabsContent
            className="flex min-h-48 min-w-0 flex-col"
            value={ORGANIZATION_INVITATIONS_TAB}
          >
            <OrganizationManageInvitations
              error={invitationsError}
              invitations={invitations}
              loading={invitationsLoading}
              onJoined={onJoined}
              onRetry={onRetryInvitations}
            />
          </TabsContent>
        </Tabs>

        <OrganizationManageRemoveDialog
          onClose={() => setRemoving(null)}
          onRemoved={() => setRemoving(null)}
          organization={removing}
        />
      </FocusReturnDialogContent>
    </Dialog>
  );
}
