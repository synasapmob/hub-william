/** The first `# Heading` of a Markdown file, which is how a tool or an extension names itself. */
export function markdownTitle(source: string) {
  return /^#\s+(.+)$/m.exec(source)?.[1];
}

/** The first paragraph that is not a heading, table, list or code: the sentence a card shows under the title. */
export function markdownSummary(source: string, fallback: string) {
  return (
    source
      .replace(/^---\n[\s\S]*?\n---\n/, "")
      .replace(/^#\s+.+\n/, "")
      .split(/\n\s*\n/)
      .map((block) => block.trim())
      .find(
        (block) => block && !/^(#{1,6}\s|\||```|[-*]\s|\d+\.\s|`)/.test(block),
      )
      ?.replace(/\s+/g, " ") ?? fallback
  );
}

/**
 * One value of the front matter at the top of a Markdown file: a plain or quoted
 * line, or a `>` or `|` block, which the `description` of a skill often is.
 */
export function markdownFrontMatter(source: string, key: string) {
  const lines = /^---\n([\s\S]*?)\n---(?:\n|$)/.exec(source)?.[1].split("\n");
  const index = lines?.findIndex((line) => line.startsWith(`${key}:`)) ?? -1;

  if (!lines || index === -1) return undefined;

  const inline = lines[index].slice(key.length + 1).trim();

  if (/^[>|][+-]?$/.test(inline)) {
    const block: string[] = [];

    for (const line of lines.slice(index + 1)) {
      if (line && !/^\s/.test(line)) break;

      block.push(line.trim());
    }

    return block.join(" ").replace(/\s+/g, " ").trim() || undefined;
  }

  if (/^".*"$/.test(inline)) {
    return inline.slice(1, -1).replace(/\\(["\\])/g, "$1") || undefined;
  }

  if (/^'.*'$/.test(inline)) {
    return inline.slice(1, -1).replace(/''/g, "'") || undefined;
  }

  return inline || undefined;
}
