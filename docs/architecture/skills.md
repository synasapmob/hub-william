# Skills

Skills are folders of instructions that a coding agent reads (a `SKILL.md` and whatever it points at). `/skills` lists them, with a popover to choose among the categories they are filed under. They were once a tool; they have a page of their own because a skill is not something you run, and because there are many kinds of them.

## Layout

A skill is a folder in a category folder in its owner's `skills` folder:

```text
contributors/<owner>/skills/<category>/<skill>/SKILL.md
contributors/<owner>/skills/rules/AGENTS.md       # beside the categories, not a skill
```

| Folder                                                        | Category   | Skill                 |
| ------------------------------------------------------------- | ---------- | --------------------- |
| `contributors/synasapmob/skills/devops/cli-conventions`       | `devops`   | `cli-conventions`     |
| `contributors/synasapmob/skills/frontend/frontend-convention` | `frontend` | `frontend-convention` |
| `contributors/synasapmob/skills/frontend/mock-data`           | `frontend` | `mock-data`           |
| `contributors/synasapmob/skills/workflow/linear-task-scope`   | `workflow` | `linear-task-scope`   |
| `contributors/oso95/skills/video/scroll-world`                | `video`    | `scroll-world`        |
| `contributors/vincentwei1021/skills/video/video-shotcraft`    | `video`    | `video-shotcraft`     |
| `contributors/vincentwei1021/skills/video/video-talkcraft`    | `video`    | `video-talkcraft`     |
| `contributors/vincentwei1021/skills/video/anything2explainer` | `video`    | `anything2explainer`  |
| `contributors/vincentwei1021/skills/video/mg-styles-15`       | `video`    | `mg-styles-15`        |

The owner is a GitHub login, as for tools, and `default` is the owner of what Hub William itself ships, a contributor like the others (it has no skill yet). `scroll-world` is the skill of `oso95`, who wrote it (its `LICENSE` is in its folder), so it is theirs here too. `video-shotcraft`, `video-talkcraft`, `anything2explainer` and `mg-styles-15` are skills of `vincentwei1021`, each kept in a repository of its own and vendored here by a script, which also keeps them up to date (see the end of this page). `video-shotcraft` is Apache-2.0 and `mg-styles-15` is MIT; `video-talkcraft` and `anything2explainer` are PolyForm Noncommercial 1.0.0, whose `LICENSE` stays in their folder, as does the required notice of the author. `mg-styles-15` is not a skill upstream (it has no `SKILL.md`), so the `SKILL.md` of its folder is Hub William's, kept in `scripts/contributors/overlays/mg-styles-15/` and added by the script. They are all in the folder `video`, each in a folder named as its repository names it, which an agent installs it as; on the page of the owner the popover is a choice among them and not among categories (see **Category** below). The category is the name of its folder: put a skill in `contributors/<owner>/skills/security/<skill>/` and **Security** is a choice in the popover; nothing else registers it.

- **Categories.** Each category with at least one skill is a choice in the popover, after **All**, sorted by name. The choice is the folder name with `-` and `_` turned into spaces and the first letter capitalised (`skillCategoryLabel` in `skills-paths.ts`): `front-end` reads as Front end and `devops` as Devops. Rename the folder to rename the choice. Each choice shows how many skills match the search.
- **A skill's id is its folder name**, because an agent installs it under that name (`~/.agents/skills/<skill>`). It must be unique within an owner, in every category; `skills-service.test.ts` checks it.
- **Not a skill.** A path with no skill folder in it, such as `skills/rules/AGENTS.md`, belongs to no category. `skillLocation` in `skills-paths.ts` decides, and the site build and the frontend share it.

## The page

`/skills` lists every contributor's skills and `/skills/<contributor>` one contributor's. On every catalogue page (Tools, Extensions and Skills) the same menu lists **All Contributors** and then each owner, `default` first with the logo of Hub William as its avatar; **All Contributors** is everyone's, `default` included.

