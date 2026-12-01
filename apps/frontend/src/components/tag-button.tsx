import type { PropsWithChildren } from "react";
import { tv } from "tailwind-variants";

const tag = tv({
  base: "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[11px] transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden disabled:cursor-not-allowed disabled:opacity-60",
  variants: {
    selected: {
      true: "border-zinc-900 bg-zinc-900 text-white",
      false:
        "border-zinc-300 bg-white text-zinc-700 enabled:hover:border-zinc-500",
    },
  },
});

interface TagButtonProps extends PropsWithChildren {
  selected: boolean;
  onClick: () => void;
  disabled?: boolean;
  title?: string;
}

/** A tag that switches on and off. A tag that is on is `aria-pressed`. */
export default function TagButton({
  children,
  selected,
  onClick,
  disabled,
  title,
}: TagButtonProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      disabled={disabled}
      title={title}
      onClick={onClick}
      className={tag({ selected })}
    >
      {children}
    </button>
  );
}
