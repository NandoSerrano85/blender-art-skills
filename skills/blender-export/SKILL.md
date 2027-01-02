---
name: blender-export
description: Hand a Blender prop or a whole scene to another program - glTF for the web, three.js, Godot and Bevy, FBX for Unity and Unreal, USD - with what the render shows and nothing else, scale applied, scatters and instances as shared meshes, procedural materials baked when asked, and a report that reads the written file back and names what was lost. Use to export, convert or ship a model, level or scene to a game engine, web page or another 3D program, and when an exported file arrives the wrong size, turned, white or grey, without its lights or scattered things, or an engine refuses it. Not for exporting a rigged character's clips (blender-character-animation), nor for rendering pictures or videos.
---

# Blender export

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send `finding`, `gamedata`, `leaving`, `look`, `rig_check`, `compare`, `export` in that order, each as a module:
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.

```python
import bpy, export
export.prop(bpy.data.objects['crate'], 'out/crate.glb', bake='out/textures')     # the object and its children, its origin at the file's origin
r = export.scene('out/yard.glb', target='godot')                                   # everything a render would show, where it stands
r = export.report('out/yard.glb', target='bevy', size=(12, 9, 3), lights=2)        # any .glb, .gltf, .fbx, .usda: what is really in it
for note in r['notes']: print(note.severity, note)
```

From a terminal: `blender -b -P export.py -- yard.glb godot` reads a file; `blender -b scene.blend -P export.py` tries the open scene and reports what a hand-over would lose. `--json out.json` writes the findings.

## Order of work

1. **Ask where it goes.** The target sets the format and the budgets: `web`, `three`, `godot`, `bevy` (.glb, .gltf), `unity`, `unreal` (.fbx), `usd` (.usda).
2. **Make it ready:** real size in metres (a prop for a game has its origin where it should turn and stand), a UV map or `bake=`, every material on something a file can hold.
3. **Export** with `export.prop` or `export.scene`. The scene is left as it was (changes not keyed yet included), and a person's files are safe, see below.
4. **Read the notes.** `must fix` means the file is wrong whatever was meant. Then open the file in the target and look: nothing here was run in Unity, Unreal or Bevy, and what is said of them is recorded from others (marked R in the research note of the repository).

## Files that are already there

Nothing is deleted, and a file is written over only when an earlier export wrote it and it has not been changed since; the look file is held to the same, and a picture that another .gltf or .usda of the folder shows is not changed under it. The export keeps that record in a hidden file beside the target (`.yard.glb.export.json`; for `bake=` folders `.bake.export.json`). Any other file in the way, the target itself included, stops the export with its name: choose another name or folder, or move the file. A target that is a folder or a link is refused. A bake never writes over a picture that no export wrote, or one that a picture of the scene reads: it takes another name and says so. An interrupted export can leave a hidden `.export-...` folder with the files of before in `old/`; the next export names it.

## What goes out

- `web`, `three`, `godot` and `bevy` write **the same bytes**. They differ in budgets, in what is refused (`compress=`, `instancing=`) and in the notes.
- Only what a render shows. Hidden with the eye or in the viewport is still rendered, so it is written; hidden from the render (the scale figure) is left out and named.
- Modifiers as the **render** uses them (on or off, level, Simplify). Geometry-nodes scatters and collection instances become nodes that share one mesh (unevenly scaled copies cannot, and are counted in a note), with the lamps inside them. `instancing=True` writes `EXT_mesh_gpu_instancing` (web, three).
- Scale, shear and mirroring go into the points, so no node is scaled.
- Particles are written in full also when the viewport shows a part of them, curves and metaballs at their render resolution, and an instancer that the render does not show is left out.
- Lamps and cameras are converted with the unit scale (watts, sizes, clip distances), and look where they look in the scene, mirrored or not.
- Things that move (keys, drivers, NLA, constraints on something that moves, shape keys, physics) and what is parented with them go out as they are, and an unapplied scale on them is a must fix. What changes over a few sampled frames with no clip or shape key to hold it (a driver, a wave, a moving boolean cutter, an animated instance source, a simulation) is a must fix: bake it to keys first. Only those few frames are looked at: a blink or a flash between them is missed, so drivers are named even when the samples agree. Clips that start at different times keep their times. Shape keys are written, to FBX too. An FBX holds one take of the scene's frames, without the action names; a USD holds no movement. A **rigged character** belongs to `motion.export_gltf` or `motion.export_fbx` of blender-character-animation.
- **Not carried, each named as a must fix:** hair curves and particle hair, volumes, grease pencil, point clouds, camera shift (glTF and FBX).
- For Unity (`.fbx`, nothing moving), parents deeper than two levels are hung on the top one: Blender's FBX exporter places a third level wrong there.
- Lights: sun and point strengths in glTF units (1 W of sun is 683 lux, 100 W of point is 5435 cd); an area light is written to glTF as a wide spot (too bright close by, see pitfalls); the world is not in any of the files. `lights='drop'` leaves them out.

