# Blender Art Skills

Thirteen skills that help an AI agent make professional 3D and cel-shaded art in Blender. They work with any agent that can read files and run Python in Blender: from a terminal, through `pip install bpy`, or through a Blender MCP.

![A realistic still life, a cel-shaded windmill on a floating island and a cel-shaded character portrait](examples/images/made-with-the-skills.jpg)

Everything in these pictures was modelled, textured, lit and rendered by the scripts in this repository. No downloaded models or textures.

| Windmill, drawn on twos | Jelly hop, with ears that arrive late |
|---|---|
| ![Windmill with turning sails](examples/images/windmill-loop.webp) | ![Hopping jelly with floppy ears](examples/images/jelly-hop.webp) |

## The skills

| Skill | What it does |
|---|---|
| [blender-art-director](skills/blender-art-director/SKILL.md) | Start here: plan, choose the right skill, review each render |
| [blender-modeling](skills/blender-modeling/SKILL.md) | Props, food, potted plants, shrubs, rocks, sets, low-poly animals to a triangle budget |
| [blender-character-modeling](skills/blender-character-modeling/SKILL.md) | Heads, drawn faces, hair, bodies, clothes |
| [blender-nature](skills/blender-nature/SKILL.md) | Trees by species, flowers, grass, moss, ivy, wind; drawn meadows for anime: painted ground, boulders, grass, and their way into a game engine |
| [blender-architecture](skills/blender-architecture/SKILL.md) | Houses from a plan: walls, openings, floors, roofs, bricks at true size, checks against a person |
| [blender-environments](skills/blender-environments/SKILL.md) | Ground, layers, scatter by rules, checks for a whole outdoor scene |
| [blender-textures](skills/blender-textures/SKILL.md) | 20 materials, texture sites and their licences, unwrapping, baking |
| [blender-lighting-render](skills/blender-lighting-render/SKILL.md) | Light, camera, render settings, finishing |
| [blender-cel-shading](skills/blender-cel-shading/SKILL.md) | Anime and illustration look, ink lines, skies |
| [blender-character-animation](skills/blender-character-animation/SKILL.md) | Rigs, weights, movement, loops, export, 2D face sheets, sword runs, combat and flight references |
| [blender-export](skills/blender-export/SKILL.md) | Props and scenes to glTF, FBX and USD for engines and the web, with a report read from the written file |
| [blender-presentation](skills/blender-presentation/SKILL.md) | Turntables, camera moves, shots cut together, titles and sound |
| [blender-particles](skills/blender-particles/SKILL.md) | Dust in a beam of light, snow, rain, falling leaves, realistic or drawn |

Each folder stands alone, so you can take one or all.

## Install

**Claude Code**

```bash
git clone https://github.com/NandoSerrano85/blender-art-skills.git
mkdir -p ~/.claude/skills && cp -r blender-art-skills/skills/* ~/.claude/skills/
```

**Claude apps:** run `python tools/package.py`, then add the `.skill` files from `dist/`. A script that two skills share has one source; after editing it, `python tools/package.py sync` writes the copies.

**Any other agent:** put `skills/` where the agent can read it and tell it to read `blender-art-director/SKILL.md` first.

## Try it

```bash
pip install bpy pillow        # or: blender -b -P examples/portrait.py -- portrait.png 60
                              # (the two loops also need Pillow, to join their frames)
python examples/portrait.py portrait.png 60
python examples/windmill.py windmill.png 60
PCT=40 SPP=24 python examples/still_life.py preview still.png
python examples/jelly_hop.py jelly.webp 60
```

## Tests

```bash
python tests/run.py                  # every test file, each in its own process, then a scorecard
python tests/run.py static fetch     # the two that need no Blender (about a second)
python tests/run.py textures --fast  # one skill, without the slow cases
python tests/run.py --accept         # keep this run's numbers as the new baseline

blender -b --factory-startup -P tests/run.py                    # with an installed Blender and no other Python
blender -b --factory-startup -P tests/run.py -- textures --fast # arguments go after the two dashes
```

On macOS the program is `/Applications/Blender.app/Contents/MacOS/Blender`.

