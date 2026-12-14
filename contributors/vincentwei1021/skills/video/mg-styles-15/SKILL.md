---
name: mg-styles-15
description: Fifteen motion design styles, each a complete prompt that makes a 10-second film with a coding agent. Pick a style in prompts/, send its prompt, put your own story in the Creative seed, then review the film with rubric.md and revise it.
---

# 15 Motion Design Styles

Fifteen 10-second motion design films, one style each, from frame-by-frame cel animation to a 9:16 variety-show edit. Every film was made by an AI writing code from one prompt: the picture (SVG, Canvas, WebGL, Three.js, and Blender for the 3D film), the animation, the music and the sound effects. This skill gives an agent the prompt of each style, the way to review a film, the renderer and the sound toolkit.

Use it when someone wants a short motion-graphics film in one of these styles: flat vector, line art, isometric 2.5D, 3D render, frame-by-frame, collage, liquid, shape morph, Bauhaus, synthwave, aurora and glass, variety-show captions, sticker explainer, pixel art, cyberpunk HUD.

## Make a film from a prompt

1. Look at `prompts/`. Each file is one style; the first line names it, and the next says which film it was made for.
2. Ask the person which style they want, open its file, and send the whole prompt block.
3. Make it theirs: only `Creative seed` is a specific story. Replace its story, brand name, copy and colours with theirs, or change `Output` (for example vertical 1080×1920, or another length). Keep `Signature features`: it is what makes the style recognisable at a glance.
4. Review it: have a second agent judge the film with `rubric.md` and paste the review back for another round. The original films went through make, review, revise twice.
5. To write a new style, fill in the four sections of `template.md` (output spec, technical route, creative seed, signature features) and copy the shared parts as they are.

The same prompt makes a different film every time, and a single run usually does not reach the finish of the original.

The machine needs Node.js 22.12 or later, Chrome (set `MG_CHROME=<path>` if it is not in its default macOS place) and ffmpeg. Soundtracks need Python 3.11 or later (`pip install -r requirements.txt`). The 3D style also needs Blender.

To save effort the agent can render with `harness/render.mjs` (it captures every frame in headless Chrome and joins picture and sound with ffmpeg) and write the soundtrack with `lib/audio`, instead of building both from scratch. `harness/preview.html` scrubs through a film in the browser. Serve from the root of the folder: the paths inside the films are relative to it.

Use only assets licensed for commercial use (CC0, OFL and the like). The prompts already ask for this.

## The films, and what is not in this copy

`demos/<style>/` holds the source of each original film: the picture code, the soundtrack script `audio.py` and the timing sheet `cues.json`. The films themselves are at https://vincentwei1021.github.io/mg-styles-15/.

This copy keeps the text and code of the repository and leaves out the files that are heavy or binary:

- images, video and audio files (the films' own textures and cut-outs, the cover frames, `.wav`)
- the instrument samples of `lib/audio/samples` (`.flac`); `index.json` stays. Get them with `lib/audio/tools/fetch_missing_samples.py` (see its header), or from the repository.
- the letter meshes of the 3D film (`.ply`); `demos/04-3d-render/blender/make_letters.py` makes them again from a font.
- fonts: the upstream repository does not ship any either. `assets/fonts/README.md` lists the ones the films use and where they go.

So a film is made from its prompt, and the source of an original film runs only when those files are put back from https://github.com/Vincentwei1021/mg-styles-15. This file is not part of that repository: it is added by Hub William when it copies the repository.
