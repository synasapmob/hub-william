import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { collectionIdForPath } from "./catalog-collections";

describe("collectionIdForPath", () => {
  it("lists the documents and the scripts of a tool under the tool", () => {
    expect(
      collectionIdForPath("contributors/default/tools/gateway/gateway.md"),
    ).toBe("gateway");
    expect(
      collectionIdForPath(
        "contributors/synasapmob/tools/job-crawler/job-crawler.py",
      ),
    ).toBe("job-crawler");
    expect(
      collectionIdForPath("contributors/synasapmob/tools/link-skills/link.sh"),
    ).toBe("link-skills");
  });

  it("leaves out the installers of the default tools: the site serves them at its root", () => {
    for (const path of [
      "contributors/default/tools/gateway/gateway.py",
      "contributors/default/tools/download-reel/download-reel.sh",
      "contributors/default/tools/omp/omp.py",
      "contributors/default/tools/opencode/opencode.py",
    ]) {
      expect(collectionIdForPath(path), path).toBeNull();
    }
  });

  it("leaves out the tests of a script and what Python leaves behind", () => {
    for (const path of [
      "contributors/default/tools/gateway/gateway_installer_test.py",
      "contributors/synasapmob/tools/job-crawler/job_crawler_test.py",
      "contributors/synasapmob/tools/memory/__pycache__/memory.cpython-39.pyc",
    ]) {
      expect(collectionIdForPath(path), path).toBeNull();
    }
  });

  it("leaves out every file that the site serves from a folder of contributors", () => {
    const manifest = JSON.parse(
      readFileSync(
        join(process.cwd(), "../../scripts/served/served-site-files.json"),
        "utf8",
      ),
    ) as { files: Record<string, string> };
    const served = Object.values(manifest.files).filter((path) =>
      path.startsWith("contributors/"),
    );

    expect(served.length).toBeGreaterThan(0);
    for (const path of served) {
      expect(collectionIdForPath(path), path).toBeNull();
    }
  });
});
