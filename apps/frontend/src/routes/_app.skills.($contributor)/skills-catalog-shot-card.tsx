import { useState } from "react";

import CatalogueCardOwner from "@/components/catalogue-card-owner";
import type { Shot } from "@/services/skills/skills-shots-service";

import SkillsCatalogMedia from "./skills-catalog-media";

interface SkillsCatalogShotCardProps {
  shot: Shot;
  onSelect: (shot: Shot) => void;
}

/**
 * One shot, as a card of the same make as the card of a skill, in the same grid.
 * Its clip plays when hovered, muted and looping.
 */
export default function SkillsCatalogShotCard({
  shot,
  onSelect,
}: SkillsCatalogShotCardProps) {
  const [hovered, setHovered] = useState(false);

  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(shot)}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        className="group flex size-full flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-card text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        <SkillsCatalogMedia video={shot.video} hovered={hovered} />

        <div className="flex flex-1 flex-col p-4">
          <h3 className="font-bold text-sm tracking-tight transition-colors group-hover:text-indigo-600">
            {shot.name.toUpperCase()}
          </h3>

          <p className="mt-0.5 line-clamp-2 text-muted-foreground text-xs">
            {shot.summary}
          </p>

          <CatalogueCardOwner contributor={shot.skill.contributor} />
        </div>
      </button>
    </li>
  );
}
