import { Badge } from "@/components/ui/badge";
import Flex from "@/components/ui/flex";

interface OrganizationMemberNameProps {
  // What sets this person apart from an ordinary member.
  badge?: string;
  name: string;
}

export default function OrganizationMemberName({
  badge,
  name,
}: OrganizationMemberNameProps) {
  return (
    <Flex className="items-center gap-2">
      <p>{name}</p>

      {badge ? (
        <Badge className="bg-white text-[11px] text-zinc-600" variant="outline">
          {badge}
        </Badge>
      ) : null}
    </Flex>
  );
}
