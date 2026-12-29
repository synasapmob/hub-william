import { describe, expect, it } from "vitest";

import { isListedProvider, organizationInitials } from "./organization-format";

describe("isListedProvider", () => {
  it.each(["chatgpt", "claude", "grok", "deepseek"])("lists %s", (provider) => {
    expect(isListedProvider(provider)).toBe(true);
  });

  it.each(["gemini", "groq"])("leaves %s out", (provider) => {
    expect(isListedProvider(provider)).toBe(false);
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
