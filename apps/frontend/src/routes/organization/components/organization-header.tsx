import { Building2 } from "lucide-react";
import { tv } from "tailwind-variants";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Organization } from "@/services/organizations/organizations-types";

import OrganizationInvitationCount from "./organization-invitation-count";
import OrganizationSwitcher from "./organization-switcher";

const header = tv({
  base: "flex min-h-13 flex-wrap items-center justify-between gap-3 border-b border-zinc-200/80 pb-4",
});

interface OrganizationHeaderProps {
  invitationCount: number;
  // The session or the organization list is still loading.
  loading: boolean;
  onCreate: () => void;
  onManage: () => void;
  onSelect: (organization: Organization) => void;
  organization: Organization | null;
  organizations: Organization[];
  signedIn: boolean;
}

export default function OrganizationHeader({
  invitationCount,
  loading,
  onCreate,
  onManage,
  onSelect,
  organization,
  organizations,
  signedIn,
}: OrganizationHeaderProps) {
  if (loading) {
    return (
      <header className={header()}>
        <Skeleton className="h-5 w-40 bg-zinc-200" />
      </header>
    );
  }

  if (organization) {
    return (
      <header className={header()}>
        <OrganizationSwitcher
          invitationCount={invitationCount}
          onCreate={onCreate}
          onManage={onManage}
          onSelect={onSelect}
          organization={organization}
          organizations={organizations}
        />
      </header>
    );
  }

  return (
    <header className={header()}>
      <p className="font-mono text-xs tracking-widest text-zinc-500 uppercase">
        Organization
      </p>

      {signedIn ? (
        <Button className="px-4" onClick={onManage} size="lg" variant="outline">
          <Building2 aria-hidden="true" />
          My organizations
          <OrganizationInvitationCount count={invitationCount} />
        </Button>
      ) : null}
    </header>
  );
}
