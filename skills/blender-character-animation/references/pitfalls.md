# Pitfalls: rigging and animation

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will. Four-legged animals have their own table in `references/four-legs.md`.

## Skeleton

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The check says "no armature in the scene", or a second character does not move and it said all was sound | No rig was passed and the active scene holds none, or only the first armature was looked at | Pass the rig: `rig_check.check(rig)`, or run `rig_check.every_rig()`, which the command does: every armature that moves a mesh, and a note on one that moves none | `rig_check.check`, `rig_check.every_rig` |
| Constraints, physics or the exported size misbehave, or automatic weights fail | The armature or the mesh is scaled and the scale is not applied | Apply the scale (Ctrl+A, Scale) before binding | `rig_check.check` |
| A bone is gone after leaving edit mode | It has no length, so it has no direction and Blender deletes it | Give its head and tail different points in `motion.rig` | `rig_check.check` |
| Mirroring a pose or weights skips one side, or moves the wrong one | A side bone has no partner (`hand.L` without `hand.R`), or a left name sits on the right | Add the partner bone, with the same name and the other ending, or swap the names | `rig_check.check` |
| Mirror tools ignore two bones that match in place | They are not named as a pair: Blender reads `arm.L`, `arm_l`, `LeftArm` and `L_arm`, but not `armL` | End the names in `.L` and `.R`; the character's own left is +X | `rig_check.check` |
| An engine imports several skeletons, or handles arrive as joints | Bones without a deforming parent: a forgotten parent, or a handle still marked as deforming | Give the skeleton one root, and name handles in `motion.rig(helpers=...)` so the export leaves them out | `rig_check.check` (game=True), `rig_check.gltf_report` |
| The same rotation bends two bones differently (left and right, or one and the next), a chain twists as it curls, or a knee turned by hand bends askew | Bone roll (the turn of a bone about its own length) differs, or leaves the side axes far from the line a joint folds about (the elbow and the two sides: `hand=True`) | Recalculate Roll, then Symmetrize; at a knee or elbow the X axis points across the joint | `rig_check.check` |
| Moving a hand or foot handle drags the whole body | IK (a limb that reaches for a handle) has chain length 0, which reaches to the root | Set it to the number of bones in the limb; `motion.ik` does | `rig_check.check` |
| An IK limb does not bend and misses its handle | The limb is drawn perfectly straight, so IK cannot tell which way to fold | Move the joint a few millimetres toward the bend in the rest pose | `rig_check.check`, `motion.ik` |
| A knee or elbow folds like a bird's or out to the side | At rest it is bent the wrong way or to the side, or not at all (fine for a rig that only gets rotations) | Move the joint a little the way it folds, and bind again | `rig_check.check` |
| A limb swings round a point beside itself and tears, or one side of it folds into itself | A bone lies outside the skin, or a joint hugs the front or back of its limb | Move the joint into the middle of the limb and bind again | `rig_check.check` |
| A knee or elbow turns as it likes | The IK has no pole target (a point that the joint aims at) | Set a pole target on the IK constraint, in front of the knee or behind the elbow | `rig_check.check` (hand=True) |

## Binding and weights

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Bones move, and the character or one part of it (hair, a shoe) does not | That mesh has no Armature modifier that points at this rig | Bind it with `motion.bind`, `motion.bind_chain` or `motion.bind_auto`; `motion.copy_weights` gives clothes the weights of the skin beneath | `rig_check.check`, `rig_check.skin_notes` |
| A mesh moves twice as far as the bones | Two Armature modifiers, or parented to a bone and also deformed by the same rig | Keep one modifier and parent the mesh to the armature object | `rig_check.check` |
| Raising one arm raises both | The Armature modifier sits above Mirror, so the copied half repeats the pose of the first half | Put Mirror above Armature; the bind helpers place it so | `rig_check.check` |
| The mirrored half still follows the first side's bone | Mirror hands the copy to `arm.R` only when a vertex group of that name exists | Add the partner groups (empty is enough); the bind helpers add them | `rig_check.check` |
| A second bind changes nothing | The weights went into `arm.001`, a group that no bone reads | Remove those groups and bind once; the bind helpers reuse the old groups | `rig_check.check` |
| Armature modifier listed below Subdivision, Multires, Bevel or Solidify | Bones then move the heavy smoothed mesh, and smoothing cannot follow the bend | Put Armature first; the bind helpers place it before smoothing | `rig_check.check` |
| Points stay behind when the character moves | No weight on any deforming bone; Blender's own automatic weights can fail with only a warning | Weight them, or bind again with `motion.bind_auto` | `rig_check.check` |
| An engine moves some points differently from Blender | Their weights do not add up to 1, which Blender hides and its own automatic weights leave so, or sit on a control bone, which Blender skips | Normalize All (from a script pass `lock_active=False`); remove the control bone's group | `rig_check.check` |
| Skin moves differently in the engine | A point follows more than four bones, and most engines keep four | Limit Total to 4, then Normalize All; `motion.bind_auto` keeps four | `rig_check.check` (game=True), `rig_check.gltf_report` |
| One leg pulls the other thigh, or a finger pulls its neighbour | Weights have leaked across the middle of the body | Repaint, or bind with the legs apart; `motion.bind_auto` cuts weight from the other side and leaves the hands of `figure.retopo(fingers=True)` with the weights they were built with | `rig_check.check` |
| A headband or teeth bend like rubber or stay behind a nod, or the jaw stays behind when the head turns | A hard part shared between two bones or weighted to the neck; a jaw bone that hangs from the neck | Bind the whole part to one bone with `motion.bind`; set the jaw's parent to the head | `rig_check.check` |
| A mesh lands at twice the offset after a bind in a script | `matrix_world` is out of date until Blender updates the scene | Call `bpy.context.view_layer.update()` after moving things; the bind helpers do | eye |

