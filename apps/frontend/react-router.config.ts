import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Config } from "@react-router/dev/config";

import { collectionIdForPath } from "./src/services/catalog/catalog-collections.js";

const basePath = process.env.VITE_BASE_PATH ?? "/";
const contributorsRoot = fileURLToPath(
  new URL("../../contributors", import.meta.url),
);

function hasToolDocuments(directory: string, relativePath: string): boolean {
  if (!existsSync(directory)) return false;
  return readdirSync(directory, { withFileTypes: true }).some((entry) => {
    if (entry.name.startsWith(".")) return false;
    const path = `${relativePath}/${entry.name}`;
    return entry.isDirectory()
      ? hasToolDocuments(join(directory, entry.name), path)
      : entry.name.endsWith(".md") && collectionIdForPath(path) !== null;
  });
}

/** An extension is `<id>/<id>.md` in its owner's `extensions` folder. */
function hasExtensionDocuments(directory: string) {
  if (!existsSync(directory)) return false;
  return readdirSync(directory, { withFileTypes: true }).some(
    (entry) =>
      entry.isDirectory() &&
      existsSync(join(directory, entry.name, `${entry.name}.md`)),
  );
}

/** A skill is `<category>/<skill>/SKILL.md` in its owner's `skills` folder. */
function hasSkillDocuments(directory: string) {
  if (!existsSync(directory)) return false;
  return readdirSync(directory, { withFileTypes: true }).some(
    (category) =>
      category.isDirectory() &&
      !category.name.startsWith(".") &&
      readdirSync(join(directory, category.name), {
        withFileTypes: true,
      }).some(
        (skill) =>
          skill.isDirectory() &&
          existsSync(join(directory, category.name, skill.name, "SKILL.md")),
      ),
  );
}

/** The page of each contributor, other than `default`, who has something in `section`. */
function contributorPages(
  section: "tools" | "extensions" | "skills",
  hasEntries: (directory: string, relativePath: string) => boolean,
) {
  return readdirSync(contributorsRoot, { withFileTypes: true })
    .filter(
      (entry) =>
        entry.isDirectory() &&
        entry.name !== "default" &&
        !entry.name.startsWith("."),
    )
    .filter((entry) =>
      hasEntries(
        join(contributorsRoot, entry.name, section),
        `contributors/${entry.name}/${section}`,
      ),
    )
    .map((entry) => `/${section}/${entry.name}`)
    .sort();
}

export default {
  appDirectory: "src",
  ssr: false,
  basename: basePath,
  prerender: () => [
    "/",
    "/tools",
    "/extensions",
    "/extensions/jobs",
    "/extensions/auto-gplx",
    "/skills",
    "/agents",
    "/playground",
    ...contributorPages("tools", hasToolDocuments),
    ...contributorPages("extensions", hasExtensionDocuments),
    ...contributorPages("skills", hasSkillDocuments),
  ],
} satisfies Config;
