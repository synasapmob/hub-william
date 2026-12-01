import { describe, expect, it } from "vitest";

import { agoLabel, postedLabel } from "./utils.jobs-format";

describe("postedLabel", () => {
  it("writes the day the site gave, whatever the time zone of the reader", () => {
    expect(postedLabel("2026-11-29")).toBe("29 Nov 2026");
    expect(postedLabel("2026-01-01")).toBe("1 Jan 2026");
  });

  it("writes a dash for a job with no date or a date that is not one", () => {
    expect(postedLabel(null)).toBe("—");
    expect(postedLabel("soon")).toBe("—");
  });
});

describe("agoLabel", () => {
  const now = new Date("2026-12-01T12:00:00Z");
  const before = (seconds: number) =>
    new Date(now.getTime() - seconds * 1000).toISOString();

  it("says how long ago in the largest unit that fits", () => {
    expect(agoLabel(before(30), now)).toBe("just now");
    expect(agoLabel(before(60), now)).toBe("1 minute ago");
    expect(agoLabel(before(12 * 60), now)).toBe("12 minutes ago");
    expect(agoLabel(before(3 * 3600), now)).toBe("3 hours ago");
    expect(agoLabel(before(86_400), now)).toBe("yesterday");
    expect(agoLabel(before(5 * 86_400), now)).toBe("5 days ago");
  });

  it("says not yet when there is no time to count from", () => {
    expect(agoLabel(null, now)).toBe("not yet");
    expect(agoLabel("later", now)).toBe("not yet");
  });
});
