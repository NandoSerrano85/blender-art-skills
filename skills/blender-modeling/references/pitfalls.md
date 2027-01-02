# Pitfalls: modelling

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Scale, origin and transforms

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A bevel wide along one side and thin along another; sizes wrong in modifiers, in a rig or after export; or one long spike out of a thickened sheet | The scale is not 1, 1, 1, and widths are multiplied by it; Even Thickness divides by almost nothing where a sheet folds back on itself | Apply the scale (Ctrl+A, Scale) before modifiers, unwrapping, rigging or export; turn `use_even_offset` off for cloth | `mesh_check.check` |
| Faces shade as if inside out after mirroring by scale | On Blender 5.0, applying a negative scale leaves the normals (the way each face points) turned inward; 5.1 and later turn them back | Apply the scale, on 5.0 recalculate the normals after it | `mesh_check.check` |
| A mug as large as a house, or as small as a grain | One unit is one metre, and the numbers were meant in another unit | Build in metres, and pass `expect_size=(.02, 3)` so the check knows the range | `mesh_check.check` |
| The object swings in a wide arc when turned or scaled | Its origin (the point it turns about) lies far from the mesh | Set the origin to the geometry or to the base | `mesh_check.check` |
| A turned object mirrors or exports at an odd angle | Rotation was not applied, and the check reads scale only | Apply rotation as well as scale before modifiers and export | eye |

## Surface and normals

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Facets show on a round shape | Every face is flat shaded | `build.smooth_by_angle(obj)` | `mesh_check.check` |
| Dark smears across the flat faces of a box | Smooth shading runs over hard edges: since 4.1 smooth faces shade fully smooth unless edges are marked sharp | `build.smooth_by_angle(obj)`, or `build.bevel(obj, width)` | `mesh_check.check` |
| Edges look cut from paper, with no line of light | Razor-sharp edges and no bevel | `build.bevel(obj, width)`, or start from `build.box`, which rounds its edges | `mesh_check.check` |
| Edges made by a later cut shade smooth again | `build.smooth_by_angle` marks the sharp edges once and does not follow later modifiers | Call it again after `build.bake(obj)`, or use `build.bevel`, which stays live | eye |
| Some patches shade the wrong way round, or the whole object does although its faces agree | Faces point the opposite way to their neighbours, or every one points inward: the mesh is inside out | Recalculate normals outside (Edit Mode, Shift+N) | `mesh_check.check` |
| A bobble reads as a brush on a stick, or fur stands in rows | Strands of unlike length with thin ends leave no outline; tufts follow the faces they grow on | `build.pompom` (cut yarn: every strand to one outline, gaps between the ends: `fill` about .5, `length` .55 of the radius); on a mesh of rings or a grid `tufts(..., stray=1)`, `trim=` to cut | eye |
| A patch of skin or of an under-layer shows through the cloth over it, most often in a fold or under a strap | The layers were shaped apart, and one stands outside the other: 63 points of a penguin's trousers stood up to 8.6 mm out of its shirt and no check said so | Draw the inner layer in there, widen the outer one, or hide what is covered with a Mask modifier | `mesh_check.layers` |
| A hole through which the inside shows | Open edges: right for a leaf or a sheet, wrong for a bottle | Fill the hole, or give a sheet thickness with `build.solidify(obj, thickness)` | `mesh_check.check` |
| Shading breaks along one edge, and cuts fail there | The edge is shared by more than two faces: an inner face or a fin | Delete the inner face or the fin | `mesh_check.check` |
| A seam that shades as a hard line, or splits when moved | Points lie on top of each other | Merge by distance | `mesh_check.check` |
| The object renders plain grey | It has no material | Pass `material=` to the builder | `mesh_check.check` |

## Topology and subdivision

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Pinches and odd shading on a subdivided or bending surface | N-gons (faces with more than four sides) | Cut them into quads; n-gons are fine only on flat, rigid faces | `mesh_check.check`, `mesh_check.topology` |
| A puckered star on a curved surface | Six or more edges meet at one point | Move the point to a flat place or reroute the loops; keep to three or five edges | `mesh_check.check`, `mesh_check.topology` |
| A lumpy surface when subdivided or bent | Triangles make up over a quarter of the faces | Rebuild with quads that run along the form | `mesh_check.check` |
| The base of a turned shape pinches when subdivided | `build.lathe` closes at radius 0 with a fan of triangles round one point, which the check passes on a flat end | Do not subdivide a lathe: raise `segments` instead | eye |
| A dark smear along an edge of a light mesh with a baked normal map | A smooth hard corner: one normal has to lean two ways | Bevel the corner, or mark it sharp and split the UVs there | `mesh_check.corners`, `mesh_check.retopology` |
| Crisp edges turn soft after subdivision | Subdivision rounds every edge that nothing holds | `build.subdivide(obj, crease_angle=30)`, or bevel first | eye |
| Specks in the render | Stray pieces of one or two faces, apart from the rest | Delete them; they also break cuts | `mesh_check.check` |
| Points or lines that belong to no surface, or thin slivers that shade wrongly | Loose points or edges, or faces with no area | Delete loose; dissolve degenerate | `mesh_check.check` |
| Cuts and slicers fail where two forms meet | Two surfaces touch at a single point | Split them apart, or join them with faces | `mesh_check.check` |

