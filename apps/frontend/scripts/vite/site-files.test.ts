import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import { resolveSiteFiles } from "./site-files.ts";

describe("resolveSiteFiles", () => {
  const roots: string[] = [];
  const repository = (files: string[]) => {
    const root = mkdtempSync(join(tmpdir(), "site-files-"));
    roots.push(root);
    for (const file of files) {
      mkdirSync(dirname(join(root, file)), { recursive: true });
      writeFileSync(join(root, file), "text");
    }
    return root;
  };

  afterEach(() => {
    for (const root of roots.splice(0)) {
      rmSync(root, { recursive: true, force: true });
    }
  });

  it("serves a file at its address and a folder under its address", () => {
    const root = repository([
      "tools/a/a.py",
      "app/one.py",
      "app/deep/two.json",
    ]);

    const resolved = resolveSiteFiles(root, {
      "a.py": "tools/a/a.py",
      "app/": "app/",
    });

    expect([...resolved.keys()].sort()).toEqual([
      "a.py",
      "app/deep/two.json",
      "app/one.py",
    ]);
    expect(resolved.get("a.py")).toBe(join(root, "tools/a/a.py"));
  });

  it("leaves out dotfiles and what Python leaves behind", () => {
    const root = repository([
      "app/one.py",
      "app/.DS_Store",
      "app/__pycache__/one.cpython-39.pyc",
      "app/two.pyc",
    ]);

    expect([...resolveSiteFiles(root, { "app/": "app/" }).keys()]).toEqual([
      "app/one.py",
    ]);
  });

  it("fails when a file is not there, so that the build leaves none out", () => {
    const root = repository([]);

    expect(() => resolveSiteFiles(root, { "a.py": "missing.py" })).toThrow(
      "missing.py is not there",
    );
  });

  it("fails when an address would be served twice", () => {
    const root = repository(["app/one.py", "other/one.py"]);

    expect(() =>
      resolveSiteFiles(root, { "app/": "app/", "app/one.py": "other/one.py" }),
    ).toThrow("app/one.py is listed twice");
  });
});
