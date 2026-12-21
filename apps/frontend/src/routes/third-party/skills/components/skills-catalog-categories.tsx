import { useState } from "react";
import { Check, ChevronDown, Tag } from "lucide-react";
import { tv } from "tailwind-variants";

import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

const option = tv({
  base: "flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left text-sm transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden",
  variants: {
    current: {
      true: "bg-slate-100 font-medium text-foreground",
      false: "text-muted-foreground hover:bg-slate-50 hover:text-foreground",
    },
  },
});

export interface SkillsCatalogCategory {
  id: string;
  label: string;
  count: number;
}

interface SkillsCatalogCategoriesProps {
  /** What can be chosen, in order. The one to show everything is the caller's to include. */
  categories: readonly SkillsCatalogCategory[];
  /** The id of the one chosen. */
  value: string;
  onChange: (id: string) => void;
}

/**
 * Which category of the page is shown, in a popover and not a row of tabs: a
 * contributor can have a dozen of them, and a row that long is the loudest thing
 * in the header. The Catalogue menu of the toolbar is the same popover.
 */
export default function SkillsCatalogCategories({
  categories,
  value,
  onChange,
}: SkillsCatalogCategoriesProps) {
  const [open, setOpen] = useState(false);

  const current = categories.find(({ id }) => id === value);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="flex items-center gap-1.5 rounded-xl border border-slate-200/80 bg-slate-100 px-3 py-1.5 font-mono text-xs font-medium text-slate-700 transition-colors hover:bg-slate-200 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
        >
          <Tag aria-hidden="true" className="size-3.5" />
          Category
          <span className="text-muted-foreground">{current?.label}</span>
          <ChevronDown aria-hidden="true" className="size-3.5" />
        </button>
      </PopoverTrigger>

      <PopoverContent align="start" className="w-72 p-0">
        <div className="max-h-80 overflow-y-auto p-2">
          {categories.map(({ id, label, count }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                onChange(id);
                setOpen(false);
              }}
              className={option({ current: id === value })}
            >
              <span className="flex-1 truncate">{label}</span>

              <span className="font-mono text-[11px] text-muted-foreground">
                {count}
              </span>

              {id === value ? (
                <Check
                  aria-hidden="true"
                  className="size-3.5 text-indigo-600"
                />
              ) : (
                <span aria-hidden="true" className="size-3.5" />
              )}
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
