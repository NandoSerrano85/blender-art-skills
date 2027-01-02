# Pitfalls: export

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at it in the target will.

## Size and shape

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| 100 times too large or small | Drawn in centimetres or millimetres, or FBX units read twice | Scale in Blender; `target='unity'` or `'unreal'` writes FBX for each | `export.report` |
| Collisions and particles the wrong size | A scale left on a node | Export with `export.prop`, which puts it in the points; apply it on things that move | `export.report` |
| An object turned inside out | Mirrored by a negative scale, exported raw | `export.prop` turns the faces back | eye |
| 100 times too large, a scene set to centimetres | A unit scale of 0.01, which glTF and USD writers pass by | `export.scene` converts what stands still; set the unit scale to 1 for what moves | `export.scene` |
| A prop far from its own origin | Exported where it stood in the scene | `export.prop`, not a scene export | eye |
| Lying on its back in the engine | The file's up axis and the engine's differ | Export with the target's name; check the engine's import settings | eye |

## What is missing or extra

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Scattered things are gone | The plain exporters drop geometry-nodes instances | `export.scene` makes them real | eye |
| A scale figure or a blocker arrives | Exporters write what the viewport or the whole file holds | Hide it from the render; `export.scene` leaves it out and names it | `export.scene` |
| Fewer polygons than the render | Subdivision at viewport level, a modifier off on screen, Simplify | `export.prop` takes what the render uses | eye |
| A scatter differs from the render | A node group asks "Is Viewport" | Set both branches alike | `export.scene` |
| A collision shape is missing | It is hidden from the render | Let it render for the export | `export.scene` |
| No sky light, dark shadows | No file here holds the world | Set an environment in the target | `export.scene` |
| A surface close to an area lamp is too bright | The spot that stands in is a point: on a test floor 31 % brighter at one lamp width straight below and 22 % darker aside; within 8 % at four widths | Judge near lamps in the target | eye |
| A light is gone | glTF has sun, point and spot only; or `lights="drop"` | Area lights become spots; check the count with `lights=` | `export.report` |
| An empty in a collection instance is gone | Only what is rendered is taken out of an instance | Put the empty on the object that holds the instance | `export.scene` |
| An event is missing from the events file | Its marker is outside the clip or the take, or on a thing that does not move | Move it into the frames, or key the thing | `export.scene` |
| A clip is missing | Only the current action and NLA tracks are listed | `export.report(path, clips=[...])` | `export.report` |
| A constraint does nothing | No file holds constraints | Bake to keys first | `export.scene` |
| A driven, waving or simulated thing stands still | No clip holds what drivers, modifiers and physics work out | Bake to keys or shape keys | `export.scene` |
| Hair, smoke, drawings or a point cloud are gone | No file here holds them | Convert to a mesh | `export.scene` |
| Takes in an FBX are mixed between objects | One take is written for each action on each object | `export.scene` writes one take of the scene | `export.scene` |
| A third level of children is turned and moved (Unity) | Blender's FBX exporter with "apply transform" | `export.scene` hangs deeper levels on the top one | eye |

## Looks

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| White in glTF, grey in FBX | Procedural nodes are in no file | `bake=folder` | `export.prop` |
| A picture arrives without its hue shift, ramp or mix | Only a few node set-ups are in a file | `bake=folder` | `export.scene` |
| A baked pattern is not the render's | Baked after the size went into the points | `export.scene` bakes on the thing as it stands | eye |
| Shading wrong on a stretched or mirrored thing, or in FBX | Custom normals not turned with the points; the FBX exporter's own triangles | `export.scene` turns them, cuts as Blender draws (`rig_check.cut_for_fbx`) and compares the file's normals, with the turned copies it wrote: on objects that share a mesh and are stretched unevenly, the shared normals can stay off unseen | `rig_check.normals_apart` |
| Metal or glass is paint in an FBX | The format does not carry it reliably | Set it in the engine, or write .glb | `export.scene` |
| No picture in the FBX | The picture lives only inside the .blend | Save it as a file, or bake | `export.report` |
| A picture missing beside a .gltf or .usda | The file names pictures that travel separately | Send the folder, or write .glb | `export.report` |
| A cel look arrives flat | Toon shading and ink are Blender's | Rebuild it in the engine; blender-cel-shading | `export.scene` |
| A part arrives as default white | A face with no material | Give every face one | `export.report` |
| Shading seams on a baked normal map elsewhere | No tangents stored, each reader makes its own | `export.prop` stores them when there is a normal map | eye |

## Engines and files

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A sun at half its strength in the .glb (5.1, 5.2) | After a Cycles render, Blender's exporter halves a sun that has lamp nodes | `export.scene` writes lamps without nodes | eye |
| A leaf card arrives as a solid square | No exporter follows a Mix Shader with a Transparent shader | `export.scene` hands it over as alpha | eye |
| A material is right on one copy and wrong on the next, or from below, and nothing said so | It reads the object or the place, or only one side of a thing was looked at | Read the notes; bake, or give each its own material | `export.report` |
| An FBX has no shape keys | A modifier that is applied (a Triangulate too) drops them | `rig_check.cut_for_fbx` cuts a copy of the mesh instead | `export.report` |
| Lamps 10,000 times too bright after an export of a scene in centimetres | The distances shrink with the unit scale, the watts do not | `export.scene` shrinks the watts by the square | eye |
| A mirrored lamp or camera looks the other way in the file | Taking its matrix apart turns the axes round | Turned from the way it looks and its top | eye |
| The glTF importer stops with "Iridescence Factor not found" | The file being imported into has a node group called "glTF Material Output" | Rename that group while importing | eye |
| The glTF exporter stops with a `KeyError` | Clips slid to 0 while a lamp or material has keys (seen in 5.3.1) | `export.scene` does not slide them then | `export.scene` |
| The engine refuses the file | It requires an extension the engine does not read (Draco: Godot, measured in CI; Bevy, recorded from its published source) | Export without `compress=` | `export.report` |
| Draco asked for, file not smaller | This Blender has no Draco library and wrote it plain | A full Blender, or the target's own tool | `export.prop` |
| Slow to load, over budget | Large pictures first, then triangles | Smaller `size=`; lower render subdivision | `export.report` |
| Blender stops dead now and then, often a while after an export script ran | The script kept a point of a mesh (`v = mesh.vertices[4]`, or its `v.co`) while it rendered, changed the frame or added points. Blender had put the points elsewhere, and the script wrote to the old place | Keep the mesh and the number, and ask for `mesh.vertices[4]` again each time; `export.scene` does | eye |

## Version traps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| `bpy` 5.3 writes no Draco or meshopt | The pip module ships without those libraries and only logs it | Read `required` back | `export.report` |
| Blender 5.0 cannot import an FBX that holds a light | Its importer fails on `cast_shadow` | Open such a file in 5.1 or later, or export with `lights="drop"` | eye |
| `export_apply` drops shape keys | Blender cannot apply a modifier and keep them | `export.scene` leaves modifiers of moving things off and says so | `export.scene` |
