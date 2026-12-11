# Skills

Skills are folders of instructions that a coding agent reads (a `SKILL.md` and whatever it points at). `/skills` lists them, with a tab for each category they are filed under. They were once a tool; they have a page of their own because a skill is not something you run, and because there are many kinds of them.

## Layout

A skill is a folder in a category folder in its owner's `skills` folder:

```text
contributors/<owner>/skills/<category>/<skill>/SKILL.md
contributors/<owner>/skills/rules/AGENTS.md       # beside the categories, not a skill
```

| Folder                                                        | Category   | Skill                 |
| ------------------------------------------------------------- | ---------- | --------------------- |
| `contributors/synasapmob/skills/devops/operator-cli`          | `devops`   | `operator-cli`        |
| `contributors/synasapmob/skills/frontend/frontend-convention` | `frontend` | `frontend-convention` |
| `contributors/synasapmob/skills/frontend/mock-data`           | `frontend` | `mock-data`           |
| `contributors/synasapmob/skills/video/scroll-world`           | `video`    | `scroll-world`        |
| `contributors/synasapmob/skills/workflow/linear-task-scope`   | `workflow` | `linear-task-scope`   |

The owner is a GitHub login, as for tools, and `default` is the shared catalogue. The category is the name of its folder: put a skill in `contributors/<owner>/skills/security/<skill>/` and a **Security** tab appears; nothing else registers it.

- **Tabs.** Each category with at least one skill is a tab, after **All**, sorted by name. The tab is the folder name with `-` and `_` turned into spaces and the first letter capitalised, shown in capitals (`skillCategoryLabel` in `skills-paths.ts`): `front-end` reads as FRONT END and `devops` as DEVOPS. Rename the folder to rename the tab. Each tab shows how many skills match the search.
- **A skill's id is its folder name**, because an agent installs it under that name (`~/.agents/skills/<skill>`). It must be unique within an owner, in every category; `skills-service.test.ts` checks it.
- **Not a skill.** A path with no skill folder in it, such as `skills/rules/AGENTS.md`, belongs to no tab. `skillLocation` in `skills-paths.ts` decides, and the site build and the frontend share it.

## The page

`/skills` lists every contributor's skills and `/skills/<contributor>` one contributor's. Unlike Tools, where `/tools` is the shared catalogue only, `/skills` has no shared skills yet and would be empty, so All means all.

- **Toolbar.** The search box, the counts (skills and categories), the **Catalogue** menu and **Contribute** are the ones of the other catalogues (`components/catalogue-toolbar.tsx`).
- **Tabs.** `Tabs` of `components/ui/tabs.tsx`, under the toolbar. The chosen tab is `?category=<folder>`; an unknown folder falls back to All. A contributor's page has **Download all** beside the tabs.
- **Cards and sheet.** A card shows the title (the first heading of `SKILL.md`), its category and the description. It opens a sheet, `?skill=<id>`, with the whole description, `SKILL.md`, **Download zip** and how to install it. Both parameters are read only after hydration, so the prerendered page is always the All tab.
- **Description.** The `description` of the front matter of `SKILL.md`, plain, quoted or a `>` block (`markdownFrontMatter` in `catalog-markdown.ts`), and the first paragraph when there is none.

`services/skills/skills-service.ts` bundles only `contributors/*/skills/*/*/SKILL.md`, so a skill with a large reference does not grow the site; the rest of the folder is published and zipped by the build. `react-router.config.ts` prerenders `/skills` and `/skills/<owner>` for each owner other than `default` that has a skill.

## What the site publishes

`scripts/vite/catalog-endpoint.ts` publishes, for each owner:

| Address under `/catalog/`                            | What it is                                                                                                           |
| ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `contributors/<owner>/skills/<category>/<skill>/...` | Each file of a skill, byte for byte, and `skills/rules/AGENTS.md`                                                    |
| `collections/<owner>/skills/<skill>.zip`             | One skill, with its folder at the top of the zip (`<skill>/SKILL.md`), so unzipping it into `~/.agents/skills` works |
| `collections/<owner>/skills.zip`                     | Every skill and the shared rules, by repository path, which Link skills reads                                        |

The files of a skill are read as bytes, so it may hold more than text. Tests of a script (`*_test.py`), hidden files and `__pycache__` are left out.

## Installing

One skill: unzip its zip into `~/.agents/skills`. All of them: Link skills (see [tools](./tools.md#skills-and-link-skills)), which reads `skills.zip`, finds every `SKILL.md` in a category folder and installs it flat, as `~/.agents/skills/<skill>`, so the categories exist on the site and not on the machine. `link.sh` reads both depths, so the zip of one skill installs that skill alone.

## Contributing

The folder is shaped like the others so that anyone can contribute, but a community pull request cannot add a skill yet: the policy (`.github/workflows/contribution-policy.yml`) accepts Markdown only in `contributors/<login>/tools/`. That is deliberate and not an oversight. A skill is an instruction an agent follows once it is installed, so opening it to strangers is a decision about what people will run, and the policy is changed on purpose, not along the way.

The owner adds a skill by adding its folder.