Most of the tests build one broken thing on purpose (a roughness map read as colour, a mirror with a gap, a foot that skates, a light behind a backdrop) and fail unless the skill's own check names the fault. The rest measure what the tools produce: how much a joint folds, how far a colour is from the one asked for, how round an edge really is. Those numbers go to `tests/out/scorecard.md` beside the accepted baseline in `tests/baseline.json`, so a change shows as better or worse, not only as pass or fail.

| File | What it covers |
|---|---|
| `test_static.py` | No Blender: documents name only functions that exist, shared files match, pitfalls and lessons are well formed, eval cases are complete, no script uses a name that no Blender 5 has |
| `test_cuts.py` | A head from level cuts held to its rows, its side line, millimetres, egg normals that leave in a .glb, the proportions of a drawn face and the far eye |
| `test_modeling.py`, `test_character.py` | Builders, the mesh and figure checks, hero parts and rest pose, quads over any shape, skins that cross themselves, printing, budgets |
| `test_lowpoly.py` | Low-poly bodies, legs, limbs and shells: closed mirrored quads, the side outline kept, triangle budgets while building and in `mesh_check`, colours without textures, reference planes |
| `test_intake.py` | Models made elsewhere: files written by Maya, 3ds Max, MilkShape, LightWave, MeshLab's library, Pixar's USD library and trimesh (`tests/fixtures/outside`), and deliberately broken OBJ, STL, FBX, glTF, Alembic and Blender 3.6 files written by Blender. Each fault is named, the safe ones repaired, every change listed, and what a repair must not spoil (two-sided leaves, a floor, parts that touch, a point cloud, motion read from a cache) is left as it was |
| `test_textures.py`, `test_fetch.py` | Materials, map recognition, unwrapping, baking, the full hero bake and light left in a colour picture; the downloader against a stand-in server |
| `test_rig_faults.py` | The faults a first rig has (roll, bend at rest, bones outside the skin, weights, sides), each found on a rig that has it, and silence on rigs that are right |
| `test_rig_faults_more.py` | The same check on what its second review found: trunk bones, names, parents, skirts, IK, cures done as worded |
| `test_fourlegs.py` | The four-legged skeleton, walk and trot, read from the finished bones and skin: footfalls, standing feet, loop, scale and frame rate, refusals, and each fault that `fourlegs.notes` names |
| `test_animation.py` | Rigs, weights, bend tests, IK, loops, glTF export read back from the file and passed through the Khronos validator, FBX export read back from the file |
| `test_lighting.py`, `test_cel.py`, `test_kinds.py`, `test_director.py` | Light setups, framing, toon shading and lines, shade by material and tinted ink, the review sheet |
| `test_walk.py` | Can a person get there: steps, doors, ramps and low beams just inside and just outside the limits, walls a goal lies behind, hidden walls, faults in a row, a house, a meadow, large levels, and the picture |
| `test_drawing.py` | A drawing measured, the model rendered at its scale and laid over it: widths to a pixel, refusals, and the too-wide shoulders named |
| `test_nature.py` | Ten tree species against their real size and outline, leaves on their twigs, parts of flowers, ground cover, a wind loop that closes, drawn crowns, and each fault that `nature_check` names |
| `test_meadow_game.py` | A drawn meadow written for a game and read back: the unlit paint, the masks, the leaf cards, the grass as places, the picture beside Blender's, and Godot 4 building it |
| `test_meadow_levels.py` | A tree as leaf cards at three levels: the budgets, and the outline and colour where they swap |
| `test_export.py` | Props and scenes written to glTF, FBX and USD and read back: sizes, triangle counts, pictures, light strengths, a render of the file beside the scene's, and each fault the report names |
| `test_export_scene.py` | The hard cases of export, measured on the file opened again: parent trees, normals, instances, movement, baking, what cannot be carried, cut files |
| `test_environments.py` | The ground, its patch and layers, the scale figure, scatter and its rules, the backdrop, the whole valley of `examples/valley.py` in both looks, and each fault that `environment_check` names |
| `test_presentation.py` | Turntables that close and leave the scene as it was, camera moves at rest at both ends and through nothing, the edit list and its cross-fades, titles inside the safe area and readable, sound to the sample, the same film as sequencer strips, and each fault that `show_check` names |
| `test_particles.py` | Dust in a beam, snow, rain and leaves: the same frame alone and in order, loops, the shot filled, and each fault that `particle_check` names |
| `test_viewers.py` | Exported files opened in three.js (headless browser) and imported by Godot 4: outline, shape keys, skin, flat colours, the scale an FBX leaves on its rig |
| `test_findings.py` | The one form of every check's report: severity, fix, object and check beside the text; the JSON file and its stamp; exit code 1 while a must fix stands, with each script started as `blender -P` starts it; the stamp on every sheet; the five named views, their direction, and what must not get in their way; sound scenes that must not stop a build |
| `test_architecture.py` | Houses from a plan: walls closed and as thick as asked, openings, roofs on walls, true-size brick and tile, each fault `house_check` names, ten sound houses with nothing found, the .glb read back, a closed room black inside |
| `test_evals.py` | Each agent eval's task done the skill's way must pass its check; done the plain way it must fail. Graders that need no model are held against the known good result |
| `version_probe.py` | Not a test: prints what the Blender in use has, to compare releases (`--json`, `--compare`), and holds the list of names no Blender 5 has |

