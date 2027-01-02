# Face sheets: a drawn face that changes by swapping pictures

Two ways to move the kit's drawn face. `figure.expressions(head, mats)` gives shape keys (blender-character-modeling): the lids and the mouth move, and glTF and FBX carry them as morph targets. A face sheet swaps whole drawings, as anime does: a strip of frames, a thin patch on the face that shows one of them, and a bone that picks it. A sheet is the cheap way for small and far figures; a close anime eye with a real opening and lids is a model, not a sheet (issue 131). Use a sheet for drawings that no shape key makes (spirals for dizzy eyes, a painted mouth); use shape keys when the engine should need nothing special.

```python
import sheet, motion as m
eyes = sheet.render(eye_parts, [{}, {'blink.L': 1, 'blink.R': 1}], '/tmp/eyes.png')   # drawn parts from figure.expressions, then remove them
eyes = sheet.strip(['open.png', 'shut.png'], '/tmp/eyes.png')                          # or your own pictures: one size, transparent ground
patch = sheet.patch(head.mesh, eyes, name='eyes')                                      # with strip(): box=(x0, z0, x1, z1) in the world
sheet.face_control(r, patch)                                                           # bone 'eyes frame' under 'head' (bone=), in the collection 'face'
sheet.key(r, 'eyes', {1: 0, 9: 1, 11: 0}, loop=24)                                     # held, on twos, first drawing again at the end
sheet.check()
```

Eyes and mouth are two sheets with two bones. Frames have words, the same as the shape keys of `expressions()` (`rest`, `blink.L+blink.R`, `open`), so `sheet.key` takes a word or a number, and a face can be moved over between keys and sheets (issue 46).

**A wink and a look aside.** One strip for both eyes: a wink is a frame of its own (`{'blink.L': 1}`), and so is each direction of a glance (`sheet.render(eyes, [{}, (eyes_built_with_look, {})], ...)`). Two strips (`eye.L`, `eye.R`, each with its own bone) let each eye wink and glance by itself, at twice the keys.

**A smile in a strip.** `expressions()` shows a corner in the middle of a mouth barely open with a wide smile. For a strip, build that frame with `figure.mouth(head, mats, smile=1.3, width=..., open=.03, band=True)` and hand it to `render` as a frame of its own: `(those_parts, {})`.

The patch is flat by choice: its drawing takes no light and no cast shadow, as drawn eyes are kept in anime. It follows the curve of the head from the front, so it holds up from the side. The head faces -Y. The patch can be joined into the head (`bpy.ops.object.join`) after `face_control`: one mesh, and everything still works.

## In a game engine

A .glb holds the strips (unlit, with alpha), the patches and the keys of the bones. It holds no driver, so the face does not change until the engine does it. `sheet.write('fox.glb')` writes `fox.faces.json` beside the file: for each sheet the material, the number of frames, the bone's node, its translation at rest, the axis and the step. Each frame of the game:

`frame = clamp(round(dot(node.translation - rest, axis) / step), 0, frames - 1)`, then set the material's U offset to `frame / frames` (set it, do not add to one that the file has).

**Godot 4:** `scripts/face_sheets.gd` does this. Copy it into the project, add a Node with it under the imported character and set `side_file` to `fox.faces.json`. It moves the UVs of the imported material; no shader of your own. Run in 4.6 by tests/test_viewers.py. Unity, Unreal, FBX and USD were not tried.

**When the engine cannot set a UV offset per character:** use `figure.expressions()` instead, whose shape keys arrive as morph targets and need nothing; or, for drawings that no key makes, one small patch per drawing and show one at a time, which costs a patch each but works anywhere.

**Seen far off:** the patch stands .006 of the head's height off the skin, 1.4 mm on a head of 24 cm. At 10 m a 24-bit depth buffer with the near plane at 5 cm steps about 0.12 mm, so there is room for a dozen steps and Godot's reversed float depth has more. A near plane of 5 mm brings the step to 1.2 mm: there, give `patch(lift=)` more.

## What `sheet.check` says

| What you see | Why | Put it right |
|---|---|---|
| The face never changes | The driver is gone, or the sheet has no bone | `sheet.face_control` |
| Drawings that nobody asked for between two keys | The keys are not constant: the bone slides through every frame | `sheet.key` |
| A blank or cut drawing | The bone is keyed past the strip, or between two frames | `sheet.key` |
| The skin shows through the drawing, or the drawing floats from the side | The patch was moved, or the head changed under it | `sheet.patch` again, with `lift=` or `cuts=` |
| A thin line from the next drawing at an edge | A frame draws to its very edge | `sheet.strip`, which leaves a margin |
