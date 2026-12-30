import { Navigate } from "react-router";

// Usage lives on Members. Old links still lead there.
export default function OrganizationUsageRoute() {
  return <Navigate replace to="/organization/members" />;
}