To hold finished models against each other, ours or anyone's: `python tools/compare.py out/compare ours/fox.glb theirs/fox.glb` writes a table (triangles, quads, parts, open edges, maps, UVs claimed twice, light left in the colour) and one sheet with the same camera and light for all.

How far to trust a green run (which failures are hard, which numbers are advisory, where each threshold comes from, what is skipped and why) is in [tests/README.md](tests/README.md). `python tests/mutations.py` undoes each fix in a copy and expects its test to fail.

Eevee needs a graphics context. On a machine without one, point `VK_ICD_FILENAMES` at a software Vulkan driver (Mesa lavapipe); otherwise the Eevee cases are skipped and the summary says so. `python tests/smoke_test.py` is the older, quicker run through the main tools. Exported files are also checked with the Khronos glTF validator when node has it (`npm install --no-save --prefix tests gltf-validator@2.0.0-dev.3.10`); `node tests/view_gltf.js file.glb` opens one in three.js and `tests/look_godot.gd` in the Godot engine, both by hand.

## How the skills learn

Every skill carries three things besides its scripts:

- **A check** (`mesh_check`, `intake`, `figure_check`, `material_check`, `shot_check`, `cel_check`, `rig_check`, `nature_check`, `environment_check`, `particle_check`, `export`, `review`) that reports faults a render hides. `intake` is for models made elsewhere: it measures what arrived, makes the safe repairs and lists each one.
- **`references/pitfalls.md`**: what you see, why, how to put it right, and which check reports it, plus what scripts written for Blender 4 and older get wrong on Blender 5.
- **`references/lessons.md`**: what real work has taught that the code does not yet handle. At most 25, newest first, each with a proof.

When something goes wrong that the scripts did not catch, fix it at the strongest level that works: the script, then the check, then one line in SKILL.md, and a lesson only when none of those can be done yet. A lesson is deleted once code makes it automatic.

```bash
python tools/learn.py status         # per skill: failing tests, the numbers worth improving, open lessons
python tools/learn.py add blender-textures "Title" --saw "..." --cause "..." --do "..." --proof 'tests/test_textures.py "case name"'
python tools/learn.py accept lessons/inbox/<file>.md
python tools/learn.py retire blender-textures "Title" --because "bake_set now does this" --test 'tests/test_textures.py "case name"'
python tools/learn.py lint
```

A lesson without a proof that exists (a test case, a number on the scorecard, or an eval case) is refused. A lesson is retired only against a test that passed in the last run, and the reason and the test are logged in `lessons/retired.md`.

## Agent evals

`evals/<skill>/<case>/` holds nineteen tasks written as a person would ask them, in the layout `claude plugin eval` reads, and `evals/triggers/` holds requests that should and should not load each skill. A run with and without the skills shows what they add:

```bash
claude plugin eval . --allow-tools Write Edit Bash --scaffold --keep-temp --no-publish
python tests/eval_check.py mug-from-brief <the folder the run left>      # grade the files, not the agent's own report
```

