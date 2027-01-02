---
name: blender-art-director
description: Start here for any artwork made with Blender, 3D or cel-shaded 2D, that has to look professional - a character, prop, product shot, room, landscape, key art, game asset, avatar or short animation. Plans the piece, picks the right companion skill for each stage, reviews every render the way an art director would (value, silhouette, clay, thumbnail, turntable) and says what to fix first. Use it whenever someone asks to make, model, render or improve something in Blender, says a render looks bad, flat, fake, plastic or "AI", or wants several Blender skills used together, even if they never say "art direction".
---

# Blender art director

Good Blender work is not one clever script. It is a sequence of small decisions, each looked at before the next. Agents fail at this in one way above all: they write four hundred lines, render once, and describe what the code was meant to do. This skill prevents that.

## The loop

1. **Brief.** Write three lines: what the picture is of, what the viewer should feel, where it will be seen (size, background, still or moving). Then choose one look: realistic, stylised 3D, or cel shaded. Mixing them by accident is the commonest reason a picture feels wrong. A character also needs its target before anything is built, drawn, game (the usual one) or film: `references/targets.md`.
2. **References.** Look at real things, or at what the person sent. Note proportions as ratios ("the lid is a fifth of the height"), the three or four main colours, and where the light comes from. Never copy a protected character or artwork: take the principle, change the design.
3. **Blockout.** Big masses only, grey, with the final camera. Render small. If it is not interesting as grey lumps, detail will not save it. Move the camera and the masses now, while it is free.
4. **Forms, then parts, then finish.** Primary forms (silhouette), secondary (planes, parts, folds), tertiary (bevels, stitches, scratches). Finish each level over the whole piece before starting the next.
5. **Light and materials together.** A material can only be judged under its light.
6. **Review** with `scripts/review.py` after every pass. Look at the image yourself. Write the three worst faults in order, fix the first, render again. Two or three rounds is normal; stop when the worst fault left is one that the viewer will not see at the real size.
7. **Deliver** at the real size, with the .blend, and say plainly what was not checked.

**A model that was not made here** (downloaded, generated, exported from another program) goes through `intake.load`, `intake.report` and `intake.clean` of blender-modeling before any other step: its size, turn, split faces and copied materials spoil every later stage. Write its source, author, licence and date into `SOURCES.json` beside the file, as `fetch_textures.py` does for textures; a model without a known licence is not used. For a hand-over as FBX use `motion.export_fbx` of blender-character-animation and read its notes.

## Which skill for what

| Stage | Skill | Its own check |
|---|---|---|
| Props, furniture, food, potted plants, shrubs, rocks, scattering. Houses, buildings, rooms: `blender-architecture` (house_check) | `blender-modeling` | mesh_check |
| Low-poly animals, characters and props to a triangle budget | `blender-modeling` (`lowpoly`) | mesh_check with `budget=` |
| Trees by species, flowers, grass, moss, ivy, wind in plants; a drawn meadow (painted ground, boulders, grass) | `blender-nature` | nature_check |
| Landscapes and outdoor places: ground, layers, scatter by rules | `blender-environments` | environment_check |
| Heads, faces, hair, bodies, clothes, sculpting, retopology | `blender-character-modeling` | figure_check |
| Surfaces, free texture sites and their licences, unwrapping, baking | `blender-textures` | material_check |
| Dust in a beam, snow, rain, falling leaves | `blender-particles` | particle_check |
| Light, camera, render settings, denoising, finishing | `blender-lighting-render` | shot_check |
| Anime and illustration look, outlines, painted skies | `blender-cel-shading` | cel_check |
| Turntables, camera moves, shots cut into a film, titles, sound | `blender-presentation` | show_check |
| Rigs, weights, keys, loops, follow-through, export | `blender-character-animation` | rig_check |
| Props and scenes to glTF, FBX or USD for an engine or the web | `blender-export` | export.report |

Run a stage's own check before the review: it reports in a second what the picture hides. Every note says how bad it is: **must fix** (the result is wrong or a later step fails), **should fix**, or a note that a person decides. Each one stands alone. If one is not installed, its stage can still be done by hand from the notes here.

## The main asset, in one of two modes

The one thing the piece is about is held to more than the props round it: built of named parts with their own materials, 5,000 to 25,000 quads, 2048-pixel pictures, an A or T pose if it is a character. Say which look, once:

| Mode | Must have |
|---|---|
| `pbr_ultra` | a colour picture without light in it, a normal map baked from the detailed model, roughness that varies, occlusion that darkens the hollows |
| `stylized_toon` | a colour picture without light in it, tones in steps, one clean shadow edge on the face, outlines |

```python
import hero
r = hero.build(parts, 'out/fox', 'pbr_ultra', faces=12000)      # detailed parts to finished ones, with blender-textures (toon: blender-cel-shading too); a character: target='game', 'drawn' or 'film'
hero.check(r['parts'], figure=light)                            # every check that applies, the worst first
```

