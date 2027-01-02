# Face sheets: a drawn face that changes by swapping pictures

Two ways to move the kit's drawn face. `figure.expressions(head, mats)` gives shape keys (blender-character-modeling): the lids and the mouth move, and glTF and FBX carry them as morph targets. A face sheet swaps whole drawings, as anime does: a strip of frames, a thin patch on the face that shows one of them, and a bone that picks it. Use a sheet for drawings that no shape key makes (spirals for dizzy eyes, a painted mouth); use shape keys when the engine should need nothing special.

```python
import sheet, motion as m
eyes = sheet.render(eye_parts, [{}, {'blink.L': 1, 'blink.R': 1}], '/tmp/eyes.png')   # drawn parts from figure.expressions, then remove them
eyes = sheet.strip(['open.png', 'shut.png'], '/tmp/eyes.png')                          # or your own pictures: one size, transparent ground
patch = sheet.patch(head.mesh, eyes, name='eyes')                                      # with strip(): box=(x0, z0, x1, z1) in the world
sheet.face_control(r, patch)                                                           # bone 'eyes frame' under 'head' (bone=), in the collection 'face'
sheet.key(r, 'eyes', {1: 0, 9: 1, 11: 0}, loop=24)                                     # held, on twos, first drawing again at the end
sheet.check()
```

Eyes and mouth are two sheets with two bones. The head faces -Y. The patch can be joined into the head (`bpy.ops.object.join`) after `face_control`: one mesh, and everything still works.

## In a game engine

A .glb holds the strips (unlit, with alpha), the patches and the keys of the bones. It holds no driver, so the face does not change until the engine does it. `sheet.write('fox.glb')` writes `fox.faces.json` beside the file: for each sheet the material, the number of frames, the bone's node, its translation at rest, the axis and the step. Each frame of the game:

`frame = clamp(round(dot(node.translation - rest, axis) / step), 0, frames - 1)`, then set the material's U offset to `frame / frames` (set it, do not add to one that the file has).

No engine was run; the formula was checked against the keys read back from the .glb. FBX and USD were not tested.

## What `sheet.check` says

| What you see | Why | Put it right |
|---|---|---|
| The face never changes | The driver is gone, or the sheet has no bone | `sheet.face_control` |
| Drawings that nobody asked for between two keys | The keys are not constant: the bone slides through every frame | `sheet.key` |
| A blank or cut drawing | The bone is keyed past the strip, or between two frames | `sheet.key` |
| The skin shows through the drawing, or the drawing floats from the side | The patch was moved, or the head changed under it | `sheet.patch` again, with `lift=` or `cuts=` |
| A thin line from the next drawing at an edge | A frame draws to its very edge | `sheet.strip`, which leaves a margin |
