import type { PropsWithChildren } from "react";

interface OrganizationTileProps extends PropsWithChildren {
  label: string;
  // What a reader pointing at the tile may want to know about it.
  title?: string;
}

/** A box of the row that opens the Overview. */
export default function OrganizationTile({
  children,
  label,
  title,
}: OrganizationTileProps) {
  return (
    <article className="min-w-0 bg-white px-3 py-3.5 sm:px-4" title={title}>
      <h2 className="text-[11px] font-medium tracking-wide text-zinc-500 uppercase">
        {label}
      </h2>

      {children}
    </article>
  );
}
