# Pitfalls: cel shading

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Colour that stays as chosen

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Every flat colour is greyer than the palette: `#e2574c` came out `#c86152` | The view transform is AgX or Filmic, not Standard | `toon.setup()` sets Standard | `cel_check.check` |
| Contrast differs from the palette | A look is set, which changes contrast after the colours were chosen | Set the look to None (`toon.setup` does) | `cel_check.check` |
| All colours are lighter or darker than chosen | Exposure is not 0, or gamma is not 1 | Exposure 0 and gamma 1 (`toon.setup` does) | `cel_check.check` |
| A flat colour is one step of 255 off the palette, as a fine speckle | Saved 8-bit PNGs are dithered | Compare within 2 steps, as `cel_check.tones` does, or set `dither_intensity` to 0 in the scene's render settings | eye |
| The transparent background is lost | The film is transparent but the file keeps no alpha | `toon.setup(transparent=True)` sets the colour mode to RGBA | `cel_check.check` |

## Light and tone

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A whole object is one tone | Its material lost its light: the empty it reads was deleted or renamed | Call `toon.light(...)` again, then remake the material with `toon.toon` | `cel_check.check` |
| Light and shadow are on the wrong sides | The direction given to `toon.light` is where the light comes from, not where it goes | Turn the direction round | eye |
| Materials made with `cast=True` are all in shadow | They wait for a real sun and there is none | `toon.light(direction, cast=True)` | `cel_check.check` |
| Cast shadows double up | More than one sun lights the cast-shadow materials | Keep the sun that `toon.light` made and remove the others | `cel_check.check` |
| Shadows look dirty or grey | The shadow colour is the base colour with black in it | Give `toon.toon(kind=)` what the part is made of, or leave `shadow=` out and `toon.shadow_of` turns it toward blue-violet; keep colour in a shade you set | `cel_check.check` |
| A white shirt glares and blooms | Its paint is the brightest white | `toon.toon(kind='cloth')` caps it at 0.97 of white on the screen; `ceiling=` for other things. Keep the brightest white for glints and lamps. For a highlight that shows on white, tint `highlight=` or darken the cloth | `cel_check.check` |
| Skin goes muddy or violet in shade, or black cloth is a flat black shape | One shade tint for everything | `kind='skin'`, `'cloth'`, `'gear'`, `'hair'`: each takes its own multiple of the paint | eye |
| The picture reads as soft 3D, not as a drawing | More than about a sixth of it lies between the flat tones | Lower `soft=` in `toon.toon` (0.01 is a cel), use Standard view, remove ordinary lights and bloom | `cel_check.tones` |
| Too many tones to read as designed | More than 12 separate flat tones in the picture | Two tones a material, and a small palette | `cel_check.tones` |
| Sculpted folds or muscles are gone from the toon shadow | The tones read the plain normal of the light mesh, and the detail is in the baked map | `toon.toon(..., normal_map=map)`, the map baked as data (`uv_bake.bake_set`); `normal_mask=` keeps a face or a clean patch plain | eye |
| The call stops: the normal map is read as colour, is no tangent normal map, or its green is the other way up | An sRGB setting bends every number; a colour or height picture is not a map of directions; a DirectX map lights bumps as hollows along green | Set the image to Non-Color; give the baked tangent map; turn green over (1 - green). Green can only be told from bumps: folds that run straight across or up say nothing | `toon.toon` |
| A normal map just baked for a garment is refused: blue is high in only half of it | The low mesh still had its thickness (Solidify), so the inner side was baked too, facing the wrong way | Bake with the thickness off both meshes and add it afterwards, before the line | `toon.toon` |
| The shadow of a normal-mapped mesh is broken into random shapes | The mesh has no UV map, and Blender still bends the normals, by nothing that means anything | Unwrap it (`uv_bake.unwrap`) | `cel_check.check` |
| A rim is wanted on a side the light is not | `rim=` sits on the light side only | `rim_from=(x, y, z)`: a direction in the world, so it stays when the camera or the figure turns. For a rim fixed to the camera or to a figure, make an empty with `toon.light(direction, name=...)`, parent it, and give its name | eye |
| The shadow edge turns into steps | A curved object is flat shaded, so every face takes its own tone | Shade it smooth (by angle) | `cel_check.check` |
| A shadow edge crawls or flickers on a moving face | The light stays still while the head turns | Give the character its own light with `toon.light(..., name=)` and fix it to the head | eye |

