import { useState, useSyncExternalStore } from "react";
import { Download } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router";
import { tv } from "tailwind-variants";

import CatalogueToolbar from "@/components/catalogue-toolbar";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { entryKey, readableSearch } from "@/services/catalog/catalog-owners";
import { skillsService, type Skill } from "@/services/skills/skills-service";

import SkillsCatalogCard from "./skills-catalog-card";
import SkillsCatalogDetail from "./skills-catalog-detail";

function subscribeToNothing() {
  return () => {};
}

const CATEGORY_PARAM = "category";
const SKILL_PARAM = "skill";
/** The tab that shows every category. A category is a folder name, which cannot be this. */
const ALL_CATEGORIES = "*";

const tabTrigger = tv({
  base: "flex-none px-3 font-mono text-xs tracking-wider uppercase",
});

interface TabCountProps {
  value: number;
}

function TabCount({ value }: TabCountProps) {
  return <span className="text-[10px] text-slate-400">{value}</span>;
}

interface SkillsCatalogProps {
  contributor?: string | null;
}

/**
 * The skills of every contributor, or of one, with a tab for each category
 * folder they are filed under. The tab and the open skill are in the address, so
 * a link opens the page as it was.
 */
export default function SkillsCatalog({
  contributor = null,
}: SkillsCatalogProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const hydrated = useSyncExternalStore(
    subscribeToNothing,
    () => true,
    () => false,
  );

  const skills = skillsService.skills(contributor);
  const categories = skillsService.categories(skills);
  const matching = skills.filter((skill) =>
    skillsService.matchesQuery(skill, searchQuery),
  );
  const requestedCategory = hydrated ? searchParams.get(CATEGORY_PARAM) : null;
  const category = categories.some(({ id }) => id === requestedCategory)
    ? requestedCategory
    : null;
  const tab = category ?? ALL_CATEGORIES;
  const visibleSkills = category
    ? matching.filter((skill) => skill.category === category)
    : matching;
  const selectedSkill = skillsService.findSkill(
    hydrated ? searchParams.get(SKILL_PARAM) : null,
    contributor,
  );
  const bundle =
    contributor && skills.length > 0 ? skillsService.bundle(contributor) : null;

  function updateParams(changes: Record<string, string | null>) {
    const next = new URLSearchParams(searchParams);

    for (const [name, value] of Object.entries(changes)) {
      if (value) {
        next.set(name, value);
      } else {
        next.delete(name);
      }
    }

    navigate({ search: readableSearch(next) });
  }

  function selectSkill(skill: Skill | null) {
    updateParams({
      [SKILL_PARAM]: skill ? entryKey(skill.contributor, skill.id) : null,
    });
  }

  return (
    <section
      aria-labelledby="skills-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <h2 id="skills-title" className="sr-only">
        Skills
      </h2>

      <CatalogueToolbar
        base="/skills"
        contributor={contributor}
        contributors={skillsService.contributors().map((name) => ({
          name,
          count: skillsService.skills(name).length,
        }))}
        placeholder={
          contributor
            ? `Search @${contributor}'s skills...`
            : "Search skills..."
        }
        counts={[
          { value: skills.length, label: "skills" },
          { value: categories.length, label: "categories" },
        ]}
        searchQuery={searchQuery}
        onSearchQueryChange={setSearchQuery}
      />

      <Tabs
        value={tab}
        onValueChange={(value) =>
          updateParams({
            [CATEGORY_PARAM]: value === ALL_CATEGORIES ? null : value,
          })
        }
        className="min-h-0 flex-1 gap-0"
      >
        <div className="flex items-center justify-between gap-3 border-b border-slate-200/80 bg-card/95 px-5 sm:px-6">
          <div className="min-w-0 overflow-x-auto py-2">
            <TabsList variant="line" aria-label="Skill categories">
              <TabsTrigger value={ALL_CATEGORIES} className={tabTrigger()}>
                All
                <TabCount value={matching.length} />
              </TabsTrigger>

              {categories.map(({ id, label }) => (
                <TabsTrigger key={id} value={id} className={tabTrigger()}>
                  {label}
                  <TabCount
                    value={
                      matching.filter((skill) => skill.category === id).length
                    }
                  />
                </TabsTrigger>
              ))}
            </TabsList>
          </div>

          {bundle ? (
            <a
              href={bundle.url}
              download={bundle.name}
              className="flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-card px-3 py-1.5 font-mono text-[11px] font-medium text-zinc-700 transition-colors hover:border-indigo-300 hover:text-indigo-600 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
            >
              <Download aria-hidden="true" className="size-3.5" />
              Download all
            </a>
          ) : null}
        </div>

        <TabsContent
          value={tab}
          className="min-h-0 overflow-y-auto px-5 py-6 sm:px-6 sm:py-8"
        >
          {visibleSkills.length > 0 ? (
            <ul className="grid grid-cols-1 items-start gap-5 md:grid-cols-2 xl:grid-cols-3">
              {visibleSkills.map((skill) => (
                <SkillsCatalogCard
                  key={`${skill.contributor}/${skill.id}`}
                  skill={skill}
                  onSelect={selectSkill}
                />
              ))}
            </ul>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-card/80 px-6 py-16 text-center">
              <p className="text-sm font-medium text-zinc-800">
                {searchQuery
                  ? `No skill matches “${searchQuery}”.`
                  : "No skills here yet."}
              </p>

              <p className="mt-1 text-xs text-muted-foreground">
                Search checks skill names, categories and what they do.
              </p>
            </div>
          )}
        </TabsContent>
      </Tabs>

      <SkillsCatalogDetail
        skill={selectedSkill}
        onOpenChange={(open) => {
          if (!open) selectSkill(null);
        }}
      />
    </section>
  );
}
