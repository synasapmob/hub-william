import { Bot } from "lucide-react";
import { tv } from "tailwind-variants";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { providerCatalogueService } from "@/services/provider-catalogue/provider-catalogue-service";
import assetPath from "@/utils/utils.asset-path";

const avatar = tv({ base: "rounded-md after:rounded-md after:border-0" });

interface AgentsProviderIconProps {
  className?: string;
  // An id or a label. One that left the catalogue shows a generic icon.
  provider: string;
}

export default function AgentsProviderIcon({
  className,
  provider,
}: AgentsProviderIconProps) {
  const icon = providerCatalogueService.find(provider)?.icon;

  return (
    <Avatar size="sm" className={avatar({ className })}>
      <AvatarImage
        src={icon ? assetPath(icon) : undefined}
        alt=""
        className="rounded-md object-contain"
      />

      <AvatarFallback className="rounded-md bg-zinc-100 text-zinc-600">
        <Bot aria-hidden="true" className="size-4" />
      </AvatarFallback>
    </Avatar>
  );
}
