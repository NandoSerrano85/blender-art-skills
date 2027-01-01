# Pitfalls: textures and materials

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Colour and data maps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Pink surface on a file that worked before | A picture file was moved or deleted | Give the path again, or pack the pictures into the .blend | `material_check.check` |
| Pink surface on a new material | A picture node is in use but holds no picture | Choose the picture, or run `pbr.material` again on the folder | `material_check.check` |
| Plain grey object | The material has no nodes | Build it with `procedural` or `pbr.material` | `material_check.check` |
| Black object | Nothing is connected to the material output | Connect the shader to Surface | `material_check.check` |
| Waxy surface, light falls wrongly | A data map (roughness, metal, height, occlusion) is read as sRGB colour | Set the picture to Non-Color; `pbr.material` does | `material_check.check` |
| Colours pale and washed out | A colour map is read as Non-Color | Set the picture to sRGB | `material_check.check` |
| Picture shows as one flat colour on the object | The material places it by UVs and the object has none | `uv_bake.unwrap(obj)` or `pbr.box_uv(obj)`, or build with `pbr.material(mapping='BOX')` | `material_check.check` |
| Memory fills up for no gain in sharpness | A picture is larger than 4096 pixels | Use the 2K file, or 4K for a close-up | `material_check.check` |
| Corners and gaps too dark in Cycles | An occlusion map darkens the colour, and Cycles already works occlusion out | Leave `ao` alone in `pbr.material`: it is 0 in Cycles and 0.6 in Eevee | eye |

## Normal maps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Surface turns lilac | A normal map is plugged into a colour input | Send it through a Normal Map node into Normal | `material_check.check` |
| Light falls wrongly and seams show | A normal map is read as sRGB colour | Set the picture to Non-Color | `material_check.check` |
| Shading that does not follow the light | A picture goes straight into Normal | Put a Normal Map node between, with the picture as Non-Color | `material_check.check` |
| Dents look like bumps | The file is a DirectX map (its name says dx) and Blender expects OpenGL: green is upside down | `pbr.material` flips green; by hand use Separate Color, 1 minus green, Combine Color | `material_check.check` |
| Height map connected, but the surface stays flat | The material is set to Bump Only, or the mesh is too coarse | `pbr.material(displace=True)` and a Subdivision modifier, in Cycles | eye |
| Outline still blocky under a strong normal map | A normal map changes the shading, never the outline | Give the model more shape there | eye |

## Values a real surface can have

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Surface swallows the light and hides the form | Base colour under 30 of 255: nothing real is pure black (charcoal is about 40) | Lift the colour above 30 | `material_check.check` |
| Surface burns out under any light | Base colour over 243 of 255 in every channel: nothing real is pure white (snow is about 237) | Lower the colour below 243 | `material_check.check` |
| Textured surface too dark to read | More than half of the colour map is darker than 30 of 255 | Brighten the picture, or choose another set | `material_check.check` |
| Textured surface glares | More than half of the colour map is brighter than 243 of 255 | Darken the picture, or choose another set | `material_check.check` |
| Metal looks like dark painted plastic | On a metal the base colour is the colour of its reflection: 180 to 255 (iron is 192) | Use `procedural.metal`; darken with roughness or dirt, not with the colour | `material_check.check` |
| Greyish sheen, neither metal nor paint | Metallic is set between 0.1 and 0.9 | Make it 0 or 1; values between belong only inside a mask | `material_check.check` |
| The same sheen from a texture | A third or more of the metal map is grey | Use a black and white mask, grey only on thin edges | `material_check.check` |
| Looks like plastic, too clean | One flat colour, one roughness, no relief | Vary the roughness first, or start from a `procedural` material; found with `strict=True` | `material_check.check` |
| Furniture wood looks like painted board | Even grain and one shine for wood and varnish; a frame joined from rails shows one grain running through all of them | `procedural.varnished_wood`, one for each grain direction (`along=`), each under its own name, or the second repaints the first; `streaks` for boards, `figure` for burl rails, `cross` for a weave across the grain. Under a clear coat keep the wood's own specular low, or dark stain turns grey. Then `age` at 0.2 to 0.3: more hides the varnish | eye |
| An old thing looks bought yesterday | Every gap is clean, every edge has its full colour | `procedural.age(mat, .5)` before the bake. It reads the shape, so it works in Cycles and in bakes, not in Eevee | eye |

