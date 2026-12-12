import { useRef, useState } from "react";
import { Play } from "lucide-react";

import CatalogueCardOwner from "@/components/catalogue-card-owner";
import Center from "@/components/ui/center";
import type { Skill } from "@/services/skills/skills-service";

import SkillsCatalogSession from "./skills-catalog-session";

interface SkillsCatalogCardProps {
  skill: Skill;
  onSelect: (skill: Skill) => void;
}

/**
 * One skill, which opens its sheet. A skill with a video or an example session
 * has a picture on top, one ratio for all of them so the cards line up, which
 * plays while the card is hovered; one with neither is its text alone.
 */
export default function SkillsCatalogCard({
  skill,
  onSelect,
}: SkillsCatalogCardProps) {
  const clip = useRef<HTMLVideoElement>(null);
  const [hovered, setHovered] = useState(false);

  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(skill)}
        onMouseEnter={() => {
          setHovered(true);
          clip.current?.play().catch(() => {});
        }}
        onMouseLeave={() => {
          setHovered(false);

          if (!clip.current) return;

          clip.current.pause();
          clip.current.currentTime = 0;
        }}
        className="group flex size-full flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-card text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        {skill.video || skill.session ? (
          <div className="relative aspect-21/9 w-full overflow-hidden bg-zinc-950">
            {skill.video ? (
              // The first frame stands for a poster until the video plays.
              <video
                ref={clip}
                src={`${skill.video}#t=0.1`}
                preload="metadata"
                muted
                loop
                playsInline
                className="size-full object-cover transition-transform duration-500 group-hover:scale-105"
              />
            ) : null}

            {!skill.video && skill.session ? (
              <>
                <SkillsCatalogSession
                  key={hovered ? "playing" : "still"}
                  variant="card"
                  autoplay={hovered}
                  steps={skill.session}
                />

                {hovered ? null : (
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-x-0 bottom-0 h-10 bg-linear-to-t from-zinc-950 to-transparent"
                  />
                )}
              </>
            ) : null}

            <Center className="absolute bottom-2.5 left-2.5 size-8 rounded-full bg-black/60 text-white backdrop-blur transition-opacity group-hover:opacity-0">
              <Play aria-hidden="true" className="size-3.5 fill-current" />
            </Center>
          </div>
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
