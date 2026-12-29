import { Building2, ChevronDown, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useMenuDialog } from "@/hooks/use-menu-dialog";
import type { Organization } from "@/services/organizations/organizations-types";

import OrganizationInvitationCount from "./organization-invitation-count";

interface OrganizationSwitcherProps {
  invitationCount: number;
  onCreate: () => void;
  onManage: () => void;
  onSelect: (organization: Organization) => void;
  organization: Organization;
  organizations: Organization[];
}

/** The organization on show, and the menu that switches to another one. */
export default function OrganizationSwitcher({
  invitationCount,
  onCreate,
  onManage,
  onSelect,
  organization,
  organizations,
}: OrganizationSwitcherProps) {
  const { onMenuClosed, openAfterMenu } = useMenuDialog();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          className="-ml-2.5 max-w-full text-base font-semibold"
          size="lg"
          variant="ghost"
        >
          <span className="truncate">{organization.name}</span>

          <ChevronDown aria-hidden="true" className="text-zinc-500" />
        </Button>
      </DropdownMenuTrigger>

      <DropdownMenuContent
        className="w-64 max-w-[calc(100vw-2rem)]"
        onCloseAutoFocus={onMenuClosed}
      >
        <DropdownMenuRadioGroup
          onValueChange={(id) => {
            const chosen = organizations.find((item) => item.id === id);
            if (chosen && chosen.id !== organization.id) onSelect(chosen);
          }}
          value={organization.id}
        >
          {organizations.map((item) => (
            <DropdownMenuRadioItem key={item.id} value={item.id}>
              <span className="truncate">{item.name}</span>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>

        <DropdownMenuSeparator />

        <DropdownMenuItem onSelect={() => openAfterMenu(onCreate)}>
          <Plus aria-hidden="true" />
          New organization
        </DropdownMenuItem>

        <DropdownMenuItem onSelect={() => openAfterMenu(onManage)}>
          <Building2 aria-hidden="true" />
          My organizations
          <OrganizationInvitationCount count={invitationCount} />
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
