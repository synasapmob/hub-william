import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { strToU8, zipSync } from "fflate";
import type { Plugin } from "vite";

import {
  catalogAddress,
  skillArchiveAddress,
  skillsBundleAddress,
  toolArchiveAddress,
} from "../../src/services/catalog/catalog-addresses.js";
import { collectionIdForPath } from "../../src/services/catalog/catalog-collections.js";
import {
  indexSkill,
  skillsIndexTsv,
  type IndexedSkill,
} from "../../src/services/skills/skills-index.js";
import {
  isSkillPreviewFile,
  skillLocation,
} from "../../src/services/skills/skills-paths.js";

const REPOSITORY_ROOT = fileURLToPath(new URL("../../../../", import.meta.url));
const ARCHIVE_MTIME = new Date("1980-01-01T00:00:00Z");

interface CatalogFile {
  path: string;
  /** Text for a tool, bytes for a skill, which may hold more than text. */
  contents: string | Uint8Array;
}

function bytesOf(contents: string | Uint8Array) {
  return typeof contents === "string" ? strToU8(contents) : contents;
}

/**
 * Every file of a skills folder, but not what sits there for the repository or
 * for the page: the tests of a script, what Python leaves behind, and the
 * `preview` folder of a skill, which the site bundles into the page and an agent
 * has no use for.
 */
function readSkillFiles(directory: string, files: CatalogFile[] = []) {
  for (const name of readdirSync(directory).sort()) {
    if (name.startsWith(".") || name === "__pycache__") continue;

    const path = join(directory, name);

    if (statSync(path).isDirectory()) {
      readSkillFiles(path, files);
    } else if (!name.endsWith("_test.py")) {
      const repositoryPath = relative(REPOSITORY_ROOT, path)
        .split(sep)
        .join("/");

      if (isSkillPreviewFile(repositoryPath)) continue;

      files.push({ path: repositoryPath, contents: readFileSync(path) });
    }
  }

  return files;
}

/** Publish tool and skill sources and their archives with unchanged bytes. */
export function catalogEndpoint(): Plugin {
  return {
    name: "hub-william-catalog-endpoint",
    apply: "build",
    generateBundle() {
      if (this.environment.name === "ssr") return;

      const base = process.env.VITE_BASE_PATH ?? "/";
      const files: CatalogFile[] = [];
      const url = (address: string) => `${base}${address}`;
      // Where the site serves a file of a contributor: under the owner and their @.
      const addressOf = (repositoryPath: string) => {
        const address = catalogAddress(repositoryPath);

        if (!address)
          throw new Error(`${repositoryPath} is not a file of a contributor`);

        return address;
      };
      const grouped = new Map<string, CatalogFile[]>();
      const walk = (directory: string) => {
        for (const name of readdirSync(directory).sort()) {
          if (name.startsWith(".")) continue;
          const path = join(directory, name);
          if (statSync(path).isDirectory()) {
            walk(path);
          } else {
            const normalized = relative(REPOSITORY_ROOT, path)
              .split(sep)
              .join("/");
            const id = collectionIdForPath(normalized);
            if (!id) continue;
            const key = `${normalized.split("/")[1]}/tools/${id}`;
            const members = grouped.get(key) ?? [];
            members.push({
              path: normalized,
              contents: readFileSync(path, "utf8"),
            });
            grouped.set(key, members);
          }
        }
      };
      // The skills of an owner: every file, and the files of each skill.
      const skillsByOwner = new Map<string, CatalogFile[]>();
      const contributorsRoot = join(REPOSITORY_ROOT, "contributors");
      for (const owner of readdirSync(contributorsRoot, {
        withFileTypes: true,
      }).sort((left, right) => left.name.localeCompare(right.name))) {
        if (!owner.isDirectory() || owner.name.startsWith(".")) continue;
        const directory = join(contributorsRoot, owner.name, "tools");
        if (existsSync(directory)) walk(directory);
        const skillsDirectory = join(contributorsRoot, owner.name, "skills");
        if (existsSync(skillsDirectory)) {
          skillsByOwner.set(owner.name, readSkillFiles(skillsDirectory));
        }
      }
      const archive = (
        id: string,
        address: string,
        entries: Record<string, Uint8Array>,
      ) => {
        const zip = zipSync(entries, { level: 9, mtime: ARCHIVE_MTIME });
        this.emitFile({
          type: "asset",
          fileName: address,
          source: zip,
        });
        return {
          id,
          path: address,
          url: url(address),
          bytes: zip.byteLength,
          files: Object.keys(entries).length,
        };
      };
      const collections = [...grouped.entries()].map(([id, members]) => {
        files.push(...members);

        const [owner, , toolId] = id.split("/");

        return archive(
          id,
          toolArchiveAddress(owner, toolId),
          Object.fromEntries(
            members.map((file) => [file.path, bytesOf(file.contents)]),
          ),
        );
      });
      // Every skill, as Link skills reads them. A skill that is not valid (no name,
      // no description, a name that is not its folder) stops the build.
      const indexedSkills: IndexedSkill[] = [];
      for (const [owner, members] of skillsByOwner) {
        files.push(...members);

        for (const file of members) {
          if (skillLocation(file.path)?.file === "SKILL.md") {
            indexedSkills.push(
              indexSkill(
                file.path,
                new TextDecoder().decode(bytesOf(file.contents)),
              ),
            );
          }
        }

        // What Link skills unpacks: every skill and the shared rules, by repository path.
        collections.push(
          archive(
            `${owner}/skills`,
            skillsBundleAddress(owner),
            Object.fromEntries(
              members.map((file) => [file.path, bytesOf(file.contents)]),
            ),
          ),
        );

        // What a reader downloads for one skill: its folder, under its own name.
        const bySkill = new Map<string, Record<string, Uint8Array>>();
        for (const file of members) {
          const location = skillLocation(file.path);
          if (!location) continue;

          const entries = bySkill.get(location.skill) ?? {};
          entries[`${location.skill}/${location.file}`] = bytesOf(
            file.contents,
          );
          bySkill.set(location.skill, entries);
        }
        for (const [skill, entries] of bySkill) {
          collections.push(
            archive(
              `${owner}/skills/${skill}`,
              skillArchiveAddress(owner, skill),
              entries,
            ),
          );
        }
      }

      for (const file of files) {
        this.emitFile({
          type: "asset",
          fileName: addressOf(file.path),
          source: file.contents,
        });
      }

      this.emitFile({
        type: "asset",
        fileName: "catalog/skills.tsv",
        source: skillsIndexTsv(indexedSkills),
      });

      this.emitFile({
        type: "asset",
        fileName: "catalog/index.json",
        source: `${JSON.stringify(
          {
            description:
              "Shared and contributed tool and skill documentation and downloads.",
            repository: "https://github.com/synasapmob/hub-william",
            count: files.length,
            documents: files.map((file) => ({
              id: file.path.replace(/\.md$/, ""),
              path: file.path,
              url: url(addressOf(file.path)),
              bytes:
                typeof file.contents === "string"
                  ? Buffer.byteLength(file.contents)
                  : file.contents.byteLength,
            })),
            collections,
          },
          null,
          2,
        )}\n`,
      });
    },
  };
}
