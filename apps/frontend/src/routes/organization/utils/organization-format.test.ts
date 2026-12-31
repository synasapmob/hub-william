import { afterEach, describe, expect, it, vi } from "vitest";

import {
  availabilityLabel,
  formatUsageDate,
  organizationInitials,
} from "./organization-format";

afterEach(() => vi.unstubAllEnvs());

describe("availabilityLabel", () => {
  it.each([
    ["active", "40% remaining", "Active"],
    ["active", "0% remaining", "Exhausted"],
    ["half_open", "40% remaining", "Active"],
    ["rate_limited", "0% remaining", "Cooling down"],
    ["reauth_required", "0% remaining", "Needs Login"],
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

describe("formatUsageDate", () => {
  it.each(["America/New_York", "Asia/Ho_Chi_Minh"])(
    "names a UTC day the same in %s",
    (timeZone) => {
      vi.stubEnv("TZ", timeZone);

      expect(formatUsageDate("2026-12-31")).toBe("Dec 31");
    },
  );

  it.each([
    ["America/New_York", "Dec 30, 12:00"],
    ["Asia/Ho_Chi_Minh", "Dec 31, 00:00"],
  ])("reads an hour on the clock of %s", (timeZone, label) => {
    vi.stubEnv("TZ", timeZone);

    expect(formatUsageDate("2026-12-30T17:00:00Z")).toBe(label);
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
