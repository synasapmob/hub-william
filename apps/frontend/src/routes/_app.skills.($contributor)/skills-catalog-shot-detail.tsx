import { useState } from "react";
import { Check, Link2 } from "lucide-react";

import CatalogueSection from "@/components/catalogue-section";
import CopyCommand from "@/components/copy-command";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import type { Skill } from "@/services/skills/skills-service";
import { copyText } from "@/utils/utils.clipboard";
import useSiteOrigin from "@/hooks/use-site-origin";

import SkillsCatalogInstall from "./skills-catalog-install";
import type { Shot } from "./skills-catalog-shots";

interface SkillsCatalogShotDetailProps {
  shot: Shot | null;
  /** The skill the shot belongs to, which is what gets installed. */
  skill: Skill;
  onOpenChange: (open: boolean) => void;
}

/** One sheet for a shot, in the frame of a skill's: its clip, what it is for, how to install its skill and how to ask an agent to use it. */
export default function SkillsCatalogShotDetail({
  shot,
  skill,
  onOpenChange,
}: SkillsCatalogShotDetailProps) {
  const [shown, setShown] = useState(shot);
  const [linkCopied, setLinkCopied] = useState(false);
  const siteOrigin = useSiteOrigin();

  if (shot && shot !== shown) {
    setShown(shot);
    setLinkCopied(false);
  }

  if (!shown) {
    return <Sheet open={false} onOpenChange={onOpenChange} />;
  }

  // The file of the recipe of the shot, as the site publishes it byte for byte.
  const recipe = `${siteOrigin}/skills/@${skill.contributor}/${skill.category}/${skill.id}/references/shots/${shown.category}/${shown.name}.md`;

  return (
    <Sheet open={shot !== null} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="flex w-full flex-col gap-0 p-0 data-[side=right]:md:max-w-160"
      >
        <SheetHeader className="border-b border-zinc-100 bg-zinc-50/50 px-6 py-5 pr-14">
          <SheetTitle className="font-mono text-xl font-bold tracking-tight">
            {shown.name}
          </SheetTitle>

          <SheetDescription className="mt-1 font-mono text-xs">
            {shown.category}
            {` · @${skill.contributor}`}
          </SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          <div className="aspect-video overflow-hidden rounded-xl border border-slate-200/80 bg-black">
            <video
              key={shown.video}
              src={shown.video}
              controls
              autoPlay
              muted
              loop
              playsInline
              className="size-full"
            />
          </div>

          <CatalogueSection label="Introduction">
            <p className="text-zinc-600 text-sm/relaxed">{shown.summary}</p>

            <p className="text-zinc-600 text-sm/relaxed">{shown.use}</p>

            <p className="font-mono text-[11px] text-muted-foreground">
              {shown.duration} · {shown.energy}
            </p>
          </CatalogueSection>

          <SkillsCatalogInstall skill={skill} />

          <CatalogueSection
            label="How to use"
            action={
              <button
                type="button"
                onClick={async () =>
                  setLinkCopied(
                    await copyText(
                      `${siteOrigin}/skills/${skill.contributor}?reference=${shown.name}`,
                    ),
                  )
                }
                className="flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-card px-3 py-2 font-mono text-[11px] font-medium text-zinc-700 transition-colors hover:border-indigo-300 hover:text-indigo-600 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
              >
                {linkCopied ? (
                  <Check
                    aria-hidden="true"
                    className="size-3.5 text-emerald-600"
                  />
                ) : (
                  <Link2 aria-hidden="true" className="size-3.5" />
                )}
                {linkCopied ? "Link copied" : "Copy page link"}
              </button>
            }
          >
            <p className="text-zinc-600 text-sm/relaxed">
              With the skill installed, just tell your agent the name of the
              shot:
            </p>

            <CopyCommand
              prompt=">"
              command={`Use the ${skill.id} skill and build the video of my product on the shot ${shown.name}.`}
            />

            <p className="text-zinc-600 text-sm/relaxed">
              Without the skill, give your agent the link to the recipe on the
              website:
            </p>

            <CopyCommand
              prompt=">"
              command={`Read ${recipe} and build the video of my product on that shot.`}
            />
          </CatalogueSection>
        </div>
      </SheetContent>
    </Sheet>
  );
}
