---
name: blender-textures
description: Give Blender models believable surfaces - 20 ready procedural materials (ceramic, wood, metal, fabric, stone, skin, glass, food and more), correct setup of downloaded PBR texture sets, UV unwrapping with a stretch check, and baking to texture files for games. Knows the free texture sites (Poly Haven, ambientCG, TextureCan, 3DTextures.me, 3D Valley, ShareTextures, Texturelabs, Fab/Megascans), what each licence really allows, and can search and download from the two with open APIs. Use for any material, texture, PBR, UV, baking or "where do I get textures" request, and whenever a render looks like plastic, stretched, repetitive or too clean.
---

# Blender textures

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

## Choose the source

1. **Procedural** (`scripts/procedural.py`): no files, no licence, no seams, any resolution. First choice for stylised work, small props and offline machines.
2. **Photographed sets:** for close-ups of real wood, brick, soil or bark. Where to get them and on what terms: `references/sources.md`. Read it before downloading from any site other than Poly Haven or ambientCG, because "free" and "CC0" mean different things on different sites.
3. **Painted or baked:** for game assets and exact designs.

```python
import procedural as p
table.data.materials.append(p.wood('oak', '#b07d4b', '#6b4326', along='X', gloss=.42))
pot.data.materials.append(p.ceramic('glaze', '#8fa7a0', speckle='#4f5b52'))
```

There are `ceramic clay wood varnished_wood painted_metal metal fabric knit stone plaster leather leaf skin glass liquid cream sponge paper plastic ground`. Colours are hex as seen on screen. Patterns are in metres, so build at real size; `size=` scales them. Copy one and change it: `nodes.py` keeps node setups short and readable.

## Photographed sets

```bash
python scripts/fetch_textures.py search "oak planks"
python scripts/fetch_textures.py get ambientcg Wood051 --res 2k --out textures
```
```python
import pbr
m = pbr.material('textures/Wood051', size=1.2, mapping='BOX')        # size: how many metres one tile covers
```

Mistakes that `pbr.material` avoids and hand-made setups usually contain:

- Colour is sRGB; roughness, metallic, normal, height and AO are **Non-Color** data. Get this wrong and everything looks waxy.
- A normal map goes through a Normal Map node. "DX" normals need their green channel flipped.
- Some packs squeeze AO, roughness and metal into one picture's red, green and blue.
- **Tile size.** A brick is 21 cm wide in life; set `size` until it is in the render. Wrong scale is the most frequent giveaway.
- 1K for small or far things, 2K normally, 4K for close-ups. More only fills memory.

## What makes a surface believable

- **Roughness carries realism, not colour.** Vary it: worn places shine, dusty ones do not.
- Almost nothing is pure black or white: keep base colours between about 4 % and 80 % brightness. Metals have coloured reflections and no diffuse colour; metallic is 0 or 1, seldom between.
- **Three scales of variation:** large patches, the pattern itself, fine grain. A material with one scale looks synthetic.
- Break up tiling with a large soft noise over the colour, by turning it, or with a decal over the seam.
- Wear lives on edges, dirt in corners. Put it where hands and rain would.
- Bump changes only shading: at the outline the object is still smooth. If the outline matters, move real geometry.
- Threads and pores smaller than about three pixels turn into false stripes. `Nodes.visible(width)` fades a pattern out in time; `fabric` already uses it.

## Unwrap and bake

```python
import uv_bake as u
u.unwrap(low, size=2048)                        # hard objects, cut by angle; seams=True follows marked seams. size: what you will bake
u.checker(low)                                  # render it: squares must stay square and equal in size
u.report(low, bake=True, size=2048)             # stretch, squash, overlap, outside the square, space used, islands (and under ten faces)
files = u.bake_set(low, high, 'textures/crate', size=2048)     # colour, roughness, normal (16-bit), and metal, glow, alpha, glass when the source has any
u.pack_orm(files)                               # occlusion, roughness and metal in one picture, as glTF and game engines read them
material_check.merge(objs)                      # an imported model: copies of one material become one, across all objects
material_check.merge(objs, bake='tex/house')    # then each object with several materials is baked to one set, on a new UV map "atlas"
```

A generated or much reduced model comes apart into thousands of islands, and their margins fill the picture. `unwrap` therefore fits the margin to their number (two pixels at `size`, unless so many islands would be left no room) and lets scraps join a neighbour; `margin=` sets it yourself. Under 15 % used is a should fix, which `bake_set` says before it bakes.

**From a detailed model to a finished asset, in one call:**

```python
r = u.bake_hero_asset(parts, 'textures/fox', faces=12000, size=2048, mode='pbr_ultra')   # light quads, one unwrap for all parts, color, normal, roughness, metallic, ao
material_check.hero(r['parts'])                 # pictures complete, no procedural node left, under 1% overlap, roughness that varies, and a word on light in the colour (should fix)
```

The colour picture holds no shadow: occlusion is multiplied in by the material (`cavity=`) and handed to glTF as its own map. `delight='auto'` takes light out of the colour where it is light beyond doubt, and only says so where it could be paint that runs from top to bottom (`True` takes it out anyway); hard shadow edges and highlights stay, so look at the picture. Glow, holes and glass get pictures of their own (`channels.py` reads every property out of the shader graph, through groups and mixes); hair and volumes cannot be read, and that is said. `mode='stylized_toon'` bakes the same set; `toon.toon(picture=r['files']['color'])` of blender-cel-shading then draws it in steps. Without a graphics card a chest of 24 parts at 2048 takes about six minutes and a character of 59 parts about six and a half.

The picture is shared out by surface, so an eye gets very little. `weight=` on `unwrap`, `unwrap_together`, `bake_hero_asset` and `hero.build` changes that: `weight={'eye': 8, face_material: 2, 'fur': .5}` gives a square metre of each that many times the pixels (objects, materials or their names, objects only where several share the picture; the rest weighs 1), and what each part got is printed (`u.pixels(objs, size)`, and `'pixels'` in the hero's result).

Hide seams under arms, behind ears, along real stitching, inside legs. `references/baking.md` lists what each failed bake looks like and its cause.

## Check

`material_check.check(objs)` reports what a render hides until late: a data map read as colour, a normal map wired wrong, a missing file, colours and metals no real surface has. `export=True` adds what does not survive leaving Blender (procedural nodes, box projection, unsaved pictures) and tells a cel, ink or glow material from a procedural one by its wiring: those are never baked, and the note says what a file holds of them; `strict=True` adds flat, even surfaces, for the object the eye lands on.

Then put the material on a ball and on the object, under the real light, beside a neighbour made of something else. If the two could be the same stuff, push their roughness apart first. Anything old or used: `procedural.age(mat, .5)` adds dirt in the gaps, rubbed edges and stains to any material, before the bake.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
