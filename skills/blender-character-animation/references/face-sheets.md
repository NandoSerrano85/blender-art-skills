# Face sheets: a drawn face that changes by swapping pictures

Two ways to move the kit's drawn face. `figure.expressions(head, mats)` gives shape keys (blender-character-modeling): the lids and the mouth move, and glTF and FBX carry them as morph targets. A face sheet swaps whole drawings, as anime does: a strip of frames, a thin patch on the face that shows one of them, and a bone that picks it. A sheet is the cheap way for small and far figures; a close anime eye with a real opening and lids is a model, not a sheet (issue 131). Use a sheet for drawings that no shape key makes (spirals for dizzy eyes, a painted mouth); use shape keys when the engine should need nothing special.

The drawn face of the kit, from shape keys to two sheets (`head` is a `figure.Head`, `mats` the flat materials of `figure.expressions`, `r` a rig with a bone `head` that the head mesh is bound to):

```python
import figure, sheet, motion as m
parts = figure.expressions(head, mats)
eyes = [o for o in parts if not o.name.startswith(('mouth', 'tongue', 'lip', 'crease'))]; lips = [o for o in parts if o not in eyes]
looks = sheet.render(eyes, [{}, {'blink.L': 1, 'blink.R': 1}], '/tmp/eyes.png', size=384)
shapes = sheet.render(lips, [{}, {'open': 1}, {'round': 1}], '/tmp/mouth.png', size=160)
for o in parts:
    if o != head.mesh: bpy.data.objects.remove(o)                           # the sheets take their place; never the head
for strip, name in ((looks, 'eyes'), (shapes, 'mouth')):
    sheet.face_control(r, sheet.patch(head.mesh, strip, name=name))         # bones 'eyes frame' and 'mouth frame' under 'head' (bone=)
m.clip(r, 'talk')
sheet.key(r, 'eyes', {1: 'rest', 9: 'blink.L+blink.R', 11: 'rest'}, loop=24)  # held, on twos, first drawing again at the end
sheet.key(r, 'mouth', {1: 0, 5: 1, 13: 2, 19: 0}, loop=24)                  # by number or by word
sheet.check()
```

Eyes on a head come from a sheet or from `eye_set`, not both: an eye sheet laid over sockets falls into them. With your own pictures: `sheet.strip(['open.png', 'shut.png'], '/tmp/eyes.png')` (one size, transparent ground), then `sheet.patch(head.mesh, strip, box=(x0, z0, x1, z1))`, the place on the face in the world. `loop=` first clears the keys that the bone had in the loop's range; without it, keys are added. The bones stand in a column above the head, in the collection `face`, and slide sideways. They carry no skin: `bind_auto` leaves them out. A frame's word is the picture's file name, so give pictures different names. The patch holds its own copy of the strip and is cut to it: after a changed strip, lay a new patch. An outline (`toon.ink`, `ink_mesh`) may be on the head before or after. All frames lie in one row: 24 frames of 512 pixels are too wide for any device, and many phones stop at 4096.

Eyes and mouth are two sheets with two bones. Frames have words, the same as the shape keys of `expressions()` (`rest`, `blink.L+blink.R`, `open`), so `sheet.key` takes a word or a number, and a face can be moved over between keys and sheets (issue 46).

**A wink and a look aside.** One strip for both eyes: a wink is a frame of its own (`{'blink.L': 1}`), and so is each direction of a glance (`sheet.render(eyes, [{}, (eyes_built_with_look, {})], ...)`). Two strips (`eye.L`, `eye.R`, each with its own bone) let each eye wink and glance by itself, at twice the keys.

**A smile in a strip.** `expressions()` shows a corner in the middle of a mouth barely open with a wide smile. For a strip, build that frame with `figure.mouth(head, mats, smile=1.3, width=..., open=.03, band=True)` and hand it to `render` as a frame of its own: `(those_parts, {})`.