These are billed model runs and have not been run yet. What has been run is each case's kit in `tests/eval_kits/`: the check passes the skill's way of doing the task and fails the plain way.

## Good to know

- Blender 5.0 and later are supported. Blender 4 and older are not: every script that uses Blender stops with an error there (CI starts each of them under Blender 4.5 to see it refuse), and nothing is tested on them. The whole suite passes on Blender 5.3.1, 5.2.6 LTS, 5.1.2 and 5.0.1 (none skipped, Eevee included; `python tests/run.py` prints the count), and CI runs all four on every pull request. Blender 5 releases differ among themselves; what differs, and how the scripts cope, is in [tests/README.md](tests/README.md#one-blender-5-is-not-another). Started from the Blender program on macOS (`blender -b --factory-startup -P tests/run.py`, Blender 5.3.1), 223 cases pass and 2 are skipped because that Blender's Python has no Pillow.
- `shot_check.portrait` names the pattern of light on a face from the shadows of the nose and cheek, without rendering. Its lines come from photographers' teaching pages and from one dummy head of adult proportions, not from scans of people (`research_notes/Portrait and daylight lighting`). Angle ranges shift with the nose, and a flat illustrated face may have no Rembrandt triangle.
- The main asset of a piece (`hero.py`, blender-art-director) is held to more than the props round it, in one of two modes, `pbr_ultra` and `stylized_toon`: named parts with their own materials, 5,000 to 25,000 quads, one unwrap without overlaps, and colour, normal, roughness, metallic and occlusion pictures baked from the detailed model, with no light in the colour. The checks measure whether it can be delivered, not whether it is beautiful or like its model; three props set beside Meshy 7, Hunyuan3D 2.1 and TRELLIS.2 are in [reports/Comparison with 3D generators.md](reports/Comparison%20with%203D%20generators.md); no person was compared, and nothing was compared with Tripo. A bake carries no shape keys, so a face that moves stays separate, and sculpted likeness is not in the kit.
- A model made elsewhere goes through `intake` first (blender-modeling): it names the unit the file was drawn in, split faces, a wall turned inside out, copied materials, missing pictures and what an old Blender file left behind, repairs what is safe and lists every change. It is tested on files written by Maya, 3ds Max, MilkShape, LightWave, MeshLab's library, Pixar's USD library and trimesh as well as Blender's own exporters and Blender 3.6. Not tested: files from Houdini, SketchUp, ZBrush, scanners or AI generators, binary USD, Alembic from another program, and rigs or animation from Maya or 3ds Max. `motion.export_fbx` writes an FBX in metres with no scale on any node; that was checked in Godot 4.6 only, not in Unreal, Unity or Maya.
- Bodies are laid out on measured people (the US Army survey ANSUR II, 6,068 adults): from six and a half heads up the joint heights, limb lengths, shoulder and hip spacing and foot length lie inside ranges taken from the survey, on a slim build (waist and thighs at the thin edge). Three of those ranges are derived, not measured, because the survey measures the tip of the shoulder and a rig needs the joint under it. `figure_check.anatomy(body)` measures any figure against them: joints, lengths, a floor on thickness, and three things round tubes lack (a calf thicker than the ankle, ribs wider than deep, a seat behind the small of the back). It measures a few sections, not the whole outline, so it does not judge how well a trunk or an arm is shaped, and it refuses a figure whose skin was moved without its joints rather than measure it wrongly (a kit body at any distance; any other figure once a joint leaves the skin). Below six heads the same body is drawn towards a chibi by one curve. The skeleton has a collarbone and a toe bone, and the pelvis turns between the hip joints. How the kit differed before, and the sources, are in [reports/Anatomy for modelling and rigging.md](reports/Anatomy%20for%20modelling%20and%20rigging.md).
- Bodies come out as a fused base with mitten hands and no face or muscles: right for stills and soft bends. `figure.retopo(body)` lays a light skin of quads over it with three or more rings of edges at every joint (about 650 faces, or 2,600 subdivided once) for a rig seen close or a game, with five fingers a hand if asked (`fingers=True`). It is sound on every default build; thin limbs, arms held close to the body and a coarse source make its rings cross, and `figure_check.check(light)` says so. Realistic faces still need sculpting on top.
- `bind_auto` holds at every joint on the default bodies from 3.5 to 8 heads in the full bend test (elbows and knees to 100 degrees, thigh forward 80, a shrug of 25, toes up 45): collarbone, shoulders, hips, trunk, ankles and toes included. Ten builds across that range are bent in the tests, not every one between them. Other builds hold less well, and `rig_check.stress` says where: under 3.5 heads the knee folds and the collarbone stretches an edge (a chibi's limbs are nearly as thick as they are long and can only swing a little); arms built 70 degrees down stretch an edge 3.2 times at the shoulder; on the light skin subdivided once a shrug stretches one edge under the arm (2.5 times at six heads, 2.9 at 7.5, against a line of 2.5) when it is bound directly: bind the lightest skin and `motion.carry_weights` onto the subdivided one, and every joint holds from five heads up (the collarbone at 1.5). On a rig of five bones or more a point follows at most four: a bone that would carry under 3 % of a point is left out, and what a bone loses goes to its parent bone along its own chain. A rig of up to four bones is not touched. `rig_check.stress` bends a bone the way a person's joint goes when its name says so, lists the bones it did that to, and takes `natural=False` or a list of joints for a rig that is not a person. The scorecard tracks each of these.
- Joints, walk and jump follow measured people: `motion.pose` refuses an angle that no measured person reaches (on rigs whose bones have this kit's, Rigify's or Mixamo's names, whichever axis of the armature is up; of any other rig with arms and legs it says once that it does not judge it, and why; Mixamo's layout is emulated in the tests, no real file was at hand), `gait.walk` and `gait.jump` key a cycle and a jump on a person's skeleton from 2.5 to 8 heads and stop, before the first key, at bones in Euler mode, at IK and at control rigs, and `gait.walk_notes` and `gait.jump_notes` judge any clip against the same numbers. Each number names its source in [joints.md](skills/blender-character-animation/references/joints.md), which also lists what has none: the arm to the back and about its length, the thigh to the side, wrist, fingers and toes. Of the walk, the feet and the pelvis keep the measured curves, and on an adult of 24 frames the knee in the swing does, within 5 degrees (6 to 8 at 30 and 60 frames a second, up to 15 at 4.5 heads, up to 26 at 12 a second); the ankle folds 16 degrees late in the stance where 9.5 was measured, and a chibi lifts its knees more than a person. The walk is an ordinary one on level ground; there is no run, no stairs, no turn.
- `fetch_textures.py` downloads from Poly Haven and ambientCG. A search and one download from each live site were run on 25 December 2026; day to day it is tested against a stand-in server that packs what the live sites sent. `fetch_textures.py check` asks the live sites whether they still answer in the same shapes.
- Houses (blender-architecture) are a first step: one outline, straight partitions that do not meet, no stair inside, no collision shapes or levels of detail and no styles. The modular kit (`kit.py`) is one plain style on a fixed grid of 2 m cells and 3 m storeys: roofs turn an L and no T, there is no stair flight, and it has no levels of detail. Its sizes were read in search summaries of building rules, none in a rule's own text (`research_notes/Architecture`).
- Thresholds in the checks (stretch, pinch, skating, texel density) are house rules where no published number exists. The pitfalls files say which.
- Texture sites, MCP servers and courses are listed with their terms in [sources.md](skills/blender-textures/references/sources.md) and [learning.md](skills/blender-art-director/references/learning.md). None of their files or text are included here. The research behind the checks is in [reports/](reports/).

MIT licence. Several things come from Andrew DiZenzo's [anime-pilot](https://github.com/andrewtdiz/anime-pilot) (MIT), whose notice is in `skills/blender-character-modeling/references/anime-pilot-licence.txt`: the method of the head from level cuts, the method and some numbers of one character-modeling reference, the loop of the drawing check in blender-art-director, and the shade factors by material in blender-cel-shading (the gear factor, the hair factor and the dark end of cloth began as anime-pilot's numbers; the dark end of cloth is now lighter).
