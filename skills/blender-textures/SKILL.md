---
name: blender-textures
description: Give Blender models believable surfaces - 19 ready procedural materials (ceramic, wood, metal, fabric, stone, skin, glass, food and more), correct setup of downloaded PBR texture sets, UV unwrapping with a stretch check, and baking to texture files for games. Knows the free texture sites (Poly Haven, ambientCG, TextureCan, 3DTextures.me, 3D Valley, ShareTextures, Texturelabs, Fab/Megascans), what each licence really allows, and can search and download from the two with open APIs. Use for any material, texture, PBR, UV, baking or "where do I get textures" request, and whenever a render looks like plastic, stretched, repetitive or too clean.
---

# Blender textures

## Running the scripts

They are plain Python for Blender 4.2 and later (tested on 4.5 LTS and 5.3). Any agent can use them, in whichever way it can reach Blender:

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

There are `ceramic clay wood painted_metal metal fabric knit stone plaster leather leaf skin glass liquid cream sponge paper plastic ground`. Colours are hex as seen on screen. Patterns are in metres, so build at real size; `size=` scales them. Copy one and change it: `nodes.py` keeps node setups short and readable.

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
u.unwrap(low)                                   # hard objects, cut by angle. seams=True follows marked seams
u.checker(low)                                  # render it: squares must stay square and equal in size
u.bake_set(low, high, 'textures/crate', size=2048)
```

Hide seams under arms, behind ears, along real stitching, inside legs. Give important parts such as faces more area. `references/baking.md` lists what each failed bake looks like and its cause.

## Check

Put the material on a ball and on the object, under the real light, beside a neighbour made of something else. If the two could be the same stuff, push their roughness apart first.
