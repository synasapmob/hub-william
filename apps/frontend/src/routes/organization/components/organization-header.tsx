import { Building2, Plus } from "lucide-react";
import { tv } from "tailwind-variants";

import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import { Skeleton } from "@/components/ui/skeleton";
import type { Organization } from "@/services/organizations/organizations-types";

import OrganizationInvitationCount from "./organization-invitation-count";
import OrganizationSwitcher from "./organization-switcher";

const header = tv({
  base: "flex min-h-13 flex-wrap items-center justify-between gap-3 border-b border-zinc-200/80 pb-4",
});

/* On a phone the two share one row under the name. */
const action = tv({
  base: "flex-1 px-2.5 text-xs sm:flex-none sm:px-4 sm:text-sm",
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
        <Skeleton className="h-9 w-40 rounded-lg bg-zinc-200" />
      </header>
    );
  }

  return (
    <header className={header()}>
      {organization ? (
        <OrganizationSwitcher
          onSelect={onSelect}
          organization={organization}
          organizations={organizations}
        />
      ) : (
        <p className="font-mono text-xs tracking-widest text-zinc-500 uppercase">
          Organization
        </p>
      )}

      {signedIn ? (
        <Flex className="w-full flex-wrap items-center gap-2 sm:w-auto">
          <Button
            className={action()}
            onClick={onManage}
            size="lg"
            variant="outline"
          >
            <Building2 aria-hidden="true" />
            My organizations
            <OrganizationInvitationCount count={invitationCount} />
          </Button>

          {/* Without an organization, the page itself is the create form. */}
          {organization ? (
            <Button className={action()} onClick={onCreate} size="lg">
              <Plus aria-hidden="true" />
              New organization
            </Button>
          ) : null}
        </Flex>
      ) : null}
    </header>
  );
}
