import { Skeleton } from "@/components/ui/skeleton";
import { useOrganizationContext } from "@/hooks/use-organization-context";
import OrganizationDaysSelect from "@/routes/organization/components/organization-days-select";

import OrganizationInviteDialog from "./components/organization-invite-dialog";
import OrganizationMembersList from "./components/organization-members-list";

export default function OrganizationMembersRoute() {
  const { organization } = useOrganizationContext();

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end gap-x-2 gap-y-3">
        <h1 className="mr-auto font-heading text-2xl font-semibold tracking-tight">
          Members
        </h1>

        <OrganizationDaysSelect />

        {/* Until the role is known the button keeps its place. */}
        {organization === null ? (
          <Skeleton className="h-9 w-24 rounded-lg bg-zinc-200" />
        ) : (
          <OrganizationInviteDialog organization={organization} />
        )}
      </header>

      <OrganizationMembersList />
    </div>
  );
}