## Deformation

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A joint goes thin like a bent straw | The bend falls on one loop, and the skin keeps under 85 percent of its volume | Add loops at the joint, or spread the bend over three loops; Preserve Volume helps only inside Blender | `rig_check.stress` |
| A spike or a torn patch when a joint bends | Points nearby follow the wrong bone or none: an edge grows more than 2.5 times | Repaint those points | `rig_check.stress` |
| Skin folds into itself inside a bend | A face shrinks below a fifth of its area | Spread the weights over a wider band, add loops on the outside of the bend, or add a helper bone | `rig_check.stress` |
| Shoulder or hip folds when the arm is raised or the thigh comes forward | The blend at a ball joint is too narrow for the flesh round it: a face on the inside shrinks to a few percent | `motion.bind_auto` blends as wide as the bone lies deep (`blend=1.3`); raise it for a heavier build, or repaint, or add a helper bone | `rig_check.stress` |
| A limb drags a strip of the body or of the other leg with it, however the weights are set | The two are one skin: a voxel remesh fused them where they touch (short, thick builds) | Model the limbs with a gap between them before binding (`figure.body` keeps one; `figure_check.parted` in the character skill measures it); weights cannot part one skin | `rig_check.stress` |
| Skin on one limb follows the bone of a limb beside it | Nearest-bone weights: a hand hanging by the thigh is nearer to the thigh's skin than the thigh's own bone | `motion.bind_auto` counts a bone only where a straight line to it stays inside the body | `rig_check.stress` |
| A forearm thins like a sweet wrapper when it twists | Linear skinning, all a game engine has, loses volume in a twist: about 13 percent on a tube at 90 degrees | `motion.twist(rig, 'forearm.L')` after binding: a wrist turned a quarter keeps 74% of its girth without, 78% with one twist bone, 91% with two, 95% with three. Preserve Volume fixes it only inside Blender | `rig_check.poses` |
| The child of a stretched bone goes skewed | `motion.pose` with `stretch=` passes the stretch to child bones, and a rotated child then shears | Use stretch on end bones or for a whole-body squash | eye |
| Every joint passes alone, and the skin tears when both arms go up or the figure sits | Two joints bend together; or a limb twists, which `stress` never does | Bind the light skin with `carry_weights`; `motion.twist` in the forearm; a corrective shape for the pose | `rig_check.poses` |

