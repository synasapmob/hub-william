import { describe, expect, it } from "vitest";

import { badgeCount } from "./utils.badge-count";

describe("badgeCount", () => {
  it.each([
    [1, "1"],
    [99, "99"],
    [100, "99+"],
  ])("shows %i as %s", (count, label) => {
    expect(badgeCount(count)).toBe(label);
  });
});
