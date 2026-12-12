import { describe, expect, it } from "vitest";

import {
  catalogAddress,
  skillArchiveAddress,
  skillsBundleAddress,
  toolArchiveAddress,
} from "./catalog-addresses";

describe("catalogAddress", () => {
  it("puts the kind first, then the owner and their @, and keeps the rest of the repository path", () => {
    expect(
      catalogAddress("contributors/synasapmob/tools/link-skills/link.sh"),
    ).toBe("tools/@synasapmob/link-skills/link.sh");
    expect(
      catalogAddress("contributors/default/tools/job-crawler/job-crawler.py"),
    ).toBe("tools/@default/job-crawler/job-crawler.py");
    expect(
      catalogAddress(
        "contributors/oso95/skills/video/scroll-world/references/pipeline.md",
      ),
    ).toBe("skills/@oso95/video/scroll-world/references/pipeline.md");
    expect(
      catalogAddress("contributors/default/extensions/auto-gplx/auto-gplx.md"),
    ).toBe("extensions/@default/auto-gplx/auto-gplx.md");
    expect(catalogAddress("/contributors/alice/tools/x/x.md")).toBe(
      "tools/@alice/x/x.md",
    );
  });

  it("has no address for what is not a file of a contributor", () => {
    for (const path of [
      "apps/frontend/src/root.tsx",
      "contributors",
      "contributors/alice",
      "contributors/alice/tools",
      "docs/architecture/tools.md",
    ]) {
      expect(catalogAddress(path), path).toBeNull();
    }
  });
});

describe("archive addresses", () => {
  it("lie beside what they hold, under the kind and the owner", () => {
    expect(toolArchiveAddress("default", "gateway")).toBe(
      "tools/@default/gateway.zip",
    );
    expect(skillArchiveAddress("oso95", "scroll-world")).toBe(
      "skills/@oso95/scroll-world.zip",
    );
    expect(skillsBundleAddress("synasapmob")).toBe("skills/@synasapmob.zip");
  });
});
