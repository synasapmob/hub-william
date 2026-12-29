import { Ellipsis, UserX } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useMenuDialog } from "@/hooks/use-menu-dialog";
import type { OrganizationMember } from "@/services/organizations/organizations-types";

interface OrganizationMemberMenuProps {
  member: OrganizationMember;
  onRemove: () => void;
}

/** What the owner can do with a member. */
export default function OrganizationMemberMenu({
  member,
  onRemove,
}: OrganizationMemberMenuProps) {
  const { onMenuClosed, openAfterMenu } = useMenuDialog();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button size="icon-sm" variant="ghost">
          <Ellipsis aria-hidden="true" />
          <span className="sr-only">Actions for @{member.username}</span>
        </Button>
      </DropdownMenuTrigger>

      <DropdownMenuContent
        align="end"
        className="w-32"
        onCloseAutoFocus={onMenuClosed}
      >
        <DropdownMenuItem
          onSelect={() => openAfterMenu(onRemove)}
          variant="destructive"
        >
          <UserX aria-hidden="true" />
          Remove
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
