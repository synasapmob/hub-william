import { describe, expect, it } from "vitest";

import {
  markdownFrontMatter,
  markdownSummary,
  markdownTitle,
} from "./catalog-markdown";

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

describe("markdownFrontMatter", () => {
  it("reads a plain, a double-quoted and a single-quoted line", () => {
    const source = `---
name: mock-data
description: "Where to write \\"mock\\" data — inline."
license: 'It''s MIT'
---

# Mock data
`;

    expect(markdownFrontMatter(source, "name")).toBe("mock-data");
    expect(markdownFrontMatter(source, "description")).toBe(
      'Where to write "mock" data — inline.',
    );
    expect(markdownFrontMatter(source, "license")).toBe("It's MIT");
  });

  it("reads a folded or literal block up to the next key, on one line", () => {
    const source = `---
name: scroll-world
description: >
  Build an immersive
  scroll-scrubbed page.

  Use it for a landing page.
license: MIT
---
`;

    expect(markdownFrontMatter(source, "description")).toBe(
      "Build an immersive scroll-scrubbed page. Use it for a landing page.",
    );
    expect(markdownFrontMatter(source, "license")).toBe("MIT");
  });

  it("is nothing without front matter, without the key, or with an empty value", () => {
    expect(
      markdownFrontMatter("# Jobs\n\ndescription: x\n", "description"),
    ).toBe(undefined);
    expect(markdownFrontMatter("---\nname: x\n---\n", "description")).toBe(
      undefined,
    );
    expect(
      markdownFrontMatter('---\ndescription: ""\n---\n', "description"),
    ).toBe(undefined);
  });
});
