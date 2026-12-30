import Center from "@/components/ui/center";
import { formatShare } from "@/routes/organization/utils/organization-format";

interface OrganizationShareBarProps {
  // A percentage of the whole track.
  share: number;
}

/**
 * A share, drawn and printed. The fill is light because the number in the
 * middle lies half on it and half on the track around 50%.
 */
export default function OrganizationShareBar({
  share,
}: OrganizationShareBarProps) {
  return (
    <div className="relative h-5 w-36 overflow-hidden rounded-full bg-zinc-100">
      <div
        className="h-full bg-indigo-200"
        style={{ minWidth: share > 0 ? 2 : 0, width: `${share}%` }}
      />

      <Center className="absolute inset-0 text-[11px] font-medium text-zinc-900 tabular-nums">
        {formatShare(share)}
      </Center>
    </div>
  );
}