- **Toolbar.** The search box, the counts (skills and categories), the **Catalogue** menu and **Contribute** are the ones of the other catalogues (`components/catalogue-toolbar.tsx`).
- **Category.** `skills-catalog-categories.tsx`, a popover under the toolbar and not a row of tabs, which a contributor with a dozen categories would make the loudest thing in the header. The chosen category is `?category=<folder>`; an unknown folder falls back to All. With one skill there is nothing to choose, so there is no **All** and no popover. **On the page of an owner whose skills are all in one folder** there is no category to choose among, so the popover lists their skills instead, each by its `label` and with how many cards it has (a library is its shots, any other skill is its own card), and the value of `?category=` is the id of the skill. `vincentwei1021` has three skills in `video`, so their page offers `anything2-explainer`, `video-shotcraft` and `video-talkcraft`, and **video** is not a choice there; on `/skills` the folder is, with the skills of everyone in it. A contributor's page has **Download all** beside it.
- **Long lists.** A page shows ten cards and ten more each time the end of the list is about to be seen (`skills-catalog-more.tsx`), and starts again from ten when the category or the search changes. The address does not move the reader: opening or closing a sheet is a `navigate` with `preventScrollReset`, or the router would scroll a long page back to the top.
- **Cards and sheet.** A card shows the title (the first heading of `SKILL.md`), the description in two lines and who contributed it (`@<login>`, or `@default`). A skill that has a video or an example session (see below) has a picture above that, one ratio for all of them (`aspect-21/9` in `skills-catalog-card.tsx`) so the cards line up (`skills-catalog-media.tsx`); a skill with neither is the text alone, with no placeholder. A card opens a sheet, `?skill=<id>`, with the video or the example session first, then the whole description, `SKILL.md`, **Download zip** and how to install it. Both parameters are read only after hydration, so the prerendered page is always the All category.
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

- **`label`** is what the popover of an owner's page calls the skill, for an owner whose skills are all in one folder. It is the folder name unless this says otherwise: `anything2explainer` is shown as `anything2-explainer`, which is not its folder name because an agent installs it under that one.
- **`video`** is an `https` address. The repository keeps no binary (the same rule as for the Auto GPLX build), so the video is hosted elsewhere: `scroll-world` uses the demo in the README of its repository. A card plays it on its own, muted so that the browser lets it, and looping, but only while the card is on the screen: the video is asked for when the card first appears and is paused when it leaves (`useNearScreen` in `hooks/use-near-screen.ts`). The sheet has a player with controls.
- **`session`** is an example session in the look of Claude Code: the prompt is typed, the skill is loaded, and the work is done the way the skill says to (`routes/_app.skills.($contributor)/skills-catalog-session.tsx`). It is a script that is replayed, and it runs nothing. On a card it plays while the card is on the screen, and is not there when it is not, since it is a timer; in the sheet it plays while the sheet is open. Either way it loops, holding the last frame for 2.5 s, so there is nothing to restart, and it is a picture: it has no scrollbar, the reader cannot scroll or select it, and the script scrolls it as a terminal does. With reduced motion the whole session is shown at once. A screen reader gets the same session as text in the sheet.
- **Both:** the card shows the video, and the sheet shows the video and then the session.
- **Neither:** the card is text only.

- **`library`** says that the skill is a library of references, such as the shots of a video skill, and where their clips are hosted (`clips`: the repository keeps no binary). The references are listed by `gallery/api/library.json` of its folder, and each is a recipe in `references/shots/<category>/<shot>.md`. The pages list them as cards, in place of a card of the skill. See the end of this page.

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

## A skill that is a library of shots

`video-shotcraft` holds 124 shot cards, the recipes of its `references/shots/<category>/<shot>.md`, `video-talkcraft` 108, those of its `references/cards/<card>.md`, and `mg-styles-15` 15, one for each style, whose recipe is its prompt, `prompts/<style>.md`: what a reader wants to see and choose from, so the pages show them in place of the skill. Their folders are the whole skill, as a vendored skill is, and the `library` of their `preview/preview.json` says that they are libraries. `video-shotcraft` ships the index the pages read (`gallery/api/library.json`); `video-talkcraft` and `mg-styles-15` do not, so the script makes it (see the end of this page). **Two libraries can have a shot of the same name** (eight are in both `video-shotcraft` and `video-talkcraft`), so a shot is told apart by its skill: the address of a sheet is `?reference=<shot>`, and for a name that an earlier library already has, `?reference=<skill>/<shot>`; a bare name is the first library's, as it was when there was one library.

