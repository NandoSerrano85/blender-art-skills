---
name: blender-cel-shading
description: Make 2D-looking art with Blender - anime, cel shading, toon, comic, manga, flat illustration - with clean two-tone shadows, hue-shifted shadow colours, controllable ink outlines and inner lines, hair highlight bands, cast shadows, painted skies and clouds, hatching and halftone. Uses the methods that game studios use to make 3D models read as drawings. Use whenever someone asks for cel shaded, cell shaded, toon, anime, manga, Ghibli-like, Genshin-like, comic, flat or hand-drawn looking 3D, NPR, outlines, or 2D sprites rendered from 3D, and when a toon render looks like cheap plastic.
---

# Blender cel shading

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

`review` is in blender-art-director: add its `scripts` folder to the path as well. Not installed? Skip that look, or render the view yourself.

```python
import toon as t
t.setup((1200, 1500));  t.light((-.6, -.6, .6), cast=True)                     # Eevee, exact colours, one light direction for the picture
skin = t.toon('skin', '#ffe0cc', shadow='#f0a9a3', cast=True)
hair = t.toon('hair', '#2f9c95', shadow='#1f5f7d', rim=.5, band=(.74, .045, '#86dccb'))
obj.data.materials.append(skin);  t.ink(obj, t.px(3, obj));  t.creases(obj, t.px(2, obj))
t.sky('#4aa5e6', '#fbeed9');  t.cloud('cloud', (-8, 40, 9), 4, haze='#cfe6f3')
```

The materials need **Eevee**. Cycles ignores cast shadows on them.

## Why toon renders look cheap, and what to do

A drawing is a set of decisions. A computer shades everything the same way, evenly, everywhere. Take the decisions back:

1. **Choose the shadow colour.** Not a darker version of the base: shift its hue (skin toward rose, green toward teal, yellow toward orange, white toward lavender) and keep it saturated. `toon` does this by itself. On a figure say what each part is made of, `toon(kind='skin' | 'cloth' | 'gear' | 'hair')`: skin stays rosy, warm paints stay warm, white and off-white cloth goes a cool grey violet (a cream stays warm) and black cloth deep blue, all with one hard step, and cloth is capped just under the brightest white (`ceiling=`; `lift=` lightens the shade that faces you). Set `shadow=` where you know better.
2. **Simplify the shadow shape.** One clean edge across a form. If small bumps break it into crumbs, smooth the *normals*, not the mesh: `round_normals(obj, amount=.6)` shades a face or a tree crown as if it were a ball. This is the biggest single improvement for faces.
3. **Aim the light for the drawing,** not for physics. One direction per character, turned until the shadow flatters it. From the front and above, slightly to a side, suits most faces. Give a character its own light with `light(..., name=)` and `toon(..., light=)`.
4. **Paint light and shade where they belong.** `paint(obj, value)` with `toon(paint='shade')` keeps the neck, the hollow of an ear or the underside of a fringe in shadow whatever the lamp does. Before you judge the toon render, look at the painted map alone: `review.mask(obj, 'shade')` of blender-art-director (black stays in shadow, mid grey is left to the lamp, white stays lit; what `contact` works out is not in it).
5. **Two tones, seldom three.** A `deep` tone only in large dark places. `soft` near 0.01 is a cel; 0.1 and above turns into soft 3D.
6. **Line weight has rank.** Outer outline of the main subject thickest, parts thinner, inner details thinnest, far things thin and paler. Coloured ink, a very dark relative of what it surrounds, is friendlier than black: `ink(obj, width, tint=True)` takes each line from the paint under it, warmer on skin.

**Contact shade**, the drawn darkness under belts, collars, hems and locks, is worked out once on the mesh, and `toon(paint='shade')` draws it:

```python
cloth = t.toon('shirt', '#e9e4d8', kind='cloth', paint='shade')      # white, off-white and light grey shade grey violet; a cream stays warm
t.contact([shirt, trousers, skin], blockers=[shirt, trousers, skin, belt, collar, hair, head], skip=[head], power={head: 1})      # a figure of 3 heads or fewer: add cut=.03
t.fringe_shade(head, hair)      # a band under the fringe, on the face
```

The head is skipped, so that its face is not painted, and named in `power`, so that the jaw still shades the neck. It is measured at rest, standing, leaves your painted map alone, looks the same under any sun and gives the same when called again. `power={belt: .8}` makes one caster's shade narrower; hair is narrower by itself (materials of `kind='hair'`). **Leave a thing out** with `skip=` or `power={it: 0}` when it swings far from where it rests (a long braid, a cape, an open coat): its shade would stay behind on the body. For a game file, `toon.carry_shade(objects)` puts map and shade in a colour attribute; export that one attribute by name, as its help says. With a face shadow map the face keeps its own: make it with `face_map.toon(..., paint='shade')`, leave it out of `contact` and let `fringe_shade` add to it. The idea of casting rays once at rest is also in Andrew DiZenzo's anime-pilot (MIT); the code here is our own.

## Lines

