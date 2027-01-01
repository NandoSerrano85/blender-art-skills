---
name: blender-environments
description: Build whole outdoor scenes in Blender with Python - the ground as one surface that rises behind the subject, a dense patch under the lens, layered soil, grass and rock by slope and height, things spread by rules as instances, a 1.7 m figure for size, and checks for the faults of a landscape. Use for a landscape, valley, meadow, hillside, outdoor environment, level or backdrop, and when ground looks flat, faceted or like a tile, the world ends in the picture or the horizon is bare, scattered things float or repeat, or nothing shows how big the place is. Not for growing the trees and grass themselves or a flat drawn meadow (blender-nature), nor for sky, air and water.
---

# Blender environments

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send `nodes`, `finding`, `scene`, `environment_check` in that order, each as a module:
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.

```python
import math, bpy, scene, environment_check as ec
trees = bpy.data.collections['trees']                               # yours: three or more, each tree one child collection or object, not in the scene
g = scene.ground(200, relief=3, backdrop_rise=16, near=(0, -40))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera = cam
cam.location = (0, -40, scene.height_at(0, -40, on=g) + 1.7); cam.rotation_euler.x = math.radians(90); cam.data.lens = 32
scene.scale_figure((2, -30), on=g)                                   # 1.7 m, not rendered
patch = scene.foreground_patch(cam, g)                               # set the picture size first: its cells are counted in pixels
scene.layered_ground([g, patch], [dict(name='soil', color='#5a5038'), dict(name='grass', color='#5a6b2a', grain=.18), dict(name='rock', color='#7d776c', grain=1.2, bump=.2)],
                     {'grass': dict(slope=(0, 30), noise=(9, .75)), 'rock': dict(slope=(22, 90))})
scene.scatter(trees, g, per_m2=.008, slope=(0, 25), patches=(35, .55), keep_clear_of=[(0, -15, 14), (0, -40, 0, -10, 6)], margin=3, seen_by=cam)
ec.check(cam)
```

## Order of work

References; block out (`ground`, camera, `scale_figure`) and look through the camera from then on; patch, layers, then one scatter at a time, largest first; the backdrop; light last (blender-lighting-render: `daylight`, `golden_hour`, `overcast`); `ec.check` and the art director's review. **Read `references/assembly.md` before building a whole scene**; the repository's `examples/valley.py` does it all once, realistic or drawn. What is known about composing the view: `references/learning.md`.

## Ground

- `ground(size, relief, backdrop_rise, near=(x, y))`: fine where the camera stands, coarse far off. `near` is where the camera will be; the ground there has height `at[2]`. Default relief 1.5 % and rise 8 % of the size. `level=[(x, y, r)]` keeps a place flat for a house or a pond.
- The rise behind the subject hides where the ground ends. For hills on the horizon use a backdrop (below); for sea or plain give `backdrop_rise=0` and read `ec.horizon` as a note to yourself.
- `foreground_patch(camera, ground, reach, relief, px)`: a large ground fails close to the lens. Aim the camera and set the picture size first. One patch for one view.
- `layered_ground(on, layers, masks)`: first layer under all; `slope` in degrees, `height` in metres, `noise=(metres, share)`, `paint=` an attribute you painted (a path). Loose soil slides off beyond about 35 to 40 degrees: rock there. A gentle land rarely passes 30, so start rock lower to see any.
- This makes rolling land, not mountains: there are two smooth waves and no ledge, gully or ridge, and rock on a steep slope is only colour and a few centimetres. Cliffs and peaks need a model.
- Layers stand up by `bump` on the patch (half up, half down). Stones on a rock layer need three times its `bump` in height, or they drown.
- A path: `paint_path([g, patch], smooth_line([(x, y), ...]), width=1.6)` writes the mask that `paint='path'` reads, its edge wandering in long waves.
- `height_at(x, y, on=g)` stands a camera or a hero on the ground.

## Scatter

`scatter(collection, on, count= or per_m2=, slope, height, patches, keep_clear_of, spacing, seen_by, size, upright)`: instances by rules. Each object or child collection of the collection is one piece, its origin over its foot; a tree of several objects is one child collection. `per_m2` is the density where the rules allow; `spacing`, between two middles, caps it: by default half a width, so crowns mingle; give rocks and houses their width. Sources stay where they are: do not link their collection, or hide them with the eye (`hide_set`) or by excluding the collection, never with `hide_render` or `hide_viewport`, which empties every copy. `keep_clear_of` takes an earlier scatter too (off their feet; `crowns=True` off all of them), and measures to a piece's origin. The copies are turned at random about their own axis and pressed in until no rim hangs. Stones: `bury=.25` (a share of the height), or they stand on a point. A low sun throws shadows into the picture from trees outside it: scatter a few there without `seen_by`.

