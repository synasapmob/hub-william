import type { ComponentProps } from "react";
import type { LucideIcon } from "lucide-react";
import { tv } from "tailwind-variants";

import { Button } from "@/components/ui/button";

const action = tv({ base: "text-xs" });

interface OrganizationMemberActionProps extends Omit<
  ComponentProps<typeof Button>,
  "children" | "size" | "variant"
> {
  icon?: LucideIcon;
  label: string;
  // Who it acts on, which only a screen reader has to be told.
  target: string;
}

/** A button at the end of a row. */
export default function OrganizationMemberAction({
  className,
  icon: Icon,
  label,
  target,
  ...props
}: OrganizationMemberActionProps) {
  return (
    <Button
      {...props}
      className={action({ className })}
      size="sm"
      variant="outline"
    >
      {Icon ? <Icon aria-hidden="true" /> : null}
      {label} <span className="sr-only">{target}</span>
    </Button>
  );
}
