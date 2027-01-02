---
name: blender-modeling
description: Model props, furniture, food, vehicles, potted plants, shrubs, rocks, low-poly animals and whole sets in Blender with Python so that they look made rather than generated - rounded edges, believable construction, clean topology, natural variation, tidy modifier stacks. Comes with tested builders (lathe, tube, rounded box, fused clay, cloth rings, leaves, scatter, booleans) and a mesh checker. Use whenever something must be modelled or fixed in Blender, when a model looks blocky, faceted, lumpy or fake, or when geometry must be ready for games, animation or 3D printing. For people and lifelike creatures use blender-character-modeling, for houses and rooms blender-architecture.
---

# Blender modeling

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

## Think in how it is made

Before writing code, say how the real object is made, then use the matching builder. The construction gives the right edges, seams and thicknesses for free.

| Real making | Builder in `scripts/build.py` | Examples |
|---|---|---|
| Turned or thrown | `lathe(name, [(radius, height), ...])` | cups, plates, bottles, lamps, columns, wheels, cakes |
| Cut and planed | `box(name, size, at, round=)`, then `cut(a, b)` | furniture, crates, walls, books |
| Bent or drawn out | `tube(name, points, radii, flat=, face=)` | handles, cables, stems, straps, forks, piping |
| Pressed or grown | `blob(name, [(centre, radius), ...])` | dough, rocks, animals, clouds, bodies |
| Sewn or hung | `cloth_ring(name, [(height, radius), ...])` | skirts, curtains, tablecloths |
| Tufted: wool, fur, down | `pompom(name, radius, count=)`, `tufts(obj, length, lean=, where=, stray=, trim=)`, `round_tufts(it)` to bake from | bobbles, fur hems, wings, rugs |
| Leaf, petal, feather | `leaf(name, length, width, bend=, cup=)` | plants, flowers |
| Assembled | separate parts, then `group(name, parts)` | nearly everything |
| Low poly, to a triangle budget | `lowpoly.from_side_outline`, `limb`, `shell`: read `references/low-poly.md` first | game animals, mascots, flat-shaded props |

Keep things that are separate in life as separate objects: a lid, a wheel, a button. It gives true gaps and shadows, lets each part move, and keeps every edit small.

`review` is in blender-art-director: add its `scripts` folder to the path as well. Not installed? Skip that look, or render the view yourself.

```python
import sys; sys.path.insert(0, '<this skill>/scripts')
import build as b, mesh_check
mug  = b.lathe('mug', [(0,.004),(.030,.004),(.032,0),(.036,0),(.040,.006),(.041,.085),(.0405,.088),(.038,.086),(.0375,.012),(0,.010)], wobble=.004)
grip = b.tube('grip', [(.039,0,.070),(.062,0,.072),(.070,0,.048),(.060,0,.026),(.040,0,.022)], [.006,.005,.005,.005,.006], flat=.7, face=(0,0,1))
b.group('mug group', [mug, grip]);  mesh_check.check()
```

Notice the profile: a foot ring, a wall with thickness, a rounded lip, an inside. A profile that is a single line makes a paper cup.

## Rules that repay themselves

- **Metres.** A mug is 0.09 tall, a chair seat 0.45, a door 2.0. Then bevel widths can be judged: 1 to 2 mm on furniture, 0.3 on metal, 5 on stone.
- **Bevel, then smooth by angle.** `bevel()` adds weighted normals, so flat faces stay flat and only the edge turns. Three segments are plenty.
- **Order of modifiers:** mirror, solidify, boolean, bevel, subdivision, then deformers. A bevel before a boolean leaves the cut razor sharp. Apply scale before bevelling, or its width will differ along each axis.
- **Subdivision is not detail.** Each level makes four times the faces. One in the viewport and two in the render is the usual limit. Hold edges with creases or a bevel, not with more levels.
- **Give round things enough sides:** 32 for a button, 64 for a mug, 96 or more when its outline fills the frame. Faceted outlines are visible even where shading is smooth.
- **Topology follows its purpose.** Flat rigid parts may have large n-gons. Anything that bends or is subdivided wants quads running along the form. Shape first; polygons are not the art.
- **Variation from a seed:** `wobble` on turned things, `roughen` at half to two percent of the size, `scatter` with a scale range and a tilt. Every random choice takes a seed, so the piece can be rebuilt. Look at a scatter in clay before materials hide it (with a camera set, see Check): `review.clay()` shows its density and gaps, `review.clay(scatter=False)` the bare ground (it takes out what comes ten or more times).
- **Booleans** need two closed shapes, and a cutter that passes right through, not flush with the face.
- **Node groups that ship with Blender** (Scatter on Surface, Curve to Tube, the hair groups) change between Blender 5 releases. Load one with `bundled(name)` and set its inputs with `set_input(modifier, value, 'New Name', 'Old Name')`, never by identifier; a wrong type, a doubled name or an unknown menu choice is an error. Then ask `ignored_inputs(modifier)`: a setting the group does not read does nothing and raises nothing. Keyframes and drivers take `input_path(modifier, name)`.

