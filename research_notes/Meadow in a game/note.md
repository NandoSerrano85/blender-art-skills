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
