import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";

/** What a folder of the repository does not give to the site: its dotfiles and what Python leaves behind. */
function skipped(name: string) {
  return (
    name.startsWith(".") || name === "__pycache__" || name.endsWith(".pyc")
  );
}

/**
 * Every file the site serves at its root, as address → path of the file. An
 * address that ends in "/" is a folder: each file in it is served under it.
 * A file that is not there is an error: the build must not leave one out.
 */
export function resolveSiteFiles(
  root: string,
  files: Record<string, string>,
): Map<string, string> {
  const resolved = new Map<string, string>();
  const add = (address: string, path: string) => {
    if (resolved.has(address))
      throw new Error(`site-files: ${address} is listed twice`);
    resolved.set(address, path);
  };
  const walk = (address: string, directory: string) => {
    for (const name of readdirSync(directory).sort()) {
      if (skipped(name)) continue;
      const path = join(directory, name);
      if (statSync(path).isDirectory()) walk(`${address}${name}/`, path);
      else add(`${address}${name}`, path);
    }
  };

  for (const [address, source] of Object.entries(files)) {
    const path = join(root, source);
    if (!existsSync(path))
      throw new Error(`site-files: ${source} is not there`);
    if (address.endsWith("/")) walk(address, path);
    else add(address, path);
  }

  return resolved;
}

function readSiteFiles() {
  const root = fileURLToPath(new URL("../../../../", import.meta.url));
  const manifest = JSON.parse(
    readFileSync(
      join(root, "scripts", "served", "served-site-files.json"),
      "utf8",
    ),
  ) as { files: Record<string, string> };
  return resolveSiteFiles(root, manifest.files);
}

/** Serve and publish the files of `scripts/served/served-site-files.json` at the root of the site, as `public/` once did. */
export function siteFiles(): Plugin {
  let base = "/";

  const serve = (
    request: IncomingMessage,
    response: ServerResponse,
    next: () => void,
  ) => {
    const pathname = decodeURIComponent((request.url ?? "").split("?")[0]);
    const path = pathname.startsWith(base)
      ? readSiteFiles().get(pathname.slice(base.length))
      : undefined;
    if (!path) {
      next();
      return;
    }
    response.statusCode = 200;
    response.setHeader("Content-Type", "text/plain; charset=utf-8");
    response.setHeader("Cache-Control", "no-store");
    response.end(readFileSync(path));
  };

  return {
    name: "hub-william-site-files",
    configResolved(config) {
      base = config.base;
    },
    generateBundle() {
      if (this.environment.name === "ssr") return;

      for (const [address, path] of readSiteFiles()) {
        this.emitFile({
          type: "asset",
          fileName: address,
          source: readFileSync(path),
        });
      }
    },
    configureServer(server) {
      server.middlewares.use(serve);
    },
    configurePreviewServer(server) {
      server.middlewares.use(serve);
    },
  };
}
