import { useState } from "react";
import { Download } from "lucide-react";
import { Link } from "react-router";

import CatalogueFiles from "@/components/catalogue-files";
import CatalogueSection from "@/components/catalogue-section";
import CopyCommand from "@/components/copy-command";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { catalogService } from "@/services/catalog/catalog-service";
import { skillsService, type Skill } from "@/services/skills/skills-service";
import useSiteOrigin from "@/utils/utils.site-origin";

import SkillsCatalogSession from "./skills-catalog-session";

/** Whose tool Link skills is, which the page of it is under. It installs the skills of every contributor. */
const LINK_SKILLS_OWNER = "synasapmob";

interface SkillsCatalogDetailProps {
  skill: Skill | null;
  onOpenChange: (open: boolean) => void;
}

/** One sheet for a skill: what it is for, its SKILL.md, and how to install it. */
export default function SkillsCatalogDetail({
  skill,
  onOpenChange,
}: SkillsCatalogDetailProps) {
  const [shown, setShown] = useState(skill);
  const siteOrigin = useSiteOrigin();

  if (skill && skill !== shown) setShown(skill);

  if (!shown) {
    return <Sheet open={false} onOpenChange={onOpenChange} />;
  }

  const archive = skillsService.archive(shown);

  return (
    <Sheet open={skill !== null} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="flex w-full flex-col gap-0 p-0 data-[side=right]:md:max-w-160"
      >
        <SheetHeader className="border-b border-zinc-100 bg-zinc-50/50 px-6 py-5 pr-14">
          <SheetTitle className="text-xl font-bold tracking-tight">
            {shown.title}
          </SheetTitle>

          <SheetDescription className="mt-1 font-mono text-xs">
            {shown.categoryLabel}
            {` · @${shown.contributor}`}
          </SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {shown.video ? (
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
          ) : null}

          {shown.session ? (
            <SkillsCatalogSession key={shown.id} steps={shown.session} />
          ) : null}

          <CatalogueSection label="Introduction">
            <p className="text-zinc-600 text-sm/relaxed">{shown.summary}</p>
          </CatalogueSection>

          <CatalogueSection
            label="Skill file"
            action={
              <a
                href={archive.url}
                download={archive.name}
                className="flex shrink-0 items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 font-mono text-[11px] font-medium text-white transition-colors hover:bg-zinc-800 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
              >
                <Download aria-hidden="true" className="size-3.5" />
                Download zip
              </a>
            }
          >
            <CatalogueFiles files={[shown.file]} />
          </CatalogueSection>

          <CatalogueSection label="How to install">
            <p className="text-zinc-600 text-sm/relaxed">
              <Link
                to={`/tools/${LINK_SKILLS_OWNER}?node=${LINK_SKILLS_OWNER}/link-skills`}
                className="text-blue-500 underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
              >
                Link skills
              </Link>{" "}
              installs it into <code>~/.agents/skills</code> as{" "}
              <code>{shown.id}</code>, and links the agents that do not read
              that folder:
            </p>

            <CopyCommand
              command={`curl -fsSL ${catalogService.linkSkillsScriptUrl("link.sh", siteOrigin)} | bash -s -- @${shown.contributor}/${shown.id}`}
            />

            <p className="text-zinc-600 text-sm/relaxed">
              Or by hand: the zip holds the whole skill folder, so unzipping it
              into <code>~/.agents/skills</code> is enough.
            </p>

            <CopyCommand
              command={`unzip ~/Downloads/${archive.name} -d ~/.agents/skills`}
            />
          </CatalogueSection>
        </div>
      </SheetContent>
    </Sheet>
  );
}
