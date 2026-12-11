import { describe, expect, it } from "vitest";

import { catalogService } from "./catalog-service";
import {
  collectionIdForPath,
  collectionPresentation,
  compareCollectionIds,
  listedCatalogPaths,
} from "./catalog-collections";

describe("supported tool catalogue", () => {
  it("publishes the current shared tools, without the ones that moved to a contributor", () => {
    expect(catalogService.collections().map((tool) => tool.id)).toEqual([
      "gateway",
      "job-crawler",
    ]);
    for (const notShared of [
      "download-reel",
      "edge-tts",
      "vosk",
      "documents",
      "mcp",
      "skills",
      "tags",
      "github",
      "opencode",
      "omp",
    ]) {
      expect(catalogService.findCollection(notShared)).toBeNull();
    }
  });

  it("keeps new tool contributions discoverable and archives scoped to their owner", () => {
    const id = collectionIdForPath(
      "contributors/alice/tools/review-helper/README.md",
    );
    expect(id).toBe("review-helper");
    expect(collectionPresentation(id!)).toMatchObject({
      label: "Review helper",
    });
    expect(
      [
        "review-helper",
        "edge-tts",
        "gateway",
        "download-reel",
        "another-tool",
      ].sort(compareCollectionIds),
    ).toEqual([
      "gateway",
      "download-reel",
      "edge-tts",
      "another-tool",
      "review-helper",
    ]);
    const contributedTool = {
      ...catalogService.findCollection("gateway")!,
      contributor: "alice",
    };
    expect(catalogService.collectionArchive(contributedTool).url).toBe(
      `${window.location.origin}/catalog/collections/alice/tools/gateway.zip`,
    );
    expect(catalogService.collections("missing-contributor")).toEqual([]);
    expect(
      catalogService.findCollection("gateway", "missing-contributor"),
    ).toBeNull();
  });

  it("excludes workflow and retired tool sources from the product catalogue", () => {
    expect(
      collectionIdForPath("contributors/default/libraries/harness/AGENTS.md"),
    ).toBeNull();
    expect(
      collectionIdForPath(
        "contributors/default/tools/installer/machine-installer.md",
      ),
    ).toBeNull();
    expect(
      collectionIdForPath("contributors/default/tools/mcp/mcp-servers.md"),
    ).toBeNull();
    expect(
      collectionIdForPath(
        "contributors/synasapmob/tools/installer/codex-workflow.md",
      ),
    ).toBeNull();
    expect(
      collectionIdForPath("contributors/default/tools/opencode/opencode.md"),
    ).toBeNull();
    expect(
      collectionIdForPath("contributors/default/tools/omp/omp.md"),
    ).toBeNull();
    expect(
      collectionIdForPath("contributors/default/tools/gateway/gateway.md"),
    ).toBe("gateway");
  });

  it("keeps every tool file in its corresponding download archive", () => {
    for (const collection of catalogService.collections()) {
      const files = catalogService.collectionFiles(collection);
      expect(files.length).toBeGreaterThan(0);
      expect(catalogService.collectionArchive(collection)).toEqual({
        name: `${collection.id}.zip`,
        url: `${window.location.origin}/catalog/collections/default/tools/${collection.id}.zip`,
      });
      for (const file of files) {
        expect(collectionIdForPath(file.path)).toBe(collection.id);
        expect(file.url).toBe(`${window.location.origin}/catalog/${file.path}`);
        expect(file.source).toContain("# ");
      }
    }
  });

  it("documents the agent config the gateway installer writes", () => {
    const gateway = catalogService.findCollection("gateway");
    const file = catalogService
      .collectionFiles(gateway!)
      .find((entry) => entry.name === "gateway.md");

    expect(file?.source).toContain('model_provider = "hub-william"');
    expect(file?.source).toContain("[model_providers.hub-william]");
    expect(file?.source).toContain("/gateway/openai/v1");
    expect(file?.source).toContain("experimental_bearer_token");
    expect(file?.source).toContain('wire_api = "responses"');
    expect(file?.source).toContain("ANTHROPIC_BASE_URL");
    expect(file?.source).toContain("/gateway/claude");
    expect(file?.source).toContain("/gateway/grok/v1");
    expect(file?.source).toContain("/gateway/gemini");
    expect(file?.source).toContain("GOOGLE_GEMINI_BASE_URL");
    expect(file?.source).toContain("GEMINI_API_KEY");
    expect(file?.source).toContain("~/.codex/config.toml");
    expect(file?.source).toContain(
      "install.sh | bash -s -- 'YOUR_GATEWAY_KEY'",
    );
    expect(file?.source).toContain("hidden prompt");
  });
});

