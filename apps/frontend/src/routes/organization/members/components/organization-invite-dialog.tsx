import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { organizationsService } from "@/services/organizations/organizations-service";
import type { Organization } from "@/services/organizations/organizations-types";

const inviteSchema = z.object({
  username: z
    .string()
    .trim()
    .regex(/^[a-zA-Z0-9_-]{3,32}$/, "Enter a Hub username."),
});

interface OrganizationInviteDialogProps {
  organization: Organization;
}

/**
 * The Invite button and the form it opens. The API lets only the owner invite,
 * so for anyone else the button says why it does nothing.
 */
export default function OrganizationInviteDialog({
  organization,
}: OrganizationInviteDialogProps) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const form = useForm<z.infer<typeof inviteSchema>>({
    defaultValues: { username: "" },
    resolver: zodResolver(inviteSchema),
  });
  const inviteMutation = useMutation({
    mutationFn: (username: string) =>
      organizationsService.inviteMember(organization.id, username),
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: [...organizationsService.queryKey, organization.id],
      }),
  });

  function changeOpen(next: boolean) {
    setOpen(next);
    if (!next) form.reset();
  }

  if (organization.role !== "owner") {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            aria-disabled
            className="cursor-not-allowed px-4 text-xs opacity-50"
            size="lg"
          >
            <UserPlus aria-hidden="true" />
            Invite
          </Button>
        </TooltipTrigger>

        <TooltipContent align="end" side="bottom">
          Only the owner can invite members.
        </TooltipContent>
      </Tooltip>
    );
  }

  return (
    <Dialog onOpenChange={changeOpen} open={open}>
      <DialogTrigger asChild>
        <Button className="px-4 text-xs" size="lg">
          <UserPlus aria-hidden="true" />
          Invite
        </Button>
      </DialogTrigger>

      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Invite a member</DialogTitle>

          <DialogDescription>
            Invite an existing Hub William username to {organization.name}.
          </DialogDescription>
        </DialogHeader>

        <form
          className="space-y-3"
          onSubmit={form.handleSubmit(async ({ username }) => {
            try {
              await inviteMutation.mutateAsync(username);
              changeOpen(false);
            } catch (error) {
              form.setError("root", {
                message:
                  error instanceof Error
                    ? error.message
                    : "The invitation could not be sent.",
              });
            }
          })}
        >
          <div className="space-y-1.5">
            <Label htmlFor="organization-invite-username">Hub username</Label>

            <Input
              id="organization-invite-username"
              autoComplete="off"
              aria-invalid={Boolean(form.formState.errors.username)}
              placeholder="username"
              {...form.register("username")}
            />
          </div>

          {form.formState.errors.username || form.formState.errors.root ? (
            <p role="alert" className="text-xs text-destructive">
              {
                (form.formState.errors.username ?? form.formState.errors.root)
                  ?.message
              }
            </p>
          ) : null}

          <Button
            className="w-full"
            disabled={form.formState.isSubmitting}
            type="submit"
          >
            {form.formState.isSubmitting ? "Inviting…" : "Send invitation"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
