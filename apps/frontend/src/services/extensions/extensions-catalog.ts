/** One extension: a small app of its own that lives beside the tools. */
export interface Extension {
  id: string;
  title: string;
  /** What it does, in a sentence or two. */
  summary: string;
  /** Where its page is. */
  href: string;
}

/**
 * Every extension, in the order the Extensions page lists them. A new extension
 * is a line here and a route of its own under `/extensions`.
 */
export const EXTENSIONS: readonly Extension[] = [
  {
    href: "/extensions/jobs",
    id: "jobs",
    summary:
      "IT jobs collected every hour from job boards and company career pages, with filters for source, role, location and salary.",
    title: "Jobs",
  },
  {
    href: "/extensions/auto-gplx",
    id: "auto-gplx",
    summary:
      "An app for macOS and Windows that clicks spots you save, and clicks the answers you choose by their number, on a schedule you set. One command installs it.",
    title: "Auto GPLX",
  },
];
