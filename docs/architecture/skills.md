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
| `contributors/synasapmob/skills/devops/cli-conventions`          | `devops`   | `cli-conventions`        |
| `contributors/synasapmob/skills/frontend/frontend-convention` | `frontend` | `frontend-convention` |
| `contributors/synasapmob/skills/frontend/mock-data`           | `frontend` | `mock-data`           |
| `contributors/synasapmob/skills/workflow/linear-task-scope`   | `workflow` | `linear-task-scope`   |
| `contributors/oso95/skills/video/scroll-world`                | `video`    | `scroll-world`        |

The owner is a GitHub login, as for tools, and `default` is the owner of what Hub William itself ships, a contributor like the others (it has no skill yet). `scroll-world` is the skill of `oso95`, who wrote it (its `LICENSE` is in its folder), so it is theirs here too, and the Video tab is on their page. The category is the name of its folder: put a skill in `contributors/<owner>/skills/security/<skill>/` and a **Security** tab appears; nothing else registers it.

- **Tabs.** Each category with at least one skill is a tab, after **All**, sorted by name. The tab is the folder name with `-` and `_` turned into spaces and the first letter capitalised, shown in capitals (`skillCategoryLabel` in `skills-paths.ts`): `front-end` reads as FRONT END and `devops` as DEVOPS. Rename the folder to rename the tab. Each tab shows how many skills match the search.
- **A skill's id is its folder name**, because an agent installs it under that name (`~/.agents/skills/<skill>`). It must be unique within an owner, in every category; `skills-service.test.ts` checks it.
- **Not a skill.** A path with no skill folder in it, such as `skills/rules/AGENTS.md`, belongs to no tab. `skillLocation` in `skills-paths.ts` decides, and the site build and the frontend share it.

## The page

`/skills` lists every contributor's skills and `/skills/<contributor>` one contributor's. On every catalogue page (Tools, Extensions and Skills) the same menu lists **All Contributors** and then each owner, `default` first with the logo of Hub William as its avatar; **All Contributors** is everyone's, `default` included.

- **Toolbar.** The search box, the counts (skills and categories), the **Catalogue** menu and **Contribute** are the ones of the other catalogues (`components/catalogue-toolbar.tsx`).
- **Tabs.** `Tabs` of `components/ui/tabs.tsx`, under the toolbar. The chosen tab is `?category=<folder>`; an unknown folder falls back to All. A contributor's page has **Download all** beside the tabs.
- **Cards and sheet.** A card shows the title (the first heading of `SKILL.md`), the description in two lines and who contributed it (`@<login>`, or `@default`). A skill that has a video or an example session (see below) has a picture above that, one ratio for all of them (`aspect-21/9` in `skills-catalog-card.tsx`) so the cards line up; a skill with neither is the text alone, with no placeholder. A card opens a sheet, `?skill=<id>`, with the video or the example session first, then the whole description, `SKILL.md`, **Download zip** and how to install it. Both parameters are read only after hydration, so the prerendered page is always the All tab.
- **Description.** The `description` of the front matter of `SKILL.md`, plain, quoted or a `>` block (`markdownFrontMatter` in `catalog-markdown.ts`), and the first paragraph when there is none.

`services/skills/skills-service.ts` bundles only `contributors/*/skills/*/*/SKILL.md` and `…/preview/preview.json`, so a skill with a large reference does not grow the site; the rest of the folder is published and zipped by the build. `react-router.config.ts` prerenders `/skills` and `/skills/<owner>` for each owner other than `default` that has a skill.

## The preview of a skill

What a skill shows beside its text is `preview/preview.json` in its folder. The file is optional, and so is each of its two fields:

```json
{
  "video": "https://github.com/user-attachments/assets/<id>",
  "session": [
    { "kind": "prompt", "text": "Add a users list to the dashboard." },
    { "kind": "skill", "name": "mock-data" },
    { "kind": "message", "text": "I'll keep the mock data in the component." },
    {
      "kind": "tool",
      "name": "Write",
      "target": "src/user-list.tsx",
      "result": "Wrote 24 lines to src/user-list.tsx",
      "code": ["const USERS = [", "  // …"],
      "more": "… +16 lines"
    }
  ]
}
```

