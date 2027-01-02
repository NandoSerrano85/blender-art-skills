# Pitfalls: character modelling

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Proportions

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The figure looks wrong however well it is shaded | The base proportions are off, and shading cannot rescue them | Settle heads tall, leg share and arm length before any detail | `figure_check.proportions` |
| An adult that reads as a mistake: long body, short legs | 7 or more heads tall, but the legs are under 44 % of the height | Put the hip joint near the middle (47 to 50 %) | `figure_check.proportions` |
| A chibi that reads as a shrunken adult | 4 heads or fewer, but the legs are over 46 % of the height | Long body, short legs (30 to 40 %); `figure.body(heads=2.5)` does this by itself | `figure_check.proportions` |
| Arms that end at the waist, or hang like an ape's | Hanging, the fingertips stay above the hip joint, or reach below the knee | Fingertips reach mid-thigh on a person, unless the other is the design | `figure_check.proportions` |
| One limb longer than its partner | Left and right bones differ in length by more than 2 % | Build one side and mirror it | `figure_check.proportions` |
| A figure that reads as a doll or a robot though every part is smooth | It is tubes joined at the ends: the same front and back, joints in the middle of each tube, shoulders hung from the ribs | Build from landmarks: hip joint at half the height, knee at 0.28, shoulder joint at 0.80 with the deltoid outside it, seat behind the small of the back, ribs wider than deep, calf thicker than the ankle, heel behind the ankle | `figure_check.anatomy` |
| `figure_check.anatomy` says the skin was moved since it was built, or it or `figure.retopo` says the joints do not sit in the skin | The mesh was moved, turned or scaled after it was built and the joints stayed where they were | Apply the transform to the mesh and move `body.joints` and `body.bones` by the same amount, or build the body where it should stand | `figure_check.anatomy` |
| Arms that look stuck on back to front | The forearm is longer than the upper arm | Shoulder to elbow is a sixth of the height, elbow to wrist a seventh | `figure_check.anatomy` |
| A figure that looks about to tip over | Feet under a tenth of the height long, or no heel behind the ankle | A foot is as long as the forearm (0.15 of the height) and a quarter of it lies behind the ankle | `figure_check.anatomy` |
| The figure stands with its legs in front of its trunk; from the side the chest is behind the thighs | Hip joints placed before the middle and shoulders and chest behind it: every height, length and width can be right and the stance still wrong | Look from the side with a plumb line through the ankle; shoulder over the hip joint, chest 1.5 to 2 % of the height before mid thigh. `figure.body` does | `figure_check.anatomy` |
| Hips that swing like a gate | The hip joints are as far apart as the hips are wide | The joints lie a tenth of the height apart; the width of the hips is flesh and the top of the thigh bones | `figure_check.anatomy` |
| A stick figure with good joints | Waist, chest, thigh or calf more than a fifth under a measured adult | Thicken it; a slim adult's waist is 0.15 of the height wide, the thigh 0.10 thick | `figure_check.anatomy` |

## People of every age

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A child that reads as a small adult: the head | An adult head count on a small figure. The largest difference under about 8 years | `figure.body(age=...)`: 4.65 heads at 1, 5 at 2, 6 at 5, 6.7 at 8 | `figure_check.by_age`, at 1 to 2 years only |
| A child that reads as a small adult: the legs | Under about 5 years the legs are shorter against the body: the crotch is at 0.37 of the height at 1 and 0.42 at 2, not 0.48 | `figure.body(age=...)`. From about 8 years the leg share is the adult's | `figure_check.by_age`, at 2 years only |
| A child that reads as a small adult though head and legs are right | A nipped waist, a flat belly, round shoulder caps, a long neck: an adult's forms, shrunk | Fill the waist, let a baby's belly stand ahead of its chest, narrow the shoulders, shorten the neck. The age presets do (by eye, not measured) | eye |
| A child that is an adult made smaller | `scale` keeps every proportion | Build it with `age=`. Scale only between people of one age | `figure_check.by_age` at 2, else eye |
| Shorts torn off the outer thighs, bare shoulders on a child | `where()` cut by a width or height that suits an adult: a small child's hips are wider than its shoulder joints are apart | Tell arm from trunk by the distance to the arm's joints (`research_notes/People of every age/seven_ages.py`) | eye |
| An old person who reads as any adult | The body of 75 differs little: 3 % less height, from the trunk, and a slightly rounder back | `stoop=40` to 45 for a clear stoop in a still, and look from the side. For a figure that moves keep 35: from 40 the chest folds on the rig. Face, skin and hair are not built yet | eye |
| A head that floats behind a stooped neck | Placed at x = 0, y = 0, `neck_top` | `figure.Head(at=b.head_at)` | eye |