A face or an eye blurred beside big plain parts: `weight={'eye': 8}` on `hero.build` gives it more of the pictures (blender-textures). The checks measure whether it can be delivered, not whether it is beautiful or like its model: review it as below. `references/hero.md` has the order of work and what each limit rests on.

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

Run `scripts/doctor.py` first. It prints the version, the engine names, the graphics card and what is missing, so the first real script does not fail on a renamed setting. Without a window it also tries one small Eevee render in a separate process: on a machine with no graphics context Eevee does not fail with an error, it ends the whole process.

## The review

```python
import review
review.sheet('/tmp/review.png', subject=objs, picture='/tmp/final.png',      # picture= reuses a finished render
             findings=[mesh_check.check(objs), material_check.check(objs)], json='/tmp/review.json')     # one list, worst first
review.views('/tmp/before.png', objs)                                        # front, side, three-quarter, top, low
review.views('/tmp/after.png', objs, like='/tmp/before.png')                 # the same cameras after a change
```

One sheet: eight panels, beside them the narrow views that apply, and what to fix first. The foot of a sheet, and the .json, say which Blender, engine, device and view made them: compare two only when those agree. In a build script, run a check as a command, `blender -b scene.blend --python-exit-code 2 -P mesh_check.py -- --json out.json`: exit code 1 means a must fix stands, 2 that the check or its file failed (the switch also catches a script that cannot start, which Blender hides). What each panel is for:

- **Picture.** Where does the eye land first? It must be the subject. One focal point gets the strongest contrast, the purest colour and the finest detail.
- **Greys.** Squint. There should be three clear groups: dark, middle, light, in unequal amounts. If everything is middle grey, fix the light before touching colour.
- **Black shape.** Could a stranger name it? Open the gaps between arm and body, turn the head, move the tail. Parts hidden inside the outline might as well not exist. The set is left out of this panel and named on it (`ground=` says otherwise).
- **Clay.** Form without the help of colour. Shows lumps, missing bevels and parts that float.
- **Thumbnails.** Most people will see it this size.
- **Turns.** Finds what the camera was hiding. Skip for a set built for one view. The camera steps back to keep the subject whole where it can, and the panel says so, or that it is still cut.

The measurements (burnt-out areas, crushed blacks, tonal range, edge distance, contrast with the background) are prompts to look, not a score. A white backdrop is allowed to be white.

While you work, render the view that answers the question at hand: `review.mask`, `regions`, `blackout`, `clay`, `stages`, `lineup`, `three_lights`, `top_with_camera`. When to ask which, and the checklist: `references/views.md`. A character made from drawings is not reported as done without an overlay of every drawn view and its score: `scripts/drawing.py` measures the drawing, renders the model at its scale, lays one over the other and says how much too wide or narrow at which height. Order, calls and what the drawing has to be told: `references/drawings.md`.

## What makes it look professional

- **Bevel every edge that a hand could touch.** Perfectly sharp edges catch no light and are the plainest sign of a beginner's render.
- **Real size.** One unit is one metre. Bevels, light falloff, focus blur, skin and cloth all depend on it.
- **Contact.** Things press into what they stand on: a dark thin shadow under them, a dent in the cushion, a slight overlap. Nothing floats and nothing passes through.
- **Unequal things.** Vary size, spacing, angle and colour by small amounts, in groups of large, medium and small. Even repetition reads as a computer.
- **Fewer, better colours.** One dominant, one supporting, one accent of about a tenth. Shadows shift in hue, usually cooler; they are not the same colour with black in it.
- **Rest.** Leave plain areas, so that the detailed ones count.
- **One light with a reason.** The viewer should be able to say where it comes from.
- **A story in one detail:** the bite out of the cake, the door left open.

## Traps that change between versions

- Eevee is `BLENDER_EEVEE`. `BLENDER_EEVEE_NEXT`, which scripts written for Blender 4.2 to 4.5 use, is an error.
- From 5.0, `action.fcurves` is gone (slots, layers and channelbags instead), and the compositor is a node group on the scene. `motion.py` and `doctor.py` deal with both.
- Shader to RGB works only in Eevee. Pointiness and the Bevel node work only in Cycles.
- `use_auto_smooth`, which older tutorials set, no longer exists: use `smooth_by_angle` from `build.py`.
- `bpy.ops` calls depend on what is selected and active. Prefer `bpy.data` and `bmesh`; when an operator is needed, set the selection just before it.
- Driver paths into matrices count columns first: `matrix_world[2][0]` in a driver is `matrix_world[0][2]` in Python.
- A failed node link says nothing. After building a material, render a ball with it.

Sources and courses worth learning from, with what each is good for and its terms: `references/learning.md`.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