| Need | Tool | Good to know |
|---|---|---|
| Outline that follows a rig | `ink(obj, width)` | a turned-out shell; nothing is drawn where two objects merely cross |
| Outline inside an exported file | `ink_mesh(obj, width)` | the same shell as real faces in the mesh; `modifiers=True` sizes it for Subdivision or Bevel left on; needs back faces hidden in the engine |
| Even width on screen | `px(pixels, at)` | 2 to 4 px at 1080 lines; recompute if the camera travels |
| Thinner toward a tip | `taper=(z0, z1)` or a vertex group | hair, fingers, cloth ends |
| Folds, panel edges, colour borders | `creases(obj, width, angle, only=)` | real tapered strokes; use `only` to keep few |
| Thinner only where there is no room | `ink(obj, width, clamp=0.45)` | under half of the gap in front of each point (fingers, collar), so a sliver stays between the two lines; full width elsewhere. Measured once as the model stands: do it in the tightest pose, or again for each pose. Pieces of one material that are joined keep their width, and `ink` says so. A gap is only seen to open where the camera looks into it; from other angles the picture hardly changes. Several objects: `ink([a, b, ...], width, clamp=0.45)` |
| Lines wherever things cross | Freestyle or the Line Art modifier | slower, less control; good for buildings |

Give an object its colour before its ink. Order: Mirror, Armature, Subdivision, thickness, ink last. The outline is grown by a modifier, so apply or bake heavy modifiers first. Turn it off on very thin things: a line on both sides of a blade of grass turns it black.

## Faces and hair

Draw the features as flat shapes on the face rather than modelling them, and give the nose almost nothing: a tick of shadow. Hair is a few large pointed locks, each with its own outline, and a zigzag band of light round the head at one height. `blender-character-modeling` builds both.

**Detail in the shadow edge:** `toon(..., normal_map='folds.png', normal_mask='face.png')` lets a baked tangent map cut folds and muscles into the tones; white in the mask keeps the plain normal. **A rim where you want it:** `toon(..., rim_from=(x, y, z))`, a direction in the world, or the name of an empty to fix it to the camera or a figure. No file holds them as what they are.

**A face under a sun that moves** (a game with a free camera): a face shadow map, in which drawn shapes (the nose's wedge, the triangle of light under the far eye, half the face from the side) turn with the sun and the head. Egg normals (`round_normals`) are enough when a soft crescent will do. `head` is a `figure.Head` of blender-character-modeling:

```python
import toon as t, face_map, figure as f
t.setup(); t.light((.5, -.6, .6))
head = f.Head()                                                      # any kit head, face toward -Y
m = face_map.build(head, path='out/face.png')                        # the shapes, symmetric UVs, one 16-bit picture
skin = face_map.toon('skin', '#f8d9c6', m, shadow='#d99c98')         # rigged: bone=(armature, 'head')
head.mesh.data.materials.clear(); head.mesh.data.materials.append(skin)
f.ears(head, t.toon('ears', '#f8d9c6', '#d99c98'))                   # ears and neck: toon.toon, same colours
face_map.check(m, skin)
```

Your own shapes, the other ways, and the shader for an engine: `references/face-map.md`.

## Backgrounds

Depth comes from colour: the farther, the paler, the bluer and the less contrast, with thinner lines or none. Clouds are one mass with a flat base, a clean shadow side and a base that melts into the sky. Keep the area behind the head calm. Painted texture (`texture='brush'`) belongs on ground, foliage and rock, not on skin. A painted tree or meadow is blender-nature's `drawn.py`, leaf cards included.

## Moving pictures

Hold each pose for two frames (`motion.on_twos`): perfectly smooth motion is what gives away the 3D. Keep the camera on ones. Exaggerate shape for a frame or two at the fastest moment. Do not let shadows crawl: if an edge flickers on a face, fix the light to the head.

**A ground in flat colours:** `toon.toon('land', soil, layers=[('mask.grass', green), ('mask.path', sand)], cast=True)` paints each colour, with its own shadow tone, where that point attribute is over a half, with torn edges. The masks are those of blender-environments' `layered_ground`.

## Finish

`finish.apply(src, dst, glow=.2, wash=('#ffd9a0', .15, 'top left'), paper=.02)`: a breath of glow and one wash of coloured light ties the parts together, as compositing does in anime.

## Check

- `cel_check.check()` before rendering: the view transform, a toon material that has lost its light or waits for a sun, flat-shaded round forms, outlines too thick or too thin in pixels. After rendering, `cel_check.tones(path)` counts the flat tones and how much of the picture lies between them.
- **The main asset** (`obj['hero'] = 'stylized_toon'`): `cel_check.hero(parts)` asks for stepped tones on every surface, an outline on every large part, and one clean shadow edge on the face. A painted or baked colour goes in with `toon.toon(name, colour, picture='fox_color.png')`; it must hold no light of its own (`uv_bake.bake_hero_asset` of blender-textures takes it out).
- View transform is **Standard**. AgX or Filmic greys every flat colour.
- Bound for a game engine or a viewer? `cel_check.leaving()` first. A .glb or .fbx holds the mesh, skin, shape keys and clips. A toon material arrives white and glowing, and an `ink()` outline is not written; a `flat()` colour arrives as it is, marked unlit (`flat(..., light=True)` is a lamp, and arrives as a glow).
- Do not bake a toon material. Rebuild the look in the engine from the look file, or deliver rendered frames. `toon.look(meshes, 'fish.look.json')` writes the colours, the shadow edge, the light and the outline widths as data, read from the materials; `motion.export_gltf` writes it beside the .glb by itself. Fields, formula and what is not carried: `references/look-file.md`.
- `toon.ink_mesh(obj, width)` puts the outline in the mesh, where one skin and one set of shape-key weights move both.
- On a figure, after the lines: `cel_check.gaps()` says where lines fill a gap with ink, one line or the two together. It is not part of `check()`: among trees and rocks such places are normal.
- Shrink to 160 pixels wide: subject, pose and light must still read.
- Look at the shadow shapes alone. Would someone have drawn them?
- Edges ragged? Render larger and shrink, or raise the samples.

How studios do it, and the reasoning behind these defaults: `references/studio-methods.md`.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