- **Where the shots are read from.** From its folder: `gallery/api/library.json` lists them and each recipe is its own file. The service (`services/skills/skills-shots-service.ts`) imports the index when a page asks, as a chunk of its own (`import.meta.glob`, lazily), so it is not in the bundle of the page and a page that lists no shot loads none. The recipes are not imported: they are published files, and a sheet only gives the address of one. This works in development and in a build alike, and needs no network. `hooks/use-shots.ts` reads them once with React Query. They are read in the browser, so the prerendered HTML has none of them.
- **A shot is a card of a skill's make**, in the same grid, owned by whoever owns the skill: on the page of an owner of nothing but libraries, where the categories are those of the shots, and on `/skills` and on the page of an owner with other skills too, where a shot is filed under the category of its skill, `video`, except on the page of an owner whose skills are all in one folder, where it is filed under its skill. The card of the library skill itself is not listed; the skill is still installed as any is (its zip, Link skills).
- **A shot is not a skill.** Its file has no `description` and is not a `SKILL.md`: it is a reference that the skill reads when asked for the shot by name.
- **A shot opens a sheet**, `?reference=<shot>` (with or without `.md`), in the frame of a skill's: its clip, its **Introduction** (what the library says of it: what it does, when to use it, how long and how strong it is), **How to install** (the same section as the sheet of the skill, `skills-catalog-install.tsx`) and **How to use**: two prompts to paste to an agent, one that names the shot, for an agent that has the skill, and one that gives the address of its recipe, `skills/@<owner>/<category>/<skill>/references/shots/<category>/<shot>.md`, which the build publishes byte for byte. The address of a page cannot stand for the recipe, since the parameter is read only after hydration. No sheet renders the body of a file: the sheet of a skill shows its description and links its `SKILL.md`, and the sheet of a shot shows its introduction and gives the address of its recipe.
- **The clips are not in the repository.** They are in a release of the upstream repository, which its pages serve (`clips`): if upstream goes, the clips go, and the rest stays.

## Vendoring a skill from its repository

A skill that is kept in a repository of its own is copied into its folder by `scripts/contributors/fetch-skill.py`, and updated by running it again, so nobody has to find the files that changed. The sources are listed in `scripts/contributors/sources.json`: the repository, the folder it goes into, its license, and what it leaves out.

```text
pnpm contributors:fetch                 update every source to the default branch of its repository
pnpm contributors:check                 say which sources are behind, change nothing (exit 1 if one is)
python3 scripts/contributors/fetch-skill.py owner/skill --ref <branch|tag|commit>
python3 scripts/contributors/fetch-skill.py --dry-run      say what would change, change nothing
python3 scripts/contributors/fetch-skill.py --force        copy again at the commit that is recorded
```