`references/recipes.md` has worked constructions for wood, stone, food, foliage and architecture, and what to change for games and for 3D printing.

## A model from outside

A downloaded, generated or exported model arrives at the wrong size, turned, in pieces and with materials nobody would make by hand. Measure it before anything else touches it; never judge it by eye.

```python
import intake
objs = intake.load('house.obj')                    # FBX, OBJ, STL, PLY, glTF, USD, Alembic, .blend. Collada is gone in Blender 5: the error says what to do
intake.report(objs, size=(6, 15))                  # size: the range in metres its largest side should be in. Names the unit it was drawn in
done, left = intake.clean(objs, size=(6, 15), ground=True)     # the safe repairs, each one listed; `left` is what a person must decide
```

`clean` scales by the unit, applies turn and scale, merges doubled points, turns faces the same way piece by piece, merges copied materials and removes leaf bones. A closed piece that lies whole inside another (some generated models hold them) is named with its size and left the way it faces: `inside='hollow'` turns it into the wall of a hollow, `inside='remove'` deletes it for a game or a picture. A skin that faces inward with something solid in it, or that has a camera in it, may be a room or a sky dome: `clean` leaves it with all that stands in it and says so. A room whose skin faces outward, with no camera in it, looks like any other shell and is emptied: keep `remove` for props. It leaves and reports what a script must not decide: anything animated or read from a cache (Alembic and USD bring motion that way), shape keys, two-sided cards (leaves and hair drawn back to back), parts that only touch, an open sheet whose faces agree, a point cloud, missing or poor pictures, the file's own normals, two objects in one place. It keeps every mesh as it arrived (`<mesh>.as_imported`), which doubles the mesh data: call `intake.discard()` once the result is accepted. The rules were tried on files from Maya, 3ds Max, MilkShape, LightWave, MeshLab, Pixar's USD library and trimesh as well as Blender's own; a file from anything else may carry what no rule looks for, so read the report as what was found. Work on what it returns, and write down where the model came from and its licence.

## Check

```python
import mesh_check
mesh_check.check(objs, expect_size=(0.05, 0.3))   # each object: holes, flipped faces, doubles, scale, shading, modifier order, faces that will pinch, size in metres
mesh_check.check([box], closed=True)               # for what is meant to be solid: a hole is then a must fix, not a note
mesh_check.check(objs, budget=1500)                # triangles as an engine gets them; over it, the parts that cost most are named
mesh_check.contact(objs)                           # parts that float instead of touching another part or the ground
mesh_check.layers([body, trousers, shirt])         # skin or cloth through a layer over it, innermost first, faces outward: how many points, how far, where
mesh_check.printable(obj, wall='resin')            # for 3D printing: one closed skin, wall thickness and where, overhangs
mesh_check.self_hits(obj)                          # a skin that passes through itself, doubled faces, shells inside out
mesh_check.hero(parts)                             # the main asset: see below
```

Each note names the fault and the cure. Open edges are right for a leaf or a sheet and wrong for a bottle. Then look at a clay render, with a camera set (`studio.camera(objs)` of blender-lighting-render, its `scripts` folder on the path too): `review.clay()` of blender-art-director. Numbers do not see an ugly curve.

## The main asset

A hero (the thing a game, a shop page or a picture is about) is built of **parts**, not extruded from one block: what is separate in life is its own named object with its own material, and where two parts meet there is a bevel, a crease or a gap. `mesh_check.hero` asks for that, for at least 95 % quads, and for 5,000 to 25,000 faces in all. Ordinary props are not held to it; `obj['hero']` marks what is.

```python
parts = build.split(model)                         # a joined model: one object per material and loose piece. One seamless skin stays one: give its parts materials first
low = quads.remesh(part, 6000)                     # clean quads over any detailed part (not for a body that bends: figure.retopo knows its joints)
quads.fit(low, part)                               # what the light mesh misses. blender-textures: uv_bake.bake_hero_asset does all of this and bakes the detail
got = quads.skin(sculpt, 6000)                     # a sculpt, scan or generated model to one quad skin; read got['notes']: what it lost. symmetric=True: a sculpt with equal sides
quads.compare(got['low'], sculpt)                  # distance both ways, in mm and % of the size: a lost ear is noticed
mesh_check.retopology(got['low'], rig)             # for a retopology only: quads, poles on creases and joints, hard corners, the middle line
```

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
