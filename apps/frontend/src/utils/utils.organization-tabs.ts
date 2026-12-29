// The Organization page shows its My organizations dialog while this search
// parameter names one of the dialog's tabs, so a link can open either of them
// (an invitation notification, for one) and closing it removes the parameter.
export const ORGANIZATION_TAB_PARAM = "tab";
export const MY_ORGANIZATION_TAB = "my-organization";
export const ORGANIZATION_INVITATIONS_TAB = "invitations";
export const ORGANIZATION_INVITATIONS_PATH = `/organization?${ORGANIZATION_TAB_PARAM}=${ORGANIZATION_INVITATIONS_TAB}`;

export type OrganizationManageTab =
  typeof MY_ORGANIZATION_TAB | typeof ORGANIZATION_INVITATIONS_TAB;

/** The tab a parameter value names, or null when the dialog is closed. */
export function organizationManageTab(
  value: string | null,
): OrganizationManageTab | null {
  return value === MY_ORGANIZATION_TAB || value === ORGANIZATION_INVITATIONS_TAB
    ? value
    : null;
}
