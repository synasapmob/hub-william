import { ChevronDown } from "lucide-react";

import { Button } from "@/components/ui/button";
import Center from "@/components/ui/center";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Organization } from "@/services/organizations/organizations-types";

import { organizationInitials } from "../utils/organization-format";

interface OrganizationSwitcherProps {
  onSelect: (organization: Organization) => void;
  organization: Organization;
  organizations: Organization[];
}

/** The organization on show, and the menu that switches to another one. */
export default function OrganizationSwitcher({
  onSelect,
  organization,
  organizations,
}: OrganizationSwitcherProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          className="max-w-full min-w-40 gap-2 border-zinc-300 bg-white pl-1.5 text-base font-semibold shadow-xs sm:max-w-80 hover:border-indigo-300 hover:bg-indigo-50 aria-expanded:border-indigo-300 aria-expanded:bg-indigo-50 aria-expanded:text-indigo-700"
          size="lg"
          variant="outline"
        >
          <Center
            aria-hidden="true"
            className="size-6 shrink-0 rounded-md bg-indigo-600 text-[10px] text-white"
          >
            {organizationInitials(organization.name)}
          </Center>

          {/* Every name shares one cell, so the longest sets the width of the
              button, and the menu takes the width of the button. */}
          <span className="grid min-w-0 flex-1 text-left">
            <span className="col-start-1 row-start-1 truncate">
              {organization.name}
            </span>

            {organizations.map((item) => (
              <span
                key={item.id}
                className="invisible col-start-1 row-start-1 truncate"
              >
                {item.name}
              </span>
            ))}
          </span>

          <ChevronDown aria-hidden="true" className="text-indigo-600" />
        </Button>
      </DropdownMenuTrigger>

      <DropdownMenuContent
        className="max-h-[min(24rem,var(--radix-dropdown-menu-content-available-height))] p-1.5 shadow-lg ring-indigo-200"
        collisionPadding={16}
      >
        <DropdownMenuRadioGroup
          className="space-y-1"
          onValueChange={(id) => {
            const chosen = organizations.find((item) => item.id === id);
            if (chosen && chosen.id !== organization.id) onSelect(chosen);
          }}
          value={organization.id}
        >
          {organizations.map((item) => (
            <DropdownMenuRadioItem
              key={item.id}
              className="border border-transparent py-1.5 pl-2 data-[state=checked]:border-indigo-200 data-[state=checked]:bg-indigo-50 data-[state=checked]:font-medium data-[state=checked]:text-indigo-700 data-[state=checked]:focus:bg-indigo-100 data-[state=checked]:focus:**:text-indigo-700"
              value={item.id}
            >
              <span className="truncate">{item.name}</span>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
