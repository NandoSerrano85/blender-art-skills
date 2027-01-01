# Pitfalls: planning and review

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Before starting

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The first script fails on a setting that was renamed | It was written for another Blender version | Run doctor.py first: it prints the version, the engine names and what is missing | `doctor.report` |
| One long script, one render, and faults nobody saw | Nothing was looked at between the steps | Work in passes (blockout, forms, parts, finish) with a small render and a review after each | eye |
| A character that mixes a drawn face with a solid one, and suits neither | No target was chosen before building: camera, face, texture and light were each decided alone | Choose `drawn`, `game` or `film` first and say it (`target=`): `targets.md` | `hero.check` |
| Every part is fine but the picture feels wrong | Realistic, stylised and cel looks were mixed by accident | Choose one look in the brief | eye |
| Detail was added and the picture is still dull | The blockout was not interesting as grey masses | Move the camera and the big masses first, while that is free | eye |
| A check found a fault and the build went on | Its list was printed and nobody acted on it | Run it as a command: it ends with exit code 1 while a must fix stands. In a script, stop on `finding.must_fix(...)` | `finding.command` |
| A script crashed and the build called it a success | Blender ends with exit code 0 after a Python error in `-P` (measured on 5.0.1) | Add `--python-exit-code 2` before `-P` | eye |
| Someone's open work was changed | The script ran in their open file | Work in a new scene or a saved copy | eye |

## Reading the review sheet

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The eye lands beside the subject | The strongest contrast or the purest colour is somewhere else | Give the focal point the strongest contrast, the purest colour and the finest detail | eye |
| Nobody could name the black shape | Arms, tail or head lie inside the outline | Open the gaps between arm and body, turn the head, move the tail | eye |
| The clay panel shows lumps, razor edges or floating parts | Colour was hiding faults of form | Fix the model before the materials: bevel the edges, press things into contact | eye |
| Subject, pose or light cannot be read in the thumbnails | The picture depends on small detail | Simplify the big shapes: most people see it at this size | eye |
| Two review sheets of one model cannot be compared | Each was framed anew, or made by another engine, view transform or Blender | Read the foot of both sheets, and give the second the first one's cameras: `review.views(path, objs, like=first)`, which says when the two were made in different ways | `review.views` |
| "nothing to draw" from the sheet | Only a rig, an empty, a lamp, a mesh without faces or a curve without thickness would be in the render | Draw what renders, or switch on what is off | `review.sheet` |
| The turned views show holes or unfinished sides | The camera was hiding them | Fix them, or pass `turns=False` to `review.sheet` for a set built for one view | eye |

## Working from a drawing

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Shoulders or hem far wider than drawn, though it looked right while building | Judged by eye beside the drawing, never laid over it: a hero built so was 46 % too wide at the shoulders (measured) | Lay every drawn view over the model after the outline, before clothes and colour | `drawing.overlay`, `hero.check` |
| Every width is wrong by one factor | The height given is not what is between crown and soles: a hat, hair spikes, a floor shadow, a bust | Give `marks=` and the metres between them; leave a shadow or stand out | `drawing.trace` |
| A row is far too wide in the drawing | A held sword, a banner, a height line or a word at the hand counts as figure | `leave_out=` boxes round it | `drawing.trace`, or eye |
| The trunk is much too wide and no width says so | The arms are right, and the outermost point of a row is a hand | Read the `trunk` rows and the notes that begin with them | `drawing.overlay` |
| "N heights are not judged" and no width there | An arm or hand is at another height, or a gap is closed in on one of the two | Pose the model as drawn, or say `holes=`; judge those heights in the picture | `drawing.overlay`, `hero.check` |
| A pale head or arm is missing from what is read | Pale skin on light paper with no line round it differs too little | Give `marks=`, or a drawing with a line or cut out | `drawing.trace` |