## Contact shade (`toon.contact`, `toon.fringe_shade`)

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A shade narrower than a face of the mesh is missing or lumpy | The edge is found between points; a shade that falls wholly between them is not seen | `toon.contact(..., cut=.015)` splits the faces near what casts. Call it before `toon.ink_mesh`, and give shared mesh data its own copy first | eye |
| The face or another part is drawn all in shade after `contact` | It reads `paint='shade'` but carries no map: skipped objects and blockers get none | `toon.paint(obj, .5)` on it, or make its material without `paint=`. `contact` says which objects | `toon.contact` |
| `contact` runs and the render does not change | The material does not read the map | `toon.toon(..., paint='shade')` | `toon.contact` |
| Thin trim (a stripe, a seam) casts no shade | What stands less than 4 mm over a surface is left out, so that cloth does not shade the body poking into it | That is meant. Where a line is wanted, paint it | eye |
| A collar or hem shades itself in blotches | Custom normals (`toon.round_normals`) make `vertex.normal` point where the shading wants, not where the surface faces | Read face normals when casting rays (`contact` does) | eye |
| Contact shade is wanted gone | `skip=` leaves a map as it is | `toon.contact(objects, blockers=[])` | eye |
| No shade under anything on a figure lying down | Rays count by the world's Z | Stand the figure up, measure, then lay it down | eye |
| A thing on the mirrored half of a Mirror modifier casts on one side only | The map is on the stored half, which both halves show | Apply the modifier first | eye |
| In an `.fbx` the whole figure is lit far too much | The exporter's default turns the neutral .5 into .74 | `colors_type='LINEAR'` | eye |
| The shade of a swinging thing stays on the body after it moved | The shade is worked out once, at rest | Leave it out with `skip=` or `power={it: 0}`, or narrow it with `power=` | eye |
| In a game engine everything is in shade, or the shade is gone | A default glTF export puts a white filler in COLOR_0, and Godot reads no other | `toon.carry_shade`, then export with `export_vertex_color='NAME'`, `export_vertex_color_name='shade colour'`, `export_all_vertex_colors=False` | eye |

## Lines

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The line call stops with "give it its colour before its line" | The object has no material yet | Append its toon material first, then add the line | `toon.ink` |
| A thick sticker edge | The outline is more than about 9 pixels wide | Take the width from `toon.px(3, object)`: 2 to 4 pixels at 1080 lines reads as drawn | `cel_check.check` |
| The outline flickers or vanishes | It is under about 0.6 of a pixel wide | Take the width from `toon.px(2.5, object)` | `cel_check.check` |
| The outline is thicker along one axis | The object is scaled unevenly | Apply the scale, then add the line | `cel_check.check` |
| The outline does not fit the posed or mirrored shape, or is up to 2.7 times too thick | The line is not last. The order is Mirror, Armature, Subdivision, thickness (Solidify), ink. Armature before Mirror gives the other side the posed side's bend; a thickness after the line thickens the line (0.012 asked: 0.032); a Subdivision after it thins it (down to 0.009); an Armature after it changes its width at a joint (down to 0.007) | Mirror first; call `toon.ink` again after the others, so the line is grown from the final shape | `cel_check.check` |
| Fingers, a collar or a fold are solid ink | The line is wider than the gap it sits in, or the lines of both sides meet in it | `toon.ink(obj, width, clamp=0.45)`, a vertex group that thins the line there, or a wider gap | `cel_check.gaps` |
| With `clamp=` a gap fills again after posing, or a line stays thin where fingers have spread | The gap is measured once, as the scene stands when `ink` is called, and kept in the vertex group `ink gap` | Measure in the tightest pose, or call `ink` again for each pose that is rendered | `cel_check.gaps` |
| Outlines thinner than planned in a small test render | The render is under 100 %, and the widths were measured for the full size | Judge lines at 100 % | `cel_check.check` |
| A blade of grass or another thin thing turns black | A line on both sides covers it | Leave the line off very thin things | eye |
| No line where two objects cross | The shell draws only each object's own rim | Freestyle or the Line Art modifier draws crossings, more slowly | eye |
| Folds or the inside of hair fill with ink | The line has its full width everywhere | Give `toon.ink` a vertex group (`group=`) that is 0 where no line belongs | eye |
| Lines look harsh | Pure black ink | Coloured ink, a very dark relative of what it surrounds (`color=` in `toon.ink`) | eye |

