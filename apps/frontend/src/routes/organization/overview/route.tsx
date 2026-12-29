import Flex from "@/components/ui/flex";
import { useOrganizationContext } from "@/hooks/use-organization-context";
import OrganizationDaysSelect from "@/routes/organization/components/organization-days-select";

import OrganizationOverviewReport from "./components/organization-overview-report";

export default function OrganizationOverviewRoute() {
  const { organization } = useOrganizationContext();

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <Flex className="items-end justify-between gap-3">
          <h1 className="font-heading text-2xl font-semibold tracking-tight">
            Overview
          </h1>

          <OrganizationDaysSelect />
        </Flex>

        {organization?.description ? (
          <p className="text-xs wrap-anywhere text-zinc-500">
            {organization.description}
          </p>
        ) : null}
      </header>

      <OrganizationOverviewReport />
    </div>
  );
}