## Head and face

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Shade shapes on a face snap on and off as the sun goes round | Custom normals in flat groups: each group turns from lit to shade at once. Right for one fixed light, wrong for a free camera | For a game round them (`toon.round_normals`); keep drawn groups for `target='drawn'` (the targets page of `blender-art-director`) | `figure_check.face_shade` |
| Ears dark with the sun in front and lit with it behind | The head was rounded into a ball together with parts that stick out | Round the head without them, or make them parts of their own | `figure_check.face_shade` |
| Light breaks into a star round the mouth | Many triangles meet at one point and the normals are the mesh's own | Rings of quads round the mouth, or edited normals | `figure_check.mouth_fan` |
| A lumpy sculpt that has lost the likeness | Detail was added before the large shapes were right | Finish each stage over the whole head at the lowest resolution that holds it (`heads.md`) | eye |
| A realistic face looks uncanny, with dead eyes | The iris size is off, or the eyes are not separate balls under lids that have thickness | Make the eyes as separate balls and wrap the lids round them | eye |
| A face that is correct but lifeless | Perfect left and right symmetry | Finish it symmetric, then break it a little: a brow, a tilt of the head | eye |
| Lids or lips cannot close, and the face creases in the wrong places | No rings of quads round the eyes and the mouth | Build those rings first, then join the rest of the head to them (`topology.md`) | eye |
| A drawn face cannot blink or speak in the engine | Eyes and mouth were rebuilt for each picture, so the file holds one face | `figure.expressions()` builds them with shape keys; set them with `express()` | eye |
| Pinches at the crown and under the chin once the head is subdivided or rigged | `figure.Head` closes its top and bottom with one 96-sided face each | Fill the two small caps with quads, or leave the head unsubdivided (it is dense already) | `mesh_check.check` |
| UVs, weights or colours are gone after a remesh | A voxel remesh makes a new mesh and drops every data layer; it also ignores modifiers and shape keys | Remesh early, unwrap and weight afterwards; use Multiresolution once the clean base exists | eye |
| A head to match a drawing whose far eye turns to a sliver, or whose face is one flat slab | Round across the eyes (`Head()` keeps 67 % of the far eye at 30 degrees); or rows with no soft forms, or a high exponent over much of the face | `Head.from_cuts`: a band of about 2.8 at the eyes only, `form=` kept; `face(head, parts, table='anime')`; look at it grey, without eyes | `figure_check.face`, `figure_check.far_eye` |
| A child's face reads as a small adult, although the eyes are large | A pointed chin and a flat lower face: the plain head's jaw runs in a V. Big eyes alone do not make a child | `figure.Head(age=...)`: full lower cheeks, a low eye line, chin set back, small nose and mouth. Look at the outline, not at the eyes | eye |
| An old face reads as an adult with lines, or as lumps | The shape did not change: lids, eyes, nose, lips, ears and jaw line say age first. Several small bumps side by side read as damage | `figure.Head(age='elder')`: shapes broad and shallow, one fold from nose to mouth | eye |
| A face by age is wrong where it can be told: a grown head as round as a child's, grown eyes low, a child's eyes half way up | The head was built without an age, or with another one | `figure.Head(age=...)`; `face=` for one value | `figure_check.face` (only these; the rest of an age is drawn by eye) |
| A sound head is reported faulty once it is turned, scaled or on a bone | Measured along the world's axes against the size it was built with | Bring every point into the head's own space first (`mesh.matrix_world.inverted() @ o.matrix_world`) | `figure_check.face` |
| An old or wide-set ear shows through the side hair, or comes off a narrow jaw | The ear was placed by the width at its middle, and the locks took no notice of it | `figure.ears` and `figure.hair` on a head with `age=` or `face=` set the lobe on the skin and lead the locks round | eye |
| Drawn eyes, brows or mouth sunk in the skin, on each other or off the face; ears in the air; a folded skin | Controls or hand-given places pushed together | Bring them back inside the ranges of `figure.CONTROLS`, and set ears with `figure.ears` on the same head | `figure_check.face` |
| A drawn shape looks torn or see-through at one corner, or an engine drops it | A fan from one point folds over where the outline is not all visible from that point: a lid cutting an iris, an arched open mouth | Draw it as upright columns, as `Head(age=...)` does | eye |
| A face check reports a sound head as broken after Set Origin or Apply Transform | It measured in the object's frame, which both move away from the points | Fit the head's frame from the points it was built with | `figure_check.face` does |