## Keys and timing

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A clip is assigned but nothing moves (4.4 and later) | The action has no slot (the part of an action that belongs to one object) | Assign it with `motion.clip`, which picks or makes the slot | `rig_check.motion_notes` |
| Keys exist but nothing moves | Every key holds the same value | Key a different pose on at least one frame with `motion.pose` | `rig_check.motion_notes` |
| A bone spins the long way round between two keys | The two keys sit on opposite sides: a quaternion and its negative are the same pose | Run `motion.same_way(rig)`; `motion.pose` runs it for you | `rig_check.motion_notes` |
| A big turn speeds up and slows unevenly, or a full spin does nothing | Over 120 degrees between two keys: a bone takes the short way, and at 180 it may go either way | Add keys in between: 0, 120, 240, 360 | `rig_check.motion_notes` |
| A planted foot skates over the ground | It moves more than 5 mm in a frame while it is down: the stride does not match the travel of the body | Pin it with `motion.ik` and key the handle still, or match the stride to the travel | `rig_check.slide` |
| A run from `runs` has a hand off the sword, a foot or hand short of its place, the point in the ground, an upper arm that whips round, or a forearm wrung about itself | Legs under 38 % of the height, settings out of reach (`twist`, `roll` and `lean` for the arm), too long a blade, or arms drawn level or higher at rest | Read the `notes` of `run()`; build 5 to 8 heads, and see `sword-runs.md` | `runs.run` |
| `slide` reports a run from `runs` as skating, or the feet skate as the character moves | The run is in place, or the character moves at another speed than `run()` returns | Move it at `speed`; check as `sword-runs.md` shows | `rig_check.slide` |
| A foot creeps over the ground, and `slide` says it stays put | A few millimetres on each frame are under its line and add up over the contact | As above; `motion.foot_strip` holds every frame of a contact against the first | `motion.foot_strip` |
| An engine lists the second character's clip as `idle.001` | Another character in the scene has a clip called `idle`. `motion.clip` leaves that one alone, gives the new one a number and says so | Give each character's clip its own name, such as `fox_idle` | eye (`motion.clip` prints it) |
| A figure looks broken though the skin holds, or a held pose seems to fall over | A joint goes further than any person's (references/joints.md), a hinge bends sideways, or the weight stands outside the feet (a chair that is not part of the figure is not seen). No verdict: the rig is drawn leaning, or is shown at rest | `joints.raise_arm`, `bend_elbow`, `bend_knee`, `look` and `bend` stay on the joint's axis and share the movement; `pose(..., meant=True)` for a cartoon | `motion.pose` (refuses), `joints.check`, `joints.balance` |
| A walk skates, marches or limps; a jump floats, drops like a stone or stops dead | Feet and ground differ in speed, a foot stands for more or less than 60 % of the cycle, one knee bend instead of two, hips out of step, arms with their own leg, or a speed at which people run; a time in the air that is not `sqrt(8 h / g)`, knees that do not give, a dip faster than a fall | `gait.walk`, and move the figure at the `speed` it returns; `gait.jump(r, height=.3)`, where a longer jump must be a higher one. Both refuse a clip whose keys were changed by hand, and legs that were scaled: `name=`, or set them back | `gait.walk_notes`, `gait.jump_notes` |

## Loops

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The pose jumps where the loop repeats | First and last key hold different values | Key the first pose again on frame start + length | `motion.check_loop`, `loop_notes` |
| The loop kicks at the join | The speed into the last key differs from the speed out of the first | Let the motion rest at the join (`motion.ease`), or keep it moving the same way through it | `motion.check_loop`, `loop_notes` |
| `check_loop` passes but the loop still jumps | Without `posed=True` it reads the curves, not the posed skeleton, so a seam made by an IK target, a constraint or a driver passes | `check_loop(rig, 24, posed=True)`, then make whatever moves the bone end where it began. The seam panel of `motion.moments` shows where | `motion.check_loop` (posed=True), `motion.moments`, `rig_check.gltf_report` |
| The skeleton closes, and the face or a light jumps at the join | A shape key, a material or another object does not come back; no check of the bones sees it | Look at what glows in the seam panel and key its first value again at the end | `motion.moments` |
| A game loop snaps or runs one frame short | The clip was cut before the repeat: right for rendered frames (`motion.frames` stops one short), wrong for a game clip | Keep the repeated pose as the last key of a game clip | `rig_check.gltf_report` |
| A loop plays once in Godot, or the loop check stays silent | Godot loops a clip only if its name starts or ends with loop or cycle; the report tests only clips with loop in the name | Name it with `motion.clip(rig, "walk-loop", new=False)` | eye |

## Looking at the motion

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A sheet shows a fault that was put right, or misses a new one | Its frames were rendered before the last edit | Render again: `motion.strip` and `motion.join` refuse such frames and say since when the scene is as it is | `motion.strip`, `motion.join` |
| The seam panel is black although the loop jumps | Nothing is lit or in view, or the camera looks along the jump | Light it, point the camera at what moves, look from another side | `motion.moments` |
| `strip` or `join` refuses frames though nothing was edited | Another scene or Blender version is open than the frames were made in, an object has a new name, or the next clip keys something the last one leaves alone | Open the right one, key that in both clips, or pass `stale=True` when old pictures are what you want | eye |

