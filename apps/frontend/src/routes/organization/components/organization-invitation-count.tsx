import { Badge } from "@/components/ui/badge";
import { badgeCount } from "@/utils/utils.badge-count";

interface OrganizationInvitationCountProps {
  count: number;
}

/** The invitations waiting for the viewer, or nothing when none are. */
export default function OrganizationInvitationCount({
  count,
}: OrganizationInvitationCountProps) {
  if (count === 0) return null;

  return (
    <Badge className="h-4 min-w-4 bg-indigo-600 px-1 text-[10px] text-white">
      {badgeCount(count)}
      <span className="sr-only">
        {count === 1 ? " pending invitation" : " pending invitations"}
      </span>
    </Badge>
  );
}