## Body and joints

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| An elbow or knee folds flat in a deep bend (135 degrees), or creases in close-up | `figure.body()` is a fused voxel skin: no rings of edges round the arms, so the bend has nothing to fold along | Good for stills and soft bends; for close-up deformation or games lay a skin with loops over it: `figure.retopo(body)` | `figure_check.loops` |
| The light skin cuts a corner, misses a part or folds into the body | Its rings crossed: thin limbs (`limbs=.75`), arms held close to the body (`arms=60` and more) or a coarse source (`voxel` twice the default). Or it was moved or edited after it was laid | Run `figure_check.check(light)` on every light skin. Build the body nearer its defaults, subdivide once more, or lay it again after the body changes | `figure_check.fit` |
| Hundreds of pinching points reported on the kit body once it has a rig or subdivision | In the voxel skin about four points in ten are irregular, and some have six edges | Expected on this body: add no subdivision, and use `figure.retopo(body)` if it must bend cleanly | `mesh_check.check` |
| The skin swings round a joint instead of bending | The joint lies outside the skin | Move it to the middle of the limb, where a real joint is | `figure_check.inside` |
| One leg drags the other, or a strip of skin tears between them at the first step | The legs overlap and were fused into one skin (short, thick builds; legs modelled touching) | Keep a gap between the legs before fusing: `figure.body` does, keeping the outer outline and narrowing each leg on the inside | `figure_check.parted` |
| Poses and weights do not mirror | Under 97 % of the points match their mirror image | Model one half with a Mirror modifier (`build.mirror`) | `figure_check.sides` |
| The figure hovers, or the floor cuts off its feet | It floats above the ground, or is sunk into it | Move it until the soles rest on z = 0 | `figure_check.stance` |
| Mirror tools and `.L` and `.R` bones act in the wrong place | The figure stands off the centre line | Keep it on x = 0 | `figure_check.stance` |
| The figure is reported wider than it is tall | It is lying down, or was built with Y up | Stand it up: Z is up and the face looks toward -Y | `figure_check.stance` |
| A rotated part swings wide, and joints end up outside the skin | Parts are built in place with their origin at the world origin; joints and bones are world points | Turn and move the character through a rig, not by rotating the objects | `mesh_check.check`, `figure_check.inside` |
| Retargeted motion holds the arms at the wrong angle in an engine | The kit body rests in an A-pose (arms 38 degrees down); Godot's humanoid profile expects a T-pose | `figure.body(arms=0)` gives a T-pose, or use the importer's fix (Fix Silhouette in Godot) | eye |

