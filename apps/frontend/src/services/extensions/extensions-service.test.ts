import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { extensionsService } from "./extensions-service";

describe("extensionsService", () => {
  it("lists the shared extensions from their Markdown, Jobs first", () => {
    expect(extensionsService.extensions()).toEqual([
      {
        id: "jobs",
        contributor: null,
        title: "Jobs",
        summary:
          "IT jobs collected every hour from job boards and company career pages, with filters for source, role, location and salary.",
        href: "/extensions/jobs",
      },
      {
        id: "auto-gplx",
        contributor: null,
        title: "Auto GPLX",
        summary:
          "An app for macOS and Windows that clicks spots you save, and clicks the answers you choose by their number, on a schedule you set. One command installs it.",
        href: "/extensions/auto-gplx",
      },
    ]);
  });

  it("has a page of its own for every extension it lists", () => {
    const everyone = [null, ...extensionsService.contributors()].flatMap(
      (contributor) => extensionsService.extensions(contributor),
    );

    for (const { id } of everyone) {
      expect(
        existsSync(join(process.cwd(), "src/routes", `_app.extensions.${id}`)),
        id,
      ).toBe(true);
    }
  });

  it("keeps the shared extensions apart from those of a contributor", () => {
    expect(extensionsService.contributors()).not.toContain("default");
    expect(extensionsService.extensions("nobody")).toEqual([]);
  });

  it("finds an extension by its title, its id or what it does, ignoring case", () => {
    const [jobs, autoGplx] = extensionsService.extensions();

    expect(extensionsService.matchesQuery(jobs, "JOBS")).toBe(true);
    expect(extensionsService.matchesQuery(jobs, "career pages")).toBe(true);
    expect(extensionsService.matchesQuery(autoGplx, "auto-gplx")).toBe(true);
    expect(extensionsService.matchesQuery(autoGplx, "career pages")).toBe(
      false,
    );
    expect(extensionsService.matchesQuery(jobs, "  ")).toBe(true);
  });
});