## Modifiers and booleans

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The cut edge stays razor sharp | Bevel comes before Boolean (the cut) in the stack | Order: mirror, solidify, boolean, bevel, subdivision, deformers; `build.cut` puts the cut first | `mesh_check.check` |
| A crease down the middle of a mirrored object | Subdivision comes before Mirror | Put Mirror first | `mesh_check.check` |
| A ragged, slow cut | Subdivision comes before Boolean, so the cut is made in the dense mesh | Move Boolean above Subdivision | `mesh_check.check` |
| Big faces shade unevenly after a bevel | Weighted Normal comes before Bevel | Put Weighted Normal last; `build.bevel` adds both in the right order | `mesh_check.check` |
| A gap down the middle, or a cut that left a hole in the skin | Open edges remain after the modifiers: the mirror halves do not meet, or the cut did not go through | `build.mirror` (clipping and merge on) with the middle points on the mirror plane; push the cutter right through | `mesh_check.check`, `mesh_check.middle` |
| Skins that overlap after a mirror or a cut | Edges shared by more than two faces after the modifiers: the result overlapped itself | Keep the half on one side of the mirror plane; push the cutter right through | `mesh_check.check` |
| The cut seems to do nothing | The cutter lies wholly inside (a hidden hollow), is not closed, or is flush with a face, which the fast solver cannot handle | Two closed shapes and a cutter that passes right through; `build.cut` sets the exact solver | eye |
| Edges twice as round after a cut | `build.bevel` on a `build.box` that already has a bevel: two Bevel and two Weighted Normal modifiers | Build the box with `round=0` when you will bevel it yourself | eye |

## Assembling parts

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A part hangs in the air | It touches nothing and is not the lowest thing in the set | Rest it on, press it into or hang it from something | `mesh_check.contact` |
| A flickering surface and doubled shadows | A copy was left in exactly the same place | Delete the duplicate | `mesh_check.check` |
| A part sunk halfway into another | `contact` counts any overlap as touching, however deep | Look at a clay render from the side and from below | eye |

## For games

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The scene is too heavy for the engine | The triangle count is over the budget | Set `budget=` in the check; lower `segments`, sides and subdivision levels until it passes | `mesh_check.check`, `mesh_check.over_budget` |
| The main asset cannot be rigged, repainted or taken apart | It is one blob, its parts share a material, borders are only painted on, or it is triangles or over its budget | Build it from named parts; `build.split`, `quads.remesh` | `mesh_check.hero` |
| A light mesh cuts corners off, or thin walls grow spikes | QuadriFlow got too few faces, or a wall is thinner than its quads. One grid over many loose pieces (nails, irons) melts neighbours together: `quads.remesh` takes them one at a time | More faces for that part, or make what sticks out its own part | `quads.fit` |
| Faces split in odd ways after import | The engine triangulates n-gons its own way | Add a Triangulate modifier last and apply modifiers on export (Godot asks for this); glTF export triangulates by itself | eye |
| The model is 100 times too big or too small in Unity | Unity's FBX importer scales by 0.01 by default (reported by users) | Reported cure: set Apply Scalings to FBX Units Scale in Blender's FBX export | eye |

