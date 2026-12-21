import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { extensionsService } from "./extensions-service";

describe("extensionsService", () => {
  it("lists the extensions from their Markdown, Jobs first, each under its owner", () => {
    expect(extensionsService.extensions()).toEqual([
      {
        id: "jobs",
        contributor: "default",
        title: "Jobs",
        summary:
          "IT jobs collected every hour from job boards and company career pages, with filters for source, role, location and salary.",
        href: "/extensions/jobs",
      },
      {
        id: "auto-gplx",
        contributor: "default",
        title: "Auto GPLX",
        summary:
          "An app for macOS and Windows that clicks spots you save, and reads questions on screen and clicks their answers from its question bank, on a schedule you set. One command installs it.",
        href: "/extensions/auto-gplx",
      },
    ]);
  });

  it("has a page of its own for every extension it lists", () => {
    for (const { id } of extensionsService.extensions()) {
      expect(
        existsSync(
          join(process.cwd(), "src/routes/third-party/extensions", id),
        ),
        id,
      ).toBe(true);
    }
  });

  it("lists default as a contributor, first, and keeps the extensions of each apart", () => {
    expect(extensionsService.contributors()[0]).toBe("default");
    expect(extensionsService.extensions("default")).toEqual(
      extensionsService
        .extensions()
        .filter(({ contributor }) => contributor === "default"),
    );
    expect(extensionsService.extensions("default").length).toBeGreaterThan(0);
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
