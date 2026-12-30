import AgentsProviderIcon from "@/components/agents-provider-icon";
import Flex from "@/components/ui/flex";

import { providerLabel } from "../utils/organization-format";

interface OrganizationProviderNameProps {
  provider: string;
}

/** A provider's icon and name. */
export default function OrganizationProviderName({
  provider,
}: OrganizationProviderNameProps) {
  return (
    <Flex className="min-w-0 items-center gap-2">
      <AgentsProviderIcon
        className="rounded-sm after:rounded-sm data-[size=sm]:size-4"
        provider={provider}
      />

      <p className="truncate">{providerLabel(provider)}</p>
    </Flex>
  );
}