- **Plants:** grow them with blender-nature (`tree.grow`, `detail=.05` to `.1` for a wood) and put each tree in its own child collection. Lawn, meadow and flowers: its `flora.cover(patch, clumps, per_m2, patch=)` on the foreground patch, `avoid=` for trunks and paths.
- **Rocks:** three or more, from the code under "Boulders, grass and light". Noise on a ball gives eggs: a boulder needs flat faces. Small ones on the patch: `on=[ground, patch]`.
- **For the picture:** thin near the hero (`keep_clear_of` a circle), leave a lane for the eye, clumps not a carpet (`patches`), trees at the frame's edge to hold it.
- Trees stop near `slope=(0, 25)` on gentle land for the picture's sake; this is taste, not botany.

## Backdrop

After the camera: `ridges(camera, ground)` puts three ranges of hills behind the ground, lit by the sun and deep enough that no sky shows under them; haze sets them apart. `picture(path, camera, distance=600, light=-90)` stands a photograph or painting there instead. A second call replaces the first. With ridges at the default distances keep the haze at `visibility=5000` or more (or bring them nearer): the shorter ranges below are for a ground without them. Far woods are crown masses scattered on a ridge. Code and choices: `references/assembly.md`.

## Boulders, grass and light

Tried on the scene above (5.3, Cycles): the boulders read as stone, no line shows where the grass ends, and the hills stand apart. A few large rocks lead the eye; many alike do not. Needs blender-modeling, blender-nature, blender-textures and blender-lighting-render on the path.

```python
import bmesh, numpy as np, build, flora, procedural, studio, air
from mathutils import Vector
def boulder(name, seed):                                             # a blob cut by nine planes: flat faces, sharp ridges, then small chips
    o = build.blob(name, [((0, 0, .28), .5), ((.34, .1, .2), .34), ((-.3, -.12, .17), .3)], voxel=.05); bm = bmesh.new(); bm.from_mesh(o.data)
    rng, mid = np.random.default_rng(seed), Vector((0, 0, .25))
    for _ in range(9):
        n = Vector(rng.normal(size=3)); n.z = abs(n.z) * .7; n.normalize(); far = max((v.co - mid).dot(n) for v in bm.verts)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=mid + n * far * rng.uniform(.62, .86), plane_no=n, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .09], cuts=2, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free(); build.roughen(o, .025, scale=5, seed=seed); build.smooth_by_angle(o, 28)
    o.data.materials.clear(); o.data.materials.append(stone); o.users_collection[0].objects.unlink(o); return o
stone = procedural.stone('boulder', color='#7c776d', dark='#4a463f', size=.6, moss=.25)
rocks = [boulder(f'rock{i}', i + 3) for i in range(4)]
big = scene.scatter(rocks, patch, count=3, size=(1.8, 2.4), spacing=2, keep_clear_of=[(0, -40, 9), (2, -30, 2)], seen_by=cam, bury=.2, name='big rocks')     # on the patch: near the lens
scene.scatter(rocks, [g, patch], count=90, size=(.3, 1), spacing=1, patches=(25, .3), keep_clear_of=[big], seen_by=cam, bury=.25, name='rocks')

grass = [flora.clump('meadow', seed=i) for i in range(4)]
flora.cover(patch, grass, per_m2=25, patch=2, contrast=.7, name='grass near')
for k, (reach, per_m2, grow) in enumerate(((55, 6, 1.1), (110, 1.5, 1.4))):     # grass that ends with the patch draws a line: two thinner rings hide it
    far = scene.foreground_patch(cam, g, reach=reach, px=14, relief=0, lift=0, name=f'far{k}'); far.hide_render = True
    flora.cover(far, [flora.clump('meadow', seed=10 + i) for i in range(3)], per_m2=per_m2, patch=4 + 3 * k, contrast=.8, size=(.7 * grow, 1.1 * grow), seed=5 + k, name=f'grass far {k}')

studio.daylight(elevation=14, azimuth=-70, expose=.8)                 # low and from the side: long shadows show the shape of the land
air.fog(visibility=1500)                                             # haze: the far hill stands behind the near trees
```

For a morning use `visibility=900`, for a hazy day 2000 to 4000. A flat, high sun is the usual reason a good landscape looks dull. Below 10 degrees this scene went dark without more `expose`.

## Air, sky and water

Not built here. Sky and sun are blender-lighting-render's, and so is air you can see: its `air.fog(visibility=)` in metres (900 a misty morning, 2000 to 4000 haze) after the light and the camera are set, `air.mist` for a bank before a row of hills. It does more for depth than anything else. Do not make it blue over a garden: tens of metres of air have no colour to see. Water belongs to its own skill.

Copies are geometry nodes, layers are procedural: before an export read the table in `references/pitfalls.md`.

## Check

`environment_check.check(cam, faces=)`: the end of the ground in the picture, a backdrop that is clipped, hidden or lost in haze, a picture that is coarse, cuts the land or is lit from the wrong side, coarse ground under the lens, copies whose source is hidden from the render, scattered things floating, buried or off the edge (pass what you placed by hand: `ec.footing([rock])`), twins side by side, things the camera never sees, faces and instances, the camera under the ground, the figure's size, patterns of absurd size. Then look: would a person take it for a place?

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
