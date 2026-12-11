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
