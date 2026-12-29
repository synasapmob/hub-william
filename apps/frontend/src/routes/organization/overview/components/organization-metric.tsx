import type { PropsWithChildren } from "react";

import OrganizationTile from "./organization-tile";

interface OrganizationMetricProps extends PropsWithChildren {
  label: string;
  title?: string;
  value: string;
}

/** One headline number, with its note as children. */
export default function OrganizationMetric({
  children,
  label,
  title,
  value,
}: OrganizationMetricProps) {
  return (
    <OrganizationTile label={label} title={title}>
      <p className="mt-1.5 font-heading text-xl leading-none font-semibold tracking-tight text-zinc-900 sm:text-[1.65rem]">
        {value}
      </p>

      <p className="mt-2 text-[11px]/4 text-zinc-500">{children}</p>
    </OrganizationTile>
  );
}
