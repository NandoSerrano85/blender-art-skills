# Rigging, skinning and character animation export in Blender: beginner pitfalls, expert corrections and checkable rules (as of December 2026)

Scope: Blender 4.2 LTS, 4.5 LTS and 5.x (5.3.1 is the newest tested here). Written to improve `skills/blender-character-animation/` (`scripts/motion.py`). The skill was being edited by another session while these notes were written; unless a finding says "working copy", statements about the skill refer to the committed version `e4f0e5a`. The last section gives the status of each item in the working copy.

**How to read the evidence tags.** Direct fetching of docs.blender.org, developer.blender.org, docs.godotengine.org and khronos.org was blocked by this session's network settings, so three kinds of evidence are used and every finding is tagged. Repository versions read: glTF specification source at commit 748284c (22 Dec 2026), glTF-Blender-IO at 18ed65a (15 Dec 2026), Godot documentation at a272665 (10 Dec 2026), Blender source at 5087d6f (24 Dec 2026); links to registry.khronos.org and docs.godotengine.org point to the published pages built from those sources.

- **[T] Tested here.** Measured in this session with the `bpy` Python module: 5.3.1, and where stated also 4.5.18 LTS and 4.2.23 LTS. The scripts are saved beside these notes in `rigging_animation_probes/` and can be re-run (`python probe_*.py`). These are the strongest claims in the notes.
- **[P] Primary text read in full.** Read from the official source repository of the document or code: the glTF 2.0 specification source, the glTF-Blender-IO manual page source, the Godot documentation source, Blender's C++ source on the official GitHub mirror, and the exporter and Rigify add-ons bundled with Blender 5.3.1.
- **[S] Search summary only.** The page was found and summarised by the search tool but could not be opened here. The URL is real; the exact wording is unverified. Treat as a lead, strongest when it is an official manual or release-note page.

---

## 1. What are the most common beginner rigging mistakes, their symptoms and fixes?

### Takeaway
Most broken beginner rigs fail for a short list of mechanical reasons that produce no error message: transforms not applied, bones left as deforming controls with no single root, limbs drawn perfectly straight, IK left at its default chain length, the Armature modifier in the wrong place relative to Mirror, and weights that are missing, unnormalised or bleeding between neighbouring limbs. Almost all of them can be detected by a script before anyone looks at a render.

### Cited Findings

