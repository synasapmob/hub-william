import { describe, expect, it } from "vitest";

import {
  SYSTEM_OWNER,
  entryKey,
  matchesEntryKey,
  readableSearch,
  sortedOwners,
} from "./catalog-owners";

describe("entry keys", () => {
  const alice = { contributor: "alice", id: "deploy" };
  const system = { contributor: SYSTEM_OWNER, id: "deploy" };

  it("name an entry by its owner and its id, so that two owners with the same id do not meet", () => {
    expect(entryKey("synasapmob", "vosk")).toBe("synasapmob/vosk");
    expect(matchesEntryKey(alice, "alice/deploy")).toBe(true);
    expect(matchesEntryKey(system, "alice/deploy")).toBe(false);
    expect(matchesEntryKey(alice, "default/deploy")).toBe(false);
  });

  it("ignore case, and take a bare id for any owner's", () => {
    expect(matchesEntryKey(alice, "Alice/DEPLOY")).toBe(true);
    expect(matchesEntryKey(alice, "deploy")).toBe(true);
    expect(matchesEntryKey(system, "deploy")).toBe(true);
    expect(matchesEntryKey(alice, "lint")).toBe(false);
  });

  it("are written in an address with their slash, not as %2F", () => {
    expect(
      readableSearch(
        new URLSearchParams({ node: "synasapmob/vosk", a: "b c" }),
      ),
    ).toBe("node=synasapmob/vosk&a=b+c");
  });
});

describe("sortedOwners", () => {
  it("lists each owner once, the system's first and the others by name", () => {
    expect(
      sortedOwners([
        "synasapmob",
        SYSTEM_OWNER,
        "alice",
        "synasapmob",
        "oso95",
      ]),
    ).toEqual([SYSTEM_OWNER, "alice", "oso95", "synasapmob"]);
  });

  it("lists nobody when there is nobody", () => {
    expect(sortedOwners([])).toEqual([]);
  });
});
