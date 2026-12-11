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
import { skillsService, type Skill } from "@/services/skills/skills-service";

/** The one contributor whose skills Link skills installs: its script reads their zip. */
const LINK_SKILLS_CONTRIBUTOR = "synasapmob";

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
            {shown.contributor ? ` · @${shown.contributor}` : null}
          </SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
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
              The zip holds the whole skill folder. Unzip it into{" "}
              <code>~/.agents/skills</code> so an agent finds{" "}
              <code>{shown.id}/SKILL.md</code> there.
            </p>

            <CopyCommand
              command={`unzip ~/Downloads/${archive.name} -d ~/.agents/skills`}
            />

            {shown.contributor === LINK_SKILLS_CONTRIBUTOR ? (
              <p className="text-zinc-600 text-sm/relaxed">
                Prefer one command for every skill?{" "}
                <Link
                  to={`/tools/${LINK_SKILLS_CONTRIBUTOR}?node=link-skills`}
                  className="text-blue-500 underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
                >
                  Link skills
                </Link>{" "}
                installs them all.
              </p>
            ) : null}
          </CatalogueSection>
        </div>
      </SheetContent>
    </Sheet>
  );
}