## Skeleton before the rig

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| IK (a limb that follows a target) does nothing, and the limb looks stiff | The two bones of the limb lie on one perfectly straight line | Move the knee a little forward and the elbow a little back; one degree is enough | `figure_check.skeleton` |
| Pose mirroring and engine retargeting work backwards | `.L` bones lie on -X: the character's own left is +X when it faces -Y | Swap the names | `figure_check.skeleton` |
| Mirroring of poses and weights skips a bone, or the same pose bends the two sides differently | A side bone has no partner, or left and right bones do not mirror each other | Give every `.L` its `.R`: build one side and mirror it | `figure_check.skeleton` |
| A pair of bones is not treated as a pair | No side in the name while off the centre line; Blender does not read `armL` as a side | Name them `.L` and `.R`, or move them onto x = 0 | `figure_check.skeleton` |
| An engine refuses the skeleton, or part of the character stays behind | More than one bone has no parent | Give the skeleton one root that moves everything | `figure_check.skeleton` |
| A bone and all that hangs from it vanish | The bone has no length, so Blender deletes it | Give its head and tail different points | `figure_check.skeleton` |
| The rig comes out with wrong parents | A bone names its parent before the parent is listed | List parents first | `figure_check.skeleton` |
| The check names a parent that does not exist | A misspelt bone name, or a missing `.L` or `.R` | Correct the parent's name | `figure_check.skeleton` |
| A bone that stretches across the body | It starts far from the end of its parent: head and tail were probably swapped | Check the two points | `figure_check.skeleton` |
| The check answers `no bones` or `nothing to measure` | An empty bone list, or no mesh objects, was passed | Pass `body.bones` and the mesh objects | `figure_check.skeleton`, `figure_check.stance` |
| Armpits fold and automatic weights mix arm and side | The rest pose is no A or T pose: arms hang against the body, are raised, reach forward, or elbows and knees are bent | `figure.body(arms=38)` or `arms=0`; straighten the limbs to a few degrees | `figure_check.pose` |

