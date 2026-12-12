/**
 * The owner whose folder holds what Hub William itself ships, `contributors/default`.
 *
 * It is an owner like any contributor: `@default` on a card and in every address,
 * a page of its own (`/tools/default`) and a row in the catalogue menu, which
 * shows the logo of Hub William for it, since there is no GitHub account behind it.
 */
export const SYSTEM_OWNER = "default";

/** What `?node=` and `?skill=` hold for an entry: `<owner>/<id>`, so that two owners who name theirs alike do not meet. */
export function entryKey(owner: string, id: string) {
  return `${owner}/${id}`;
}

/**
 * Whether a `<owner>/<id>` names the entry, ignoring case. A bare `<id>` is
 * accepted too, for the links that were written before the owner was in them,
 * and names the first entry with that id.
 */
export function matchesEntryKey(
  entry: { contributor: string; id: string },
  key: string,
) {
  const slash = key.indexOf("/");
  const owner = slash === -1 ? null : key.slice(0, slash).toLowerCase();
  const id = (slash === -1 ? key : key.slice(slash + 1)).toLowerCase();

  return (
    entry.id === id &&
    (owner === null || entry.contributor.toLowerCase() === owner)
  );
}

/** A query string as a person writes it: a `/` is allowed in one, so it is `?node=synasapmob/vosk` and not `?node=synasapmob%2Fvosk`. */
export function readableSearch(params: URLSearchParams) {
  return params.toString().replaceAll("%2F", "/");
}

/** The owners to list, once each: the system's first, then the others by name. */
export function sortedOwners(names: Iterable<string>) {
  return [...new Set(names)].sort(
    (left, right) =>
      Number(right === SYSTEM_OWNER) - Number(left === SYSTEM_OWNER) ||
      left.localeCompare(right),
  );
}
