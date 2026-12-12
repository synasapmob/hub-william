/**
 * Where the site serves what a contributor has published, and how a person writes it.
 *
 * Every address begins with what the file is (`tools`, `extensions` or `skills`)
 * and then the owner with their `@`, as everything else about Hub William does
 * (`@synasapmob/frontend-convention`), so that two contributors who name a file
 * alike do not meet:
 *
 *   contributors/<owner>/<kind>/<rest>   is served at   /<kind>/@<owner>/<rest>
 *
 * and the zip of a tool, of a skill, or of all of an owner's skills is beside
 * what it holds: `/tools/@<owner>/<id>.zip`, `/skills/@<owner>/<skill>.zip` and
 * `/skills/@<owner>.zip`. The `default` owner is the shared catalogue, `@default`.
 *
 * The files a contributor's folder gives the site at one name, such as the
 * installers (`/extensions/@default/auto-gplx.sh`), are listed in
 * `scripts/served/served-site-files.json` instead. Shared with the site build
 * (`scripts/vite/catalog-endpoint.ts`), so it imports nothing from the browser.
 */

/** The address, without a leading slash, of a file of the repository under `contributors/`, or null for any other. */
export function catalogAddress(repositoryPath: string) {
  const segments = repositoryPath.replace(/^\/+/, "").split("/");
  const [root, owner, kind, ...rest] = segments;

  if (root !== "contributors" || !owner || !kind || rest.length === 0)
    return null;

  return `${kind}/@${owner}/${rest.join("/")}`;
}

/** The zip of a tool, beside its folder. */
export function toolArchiveAddress(owner: string, id: string) {
  return `tools/@${owner}/${id}.zip`;
}

/** The zip of one skill, with its folder at the top. */
export function skillArchiveAddress(owner: string, skill: string) {
  return `skills/@${owner}/${skill}.zip`;
}

/** The zip of every skill of an owner, by repository path, and the shared rules when they have them. */
export function skillsBundleAddress(owner: string) {
  return `skills/@${owner}.zip`;
}