## The narrow views (which to use when: `views.md`)

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A mask mixes nothing, or covers everything | Its group or attribute is empty or full, or the rule that fills it never or always holds | Look at the mask alone and mend what fills it | `review.mask` |
| A mix with a mask is faint, even, or stronger than asked | The values are one grey, or run outside 0 to 1 | Map the range to 0 to 1 before it mixes anything | `review.mask` |
| A mask does nothing in the render though it was painted | A stray point or two, a modifier (remesh) that drops the group, or paint on a side no view showed | Paint after the modifier or apply it first; look from behind | `review.mask` |
| Something the brief asks for cannot be found in the picture | It is outside the frame, hidden, or a few pixels large | Name the regions and their least share, and move the camera or the thing | `review.regions` |
| The shapes run into one black patch | Things overlap from this side, or stand against a rock, a wall or a hedge | Open space behind them, or move the camera | `review.blackout` |
| The clay view is black | The scene has lamps, and none of them reaches what the camera sees | Light the scene first, or judge form on `review.stages` | `review.clay` |
| The clay view has a sun and shadows the scene does not have | The scene has no lamp: its light is in the materials or in glowing meshes, which clay switches off | Judge form from it, not light | `review.clay` |
| A view says it left something out, or did not draw it | Hair curves, volumes and drawn lines have no mesh; a scene with very many things is too slow for the sheet | Look for it in the picture itself, or call the view on its own | `review.sheet`, `review.stages`, `review.lineup`, `review.three_lights` |
| Much was built that no picture shows | It was laid out without the camera | Look from above, and keep only what casts a shadow or shows in a reflection | `review.top_with_camera` |
| One model is a toy or a giant beside the others | It was made in another unit, or by eye alone | Line them up beside the person and set real sizes | `review.lineup` |
| A material that looked right burns out or turns black elsewhere | It was only judged under one light | Look at it under a soft, a hard and a back light before accepting it | `review.three_lights` |

## What the numbers mean

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| 2 % or more of the picture is burnt out to white or near it | The exposure or the key light is too high | Lower one of them; a plain white backdrop may stay white | `review.measure` |
| A subject is cut off in the turned views of the sheet although the shot holds it whole | The distance of the camera was chosen for one side: a long thing turned sideways needs more room | The sheet steps back where it can and says how far; where it says "still cut", frame wider or name `subject=` | `review.sheet` |
| The clay view of a character is black although the lamps are on | An outline shell built into the mesh (`ink_mesh`) shades everything inside it | The clay view lets only the camera meet those faces; in your own override make them clear to every other ray | `review.clay` |
| A picture file is missing and what uses it is purple | The file was moved, or never came with the model | Put it back, point the picture to it, or pack it | `review.sheet` |
| 5 % or more is pure black | The shadows get no fill | Lift them with fill or world light | `review.measure` |
| Tones span 0.45 or less, and the greys panel is all middle grey | There is no real dark and no real light | Fix the light before touching colour | `review.measure` |
| A quarter or more of the picture is very saturated | Full strength colour is used everywhere | Keep full strength for the focal point | `review.measure` |
| The closest edge of the frame is 2 % away or less | The subject touches or leaves the frame | Reframe with more margin | `review.measure` |
| The subject fills under 12 % or over 80 % of the frame | The camera is too far or too close | Move the camera in or out | `review.measure` |
| The subject differs from what is behind it by 0.10 or less | It melts into the background | Change one of them, or add a rim light | `review.measure` |
| Your own reading of a 16-bit PNG comes out too dark | Blender turns a 16-bit file into linear light when it loads it | Read pictures with `review.load`, which keeps the numbers as saved | eye |
| Two renders of one scene differ pixel by pixel | Cycles noise follows the seed: a new seed moved a third of the pixels at 16 samples | Fix the Cycles seed, and compare what `review.measure` returns, not single pixels | eye |
| A vision model calls the render fine and faults remain | In published tests such models missed counts, overlaps, exact colours and small differences | Measure what can be measured; ask a model only to choose between two pictures, in both orders | eye |
| Every number passes and the picture is still weak | The numbers are prompts to look, not a score | Look at the sheet and write the three worst faults in order | eye |

