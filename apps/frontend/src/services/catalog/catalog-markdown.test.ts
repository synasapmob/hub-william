import { describe, expect, it } from "vitest";

import { markdownSummary, markdownTitle } from "./catalog-markdown";

describe("markdownTitle", () => {
  it("is the first heading", () => {
    expect(markdownTitle("# Jobs\n\nA sentence.\n\n# Later\n")).toBe("Jobs");
  });

  it("is nothing when there is no heading", () => {
    expect(markdownTitle("A sentence.\n")).toBeUndefined();
  });
});

describe("markdownSummary", () => {
  it("is the first paragraph after the heading, on one line", () => {
    expect(
      markdownSummary(
        "# Jobs\n\nIT jobs\ncollected every hour.\n\nMore.\n",
        "-",
      ),
    ).toBe("IT jobs collected every hour.");
  });

  it("skips front matter, tables, lists and code", () => {
    expect(
      markdownSummary(
        "---\nname: x\n---\n# Jobs\n\n| a | b |\n\n- one\n\n```sh\nrun\n```\n\nThe sentence.\n",
        "-",
      ),
    ).toBe("The sentence.");
  });

  it("falls back when there is no paragraph", () => {
    expect(markdownSummary("# Jobs\n", "Nothing yet.")).toBe("Nothing yet.");
  });
});
