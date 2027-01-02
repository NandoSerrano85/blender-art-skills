# Baking and UVs: when it goes wrong

Prepare: both models in the same place, scale applied, the light one unwrapped without overlaps, with a triangulate modifier if it goes to a game engine, so that both programs split the quads the same way. Run `uv_bake.report(low)` before baking: it names overlapping faces, faces outside the 0 to 1 square, faces with no area, and stretched or squashed areas. `bake_set` does not run it for you: before it bakes it says only how much of the picture is used and whether islands lie too close. Then `bake_set`.

What `bake_set` writes, as PNG files side by side: colour, normal, roughness and occlusion, and a plain material on the light model made of them.

- **Metallic** is added by itself when the source has any metal, that is a Metallic input that is linked or above 0. Cycles has no bake pass for metallic, so the value is shown through an Emission node, baked as emission, and the material is put back.
- **The normal map** is baked to a float buffer and saved as a 16-bit PNG. The other maps have 8 bits a channel.
- **Margin** (how far the colour is spread past the edge of an island) is a sixty-fourth of the image size unless you pass `margin=`: 16 pixels at 1K, 32 at 2K, 64 at 4K. It fills only pixels that no island covers, so it may be wider than the space between two islands. Blender's own default is 16 at any size; 32 at 4K is reported as a common studio choice.
- **For glTF**, `uv_bake.pack_orm(files)` takes what `bake_set` returned and joins occlusion, roughness and metallic into the red, green and blue of one picture, `<name>_orm.png`. A missing map gets its neutral value: no occlusion, roughness 0.5, not metal. It only writes the file: the baked material keeps the separate pictures, and its occlusion picture is not connected.

A light mesh made from a sculpt comes in this order: retopology (`quads.skin`, or `retopo.setup` and `finish` of blender-character-modeling), multiresolution, detail, bake. A normal map is for small relief. `uv_bake.flatness(files['normal'], low)` says what share of it leans more than 30 degrees: above a quarter, the light mesh does not follow the form, so give it more faces or lay it on the sculpt again.

| What you see | Usual cause |
|---|---|
| Checker squares stretched | Scale not applied, or a curved area with too few cuts. A larger image does not help |
| Squares of different sizes | Islands not scaled to match: average the island scale, then pack |
| Parts of the bake written over each other | Faces overlap in the unwrap. `report` gives the share: pack the islands apart |
| Black or empty bake | The image node is not the active one, or the order of selection is wrong. A high model hidden from rendering still baked in a test on Blender 5.3.1; this was not tried on 4.5, so show it for rendering if the bake stays black there |
| Holes or black patches | Reach too small. Raise it from 3.5 % of the size, a little at a time |
| Ghosts of other parts | Reach too large, or parts too near each other: bake them apart, or pull them apart for the bake |
| Colour map is black in places | Those parts are metal, which has no diffuse colour. `bake_set` turns metallic off for that map |
| Metal comes back as grey plastic | The metallic map is missing or not connected. `bake_set` bakes one when the source has metal, and connects it |
| Light and shadow in the colour map | Direct and indirect must be off: only colour |
| Lines along the seams | Margin too small. `bake_set` uses a sixty-fourth of the image size, 16 pixels at 1K: pass `margin=` for more |
| Steps on smooth, shiny surfaces | A normal map with 8 bits a channel. Keep the 16-bit PNG that `bake_set` writes |
| A line along a sharp edge | Reported: a hard edge inside one UV island. Cut the unwrap there: `seams_by_angle(low)`, then `unwrap(low, seams=True)` |
| The surface turns lilac | The normal map is plugged into Base Color |
| Lit from the wrong side | DirectX normals in an OpenGL program, or the reverse: flip green. `bake_set` writes OpenGL, which Blender and glTF expect |
| Outline still blocky | A normal map cannot change an outline: give the light model more sides there |
| Painted pixels gone after reopening | The image was never saved. Images are saved apart from the .blend |

Several tiles (UDIM) are for heroes seen very close, and glTF cannot carry them. One 2K tile is enough for most props; keep the texture density of neighbouring objects within about a factor of two.

Many small parts (a generated or reduced model): `unwrap(obj, size=...)` fits the space round the islands to their number, never under two pixels at `size` unless there are so many that it would leave them no room (`report` then says how many lie too close). Where only the space is missing (a small picture), the islands are packed again with two pixels each, as boxes, which takes no time at any number of islands; their sizes against each other stay. The space costs a little of the picture. A few long or thin islands can leave most of it empty whatever the packing: cut them shorter, or bake larger. Measured on Blender 5.0 on 2,000 bent strips of one to four faces (2,553 islands): 3.7 % of the picture used with 0.008 round each, 51 % now. On a ball of 500,000 triangles with small lettering, reduced to 20,000 and baked at 2048, the fine contrast kept in a render went from 33 % to 68 % (Blender 5.0). Scraps join a neighbour only where every face stays within 40 degrees of the way the joined piece is laid, so nothing is stretched more than 1.3 times. A mesh of some hundred thousand triangles takes long to unwrap (a rough ball of 506,000: 15 s on Blender 5.3, four cores, in 23,861 islands), and `unwrap` says so before it starts; unless the detail has to stay in the mesh, lay a light one over it (`quads.remesh`, `figure.retopo`) and bake onto that.

More of the picture for a face: `weight={part or material: how many times the pixels a square metre of it gets}` (1/64 to 64). Every island is scaled by the root of its weight before the last packing, and an island is cut where the weight changes; in a hero each light face goes by the material of the detailed face nearest to it, so a weight for a material that is painted on a smooth skin leaves a ragged border (give that thing its own part). The weights are kept on the mesh for the UV layer they belong to (face attribute `uv weight <layer>`), so `report` does not take them for an uneven unwrap, also after the mesh is joined, cut or thinned out; it counts them only where they make the density more even. A part's weight times its material's stays within 1/64 to 64; a part left with under 256 pixels is named. One object by itself has nothing to weigh against: weigh its materials, or use `unwrap_together`. Measured on Blender 5.3: a head, a body and an eye of 3 cm with the eye at 8 gave the eye 164,000 pixels of a 2048 picture in place of 15,000, with 63 % of the picture used against 68 %; on boxes of 24, 180 and 1,200 islands, 80, 56 and 57 % against 74, 51 and 56 %. A weight changes who gets the pixels, not how many there are.

Why not xatlas, which the generators use: it is a compiled library that Blender does not ship, so every user of the skill would have to install it into Blender's own Python. With the margin fitted, Blender's own tools use enough of the picture without it. What that gives up is shape: on the model of issue 83, xatlas squashed 1.14 to 1 where Smart UV Project squashed 1.46.
