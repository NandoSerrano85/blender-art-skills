# The drawn meadow in a game: what a .glb holds

Issue 141. Measured on Blender 5.3.1 (the `bpy` module), 2 January 2027.

## The gate: the meadow as it was, written to .glb

One oak (`detail=.15`, `drawn.foliage`, `drawn.trunk`), one boulder with its moss, an 8 m ground with a path, `land.verge` and a `flora.cover`
of tufts. Written with `export.scene(target='godot')`, then read back with a parser of our own and imported into Blender.

| What | In Blender | In the file |
|---|---|---|
| Oak crown | 427,700 faces, 759,276 points | 836,720 triangles, 759,276 points |
| Oak trunk and limbs | 51,236 faces | 101,216 triangles |
| Boulder, its moss, ground (triangles) | 1,266 + 4,575 + 3,200 | the same |
| Grass: verge and cover | 4,810 tufts (2 point clouds) | 4,810 nodes that share 8 meshes of 63 triangles |
| Triangles drawn | | 1,250,007 |
| File size | | 31.6 MB (the crown is most of it) |
| Writing, reading | | 12 s to write and check, 2 s to import |

1. **No colour arrives.** All 8 materials are a black base colour with a white glow: a white meadow. There is no picture and no vertex colour.
   The one colour that travels is `extras.plain` on each material, which an engine does not draw.
2. **No attribute arrives.** Every mesh holds POSITION and NORMAL only. `soil`, `damp`, `tone`, `moss`, `seam`, `worn`, `open`, `tint`,
   `along`, `furrow`, `grain` are gone, so nothing an engine could mix colours by is there. There is no UV map either.
3. **Normals set by hand do arrive.** On the crown, trunk, ground, boulder and tufts, the largest error against the scene is 0.03 degrees.
   This is what carries the shading of a mass and of a field.
4. **Grass depends on who writes the file.** `export.scene` writes each tuft as a node that shares its mesh: 4,810 nodes, and an engine draws
   each by itself. Blender's own exporter (`bpy.ops.export_scene.gltf`) writes the two cover objects **empty**: no grass at all.
5. **The tree is the weight.** One crown is 836,720 triangles and 759,276 points. Imported into Blender the materials are a Principled BSDF
   with no link to the paint.

The look file (`asis.look.json`) says `kind: unread` for all 8 paints: it was made for the materials of blender-cel-shading.

## After: `game.export`

Scene of the pictures: 14 m ground, two oaks (6 and 5 m, `cards=1500`), a boulder, a rock, 40 pebbles, verge and cover.

| What | Measured |
|---|---|
| Export | 44 s (bake 26, write 18), peak memory about 2.0 GB |
| `meadow.glb`, `meadow.grass.glb`, `.grass.bin`, `.json` | 46.3 MB, 38 KB, 563 KB (10,065 tufts), 1.5 KB |
| Read back with the recipe, against Blender's own picture | mean difference 1.0 of 255 (three suns), 0.4 to 0.6 % of pixels over 24 |
| Godot 4.6 (Forward+, software Vulkan) against Blender | crown and path means within 2 of 255; grass paler and brighter |

Without the repacking in `game._pack` the same file was 117 MB (colours as three floats, and no alpha).

### Vertex colour or picture

Mean difference of 255 from the paint rendered in Blender / share of pixels over 16 / size of that object's `.glb` in KB.

| Surface | Vertex colour | 256 px | 512 px | 1024 px |
|---|---|---|---|---|
| Ground | 2.36 / 3.1 % / 86 | 0.61 / 0.3 % / 139 | 0.38 / 0 % / 287 | 0.24 / 0 % / 731 |
| Boulder | 7.12 / 11 % / 53 | 1.90 / 2.0 % / 119 | 0.92 / 0.5 % / 261 | 0.41 / 0 % / 633 |
| Bark | 4.20 / 6.2 % / 2045 | 15.1 / 38 % / 2351 | 8.40 / 20 % / 2579 | |

So ground and stone take a picture (64 and 96 px to a metre), bark, leaves and grass the vertex colour.

### Levels of a tree (oak, `detail=.15`)

| Level | Triangles | Outline that differs from the level before, worst of four sides, 12 degrees above |
|---|---|---|
| near | 937,936 | |
| middle | 7,820 (budget 8,000) | 7 % at 40 m, area 0.95 of near |
| far | 1,480 (budget 2,000) | 8 % at 120 m, area 0.95 of middle |

The near tree is point for point what it was (`co`, corner normals, `open`, `tint` of crown and trunk compared with main).

## What is lost, and what is left out

- Blades no longer shade each other (the recipe darkens the foot), so grass in Godot is paler than in Blender.
- Cast shadows are the engine's shadow maps. The torn edge of a rock's shade is gone; its pale worn line no longer dims in shade.
- Fine grit of the turf is limited by the picture's pixels. Which tufts are dry is drawn again.
- The middle tree at 40 m reads smoother and coarser than near: few large leaf cards on round masses. The far tree is plainly a few lumps from near by.
- One oak crown is still 836,720 triangles at `near`, and most of the file.
- Left out: pictures of far trees (#58), wind in the engine (#59; only the mask is written), colliders. Unity and Unreal were not run.
  The Godot Compatibility renderer is not supported.