- **One commit.** A branch is resolved to a commit and the tarball of that commit is what is copied. `SOURCE.md` in the folder records it, and is how `--check` knows a source is behind. Nothing is downloaded when it is not.
- **What is copied.** Every file of the repository except hidden files, symlinks (the build follows one and would publish what it points at twice), images, audio and video, and what the source lists under `exclude`. A script stays executable. Files that are gone upstream are removed, and new ones appear.
- **What is left alone.** `preview/`: it is the site's own (the video, the session, the `library`), the page reads it and the zip does not carry it. The rest of the folder is the script's, so a change made there by hand is lost the next time it runs.
- **After it runs.** Read the diff like any other, and run `pnpm test` and `pnpm build`: a skill whose categories or shots changed changes the page. A source needs an upstream license that allows copying, kept as `LICENSE`.
- **A library without an index.** A source with a `library` in `sources.json` gets its `gallery/api/library.json` written by the script from the cards it has just copied, so it follows upstream with the rest: `cards` is the folder of the cards, `english` the folder of their English versions (their `title` and `usage` replace the summary and the use), `fields` names the frontmatter lines that hold the summary, the use, the duration, the energy and the category of a card, and `categories` gives each category of the cards an id and an English name, in the order the pages list them. A card without one of the fields, or in a category not named there, stops the script and is named. `SOURCE.md` says the index is made here. If upstream ships an index of its own, drop `library` from the source.
- **A repository that is not a skill yet.** A source with an `overlay` names a folder of this repository (`scripts/contributors/overlays/<skill>/`) whose files are copied over the vendored ones, so the skill has the `SKILL.md` it lacks and still follows upstream. A file that upstream has too is replaced, and the run says so; `SOURCE.md` lists what the overlay adds.
- **An index from a data file.** A `library` with `data` in place of `cards` reads the list of references from a data file of the repository (`window.X = [ … ]`), and each field of a card is a template over the keys of its entry (`"summary": "{name_en} — {about_en}"`); a reference that lacks a key, or whose `source` is not in the repository, stops the script and is named. `mg-styles-15` is made from its `site/data.js`.
- **A new source** is a line of `sources.json` and its `preview/preview.json` if it has one. The tests (`pnpm contributors:test`) build tarballs in memory, so they need no network.

### What is taken from `mg-styles-15`, and when to take more

The repository of `mg-styles-15` is over 500 MB, most of it the films (about 440 MB, hosted on GitHub Pages, so never copied). What a skill needs to make a film is its prompt, so the source is vendored in the smallest form that makes every prompt, the template, the review rubric, the renderer and the sound toolkit work: **level 1, 10 MB**. Take more only for the reason in the table.

| Level   | Also takes                                                                                                                      | Adds        | Take it when                                                                                                 |
| ------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------ |
| 1 (now) | nothing: text, code, the HDRI, `lib/audio/samples/index.json`                                                                   | 10 MB       | an agent makes a film from a prompt, which is what the repository is for                                     |
| 2       | the 102 `.flac` instrument samples of `lib/audio/samples` and the four `.ply` meshes of the 3D film                             | +70 MB      | the soundtrack toolkit must run with no network, or the 3D film must be rebuilt as it is                     |
| 3       | the images and `.wav` the films use (about 60 MB, in `assets/textures` and in three of `demos/`), but not `videos/` and `docs/` | +60 MB more | the source of an original film must run from this folder, such as `node harness/render.mjs demos/06-collage` |

Notes on what is not in level 1, each checked in the upstream repository:

- **Instrument samples (`.flac`).** `lib/audio/tools/fetch_missing_samples.py` downloads the CC0 VCSL originals and builds the samples in place; `mgaudio` names it when a sample is missing. The same script is the way back, and the `SKILL.md` of the folder says so. Run on a copy of this folder for one instrument (`--keys vibraslap`), it brought the four samples back, matching `index.json`; it needs the packages of `requirements.txt` (numpy, scipy, soundfile) and the network.
- **The 3D film's letter meshes (`.ply`).** `demos/04-3d-render/blender/make_letters.py` makes them again, from a font. **Upstream ships no font at all** (its `assets/fonts/README.md` lists the ones to download, Fredoka among them), so level 2 is the way to have the meshes as they are.
- **The HDRI** (`assets/hdri/*.hdr`) cannot be made again, and is only 6 MB, so every level keeps it.
- **A different film every time.** A prompt does not give the original film back, whatever level is taken: upstream says so itself.

To change level, edit the `exclude` of the source in `sources.json` (level 2: drop `"*.flac"` and `"*.ply"`) and run `python3 scripts/contributors/fetch-skill.py vincentwei1021/mg-styles-15 --force`, since a change of what is left out does not change the commit. **Level 3 is not available yet**: the script leaves out every image by extension, so a source would need an option to keep the images of some folders. Following upstream needs nothing else, at any level: `pnpm contributors:fetch` takes the latest commit and `pnpm contributors:check` says when the folder is behind.