## Materials

What travels: plain values; a picture on the UV map (moved by a Mapping node or not); a colour attribute; a normal map; one channel of a picture; a multiplication by a plain value. A leaf card (Principled and a plain Transparent shader in a Mix Shader) is handed over as alpha. Anything else on the way to the surface is lost: pass `bake=folder` (needs blender-textures beside this skill; `size=` pixels). A cel material is not baked, because a bake paints one moment of the light into it. Beside a .glb or .gltf a look file (`yard.look.json`, as `motion.export_gltf` writes it) holds its colours and outlines for the engine to rebuild (blender-cel-shading, its look-file reference), and outline modifiers are left out of the mesh. An FBX takes only pictures that are files on disk, and does not carry metal or glass reliably.

**The export looks at what it wrote** (`check=True`, the default): the file is opened again and the faces of each material are rendered small beside the same faces of the scene, filling the picture, from the side they look to and from behind. A rigged mesh is compared as it is bound. A material that looks different is a must fix, whatever the cause. One that looks the same is not, even if it has a node no file holds; that is then a plain note. This does not hold for a material that reads the object, the place, an instance or an attribute (Object Info, Geometry, Generated): what one mesh shows says nothing of the next, so the node list keeps its must fix.

What it could not see or compare it names, and there the notes go by the node list, which is less sure: faces that never come into view, more than 3,000 things, over a minute of rendering, or `check=False`. It also does not see what does not show in that light (a sheen at a grazing angle, light through skin), a difference smaller than a few hundredths, or a second mesh of the same materials and modifiers with other UVs. A picture the other way round in a leaf card (Principled first, Transparent second) is not carried.

## Sockets, events and properties

An empty goes out as a node where it stands, under its parent: a socket on a prop. Every custom property of what is written goes with its node. Pose markers of a thing that moves (`motion.event` of blender-character-animation, or by hand) are written beside the file as `<name>.events.json` in seconds from the clip's start, and beside an FBX as `<name>.fbx.events.json`, where they count from the first frame of the scene's one take; in a .glb they are on the clip's own clock, as its keys are. In Godot, set the import's animation FPS to the scene's and the AnimationPlayer's Optimizer off, or moving things are off their places. The report lists `sockets`, `properties` and `events` and names what was in the scene and is not in the file. A .usda holds no events. A character's sockets belong to `motion.export_gltf`.

## Sizes and budgets

Numbers are metres and Z up in `report`, whatever the file's axes. A file that is cut off, empty or missing its `.bin` is a must fix. `size=` checks the measure you meant. `budget=(triangles, picture side, megabytes)` replaces the defaults, which are house values. Web: `compress='draco'` where the reader has a decoder; check `required` in the report, because a Blender without the Draco library writes the file plain.

## How long it takes

Measured on 5.3 with linked copies of a box, in seconds, with `check=False` in brackets: 1,000 things 6 (1), 2,900 things 18 (4), 2,900 with a mesh each 124 (23). The time grows faster than the count: 8,000 take 24, and over 3,000 nothing is compared.

## Not here

Levels of detail and collision shapes. USD is written as text `.usda`; `.usdz` is not.

## Check

`export.report(path, target)` reads the file, not the scene: triangles, size, materials and how they arrive, picture sizes, scale left on nodes, clips, lights, required extensions the target cannot read, and budgets.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
