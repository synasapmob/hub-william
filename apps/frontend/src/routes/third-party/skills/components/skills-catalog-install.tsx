import { Link } from "react-router";

import CatalogueSection from "@/components/catalogue-section";
import CopyCommand from "@/components/copy-command";
import { catalogService } from "@/services/catalog/catalog-service";
import { skillsService, type Skill } from "@/services/skills/skills-service";
import useSiteOrigin from "@/hooks/use-site-origin";

/** Whose tool Link skills is, which the page of it is under. It installs the skills of every contributor. */
const LINK_SKILLS_OWNER = "synasapmob";

interface SkillsCatalogInstallProps {
  skill: Skill;
}

/** How to install a skill, in the sheet of the skill and in the sheet of each shot of it. */
export default function SkillsCatalogInstall({
  skill,
}: SkillsCatalogInstallProps) {
  const siteOrigin = useSiteOrigin();
  const archive = skillsService.archive(skill);

  return (
    <CatalogueSection label="How to install">
      <p className="text-zinc-600 text-sm/relaxed">
        <Link
          to={`/tools/${LINK_SKILLS_OWNER}?node=${LINK_SKILLS_OWNER}/link-skills`}
          className="text-blue-500 underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
        >
          Link skills
        </Link>{" "}
        installs it into <code>~/.agents/skills</code> as{" "}
        <code>{skill.id}</code>, and links the agents that do not read that
        folder:
      </p>

      <CopyCommand
        command={`curl -fsSL ${catalogService.linkSkillsScriptUrl("link.sh", siteOrigin)} | bash -s -- @${skill.contributor}/${skill.id}`}
      />

      <p className="text-zinc-600 text-sm/relaxed">
        Or by hand: the zip holds the whole skill folder, so unzipping it into{" "}
        <code>~/.agents/skills</code> is enough.
      </p>

      <CopyCommand
        command={`unzip ~/Downloads/${archive.name} -d ~/.agents/skills`}
      />
    </CatalogueSection>
  );
}
