import { useState, useSyncExternalStore } from "react";
import { Download } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router";

import CatalogueToolbar from "@/components/catalogue-toolbar";
import { entryKey, readableSearch } from "@/services/catalog/catalog-owners";
import { skillsService, type Skill } from "@/services/skills/skills-service";

import SkillsCatalogCard from "./skills-catalog-card";
import SkillsCatalogCategories from "./skills-catalog-categories";
import SkillsCatalogDetail from "./skills-catalog-detail";
import SkillsCatalogMore from "./skills-catalog-more";
import SkillsCatalogShotDetail from "./skills-catalog-shot-detail";
import SkillsCatalogShotCard, {
  findShot,
  matchesShot,
  SHOT_CATEGORIES,
  SHOTS,
  type Shot,
} from "./skills-catalog-shots";

function subscribeToNothing() {
  return () => {};
}

const CATEGORY_PARAM = "category";
const SKILL_PARAM = "skill";
const REFERENCE_PARAM = "reference";
/** How many cards a page of the list shows, and how many more it shows each time the end of it is near. */
const PAGE_SIZE = 10;
/**
 * Whose skill is a library of shots, which the pages show in place of the skill:
 * the owner of video-shotcraft, which holds 124 of them. Each shot is a card like
 * a skill's, in the same grid, on their page and on the page of everyone. How to
 * install the skill is in the sheet of each shot. A mock for now.
 */
const SHOTS_OWNER = "vincentwei1021";
/** The choice that shows every category. A category is a folder name, which cannot be this. */
const ALL_CATEGORIES = "*";

interface SkillsCatalogProps {
  contributor?: string | null;
}

/**
 * The skills of every contributor, or of one, with a popover to choose among the
 * category folders they are filed under. The category and the open skill are in
 * the address, so a link opens the page as it was.
 */
