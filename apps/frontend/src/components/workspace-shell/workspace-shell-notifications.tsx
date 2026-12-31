import { useQuery } from "@tanstack/react-query";
import { Bell, Mail } from "lucide-react";
import { Link, useMatch } from "react-router";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import Center from "@/components/ui/center";
import {
  PopoverClose,
  PopoverContent,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { agentService } from "@/services/agent/agent-service";
import { organizationsService } from "@/services/organizations/organizations-service";
import { badgeCount } from "@/utils/utils.badge-count";
import { ORGANIZATION_INVITATIONS_PATH } from "@/utils/utils.organization-tabs";

import WorkspaceShellPoolInvitation from "./workspace-shell-pool-invitation";
import { useWorkspaceSession } from "./workspace-shell-session-context";

const skeletonNotifications = [0, 1];

interface WorkspaceShellNotificationsProps {
  onNavigate?: () => void;
}

// Invitations are the only notification today. One to an organization opens the
// Invitations tab of My organizations, where the user joins or declines; one to
// an agent account is answered right here.
// It renders inside the Popover of the account card, which sets its width.
export default function WorkspaceShellNotifications({
  onNavigate,
}: WorkspaceShellNotificationsProps) {
  const session = useWorkspaceSession();
  const userId = session.user?.id;
  const inPlayground = Boolean(useMatch("/playground"));
  // Same query as the Organization page, so the two never disagree.
  const invitationsQuery = useQuery({
    enabled: Boolean(userId),
    queryFn: () => organizationsService.invitations(),
    queryKey: [
      ...organizationsService.queryKey,
      "invitations",
      userId ?? "guest",
    ],
    // Playground keeps its setup stable while a chat or call is running.
    refetchOnWindowFocus: !inPlayground,
    refetchOnReconnect: !inPlayground,
  });
  const poolInvitationsQuery = useQuery({
    enabled: Boolean(userId),
    queryFn: () => agentService.listInvitations(),
    queryKey: [...agentService.invitationsQueryKey, userId ?? "guest"],
    refetchOnWindowFocus: !inPlayground,
    refetchOnReconnect: !inPlayground,
  });
  const invitations = invitationsQuery.data ?? [];
  const poolInvitations = poolInvitationsQuery.data ?? [];
  const count = invitations.length + poolInvitations.length;
  const failedQueries = [invitationsQuery, poolInvitationsQuery].filter(
    (query) => query.isError,
  );

  return (
    <>
      <PopoverTrigger asChild>
        <Button
          className="relative"
          size="icon-sm"
          type="button"
          variant="ghost"
        >
          <Bell aria-hidden="true" />
          {count > 0 ? (
            <Badge
              aria-hidden="true"
              className="absolute -top-1 -right-1 h-4 min-w-4 bg-indigo-600 px-1 text-[10px] text-white"
            >
              {badgeCount(count)}
            </Badge>
          ) : null}
          <span className="sr-only">
            {count > 0
              ? `Notifications, ${count} pending ${count === 1 ? "invitation" : "invitations"}`
              : "Notifications"}
          </span>
        </Button>
      </PopoverTrigger>

      <PopoverContent
        className="gap-0 overflow-hidden p-0 max-h-[min(24rem,var(--radix-popover-content-available-height))] w-(--radix-popover-trigger-width)"
        collisionPadding={16}
        side="top"
        sideOffset={8}
      >
        <PopoverHeader className="shrink-0 border-b border-zinc-200 px-3 py-2.5">
          <PopoverTitle>Notifications</PopoverTitle>
        </PopoverHeader>

        {invitationsQuery.isPending || poolInvitationsQuery.isPending ? (
          <ul aria-hidden="true" className="divide-y divide-zinc-200">
            {skeletonNotifications.map((key) => (
              <li key={key} className="flex items-start gap-2.5 p-3">
                <Skeleton className="size-8 shrink-0 rounded-lg bg-zinc-200" />

                <div className="min-w-0 flex-1 space-y-1.5 pt-0.5">
                  <Skeleton className="h-3 w-24 bg-zinc-200" />

                  <Skeleton className="h-2.5 w-full bg-zinc-100" />
                </div>
              </li>
            ))}
          </ul>
        ) : count > 0 || failedQueries.length > 0 ? (
          <ul className="min-h-0 divide-y divide-zinc-200 overflow-y-auto overscroll-contain">
            {failedQueries.length > 0 ? (
              <li className="space-y-2 p-3">
                <p role="alert" className="text-xs text-destructive">
                  {count > 0
                    ? "Some notifications could not be loaded."
                    : "Notifications could not be loaded."}
                </p>

                <Button
                  onClick={() => {
                    for (const query of failedQueries) void query.refetch();
                  }}
                  size="sm"
                  type="button"
                  variant="outline"
                >
                  Try again
                </Button>
              </li>
            ) : null}

            {poolInvitations.map((invitation) => (
              <WorkspaceShellPoolInvitation
                key={invitation.id}
                invitation={invitation}
              />
            ))}

            {invitations.map((invitation) => (
              <li key={invitation.id}>
                <PopoverClose asChild>
                  <Link
                    className="flex items-start gap-2.5 p-3 hover:bg-zinc-100 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset focus-visible:outline-hidden"
                    onClick={onNavigate}
                    to={ORGANIZATION_INVITATIONS_PATH}
                  >
                    <Center className="size-8 shrink-0 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-600">
                      <Mail aria-hidden="true" className="size-4" />
                    </Center>

                    <div className="min-w-0">
                      <p className="text-xs font-semibold wrap-anywhere text-zinc-900">
                        Invitation to {invitation.organizationName}
                      </p>

                      <p className="mt-0.5 text-[11px] text-zinc-500">
                        @{invitation.invitedByUsername ?? "someone"} invited
                        you. Review and accept.
                      </p>
                    </div>
                  </Link>
                </PopoverClose>
              </li>
            ))}
          </ul>
        ) : (
          <p className="px-4 py-6 text-center text-xs text-zinc-500">
            You're all caught up. Invitations show up here.
          </p>
        )}
      </PopoverContent>
    </>
  );
}
