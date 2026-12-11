import { Sparkles } from "lucide-react";

import Center from "@/components/ui/center";
import Flex from "@/components/ui/flex";
import type { Skill } from "@/services/skills/skills-service";

interface SkillsCatalogCardProps {
  skill: Skill;
  onSelect: (skill: Skill) => void;
}

/** One skill, which opens its sheet. */
export default function SkillsCatalogCard({
  skill,
  onSelect,
}: SkillsCatalogCardProps) {
  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(skill)}
        className="group flex size-full flex-col rounded-2xl border border-slate-200/90 bg-card p-4 text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        <Flex className="items-start justify-between">
          <Center className="size-10 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 shadow-xs">
            <Sparkles aria-hidden="true" className="size-5" />
          </Center>

          <p className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] font-semibold text-slate-600">
            {skill.categoryLabel}
          </p>
        </Flex>

        <h3 className="mt-4 font-bold text-sm tracking-tight transition-colors group-hover:text-indigo-600">
          {skill.title.toUpperCase()}
        </h3>

        <p className="mt-0.5 line-clamp-4 text-muted-foreground text-xs">
          {skill.summary}
        </p>

        {skill.contributor ? (
          <p className="mt-auto pt-3 font-mono text-[11px] text-slate-500">
            @{skill.contributor}
          </p>
        ) : null}
      </button>
    </li>
  );
}
