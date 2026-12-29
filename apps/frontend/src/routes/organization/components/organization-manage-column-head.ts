import { tv } from "tailwind-variants";

/** Holds the column heads in place while only the rows under them scroll. */
export const stickyHead = tv({
  base: "sticky top-0 z-20 bg-popover shadow-[inset_0_-1px_0_var(--color-zinc-200)]",
});

/** A column head, the same in both My organizations tables. */
export const columnHead = tv({
  base: "h-9 text-[11px] font-medium tracking-wide text-zinc-500 uppercase",
  variants: {
    numeric: { true: "text-right" },
    // Left out on a phone, where the first column carries it instead.
    wide: { true: "hidden sm:table-cell" },
  },
});
