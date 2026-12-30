import { describe, expect, it } from "vitest";

import { organizationInitials } from "./organization-format";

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