## Faces and hair

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The shadow on a face, hair or a tree crown breaks into crumbs | Every small bump catches the light by itself | `toon.round_normals(obj, amount=.6)` shades it as one ball; use no normal maps | eye |
| The drawn shade on a face moves in small steps as the sun turns | The face map picture was saved in 8 bits; Godot 4 reads any PNG in 8 | Keep the 16-bit picture of `face_map.build`; in an engine use the split one that `toon.look` writes | `face_map.check` |
| The face map's shapes are squeezed toward front or back | The picture is read as colour (sRGB) | `image.colorspace_settings.name = 'Non-Color'`; in an engine, no sRGB | `face_map.check` |
| The face jumps or shows the wrong shapes as the sun crosses the front | UVs that do not mirror, or shapes drawn for a sun on the right | `face_map.build` lays the UVs; draw the shapes lit on the character's left | `face_map.check` |
| A head turns and its drawn shade stays where it was | The face map's axes are on the world or on the wrong bone | `face_map.toon(..., bone=(rig, 'head'))` | `face_map.check` |
| A face looks like a lit 3D mask | A modelled nose and lips throw their own shadows | Draw the features as flat shapes on the face; give the nose only a tick of shadow | eye |
| The neck, the hollow of an ear or the underside of a fringe is lit | The lamp alone decides light and shade | `toon.paint(obj, value)` with `paint='shade'` in `toon.toon` keeps them dark | eye |
| A face is right from the camera and wrong from the side | Normals, light and paint were set for one view, as studios do | Adjust for each shot: move only what looks wrong from that camera | eye |
| The shadow on a face breaks into crumbs, or part of the asset looks like soft 3D | The normals follow every bump; a material is shaded by the renderer; a part has no line | `toon.round_normals(head)`; `toon.toon` for every surface, with `picture=` for a painted one; `toon.ink` on every large part | `cel_check.hero`, `cel_check.shade_pieces` |

## Rendering with Eevee

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The render ends the whole program, with no Python error | Eevee needs a graphics context and there is none (no window, no graphics card) | On Linux a software driver such as Mesa lavapipe works; test first in a separate process | eye |
| Materials made with `cast=True` render black | They read cast shadows with Shader to RGB, which only Eevee has | Render with Eevee (`toon.setup` does), or make them without `cast=True` | `cel_check.check` |
| Lines and tone edges are jagged | Fewer than 8 Eevee samples | 16 or more (`toon.setup` sets 32), or `toon.setup(supersample=2)` to render larger and shrink | `cel_check.check` |

## Leaving Blender

