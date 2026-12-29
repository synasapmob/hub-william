import { useMutation, useQueryClient } from "@tanstack/react-query";
import { MailOpen } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { organizationsService } from "@/services/organizations/organizations-service";
import type { OrganizationInvitation } from "@/services/organizations/organizations-types";

import { formatDate } from "../utils/organization-format";
import { columnHead, stickyHead } from "./organization-manage-column-head";
import OrganizationManageEmpty from "./organization-manage-empty";

interface OrganizationManageInvitationsProps {
  error: Error | null;
  invitations: OrganizationInvitation[];
  loading: boolean;
  onJoined: () => void;
  onRetry: () => void;
}

/** The organizations that invited the viewer, each to join or decline. */
export default function OrganizationManageInvitations({
  error,
  invitations,
  loading,
  onJoined,
  onRetry,
}: OrganizationManageInvitationsProps) {
  const queryClient = useQueryClient();
  const joinMutation = useMutation({
    mutationFn: (id: string) => organizationsService.acceptInvitation(id),
    onSuccess: async (organization) => {
      toast.success(`You joined ${organization.name}.`);
      await queryClient.invalidateQueries({
        queryKey: organizationsService.queryKey,
      });
    },
  });
  const declineMutation = useMutation({
    mutationFn: (id: string) => organizationsService.declineInvitation(id),
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: organizationsService.queryKey,
      }),
  });
  const busy = joinMutation.isPending || declineMutation.isPending;
  const decisionError = joinMutation.error ?? declineMutation.error;

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col gap-2">
      {loading ? (
        <p role="status" className="sr-only">
          Loading invitations
        </p>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
        >
          <p>{error.message || "Invitations could not be loaded."}</p>

          <Button
            className="mt-3"
            onClick={onRetry}
            size="sm"
            type="button"
            variant="outline"
          >
            Retry invitations
          </Button>
        </div>
      ) : (
        <div className="@container flex min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border border-zinc-200">
          <Table
            containerProps={{
              className: "min-h-0 overflow-auto overscroll-contain",
            }}
          >
            <TableHeader className={stickyHead()}>
              <TableRow className="hover:bg-transparent">
                <TableHead className={columnHead()}>Organization</TableHead>

                <TableHead className={columnHead({ wide: true })}>
                  Invited by
                </TableHead>

                <TableHead className={columnHead({ wide: true })}>
                  Date
                </TableHead>

                <TableHead className="h-9">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>

            <TableBody>
              {loading ? (
                <TableRow aria-hidden="true" className="hover:bg-transparent">
                  <TableCell>
                    <Skeleton className="h-3.5 w-28 bg-zinc-200" />
                  </TableCell>

                  <TableCell className="hidden sm:table-cell">
                    <Skeleton className="h-3 w-20 bg-zinc-200" />
                  </TableCell>

                  <TableCell className="hidden sm:table-cell">
                    <Skeleton className="h-3 w-20 bg-zinc-200" />
                  </TableCell>

                  <TableCell>
                    <Skeleton className="ml-auto h-8 w-32 rounded-lg bg-zinc-200" />
                  </TableCell>
                </TableRow>
              ) : invitations.length > 0 ? (
                invitations.map((invitation) => (
                  <TableRow key={invitation.id}>
                    <TableCell className="max-w-56 text-xs wrap-anywhere whitespace-normal sm:min-w-36">
                      <p className="font-semibold text-zinc-900">
                        {invitation.organizationName}
                      </p>

                      {/* A phone has no room for these two as columns. */}
                      <div className="mt-0.5 text-[11px] text-zinc-500 sm:hidden">
                        <p>
                          {invitation.invitedByUsername
                            ? `@${invitation.invitedByUsername}`
                            : "Unknown"}
                        </p>

                        <p>{formatDate(invitation.createdAt)}</p>
                      </div>
                    </TableCell>

                    <TableCell className="hidden text-xs text-zinc-700 sm:table-cell">
                      {invitation.invitedByUsername
                        ? `@${invitation.invitedByUsername}`
                        : "Unknown"}
                    </TableCell>

                    <TableCell className="hidden text-xs text-zinc-600 sm:table-cell">
                      <time dateTime={invitation.createdAt}>
                        {formatDate(invitation.createdAt)}
                      </time>
                    </TableCell>

                    <TableCell>
                      <Flex className="justify-end gap-2">
                        <Button
                          disabled={busy}
                          onClick={() => declineMutation.mutate(invitation.id)}
                          type="button"
                          variant="outline"
                        >
                          Decline
                          <span className="sr-only">
                            {" "}
                            {invitation.organizationName}
                          </span>
                        </Button>

                        <Button
                          disabled={busy}
                          onClick={() =>
                            // Given here, it is skipped when the dialog closed
                            // or changed tabs meanwhile.
                            joinMutation.mutate(invitation.id, {
                              onSuccess: onJoined,
                            })
                          }
                          type="button"
                        >
                          {joinMutation.isPending &&
                          joinMutation.variables === invitation.id
                            ? "Joining…"
                            : "Join"}
                          <span className="sr-only">
                            {" "}
                            {invitation.organizationName}
                          </span>
                        </Button>
                      </Flex>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <OrganizationManageEmpty
                  columns={4}
                  description="When someone invites you to their organization, it shows up here."
                  icon={MailOpen}
                  title="No invitations"
                />
              )}
            </TableBody>
          </Table>
        </div>
      )}

      {decisionError ? (
        <p role="alert" className="text-sm text-destructive">
          {decisionError.message}
        </p>
      ) : null}
    </section>
  );
}