- **`video`** is an `https` address. The repository keeps no binary (the same rule as for the Auto GPLX build), so the video is hosted elsewhere: `scroll-world` uses the demo in the README of its repository. A card shows the frame at 0.1 s (`#t=0.1`, with `preload="metadata"`) as its picture, plays it, muted and looping, while the card is hovered, and puts it back when the pointer leaves. The sheet has a player with controls.
- **`session`** is an example session in the look of Claude Code: the prompt is typed, the skill is loaded, and the work is done the way the skill says to (`routes/_app.skills.($contributor)/skills-catalog-session.tsx`). It is a script that is replayed, and it runs nothing. On a card it is a still until the card is hovered, then it plays; in the sheet it plays while the sheet is open. Either way it loops, holding the last frame for 2.5 s, so there is nothing to restart, and it is a picture: it has no scrollbar, the reader cannot scroll or select it, and the script scrolls it as a terminal does. With reduced motion the whole session is shown at once. A screen reader gets the same session as text in the sheet.
- **Both:** the card shows the video, and the sheet shows the video and then the session.
- **Neither:** the card is text only.

`parseSkillPreview` in `skills-preview.ts` checks the file with zod when the page is built, and an error names the file and the field, so a mistake stops the build and does not reach the page. `skills-service.test.ts` also checks that every session starts with a prompt and loads the skill it is an example of. The sessions of the skills here are written examples, not recordings of a run.

## What the site publishes

`scripts/vite/catalog-endpoint.ts` publishes, for each owner:

| Address                                  | What it is                                                                                                                                               |
| ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skills/@<owner>/<category>/<skill>/...` | Each file of a skill, byte for byte, and the shared rules, `skills/@synasapmob/rules/AGENTS.md`                                                          |
| `skills/@<owner>/<skill>.zip`            | One skill, with its folder at the top of the zip (`<skill>/SKILL.md`), so unzipping it into `~/.agents/skills` works                                     |
| `skills/@<owner>.zip`                    | Every skill of an owner and, for `synasapmob`, the shared rules, by repository path: what the Download all button gives, and what `link.sh --path` reads |
| `catalog/skills.tsv`                     | The index of every skill of every owner: a line each, `@owner/skill`, category and description, with tabs between them. Link skills reads it             |

The files of a skill are read as bytes, so it may hold more than text. Tests of a script (`*_test.py`), hidden files, `__pycache__` and the `preview` folder of a skill are left out: the preview is for the page and not for the agent that installs the skill (`isSkillPreviewFile` in `skills-paths.ts`).

## Installing

By hand: unzip the zip of a skill into `~/.agents/skills`. Or with Link skills (see [tools](./tools.md#skills-and-link-skills)), which finds a skill by what this page calls it:

```text
link.sh                                every skill of every contributor, and the shared rules
link.sh @synasapmob/frontend-convention one skill, always as @owner/skill
link.sh @oso95                          every skill of one contributor
link.sh --path=~/skills/my-skill.md    a SKILL.md, a folder or a zip on your own computer
```

It reads `skills.tsv`, downloads the zip of each skill asked for and installs it flat, as `~/.agents/skills/<name>`, so the categories exist on the site and not on the machine. The sheet of each skill shows its command.

**A skill is told by its `name`**, and `name` and `description` in the front matter of `SKILL.md` are required. For a skill here the name is also its folder, which `indexSkill` in `skills-index.ts` checks when the site is built, and the build stops on one that is wrong, naming the file; `skills-service.test.ts` checks it too. A skill from your own computer is installed under its `name`, and one without a `name` is refused.

**Two skills cannot have one name,** because they would be installed to the same folder. `link.sh` stops at once, with nothing installed, when a command names two (`@alice/deploy` and `@bob/deploy`, or every skill when two contributors have one), and when the name is installed from another contributor (remove that first with `unlink.sh <name>`).

## Contributing

The folder is shaped like the others so that anyone can contribute, but a community pull request cannot add a skill yet: the policy (`.github/workflows/contribution-policy.yml`) accepts Markdown only in `contributors/<login>/tools/`. That is deliberate and not an oversight. A skill is an instruction an agent follows once it is installed, so opening it to strangers is a decision about what people will run, and the policy is changed on purpose, not along the way.

The owner adds a skill by adding its folder.