describe("contributed skills", () => {
  it("shows a contributor's tools as plain tool cards", () => {
    expect(catalogService.contributors()).toContain("synasapmob");
    expect(
      catalogService.collections("synasapmob").map((tool) => tool.id),
    ).toEqual([
      "download-reel",
      "edge-tts",
      "vosk",
      "skills",
      "link-skills",
      "memory",
    ]);
    expect(catalogService.findCollection("skills")).toBeNull();
  });

  it("keeps every skill and the shared rules in one archive", () => {
    const skills = catalogService.findCollection("skills", "synasapmob");

    expect(catalogService.collectionArchive(skills!)).toEqual({
      name: "skills.zip",
      url: `${window.location.origin}/catalog/collections/synasapmob/tools/skills.zip`,
    });
    expect(
      catalogService
        .collectionFiles(skills!)
        .filter((file) => ["SKILL.md", "AGENTS.md"].includes(file.name))
        .map((file) => file.path),
    ).toEqual([
      "contributors/synasapmob/tools/skills/frontend-convention/SKILL.md",
      "contributors/synasapmob/tools/skills/linear-task-scope/SKILL.md",
      "contributors/synasapmob/tools/skills/mock-data/SKILL.md",
      "contributors/synasapmob/tools/skills/operator-cli/SKILL.md",
      "contributors/synasapmob/tools/skills/rules/AGENTS.md",
      "contributors/synasapmob/tools/skills/scroll-world/SKILL.md",
    ]);
  });

  it("lists a skill by its SKILL.md and not by the files it bundles", () => {
    const skills = catalogService.findCollection("skills", "synasapmob");

    expect(
      catalogService.collectionFiles(skills!).map((file) => file.path),
    ).toEqual([
      "contributors/synasapmob/tools/skills/frontend-convention/SKILL.md",
      "contributors/synasapmob/tools/skills/linear-task-scope/SKILL.md",
      "contributors/synasapmob/tools/skills/mock-data/SKILL.md",
      "contributors/synasapmob/tools/skills/operator-cli/SKILL.md",
      "contributors/synasapmob/tools/skills/rules/AGENTS.md",
      "contributors/synasapmob/tools/skills/scroll-world/SKILL.md",
    ]);
  });

  it("keeps the files outside any skill folder listed", () => {
    expect(
      listedCatalogPaths([
        "contributors/a/tools/pack/one/SKILL.md",
        "contributors/a/tools/pack/one/LICENSE",
        "contributors/a/tools/pack/one/references/deep/guide.md",
        "contributors/a/tools/pack/one/references/run.py",
        "contributors/a/tools/pack/rules/AGENTS.md",
        "contributors/a/tools/other/other.md",
        "contributors/a/tools/other/helper.sh",
      ]),
    ).toEqual([
      "contributors/a/tools/pack/one/SKILL.md",
      "contributors/a/tools/pack/rules/AGENTS.md",
      "contributors/a/tools/other/other.md",
      "contributors/a/tools/other/helper.sh",
    ]);
  });

  it("describes a skill from its text rather than its front matter", () => {
    const skills = catalogService.findCollection("skills", "synasapmob");
    const file = catalogService
      .collectionFiles(skills!)
      .find((entry) => entry.path.endsWith("/mock-data/SKILL.md"));

    expect(file?.title).toBe("Mock data");
    expect(file?.description).not.toMatch(/^---|name:/);
  });

  it("shows a tool made of two scripts and no Markdown as a card", () => {
    const link = catalogService.findCollection("link-skills", "synasapmob");

    expect(
      catalogService.collectionFiles(link!).map((file) => file.name),
    ).toEqual(["link.sh", "unlink.sh"]);
  });

  it("describes a script from its own leading comment", () => {
    const link = catalogService.findCollection("link-skills", "synasapmob");
    const script = catalogService
      .collectionFiles(link!)
      .find((file) => file.name === "link.sh");

    expect(script?.title).toBe(
      "link-skills: install the Hub William skills into ~/.agents",
    );
    expect(script?.description).toMatch(/^Copies every skill/);
    expect(script?.description).not.toContain("#");
  });

  it("serves the link script from the published catalogue", () => {
    expect(
      catalogService.linkSkillsScriptUrl("link.sh", "https://hub.example"),
    ).toBe(
      "https://hub.example/catalog/contributors/synasapmob/tools/link-skills/link.sh",
    );
  });
});

describe("job crawler URL", () => {
  it("serves the crawler from the published catalogue", () => {
    expect(catalogService.jobCrawlerScriptUrl("https://hub.example")).toBe(
      "https://hub.example/catalog/contributors/default/tools/job-crawler/job-crawler.py",
    );
  });

  it("presents the crawler as a tool of its own, after memory", () => {
    expect(collectionPresentation("job-crawler").label).toBe("Job crawler");
    expect(compareCollectionIds("memory", "job-crawler")).toBeLessThan(0);
  });
});

describe("installer URLs", () => {
  it("serves each retained installer from the current published origin", () => {
    expect(catalogService.gatewayInstallerUrl("https://hub.example")).toBe(
      "https://hub.example/install.sh",
    );
    expect(catalogService.openCodeInstallerUrl("https://hub.example")).toBe(
      "https://hub.example/opencode.py",
    );
    expect(catalogService.ompInstallerUrl("https://hub.example")).toBe(
      "https://hub.example/omp.py",
    );
    expect(catalogService.downloadReelScriptUrl("https://hub.example")).toBe(
      "https://hub.example/download-reel.sh",
    );
    expect(catalogService.autoGplxInstallerUrl("https://hub.example")).toBe(
      "https://hub.example/auto-gplx.sh",
    );
    expect(
      catalogService.autoGplxWindowsInstallerUrl("https://hub.example"),
    ).toBe("https://hub.example/auto-gplx-windows.ps1");
    expect(catalogService.autoGplxWindowsDownloadUrl()).toBe(
      "https://github.com/synasapmob/hub-william/releases/download/auto-gplx-windows/auto-gplx-windows.zip",
    );
  });
});
