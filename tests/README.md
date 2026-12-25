# What the tests prove, and what they do not

How to run them is in the main README. This page says how far to trust a green run.

## A failure and a number are different things

- **A failing case is a hard invariant.** Something is broken: a check stayed silent on a fault it claims to catch, a builder left a hole, a document names a function that is gone, a download landed outside its folder. These do not depend on the machine. Every one is asserted with `expect`, and the run exits 1.
- **A number on the scorecard is advisory.** It says how good, not whether. It never fails a run. It is compared with `tests/baseline.json`, and a move of more than 10 % is printed as better, worse or moved. Read it before accepting a new baseline; `--accept` refuses a run with failures.

A few cases hold a **floor** under an advisory number so that it cannot collapse unnoticed (shoulder folding, edge growth, camera centring). The floors are set well below today's values on purpose; they are named in the table below.

## Skips

A skipped case proved nothing. There are two kinds, and the scorecard lists each with its reason.

| Reason starts with | Meaning | With `--strict` |
|---|---|---|
| `needs ...` | This machine lacks a tool: a graphics context for Eevee, Pillow, the glTF exporter, Python 3.10 | The run fails |
| anything else | The case does not apply to this Blender version (action slots do not exist before 4.4) | Never a failure |

CI runs with `--strict` on every supported Blender, so a case cannot quietly stop running there.

## Which numbers depend on the machine

The baseline was accepted on Linux, Blender 5.3.1, Eevee through a software Vulkan driver. Runs elsewhere, against that same baseline:

| Where | Result | Numbers that moved more than 10 % |
|---|---|---|
| macOS, Blender 5.3.1 program, Eevee on the graphics card | 223 pass, 2 skipped (no Pillow) | none |
| Linux, Blender 4.5.18 LTS | 217 pass, 8 skipped (Eevee had no OpenGL driver there) | none |
| Linux, Blender 4.2.23 LTS | 216 pass, 9 skipped (the same, and one case that needs 4.4) | none |

So far no number has proved brittle. The ones most likely to move, because a renderer makes them:

| Number | Made by | Why it could move |
|---|---|---|
| `Eevee against Cycles: difference in tone` | both renderers | Eevee's light model changes between versions |
| `<setup>: brightest tone on a grey ball`, `material sheet: brightness` | Cycles at low samples | noise; a new default view transform |
| `flat colour: largest error`, `toon ball: share that is neither tone`, `ink: widest error` | Eevee | anti-aliasing and dithering differ by driver |
| `bake: normal map blue`, `bake: black share of the colour map` | Cycles bake | margin and sampling defaults |
| `glTF export: file size` | the exporter add-on | changes with the add-on's version |

Geometry numbers (triangles, weights, bend tests, UV stretch, foot drift) come from arithmetic on meshes and bones and should be the same everywhere.

## Where the thresholds come from

A check reports a fault when a measure crosses a line. Some lines are published; many are this repository's own choice, set by trying them on the kit's models and on deliberately broken ones. Treat the second kind as defaults to tune, not as standards.

| Check | Line | Source |
|---|---|---|
| `rig_check`: bones on one point | more than 4 | Published: the limit of glTF's first weight set and of most game engines |
| `material_check`: base colour of a non-metal | darker than 30 or brighter than 243 of 255 | Published guidance (Adobe gives 30 to 240, Unity 50 to 243); the outer pair is used |
| `material_check`: base colour of a metal | brightest channel under about 168 of 255 | Published guidance says 180 to 255 (Unity 186); set a little lower to spare dark iron |
| `material_check`: metallic | neither 0 nor 1 outside a mask | Published guidance for metal and roughness workflows |
| `rig_check.motion_notes`: turn between two keys | more than 125 degrees | The hard limit is 180 (the short way round flips); 125 is a house margin |
| `mesh_check.printable`: overhang, wall | 45 degrees, 1.2 mm | Common practice for filament printers; depends on the printer |
| `uv_bake.report`: stretch, squash | above 2 | House |
| `pbr.texel_density`: neighbours | more than 2 times apart | House |
| `rig_check.stress`: volume kept, edge growth, smallest face | under 0.85, over 2.5, under 0.2 | House, from bending the kit's figures and tubes |
| `rig_check.slide`: a planted foot | more than 5 mm a frame | House |
| `figure_check.through`: garment under the skin | more than 2 % and deeper than 0.5 mm | House |
| `mesh_check.contact`: gap that counts as touching | 1 cm | House |
| `cel_check`: outline width; share between tones | under 0.6 or over 9 pixels; over 15 % | House |
| `shot_check`: samples, shadow lights, sun strength | under 16 (128 for a final), more than 6, over 20 | House |
| `review.measure`: burnt out, pure black, tonal range | over 2 %, over 5 %, under 0.45 | House; the review calls them prompts to look, not a score |
| `tests/run.py`: a number has moved | more than 10 % | House |

Floors held by a test under an advisory number: smallest face kept when the upper arm bends at least 0.015 and when the thigh bends at least 0.10; edge growth under 3.2; the subject within 8 % of the centre of the frame.

## Does a test test anything?

`python tests/mutations.py` undoes each fix, one at a time, in a copy of the repository, and expects the test that guards it to fail. Fourteen fixes are listed; all fourteen are caught. Add an entry with every fix.

## What no test here proves

- That an agent does better with the skills than without. `evals/` holds the tasks; `tests/test_evals.py` proves only that each task's check passes the skill's way and fails the plain way. The comparison itself needs model runs: `claude plugin eval .`.
- That a render looks good. The checks find faults that can be measured; taste still needs eyes, and the review sheet is the tool for that.
- That the texture sites will answer tomorrow as they did on 25 December 2026. `python skills/blender-textures/scripts/fetch_textures.py check` asks them.