A .glb or .fbx holds the mesh, the skin, the shape keys and the clips. A look that Blender works out stays in Blender. Each row was measured by exporting with Blender 5.0 and 5.3 and reading the file back; the files pass the Khronos glTF validator, and one set was opened in three.js.

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The character arrives plain white and glowing in the engine or viewer | A toon material is tones chosen from the light's direction; the file gets emission 1, 1, 1 on a black base and none of the colours | Rebuild the look in the engine from the look file (`toon.look`, and `motion.export_gltf` writes it; [look-file.md](look-file.md)), or show the piece as rendered frames | `cel_check.leaving` |
| The baked character looks right from one side and wrong when it or the light turns | A toon material was baked: the picture holds the tones of one moment of the light | Do not bake cel materials. Bake only surfaces that the engine lights | `cel_check.leaving` |
| A hand-made toon material arrives white, or as its picture with no tones | Shader to RGB cut into steps (by a ramp, a comparison, a mix or a group) is still worked out in Blender. A picture mixed into the tones is written as the glow's picture | The same: rebuild, or frames | `cel_check.leaving` |
| The engine's rebuild has a hard shadow edge in another place than the render, on a material with `cast=True` | Eevee's own shadow test moves the edge to n·L = π / sun energy × 2 (0.063 with the kit's sun), whatever `at` says | Apply the look file's `cast` edge as well as `at`, and take the darker of the two | eye |
| The inside of an open bowl or cape is lit wrongly in the engine | Blender turns the normal round on a back face; the file stores it one way | Negate the normal on back faces of a double-sided material | eye |
| The engine draws the look of an older export | A look file stays beside the .glb when a later export has no toon material | Delete it, or export again; `export_gltf` says so | `look.validate` |
| The look file says a material is `unread` | A value or a wire is not the kit's, so no field can hold it | Make it with `toon.toon`, or rebuild that material in the engine by hand; `why` names the node | `look.validate` |
| The outline is missing in the file | `ink()` is a modifier, and the exporter as it comes writes no modifiers | `toon.ink_mesh(obj, width)` puts the shell in the mesh itself, or let the engine draw its outline | `cel_check.leaving` |
| A face map's forehead turns from shade to light all at once under a high sun behind | The noon picture was cut off at its largest value, so every such spot crossed the line at one angle | Let no texel of a threshold or distance picture saturate, and test with sun steps of a few hundredths of a degree | eye |
| As a blend brings in a second set of face shapes, small shapes arrive swollen: a mask over the eyes, a blob for a nose | The second picture held the distance to each shape, so the blend's threshold grew the shape and shrank it again | Let the picture that is blended in hold an order (what changes first, what last), and look at the heights in between, not only at the two ends | eye |
| In the engine the head's shade does not follow the head bone | The kit's mesh and bone are both `head`, and the engine renamed the bone | Ask the skeleton for the bone (the look file gives `skeleton` and `bone`), also under `head_2` | eye |
| With Apply Modifiers the outline is there and the face no longer moves | Applying modifiers on export writes the shell and drops every shape key | `toon.ink_mesh`: skin and outline are two parts of one mesh, with one skin and one set of shape-key weights, so a shape-key clip moves both (seen in three.js) | `cel_check.leaving` |
| The outline in the mesh is thinner than asked in Blender, or gone | It is grown from the mesh as stored. A Subdivision or Bevel modifier reshapes skin and shell afterwards: a coarse cube keeps about half its line | `ink_mesh(obj, width, modifiers=True)` widens the stored shell until the line is right after the modifiers (cube with Subdivision: 2.03 times, then 0.049 to 0.051 for 0.05 asked). Call it again when the modifiers change. That fits a render in Blender and a file written with Apply Modifiers, which drops shape keys; a file written without holds the wider stored line. For that file, leave `modifiers` off | `cel_check.check`, `cel_check.leaving` |
| A cape, a leaf or a bowl has no line along its open edge | The shell is open where the mesh is, so an open edge has nothing behind it to show. `ink()` and `ink_mesh` draw the same pixels here | Give the sheet thickness before the outline | eye |
| In three.js the outline stays behind when code sets a shape key | Skin and outline arrive there as two mesh objects, each with its own list of weights. A clip drives both; code that sets one by hand must set the other. Godot has one mesh and one value | Set the weight on every mesh under the node, or drive it with a clip | eye |
| The outline covers the whole model as a dark blob | The shell is a dark copy turned inside out; it is a line only where back faces are hidden. The file marks it one-sided, which three.js honours; an engine set to draw both sides shows the whole shell | Hide back faces for the ink material in the engine | eye |
| A flat colour blooms, or changes with the exposure | It was made with an Emission node, which arrives as emission on a black, shiny base: a lamp to the engine | `toon.flat` is a Background node at any strength, which Blender exports as an unlit material with its colour. At strength 1 it renders as an Emission node does, in Eevee and in Cycles. Only `flat(..., light=True)` makes the Emission node, for a colour meant to light the scene | `cel_check.leaving` |
| A flat colour made brighter or darker than 1 arrives at plain strength | The file marks it unlit and keeps the colour; no file holds the strength of a Background node (seen at 0.5, 2 and 8) | Put the brightness in the colour, or `flat(..., light=True)` if it is a light | `cel_check.leaving` |
| A lit surface arrives with a white glow over it | A toon branch was mixed or added to a Principled surface. The file keeps the surface and writes the branch as emission 1, 1, 1 | Take the branch out for the export, or rebuild the look in the engine | `cel_check.leaving` |
| The folds of a normal map or an aimed rim are gone in the engine | No file holds them. A .glb holds the map only without a painted picture, in the glow's place; a .usd only for `cast=True`; an .fbx not; a mask and `rim_from` never. The look file holds the colours and names `normal_map` and `aimed_rim` under `not_carried` | Ship the pictures beside the file and rebuild the look in the engine, or show frames | `cel_check.leaving` |
| A light is missing | Area lights are not written, and no light is unless the export asks for lights | Light the scene in the engine | `cel_check.leaving` |
| The sun reads 68,300 in the engine and the scene is burnt out | Not a fault: Blender gives a sun in W/m2 and glTF wants lux, so the exporter multiplies by 683. Strength 100, as `toon.light(cast=True)` makes, is 68,300 lux. A viewer with no exposure control burns out | Leave lights out of the export, or set the exposure in the engine | `cel_check.leaving` |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `scene.render.engine = 'BLENDER_EEVEE_NEXT'` | The name on 4.2 to 4.5 only, and an error on Blender 5, where it is `BLENDER_EEVEE` again: `toon.setup()` sets it |
| Blend Mode Alpha Clip or Hashed (`material.blend_method`) | The setting is `surface_render_method`, `DITHERED` or `BLENDED`: `toon.ink` sets `DITHERED` for the line |
| `material.shadow_method = 'NONE'` so the line throws no shadow | Gone: an error on 5.3. Shadows are switched for the whole object, under Visibility (reported) |
| `mesh.use_auto_smooth = True` or `calc_normals_split()` before custom normals | Neither exists on 5.3 (Auto Smooth left in 4.1): custom normals show without them, and `toon.round_normals` writes them directly |
| `edge.use_freestyle_mark = True` | Not there on 5.3: the mark is an edge attribute named `freestyle_edge`, or use the Mark Freestyle Edge operator |
| Turn on Bloom in the Eevee settings (`eevee.use_bloom`) | Not there on 5.3: `finish.apply(glow=...)` adds glow to the saved picture |
| `material.use_nodes = True` | On 5.3 a new material already has nodes, and setting this warns that it leaves in 6.0: set it only when it reads False |
| A newer tutorial uses the Raycast node, or Shadow Raycast, for toon shadows | Not on 5.0: Raycast came in 5.1 and Shadow Raycast in 5.3. Shader to RGB works on every Blender 5 and is what `toon.toon` uses |
