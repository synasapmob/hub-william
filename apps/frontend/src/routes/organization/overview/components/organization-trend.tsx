import { formatShare } from "@/routes/organization/utils/organization-format";
import { organizationShare } from "@/utils/utils.organization-usage";

interface OrganizationTrendProps {
  current: number;
  format: (value: number) => string;
  previous: number;
}

/** How far a number moved from the period before. */
export default function OrganizationTrend({
  current,
  format,
  previous,
}: OrganizationTrendProps) {
  if (current === previous) return <>0% from {format(previous)}</>;

  return (
    <>
      <span aria-hidden="true">{current > previous ? "▲" : "▼"}</span>

      <span className="sr-only">{current > previous ? "Up" : "Down"}</span>

      {/* Growth from nothing has no percentage. */}
      {previous > 0
        ? ` ${formatShare(organizationShare(Math.abs(current - previous), previous))}`
        : null}

      {` from ${format(previous)}`}
    </>
  );
}
