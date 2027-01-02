# Putting a landscape together

The order of work for one outdoor picture, tied to the loop of blender-art-director: finish each step over the whole picture, render through the camera, fix the worst fault, go on.

## The order

| Step (director's loop) | What to do here | Call | Look for |
|---|---|---|---|
| 1. Brief | Three lines: the place, where one stands, what the eye goes to; realistic or drawn | | one look, not both |
| 2. References | Three or four pictures of such a place: where the horizon sits, what is near, middle and far | | ratios and three colours |
| 3. Blockout | Picture size, ground, camera at 1.7 m, figure, the big masses | `ground`, `height_at`, `scale_figure` | interesting as grey lumps |
| 4. Forms | Patch, layers, the way into the picture (a painted path), then one scatter at a time, largest first | `foreground_patch`, `layered_ground`, `scatter`, `flora.cover` | clumps and gaps, a clear lane |
| 4. Backdrop | Close the horizon: ridges or a picture, woods on the first ridge and along the crest of the ground | `ridges`, `picture`, `scatter` | three distances, each paler |
| 5. Light with materials | Sun low and from the side, then haze | `studio.daylight` or `toon.light`, `air.fog` | long shadows, far paler than near |
| 6. Review | Checks first, then the sheet, then your own eyes at full size and small | `environment_check.check`, `review.sheet` | the three worst faults |
| 7. Deliver | The picture, the .blend, and what was not checked | | |

On the review sheet of a landscape everything is subject, so "the subject touches the frame" and "fills 83 %" are no faults here. A must fix is one.

## The backdrop

A ground of a few hundred metres ends far short of the horizon. Close it with one of these, after the camera is set:

- **Ridges**: `scene.ridges(camera, ground, distances=, above=, color=)`: real land, lit by the sun, that goes down far enough that no sky shows under it. `above` is how many degrees each crest stands over the ground's skyline, each farther one higher; `peak=(.7, 1.8)` raises one summit on the farthest, so that the range is no row of even humps; at 32 mm a degree is about 1/35 of the picture's height. Haze separates them (`air.fog`, 5000 to 8000 m: at 2000 the third range is gone); drawn, give each a paler and bluer flat colour instead.
- **Woods**: a tree at 400 m is its outline. Grow it with blender-nature, replace the leaves with bare crown masses (`drawn.crown(t, material, edge=0)`: a few thousand faces) and scatter it on a ridge. Use three or more kinds and heights, in patches, or it reads as a fence of one cone.
- **A picture**: `scene.picture(path, camera, distance=, light=)`: a photograph or painting on an unlit plane. Take one whose horizon is level (`horizon=` says where it is) and whose light comes from the side your sun comes from (`light=`: 0 ahead, 90 right, -90 left, 180 behind; `studio.daylight` counts the other way round, so for a camera that looks along +Y `light = 180 - azimuth`). Use the Standard view transform, or AgX greys it (white comes out 197 of 255). Where the image is see-through the sky of the world shows. It carries its own haze, so keep the fog long.

```python
import bpy, scene, air, tree, drawn, environment_check as ec            # a scene with a ground `g` and a camera `cam`
behind = scene.ridges(cam, g)
green = bpy.data.materials.new('far green'); green.diffuse_color = (.03, .06, .02, 1)
next(n for n in green.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.03, .06, .02, 1)
woods = bpy.data.collections.new('far kinds')
for i, (kind, high) in enumerate((('spruce', 10), ('spruce', 13), ('beech', 9))):
    one = bpy.data.collections.new(f'far {i}'); woods.children.link(one)
    t = tree.grow(kind, height=high, seed=i + 2, detail=.02, collection=one); drawn.crown(t, green, edge=0)
    t.wood.data.materials.clear(); t.wood.data.materials.append(green)
scene.scatter(woods, behind[0], count=400, patches=(90, .45), spacing=5, size=(.6, 1.2), seen_by=cam, name='far woods')
air.fog(visibility=7000)
ec.check(cam)
```

A shore or a plain (code below): make the ground with `backdrop_rise=0`, lay a flat plane at a height under the land for the sea, and put far land behind it with ridges from 1500 m and `above` under 1.5. The open horizon is then meant: leave what the check says of it.

## The drawn ground and its path

Drawn, the ground keeps the masks of the layered one and gets one flat colour for each (`layers=` of `toon.toon`, blender-cel-shading). A layer of painted patches keeps a field from being one green.

```python
import scene, toon                                                   # a scene with a camera `cam` and a ground `g`
patch = scene.foreground_patch(cam, g)
way = scene.smooth_line([(2, -74), (0, -60), (4, -45), (-2, -30), (1, -15)])
scene.paint_path([g, patch], way, width=1.6)
colours = {'soil': '#9c8a55', 'grass': '#7fae45', 'patches': '#71a23e', 'path': '#e2c98c'}
scene.layered_ground([g, patch], [dict(name=n, color=c) for n, c in colours.items()],
                     {'grass': dict(slope=(0, 30), noise=(11, 1.0)), 'patches': dict(slope=(0, 30), noise=(6, .4)), 'path': dict(paint='path', slope=(0, 40))})
land = toon.toon('drawn land', colours['soil'], layers=[('mask.' + n, colours[n]) for n in ('grass', 'patches', 'path')], cast=True, at=.1)
for o in (g, patch): o.data.materials.clear(); o.data.materials.append(land)
```

Then `toon.light(direction, cast=True)` for the sun and `toon.setup(size)` for the Standard view and Eevee.

For that shore, with a camera `cam` and a ground `g` made with `backdrop_rise=0`:

```python
import bpy, scene
bpy.ops.mesh.primitive_plane_add(size=8000, location=(0, 0, -1.0))
sea = bpy.context.object; sea.name = 'sea'
water = bpy.data.materials.new('water'); b = next(n for n in water.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
b.inputs['Base Color'].default_value = (.02, .08, .1, 1); b.inputs['Roughness'].default_value = .12; sea.data.materials.append(water)
scene.ridges(cam, g, distances=(1500, 2400, 3600), above=(.4, .8, 1.2))
```

## The whole of it in one script

`examples/valley.py` in the repository follows the order above and builds a valley twice over from the same steps (it uses five skills at once, so it is an example and not part of this one):

```
python examples/valley.py real valley.png       # Cycles, real materials, haze
python examples/valley.py cel drawn.png         # Eevee, flat colours, painted sky and clouds, lines on the boulders and framing trunks
```

As a module, `valley.build(look, **settings)` takes every key of `valley.LOOKS`: `sun=(elevation, azimuth)`, `visibility`, `grass` and `flowers` per square metre, `trees`, `meadow` (share of the gentle ground that is grass), `colors`, `ridges`, `above`.

What differs in the drawn look: one flat colour and one shadow tone for each layer (the same masks), painted patches so the field is not one green; crowns as drawn masses; lines on the things nearest (the boulders and the trunks that frame); no haze, the distance is in the colours; `Standard` view transform.

## Composition

Little of this is measured (`learning.md`). What the valley does: the path starts at the feet and leaves the lower edge off centre; one near tree frames a side; the large stones sit on a third, in sizes of large, middle and small, never in a row; the horizon lies above the middle; near, middle and far each hold something. Judge it small and grey.
