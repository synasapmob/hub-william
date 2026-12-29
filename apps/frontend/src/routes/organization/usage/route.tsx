import { Navigate, useLocation } from "react-router";

// Usage lives on Members. An old link keeps the member it pointed at.
export default function OrganizationUsageRoute() {
  const { search } = useLocation();

  return (
    <Navigate replace to={{ pathname: "/organization/members", search }} />
  );
}