**Transforms, origins, rest state**
- [T] An armature object with scale 2 that is not applied is exported to glTF as a node with `scale [2, 2, 2]`; the problem travels into the game file instead of being fixed by export. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [P] The FBX exporter's own scale option carries the warning "Some importers do not support scaled armatures!" — [io_scene_fbx/__init__.py](https://github.com/blender/blender/blob/main/scripts/addons_core/io_scene_fbx/__init__.py)
- [P] Godot's documentation recommends applying the object transform in the modelling program before export (its stated reason is 3D selection in the editor), and says the mesh must not be deformed by bones at export: reset the skeleton to its rest pose first. — [Godot: Model export considerations](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)
- [P] In glTF a skinned mesh ignores the transform of the node that holds it; only the joints move it. The Khronos validator reports `NODE_SKINNED_MESH_NON_ROOT` ("Parent transforms will not affect a skinned mesh") as a warning. So a mesh whose origin or parent transform differs from the armature's can look right in Blender and wrong elsewhere. — [glTF 2.0 spec, Skinned mesh instantiation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#instantiation-skinned); [glTF-Validator ISSUES.md](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)
- [T] `matrix_world` is stale until the dependency graph runs. A rig moved by a script (`rig.location = (3, 0, 0)`) still reports an identity `matrix_world` in the same script; binding at that moment put the mesh at x = 6 instead of 3 and gave every vertex to the wrong bone. Same result on 4.2, 4.5 and 5.3. Fix: `bpy.context.view_layer.update()` before reading any `matrix_world`. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [S] A search across beginner rigging guides reported unapplied scale as the most repeated problem ("a classic source of broken rigs") with the fix of applying transforms (Ctrl+A) before binding; also bone rolls that differ from the neighbouring bone, straight knees and elbows before IK, and trusting automatic weights without test poses. The summary did not say which guide made which point; the two top results are linked. — [strayspark.studio guide](https://www.strayspark.studio/blog/how-to-rig-a-character-in-blender-2026); [cada-edu guide](https://cada-edu.com/guides/rigging-in-blender-how-to-rig-a-character-for-games)
- [P] Automatic weights are computed in world space (vertices are multiplied by the object matrix first), so unapplied object scale does not by itself break bone heat; envelope weights explicitly multiply bone radii by the armature's scale. — [armature_skinning.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/armature_skinning.cc)

**Bone roll, naming, symmetry**
- [S] The Blender manual defines roll as part of the rest pose (rotation about the bone's length), says it matters after editing or when using Euler rotation, and documents Recalculate Roll (Shift+N) with Local Tangent, Global axis, Active Bone, View and Cursor options, plus Clear Roll (Alt+R). — [Blender manual: Bone Roll](https://docs.blender.org/manual/en/4.4/animation/armatures/bones/editing/bone_roll.html)
- [T] `bpy.ops.armature.calculate_roll` accepts `POS_X, POS_Z, GLOBAL_POS_X, GLOBAL_POS_Y, GLOBAL_POS_Z, NEG_X, NEG_Z, GLOBAL_NEG_X, GLOBAL_NEG_Y, GLOBAL_NEG_Z, ACTIVE, VIEW, CURSOR`; the default is `POS_X`. — [probe_api.py](rigging_animation_probes/probe_api.py); [probe_patterns.py](rigging_animation_probes/probe_patterns.py)
- [T] Bones created by script with roll left at 0 come out mirror-consistent for `.L/.R` pairs (the right bone's X axis is the negated mirror of the left one), so roll 0 is not asymmetric. What roll 0 does not give is a hinge axis that lies in the bend plane of each limb. — [probe_more.py](rigging_animation_probes/probe_more.py)
- [S] The manual's naming page says Blender pairs bones by a left/right marker that may be a suffix or prefix, upper or lower case, "L/R" or "left/right"; Symmetrize ignores a bone whose side cannot be determined; Auto-Name adds `.L` for positive X and `.R` for negative X. — [Blender manual: Naming](https://docs.blender.org/manual/en/latest/animation/armatures/bones/editing/naming.html); [Blender manual: Symmetrize](https://docs.blender.org/manual/en/4.0/animation/armatures/bones/editing/symmetrize.html)
- [T] `bpy.utils.flip_name` recognises `arm.L`→`arm.R`, `arm_l`→`arm_r`, `Left_arm`→`Right_arm`, `LeftArm`→`RightArm`, but **not** `armL` (returned unchanged). A script can use `flip_name(name) != name` as the test for "Blender understands this as a sided bone". — [probe_more.py](rigging_animation_probes/probe_more.py)
- [P] X-mirrored automatic weights look up the partner vertex group by the flipped bone name, so wrong side names silently disable mirroring. — [armature_skinning.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/armature_skinning.cc)
- [P] Godot's retargeting "Fix Silhouette" option "may not work for fixing bone roll": bad roll is not something an engine importer repairs. — [Godot: Retargeting 3D skeletons](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/retargeting_3d_skeletons.html)

**Hierarchy: parents, root, deform flags**
- [T] A new edit bone has `parent = None`, `use_connect = False`, `use_deform = True`, `inherit_scale = 'FULL'`, roll 0. A script that forgets a parent therefore creates a second root, and every helper bone is a deforming bone until told otherwise. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [T] A rig with one unparented IK target bone exports to glTF with two skeleton roots (`root`, `ik_target`). After marking helpers `use_deform = False` and exporting with Export Deformation Bones Only, the same rig exports one root, and a deform bone that was parented to a control is re-parented to its nearest deforming ancestor. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [S] Epic's FBX import error page says the importer accepts one root per mesh: with multiple roots the vertices are weighted to the root bone, unweighted vertices also fall back to the root, and bone names must be unique. — [Epic: FBX import errors](https://dev.epicgames.com/documentation/unreal-engine/fbx-import-errors-in-unreal-engine)
- [S] An agent pipeline write-up reports that a utility bone left at the origin with `use_deform = True` receives weights from automatic weighting across the whole mesh; the fix is to clear the flag and re-bind. — [DEV: AI-orchestrated 3D asset pipeline](https://dev.to/aleksandr_kossarev_e23623/ai-orchestrated-3d-asset-pipeline-from-jpeg-to-game-ready-glb-without-touching-blender-1akf)
- [P] Rigify applies exactly this rule mechanically: after generation, `bone.use_deform = name.startswith("DEF-")`. — [rigify/generate.py](https://github.com/blender/blender/blob/main/scripts/addons_core/rigify/generate.py)

**Straight limbs, IK chain length, pole**
- [T] An IK chain whose two bones are exactly collinear does not solve at all: with the target raised 0.1 m and 0.3 m the knee did not move and the foot missed by the full 0.1 m and 0.3 m. A pre-bend of 1 mm on a 0.5 m bone (0.11°) was enough for the solver to reach the target with zero error and to bend toward the pre-bent side. Same on 4.2, 4.5, 5.3. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [T] A new IK constraint has `chain_count = 0`, `use_stretch = True`, `iterations = 500`. With 0 the solver used the whole parent chain: the hips rotated 0.9° and the **root bone 8.7°** for a small foot move. With `chain_count = 2` only thigh and shin moved. — [probe_more.py](rigging_animation_probes/probe_more.py)
- [S] The manual's IK page: Chain Length counts bones from the owner up through its ancestors; the Pole Target sets the roll of the chain (elbow or knee direction); Pole Angle is a rotational offset. — [Blender manual: Inverse Kinematics constraint](https://docs.blender.org/manual/en/latest/animation/constraints/tracking/ik_solver.html)
- [S] Community guides add that pole angle 0 points the first bone's local X axis at the pole, so the usual corrections are 0, ±90 or 180 degrees depending on roll. Not confirmed on the official page. — [geturna.com IK guide](https://geturna.com/en/guides/ik-rig-blender)

**Automatic weights ("Bone Heat Weighting: failed to find solution for one or more bones")**
- [P] The failure is only a warning. `heat_bone_weighting` sets the error string when the linear solve fails for a bone, and the caller does `BKE_report(reports, RPT_WARNING, error)`; the operator still finishes, the Armature modifier and parenting are still created, and the failed bones' groups stay empty (weights are cleared before each solve). — [armature_skinning.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/armature_skinning.cc); [meshlaplacian.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/meshlaplacian.cc)
- [P] How it works, which explains the folk causes: each vertex gets heat only from bones it can "see" (a ray from vertex to bone must not hit the mesh); a vertex that sees no bone has zero heat; distances are clamped at 1e-4 in world units; solved weights below 0.025 are deleted and those between 0.025 and 0.05 are faded. If a Subdivision Surface modifier is present, limit-surface positions are used. — [meshlaplacian.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/meshlaplacian.cc)
- [S] Reported causes: loose or stray vertices, disconnected pieces inside one object (teeth, eyes), duplicate or overlapping vertices, an unapplied Mirror modifier, very small or very large scale, bones outside the mesh or with no surface to attach to. Reported fixes: Merge by Distance and Delete Loose; separate the pieces, weight each, rejoin; scale mesh and rig up by 10 (some needed 20), weight, scale back; weight all bones except the failing one. — [Blender bug T51250](https://developer.blender.org/T51250); [Blender issue #127345](https://projects.blender.org/blender/blender/issues/127345); [CG Cookie forum thread](https://blog.cgcookie.com/forums/topic/bone-heat-weighting-failed-to-find-solution-for-one-or-more-bones/); [GameDev.tv thread](https://community.gamedev.tv/t/help-bone-heat-weighting-failed-to-find-solution-for-one-or-more-bones/249094); [note.com memo](https://note.com/kunshomo_/n/n2b8381bfa06a?hl=en); [jessyleite.dev](https://jessyleite.dev/posts/blender-bone-heat-weighting-failed/)
- [S] One 2026 test reports automatic weights failing at every small height tried (1, 5, 10, 12 cm) and on a mesh split into many pieces. — [voyager.so: Blender rigging](https://voyager.so/blog/blender-rigging)
- [T] **Not reproduced here**, which contradicts the previous finding for simple meshes: on 4.2.23, 4.5.18 and 5.3.1, `parent_set(type='ARMATURE_AUTO')` returned `{'FINISHED'}` with every vertex weighted for a 2 mm tall tube, a 1 mm dense icosphere, two coincident shells, a shell nested in a shell, 40 closed parts inside a shell, flipped normals, zero-area faces, a loose vertex and an open sheet. The failure is real (it is in the source) but data-dependent; scale alone did not trigger it. — [probe_skill.py](rigging_animation_probes/probe_skill.py); [probe_more.py](rigging_animation_probes/probe_more.py); [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [S] The manual warns that automatic weights can give unwanted deformation on complex meshes, and that if the mesh already has groups named after the bones, automatic and envelope weighting overwrite them. — [Blender manual: Armature Deform Parent](https://docs.blender.org/manual/en/dev/animation/armatures/skinning/parenting.html)
- [S] Auto-Rig Pro's FAQ calls weak results on some topologies and very dense meshes "a current limitation of the Blender automatic weight solver". — [Auto-Rig Pro FAQ](https://lucky3d.fr/auto-rig-pro/doc/faq.html)

**Weights: normalised, non-zero, limited, not bleeding**
- [T] Blender's own automatic weights are not normalised. On a clean tube 160 of 400 vertices had weight sums between 0.976 and 0.999 (the deleted small weights are not redistributed). Blender hides this because the Armature modifier divides by the total at deform time. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [P] glTF: weights must be non-negative; joint indices with non-zero weight must be unique per vertex; with float storage the sum "SHOULD be as close as reasonably possible to 1.0", recommended epsilon 2e-7 times the number of non-zero weights; with normalised-integer storage the sum MUST be exactly 1.0. The validator raises `ACCESSOR_WEIGHTS_NON_NORMALIZED` as an **error**. — [glTF 2.0 spec, Skinned mesh attributes](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skinned-mesh-primitive-attributes); [glTF-Validator ISSUES.md](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)
- [T] Blender's glTF exporter renormalises: exported weight sums were exactly 1.0 from unnormalised input. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [P] glTF: "A skinned mesh primitive cannot have vertices not affected by skinning"; a vertex with all-zero weights has no transform at all. — [glTF 2.0 spec, Skinned mesh instantiation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#instantiation-skinned)
- [S] Manual, weight tools: Normalize All makes each vertex sum to 1 across unlocked groups; Clean removes weights under a limit and can create unweighted vertices unless Keep Single is on; Limit Total removes the lowest weights down to a count; Auto Normalize keeps deform groups summing to 1 while painting. — [Blender manual: Editing weights](https://docs.blender.org/manual/en/latest/sculpt_paint/weight_paint/editing.html); [Blender manual: Weight paint options](https://docs.blender.org/manual/en/latest/sculpt_paint/weight_paint/tool_settings/options.html)
- [T] Operator defaults: `vertex_group_limit_total(limit=4)`, `vertex_group_clean(limit=0.0, keep_single=False)`, `vertex_group_normalize_all(lock_active=True)`. Note `lock_active=True`: from a script pass `lock_active=False` or the active group is left untouched. — [probe_patterns.py](rigging_animation_probes/probe_patterns.py)
- [P] Influence limits: Blender's glTF exporter writes 4 by default (`export_influence_nb = 4`) and its manual says values other than 4 or 8 "may appear incorrectly in many viewers"; the glTF spec lets a client support only one set of four; Godot offers "4 Influences (Compatible)" or all (up to 8). — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst); [glTF 2.0 spec](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skinned-mesh-primitive-attributes); [Godot: Import configuration](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/import_configuration.html)
- [S] Unity's skin-weight quality options are one, two, four or unlimited bones per vertex. Unreal's default mode uses a fixed count, "typically 4 or 8 depending on the target platform", and clamps higher counts; unlimited mode is in practice capped at 12. — [Unity: QualitySettings.skinWeights](https://docs.unity3d.com/ScriptReference/QualitySettings-skinWeights.html); [Epic: Skeletal mesh rendering paths](https://dev.epicgames.com/documentation/unreal-engine/skeletal-mesh-rendering-paths-in-unreal-engine); [Epic community: Rigging and animation](https://dev.epicgames.com/community/learning/tutorials/37DV/unreal-engine-rigging-animation)
- [T] Distance-only weighting bleeds between neighbouring limbs. On the skill's own body with `bind_auto`, 51 vertices on the left side (x > 2 cm) carry more than 5% weight from right-side bones. Bone heat avoids this by its visibility test; pure distance does not. — [probe_body.py](rigging_animation_probes/probe_body.py)

**Deformation: twisting, volume, modifier order**
- [T] Candy-wrapper loss measured on a two-bone tube with linear skinning: twisting the second bone 90° leaves 87.3% of the rest volume, 170° leaves 74.3%; a 120° bend leaves 90.0%. With the Armature modifier's Preserve Volume (dual quaternion) on: 100.3%, 100.1% and 99.5%. Identical on 4.2, 4.5, 5.3. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [S] The manual: Preserve Volume uses quaternions to keep volume; without it joint rotations shrink neighbouring geometry toward zero at 180°; with it there is a discontinuity at 180° from rest. — [Blender manual: Armature modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/armature.html)
- [P] glTF defines only linear blend skinning. A character that looks right only because of Preserve Volume will collapse again in any glTF viewer or engine. — [glTF 2.0 spec, Skins](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins)
- [S] The engine-side fixes are extra bones, not a setting: weight the lower forearm to a twist bone and blend toward the main bone near the elbow; keep twist bones attached to the main joint rather than in the chain. — [Polycount thread](https://polycount.com/discussion/comment/1687102); [Unreal forum: wrist twist collapse](https://forums.unrealengine.com/t/wrist-twist-collapse-in-editor/430689); [Autodesk: smooth skinning methods](https://help.autodesk.com/cloudhelp/ENU/MayaCRE-CharacterAnimation/files/GUID-630C335C-B63E-4F2E-A4A4-AEA1DD00B0D6.htm)
- [S] Pierrick Picaut (P2Design) fixes collapsing fingers, elbows and knees with corrective bones: a helper parented to the first bone of the joint, a Copy Rotation at 0.5 influence, and a Transformation constraint that turns rotation into scale to hold the volume. — [BlenderNation, 5 Dec 2026](https://www.blendernation.com/2026/12/05/fixing-ugly-deformations-with-corrective-bones-in-blender-and-rigify/)
- [T] Whole-mesh volume is a poor detector on a full character: the skill's body kept 98.4% to 101.9% of its volume in every test pose, yet at knee 135° the smallest face shrank to 4% of its rest area and 107 new self-intersecting face pairs appeared. Local measures (minimum face-area ratio, new self-intersections) separate good from bad; total volume does not. — [probe_body.py](rigging_animation_probes/probe_body.py)
- [T] Armature before Mirror in the modifier stack makes the mirrored half copy the original half's pose: with only `arm.L` raised, both sides rose to z = 1.854. With Mirror first and Armature second, the left rose to 1.854 and the right stayed at 1.15. The Mirror modifier's `use_mirror_vertex_groups` defaults to True, which is what makes the second order work. — [probe_skill.py](rigging_animation_probes/probe_skill.py); [probe_api.py](rigging_animation_probes/probe_api.py)
- [T] Mirror before Armature is still not enough by itself: the mirrored half is handed to the opposite bone only if a vertex group with the flipped name already exists on the mesh (it may be empty). A half mesh weighted to `arm.L` with no `arm.R` group: both halves followed `arm.L` (top at z = 1.5 and 1.5). After adding an empty `arm.R` group: 1.5 and 1.0. Same on 4.2, 4.5, 5.3. — [probe_mirror_groups_shapekeys.py](rigging_animation_probes/probe_mirror_groups_shapekeys.py)
- [S] A Blender Artists thread gives the usual production order: Mirror applied or first, Armature next, Corrective Smooth and Solidify after, Subdivision last. One tutorial lists Armature last instead; the sources disagree and the manual states only the top-to-bottom rule. — [Blender Artists: correct modifier order for a rig](https://blenderartists.org/t/what-is-the-correct-order-modifiers-should-be-in-for-a-rig/1501636)
- [S] Multi Modifier lets a second Armature modifier take the same input as the first and mix the two results by a vertex group; this is the one legitimate use of two Armature modifiers on one mesh. — [Blender manual: Armature modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/armature.html)

**Rotation modes, scale inheritance, constraints**
- [T] Pose bones default to `QUATERNION`, objects to `XYZ` Euler. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [S] The manual: every Euler order can gimbal lock; quaternions avoid it but between two orientations more than 180° apart the animation takes the shortest path; all keys of one channel must use one rotation mode. — [Blender manual: Rotation modes](https://docs.blender.org/manual/en/latest/advanced/appendices/rotations.html)
- [T] Quaternion keys are interpolated per component and then normalised, so speed is uneven across large gaps. One key from 0° to 120° with linear interpolation reads 27.8° / 60.0° / 92.2° at the quarter points instead of 30 / 60 / 90; 0° to 170° reads 35.8 / 85.0 / 134.2 instead of 42.5 / 85 / 127.5; 0° to 60° is within 0.3°. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [T] `graph.euler_filter` exists in 5.3.1; of the three versions tested, `anim.rotation_mode_convert` and `PoseBone.convert_rotation_mode` exist only in 5.3. — [probe_api.py](rigging_animation_probes/probe_api.py); [probe_versions.py](rigging_animation_probes/probe_versions.py)
- [T] A parent bone scaled non-uniformly (stretch 1.4 along its length) with a child rotated 45° and `inherit_scale = 'FULL'` shears the child: the child's axes are no longer perpendicular (normalised dot product −0.466). — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [S] The manual's Inherit Scale options: Full (scale and shear), Fix Shear, Aligned (as if the parent were unscaled along the child's axes), Average (uniform factor equal to the parent's volume change; suggested for stopping squash and stretch passing between parts of a rig), None. — [Blender manual: Bone relations](https://docs.blender.org/manual/en/dev/animation/armatures/bones/properties/relations.html)
- [S] The manual: constraints are evaluated from top to bottom and the order has "a substantial impact" on the result. — [Blender manual: Constraint stack](https://docs.blender.org/manual/en/4.5/animation/constraints/interface/stack.html)

**Shape keys and modifiers**
- [T] Exporting glTF with Apply Modifiers on silently drops shape keys when the mesh has a modifier to apply: with a Subdivision modifier, 1 morph target with the option off and 0 with it on, no error. With only the Armature modifier on the mesh (which the option skips) the shape key survived either way. Same on 4.2, 4.5, 5.3. — [probe_skill.py](rigging_animation_probes/probe_skill.py); [probe_mirror_groups_shapekeys.py](rigging_animation_probes/probe_mirror_groups_shapekeys.py)
- [P] Both exporters say so in the option's own description: glTF "Apply modifiers (excluding Armatures) to mesh objects - WARNING: prevents exporting shape keys" (default off); FBX the same warning (default **on**). — [io_scene_gltf2/__init__.py](https://github.com/blender/blender/blob/main/scripts/addons_core/io_scene_gltf2/__init__.py); [io_scene_fbx/__init__.py](https://github.com/blender/blender/blob/main/scripts/addons_core/io_scene_fbx/__init__.py)

### Inferences
- The failures cluster into "silent defaults" (deform flag on, chain length 0, roll 0, no parent, connect off, Apply Modifiers on in FBX) and "silent partial success" (bone heat warning, unweighted vertices, missing slot). Neither kind raises an exception, so a script-built rig needs an explicit audit step; a try/except around the build proves nothing.
- A pre-bend is needed only to break exact collinearity; the common advice to "bend the knee slightly" is about choosing a direction, and any deliberate bend of about a degree in the right plane does it.
- Because glTF and the engines skin linearly, deformation should be judged with Preserve Volume off whenever the target is a game or the web.
- For pure distance-based binding, bleed between legs and between fingers is the expected failure; an A-pose with separated limbs reduces it, and a visibility or same-side test removes it.

### Gaps
- No primary text found for "joints must sit on edge loops" or the Polycount wiki's limb-topology page; the search returned only the wiki's Rigging and Vertex skinning pages ([Polycount wiki: Rigging](http://wiki.polycount.com/wiki/Rigging)). The existing skill already states the principle.
- The exact conditions that trigger the bone heat failure were not reproduced in 5.3.1; the cause list rests on forum reports plus the source code.
- Pole-angle behaviour (which bone axis faces the pole) is from community guides only.
- No official source was found for a required modifier order; the Mirror-before-Armature result is from the local test.

---

## 2. Rigify: when to use it, the generate workflow, common errors, and export to game engines

### Takeaway
Rigify is the right tool for a human or animal that a person will animate by hand, and the wrong thing to export directly: the generated human rig has 706 bones, 160 deform bones of which 52 are bendy bones, and its deform bones do not form a single tree (98 separate roots after a deform-only export). Game use needs a separate, flattened deform skeleton, by hand or with an add-on.

### Cited Findings
- [S] Manual workflow: add a metarig, fit it to the character in Edit Mode, press Generate Rig in the armature properties, bind the mesh to the generated rig. Keep the metarig: regeneration overwrites the existing rig only when both rig and metarig are visible, and generation aborts if Rigify cannot unhide them. Do not delete the metarig or heavily edit the generated rig by hand. Advanced options include a Target Rig to overwrite and "Overwrite Widget Meshes". — [Blender manual: Rigify basic usage](https://docs.blender.org/manual/en/latest/addons/rigify/basics.html)
- [T] Blender 5.3.1, `armature_human_metarig_add` then `pose.rigify_generate`, run headless: 706 bones (220 controls, 167 `MCH-`, 160 `DEF-`, 159 `ORG-`); 160 deform bones; 52 deform bones with 8 or 10 B-bone segments; 116 deform bones whose direct parent is a non-deform bone; 166 constraints on deform bones; 114 drivers; pose-bone rotation modes are a mix of `QUATERNION`, `YXZ`, `YZX`, `ZXY`. — [probe_rigify.py](rigging_animation_probes/probe_rigify.py)
- [T] Bone collections on the generated rig: the visible control collections (Face, Torso, Fingers, Arm.L (IK), Arm.L (FK), ... Root) plus `ORG`, `MCH` and `DEF`, which are hidden. Bone layers do not exist. — [probe_rigify.py](rigging_animation_probes/probe_rigify.py)
- [T] Generating a second time does not make a second rig: the metarig stores `rigify_target_rig` and the same object is rebuilt (2 armature objects before and after). — [probe_rigify.py](rigging_animation_probes/probe_rigify.py)
- [T] A metarig with unapplied object scale 2 generates a rig with object scale 1 and the unscaled bone sizes (1.98 m tall, half the size the scaled metarig shows). [P] The generator saves the target rig's own world matrix and restores it after generation, so the metarig's object transform is never copied. Apply the metarig's scale and rotation before generating. — [probe_rigify.py](rigging_animation_probes/probe_rigify.py); [rigify/generate.py](https://github.com/blender/blender/blob/main/scripts/addons_core/rigify/generate.py)
- [P] Errors Rigify raises by itself are about metarig layout, for example "Cannot connect chain - bone position is disjoint", "Neck is too short", "Tail is too short", "Broken bone collection reference", "Could not generate: Could not find a usable collection". There is no check for unapplied transforms. — [rigify sources bundled with Blender 5.3.1](https://github.com/blender/blender/tree/main/scripts/addons_core/rigify)
- [T] Exporting the generated human rig to glTF: all bones gives 706 joints with 10 root joints; Export Deformation Bones Only gives 160 joints with **98 root joints**. The file still passes the Khronos validator (the armature node is a common ancestor), but it is not one skeleton tree. — [probe_rigify.py](rigging_animation_probes/probe_rigify.py)
- [S] Epic lists multiple roots as an FBX import problem; a 2026 test of an FBX of Rigify's deform bones found it still had two roots and 29 non-deforming bones, noted that most of the DEF bones it counted carry 8 or 10 B-bone segments that bend smoothly in Blender, and recommends exporting a separate clean copy of the DEF bones. — [Epic: FBX import errors](https://dev.epicgames.com/documentation/unreal-engine/fbx-import-errors-in-unreal-engine); [voyager.so: Blender rigging](https://voyager.so/blog/blender-rigging)
- [S] Manual fix: show the deform bones, clear their parents, re-parent them to each other keeping offsets so they form one tree, then export with only deform bones. — [Exporting Rigify to game engine (Medium)](https://medium.com/@firatkiral/exporting-rigify-4b79da777c82)
- [S] Tools that do this: CGDive's Game Rig Tools (paid; extracts a deform "game rig" from a control rig, bakes actions, lists Unreal, Unity and Godot support); Rigodotify (free; produces standard Godot, Unity and Unreal skeletons from Rigify). — [CGDive Game Rig Tools](https://cgdive.itch.io/game-rig-tools); [Rigodotify](https://felesmachina.itch.io/rigodotify)
- [S] Unity's Humanoid needs at least 15 bones arranged like a human skeleton, bone names that hint at body parts help mapping, and a T-pose is the expected default. — [Unity manual: Configuring the Avatar](https://docs.unity3d.com/Manual/ConfiguringtheAvatar.html); [Unity manual: Humanoid characters](https://docs.unity3d.com/Manual/UsingHumanoidChars.html)
- [P] Godot's humanoid reference pose has five rules: T-pose; facing +Z (Y up); no transform on the skeleton node; each bone's +Y points from parent joint to child joint; and "+X rotation bends the joint like a muscle contracting". Models that differ are corrected by the importer's "Rest Fixer" options; A-pose models need "Fix Silhouette", which "may not work for fixing bone roll". This is the one numeric definition of correct roll found: the hinge axis of elbows and knees is the bone's local X. — [Godot: Retargeting 3D skeletons](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/retargeting_3d_skeletons.html)
- [S] Rigify's Actions feature did not use slotted actions until a 5.0 change gave it full action-slot support. — [Blender issue #144641](https://projects.blender.org/blender/blender/issues/144641); [Blender PR #146182](https://projects.blender.org/blender/blender/pulls/146182)
- [P] Rigify's own "convert rotation" operator now reports "This operator is deprecated. Use anim.rotation_mode_convert instead". — [rigify/rot_mode.py](https://github.com/blender/blender/blob/main/scripts/addons_core/rigify/rot_mode.py)
- [S] Blender Studio's CloudRig is a rig generator in the Rigify tradition with its own metarigs ("Cloud Human") and component types, installed from the Extensions platform. — [Blender Studio: CloudRig](https://studio.blender.org/tools/addons/cloudrig/introduction)
- [S] CGDive offers a free Rigify basics course; Pierrick Picaut's free "Blender rigging isn't scary" is 21 beginner lessons on constraints, parenting and bones. — [CGDive Game Rig Tools page](https://cgdive.itch.io/game-rig-tools); [Digital Production, May 2025](https://digitalproduction.com/2025/05/12/free-rigs-attached-learn-blender-rigging-fundamentals-without-paying-a-cent/)

### Inferences
- A script can decide "is this a Rigify rig" by the presence of `DEF`, `ORG` and `MCH` bone collections or the `DEF-` prefix, and should then refuse a direct game export unless a flattened deform skeleton exists (count deform roots; require 1).
- The skill's one-line note ("Rigify is right for a human that a person will animate by hand") is correct but leaves out the export consequence, which is where beginners lose the most time.

### Gaps
- The Rigify manual pages could not be opened; statements about bone roll in metarigs and about binding "with automatic weights" to `DEF-` bones are not confirmed from the manual text.
- No verified source for Rigify-to-Unity or Rigify-to-Unreal converter add-ons beyond the two tools named; current prices and Blender 5.x compatibility of Game Rig Tools were not checked.
- CGDive (Todor Nikolov) tutorial content itself was not reachable; only his tool page was found.

---

## 3. Export pitfalls for glTF and FBX: what do the Khronos spec, the Blender exporter docs and the engines say?

### Takeaway
For glTF the dependable recipe is: non-deform bones flagged, Export Deformation Bones Only on, rest position on, sampling on, one action per clip with a real name, "Set all glTF animations starting at 0" on, first and last frame of a loop identical, shape keys with Apply Modifiers off, at most 4 influences, then run the Khronos validator. For FBX the defaults are wrong for games in four places: Apply Scalings "All Local", Add Leaf Bones on, Apply Modifiers on, and the experimental Apply Transform.

### Cited Findings

**glTF: what the exporter does by default (same on 4.2, 4.5, 5.3 unless noted)**
- [T] Defaults read from the operator: `export_animation_mode='ACTIONS'`, `export_anim_single_armature=True`, `export_def_bones=False`, `export_force_sampling=True`, `export_influence_nb=4`, `export_apply=False`, `export_rest_position_armature=True`, `export_anim_slide_to_zero=False`, `export_reset_pose_bones=True`, `export_optimize_animation_size=True`, `export_leaf_bone=False`, `export_hierarchy_flatten_bones=False`, `export_bake_animation=False`. `export_merge_animation='ACTION'` is present in 4.5 and 5.3 and absent in 4.2 (4.3 and 4.4 not tested). — [probe_versions.py](rigging_animation_probes/probe_versions.py)
- [P] Actions mode: an action is exported if it is the active action on an object or stashed or pushed down to an NLA track; "Actions which are not associated with an object in one of these ways are not exported"; the glTF animation takes the action's name, which can be overridden by renaming the NLA track; "Each action must be on its own NLA track". — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)
- [P] "Before Blender 4.4, tracks were merged regarding their name. With Blender 4.4, and the introduction of slotted actions ... tracks are merged by the action they are using". — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)
- [P] "Export all Armature Actions: Export all actions, bound to a single armature. Warning: Option does not support exports including multiple armatures." — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)
- [T] Consequence of that default: with one armature in the file, an action with zero users that was never stashed was still exported. Two clips came out named `heroAction` and `walk`: the first is the name Blender gives automatically (`<object>Action`). With the option off only the assigned action was exported. In NLA Tracks mode with nothing in the NLA, no animation was exported at all. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [P] Export Deformation Bones Only: "Animation for deformation bones are baked." Use Rest Position Armature: when off, the current frame's pose becomes the rest pose. Flatten Bone Hierarchy: "Useful in case of non-decomposable TRS matrix." Remove Armature Object is refused when the armature has several root bones. Reset pose bones between actions "is needed when some bones are not keyed on some animations". — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)
- [T] Export Deformation Bones Only changes nothing when every bone still has `use_deform=True` (the control bone was still exported as a joint). — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [P] Sampling: "Do not sample animation can lead to wrong animation export"; only the two Actions modes can export unsampled curves. — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)
- [T] Sampled export writes one LINEAR key per frame (25 keys for frames 1 to 25); unsampled export writes the 5 authored keys as CUBICSPLINE. Constraints, IK, F-curve modifiers (Cycles, Stepped) and drivers only survive in the sampled form. — [probe_more.py](rigging_animation_probes/probe_more.py)
- [P] Only object transforms, pose bones and shape-key values are exported as animation; a shape key driven by bones is sampled only if the mesh is a direct child of that armature. — [glTF-Blender-IO manual source](https://github.com/KhronosGroup/glTF-Blender-IO/blob/18ed65a97898dd0d45f31ffca26513cf3460c2a6/docs/blender_docs/scene_gltf2.rst)

**glTF: loops and time**
- [P] The spec stores only keyframes: no loop flag, no play order. An animation's timeline runs "from zero seconds" to the largest time of its samplers; before a channel's first key the first value is held. Times must be non-negative and strictly increasing; rotation outputs must be unit quaternions; within one animation every target must be unique. — [glTF 2.0 spec, Animations](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations)
- [T] By default Blender writes frame 1 at t = 1/24 s, not 0: a 1 to 25 loop is exported as 0.0417 s to 1.0417 s. A player that loops the timeline 0 to 1.0417 s therefore holds the first pose for one extra frame every cycle. With `export_anim_slide_to_zero=True` the same clip is 0.0 to 1.0 s with identical first and last values. — [probe_more.py](rigging_animation_probes/probe_more.py)
- [T] Cutting the clip "one frame short" (playback range 1 to 24 with Limit to Playback Range) gives 24 keys ending at 0.9583 s with first and last values different, so an engine that loops the timeline plays a cycle that is one frame interval too short. The render rule (stop one frame before the repeat) and the game-clip rule (keep the repeated pose as the last key) are opposites. — [probe_more.py](rigging_animation_probes/probe_more.py)
- [P] Godot sets the loop flag on import for clips whose name starts or ends with `loop` or `cycle` (for example `walk-loop`); in Blender this means naming the action that way. — [Godot: Node type customization using name suffixes](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/node_type_customization.html)
- [S] Engines differ on the duplicate last frame: a Godot issue reports a stutter with a duplicated first/last frame and a community "remove duplicated first frames" workaround, an Unreal forum user removed the last frame, and an older Polycount thread says Unity wants the duplicate kept. — [Godot issue #65513](https://github.com/godotengine/godot/issues/65513); [Polycount: exporting looping animations](https://polycount.com/discussion/181215/exporting-looping-animations); [Unreal forum: looping animation in UE5](https://forums.unrealengine.com/t/looping-animation-in-ue5/572696)

**glTF: transforms and scale**
- [P] Units are metres, +Y up, front of an asset faces +Z; node rotation is a unit quaternion; a node `matrix` must decompose to translation, rotation and scale with no shear. — [glTF 2.0 spec, Transformations](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#transformations)
- [P] For a skinned mesh the winding order is defined by the determinant of the global transform of the skin's `skeleton` node, or of the lowest common ancestor of its joints. — [glTF 2.0 spec, Skinned mesh instantiation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#instantiation-skinned)
- [P] Godot: for oriented assets +Z is front, so in Blender the character faces −Y with +X on its left. — [Godot: Model export considerations](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)

**glTF into Godot**
- [P] glTF is Godot's recommended format; `.blend` import calls Blender's glTF exporter and needs Blender 3.0 or later, 3.5 or later recommended; FBX is read with ufbx by default since Godot 4.3. — [Godot: Available 3D formats](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html)
- [P] "If your model contains blend shapes ... Export Deformation Bones Only needs to be configured to Enabled. Exporting non-deforming bones anyway will lead to incorrect shading." — [Godot: Available 3D formats](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html)
- [P] Godot's `.blend` import options mirror the exporter: Skins none / 4 influences (compatible) / all influences (up to 8); Export Bones Deforming Mesh Only; Always Sample ("consistency between how Blender and glTF perform animation interpolation, at the cost of larger file sizes"); Group Tracks (each action and NLA track as a separate animation, otherwise all assigned actions become one). — [Godot: Import configuration](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/import_configuration.html)
- [P] Godot recommends triangulating before export (a Triangulate modifier with Apply Modifiers), which conflicts with shape keys; a model with shape keys has to be triangulated in the mesh itself. — [Godot: Model export considerations](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)

**Validation**
- [T] The Khronos validator runs offline from the npm package `gltf-validator` (2.0.0-dev.3.10) with `validateBytes`. Every file Blender wrote here had 0 errors and one warning, `NODE_SKINNED_MESH_NON_ROOT`, because the skinned mesh is a child of the armature node. The report's `info` block gives `animationCount`, `maxInfluences`, `hasSkins`, `hasMorphTargets` directly. — [validate_gltf.js](rigging_animation_probes/validate_gltf.js); [gltf-validator on npm](https://www.npmjs.com/package/gltf-validator)
- [P] Validator codes that matter for rigs: errors `ACCESSOR_WEIGHTS_NON_NORMALIZED`, `SKIN_NO_COMMON_ROOT`, `NODE_MATRIX_NON_TRS`, `ANIMATION_DUPLICATE_TARGETS`, `ACCESSOR_ANIMATION_INPUT_NON_INCREASING`, `ACCESSOR_ANIMATION_SAMPLER_OUTPUT_NON_NORMALIZED_QUATERNION`; warnings `ACCESSOR_JOINTS_USED_ZERO_WEIGHT`, `NODE_SKINNED_MESH_NON_ROOT`, `NODE_SKINNED_MESH_LOCAL_TRANSFORMS`. — [glTF-Validator ISSUES.md](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)

**FBX**
- [T] Defaults on 4.2, 4.5 and 5.3: `global_scale=1.0`, `apply_unit_scale=True`, `apply_scale_options='FBX_SCALE_NONE'` (shown as "All Local"), `bake_space_transform=False`, `axis_forward='-Z'`, `axis_up='Y'`, `use_mesh_modifiers=True`, `use_armature_deform_only=False`, `add_leaf_bones=True`, `primary_bone_axis='Y'`, `secondary_bone_axis='X'`, `armature_nodetype='NULL'`, `bake_anim=True`, `bake_anim_use_all_bones=True`, `bake_anim_use_nla_strips=True`, `bake_anim_use_all_actions=True`, `bake_anim_force_startend_keying=True`, `bake_anim_simplify_factor=1.0`. — [probe_versions.py](rigging_animation_probes/probe_versions.py)
- [P] Option texts: "All Local: Apply custom scaling and units scaling to each object transformation, FBX scale remains at 1.0"; "FBX Units Scale: Apply custom scaling to each object transformation, and units scaling to FBX scale"; Apply Transform is "experimental ... known to be broken with armatures/animations"; Only Deform Bones writes "non-deforming ones when they have deforming children"; Add Leaf Bones is for "when you intend to edit the armature from exported data"; Key All Bones is "needed with some target applications, like UE4"; All Actions gives every compatible object every action; Simplify default 1.0 removes keys. — [io_scene_fbx/__init__.py](https://github.com/blender/blender/blob/main/scripts/addons_core/io_scene_fbx/__init__.py)
- [S] The 0.01 / 100 problem: Blender works in metres, Unreal in centimetres; with "All Local" the factor of 100 lands on each object's transform, so Unreal users see a root bone scaled by 100 or bones too small for a physics asset. Fixes reported: Apply Scalings "FBX Units Scale" (some guides say "FBX All"), or scene Unit Scale 0.01 with the model scaled up by 100. Guides disagree on which, and one recommends scaling the armature to 100 and back, at odds with the rest. — [Blender bug T47043](https://developer.blender.org/T47043); [Unreal forum: root bone scaled x100](https://forums.unrealengine.com/t/root-bone-is-scaled-by-x100/484622); [blendertutoring.com](https://www.blendertutoring.com/blog/blender-fbx-export-scale-rotation); [devforgeunity.com](https://devforgeunity.com/blender-to-unity-fbx-export-settings/); [beinganimator.com](https://beinganimator.com/blender-fbx-export-game-engines)
- [S] Most guides turn Add Leaf Bones off for engines and leave Apply Transform off for anything rigged; one Unity guide turns Apply Transform on, which contradicts the exporter's own warning. — [cinevva Unity checklist](https://app.cinevva.com/guides/blender-to-unity-export-checklist); [blendertutoring.com](https://www.blendertutoring.com/blog/blender-fbx-export-scale-rotation); [devforgeunity.com](https://devforgeunity.com/blender-to-unity-fbx-export-settings/)
- [S] Apply Modifiers on strips shape keys in FBX as well; guides tell users to turn it off and apply non-armature modifiers by hand, then enable Import Morph Targets in Unreal. — [bitsoulhosting.com shape key guide](https://bitsoulhosting.com/marketplace/blog/shape-keys-morph-targets-blender-unity-unreal-engine-5-workflow)
- [T] A new built-in FBX importer operator `wm.fbx_import` exists in 4.5 and 5.3 (absent in 4.2); export is still the Python add-on `export_scene.fbx` (`wm.fbx_export` does not exist in 5.3.1). — [probe_versions.py](rigging_animation_probes/probe_versions.py); [probe_api.py](rigging_animation_probes/probe_api.py)

**Root motion and foot sliding in engines**
- [P] Godot's retargeting can remove position tracks from every bone except the root bone and the scale-base bone (Hips), and normalises position by hip height (`motion_scale`). A character that should travel needs its travel on the root or hips, not spread over other bones. — [Godot: Retargeting 3D skeletons](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/retargeting_3d_skeletons.html)
- [S] Foot sliding in a game is a mismatch between the clip's stride and the character's speed: measure the distance a planted foot travels per cycle and the cycle time and set the speed to that, or lock the planted foot. — [mocaponline.com animation debugging](https://mocaponline.com/blogs/mocap-news/animation-debugging-troubleshooting); [nhance-school glossary: foot sliding](https://nhance-school.com/tools/glossary/foot-sliding-in-animation)

### Inferences
- A glTF node holds only translation, rotation and scale relative to its parent, which matches Blender's Full scale inheritance. Blender's Aligned, Average and None modes have no equivalent, so a rig using them depends on the exporter's baking or on Flatten Bone Hierarchy; and since winding follows the skeleton root's determinant, a negatively scaled armature turns faces inside out.
- "Animations as actions" is not enough advice for Blender 4.4 and later: each clip needs a real name, an assigned slot, and either a stash track or the single-armature option; and the default export keeps Blender's frame-1 offset.
- A script can prove an export is sound without an engine: parse the GLB, check joint roots = 1, influences ≤ 4, animation names and count as expected, first sampler time = 0, first and last key equal for loops, morph target count equals the number of shape keys minus the basis, then run the validator and require 0 errors.
- For FBX the safest script preset for engines, from the option texts alone, is `add_leaf_bones=False`, `use_armature_deform_only=True`, `bake_space_transform=False`, `use_mesh_modifiers=False` when shape keys exist, `bake_anim_simplify_factor=0`, and a deliberate `apply_scale_options` choice tested once per engine.

### Gaps
- Unreal's and Unity's own FBX pages were not opened; the Unreal behaviour of an armature object named "Armature" (often said to be dropped as a root) and Unity's "Bake Axis Conversion" option were not verified by any source in this session.
- No source found for negative-scale handling in Blender's FBX exporter; the glTF statement is from the spec only.
- Which Apply Scalings value is correct per engine is disputed between guides; it needs one test import per engine.
- Whether B-bone bending survives export was not tested here and no source read states it outright; glTF and FBX joints are plain rigid bones, so the loss is expected.

---

## 4. What changed in Blender 4.x and 5.x that breaks older rigging and animation tutorials or scripts?

### Takeaway
Three breaks matter: bone layers and bone groups became bone collections in 4.0; actions became slotted in 4.4, and from then on assigning an action without also assigning a slot can leave an object unanimated; and 5.0 removed `action.fcurves`, `action.groups`, `action.id_root` and `Bone.select`. A script that must run on 4.2, 4.5 and 5.x needs one small compatibility layer, shown below and tested on all three.

### Cited Findings

**Version matrix measured here** — [probe_versions.py](rigging_animation_probes/probe_versions.py)

| API | 4.2.23 LTS | 4.5.18 LTS | 5.3.1 |
|---|---|---|---|
| `action.fcurves`, `action.groups`, `action.id_root` | yes | yes (legacy, still works) | **removed** |
| `action.slots`, `action.layers`, `strip.channelbag(slot)` | no | yes | yes |
| `AnimData.action_slot`, `action_suitable_slots`, `last_slot_identifier` | no | yes | yes |
| `channelbag.fcurves.new(...)` signature | n/a | `(data_path, index=0)` | `(data_path, index=0, group_name="")` |
| `channelbag.fcurves.ensure` | n/a | no | yes |
| `bpy_extras.anim_utils.action_get_channelbag_for_slot` | no | yes | yes |
| `bpy_extras.anim_utils.action_ensure_channelbag_for_slot`, `action_get_first_suitable_slot`, `animdata_get_channelbag_for_assigned_slot` | no | no | yes |
| `action.fcurve_ensure_for_datablock` | no | yes | yes |
| `Bone.select`, `select_head`, `select_tail` | yes | yes | **removed** |
| `PoseBone.select`, `PoseBone.hide` | no | no | yes |
| `Armature.collections`, `collections_all`, `Bone.collections` | yes | yes | yes |
| `Armature.layers`, `Bone.layers`, `Pose.bone_groups`, `PoseBone.bone_group` | no | no | no |
| `constraints.new(type, name="")` | `(type)` only | `(type)` only | yes |
| `PoseBone.convert_rotation_mode`, `anim.rotation_mode_convert` | no | no | yes |
| `anim.convert_legacy_action` | no | yes | removed |
| `anim.separate_slots`, `anim.merge_animation`, `anim.slot_channels_move_to_new_action` | no | yes | yes |
| `wm.fbx_import` | no | yes | yes |
| `motion.py` (rig, bind_auto, pose, follow, check_loop, ease, cycle, on_twos, glTF export) | runs | runs | runs |

**Bone collections (4.0)**
- [S] 4.0 release notes: "Layers and bone groups have been removed with all associated properties and methods. Bone collections have been added instead." `edit_bones.new()` no longer adds the bone to any collection; assign it to `arm.collections.active` yourself to match the Add Bone operator. — [Blender 4.0 Python API notes](https://developer.blender.org/docs/release_notes/4.0/python_api/); [Bone collections upgrade guide](https://developer.blender.org/docs/release_notes/4.0/upgrading/bone_collections/)
- [S] Root collections are in `armature.collections`, every collection in `armature.collections_all`; children are made with `armature.collections.new("Child", parent=parent_collection)`. — [Bone collections developer documentation](https://developer.blender.org/docs/features/animation/armatures/bone_collections/)
- [T] In 5.3.1: `BoneCollections.new(name, parent=None)`; a collection has `assign(bone)`, `unassign(bone)`, `is_visible`, `is_solo`, `bones`, `bones_recursive`, `children`, `parent`, `is_visible_effectively`; bone colours are on `Bone.color` and `PoseBone.color`. — [probe_api.py](rigging_animation_probes/probe_api.py)

**Slotted (layered) actions (4.4) and removal of the legacy API (5.0)**
- [S] 4.4: actions gained slots, layers and strips; old files are upgraded automatically and each upgraded action gets one slot named "Legacy Slot"; `action.fcurves` and `action.groups` remained as a backward-compatible API acting on the first slot only. "Layered" and "slotted" action mean the same thing; a channelbag holds the F-curves of one slot. — [Blender 4.4 animation and rigging notes](https://developer.blender.org/docs/release_notes/4.4/animation_rigging/); [Slotted actions upgrade guide](https://developer.blender.org/docs/release_notes/4.4/upgrading/slotted_actions/); [Layered animation developer documentation](https://developer.blender.org/docs/features/animation/animation_system/layered/)
- [S] 5.0: "The legacy Action API has been removed" (`action.fcurves`, `action.groups`, `action.id_root`); F-curves are reached through the channelbag of a slot; the notes show `anim_utils.action_ensure_channelbag_for_slot(action, action_slot)` followed by `channelbag.fcurves.new()` or the new `.ensure()`; the `action_group` argument became `group_name`. — [Blender 5.0 Python API notes](https://developer.blender.org/docs/release_notes/5.0/python_api/)
- [T] `keyframe_insert` on an object with no action creates an action named `<object>Action` with one layer, one keyframe strip and one slot whose identifier is `OB<object name>` (`slot.name_display` is the name without the two-letter type prefix, `slot.target_id_type` is `'OBJECT'`). Pose bone keys live in the armature **object's** slot. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [T] **The trap.** On 4.5.18 and 5.3.1, `other.animation_data.action = act` leaves `action_slot` as `None` and the object does not move, when the action's slot belongs to another object: tested with a differently named object, with an object named like the original plus `.001`, and with an action whose single slot had never been used. `action_suitable_slots` listed the slot; setting `action_slot = action_suitable_slots[0]` made it play. On 4.2 the plain assignment just works. — [probe_more.py](rigging_animation_probes/probe_more.py); [probe_versions.py](rigging_animation_probes/probe_versions.py)
- [T] The opposite case is safe: assigning a fresh, empty action and then calling `keyframe_insert` creates and assigns a slot automatically (4.5 and 5.3). — [probe_versions.py](rigging_animation_probes/probe_versions.py)
- [T] `action.fcurve_ensure_for_datablock(obj, path, index=...)` raises "Assign action ... before calling this function" unless the action is already assigned to that object. — [probe_patterns.py](rigging_animation_probes/probe_patterns.py)
- [S] Reports of the same trap from users and tool authors: "Actions not assigning to other objects (Blender 5.0)"; a snippet library found that keys written with the legacy `action.fcurves.new()` on 4.5 create a slot but never assign it, so "keys never play back"; 4.4.0 crashed when a `None` slot was passed to `channelbag`, fixed in 4.4.1. — [CG Cookie forum](https://blog.cgcookie.com/forums/topic/actions-not-assigning-to-other-objects-blender-5-0/); [TMHSDigital/Blender-Developer-Tools issue #385](https://github.com/TMHSDigital/Blender-Developer-Tools/issues/385)
- [T] `anim.convert_legacy_action` exists in 4.5.18 and not in 5.3.1. [S] A search summary attributes its removal to 5.1, "since all actions are automatically layered"; the exact release-note page was not identified. — [probe_versions.py](rigging_animation_probes/probe_versions.py); [Blender 5.1 release page](https://www.blender.org/download/releases/5-1/)

**Bone selection and visibility (5.0)**
- [S] 5.0: pose bones have their own `select`; `select`, `select_head`, `select_tail` were removed from `Bone` (use the edit bone's properties in Edit Mode); selection is no longer shared between instances of one armature; the notes state this breaks Python compatibility. — [Blender 5.0 Python API notes](https://developer.blender.org/docs/release_notes/5.0/python_api/); [Blender 5.0 animation and rigging notes](https://developer.blender.org/docs/release_notes/5.0/animation_rigging/)
- [T] Confirmed in 5.3.1; `Bone.hide` and `Bone.hide_select` still exist and `PoseBone.hide` is new. — [probe_api.py](rigging_animation_probes/probe_api.py)

**NLA, pose library, 5.3**
- [T] `NlaStrip` has `action_slot`, `action_suitable_slots`, `last_slot_identifier` in 4.5 and 5.3; a strip created with `track.strips.new(name, start, action)` on the object that owns the slot picked the slot by itself. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [T] Pose library operators present in 5.3.1: `poselib.create_pose_asset`, `poselib.apply_pose_asset`, `poselib.blend_pose_asset`; `poselib.new` (the old pose library) does not exist. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [S] 5.3: world-space copy and paste for object and bone animation, a rotation-mode conversion operator and `convert_rotation_mode` on `Object` and `PoseBone`, `constraints.new(type, name)`, `context.markers`; Spline IK chains capped at 255 bones on file read. — [Blender 5.3 animation and rigging notes](https://developer.blender.org/docs/release_notes/5.3/animation_rigging/); [Blender 5.3 Python API notes](https://developer.blender.org/docs/release_notes/5.3/python_api/)

**Minimal patterns that ran unchanged on 4.2.23, 4.5.18 and 5.3.1** — [probe_patterns.py](rigging_animation_probes/probe_patterns.py)

```python
def fcurves_of(obj):
    """F-curves that animate THIS object (its own slot only)."""
    ad = obj.animation_data
    if not ad or not ad.action: return []
    act = ad.action
    if hasattr(ad, 'action_slot'):                         # 4.4 and later
        slot = ad.action_slot
        if slot is None: return []
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag is not None: return list(bag.fcurves)
        return []
    return list(act.fcurves)                               # 4.2, 4.3

def assign_action(obj, act):
    """Assign an action AND a slot. On 4.4+ the first alone can leave the object unanimated."""
    ad = obj.animation_data or obj.animation_data_create()
    ad.action = act
    if hasattr(ad, 'action_slot') and ad.action_slot is None:
        suitable = ad.action_suitable_slots
        ad.action_slot = suitable[0] if len(suitable) else act.slots.new(id_type='OBJECT', name=obj.name)
    return ad

def stash(obj, act, name):
    """One muted NLA track per finished clip, so exporters see separate named animations."""
    tr = obj.animation_data.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, int(act.frame_range[0]), act); tr.mute = True
    if hasattr(st, 'action_slot') and st.action_slot is None and len(act.slots): st.action_slot = act.slots[0]
    return tr
```

- [T] With these, two clips made with `bpy.data.actions.new('idle')` / `'walk'`, `assign_action`, `keyframe_insert`, `stash`, then `export_scene.gltf(export_anim_slide_to_zero=True, export_def_bones=True)` exported as animations `['idle', 'walk']` on all three versions, each file with 0 validator errors. — [probe_patterns.py](rigging_animation_probes/probe_patterns.py)
- [T] 5.x-only direct creation, for reference: `slot = act.slots.new(id_type='OBJECT', name=obj.name)`; `layer = act.layers.new('Layer')`; `strip = layer.strips.new(type='KEYFRAME')`; `bag = strip.channelbag(slot, ensure=True)`; `fc = bag.fcurves.new('location', index=2, group_name='Object Transforms')`; then `obj.animation_data.action_slot = slot`. — [probe_api.py](rigging_animation_probes/probe_api.py)

### Inferences
- Tutorials older than 4.0 that say "move the bone to layer 2", and scripts that use `bone.layers`, `pose.bone_groups`, `action.fcurves`, `bone.select = True` or `fcurves.new(..., action_group=...)`, are the ones to distrust; the last three still work on 4.5 LTS and fail only on 5.x, which makes the break easy to miss when testing on the LTS.
- Sharing one action between two characters is now a slot decision: either both use the same slot (identical motion) or each has its own slot inside one action. A helper should make that choice explicit.

### Gaps
- The 4.4 upgrade guide's exact rules for automatic slot choice on assignment (it uses `last_slot_identifier` and name matching) could not be read; the behaviour above is what 4.5.18 and 5.3.1 actually did in three cases.
- Blender 4.4 itself was not tested (no matching Python module was installed); 4.4 statements rest on the release notes via search and on 4.5 behaviour.
- 5.1 and 5.2 animation release notes were found only as thin summaries; no armature or action API change in 5.2 was found, which is not proof that there is none.
- Pose library changes across 4.x and 5.x were not sourced beyond which operators exist.

---

## 5. What goes wrong when rigs are built by Python scripts or AI agents?

### Takeaway
Scripts fail differently from people: every step "succeeds", and the defects are in defaults nobody set and in checks nobody ran. The reliable pattern is build, update the dependency graph, audit with numbers, pose-test, export, validate.

### Cited Findings
- [T] Stale `matrix_world` after moving objects in the same script gives wrong weights and a doubled transform, with no error. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [T] Defaults a script inherits without asking: `use_deform=True`, no parent, `use_connect=False`, roll 0, `inherit_scale='FULL'`, IK `chain_count=0` and `use_stretch=True`, Armature modifier Preserve Volume off, action named `<object>Action`. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [P] `parent_set(type='ARMATURE_AUTO')` reports the bone heat failure as a warning and returns normally, so `try/except` and the return value cannot detect it; only counting weighted vertices can. — [armature_skinning.cc](https://github.com/blender/blender/blob/5087d6fa7c838975ab2b2cad161d607fe94ca187/source/blender/editors/armature/armature_skinning.cc)
- [T] `vertex_groups.new(name=X)` when X already exists creates `X.001`, which no bone uses; a second binding pass is silently ignored. Binding to a misspelt bone name creates a group no bone uses and leaves every vertex unweighted, again with no error. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [T] Assigning an existing action to a second rig without a slot: no error, no motion (4.5, 5.3). — [probe_more.py](rigging_animation_probes/probe_more.py)
- [T] A perfectly straight generated limb makes IK do nothing; generators that place joints on a straight line between shoulder and wrist hit this every time. — [probe_more2.py](rigging_animation_probes/probe_more2.py)
- [S] An agent pipeline author: "Blender's Python API doesn't always tell you the truth about visual results" (a bone can report correct coordinates and still overlap another; weights can be assigned and deform badly), and agents handle long multi-step instructions unreliably, so the pipeline does one bone or one operation per call with a check after each, and verifies with viewport screenshots. — [DEV: AI-orchestrated 3D asset pipeline](https://dev.to/aleksandr_kossarev_e23623/ai-orchestrated-3d-asset-pipeline-from-jpeg-to-game-ready-glb-without-touching-blender-1akf)
- [S] Another agent rigging skill encodes the same lessons as rules: check for unweighted vertices and empty deform groups because "automatic weights fail silently"; pre-bend knees and elbows because "the chain's curvature IS the IK plane"; recalculate roll per chain and keep mirrored roll on mirrored bones; prove deformation by posing and keying a short motion. — [Scenario rigging skill](https://github.com/NeroJ7/Scenario-Agent-Skills/blob/main/skills/dcc/blender/scenario-blender-rigging/SKILL.md)
- [S] Vendor view: generated armatures and painted weights are "unreliable in a way that is hard to see until the asset is animated"; Blender MCP rigging is described as good for mechanical rigs (hinges, wheels, turrets) and weak at organic weight painting. — [mixar.app: auto-rig](https://www.mixar.app/blender-agent/auto-rig); [vi3w.in: Blender AI rigging](https://vi3w.in/guides/blender-ai-rigging)
- [S] Scripts written by language models still emit `action.fcurves` and fail on 5.x with an AttributeError; several public repositories carry patches for exactly this. — [zenn.dev: action.fcurves on Blender 5](https://zenn.dev/haruto_miyakawa/articles/blender5-action-fcurves-attributeerror?locale=en); [io_object_mu PR #99](https://github.com/taniwha/io_object_mu/pull/99)

### Inferences
- An agent skill should return a machine-readable audit (counts and worst values) from every build step and treat any non-zero "unweighted", "groups without bones", "roots > 1" or "slot is None" as a failed build, since the operators themselves will not.
- Rendering test poses to a contact sheet remains necessary because geometry metrics miss visual problems such as normals and shading at joints.

### Gaps
- No systematic study of agent-built rigs was found; the evidence is practitioner write-ups and the local tests.

---

## 6. Animation craft pitfalls for beginners, and what teachers advise

### Takeaway
The repeated advice from teachers is to settle poses and timing with held keys before letting the computer interpolate, to make weight with uneven spacing and real holds, to break symmetry in pose and in time, and to judge loops and contacts by measurement. A few numeric rules of thumb are stable enough to test against; most of the rest is judgement.

### Cited Findings
- [S] Going to spline too early is called the number one beginner mistake: computer in-betweens are unintended poses that make the work "mushy"; block the main intentions and extremes in stepped mode first, with a key roughly every 4 to 6 frames before splining, and add keys on holds so timing survives the conversion. — [bouncingball.fr: blocking to spline](https://www.bouncingball.fr/en/blog/blocking-to-spline/); [anim.works: blocking, spline, polish](https://anim.works/blocking-spline-polish-animation-passes/)
- [S] Floaty motion comes from the default even easing on every key; weight needs fast moves, hard stops and clear holds; a pose may hold 5, 6 or 8 frames while fast motion needs keys much closer together. — [Animation Apprentice, 5 Nov 2025](https://www.animationapprentice.org/blog/five-common-mistakes-made-by-junior-animators-and-how-to-fix-them-5-nov-2025.html); [bouncingball.fr: blocking to spline](https://www.bouncingball.fr/en/blog/blocking-to-spline/)
- [T] Blender's defaults produce exactly that even easing: new keys are `BEZIER` with `AUTO_CLAMPED` handles (`preferences.edit.keyframe_new_interpolation_type`, `keyframe_new_handle_type`), 24 fps, frames 1 to 250. — [probe_api.py](rigging_animation_probes/probe_api.py)
- [S] Twinning is both sides of a pose or action mirroring each other, in pose and in timing; the fix is to offset one arm, hand or leg and vary the timing; it is sometimes used on purpose for power or authority. — [Animation Mentor](https://animationmentor.com/?p=4836); [Animator Island: Defining the art, twinning](https://www.animatorisland.com/defining-the-art-twinning/); [Escape Studios animation blog](https://escapestudiosanimation.blogspot.com/2025/08/why-animators-avoid-symmetrical-poses.html)
- [S] Walk timing at 24 fps: a normal walk is 12 frames per step, a 24-frame cycle; a table adapted from Richard Williams runs from 8 frames per step (fast, bouncy) to 24 per step (slow); other guides give 16 to 20 frames per cycle for brisk and 28 to 40 for slow walks. These are secondary summaries, not checked against the book. — [animationexplainers.com: walk cycle](https://animationexplainers.com/walk-cycle-animation/); [garagefarm.net: walk cycle](https://garagefarm.net/blog/walk-cycle-easy-steps-to-animate-walking-animation-for-beginners)
- [S] Other frame counts at 24 fps: a quick blink 3 to 4 frames, more generally 3 to 6 (one outlier says 8 to 12); a head turn 8 to 16, casual 8 to 12; a jump wind-up 4 to 6 frames, longer for bigger actions; a "take" anticipation of 6 frames in one worked example. — [School of Motion: character takes](https://schoolofmotion.com/blog/how-to-animate-character-takes); [animatedvideos.co: timing and spacing](https://animatedvideos.co/blog/timing-spacing-in-animation/)
- [S] Shawn Kelly (ILM): blink for a reason; in a fast head turn put the blink near the middle or end. — [Animation Mentor blog](https://www.animationmentor.com/blog/blink-for-a-reason-acting-advice-from-ilm-lead-animator-shawn-kelly/)
- [S] CG Cookie's Animation Bootcamp (Wayne Dixon) builds from a bouncing ball to walk and run cycles on free rigs and treats all motion as readable through the bouncing ball: timing and spacing, squash and stretch, drag and overlap. — [CG Cookie: Animation Bootcamp](https://www.cgcookie.com/courses/animation-bootcamp); [CG Cookie: Everything is a bouncing ball](https://cgcookie.com/lessons/everything-is-a-bouncing-ball)
- [S] Loop pops: when first and last frame show the same pose and both are played, the pose is held for two frames at the wrap; do not ease into the last frame and out of the first as if the clip were a one-shot. — [nhance-school glossary: looping animation hitch](https://nhance-school.com/tools/glossary/looping-animation-hitch); [Godot issue #65513](https://github.com/godotengine/godot/issues/65513)
- [S] Foot sliding: check with a fixed marker under the contact foot while the character moves; in-place previews cannot show it; without constraints hold the foot's world position constant until lift-off. — [spritefy.com: walk cycles and foot sliding](https://spritefy.com/blog/pixel-art-walk-cycle); [cursa.app: building a walk cycle](https://cursa.app/en/page/character-animation-starter-kit-building-a-walk-cycle-with-contacts-passing-and-extremes)
- [S] Sir Wade Neistadt has videos titled "My 20 Biggest Animation Student Mistakes" and "Why Your Stepped Animation Sucks in Spline" on moving from stepped blocking to spline; only the titles were retrievable. — [Sir Wade on Patreon](https://www.patreon.com/SirWade/posts/top-100-montage-94553940)

### Inferences
- What a script can test in animation is narrow but useful: frame counts of named events against the ranges above, presence of holds, spacing variance, left/right synchrony as a twinning score, loop seam continuity, planted-foot drift. It cannot judge appeal, so a contact sheet review stays.
- The skill's figures (blink 3 to 5, head turn 8 to 12, step 12 to 16) fall inside the ranges found; "hop 16 to 24" and "eyes lead the head by two to four frames" were not confirmed or contradicted by any source found.

### Gaps
- Nothing retrievable from Pierrick Picaut's "Alive!" course, Royal Skies, or Dikko on animation; no page from Blender Studio's own site on animation fundamentals could be opened. Their advice is therefore not represented beyond the items above.
- Richard Williams' numbers are from secondary summaries only.
- No numeric guidance was found for arcs, overlap offsets (frames between hips, chest, head), or how many keys is "too many".

---

## 7. Which properties of a rig and skin can a script verify?

### Takeaway
Every structural and skinning rule in these notes can be measured with plain `bpy` in a few seconds on a 21,000-vertex character, and the exported file can be checked independently of Blender with a 20-line GLB reader plus the Khronos validator. The one measure that does not work as commonly described is whole-mesh volume.

### Cited Findings
- [T] The full audit in `probe_body.py` (structure, naming, mirror, weights, mirrored weights, ten test poses in both skinning modes with volume, edge stretch, face-area ratio and self-intersection through `mathutils.bvhtree.BVHTree.overlap`) ran in about 5 s on the skill's 21,442-vertex body. — [probe_body.py](rigging_animation_probes/probe_body.py)
- [T] What it found on the skill's own output (committed version of `motion.py`; see the last section for the working copy): one root, all sided bones paired and mirrored, elbow pre-bend 1.20°, knee pre-bend 2.75°, no unweighted vertices, maximum 4 influences; but 1,622 vertices with weight sum off by more than 0.001 (worst 0.01), `root` bone deforming with no group, and 51 left-side vertices with more than 5% right-side weight. — [probe_body.py](rigging_animation_probes/probe_body.py)
- [T] Test-pose results on that body with linear skinning: elbow 90° is clean (smallest face 36% of rest area, 0 new self-intersections); elbow 135° collapses (7%, 74 intersecting pairs); arm raised 90° collapses at the shoulder (6% to 7%, 21 pairs; with Preserve Volume 54% and 0); knee 135° collapses (4%, 107 pairs); thigh forward 90° thins to 5% with no intersections. Total volume stayed between 98.4% and 101.9% throughout. — [probe_body.py](rigging_animation_probes/probe_body.py)
- [T] On a simple tube, where one joint is the whole mesh, volume is a sharp measure: 87.3% at a 90° twist. So volume works per region (the vertices weighted to the two bones of a joint), not per character. — [probe_skill.py](rigging_animation_probes/probe_skill.py)
- [T] GLB facts available without an engine: animation names and channel counts, sampler times and interpolation, joint list and joint roots, weight sums, attribute sets, morph target count, node scales. — [probe_gltf.py](rigging_animation_probes/probe_gltf.py); [probe_more.py](rigging_animation_probes/probe_more.py)
- [T] The validator's `info` block returns `maxInfluences`, `animationCount`, `hasSkins`, `hasMorphTargets`. — [validate_gltf.js](rigging_animation_probes/validate_gltf.js)

### Inferences
- Thresholds for deformation need calibrating on known-good characters; the numbers measured here suggest "smallest face-area ratio at a 90° joint bend ≥ 0.25 and no new self-intersections" as a first pass, with 135° bends reported but not failed.
- Mirrored-weight comparison needs a symmetric mesh; when vertices have no mirror partner within tolerance the check should report "asymmetric mesh" and skip, not fail.

### Gaps
- No published thresholds for acceptable volume loss, stretch or intersection at joints were found; all deformation thresholds below are proposals from these measurements.

---

## Checkable rules

Each rule: what to measure with `bpy`, a threshold, and where the rule comes from. "Proposed" marks thresholds chosen from the measurements in these notes and not from a published source. Section numbers refer to the findings above.

### Takeaway
Sixty-seven rules, grouped by build stage; groups A to D need no rendering and no export.

### Cited Findings

**A. Rig structure (armature in rest position)**

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| A1 | Armature object transform applied | `obj.scale`, `obj.rotation_euler`, `obj.matrix_world` after `view_layer.update()` | scale = (1,1,1) ± 1e-4, rotation 0; uniform and positive in any case | §1 [T][P] |
| A2 | Mesh transform applied and origin on the armature origin | `mesh.matrix_world` vs `rig.matrix_world`; `mesh.matrix_parent_inverse` | identical within 1e-4 | §1 [P] glTF ignores the mesh node's transform |
| A3 | Dependency graph current before any measurement | call `bpy.context.view_layer.update()` first | always | §1 [T] |
| A4 | Exactly one root bone | `[b for b in arm.bones if b.parent is None]` | length 1 | §1 [T], Epic [S] |
| A5 | Exactly one root among deform bones | walk each deform bone up to its nearest deforming ancestor; count those with none | 1 | §2 [T] (Rigify gives 98) |
| A6 | Helpers do not deform | `bone.use_deform` for root, IK targets, poles, controls; deform bones with no vertex group, or with an empty one | none unintended | §1 [T][S] |
| A7 | No zero-length or tiny bones | `bone.length` | ≥ 1e-4 × rig height (proposed) | §1 |
| A8 | Unique names, sided names Blender recognises | `bpy.utils.flip_name(n) != n` for every bone off the centre line (`abs(head.x) > eps`) | all true | §1 [T][S] |
| A9 | Every sided bone has its partner | `flip_name(n) in arm.bones` | all true | §1 [S] |
| A10 | Left and right bones mirrored in place and roll | head, tail mirrored in X; `x_axis_R == -mirror(x_axis_L)` | ≤ 1e-4 m, ≤ 1e-3 | §1 [T] |
| A11 | Centre bones on the centre line | `abs(head.x)`, `abs(tail.x)` for unsided bones | ≤ 1e-4 m | §1 |
| A12 | Character faces −Y, left side on +X, stands on z = 0 | sign of `.L` bone x; lowest evaluated vertex z | `.L` at x > 0; min z within 1 cm of 0 (proposed) | §3 [P] Godot |
| A13 | Limbs pre-bent | angle between consecutive bones of every IK chain | ≥ 0.5° (0.11° already solves; 0 fails) | §1 [T] |
| A14 | IK chain length set | `constraint.chain_count` on every `IK` constraint | > 0 and ≤ number of limb bones | §1 [T] |
| A15 | IK target and pole are not children of the chain they drive, and do not deform | parent walk; `use_deform` | false | §1 |
| A16 | One rotation mode per bone, quaternion or a chosen Euler order; no mixed keys | `pose_bone.rotation_mode` vs data paths keyed (`rotation_quaternion` / `rotation_euler`) | keyed path matches mode | §1 manual [S] |
| A17 | Children of a bone that is scaled non-uniformly do not shear | for keyed non-uniform `scale`, children's `inherit_scale`; or measure column dot products of `pose_bone.matrix` | `inherit_scale` in `ALIGNED`, `AVERAGE`, `NONE`, or max abs dot ≤ 0.02 (proposed) | §1 [T], manual [S] |
| A19 | For Godot humanoid retargeting: hinge joints bend about local +X | for elbows and knees, the rest bend axis (cross product of parent and child directions) against the child's `x_axis` | abs(dot) ≥ 0.95 (proposed threshold; rule from Godot) | §2 [P] Godot |
| A18 | Not a raw Rigify rig when the target is a game | bone collections named `DEF`, `ORG`, `MCH`, or `DEF-` prefix, together with A5 failing | warn, require a flattened deform skeleton | §2 [T] |

**B. Skin (mesh bound, rest position)**

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| B1 | One Armature modifier, pointing at the rig | `[m for m in mesh.modifiers if m.type == 'ARMATURE']`; `m.object`; `use_vertex_groups` | exactly 1 (2 only with `use_multi_modifier`), object is the rig | §1 |
| B2 | Mirror before Armature; Subdivision, Bevel, Solidify after | index order in `mesh.modifiers` | Mirror index < Armature index < Subsurf index | §1 [T] |
| B3 | Every vertex has deform weight | per vertex, sum of weights in groups whose name is a bone with `use_deform` | 0 vertices with sum < 1e-6 | §1 glTF [P], Epic [S] |
| B4 | Weights normalised | same sum | abs(sum − 1) ≤ 1e-3 in Blender; strict 2e-7 × count only applies to the exported file | §1 glTF [P], [T] |
| B5 | At most 4 influences | count of non-zero deform weights per vertex | ≤ 4 (≤ 8 only if the target supports it) | §1 [P][S] |
| B6 | No group without a bone, no `.001` duplicates | `g.name not in arm.bones` | none | §5 [T] |
| B7 | No deform bone without weights (unless intended) | deform bones whose group is missing or all zero | list is empty or explained | §1 [P] bone heat failure signature |
| B8 | Automatic weights really succeeded | after `parent_set(type='ARMATURE_AUTO')` run B3 and B7; do not trust the return value | both pass | §1 [P][T] |
| B9 | Mirrored weights on a symmetric mesh | KD-tree lookup of the mirrored vertex; compare weight of bone `n` with weight of `flip_name(n)` | worst difference ≤ 0.02; skip if vertices lack partners within 1 mm (proposed) | §7 [T] |
| B10 | No bleed across the centre line | vertices with x > 2 cm carrying weight from `.R` bones (and the reverse) | none above 0.05 outside the pelvis and chest (proposed) | §1 [T] |
| B11 | No bleed between neighbouring limbs | vertices of one finger or one leg with weight from the neighbour's bones | none above 0.05 (proposed) | §1 [T] |
| B12 | No tiny stray weights | weights under 0.01 | none after clean with `keep_single=True` then normalise | manual [S] |
| B13 | Mesh fit for automatic weights | loose vertices, doubles (`bmesh.ops.find_doubles`), number of disconnected islands, unapplied Mirror | none; islands reported | §1 [S] |
| B15 | Mirror can hand weights to the other side | when a Mirror modifier with `use_mirror_vertex_groups` is above the Armature modifier: for every sided deform group on the mesh, `flip_name(group.name) in mesh.vertex_groups` | all present (an empty group is enough) | §1 [T] |
| B14 | Shape keys safe | `mesh.data.shape_keys` present and any modifier other than Armature on the mesh → export with modifiers not applied | enforced | §1 [T][P] |

**C. Deformation test (pose, measure, restore)**

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| C1 | Judge with the skinning the target uses | set `use_deform_preserve_volume = False` for glTF and engines | always | §1 glTF [P] |
| C2 | Standard poses | elbow 90 and 135, knee 90 and 135, arm up 90, arm forward 90, thigh forward 90, forearm twist 90, head turn 70, spine bend 45, each side | all run | §7 [T] |
| C3 | No collapse at 90° bends | smallest ratio of posed to rest face area among faces weighted to the joint's bones | ≥ 0.25 (proposed; measured 0.36 to 0.41 good, 0.04 to 0.07 collapsed) | §7 [T] |
| C4 | No new self-intersection at 90° bends | `BVHTree.FromBMesh(bm).overlap(self)` minus pairs sharing a vertex, minus pairs present at rest | 0 new pairs (proposed) | §7 [T] |
| C5 | No over-stretch | largest posed/rest edge length | ≤ 2.5 at 90° (proposed; measured 1.8 to 2.5) | §7 [T] |
| C6 | Twist keeps volume per region | volume of the closed sub-mesh or tube around the twisting bone | ≥ 0.90 at 90° with linear skinning, else add a twist bone (proposed; a bare tube gives 0.873) | §1 [T] |
| C7 | Nothing left behind | after moving the root bone 1 m, every evaluated vertex moved 1 m | max deviation ≤ 1e-4 | §1 [P] |
| C8 | Mirrored poses mirror | pose `.L`, mirror the result, compare with posing `.R` | max vertex difference ≤ 1 mm (proposed) | §1 |
| C9 | IK reaches | move each IK target a known distance inside reach; chain tip error | ≤ 1 mm; ancestors above the chain unrotated | §1 [T] |
| C10 | Pose is restored | all pose bones back to identity, frame restored | exact | hygiene |

**D. Animation data**

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| D1 | Every animated object has action and slot | `ad.action is not None` and, when `hasattr(ad, 'action_slot')`, `ad.action_slot is not None` | all | §4 [T] |
| D2 | Clip names are deliberate | `action.name` | not matching `r'.*Action(\.\d+)?$'`; loops for Godot end in `-loop` | §3 [T][P] |
| D3 | Quaternion keys continuous and not too far apart | dot of consecutive key quaternions; angle between them | dot > 0; angle ≤ 90° (at 120° the quarter points are already 2.2° off) | §1 [T] |
| D4 | Loop closes in world space | evaluated `pose_bone.matrix` of every deform bone at first frame and first + N | position ≤ 0.1% of height, rotation ≤ 0.5° (proposed) | §3, §6 |
| D5 | Loop speed continuous | per bone, compare the step into the seam with the step out of it against the largest mid-clip acceleration | no worse than 1.25 × the largest mid-clip change (the skill's present rule) | §6 [S] |
| D6 | Planted feet do not slide | for frames where the foot or toe tip is within 1 cm of the ground and moving down less than 1 mm per frame, horizontal world movement per frame (minus intended root travel) | ≤ 0.5% of height per frame and ≤ 1 cm over the contact (proposed) | §3, §6 [S] |
| D7 | Stride matches travel | horizontal travel of a planted foot relative to the hips over one cycle ÷ cycle time | equals the stated speed within 5% (proposed) | §3 [S] |
| D8 | Timing in a human range (when events are labelled) | frames per step, blink length, head turn length at 24 fps | step 8 to 24 (12 normal), blink 3 to 6, head turn 8 to 16 | §6 [S] |
| D9 | Not twinned | correlation of left and right limb angle curves at zero lag over a non-symmetric action | report when > 0.95 with offset 0 frames (proposed) | §6 [S] |
| D10 | Has holds and uneven spacing | per key pose, frames with joint speed under a small threshold; coefficient of variation of per-frame tip speed | at least one hold ≥ 4 frames in acting clips; variation > 0.3 (proposed) | §6 [S] |
| D11 | No one-frame pops | largest per-frame change of any bone angle against the median | report over 8 × median (proposed) | §6 |

**E. Exported glTF (read the GLB, then validate)**

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| E1 | Validator clean | `gltf-validator` `validateBytes` | 0 errors; warnings limited to `NODE_SKINNED_MESH_NON_ROOT` | §3 [T][P] |
| E2 | One skeleton tree | joints whose parent is not a joint | 1 | §1 [T] |
| E3 | Only deform bones | joint names vs bones with `use_deform` | equal sets | §3 [T] |
| E4 | Influences | validator `info.maxInfluences`; attributes `JOINTS_1` absent | ≤ 4 | §3 [P] |
| E5 | Weights | sum of `WEIGHTS_0` per vertex | within 2e-7 × non-zero count for floats | glTF [P] |
| E6 | Clips | `animations[].name` | exactly the expected names, no `*Action` | §3 [T] |
| E7 | Time starts at 0 | first element of each sampler input | 0.0 | §3 [T], glTF [P] |
| E8 | Loop clip closes and has full length | first and last output of every channel equal (or negated quaternion); last time = N / fps | within 1e-4 | §3 [T] |
| E9 | No scale on armature or mesh node | `nodes[].scale` | absent or (1,1,1) | §1 [T] |
| E10 | Shape keys survived | `len(primitive.targets)` | number of shape keys minus the basis | §1 [T] |
| E12 | Only this character's clips | `animations[].name` against the actions used by this rig (active or on its NLA tracks) | no others; export with `export_anim_single_armature=False` when the file holds other animated armatures | §3 [T], last section [T] |
| E11 | Rest pose exported | `export_rest_position_armature=True`, armature in rest or the pose reset before export | enforced | §3 [P] |

### Inferences
- Groups A, B and D1 to D3 cost milliseconds and should run on every build; C needs dependency-graph evaluations (about 0.25 s per pose on 21,000 vertices); E needs an export.
- Rules marked "proposed" should be calibrated against two or three characters known to be good (for example a Blender Studio rig and a Mixamo-style game rig) before being enforced as failures.

### Gaps
- No rule here covers FBX output; reading FBX back needs Blender's own importer or an engine. A round trip through `wm.fbx_import` (4.5 and later) could give joint count, root count and scale, but was not tested.
- Bone roll "correctness" beyond mirror consistency has a numeric definition only for Godot's humanoid profile (rule A19); nothing comparable was found for Unity or Unreal.

---

## Gaps or errors in the existing skill

Two versions were examined, because the skill changed while this research was running:

- **Committed version** (git commit `e4f0e5a`; `motion.py` 253 lines; `SKILL.md`). All of the research, and every numbered item in the first three lists below, refers to this version. It was run on Blender 4.2.23, 4.5.18 and 5.3.1.
- **Working copy** as it stood on 25 Dec 2026 at 04:53 UTC (uncommitted, edited by another session during this research: `motion.py` 23,441 bytes with new `clip`, `ik`, `export_gltf` and a `helpers=` argument; new `scripts/rig_check.py`; `SKILL.md` unchanged). Each item carries its status in that snapshot, and the fourth list gives what was still open or newly wrong in it. Those re-tests ran on all three Blender versions with identical results.

### Takeaway
The committed script ran on all three versions and built structurally sound bodies, but had five real defects (modifier order with Mirror, stale matrices, duplicate groups on re-binding, unnormalised and bleeding weights, a crash on pose bones) and no audit, no IK and no export code. The working copy already fixes most of that. What remains is narrower: one check in the new `rig_check.py` that can never fire, an export that picks up other characters' clips, a Mirror case that still deforms wrongly, a stress test built on the one metric that does not detect collapse, a checker that reports faults on the skill's own IK handles, and a `SKILL.md` that does not yet describe the new functions.

### Cited Findings

**Wrong in the committed version (each reproduced)**
1. [T] `_attach()` moved the Armature modifier to the top of the stack, above Mirror, so the mirrored half copied the original half's pose. — [probe_skill.py](rigging_animation_probes/probe_skill.py). *Working copy: order fixed (Mirror, then Armature); see item 28 for the case that still fails.*
2. [T] `bind_chain`, `bind_auto`, `copy_weights` and `_attach` read `matrix_world` without updating the dependency graph: a rig or mesh moved earlier in the same script was weighted in the wrong place and ended at x = 6 instead of 3. — [probe_more2.py](rigging_animation_probes/probe_more2.py). *Working copy: fixed (mesh at x = 3.0, weights on the right bone).*
3. [T] `bind()` and `bind_chain()` created `upper.001`, `lower.001` on a second call, groups no bone uses; `bind()` never cleared other groups. — [probe_skill.py](rigging_animation_probes/probe_skill.py). *Working copy: fixed.*
4. [T] `bind()` with a bone name that does not exist returned normally and left every vertex unweighted. — [probe_skill.py](rigging_animation_probes/probe_skill.py). *Working copy: fixed (raises `KeyError` listing the bones).*
5. [T] `bind_auto()` rounded weights to 0.01 after normalising: 1,622 of 21,442 vertices of the skill's own body had a sum off by more than 0.001 (worst 0.01). — [probe_body.py](rigging_animation_probes/probe_body.py). *Working copy: fixed (0 vertices off).*
6. [T] `bind_auto()` let weights cross between the legs: 51 left-side vertices (x > 2 cm) carried more than 5% right-side weight. — [probe_body.py](rigging_animation_probes/probe_body.py). *Working copy: fixed in effect. 34 vertices remain between 2 and 5 cm from the centre line (worst 0.08), none beyond 5 cm ([probe_workingcopy_residual.py](rigging_animation_probes/probe_workingcopy_residual.py)).*
7. [T] `key()` crashed on a pose bone (`'PoseBone' object has no attribute 'animation_data'`). — [probe_skill.py](rigging_animation_probes/probe_skill.py). *Working copy: fixed.*
8. [T] `rig()` left every bone `use_deform=True`, so "glTF with only the deforming bones" had no effect and control bones were exported. — [probe_skill.py](rigging_animation_probes/probe_skill.py). *Working copy: fixed when the new `helpers=` argument is used; nothing warns when it is not.*
9. [T] `pose(stretch=...)` scales a bone non-uniformly while its children inherit scale fully; a child rotated 45° under a parent stretched 1.4 shears (axis dot product −0.466). — [probe_skill.py](rigging_animation_probes/probe_skill.py). ***Working copy: still open** (same −0.466; the docstring now says the stretch is passed to children). Fix: set the children's `inherit_scale` to `'ALIGNED'` or `'AVERAGE'`, or limit stretch to leaf bones.*
10. [T] `pose()` cannot turn a bone 180° or more between two keys (360° becomes 0°), and far-apart keys move unevenly (0° to 170° reads 35.8° at a quarter of the time, not 42.5°). — [probe_skill.py](rigging_animation_probes/probe_skill.py); [probe_more2.py](rigging_animation_probes/probe_more2.py). *Working copy: documented (keep keys under 120° apart) and reported by `rig_check.motion_notes` above 125°.*

**Wrong in the committed version by reading the code (not run)**
11. `curves()` returned the F-curves of every slot of the action, so `ease`, `cycle`, `on_twos`, `same_way` and `check_loop` touched other objects' channels in a shared action. *Working copy: fixed; they now use the slot-aware `of()`.*
12. `_attach()` kept an old Armature modifier pointing at the previous rig when a mesh was bound to a new one. *Working copy: fixed.*
13. `follow()` took "down" in armature space, wrong for a rotated armature. *Working copy: fixed.*
14. `check_loop()` compares raw F-curve values, so it cannot see a seam made by constraints, IK or parents, and says nothing about the exported clip. ***Working copy: still open.***

**Missing in the committed version**
15. [T] No export function; the SKILL.md line omitted the settings that decide the result (deform-only needs flagged bones, clips start at 1/24 s by default, every action in the file is exported, Apply Modifiers can drop shape keys). — [probe_skill.py](rigging_animation_probes/probe_skill.py); [probe_more.py](rigging_animation_probes/probe_more.py). *Working copy: `export_gltf()` added with slide-to-zero, deform-only and rest position; see items 29 and 33.*
16. [T] Loop rule stated for renders only; a game clip needs the repeated pose kept as the last key and a start at time 0. — [probe_more.py](rigging_animation_probes/probe_more.py). *Working copy: stated in the `export_gltf` docstring; not yet in SKILL.md.*
17. [T] No action handling: automatic clip names, no second clip, no slot on a second rig. — [probe_more.py](rigging_animation_probes/probe_more.py). *Working copy: `clip()` added and verified (names, stash track, slot); see item 34.*
18. No audit of rig or skin and no deformation test. *Working copy: `rig_check.check()` and `stress()` added; see items 27, 30, 31, 32.*
19. [T] No IK helper; the two script defaults that break IK were not mentioned. — [probe_more.py](rigging_animation_probes/probe_more.py). *Working copy: `ik()` added with `chain_count` set and a straight-limb refusal; see items 27 and 31.*
20. No foot-slide measurement. *Working copy: `rig_check.slide()` added; it reads the posed skeleton in world space, which is the right basis. Its 5 mm limit is absolute, not relative to character height, and an in-place walk cycle will always be reported.*
21. [T] Nothing on twisting: linear skinning loses 12.7% of a tube's volume at a 90° twist, Preserve Volume fixes it in Blender only, games need a twist bone. — [probe_skill.py](rigging_animation_probes/probe_skill.py). ***Still open.***
22. Nothing on applied transforms, mesh origin matching the rig, rest pose at export, more than 4 influences. *Working copy: scale and influence count are checked; rotation, negative scale and origin mismatch are not.*
23. [T] The Rigify note omits the export consequence (706 bones, 52 bendy deform bones, 98 deform roots after a deform-only export). — [probe_rigify.py](rigging_animation_probes/probe_rigify.py). ***Still open (SKILL.md unchanged).***
24. The mirror-naming note is correct and matches Godot's convention; it could add that `armL`-style names are not recognised by Blender. — [probe_more.py](rigging_animation_probes/probe_more.py); [Godot: Model export considerations](https://docs.godotengine.org/en/latest/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)

**Confirmed correct**
25. [T] "Plain Python for Blender 4.2 and later (tested on 4.5 LTS and 5.3)": the committed script and the working copy both ran on 4.2.23, 4.5.18 and 5.3.1, including a glTF export. — [probe_versions.py](rigging_animation_probes/probe_versions.py); [probe_workingcopy_defects.py](rigging_animation_probes/probe_workingcopy_defects.py)
26. [T] Bodies from `figure.body()` rigged with `motion.rig()` have one root, paired and mirrored sided bones, no zero-length bones, identity transforms, pre-bent limbs (1.20° and 2.75°), no unweighted vertices and at most 4 influences. SKILL.md's blink, head-turn and step timings sit inside the ranges found in section 6. — [probe_body.py](rigging_animation_probes/probe_body.py)

**Still open or newly wrong in the working copy (snapshot of 25 Dec 2026, 04:53 UTC)**
27. [T] **`rig_check.check()` never detects a straight IK limb.** It compares `chain[0].bone.vector` with `chain[1].bone.vector`, but `Bone.vector` is expressed relative to each bone's own parent, so the two vectors are in different spaces. For an exactly straight leg the checker computed 180° (123.7° with tilted hips) and reported nothing; the result changed with the hips' direction and not with the knee. Fix: compare `bone.tail_local - bone.head_local` of the two bones (armature space). `motion.ik()` has its own correct test, so only hand-made or imported IK is affected. — [probe_checker_straight_limb.py](rigging_animation_probes/probe_checker_straight_limb.py)
28. [T] **Mirror plus one-sided binding still deforms wrongly.** With the corrected order, a half mesh bound to `arm.L` moved on both sides (z = 1.5 and 1.5), because no `arm.R` group existed for the Mirror modifier to hand the copy to; with an empty `arm.R` group it was correct (1.5 and 1.0). `rig_check.check()` reported nothing. Fix: when a Mirror modifier sits above the Armature, create the missing flipped-name groups in `_attach()`, and add rule B15 to the checker. — [probe_mirror_groups_shapekeys.py](rigging_animation_probes/probe_mirror_groups_shapekeys.py)
29. [T] **`export_gltf(path, alice)` also wrote Bob's clip.** With a second animated character in the file, the export of one rig contained `['bob_wave', 'idle', 'walk-loop']` (Bob's clip written into Alice's file); the report raised no note. With `export_anim_single_armature=False` the same call wrote `['idle', 'walk-loop']`, because `clip()` already keeps finished clips on NLA tracks. — [probe_workingcopy_residual.py](rigging_animation_probes/probe_workingcopy_residual.py)
30. [T] **`rig_check.stress()` measures whole-mesh volume, which does not detect joint collapse on a full character.** On the skill's body it returned 98% at 60° and 94% at 120° with no collapse note (its limit is 85%), while the same body has faces shrunk to 4% to 7% of their area and 74 to 107 new self-intersections at 135° elbow and knee bends. Only its edge-stretch note fired (3.1 times at 120°). Fix: per joint, measure the smallest face-area ratio and new self-intersecting pairs (rules C3, C4), or the volume of only the vertices weighted to that joint. The suggested cure "turn on Preserve Volume" also needs the caveat that it does not reach a game engine. — [probe_workingcopy_residual.py](rigging_animation_probes/probe_workingcopy_residual.py); [probe_body.py](rigging_animation_probes/probe_body.py)
31. [T] **The checker faults the skill's own IK.** After `motion.ik(rig, 'forearm.L')` and `motion.ik(rig, 'shin.L')`, `rig_check.check(game=True)` reported: side bones without a partner (`forearm.L.ik`, `shin.L.ik`), three bones without a parent, and IK without a pole target on both limbs. The handle bones are created without a parent and without a pole. Fix: parent handles to the root bone (they then also travel with the character), exclude non-deforming helpers from the pairing test, and either add an optional pole to `ik()` or drop the pole note for two-bone chains that are pre-bent. — [probe_workingcopy_residual.py](rigging_animation_probes/probe_workingcopy_residual.py)
32. By reading `rig_check.skin_notes()`: groups that name no bone are reported only when they end in a number (`upper.001`), so a misspelt group passes; deform bones with no weights (the signature of a failed automatic-weights solve, rule B7) are not reported; the cross-side test starts at 35% opposite weight, far above the 5% used in these notes; the unnormalised test allows 2%.
33. [T] `rig_check.gltf_report()` does not notice lost shape keys or a loop cut one frame short (a 24-key clip ending at 0.9583 s with unequal ends passed with no note), does not read weight sums, and nothing runs the Khronos validator (rules E1, E5, E8, E10). — [probe_workingcopy_residual.py](rigging_animation_probes/probe_workingcopy_residual.py)
34. [T] `clip(target, name)` reuses any existing action of that name: `clip(carol, 'idle')` after Alice's `idle` gave Carol the same action and the same slot (`OBalice`). Carol then plays Alice's motion, which may be wanted, but keys added for Carol change Alice's clip, and two characters cannot each own a clip called `idle`. Fix: make the reuse explicit (an argument), otherwise create a new action or a new slot per character. — [probe_workingcopy_defects.py](rigging_animation_probes/probe_workingcopy_defects.py)
35. `SKILL.md` (unchanged at the snapshot) does not mention `clip`, `ik`, `export_gltf`, `helpers=` or `rig_check`, still gives the render-only loop rule, and `rig_check.py`'s docstring points to `references/pitfalls.md`, which did not exist in the skill folder.

### Inferences
- The order of work that follows from the snapshot: fix items 27, 28 and 29 (each a few lines and each a wrong result with no warning), then item 30, since the stress test is what would show whether later weight changes are improvements.
- Items 9, 14, 21 and 23 are the remaining gaps from the committed version; 21 and 23 are documentation, 9 and 14 are code.
- A test suite for this skill should contain the failing cases found here as fixtures: a half mesh with a Mirror modifier, a file with two animated characters, an exactly straight hand-made IK limb, a mesh with a shape key and a Subdivision modifier, a rig moved before binding, and a body bent to 135° at elbow and knee.

### Gaps
- The working copy was still being edited when the snapshot was taken (checksums of the files tested: `motion.py` 5aeee3f3, `rig_check.py` 18d507fa); later edits are not covered. The probe scripts named `probe_workingcopy_*.py`, `probe_checker_straight_limb.py`, `probe_mirror_groups_shapekeys.py` and `probe_body.py` import the skill from the repository, so re-running them shows the current state.
- Neither version was tested on Blender 4.4, on meshes with a Multires modifier, or with FBX output.
- The SKILL.md claims "hop 16 to 24 frames", "eyes move two to four frames before the head" and "hips lead, then chest, head, arms, fingers, each two or three frames later" were neither confirmed nor contradicted by any source reachable in this session.