export default function SkillsCatalog({
  contributor = null,
}: SkillsCatalogProps) {
  const [searchQuery, setSearchQuery] = useState("");
  // How many cards are shown, for the category and the search it was counted for.
  const [reveal, setReveal] = useState({ filter: "", count: PAGE_SIZE });
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const hydrated = useSyncExternalStore(
    subscribeToNothing,
    () => true,
    () => false,
  );

  const skills = skillsService.skills(contributor);
  const matching = skills.filter((skill) =>
    skillsService.matchesQuery(skill, searchQuery),
  );
  const shotsSkill = skillsService.skills(SHOTS_OWNER)[0] ?? null;
  const showsShots = contributor === SHOTS_OWNER;
  const listsShots =
    shotsSkill !== null && (showsShots || contributor === null);
  const matchingShots = listsShots
    ? SHOTS.filter((shot) => matchesShot(shot, searchQuery))
    : [];
  // The skills that are cards: not the one that is a library, which its shots stand for.
  const cardSkills = showsShots
    ? []
    : matching.filter((skill) => skill.contributor !== SHOTS_OWNER);
  // One for each folder the skills are filed under, or for each category of the shots on their owner's page.
  const tabs = showsShots
    ? SHOT_CATEGORIES.map(({ id, label }) => ({
        id,
        label,
        count: matchingShots.filter((shot) => shot.category === id).length,
      }))
    : skillsService.categories(skills).map(({ id, label }) => ({
        id,
        label,
        count:
          cardSkills.filter((skill) => skill.category === id).length +
          (id === shotsSkill?.category ? matchingShots.length : 0),
      }));
  const requestedCategory = hydrated ? searchParams.get(CATEGORY_PARAM) : null;
  const category = tabs.some(({ id }) => id === requestedCategory)
    ? requestedCategory
    : null;
  // With one skill there is nothing to choose, and so no All beside its category.
  const options = [
    ...(skills.length > 1 || showsShots
      ? [
          {
            id: ALL_CATEGORIES,
            label: "All",
            count: cardSkills.length + matchingShots.length,
          },
        ]
      : []),
    ...tabs,
  ];
  const visibleSkills = category
    ? cardSkills.filter((skill) => skill.category === category)
    : cardSkills;
  // A shot is filed under the category of its skill, except on the page of its owner, where it has its own.
  const visibleShots = matchingShots.filter(
    (shot) =>
      !category ||
      (showsShots ? shot.category : shotsSkill?.category) === category,
  );
  // A new category or a new search starts from the first cards again.
  const filter = `${category}|${searchQuery}`;
  const revealed = reveal.filter === filter ? reveal.count : PAGE_SIZE;
  const shownSkills = visibleSkills.slice(0, revealed);
  const shownShots = visibleShots.slice(
    0,
    Math.max(revealed - visibleSkills.length, 0),
  );
  const selectedSkill = skillsService.findSkill(
    hydrated ? searchParams.get(SKILL_PARAM) : null,
    contributor,
  );
  const selectedShot = findShot(
    hydrated && listsShots ? searchParams.get(REFERENCE_PARAM) : null,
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

    // Opening a sheet or choosing a category does not move the reader: without
    // this the router scrolls the page back to the top, which a long list shows.
    navigate({ search: readableSearch(next) }, { preventScrollReset: true });
  }

  function selectSkill(skill: Skill | null) {
    updateParams({
      [SKILL_PARAM]: skill ? entryKey(skill.contributor, skill.id) : null,
    });
  }

  function selectShot(shot: Shot | null) {
    updateParams({ [REFERENCE_PARAM]: shot ? shot.name : null });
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
            ? `Search @${contributor}'s ${showsShots ? "shots" : "skills"}...`
            : "Search skills..."
        }
        counts={[
          ...(showsShots ? [] : [{ value: skills.length, label: "skills" }]),
          ...(listsShots ? [{ value: SHOTS.length, label: "shots" }] : []),
          { value: tabs.length, label: "categories" },
        ]}
        searchQuery={searchQuery}
        onSearchQueryChange={setSearchQuery}
      />

      {options.length > 1 || bundle ? (
        <div className="flex items-center gap-3 border-b border-slate-200/80 bg-card/95 px-5 py-2.5 sm:px-6">
          {options.length > 1 ? (
            <SkillsCatalogCategories
              categories={options}
              value={category ?? ALL_CATEGORIES}
              onChange={(id) =>
                updateParams({
                  [CATEGORY_PARAM]: id === ALL_CATEGORIES ? null : id,
                })
              }
            />
          ) : null}

          {bundle ? (
            <a
              href={bundle.url}
              download={bundle.name}
              className="ml-auto flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-card px-3 py-1.5 font-mono text-[11px] font-medium text-zinc-700 transition-colors hover:border-indigo-300 hover:text-indigo-600 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
            >
              <Download aria-hidden="true" className="size-3.5" />
              Download all
            </a>
          ) : null}
        </div>
      ) : null}

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6 sm:px-6 sm:py-8">
        {visibleSkills.length > 0 || visibleShots.length > 0 ? (
          <>
            <ul className="grid grid-cols-1 items-start gap-5 md:grid-cols-2 xl:grid-cols-3">
              {shownSkills.map((skill) => (
                <SkillsCatalogCard
                  key={`${skill.contributor}/${skill.id}`}
                  skill={skill}
                  onSelect={selectSkill}
                />
              ))}

              {shotsSkill
                ? shownShots.map((shot) => (
                    <SkillsCatalogShotCard
                      key={shot.name}
                      shot={shot}
                      contributor={shotsSkill.contributor}
                      onSelect={selectShot}
                    />
                  ))
                : null}
            </ul>

            {revealed < visibleSkills.length + visibleShots.length ? (
              <SkillsCatalogMore
                key={revealed}
                onNear={() =>
                  setReveal({ filter, count: revealed + PAGE_SIZE })
                }
              />
            ) : null}
          </>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-card/80 px-6 py-16 text-center">
            <p className="text-sm font-medium text-zinc-800">
              {searchQuery
                ? `No ${showsShots ? "shot" : "skill"} matches “${searchQuery}”.`
                : `No ${showsShots ? "shots" : "skills"} here yet.`}
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              Search checks skill names, categories and what they do.
            </p>
          </div>
        )}
      </div>

      <SkillsCatalogDetail
        skill={selectedSkill}
        onOpenChange={(open) => {
          if (!open) selectSkill(null);
        }}
      />

      {shotsSkill ? (
        <SkillsCatalogShotDetail
          shot={selectedShot}
          skill={shotsSkill}
          onOpenChange={(open) => {
            if (!open) selectShot(null);
          }}
        />
      ) : null}
    </section>
  );
}