## Working across the skills

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A material looked right alone and wrong in the scene | A material can only be judged under its light | Do light and materials together | eye |
| A material node gives nothing in one engine | Shader to RGB works only in Eevee; Pointiness and the Bevel node only in Cycles | Choose the engine before building materials | eye |
| A new material looks plain, with no error | A failed node link says nothing | After building a material, render a ball with it | eye |
| An operator changes the wrong object | `bpy.ops` calls act on what is selected and active | Prefer `bpy.data` and `bmesh`; set the selection just before an operator | eye |
| The main asset passes in one skill and fails in the next | Each check was run for itself, or for another look than was chosen | Mark the parts once with `hero.mark`, before the bake: it hands the mark on to the light parts. Then ask for everything | `hero.check` |

## Symptom → which skill's pitfalls to open

| What you see | Open the pitfalls of | Its checker |
|---|---|---|
| Blocky, faceted or razor-edged props; streaks in the shading; parts that float or pass through each other | `blender-modeling` | mesh_check.py |
| An uncanny or blobby face; proportions that look off; clothes cut by the body; a figure that floats or sinks | `blender-character-modeling` | figure_check.py and mesh_check.py |
| Plastic, waxy, pink, lilac, stretched or too clean surfaces; visible seams; textures a game cannot read | `blender-textures` | material_check.py, and uv_bake.py for stretch |
| A black, burnt, grainy or blurred picture; the subject out of frame; black where it should be transparent | `blender-lighting-render` | shot_check.py |
| Flat colours gone grey; stepped or jagged tone edges; lines too thick, too thin or missing; a toon render like soft 3D | `blender-cel-shading` | cel_check.py |
| Joints that collapse; skin left behind by the bones; feet that slide; a loop that jumps; an export that plays wrong | `blender-character-animation` | rig_check.py, and the loop check in motion.py |

## Running without a window

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| An Eevee render ends the whole process, with no Python error | Eevee needs a graphics context and there is none | Use Cycles, or on Linux a software driver such as Mesa lavapipe; `doctor.eevee_draws()` tests it in a separate process | `doctor.eevee_draws`, `doctor.report` |
| Cycles renders are very slow | There is no graphics card for Cycles | 64 to 256 samples with denoising, and render small first | `doctor.report` |
| A picture or video step fails on a missing program | PIL, numpy or ffmpeg is not installed (ffmpeg is only needed for video) | Install what the report lists as missing | `doctor.report` |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `scene.render.engine = 'BLENDER_EEVEE_NEXT'` | The name on 4.2 to 4.5 only, and an error on Blender 5, where it is `BLENDER_EEVEE` again |
| `scene.node_tree` for compositor nodes | From 5.0 the compositor is a node group at `scene.compositing_node_group`; `scene.node_tree` is gone (checked on 5.3) |
| `pip install bpy` with any Python | Each release needs one Python: 5.0 needs Python 3.11, 5.1 to 5.3 need Python 3.13; the Linux packages are for x86-64 only |
| `action.fcurves` to read or write animation curves | Removed in 5.0: the curves live in the channelbag of the object's slot : `motion.of(obj)` in the animation skill reads them |
| `obj.animation_data.action = act` to give an action to another object | Set `action_slot` as well, or the object can stay still with no error (seen on 5.3) |
| A dict as an operator's first argument: `bpy.ops.object.transform_apply({'object': o}, scale=True)` | Fails on 5.3: use `with bpy.context.temp_override(...)` |
| "It works on Blender 5", after a test on one release | Blender 5 releases differ among themselves: node groups that ship with Blender change their input names, and nodes and settings arrive in 5.1, 5.2 and 5.3. `python tests/version_probe.py` prints what a release has; anything newer than 5.0 goes behind a check |