## For 3D printing

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The slicer refuses the model or leaves gaps | Edges are open or shared by more than two faces: a print needs one closed skin | Fill the holes; fuse separate parts with a union | `mesh_check.printable` |
| Folds that pass through each other, doubled faces, a shell inside out | A mesh can look sound and cross itself; shells that cross each other (a mug and its handle) are merged by filament slicers and need a union only for resin, powder and glass. A bent quad is two triangles in the file, and which two decides what crosses: `.glb` and `.stl` have the ones that Blender draws, Ctrl+T, Blender's own FBX export (not `motion.export_fbx` or `export.prop`) or a program that reads quads may have the others | Pull the folds apart, or `build.fuse` and `quads.remesh`; `build.cut(mug, grip, 'UNION')`. When it is sound as drawn and only another cut crosses: `mesh_check.as_drawn(obj)`, never Ctrl+T, which may choose the bad cut | `mesh_check.self_hits`, `mesh_check.printable` |
| A closed model that the slicer still rejects | Every face points inward: the mesh is inside out | Recalculate normals outside | `mesh_check.printable` |
| A wall does not print, or snaps | It is thinner than `wall`: about 1.2 mm for filament at a 0.4 mm nozzle, 0.6 mm for resin; makers and services differ by a factor of two | Thicken it where the note points, or set `wall=` for your printer | `mesh_check.printable` |
| Undersides droop or need supports | Over 2 % of the surface overhangs by more than 45 degrees | Turn the model, split it at a flat base, or chamfer the undersides; some printers allow `overhang=60` | `mesh_check.printable` |
| The model does not fit the printer | Largest side over 0.5 m; most printers take 0.2 to 0.3 m | Check that the export unit is millimetres | `mesh_check.printable` |