## UVs and texel density

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Nothing can be baked or painted | The object has no UV layer | `uv_bake.unwrap(obj)` | `uv_bake.report` |
| Checker squares turn into rectangles; texture sharp one way, blurred the other | Scale not applied before unwrapping, or an island squeezed | `uv_bake.unwrap` applies the scale; or scale the island back | `uv_bake.report`, `uv_bake.stretch` |
| Checker squares differ in size, some become strips | Texture density varies more than 2 times across the object | Add a seam or average the island scale, then pack | `uv_bake.report`, `uv_bake.stretch` |
| Some faces show one smeared pixel | Those faces have no area in the unwrap | Unwrap them again | `uv_bake.report` |
| Paint or a bake lands in two places at once | Faces lie on top of each other in the unwrap | Pack the islands apart; mirrored halves may share, but not in a bake | `uv_bake.report` |
| Texture from the far side of the picture appears | Faces leave the 0 to 1 square and wrap round | Pack the islands | `uv_bake.report` |
| Texture blurrier than its size | Less than 35 % of the picture is used | Leave `margin=` out of `uv_bake.unwrap`; if it is already out, what is left is the shape of the islands: cut along seams, or bake larger | `uv_bake.report` |
| Every square of a new unwrap is a long strip on a model that already had a texture | Blender's UV tools suit the islands to the shape of that picture; a 2 to 1 one squashed a crate 8 to 1 | `uv_bake.unwrap` hides the materials while it works | `uv_bake.report` (squash) |
| Writing and fine detail gone from a bake of a generated model; the picture is mostly margin (under 15 % used) | Thousands of islands, each with the same margin round it: 2,000 small parts at 0.008 used 4 % | `uv_bake.unwrap(obj, size=...)` without `margin=`: the margin by the number of islands, and scraps join a neighbour | `uv_bake.report`, `uv_bake.bake_set`, `uv_bake.bake_hero_asset` |
| Eyes, a face or lettering blurred in a bake where the big plain parts are sharp | The picture is shared out by surface: an eye of 3 cm beside a head got 15,000 pixels of a 2048 picture | `weight={'eye': 8}` on `uv_bake.unwrap`, `unwrap_together`, `bake_hero_asset` or `hero.build`, and less for what is hidden | `uv_bake.pixels` |
| Colours of one part show on another when the object is small or far | Islands under four pixels apart in the baked picture (a note; under two, a should fix): making it small mixes them | `uv_bake.unwrap(obj, size=the size you bake)`, or bake larger | `uv_bake.report(size=)`, `uv_bake.bake_set` |
| One object sharp, its neighbour blurred | Their texture pixels per metre differ by more than 2 times | Measure both; `pbr.box_uv` gives every object the same density | `pbr.texel_density` |
| Bricks or planks repeat, or are the wrong size | `size` is not the real width of the photo: a 0.5 m plank on a 6 m beam repeats twelve times | Set `size=` in `pbr.material` to real metres; `fetch_textures.search` prints them for Poly Haven | eye |

## Baking and export

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Black or empty bake | The picture to bake into is not the active node in every material, or the selection order is wrong | `uv_bake.bake_set` sets both | eye |
| Holes or black patches in the bake | The search for the high model starts too near: reach too small | Raise `reach` in `bake_set` a little at a time | eye |
| Ghosts of other parts in the bake | Reach too large, or parts too near each other | Lower `reach`, or bake the parts apart | eye |
| Baked metal is black, or comes back as grey plastic | A metal has no diffuse colour, and Blender has no bake pass for metallic | `bake_set` bakes the colour with metallic off and adds a metallic map through emission | eye |
| Lines along the seams | Bake margin too small | Raise `margin` in `bake_set`; left alone it is a sixty-fourth of the picture size | eye |
| Steps on smooth, shiny surfaces | A normal map with 8 bits a channel | `bake_set` saves it with 16 bits; keep it so | eye |
| Material plain or grey in a game engine or glTF viewer | It is built from procedural nodes, which only Blender reads | `uv_bake.bake_set(obj)`, then check again with `export=True` | `material_check.check` |
| A baked cel-shaded model looks right from one side only | A toon material is not a surface: its tones come from the light's direction, and a bake keeps one moment of it | Do not bake it. With `export=True` the check tells a cel, an ink and a glow material from a procedural one by how the nodes are wired, and says what the file holds of each | `material_check.check` |
| Texture missing or misplaced after export | The picture is placed by box projection or object coordinates | Unwrap and bake with `uv_bake.bake_set`; found with `export=True` | `material_check.check` |
| Painted or baked picture gone after reopening | It was never saved: pictures are kept apart from the .blend | Save the picture to a file; found with `export=True` | `material_check.check` |
| Occlusion missing in the exported glTF | Blender has no occlusion input: the exporter reads it from a node group named glTF Material Output | Add that node and connect the map; `uv_bake.pack_orm(files)` writes the packed picture | eye |
| Fur or cloth under a white veil in the exported glTF, clean in Blender | The exporter writes the sheen's tint and forgets its weight, so 0.05 arrives as 1 | `procedural.portable_sheen(objs)` before the export: the strength goes into the tint. `hero.build` and `motion.export_gltf` do it by themselves | eye |
| Many materials baked to one picture come out scrambled, each face showing a scrap of several | In the old UV map the materials overlap: each one used the whole square | Bake to a new map where nothing overlaps, while the old materials still read the old one: `material_check.merge(objs, bake=...)` | `uv_bake.report` (overlap) |
| A baked texture set has pink patches | A source material's picture was missing, and the bake recorded the pink | Find the picture first. `material_check.merge` will not bake such an object | `material_check.merge` |
| Glass, a veil or a lamp turns into opaque paint after baking to one set | Only colour, roughness and normal were baked by hand | `bake_set` and `merge` add pictures for alpha, transmission and glow by themselves. A volume or a hair shader has none: keep those faces as an object of their own | `material_check.unbakeable` |
| A script that adds a UV map crashes on the map it held a moment before, or reads a wrong name from it | Adding a layer moves them all in memory, and a layer kept in a variable points at the old place | Keep the name, and look the layer up again after adding one | eye |
| One change to "the" plaster does nothing on half the house | The import made a copy of the material for every part | `material_check.merge(objs)`: materials with the same nodes, values and pictures become one, and each merge is listed. `material_check.look(a) == material_check.look(b)` says whether two are copies | `material_check.merge`, `material_check.look` |
| Baked pictures look clean but parts are smooth or black | Rays found nothing of the detailed model, and Blender writes a flat normal there without a word | Close holes in the detailed model, raise `reach=`, give the part more faces | `uv_bake.bake_set`, `uv_bake.bake_hero_asset` |
| Baked colour is some percent too dark, or glass bakes black | Blender's colour pass leaves out what gloss, coat, sheen or transmission takes | `bake_set` turns them off while it bakes; in a hand-made bake, wire the colour to an Emission node | eye |
| The asset has a lit and a dark side whatever the lamp does | Light was baked or photographed into the colour | `bake_hero_asset(delight=True)`, then look; paint that changes from top to bottom on purpose looks the same to the check, so `'auto'` leaves that and says so | `uv_bake.baked_light`, `material_check.hero`, `material_check.worst_light` |
| A finished asset looks different in another program | Procedural nodes, box mapping, missing maps, UVs that overlap or lie outside the picture | `uv_bake.bake_hero_asset` | `material_check.hero` |

