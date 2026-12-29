interface OrganizationShareBarProps {
  // A percentage of the whole track.
  share: number;
}

/** Draws the share that is printed next to it. */
export default function OrganizationShareBar({
  share,
}: OrganizationShareBarProps) {
  return (
    <div
      aria-hidden="true"
      className="h-2 overflow-hidden rounded-full bg-zinc-100"
    >
      <div
        className="h-full rounded-r-full bg-indigo-500"
        style={{ minWidth: share > 0 ? 2 : 0, width: `${share}%` }}
      />
    </div>
  );
}
