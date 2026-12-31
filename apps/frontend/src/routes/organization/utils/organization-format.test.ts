import { describe, expect, it } from "vitest";

import { availabilityLabel, organizationInitials } from "./organization-format";

describe("availabilityLabel", () => {
  it.each([
    ["active", "40% remaining", "Active"],
    ["active", "0% remaining", "Exhausted"],
    ["half_open", "40% remaining", "Active"],
    ["rate_limited", "0% remaining", "Cooling down"],
    ["reauth_required", "0% remaining", "Reconnect required"],
  ])("labels %s with %s as %s", (availabilityStatus, value, label) => {
    expect(
      availabilityLabel({
        availabilityStatus,
        provider: "chatgpt",
        usage: [{ label: "Weekly limit", value }],
      }),
    ).toBe(label);
  });
});

describe("organizationInitials", () => {
  it.each([
    ["Team Demo", "TD"],
    ["Phòng Kinh doanh Huế", "PH"],
    ["studio ấm", "SẤ"],
    ["Mây", "M"],
    ["  Design   Studio ", "DS"],
  ])("shortens %s to %s", (name, initials) => {
    expect(organizationInitials(name)).toBe(initials);
  });
});
