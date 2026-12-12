import type { ReactNode } from "react";

import Flex from "@/components/ui/flex";

interface CatalogueSectionProps {
  label: string;
  action?: ReactNode;
  children: ReactNode;
}

/** A labelled block of a catalogue sheet. The Tools sheet and the Skills sheet both use it. */
export default function CatalogueSection({
  label,
  action,
  children,
}: CatalogueSectionProps) {
  return (
    <section className="space-y-2.5">
      <Flex className="items-center justify-between gap-3">
        <h3 className="font-mono text-xs font-semibold tracking-wider text-zinc-700 uppercase">
          {label}
        </h3>

        {action}
      </Flex>

      {children}
    </section>
  );
}
