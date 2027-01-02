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

Scene of the pictures: 14 m ground, two oaks (6 and 5 m, level `near`), a boulder, a rock, 40 pebbles, verge and cover.

### The whole cost for an engine

| What | Measured |
|---|---|
| Export | 8 s (bake 6, write 2), peak memory 0.6 GB |
| Files | `meadow.glb` 4.5 MB, grass 38 KB, places 752 KB, json 1.7 KB |
| Triangles in `meadow.glb` | 70,900 (the two oaks about 49,000) |
| Grass | 10,065 tufts of 63 triangles, 634,000 worked through while they are near; one MultiMesh to a square of 9 m and kind; no shadow pass |
| Godot 4.6, 960 x 600, three suns | 111 MB video memory. Godot's count of primitives counts one tuft to a MultiMesh, so it leaves the grass out |
| A 60 m meadow, 35,985 tufts, 2.3 million triangles of grass, software Vulkan | camera 500 m off: 10 ms a frame (80 ms before the squares, 9 ms with the grass hidden); near by: 330 ms against 44 ms without grass. Software times: the ratios count |
| Cards, as whole cards over the crown's outline | about 21 layers at `near` and `middle`, 10 at `far`, again in the shadow maps |

With the picture trees (every leaf) the same export took 44 s, 2.0 GB, and wrote 46 MB.

### Vertex colour or picture

Mean difference of 255 from the paint rendered in Blender / share of pixels over 16 / size of that object's `.glb` in KB.

| Surface | Vertex colour | 256 px | 512 px | 1024 px |
|---|---|---|---|---|
| Ground | 2.36 / 3.1 % / 86 | 0.61 / 0.3 % / 139 | 0.38 / 0 % / 287 | 0.24 / 0 % / 731 |
| Boulder | 7.12 / 11 % / 53 | 1.90 / 2.0 % / 119 | 0.92 / 0.5 % / 261 | 0.41 / 0 % / 633 |
| Bark | 4.20 / 6.2 % / 2045 | 15.1 / 38 % / 2351 | 8.40 / 20 % / 2579 | |

So ground and stone take a picture (64 and 96 px to a metre), bark and grass the vertex colour, leaf cards the colour and a shared picture.

### Levels of a tree (oak, `detail=.15`)

Eevee at true size, 1080 lines, 40 degree view, worst outline of four sides, mean colour of the crown of 255.

| Pair | Triangles | Outline that differs | Area | Colour |
|---|---|---|---|---|
| `near` against `picture`, 20 m | 24,600 against 938,000 | 6 % | 1.04 | 3 |
| `middle` against `near`, 40 m | 8,500 | 6 % | 0.96 | 3 |
| `far` against `middle`, 120 m | 2,400 | 8 % | 0.95 | 5 |

The test allows 12 %, an area of 0.9 to 1.1 and a colour of 8. The picture tree is point for point what it was on main.
The first levels (balls with a few large cards) looked bald and coarse; cards with cut-out leaves spread over the whole mass replaced them.

### Grass, mean colour of the grass area (Blender as it is / read back / Godot)

| Sun | Blender | Read back | Godot |
|---|---|---|---|
| left | 107 139 58 | 108 136 55 | 107 135 54 |
| right | 104 136 57 | 107 135 55 | 105 134 54 |
| back | 86 119 55 | 87 116 52 | 86 115 51 |

Under a sun 8 degrees high: Blender 95 126 57, Godot 98 127 53 over the grass; the front patch is still 11 lighter in Godot (106 132 54
against 95 126 57), because the ground between the blades is lit there and shaded by blades in Blender.

Godot was 131 158 58 (left) while its blades were lit from the front on both sides and their shade was not painted. Its grass still
varies more than Blender's (standard deviation of green 28 against 25, and 26 against 18 with the sun behind).

## What is lost, and what is left out

- The game trees are smoother than the picture tree: fewer dark crevices between single leaves.
- Blades do not shade each other: the painted shade stays where it is when the sun moves.
- Cast shadows are the engine's shadow maps. The torn edge of a rock's shade is gone; its pale worn line no longer dims in shade.
- Fine grit of the turf is limited by the picture's pixels. Which tufts are dry is drawn again.
- Leaf cards cost overdraw; it was not measured on a graphics card (this machine has none).
- Left out: single pictures of far trees (#58), wind in the engine (#59; only the mask is written), colliders. Unity and Unreal were
  not run. The Godot Compatibility renderer is not supported.