## Clothes and hair

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Skin shows through the clothes | Part of the garment lies under the skin | Grow it with a larger gap, or take the covered skin away (`garment.hide_under`) | `figure_check.through` |
| Skin shows through the clothes only when the figure moves | The fit was judged standing, and a fold at hip or shoulder carries skin and cloth differently | `garment.let_out(body, [legs, shirt])`, then look at the poses; a chibi needs more room than an adult (shirt 1.6, trousers 3 times), and its deep sit is shallower (`garment.poses_of(body)`) | `garment.clip_test` |
| A hem goes thin or round once the cloth is subdivided | The rim rings are not creased: a square hem keeps 63 % of its thickness, a round one 83 %, creased ones 95 % | `garment.from_body(hem='soft' or 'hard')` creases them | eye |
| Hidden skin comes back in the game engine | It was hidden by a Mask modifier, which the glTF export leaves out | `garment.hide_under` deletes the faces | eye |
| Trousers show through the shirt worn over them | Both stand about as far off the skin, so each hem crosses the other layer | Give the outer one more offset (`tshirt` has twice the trousers'), and list garments innermost first so that `let_out` keeps the order | eye |
| Wide clothes look like a painted-on shell | A garment grown from the skin is as smooth as the skin | Grow it 3 cm out and let it fall: `figure.drape(cloth, body)`. It clings where the body is wider than the cloth, so cut skirts and coats wider first | eye |
| A garment dips under the skin it was grown from | Smoothing draws a coarse skin (a chibi, a light skin) inward by more than the gap | `figure.garment` lifts back whatever sank, each point straight out from where it grew, and none ends under the skin. If it still shows: the garment was edited afterwards, or it was grown from another skin than the one it lies on | `figure_check.through` |
| `figure.garment` stops with "nothing of the body is inside that range" | `where(point)` is true for no whole face; points are in world metres | Read the heights from `body.joints` | eye |
| The head with its hair looks like a box: two corners and a flat lid | Every lock hugs the skull, so the outline keeps its width to the top of the head and stops | Lay the hair on a dome, widest at the ears, a tenth of the head over the crown, all locks from one whorl (`figure.hair`) | `figure_check.hair_outline` |
| A lock of hair hangs in the air | Its path left the skull | Route it with `figure.on_head`, which hugs the skull and then hangs | `mesh_check.contact` |
| Eyes cannot turn, hair cannot swing, a coat cannot come off | The character is one skin: eyes, brows, hair or clothes have no part of their own, or share the material of the skin | Build each as an object, hair in at least five locks | `figure_check.segments` |

## Mesh health

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The figure is over a game budget before it is dressed | At 6 heads the kit body has about 43,000 triangles, the head 15,500 and the hair 39,000 | Aim for 35,000 to 70,000 in all (one shipped game's main characters): `figure.retopo(body)` brings the body to about 4,600 triangles, rebuild the hair as cards (flat strips), set `budget=` | `mesh_check.check` |
| Joints reported outside the skin of a scaled body | The scale is not applied, and the bones are world points | Apply the scale before the rig | `mesh_check.check`, `figure_check.inside` |
| A gap down the middle of the body | The mirror halves do not meet | `build.mirror` (clipping and merge on), with the middle points on x = 0 | `mesh_check.check` |
| Patches of skin shade the wrong way round | Faces point the opposite way to their neighbours, or the whole skin is inside out | Recalculate normals outside | `mesh_check.check` |
| Automatic weights fail or leave pieces behind (reported) | Loose points, points on top of each other, stray pieces | Delete loose, then merge by distance | `mesh_check.check` |
| Pinching where a rigged or subdivided mesh bends | N-gons (faces with more than four sides), many triangles, or six edges meeting at one point | Cut into quads; keep poles to three or five edges, where nothing bends | `mesh_check.check` |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `mesh.use_auto_smooth = True` | Gone since 4.1: use `build.smooth_by_angle(obj)`, which marks the sharp edges |
| `bpy.ops.object.shade_smooth(use_auto_smooth=True)` | A TypeError now: use `bpy.ops.object.shade_smooth_by_angle(angle=...)` |
| `mesh.calc_normals()` | Removed in 4.0 and not needed: delete the line |
| `edge.crease` or `bm.edges.layers.crease` | Since 4.0 a float attribute named `crease_edge`: `build.subdivide(obj, crease_angle=30)` writes it |
| `bpy.ops.object.transform_apply({'object': o}, scale=True)` | A dict as first argument fails since 4.0: `with bpy.context.temp_override(active_object=o, selected_editable_objects=[o]):` |
| `bpy.ops.mesh.looptools_relax()` for retopology | Not in a stock install since 4.2, when add-ons moved to Extensions: do not call it from a script |
| Fur and hair as a particle system, combed in particle edit | Particle hair still exists, but the Blender 5 way is a Curves object with the bundled hair node groups (Generate, Interpolate, Clump, Frizz, Trim); `object.quick_fur` builds one. Bare patches come from the group's Density Mask, not a vertex group on the emitter |
| Set an input of a bundled hair node group by its name | The names changed inside Blender 5: Generate Hair Curves has `Surface Rest Position` on 5.0 and 5.1, and `Resting Surface`, `Hair Surface`, `Attach to Surface` from 5.2. From 5.2 the group also asks where the surface comes from: with `Surface Source` left at `Attached`, a surface given as an object grows no hair. `build.set_input(m, 'Object', 'Surface Source', optional=True)`, every other input by all the names it has had, and `build.ignored_inputs(m)` afterwards: it names the surface when the group is not reading it |
| Pick a sculpt brush by `brush.sculpt_tool`, or by its name in `bpy.data.brushes` | `sculpt_tool` is gone: brushes are assets (`brush.asset_activate`) with a `sculpt_brush_type`, and the bundled set changes between releases |
| MakeHuman, exported to FBX, as the start of a character | MakeHuman is no longer developed; its successor MPFB is an extension, not part of Blender (not tried here). Never a dependency: `figure.body` builds the base |
