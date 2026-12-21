import { useState } from "react";

import CatalogueCardOwner from "@/components/catalogue-card-owner";
import type { Skill } from "@/services/skills/skills-service";

import SkillsCatalogMedia from "./skills-catalog-media";

interface SkillsCatalogCardProps {
  skill: Skill;
  onSelect: (skill: Skill) => void;
}

/**
 * One skill, which opens its sheet. A skill with a video or an example session
 * has a picture on top, one ratio for all of them so the cards line up, which
 * plays when hovered, muted and looping; one with neither is its text alone.
 */
export default function SkillsCatalogCard({
  skill,
  onSelect,
}: SkillsCatalogCardProps) {
  const [hovered, setHovered] = useState(false);

  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(skill)}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        className="group flex size-full flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-card text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        {skill.video || skill.session ? (
          <SkillsCatalogMedia
            video={skill.video}
            session={skill.session}
            hovered={hovered}
          />
        ) : null}

        <div className="flex flex-1 flex-col p-4">
          <h3 className="font-bold text-sm tracking-tight transition-colors group-hover:text-indigo-600">
            {skill.title.toUpperCase()}
          </h3>

          <p className="mt-0.5 line-clamp-2 text-muted-foreground text-xs">
            {skill.summary}
          </p>

          <CatalogueCardOwner contributor={skill.contributor} />
        </div>
      </button>
    </li>
  );
}