## Downloading and licences

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| "Cannot reach" from `fetch_textures.py` | The computer or the assistant's workspace blocks the site | Ask to allow the four hosts named in `sources.md`, or use `procedural` | `fetch_textures.call` |
| "Over the 400 MB limit" | The resolution asked for is huge: a 24k sky file is 2.4 GB | Choose `--res 2k`, or 4k for a close-up | `fetch_textures.call` |
| Nobody knows later where a texture came from | No record was kept at download time | `fetch_textures.get` writes `SOURCES.json`; write the same by hand for other sites | eye |
| A "free" texture may not go into a pack or a public repository | Free is not CC0: ShareTextures, Texturelabs and Fab are reported to forbid passing on the files | Use Poly Haven or ambientCG for anything given out; read `sources.md` | eye |
| A helper tool wants to run Python inside Blender to fetch a file | Some MCP servers can run any code on the computer | Prefer a tool that only downloads files and writes a licence record | eye |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `inputs['Specular']`, `['Transmission']`, `['Clearcoat']`, `['Sheen']`, `['Emission']`, `['Subsurface']` | KeyError since 4.0: `Specular IOR Level`, `Transmission Weight`, `Coat Weight`, `Sheen Weight`, `Emission Color`, `Subsurface Weight`; `Nodes.bsdf` hides the names |
| Set the emission colour and the surface glows | Emission Strength is now 0 by default: raise it too (`glow=` in `Nodes.bsdf`) |
| `ShaderNodeTexMusgrave` | Gone since 4.1: the Noise Texture has its kinds under `noise_type`; `Nodes.noise` builds one |
| `ShaderNodeSeparateRGB`, `ShaderNodeBsdfVelvet` | Gone: use `ShaderNodeSeparateColor` with `ShaderNodeCombineColor`, and `ShaderNodeBsdfSheen` |
| Blend Mode and Shadow Mode set to Alpha Clip, for leaves and decals | `shadow_method` is gone and no clip mode is left: set `surface_render_method` to `'DITHERED'`, and for a hard edge put a Math node (Greater Than) on the alpha |
| `cycles.feature_set = 'EXPERIMENTAL'` for adaptive subdivision | Gone since 5.0: set `use_adaptive_subdivision` on the Subdivision Surface modifier |
| `mesh.use_auto_smooth = True` before a normal bake | Gone since 4.1: use `bpy.ops.object.shade_smooth_by_angle()` |
| A DirectX normal map must be flipped by hand | From 5.1 the Normal Map node has `convention = 'DIRECTX'`; 5.0 has no such setting, and the hand flip works on both |
| Import Images as Planes (the add-on, `import_image.to_plane`) | Built in: `bpy.ops.image.import_as_mesh_planes` |
| Vertex colours (`mesh.vertex_colors`) for painted masks | Colour attributes: `mesh.color_attributes`. The old name still answers on 5.3, as an alias |
| Thin Wall or dispersion on the Principled BSDF | Newer than 5.0: Thin Wall from 5.2, the dispersion inputs from 5.3. Use them only behind a check that the input exists |