## Export to glTF and game engines

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The mesh arrives but does not follow the bones | No skin in the file | Export armature and mesh together, with the Armature modifier still on; `motion.export_gltf` does | `rig_check.gltf_report` |
| The character arrives with no clips | No animation in the file | Make clips with `motion.clip`, which keeps each on an NLA track, and export with `motion.export_gltf` | `rig_check.gltf_report` |
| An engine lists a clip as `heroAction`, or with no name | Blender names an action after its object unless told otherwise | Name it with `motion.clip(rig, "idle", new=False)` before the export | `rig_check.motion_notes` (game=True), `rig_check.gltf_report` |
| An engine lists a clip that is 0 seconds long, or an FBX lacks a clip | The clip was started after the poses and holds no keys: glTF writes it with no length, FBX does so for the current clip and leaves the others out. Or it holds one key: a pose. FBX also leaves out a whole clip when one curve is for a bone that is gone, and has no takes for shape keys | Call `motion.clip` before the poses of each clip, or `clip(rig, name, new=False)` after them; key a pose that needs a length on two frames; remove the curves of a bone that is gone | `rig_check.gltf_report`, `rig_check.fbx_report`, `motion.export_fbx` |
| A looping clip holds its first pose a moment each time round | Blender writes frame 1 at 1/24 second, not at 0 | Export with `motion.export_gltf`, which slides clips to zero | `rig_check.gltf_report` |
| The character arrives the wrong size, or physics misbehaves | A scaled armature or mesh is written as a scaled node | Apply the scale in Blender and export again | `rig_check.gltf_report` |
| Face shapes are missing in the engine | A modifier other than Armature stops shape keys (blend shapes) from being written | Apply or remove that modifier first | `motion.export_gltf` |
| The character arrives plain white and glowing | A cel material is worked out from the light inside Blender: the file holds none of it | Rebuild the look in the engine from its colours, or show rendered frames. Do not bake it | `rig_check.gltf_report` |
| A material arrives plain white, with no pictures | It is built from procedural nodes, which only Blender reads | Bake it to pictures first (blender-textures: uv_bake.bake_set) | `rig_check.gltf_report` |
| The outline is missing in the engine | An outline made by a modifier is not written, and applying modifiers on export drops the shape keys | An outline that is part of the mesh (blender-cel-shading: toon.ink_mesh): one mesh, one skin, one set of shape-key weights | `motion.export_gltf` |
| A viewer or engine refuses the whole file | Mesh compression (Draco, meshopt) puts an extension in the file's required list, and a reader without the decoder must stop. Seen with files compressed by Blender 5.3.1 and 5.0.1 and with a meshopt file from gltfpack: three.js refuses them until a decoder is set and then loads them whole, with outline, shape keys and skin; Godot 4.6 refuses them at import, having no decoder | Export without compression unless the target is known to read it | `rig_check.gltf_report` |
| Compression was asked for and the file is no smaller | This Blender has no compression library: the `bpy` Python module for 5.3 logs an error and writes the file uncompressed. The Blender program from blender.org has both (5.3.1: a rigged arm of 330 KB became 22 KB with Draco and 92 KB with meshopt). Blender 5.0 and 5.1 have no meshopt export at all | Compress with the Blender program; `required` in the report of `rig_check.gltf_report` shows whether it happened | eye |
| A loop cannot be checked in a compressed file | meshopt compresses the animation keys with the mesh, so the end pose cannot be read from the file: `closed` is None for that clip. Draco leaves the keys as they are | Check loops on an uncompressed export | `rig_check.gltf_report` |
| A strict reader calls the file invalid | A material reads a picture and the mesh has no UV map, whether the picture feeds a surface, a glow or a flat colour: Blender 5.3 writes texture coordinate set -1, and 5.0 names a set the mesh does not have | Unwrap the mesh before the export | `rig_check.gltf_report` |
| A sun arrives at tens of thousands and the scene is burnt out | A change of unit, not a fault: W/m2 in Blender, lux in the file, times 683 | Leave lights out of the export (the default), or set the exposure in the engine | `rig_check.gltf_report` |
| A validator warns that a skinned mesh is not a root node | Blender writes the mesh as a child of its armature; a reader ignores the mesh node's own transform | Nothing, as long as the mesh carries no transform of its own: apply it in Blender | eye (the Khronos validator) |
| A Rigify rig arrives as many loose skeletons | It is not made for direct export: the human rig has 706 bones and 98 separate deform roots | Export a flattened deform skeleton: one tree of deform bones | `rig_check.check` (game=True), `rig_check.gltf_report` |
| An FBX character looks right in the engine, but its root shows Scale 100, and a prop attached to it is a hundred times too big | Blender's default ("Apply Scalings: All Local") writes centimetres and puts scale 100 on the armature node. Measured in Godot 4.6: bones and skin stand at the right size under a rig node of scale 100 | Export with "FBX Units Scale": `motion.export_fbx` | `rig_check.fbx_report` |
| The FBX opens perfectly in Blender, and is still wrong in the engine | Blender's importer undoes the unit and the node scale, so every such file looks right there | Read the file itself, not the re-import | `rig_check.fbx_report` |
| Extra bones named `hand_end`, `head_end` in the engine | "Add Leaf Bones" is on by default | Turn it off; `motion.export_fbx` does | `rig_check.fbx_report` |
| A baked normal map shades in diagonal streaks in the engine, hand-set and weighted normals arrive wrong from an FBX, or it has lost its shape keys | The FBX exporter's own cut into triangles, and a Triangulate modifier, take other diagonals than Blender draws; the exporter's cut also loses custom normals; a Triangulate modifier that is applied drops shape keys | `motion.export_fbx` and `export.prop` cut a copy as drawn (`rig_check.cut_for_fbx`) | `rig_check.normals_apart` |
| Textures are missing on the other computer | The file names pictures by path, or a picture existed only in memory and could not be written | Save or pack pictures, export with them embedded; `motion.export_fbx` does and names the ones it could not | `rig_check.fbx_report` |
| FBX clips are listed under the rig's name, an upright bar and the clip's name, and after a round trip through Blender's old importer (`import_scene.fbx`) the rig's name is there twice | The exporter names a take after the object and the action, and the old importer adds the object again | Expect the prefix in the engine; import with `wm.fbx_import`, which keeps the name as it is | `rig_check.fbx_report` |
| The FBX was right in Godot and is 100 times off, lying down or without its root in Unity, Unreal or Maya | Each importer has switches of its own for units, axes and the root bone. Only Godot 4.6 was run against `export_fbx` | Look at the first import in the program the file is for, before building on it | `rig_check.fbx_report` |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `obj.animation_data.action = act` is enough | An action assigned without a slot moves nothing; `motion.clip` sets `action_slot` too |
| `action.fcurves`, `action.groups`, `action.id_root` | Removed in 5.0: `motion.of(obj)` reads the curves of an object, `motion.curves(action)` all of an action |
| `fcurves.new(path, index=0, action_group='x')` | 5.x: curves are made on the channelbag of a slot and the argument is `group_name`; `motion.key` or `keyframe_insert` does it for you |
| `bone.select = True` (also `select_head`, `select_tail`) | Removed from `Bone` in 5.0: use `PoseBone.select` in pose mode, or the edit bone in edit mode |
| `bone.layers`, `armature.layers`, `pose.bone_groups` | Gone since 4.0: bone collections (`armature.collections`, then `collection.assign(bone)`); colours are on `Bone.color` |
| `bpy.ops.anim.convert_legacy_action()`; `bpy.ops.poselib.new()` (the old pose library) | The first: still there on 5.0, gone from 5.1, and never needed: every action already has slots. The second: gone: poses are assets, made with `poselib.create_pose_asset` and used with `poselib.apply_pose_asset` |
| NLA tracks with the same name export as one glTF clip | Tracks are merged by the action they use: one action per clip, named with `motion.clip` |
| Export a character as Collada (`.dae`) | Removed in 5.0: `motion.export_gltf`, or FBX |
| FBX import only through the add-on (`import_scene.fbx`) | Still there, beside the built-in `wm.fbx_import`; export is `export_scene.fbx` |
| Clips assembled in the video editor through `sequence_editor.sequences` | `sequence_editor.strips` |

## Sockets, events and properties

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The sword's attachment point is not in the game | The empty is not on a bone, or on a helper bone that no export writes | `motion.socket` on a deform bone | `motion.export_gltf` |
| An attached thing is offset or swings off its place on some frames, in Godot only | The import's animation optimizer drops keys it takes to be near enough: 12 mm at a socket on one frame of a 60 degree swing (Godot 4.6) | Import settings of the file, AnimationPlayer, Optimizer off | eye |
| A footstep sound never plays | The marker lies before the first key or after the last, so the time is outside the clip | Move it into the clip's frames | `motion.export_gltf`, `rig_check.gltf_report` |
| A footstep sounds twice at the turn of a loop | Events on both the first and the last frame, which are one moment in a loop | Keep the one on the first frame | eye |
| A custom property is not in the file | Only the names in `props=` are written, and only from objects, not from mesh data or bones | Put it on the object and name it | `motion.export_gltf` |