The patch is flat by choice: its drawing takes no light and no cast shadow, as drawn eyes are kept in anime. It follows the curve of the head from the front, so it holds up from the side. The head faces -Y. The patch can be joined into the head (`bpy.ops.object.join`) after `face_control`: one mesh, and everything still works.

## In a game engine

A .glb holds the strips (unlit, with alpha), the patches and the bones. It holds no driver, and it holds the bones' keys as samples that slide from one drawing to the next, through drawings nobody keyed. So do not read the frame off the bone while a clip plays. `sheet.write('fox.glb', r)` writes `fox.faces.json` beside the file: for each sheet the material, the number of frames, and for each clip its keys as `[seconds from the start of the clip, frame]` (a clip with no face keys has an empty list). Each frame of the game, show the frame of the last key at or before the clip's time: set the material's U offset to `frame / frames` (set it, do not add to one that the file has). In a crossfade, take the clip that is being faded to. In a clip with an empty list, hold the drawing that is showing.

To pose a face by hand in the engine: `frame = clamp(round(dot(node.translation - rest, axis) / step), 0, frames - 1)`, with `node`, `rest`, `axis` and `step` from the same file.

**Godot 4:** `scripts/face_sheets.gd` does both. Copy it into the project, add a Node with it under the imported character and set `side_file` to `fox.faces.json`. It finds the AnimationPlayer itself; with a stopped player (or `player = null`) it reads the bone, and a clip with no face keys holds the last drawing. It knows the names Godot gives imported clips (`talk_loop` arrives as `talk`), and warns once of a clip that is not in the side file: write the file again after adding one. It moves the UVs of the imported material, with no shader of your own. Run in 4.6 by tests/test_viewers.py. An AnimationTree was not tried: set `player = null` there and drive the bone, knowing it slides between keys. Unity, Unreal, FBX and USD were not tried.

**When the engine cannot set a UV offset per character:** use `figure.expressions()` instead, whose shape keys arrive as morph targets and need nothing; or, for drawings that no key makes, one small patch per drawing and show one at a time, which costs a patch each but works anywhere.

**Texture compression:** with VRAM compression on the imported strip, small colours such as the iris fade when the face is about 30 pixels high. Keep the strip lossless.

**Seen far off:** the patch stands .006 of the head's height off the skin, 1.4 mm on a head of 24 cm. At 10 m a 24-bit depth buffer with the near plane at 5 cm steps about 0.12 mm, so there is room for a dozen steps and Godot's reversed float depth has more. A near plane of 5 mm brings the step to 1.2 mm: there, give `patch(lift=)` more.

## What `sheet.check` says

| What you see | Why | Put it right |
|---|---|---|
| The face never changes | The driver is gone, muted, changed, or a bone was renamed (Blender 5.3 then stops its driver) | `sheet.face_control(rig, patch)` again |
| Drawings that nobody asked for between two keys | The keys are not constant: the bone slides through every frame | `sheet.key` |
| The first or last drawing where another was meant, or the drawing next to it | The bone is keyed past the strip or between two frames, or can be dragged there | `sheet.key`; the limit again |
| An engine draws nothing, or another part of the picture | The sheet's UV map is not the first of its mesh: a join with a head that gained a map | Give both maps one name before the join |
| A copy of the figure shows the first figure's face | Shift+D keeps one material for both | `sheet.face_control(rig_copy, patch_copy)` |
| Part of a drawing is gone | The strip was changed after the patch was cut to it | `sheet.patch` again |
| The skin moves when the drawing changes | Skin or hair has weight on the control bone | Remove that vertex group |
| An engine draws nothing | The strip is wider than its graphics card takes | Smaller or fewer frames in one strip |
| The face stays behind when the head turns | The patch lost its armature | Give it the modifier again |
| The skin shows through the drawing, or the drawing floats from the side | The patch was moved, or the head changed under it | `sheet.patch` again, with `lift=` or `cuts=` |
| A thin line from the next drawing at an edge | A frame draws to its very edge | `sheet.strip`, which leaves a margin |
