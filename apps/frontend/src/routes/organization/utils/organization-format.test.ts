import { describe, expect, it } from "vitest";

import { isListedProvider } from "./organization-format";

describe("isListedProvider", () => {
  it.each(["chatgpt", "claude", "grok", "deepseek"])("lists %s", (provider) => {
    expect(isListedProvider(provider)).toBe(true);
  });

  it.each(["gemini", "groq"])("leaves %s out", (provider) => {
    expect(isListedProvider(provider)).toBe(false);
  });
});