## Models that arrive from outside

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A downloaded model fills the sky, or cannot be found at all | It was drawn in centimetres, millimetres or inches, and an importer reads the numbers as metres | Say its real size: `intake.clean(objs, size=(lo, hi))` finds the unit and scales the whole set | `intake.report` |
| It lies on its back, and its own "up" is not up | OBJ import stands a model up by turning the object a quarter turn and leaves that turn on it | Apply the rotation | `intake.report` |
| Bevels do nothing, smooth shading stays faceted, a boolean fails; or a sound model seems full of holes and stray pieces | Every face or patch is split from its neighbours: exporters split at UV seams and hard edges, and STL has no shared points at all. That is storage, not damage | Merge by distance; never delete the "pieces". `check` and `intake.report` count holes with the seams closed, and say when a modifier pulls the seams apart; `printable` asks for the merge first | `mesh_check.check`, `intake.clean` |
| One wall is black or see-through, and Recalculate Normals changes nothing | With every face split, no edge joins two faces, so there is nothing to compare: the flip hides until the points are merged | Merge by distance first, then recalculate | `mesh_check.check` |
| Smooth by angle, Weighted Normal or a bevel shows no effect on an imported mesh | The file brought its own normals, and they win | Clear them (`mesh.customdata_custom_splitnormals_clear`) | `intake.report` |
| A dozen materials named plaster.001, plaster.002 | Each part in the file carried its own copy | Merge the copies: `intake.clean`, or `material_check.merge` across objects | `intake.report` |
| A surface renders pink | The picture is not where the file says. On Blender 5.0 `image.has_data` stays True for it; a size of 0 is the sign on every release | Find the picture, or give the material a colour | `intake.report` |
| A rig from FBX has a scale of 0.01 and bones named `*_end` | A centimetre program wrote it, and its exporter added a leaf bone at every tip | `intake.clean` applies the scale and deletes leaf bones that deform nothing | `intake.report` |
| After applying the scale the animation flies apart | Keys hold positions measured in the old scale | Leave animated things as they are (`intake.clean` does, and says so); export again from the source in metres | `intake.report` |
| Two crates flicker, and their shadow is doubled | The file held the same object twice in one place | Delete one; which is the copy is for a person to say | `intake.report` |
| Leaves or hair vanish from one side after merging by distance | A card is two faces on the same places, back to back, for an engine that draws one side of a face; merging their points removes one | Leave their points doubled: `intake.clean` does, and `mesh_check.merge_map` gives a merge that keeps them | `mesh_check.check` |
| After merging points, a bevel or a boolean fails where a rafter meets the roof | Separate parts that touch were welded along an edge that three faces share | Leave those points apart (`intake.clean` does). Join parts on purpose with a boolean union | `mesh_check.check` |
| A floor or a curtain faces the other way after Recalculate Normals | An open sheet has no outside, so the operator guesses, and the guess depends on where the sheet lies | Turn only a piece whose faces disagree, and let the larger part decide (`intake.clean` does) | `intake.clean` |
| A scan arrives as dots, and "delete loose" empties it | It is a point cloud: points and no faces | A surface has to be built over it; nothing here repairs it | `intake.report` |
| A repaired Alembic or USD model snaps back, or its lid stays huge while the rest shrinks | Motion arrives as a cache: a constraint or a modifier reads the file at every frame and overrides the change. There are no keys to see | Leave it (`intake.clean` does). Put it right at the source, or apply the cache at one frame | `intake.report` |
| An OBJ opens as a few faces without area | Its text was saved two bytes a letter (UTF-16), and Blender's reader says nothing | Save it as plain text (UTF-8) | `intake.load` |
| A `.dae` file will not open | Collada was removed in Blender 5.0 | Convert it to glTF or FBX in the program it came from, or in Blender 4.5 | `intake.load` |
| A hollow model prints solid, or a boolean on a downloaded one leaves lumps inside | A closed piece inside another is a hollow when it faces inward and a solid when it faces outward. Recalculate Normals turns each piece outward by itself and fills the hollow. Some generated models hold a few, and up to 145 in a skin that is not quite closed | `intake.clean(objs, inside='hollow')` turns them by how many pieces are round them; `inside='remove'` deletes what is never seen: not for a room or a sky dome that faces outward. A model that is inside out as a whole and holds a hollow looks like a room and is left: turn it with `mesh.flip_normals()` first | `intake.report` |
| A model from USD is black where a picture should be | The picture was missing at import: Blender leaves the node, puts no picture in it and says nothing | Load the picture into the node | `intake.report` |
| A file saved by Blender 3 looks different: skin is waxy, shading is undone by a new modifier | Blender converts at load: Subsurface 0.3 arrives as weight 1.0, Clearcoat 0.5 as 0.125, Auto Smooth as a modifier at the end of the stack, bone layers as collections "Layer 1", actions with a "Legacy Slot" | Look at each material again, apply or replace the Auto Smooth modifier, name the collections and slots | `intake.report` |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `mesh.use_auto_smooth = True` | Gone since 4.1: use `build.smooth_by_angle(obj)`, which marks the sharp edges |
| `bpy.ops.object.shade_smooth(use_auto_smooth=True)` | A TypeError now: use `bpy.ops.object.shade_smooth_by_angle(angle=...)` |
| "Turn on Auto Smooth for Weighted Normal" | Not needed since 4.1: `build.bevel` adds the modifier and it works as it is |
| `mesh.calc_normals()` | Removed in 4.0 and not needed: delete the line |
| `edge.crease`, `edge.bevel_weight`, or their `bm.edges.layers` | Since 4.0 float attributes: `crease_edge` (`build.subdivide(obj, crease_angle=30)` writes it) and `mesh.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')` |
| Boolean `solver = 'FAST'` | An error on 5.3, which has `'FLOAT'`, `'EXACT'` and `'MANIFOLD'`; `'EXACT'` works everywhere and `build.cut` sets it |
| `bpy.ops.object.transform_apply({'object': o}, scale=True)` | A dict as first argument fails since 4.0: `with bpy.context.temp_override(active_object=o, selected_editable_objects=[o]):` |
| `bpy.ops.mesh.print3d_check_all()` or a LoopTools operator | Not in a stock install since 4.2, when add-ons moved to Extensions: use `mesh_check.printable(obj)` |
| Scatter plants and stones with a hair particle system | Particle systems still exist, but the Blender 5 way is the bundled Scatter on Surface node group (Density, Distribution Mask, Minimum Distance), or `build.scatter`, which needs neither |
| A.N.T. Landscape for terrain, Sapling Tree Gen for trees | Neither is in a stock Blender 5: they are community extensions. A script must not call them. Terrain from a subdivided grid moved by a Noise texture |
| `modifier['Socket_2'] = value` to set an input of a Geometry Nodes modifier | Works on 5.0 and 5.1. From 5.2 it is a TypeError: the value is at `modifier.properties.inputs.Socket_2.value`. `build.set_input` does whichever this Blender needs, by the input's name |
| An input of a bundled node group set by a name read off a tutorial | The names change inside Blender 5 (Curve to Tube gained Miter Scale in 5.3; the hair groups were renamed in 5.2). `build.set_input(modifier, value, 'New Name', 'Old Name')` tries each, and names what the group has when none fits |
| A setting on a node-group modifier is accepted and nothing changes | The group does not read that input with its other choices as they are, or (on 5.0 and 5.1) Blender stored a value of the wrong kind without complaint: an object for a material, any number for a menu. `build.set_input` refuses the wrong kind on every release; `build.ignored_inputs(modifier)` names inputs that are set and not read (from 5.2; before that it answers None, unknown) |
| A keyframe or driver on `modifiers["name"]["Socket_2"]` | That path is 5.0 and 5.1. From 5.2 it is `modifiers["name"].properties.inputs.Socket_2.value`. `build.input_path(modifier, 'Name')` gives the one this Blender uses |
| Import or export Collada (`.dae`) | Removed in 5.0. Use glTF, FBX, OBJ, STL, PLY or USD |
