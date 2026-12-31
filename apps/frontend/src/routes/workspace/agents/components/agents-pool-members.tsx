import { useMutation, useQueryClient } from "@tanstack/react-query";
import { zodResolver } from "@hookform/resolvers/zod";
import { ChevronDown, Trash2, UserPlus, Users, X } from "lucide-react";
import { useForm } from "react-hook-form";
import { tv } from "tailwind-variants";
import { z } from "zod";

import Flex from "@/components/ui/flex";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { agentService } from "@/services/agent/agent-service";
import type { AgentPool } from "@/services/agent/agent-types";
import { agentProviderShowsUsage } from "@/utils/utils.agent-pools";

const memberSection = tv({
  base: "group",
  variants: { afterUsage: { true: "border-t border-zinc-100 pt-4" } },
});

interface InviteFormValues {
  username: string;
}

interface AgentsPoolMembersProps {
  owned: boolean;
  pool: AgentPool;
}

/** Who can use an account. Its owner also invites and removes people here. */
export default function AgentsPoolMembers({
  owned,
  pool,
}: AgentsPoolMembersProps) {
  const queryClient = useQueryClient();
  const inviteSchema = z.object({
    username: z
      .string()
      .trim()
      .min(3, "Enter a Hub William username.")
      .max(32, "Username must be at most 32 characters.")
      .regex(
        /^[a-zA-Z0-9_-]+$/,
        "Use letters, numbers, underscores, or hyphens.",
      ),
  });
  const form = useForm<InviteFormValues>({
    defaultValues: { username: "" },
    resolver: zodResolver(inviteSchema),
  });
  const inviteMutation = useMutation({
    mutationFn: (username: string) =>
      agentService.inviteMember(pool.id, username),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: agentService.poolsQueryKey }),
  });
  const removeMutation = useMutation({
    mutationFn: (username: string) =>
      agentService.removeMember(pool.id, username),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: agentService.poolsQueryKey }),
  });
  const busy = inviteMutation.isPending || removeMutation.isPending;
  const inviteError =
    form.formState.errors.username?.message ?? inviteMutation.error?.message;

  // Someone who has not accepted the invitation yet has no join date.
  const people = [
    ...pool.members,
    ...pool.invitees.map((invitee) => ({ ...invitee, joinedAt: null })),
  ];

  return (
    <details
      className={memberSection({
        afterUsage: agentProviderShowsUsage(pool.agent),
      })}
    >
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 rounded-sm text-xs focus-visible:outline-2 focus-visible:outline-indigo-500 [&::-webkit-details-marker]:hidden">
        <span className="inline-flex items-center gap-2">
          <Users aria-hidden="true" className="size-3.5 text-zinc-400" />
          Members · {pool.members.length}
        </span>
        <ChevronDown
          aria-hidden="true"
          className="size-3.5 text-zinc-400 group-open:rotate-180"
        />
      </summary>

      <div className="mt-4 space-y-4">
        {owned ? (
          <form
            className="space-y-2"
            onSubmit={form.handleSubmit(({ username }) =>
              inviteMutation.mutate(username, {
                onSuccess: () => form.reset(),
              }),
            )}
          >
            <Flex className="items-center gap-2">
              <div className="min-w-0 flex-1">
                <Label className="sr-only" htmlFor="invite-username">
                  Invite member
                </Label>

                <Input
                  aria-invalid={Boolean(inviteError)}
                  autoComplete="off"
                  className="h-7 text-xs md:text-xs"
                  id="invite-username"
                  placeholder="Hub William username"
                  {...form.register("username")}
                />
              </div>

              <Button
                className="text-xs"
                disabled={busy}
                size="sm"
                type="submit"
              >
                <UserPlus aria-hidden="true" data-icon="inline-start" />
                Invite
              </Button>
            </Flex>

            {inviteError ? (
              <p role="alert" className="text-xs text-destructive">
                {inviteError}
              </p>
            ) : null}
          </form>
        ) : null}

        <ul className="space-y-3">
          {people.map((person) => (
            <li key={person.username}>
              <Flex className="items-center gap-3 text-xs">
                <Avatar>
                  <AvatarFallback className="bg-zinc-900 text-[10px] font-semibold text-white">
                    {person.avatarLabel}
                  </AvatarFallback>
                </Avatar>

                <div className="min-w-0">
                  <Flex className="items-center gap-2">
                    <p className="truncate font-medium">{person.username}</p>

                    {person.joinedAt ? null : (
                      <Badge
                        variant="outline"
                        className="text-[9px] font-normal"
                      >
                        Invited
                      </Badge>
                    )}
                  </Flex>

                  <p className="mt-1 text-[10px] text-zinc-400">
                    {person.joinedAt ? (
                      <>
                        Joined{" "}
                        <time dateTime={person.joinedAt}>
                          {agentService.createdLabel(person.joinedAt)}
                        </time>
                      </>
                    ) : (
                      "Not accepted yet"
                    )}
                  </p>
                </div>

                {person.username === pool.owner.username ? (
                  <Badge
                    variant="outline"
                    className="ml-auto text-[9px] font-normal"
                  >
                    Owner
                  </Badge>
                ) : owned ? (
                  <Button
                    aria-label={
                      person.joinedAt
                        ? `Remove ${person.username}`
                        : `Cancel invitation of ${person.username}`
                    }
                    className="ml-auto"
                    disabled={busy}
                    onClick={() => removeMutation.mutate(person.username)}
                    size="xs"
                    variant={person.joinedAt ? "destructive" : "outline"}
                  >
                    {person.joinedAt ? (
                      <Trash2 aria-hidden="true" data-icon="inline-start" />
                    ) : (
                      <X aria-hidden="true" data-icon="inline-start" />
                    )}
                    {person.joinedAt ? "Remove" : "Cancel"}
                  </Button>
                ) : null}
              </Flex>
            </li>
          ))}
        </ul>

        {removeMutation.error ? (
          <p role="alert" className="text-xs text-destructive">
            {removeMutation.error.message}
          </p>
        ) : null}
      </div>
    </details>
  );
}
