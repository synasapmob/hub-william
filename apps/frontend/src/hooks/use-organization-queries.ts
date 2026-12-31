import { keepPreviousData, skipToken, useQuery } from "@tanstack/react-query";

import { organizationsService } from "@/services/organizations/organizations-service";
import type { OrganizationUsageFilters } from "@/services/organizations/organizations-types";
import { organizationRangeHourly } from "@/utils/utils.organization-usage";

import { useOrganizationContext } from "./use-organization-context";

// Overview and Members read the same members and usage. Sharing the queries
// shares their cache, so the second page opens with the numbers of the first.

export function useOrganizationMembersQuery() {
  const { organization } = useOrganizationContext();

  return useQuery({
    queryFn: organization
      ? () => organizationsService.members(organization.id)
      : skipToken,
    queryKey: [
      ...organizationsService.queryKey,
      organization?.id ?? null,
      "members",
    ],
  });
}

export function useOrganizationUsageQuery(
  filters: Omit<OrganizationUsageFilters, "days" | "hourly"> = {},
) {
  const { days, organization } = useOrganizationContext();

  return useQuery({
    // A new range keeps the last report on screen until its own arrives.
    placeholderData: keepPreviousData,
    queryFn: organization
      ? () =>
          organizationsService.usage(organization.id, {
            ...filters,
            days,
            hourly: organizationRangeHourly(days),
          })
      : skipToken,
    queryKey: [
      ...organizationsService.queryKey,
      organization?.id ?? null,
      "usage",
      days,
      filters,
    ],
  });
}
