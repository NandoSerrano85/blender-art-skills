# Rig-ready and production-rigged characters: poses, pose tests, skin measures, Rigify, hands and faces, corrective shapes (Blender 5.0 and later, as of 30 December 2026)

How to read the source marks:

- **[P] Primary text or code read in full** in this session (GitHub sources: VRM specification, Roblox creator docs, glTF 2.0 spec, Blender manual source, paper code).
- **[S] Search summary only.** The page itself could not be opened: this session's network blocks arXiv, Adobe, Epic, Unity, Vicon, Apple, Reallusion, Autodesk and docs.blender.org. The search tool returned quoted passages from the page. Treat exact wording and numbers as "very likely", not "verified".
- **[T] Tested here** in Blender 5.3.1 without a window (the `bpy` module), on synthetic meshes or on this repository's own body kit (`figure.body` + `figure.retopo` + `motion.bind_auto`). Nothing was tested in 5.0, 5.1, 5.2 or 5.4. The link given is to the code or doc the test relates to.

These notes do not repeat what the repository already has: `research_notes/Blender art skills pitfalls research/rigging_animation.md` (Rigify counts, exporter defaults, check table) and `research_notes/Anatomy for modelling and rigging/rigging_from_anatomy.md` (joint placement, twist, joint limits, helper bones).

---

## 1. A pose or T pose: which arm angles and hand, leg and foot conventions do the targets ask for, and why?

### Takeaway
There is no single right pose, so "rig ready" must be checked against a named target. VRM and Autodesk HumanIK demand a strict T pose with exact hand rules; Unity needs a T pose for its Avatar but can turn the arms itself; Unreal and MetaHuman use an A pose; Mixamo, AccuRIG and Roblox take either. Only VRM publishes rules exact enough to test without judgement. An A pose in the 35 to 50 degree range that can be turned by script into a T pose covers all of them.

### Cited Findings

**Table of targets**

| Target | Arms | Hands and fingers | Legs and feet | Other | Mark |
|---|---|---|---|---|---|
| VRM 1.0 | Horizontal, along X, parallel to the ground | Palms down; four fingers parallel to X, nails up; thumb parallel to the ground at exactly 45 degrees between X and forward, rolled 90 degrees | Feet parallel to the forward axis, "must not be V-shaped"; soles at height 0 | Shoulders relaxed and in lowest position; symmetric; every node scale positive and uniform | [P] |
| HumanIK (Maya, MotionBuilder) | Horizontal along X, left arm on +X | Hands flat, palms to the ground, thumbs parallel to X | Feet at right angles to the legs, toes along Z, no turn about Y | Faces +Z, head up +Y | [S] |
| Unity Humanoid | T pose needed for the Avatar; "Enforce T-Pose" command repairs it | Not specified in the text found | Not specified | At least 15 bones, hips as root | [S] |
| Unreal Mannequin (UE5) | A pose; published figures for the angle below horizontal disagree: 45, 50, 60 | Not found | Not found | The retarget pose must match between source and target | [S] |
| MetaHuman | 5.6: exact MetaHuman A pose. 5.7: anything between A and T, A still best | Not found | Not found | Non-standard topology is accepted | [S] |
| Mixamo | "Default or neutral pose"; T officially assumed, A converted (forum) | Fingers optional, four skeleton sizes | Not found | Humanoid, at origin, no extra objects, nothing separated, no big hair, tail or wings | [S] |
| AccuRIG | A or T recommended, also the bent-wrist scan pose; no angle published | Thumbs must not touch the body or other fingers | Clear gaps | Pose Offset sliders fix limbs entering the body | [S] |
| Roblox Avatar Setup | A or T; I pose (arms down) "may yield lower quality" | None | No limb may overlap another seen from the front | Watertight apart from eyes and mouth, distinct neck, front faces -Z, no accessories or hair, at most 10,742 triangles | [P] |

Sources for the table and further facts:

- [P] VRM's pose rules are written as separate testable definitions (1.1 to 1.8 for how the mesh looks, 2.1 for numbers). It gives reasons: sole height must be readable because it "is impossible to calculate the height of the sole surface by simply seeing the bone transform"; lowest shoulders make models with and without shoulder bones equal. — [VRM 1.0 T-pose](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/tpose.md)
- [P] Roblox lists the 12 input rules, among them: "Ensure that no limbs obscure or overlap each other from the front view", "Distinct neck area", "Watertight ... with the exception of the eyes and mouth", front toward negative Z. Limits: head 4,000 triangles, 1,248 per arm, 1,248 per leg, torso 1,750, total 10,742. — [Roblox: Avatar Setup requirements](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar-setup/auto-setup-requirements.md)
- [P] Roblox also has a skin rule set: at most 4 influences a vertex and no influence on the root bone. — [Roblox: character body specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/character-bodies/specifications.md)
- [S] HumanIK: arms along X, palms to the ground, thumbs parallel to X, feet perpendicular to the legs; the stance must match "as closely as possible" because otherwise the solvers work on faulty data. — [Autodesk: prepare a skeleton for HumanIK](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-CharacterAnimation/files/GUID-8D27BAFD-7785-4173-860E-515FEB2E9C98.htm); [HumanIK SDK: default T-stance](https://help.autodesk.com/cloudhelp/2016/ENU/HumanIK-SDK-Help/files/GUID-85AEC0B3-AA98-4BEE-9D59-B1D5AE2782EA.htm)
- Conflict: VRM wants the thumb at 45 degrees between sideways and forward, HumanIK describes thumbs parallel to X. A model cannot satisfy both without turning the thumb. — [VRM](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/tpose.md); [Autodesk](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-CharacterAnimation/files/GUID-8D27BAFD-7785-4173-860E-515FEB2E9C98.htm)
- [S] Unity advises modelling in a T pose because it leaves room to refine detail such as the underarms and makes it easier to place the rig inside the mesh. Hips must be the root; at least fifteen bones. — [Unity: preparing humanoid assets](https://docs.unity3d.com/6000.0/Documentation/Manual/UsingHumanoidChars.html); [Unity: configuring the Avatar](https://docs.unity3d.com/Manual/ConfiguringtheAvatar.html)
- [S] Unreal arm angle: a forum answer lowers a T pose by about 50 degrees to match Epic's pose; a mocap guide says 45; a tutorial set 60. No Epic page with a number was found. — [Epic forum](https://forums.unrealengine.com/t/is-there-a-quick-way-to-perfectly-match-t-pose-skeleton-to-ue5s-standard-a-pose-when-retargeting/569850); [MocapOnline](https://mocaponline.com/blogs/mocap-news/character-rigging-for-motion-capture); [polyCube1](https://note.com/polycube1/n/n7cc4f5f8b285?hl=en)
- [S] MetaHuman: the tool has a "Target mesh is in MetaHuman A-Pose" checkbox; on gives a 1:1 result, off makes the tool repose the mesh. 5.7 accepts "any pose between A-pose and T-pose". — [Epic: body conform controls](https://dev.epicgames.com/documentation/metahuman/body-conform-controls); [MetaHuman 5.7 news](https://www.metahuman.com/news/metahuman-5-7-brings-major-improvements-to-body-conforming-with-more-to-come)
- [S] Mixamo: humanoid only, distinct head, body, arms and legs; extra limbs, wings, tails, large hair or clothes can make it fail; no other objects in the file; not separated; at the world origin; strongly asymmetric or already posed characters may fail. — [Adobe: upload and rig](https://helpx.adobe.com/creative-cloud/help/mixamo-rigging-animation.html); [Adobe: common questions](https://helpx.adobe.com/be_en/creative-cloud/faq/mixamo-faq.html)
- [S] AccuRIG: A or T pose recommended; thumbs close to the body get wrong weights because the parts cannot be told apart. — [Reallusion support](https://kb.reallusion.com/Product/53076/AccuRIGs-autodetection-is-not-working-correctly-when-I-import-a-character-in-a-standing-pose); [Reallusion forum](https://forum.reallusion.com/PrintTopic556816.aspx)
- [S] Reasons given for each pose. T: bones line up with the world axes, automatic joint finding and mirroring are easier, common neutral for exchange. A: arms 30 to 45 degrees down put the shoulder nearer its working position, so it stretches less; the price is harder bone alignment and more bleeding of weights between arm and torso. These are blog-level sources that agree with one another. — [CG Cookie forum](https://blog.cgcookie.com/forums/topic/t-pose-or-not-to-t-pose-or-a-pose/); [vi3w](https://vi3w.in/guides/a-pose-vs-t-pose)
- [P] Rigify's manual: draw a straight line from shoulder to hand and from hip to ankle, then "add a slight bend" at elbow and knee; bone roll is then worked out from the bend (Rigify 0.5 and later). — [Blender manual: Rigify bone positioning](https://docs.blender.org/manual/en/latest/addons/rigify/bone_positioning.html) (read from the manual source)
- [T] How much bend is enough, on a Rigify basic human fitted by script to the kit body (hand pulled 30 % toward the shoulder, foot lifted 20 cm): at exactly 0 degrees Rigify still generates without any error, but the elbow then moves 2.5 cm the wrong way and the knee does not go forward (0.3 cm). At 0.05 degrees and above, both bend the right way (elbow 15 to 17 cm back, knee 19 to 22 cm forward). So the fault is silent, and a check is needed. — [Rigify source](https://github.com/blender/blender/tree/main/scripts/addons_core/rigify)
- [T] Rigify's own human meta-rig has the upper arm 28 degrees below horizontal, 21.5 degrees of elbow bend and 10 degrees of knee bend. The kit body stands at 38 degrees below horizontal. — [Rigify human meta-rig](https://github.com/blender/blender/blob/main/scripts/addons_core/rigify/metarigs/human.py)

### Inferences
Checks a script can make on the rest pose, for a rig with named joints (tolerances are proposals, not published numbers, except where marked):

| Check | How | Pass |
|---|---|---|
| Arm angle | `asin(-d.z)` of the normalised upper-arm vector | T: within 5 degrees of 0. A: 30 to 60. Below 65 for any automatic rigger |
| Arm is one straight line | angle between upper arm and forearm | 1 to 25 degrees; 0 is an error (IK has no direction) |
| Knee and elbow bend side | side of the joint from the straight line hip to ankle or shoulder to wrist | knee forward, elbow back |
| Leg line | angle between thigh and shin | 0.5 to 12 degrees |
| Feet | angle of foot bone (seen from above) to the facing axis | VRM: within 3 degrees; others within 15 |
| Soles | lowest mesh point | within 2 mm of 0 per metre of height (VRM demands 0) |
| Palms | normal of the plane through index, little finger and wrist | T for VRM and HumanIK: within 10 degrees of straight down |
| Fingers | direction of each finger bone against the hand bone | VRM: within 10 degrees; for free thumbs: distance finger to finger above 1 edge length |
| Limb gap | no crossed faces in the rest pose (`BVHTree.overlap`), and for Roblox no overlap in the front view | 0 |
| Symmetry | mirror each vertex, nearest-point distance | below 0.5 % of height |
| Facing | -Y in Blender (becomes +Z in glTF) | exact |

- Keep the model in one A pose and make the T pose by script: rotate the upper arms level, then either export that as the rest pose (`pose.armature_apply` after applying the Armature modifier) or as the first frame. [T] On the kit, turning 38 degrees up to a T pose kept 100 % of the volume, longest edge growth 1.44, and crossed no faces, so for this kit the change is safe.

### Gaps
- No official number was found for the arm angle of the UE5 Mannequin, the MetaHuman A pose, Mixamo or AccuRIG. A loaded Mannequin would settle it (`upperarm_l` reference pose), but that needs Unreal.
- No target states a leg stance width. "Shoulder width, no contact between thighs" is common advice without a source.
- Finger rules for Unity, Unreal, Mixamo and AccuRIG were not found in official text.

---

## 2. Which pose suites (range-of-motion tests) are used: poses, angles, frames?

### Takeaway
No studio-wide standard exists; two search rounds found none, and only one tool with fixed numbers per joint. What is published falls in three kinds: an ordered list of about 15 moves (Vicon), random poses inside joint limits (papers and Unreal's ML Deformer), and one-joint-at-a-time sweeps (scripts). A good automatic suite uses all three ideas: single joints, about 20 named combined poses, and a small seeded random set.

### Cited Findings
- [S] Vicon Shogun Live 1.18, ordered list: 1 A-pose, 2 hip rotation, 3 twist waist, 4 roll thighs, 5 roll arms, 6 shrug shoulders, 7 raised leg kicks, 8 knee roll, 9 ankle roll, 10 elbow roll, 11 wrist roll, 12 head roll, 13 lunge, 14 fingers, 15 crouch. The A-pose is first because it can be recognised without calibration. It is meant to calibrate an actor, not test a skin; no durations are given. — [Vicon: perform a good ROM](https://vicon-help.atlassian.net/wiki/spaces/ShogunLive118/pages/544605811)
- [P] A Blender script for Unreal's ML Deformer publishes per-joint limits in degrees for random poses (rest at frame 1, random poses to frame 100): thigh -35 to 90 / -40 to 45 / -90 to 35; spine joints ±25 (first one to 95 forward); clavicle -45 to 15 and -25 to 45; upper arm -60 to 165 and -145 to 60 with twist -5 to 10; forearm -90 to 50; hand ±45 and ±90; neck about ±45 and ±65; head ±55 turn; calf up to 45 only; foot -60 to 20; ball -60 to 20. Axes are those of the Mannequin's bones. It is a hobby script, written partly with ChatGPT. — [Random Pose Generator](https://github.com/Hunanbean/Blender-to-UE-ML-Deformer-Plugin-Random-Pose-Generator)
- [S] Epic's ML Deformer page: about 25,000 training frames in the 5.0 page, about 15,000 in a newer one; for cloth, 5,000 random poses for a humanoid. These are training sizes, not test sizes. — [Epic: using the ML Deformer](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-the-machine-learning-deformer-in-unreal-engine?application_version=5.0); [Epic: how to use the ML Deformer](https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-use-the-machine-learning-deformer-in-unreal-engine); [Epic: ML cloth](https://dev.epicgames.com/documentation/unreal-engine/machine-learning-cloth-simulation-overview?lang=en-US)
- [P] A Claude skill for rigging ships `rom_test_anim.py`: every deform bone, X then Z axis, rest to +80 to -80 to rest, 10 frames a move (80 frames per bone), then inspection by eye. It measures nothing. It advises correctives at "elbow 120° bent". Says it was tested on Blender 5.2 LTS. — [character-rigging-cfx](https://github.com/SaifMHAlrefay/character-rigging-cfx)
- [S] Research benchmarks use random poses: SkinningNet 10 poses with every joint within ±10 degrees; MagicArticulate and Puppeteer 10 random poses; TailorRig 5. — [SkinningNet](https://ar5iv.labs.arxiv.org/html/2203.04746); [Puppeteer](https://arxiv.org/html/2508.10898v1); [MagicArticulate](https://arxiv.org/html/2502.12135); [TailorRig](https://arxiv.org/html/2611.02902v1)
- [P] PIS (NeurIPS 2026) scores with 64 held-out random poses, largest angle 0.5 rad (29 degrees) per joint. UniRig trains with random poses up to 30 degrees for skin and 60 for skeletons. — [PIS paper guide](https://github.com/Fugtemypt123/PIS/blob/main/docs/paper_coverage.md); [UniRig configs](https://github.com/VAST-AI-Research/UniRig/tree/main/configs/transform)
- [S] Reallusion AccuRIG tests with ready clips: "Calibrate (Range of Motion)", Sprint, Crouch and Hand Fist, and a guide says to look at armpits, groin seams and wrists. — [AccuRIG manual: check animation](https://manual.reallusion.com/ActorCore-AccuRIG-1/Content/ENU/1.0/08-Check-Animation/Check-Animation.htm); [Mint guide](https://docs.mint.gg/guides/accurig-actorcore-and-free-3d-character-auto-rigging-to-glb-guide)
- [P] Roblox's Blender "Calisthenics Tool" plays walk, run and generic movements and warns that it "doesn't provide complete verification". For Blender 3.0+, no longer developed. — [Roblox: Calisthenics Tool](https://github.com/Roblox/creator-docs/blob/main/content/en-us/art/modeling/calisthenics-tool.md)
- [S] Requested or advised extreme poses that recur: arms raised, deep squat, seated, high kick, wide step or lunge, torso twist, fist, spread fingers, wrist twist. — [CharacterStudio issue 6](https://github.com/rwrife/CharacterStudio/issues/6); [ourcodeworld](https://ourcodeworld.com/articles/read/4299/ai-character-rigging-readiness-t-pose-edge-flow-auto-rig-motion-test-and-fbx-export)

**Prototype suite run here [T]**: kit body, 6 heads, 2,584 faces, linear skinning (Preserve Volume off). Angles are added to the rest pose. "Crossed" = faces that pass through a face they share no vertex with, minus those already crossed at rest.

| Pose | Joint angles (degrees) | Volume kept | Edge growth p99 / max | Smallest face area | Crossed faces |
|---|---|---|---|---|---|
| T pose | upper arms up 38 | 1.00 | 1.18 / 1.44 | 0.76 | 0 |
| Arms down | upper arms to 8 from vertical | 1.00 | 1.20 / 1.46 | 0.49 | 30 (1.2 %) |
| Arms overhead | clavicle 25 + upper arm 100 | 1.02 | 1.65 / **4.08** | 0.37 | 0 |
| Arms forward | upper arm 80 | 0.99 | 1.33 / 1.64 | 0.38 | 0 |
| Elbow 90 | forearm 90 | 0.99 | 1.24 / 1.36 | 0.37 | 0 |
| Elbow full | forearm 140 | 0.99 | 1.38 / 1.53 | **0.08** | 40 (1.5 %) |
| Wrist twist | hand 90 | 1.00 | 1.05 / 1.11 | 0.69 | 0 |
| Wrist twist hard | hand 150 | 0.99 | 1.09 / 1.19 | 0.26 | 0 |
| Wrist bend | hand 70 | 1.00 | 1.13 / 1.22 | 0.62 | 0 |
| Hip 90 | thigh 90 | 0.97 | 1.37 / 1.88 | 0.26 | 0 |
| Sit | hips 90, knees 90 | 0.92 | 1.52 / 2.03 | 0.31 | 3 (0.1 %) |
| Deep squat | hips 110, knees 130 | 0.89 | 1.61 / 2.32 | 0.14 | 16 (0.6 %) |
| Legs apart | thighs 45 each | 0.99 | 1.24 / 2.11 | 0.64 | 0 |
| Knee 90 | shins 90 | 0.97 | 1.22 / 1.29 | 0.40 | 0 |
| Spine twist | 22 + 23 | 0.98 | 1.06 / 1.41 | 0.86 | 0 |
| Spine forward | 30 + 30 | 1.01 | 1.26 / 1.69 | 0.73 | 0 |
| Spine side | 15 + 15 | 1.00 | 1.15 / 1.36 | 0.70 | 0 |
| Head turn | neck 25 + head 45 | 1.00 | 1.07 / 1.17 | 0.74 | 0 |
| Heel lift | ankle 45, toe 45 | 1.00 | 1.09 / 1.66 | 0.79 | 0 |

- [T] Whole suite cost: 8 to 24 ms a pose on 1,400 to 2,650 faces, so 20 poses run in under half a second. — compare [rig_check.stress](../../skills/blender-character-animation/scripts/rig_check.py)
- [T] The 7.5-head body gave nearly the same numbers (overhead max 4.74). The 3-head chibi was much worse: deep squat 0.75 volume, smallest face 0.04, 43 crossed faces (3.0 %); arms down 138 crossed (9.7 %); arms overhead edge growth 5.28.
- **[T] New fault found by a combined pose.** Clavicle 25 plus upper arm 100 stretches 6 of 5,168 edges beyond 2.5 times, up to 4.1, all in the armpit (about 14 cm out and 12 cm under the shoulder joint). With the clavicle left out the largest is 2.5. `rig_check.stress` bends one bone at a time, with the upper arm to 60 up and 70 forward, so it cannot see this. It also never twists a wrist, never sits, and stops at 100 degrees for the elbow, where this body still looks fine; at 140 one face shrinks to 8 %.

### Inferences
- Proposed fixed suite: the 19 poses above plus, when the bones exist, fist (each finger joint 80 to 90, thumb 40), finger spread (15), shrug (clavicle 25), lunge (front hip 90 and knee 90, back hip -20), high kick (hip 120, knee 0), look up and down (neck and head 25 each). Then 16 seeded random poses with every joint inside 30 degrees as in the papers, to catch bones with odd names.
- Frames, if a clip is wanted for a person or an engine: rest on frame 1, one pose every 10 frames with 5 frames held, rest between groups. For 25 poses this is about 250 frames, 10 seconds at 24 fps. The same clip exported to glTF or FBX is the best round-trip test, because the engine result can be compared with Blender's positions.
- Poses must be written as world axes at rest ("arm up", "knee back") and turned into bone space by `rest⁻¹ · q · rest`, not as bone X/Y/Z. Otherwise the suite depends on bone roll. `rig_check.bends` already does this.
- Say which limits apply per body type. A chibi with short thick arms cannot put its arms down without contact; the pass level for "arms down" should be contact depth, not zero crossing.

### Gaps
- No published studio document with a pose list, angles and frame counts was found. Film and game studios evidently have them, but not in public text reachable here.
- The Vicon page could not be opened, so what each move asks for is known only by its title.
- Clinical joint limits are in the repository's anatomy notes; Unity's default muscle limits are only available by running Unity.

---

## 3. How is skinning quality measured without a person looking, and with which thresholds?

### Takeaway
Papers rate skins by distance to a reference skin, which does not exist for a new character; the useful reference-free measures are edge stretch, face area change, normal change, girth, volume and crossed faces. Published pass levels are nearly absent: one practitioner number (volume at least 0.9 at a 90 degree elbow) and one platform rule (20 % self-crossing faces at rest). **Whole-mesh volume is close to blind to the candy-wrapper fault; a girth measure is needed.**

### Cited Findings

**What papers do**
- [P] PIS code, measures without a reference: *fragility* = variance of edge stretch over the poses + 0.5 × variance of normals; ARAP-like energy = (stretch - 1)² + direction change of edges; *Jacobian anisotropy* = largest over smallest in-plane stretch per face; *area change* = |log(area posed / area rest)| (named "volume_change" in the code but it is area); flip rate = faces whose normal turned past 90 degrees; self-intersection rate, which the authors' comments call "NOT a true self-intersection test" (bounding boxes of 2,000 sampled faces); effective bone count = 1 / Σw². Stretch is clamped to 0 to 5. — [PIS core code](https://github.com/Fugtemypt123/PIS/blob/main/core/ar_gs_fragility.py)
- [P] Typical level of those numbers: over 202 RigNet characters, UniRig skins gave mean fragility 0.0131, ARAP 0.0295, anisotropy 1.082, area change 0.118; after refinement 0.0106, 0.0228, 1.060, 0.114 (random poses up to 29 degrees). — [PIS results](https://github.com/Fugtemypt123/PIS/tree/main/reported_results)
- [S] The paper reports these fell by 35.5 %, 39.3 %, 19.8 % and 43.2 % on 98 models from Objaverse. — [PIS, arXiv 2612.10443](https://arxiv.org/abs/2612.10443)
- [S] With a reference: precision and recall of influences (a weight counts above 0.0001), L1 of weights, and mean distance between vertices posed with predicted and true weights. TailorRig 0.0116 against UniRig 0.0150 on the last. — [ViP-Rig](https://arxiv.org/pdf/2607.27982); [TailorRig](https://arxiv.org/html/2611.02902v1); [Puppeteer](https://arxiv.org/html/2508.10898v1)
- [S] SkinCells names volume loss near joints and candy-wrapper collapse as the known faults of linear blend skinning. — [SkinCells](https://arxiv.org/html/2506.14714v2)

**Published pass levels**
- [P] QtMeshEditor's plan for `skin --evaluate`: volume at least 0.9 at a 90 degree elbow; no bleed onto a limb that is close by but not connected; at most 4 influences; prune weights below 0.01 and normalise; test shapes: capsule arm bent 90, two legs side by side, hand near a thigh, forearm twisted 180. Measured there: elbow volume 0.911; bleed 0.143 for the artist's own weights against 0.028 for its voxel method. A project issue, not a paper. — [QtMeshEditor issue 819](https://github.com/fernandotonon/QtMeshEditor/issues/819)
- [P] Roblox blocks upload when more than 20 % of the faces in a body or head mesh pass through other faces of the same connected piece (rest pose). — [Roblox validation system](https://github.com/Roblox/creator-docs/blob/main/content/en-us/marketplace/validation-system.md)
- [S] Other definitions: share of vertices in self-intersection for posed body models; share of triangles crossing a non-adjacent triangle. — [Self-intersection penalty term, arXiv 1901.08274](https://arxiv.org/pdf/1901.08274); [DC-SQEM, arXiv 2611.07328](https://arxiv.org/pdf/2611.07328)

**Measured here [T]**, tube of 4.5 cm radius and 60 cm length, 1 cm rings, two bones, weights blended over 12 cm. Pairs are linear / Preserve Volume. — [Blender manual: Armature modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/armature.html)

| Twist (degrees) | Volume kept | Girth at the worst ring | Longest edge growth |
|---|---|---|---|
| 45 | 0.985 / 1.00 | 0.92 / 1.00 | 1.09 / 1.09 |
| 90 | 0.949 / 1.00 | 0.71 / 1.00 | 1.27 / 1.36 |
| 120 | 0.923 / 1.00 | 0.50 / 1.00 | 1.39 / 1.62 |
| 150 | 0.903 / 1.00 | 0.26 / 1.00 | 1.47 / 1.96 |
| 170 | 0.897 / 1.00 | 0.09 / 1.00 | 1.49 / 2.23 |

| Bend (degrees) | Volume kept | Longest edge growth | Shortest edge | Crossed faces of 1,442 |
|---|---|---|---|---|
| 60 | 0.987 / 1.00 | 1.44 / 1.60 | 0.33 / 0.41 | 0 / 0 |
| 90 | 0.973 / 1.00 | 1.57 / 1.92 | 0.18 / 0.13 | 18 / 0 |
| 120 | 0.960 / 1.00 | 1.63 / 2.27 | 0.22 / 0.17 | 40 / 46 |
| 150 | 0.950 / 1.00 | 1.62 / 2.67 | 0.24 / 0.23 | 84 / 86 |

- [T] Girth follows cos(θ/2) exactly under linear skinning, whatever the blend width. It is a property of the method, not of the weights: no weight painting repairs it, only more joints or another method.
- [T] On the kit body the wrist and the elbow twist give the same values (0.92, 0.71, 0.50, 0.26 at 45, 90, 120, 150) while the volume of the whole figure stays at 0.994 or more. Edge growth stays under 1.2 too. So none of the present numbers `volume` and `stretch` would report a wrist squeezed to a quarter; the smallest face area does drop (0.26) but the 0.2 limit in `rig_check` lets it pass.
- [T] Even a plain tube with good weights crosses itself at the inner side of a 90 degree bend under linear skinning. Some crossing in a deep fold is normal and must not fail the model.
- [T] A narrow blend is bad in every measure: blended over 5 cm instead of 12, edges grow 2.55 instead of 1.57 at 90 degrees and faces cross from 45 degrees on.
- [T] Neither exporter in Blender 5.3.1 mentions Preserve Volume anywhere in its code, so a rig that looks right with it changes shape without a warning in the file. — [glTF exporter source](https://github.com/KhronosGroup/glTF-Blender-IO)
- [S] Engines: Unreal's normal skinning is linear; dual quaternions exist only through a deformer sample since 5.1 (a user calls it slow). For Unity the posts conflict; none shows built-in support. — [Epic forum](https://forums.unrealengine.com/t/dual-quaternion-support/144831); [Unity discussion](https://discussions.unity.com/t/unity-and-dual-quaternion-skinning/431001)

### Inferences
- How many joints a twist needs, from cos(θ/2n) with the twist split evenly over n joints: 90 degrees over 1 gives 0.71, over 2 gives 0.92, over 3 gives 0.97. For 150 degrees: 0.26, 0.79, 0.91. To keep 90 % girth, no single joint may twist more than 52 degrees. This turns "add twist bones" into a rule: *forearm twist range ÷ 52, rounded up*.
- Proposed measures and levels. "Warn" and "fail" are proposals set from the runs above, not published limits. The rows for flipped faces and loose points were not run here:

| Measure | Definition | Warn | Fail |
|---|---|---|---|
| Girth | mean distance of a ring's points from their centre, posed over rest, in 1 cm slabs across each joint | below 0.9 | below 0.75 |
| Edge growth | posed over rest length, edges longer than a quarter of the median | p99 above 1.8 | max above 3.5, or more than 0.5 % of edges above 2.5 |
| Edge squash | same, smallest | below 0.3 | below 0.1 |
| Face area | posed over rest, slivers left out | below 0.2 | below 0.05 |
| Flipped faces | normal, after removing the rotation of the strongest bone, turned past 90 degrees | any outside a fold | above 1 % |
| Crossed faces | `BVHTree.FromBMesh(bm)`, `tree.overlap(tree)`, drop pairs that share a vertex, subtract the rest pose's | above 1 % | above 5 % in a pose the design must hold |
| Volume, closed mesh | whole mesh, compared per pose | below 0.92 | below 0.85 |
| Torn or loose points | distance moved compared with neighbours | - | growth above 5 at one edge |

- Run with Preserve Volume **off** whenever the target is a file or an engine, and report if it is on in the scene. For a film render in Blender, test with the setting that will be used.
- Report the bone, the pose and the place (centroid of the worst edges), as `rig_check.stress` does for the bone.
- Mean of these values over random poses (PIS style) is useful to compare two weightings of one character. It should not be a pass level, since it depends on how dense the mesh is.

**Core of the crossed-face and girth tests, as run here (5.3.1)**
```python
def crossed(bm):                                   # faces that pass through another part of the same skin
    t = BVHTree.FromBMesh(bm, epsilon=0); own = [{v.index for v in f.verts} for f in bm.faces]
    return {k for i, j in t.overlap(t) if i < j and not own[i] & own[j] for k in (i, j)}
def spread(points):                                # girth of one ring; compare posed with rest
    c = sum(points, Vector()) / len(points); return sum((p - c).length for p in points) / len(points)
# rings: rest vertices within 6 cm of the joint along the limb and 9 cm across, grouped by round(distance_along / 0.01), 6 points or more
```

### Gaps
- The papers' own tables could not be opened (arXiv blocked), so thresholds inside them may exist and be missing here.
- No study was found that ties any of these numbers to what people see as bad. The proposed levels should be checked against pictures of good and bad skins.
- "No paper defines a combined benchmark for stretch, crossing and twist" is the result of a few searches, not proof.

---

## 4. Rigify in Blender 5.0 to 5.4: does it run from a script, what is included, what changed, what breaks on export?

### Takeaway
Yes. All eight meta-rigs generate without a window in 5.3.1, in 0.1 s without a face and about 8 to 10 s with one. The rig can be exported only after its deform bones are copied into one clean tree; a script of about 40 lines did this and gave one root instead of 98. The changes from 5.0 to 5.3 are small; nothing was found for 5.4.

### Cited Findings

**Meta-rigs, all generated headless in one run [T]** — [Rigify meta-rigs source](https://github.com/blender/blender/tree/main/scripts/addons_core/rigify/metarigs)

| Operator `bpy.ops.object.` | Meta bones | Rig bones | Deform | Separate deform roots | Bendy deform bones | Seconds |
|---|---|---|---|---|---|---|
| `armature_basic_human_metarig_add` | 29 | 222 | 35 | 11 | 22 | 0.1 |
| `armature_human_metarig_add` | 159 | 706 | 160 | 98 | 52 | 7.8 |
| `armature_basic_quadruped_metarig_add` | 34 | 283 | 46 | 12 | 35 | 0.2 |
| `armature_cat_metarig_add` | 174 | 760 | 181 | 100 | 34 | 9.6 |
| `armature_wolf_metarig_add` | 190 | 823 | 197 | 99 | 35 | 8.3 |
| `armature_horse_metarig_add` | 70 | 454 | 80 | 29 | 51 | not timed |
| `armature_bird_metarig_add` | 75 | 357 | 79 | 37 | 21 | 0.3 |
| `armature_shark_metarig_add` | 35 | 157 | 32 | 16 | 13 | 0.1 |

- [T] Minimal recipe: `addon_utils.enable('rigify', default_set=True)` (again after `read_factory_settings`), add the meta-rig, `bpy.ops.pose.rigify_generate()` with the meta-rig active, read the result from `meta.data.rigify_target_rig`. The time goes into the face (`faces.super_face`).
- [T] A basic human meta-rig was fitted by script to the joints of the kit body by setting `edit_bones[...].head/.tail` for spine, limbs and heel, then generated without error. `basic_human` has no fingers and no face; the hand is one bone. — [Rigify basic human](https://github.com/blender/blender/blob/main/scripts/addons_core/rigify/metarigs/Basic/basic_human.py)
- [P] Placement rules from the manual that a fitting script must keep: slight bend at elbow and knee; spine centred, a little to the back; shoulder bones not too far forward; heel bone as wide as the foot, touching the ground at the heel; finger X axis as bend axis (recalculate roll to global -Z, thumb +Y); palm bone heads a little apart; face bones that share a point must go on sharing it, or extra controls or errors appear; eye bone as long as the eye's radius. — [Blender manual: Rigify bone positioning](https://docs.blender.org/manual/en/latest/addons/rigify/bone_positioning.html) (read from source)

**Changes by version**
- [S] 5.0: Rigify gained full support for action slots. — [Blender PR 146182](https://projects.blender.org/blender/blender/pulls/146182)
- [S] 5.0 bug: generating failed when the last created collection was a linked one; a fix (PR 153939) is referenced, version not confirmed. — [Blender issue 153766](https://projects.blender.org/blender/blender/issues/153766)
- [S] 5.0: selection and hiding of bones moved to the pose bone (`PoseBone.select`, `.hide`), which breaks older rig scripts; widgets can be drawn at one place and pivot at another. — [Blendwire on 5.0](https://blendwire.github.io/releases/5.0/)
- [S] 5.3: spine and head types show a B-Bone Segments setting (fixed at 8 before; default unchanged), with 32 as the maximum. `anim.rotation_mode_convert` replaces `pose.convert_rotation`. — [Blender PR 161160](https://projects.blender.org/blender/blender/pulls/161160); [PR 161401](https://projects.blender.org/blender/blender/pulls/161401); [5.3 release notes](https://developer.blender.org/docs/release_notes/5.3/animation_rigging/)
- [S] A long-term rewrite plan for Rigify is open as work in progress (found in the December 2026 search), so names and parameters may change after 5.4. — [Blender issue 164635](https://projects.blender.org/blender/blender/issues/164635); [PR 164626](https://projects.blender.org/blender/blender/pulls/164626)

**Export and how others solve it**
- [S] The cause is known since 2018: Rigify builds each limb as its own chain of deform bones; the community fix re-parents them into one tree. — [Blender issue T57536](https://developer.blender.org/T57536)
- [S] A 2026 write-up on Blender 5.2 found two roots and 29 non-deforming bones in the FBX, and advises a single-tree copy of the deform bones, bendy bones off, animation baked. — [Voyager](https://voyager.so/blog/blender-rigging)
- [S] Add-ons: Rigodotify (free; Godot, Unity, Unreal names; comments suggest an older Blender), Game Rig Tools (separate builds per Blender version because of API changes), UE to Rigify (other direction; an unofficial Blender 5 repair exists). No confirmed Blender 5 state for the first. — [Rigodotify](https://felesmachina.itch.io/rigodotify); [Game Rig Tools](https://cgdive.itch.io/game-rig-tools); [UE to Rigify](https://addons.cgdive.com/tools/ue2rigify)
- **[T] The single-tree copy works by script.** Steps: (1) list bones that start with `DEF-`; (2) for each, climb the parents; a parent `ORG-x` or `MCH-x` stands for `DEF-x` if that exists; (3) build a new armature with a `root` bone and the DEF bones with the same rest matrices and these parents; (4) Copy Transforms constraint from each new bone to its twin; (5) `bpy.ops.nla.bake(visual_keying=True, bake_types={'POSE'})`; (6) export only the new armature and the mesh.
  - Basic human: 11 roots become 1 (36 joints in the glTF, 1 joint root). Full human: 98 become 1 (161 joints, 1 joint root). Only `DEF-spine` ends directly under `root`. Baking 11 frames took 0.03 and 0.13 s.
  - The baked copy differs from the rig by up to 2.6 to 4.0 mm in the test (hand moved 25 cm). Rigify's limbs stretch, giving bones an uneven scale of up to 0.027, which a parented tree cannot repeat exactly. — [Rigify source](https://github.com/blender/blender/tree/main/scripts/addons_core/rigify)

```python
DEF = [b.name for b in rig.data.bones if b.name.startswith('DEF-')]
def parent(name):                                  # the deform bone this one hangs from, through ORG- and MCH- bones
    p = rig.data.bones[name].parent
    while p:
        for c in (p.name, 'DEF-' + p.name.split('-', 1)[-1]):
            if c in DEF and c != name: return c
        p = p.parent                               # None: goes under 'root'. Also guard against a loop A -> B -> A
```

### Inferences
- Use `basic_human` for bodies without a face rig: 36 clean joints, a tenth of a second, full FK/IK controls. The face adds about 125 deform bones and 8 s, and for a stylised face shape keys export better.
- 161 joints are above what many mobile targets like. Twist halves (`DEF-upper_arm.L.001` and so on) are worth keeping, since they answer the cos(θ/2) loss in section 3.
- Checks for a delivered Rigify character: meta-rig kept in the file; `rigify_target_rig` set; mesh weighted only to `DEF-` bones; one deform root in the exported file; position error between control rig and baked skeleton below 0.5 % of height; bendy segments set to 1 on the export copy, or the skin tested with them off; elbow and knee bend above 0.5 degree before generating.
- To pass Unity or VRM mapping, the copy also needs a rename table (`DEF-upper_arm.L` to `LeftUpperArm` or `upperarm_l`), and second halves of limbs must stay as extra bones between the mapped ones. VRM allows this explicitly ("It is permissible to have non-humanoid bone nodes between humanoid bones"). — [VRM humanoid](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/humanoid.md)

### Gaps
- Release notes for 5.1, 5.2 and 5.4 could not be opened; searches returned nothing about Rigify for them. Only 5.3.1 was run.
- The bake test had no skinned body. How much the skin changes when bendy bones are dropped was not measured.
- Not tested: import of the flattened rig in Unreal, Unity or Godot.

---

## 5. Hands and faces: which bones and shapes are the minimum, what are the standards, and what can a script make?

### Takeaway
Fingers: three joints per finger, 15 per hand, is the common full set, and grouped fingers (1, 2 or 3 chains) are accepted smaller sets. Faces: ARKit's 52 names are the exchange standard; the smallest published working set is Roblox's 17 poses, and VRM needs only 5 vowels, blink and 5 moods. On a simple stylised face, jaw, lids, brows, smile, frown and lip shapes are displacements that a script can make; rolls, sneer, puff and tongue need sculpting or are better drawn.

### Cited Findings

**Fingers**
- [P] VRM: all finger bones are optional. Each hand can have 15: thumb metacarpal, proximal, distal; the others proximal, intermediate, distal; each needs its parent. — [VRM humanoid](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/humanoid.md)
- [P] VRM's required bones are 15: hips, spine, head, and on both sides upper leg, lower leg, foot, upper arm, lower arm, hand. — [VRM humanoid](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/humanoid.md). [S] Unity also asks for at least fifteen, and a third-party list names the same ones. — [Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/UsingHumanoidChars.html); [avatar docs](https://github.com/AndrewAltimit/avatar/blob/main/docs/reference/humanoid-bones.md)
- [S] Mixamo's four skeletons: 65 bones (all fingers), 49 ("3 chain": thumb, index, the rest together), 41 ("2 chain": thumb, the rest together), 25 (no fingers). 65 and 25 have several sources, 49 and 41 two guides. — [terryl.in](https://terryl.in/en/blog/mixamo-tutorial); [afk.ai](https://afk.ai/guides/maximo-animation-mixamo-guide)
- [S] Unreal's Manny: 89 bones, 16 of them twist bones; fingers `_01` to `_03` plus metacarpals for index to pinky. — [humanoit PR 33](https://github.com/azakhary/humanoit/pull/33); [cosindra: Mixamo and Manny names](https://cosindra.ai/guides/mixamo-bone-names)
- [P] Topology advice: 3 loops per knuckle. — [character-rigging-cfx](https://github.com/SaifMHAlrefay/character-rigging-cfx/blob/main/references/deformation-topology.md)

**Face standards**
- [S] ARKit: coefficients with 0.0 as neutral; `jawOpen` at 1.0 is the open end of the scale. `mouthClose` is defined together with `jawOpen`: it closes the lips while the jaw is open. — [Apple: BlendShapeLocation](https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation); [Apple: mouthClose](https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation/mouthclose)
- [P] The 52 names (case matters):
  - Eyes, each with `Left` and `Right` (14): `eyeBlink`, `eyeLookDown`, `eyeLookIn`, `eyeLookOut`, `eyeLookUp`, `eyeSquint`, `eyeWide`
  - Jaw (4): `jawForward`, `jawLeft`, `jawRight`, `jawOpen`
  - Mouth (23): `mouthClose`, `mouthFunnel`, `mouthPucker`, `mouthLeft`, `mouthRight`, `mouthRollLower`, `mouthRollUpper`, `mouthShrugLower`, `mouthShrugUpper`, and with `Left`/`Right`: `mouthSmile`, `mouthFrown`, `mouthDimple`, `mouthStretch`, `mouthPress`, `mouthLowerDown`, `mouthUpperUp`
  - Brows (5): `browDownLeft`, `browDownRight`, `browInnerUp`, `browOuterUpLeft`, `browOuterUpRight`
  - Cheeks, nose, tongue (6): `cheekPuff`, `cheekSquintLeft`, `cheekSquintRight`, `noseSneerLeft`, `noseSneerRight`, `tongueOut`
  — [arkit52_shapekeys.py](https://github.com/SaifMHAlrefay/character-rigging-cfx/blob/main/scripts/arkit52_shapekeys.py)
- [P] That script "ensures" the 52 by adding keys with the right names; the added keys do not move a point. A check by name alone therefore passes an empty face. — [arkit52_shapekeys.py](https://github.com/SaifMHAlrefay/character-rigging-cfx/blob/main/scripts/arkit52_shapekeys.py)
- [P] The 15 Oculus visemes can be mixed from ARKit shapes with `shape_key_add(from_mix=True)`. TalkingHead's table: `aa` = jawOpen 0.6; `O` = mouthPucker 1.0, jawForward 0.6, jawOpen 0.2; `U` = mouthFunnel 1.0; `E` = mouthPress L/R 0.8, mouthDimple L/R 1.0, jawOpen 0.3; `I` = press 0.6, dimple 0.6, jawOpen 0.2; `PP` = mouthRollLower and Upper 0.8, mouthUpperUp L/R 0.3; `FF`, `DD`, `SS`, `TH`, `CH`, `RR`, `kk`, `nn` similar; `sil` empty. — [TalkingHead: build-visemes-from-arkit.py](https://github.com/met4citizen/TalkingHead/blob/main/blender/build-visemes-from-arkit.py)
- [S] Such tables are not settled: OpenFaceFX replaced that one with its own because it "read as generic on a real face". — [OpenFaceFX](https://openfacefx.com/docs/retargeting/)
- [P] VRM 1.0 expressions, all optional: moods `happy`, `angry`, `sad`, `relaxed`, `surprised`; mouth `aa`, `ih`, `ou`, `ee`, `oh`; `blink`, `blinkLeft`, `blinkRight`; `lookUp`, `lookDown`, `lookLeft`, `lookRight`; `neutral`. "There are no specific specifications for facial deformation." Moods can switch off lip sync, blink and look so that shapes do not add up. — [VRM expressions](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/expressions.md)
- [P] Roblox's required 17 (FACS based, of 50): `LeftEyeClosed`, `RightEyeClosed`, `EyesLookDown`, `JawDrop`, `Pucker`, `LeftLipCornerPuller`, `RightLipCornerPuller`, `ChinRaiser`, `ChinRaiserUpperLip`, `LeftCheekRaiser`, `RightCheekRaiser`, `LeftInnerBrowRaiser`, `RightInnerBrowRaiser`, `LeftLipCornerDown`, `RightLipCornerDown`, `LeftLowerLipDepressor`, `RightLowerLipDepressor`. — [Roblox: dynamic head specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/dynamic-heads/specifications.md)
- **[P] Roblox tests a face automatically**: it sets five actions (left blink, right blink, mouth open, happy, sad) and fails the head if the named landmarks of its cage do not move. For blink it sets `LeftEyeClosed` = 1 with `EyesLookDown` = 1. This is the best published model for a scripted face test. — [Roblox: dynamic head specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/dynamic-heads/specifications.md)
- [P] Shapes that act on the same region collide: `LeftEyeClosed` with `LeftCheekRaiser` pushes the lids through each other, so Roblox lets the maker add combination shapes for 2 or 3 poses. — [Roblox: create basic heads](https://github.com/Roblox/creator-docs/blob/main/content/en-us/art/characters/facial-animation/create-basic-heads.md)

### Inferences
- What a script can make on the kit's simple face (drawn eyes, brows and mouth as separate pieces). This is a judgement from the shapes' definitions, not a test:

| Group | How by script | Fit for stylised |
|---|---|---|
| `jawOpen`, `jawLeft/Right/Forward` | rotate or move the chin region about a jaw hinge with smooth falloff | good |
| `eyeBlink`, `eyeWide`, `eyeSquint` | move lid edge points toward the closed line, or scale the drawn eye in height | good |
| `eyeLook*` | rotate or slide the iris; bones are better than shapes | good, as bones |
| `brow*` | move and tilt the brow strip by thirds | good |
| `mouthSmile/Frown/Stretch/Pucker/Funnel/Left/Right/LowerDown/UpperUp` | move the corners and lip points of the mouth curve, rebuild with the same points | good if the mouth is a curve or strip |
| `mouthClose` | the lip part of `jawOpen`, reversed: `jawOpen + mouthClose` must equal closed lips | good, can be computed exactly |
| `mouthRoll*`, `mouthShrug*`, `mouthPress*`, `mouthDimple*` | small changes that hardly show on a flat drawn mouth | weak; an alias of near shapes is honest if reported |
| `cheekPuff`, `cheekSquint*`, `noseSneer*` | push along the normal with falloff | weak to fair |
| `tongueOut` | needs a tongue mesh | skip unless it exists |

- Tiers to offer: **Basic 8** (blink L/R, jawOpen, smile, frown, pucker, brow up, brow down); **VRM set**; **Roblox 17**; **ARKit 52**. Report how many of the 52 really move points.
- Automatic face checks: (1) names exact and complete for the tier; (2) each key moves at least 0.5 % of the head's height at its largest point, otherwise it is empty; (3) the moved points lie in the right region (blink: only within 1.5 eye heights of the eye); (4) left and right keys mirror each other within 2 %; (5) at `eyeBlink` = 1 the lids meet: the open gap is below 5 % of the rest gap and no lid point goes behind the eyeball; (6) `jawOpen` = 1 with `mouthClose` = 1 gives closed lips; (7) no crossed faces at 1.0, and for the pairs blink + cheekSquint, smile + jawOpen, pucker + jawOpen; (8) all keys back to 0 gives the basis exactly.
- Minimum hand for a stylised figure that must hold or point: thumb with 2 joints plus one mitten chain with 2 (4 bones a hand). For VRM and Mixamo exchange use 3 per finger.

### Gaps
- No FACS action unit table for the 52 shapes with an official source was found. ARKit does not publish one in what was reachable.
- No source states a minimum number of shapes for stylised characters; Roblox's 17 is the nearest.
- Apple's list was not opened; the 52 names come from a third-party script and match the count, and agree with the Unity enumeration names where seen.
- Whether the kit's head topology can carry these shapes was not tested.

---

## 6. Corrective shapes: when, how driven, and do they survive glTF and FBX?

### Takeaway
Correctives fix what linear skinning cannot: elbow, knee, shoulder raised, hip bent. In Blender a driver reads the joint angle. **The shape survives both formats and its values are baked into each exported clip, but the driver never does**: an engine that plays its own clips, blends or uses IK gets no correction unless the relation is rebuilt there. In glTF the bake is lost without a warning if the mesh is not a direct child of the armature.

### Cited Findings
- [P] The glTF manual: "In order to sample shape key animations controlled by drivers using bone transformations, they must be on a mesh object that is a direct child of the bones' armature." — [Blender manual: glTF 2.0](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html) (read from source)
- [T] Tube with a shape `fix_elbow_90`, driven by the forearm's local X rotation (0 to 90 degrees gives 0 to 1), clip of 21 frames. — [glTF exporter](https://github.com/KhronosGroup/glTF-Blender-IO)

| Export from Blender 5.3.1 | Shape in the file | Its values in the clip |
|---|---|---|
| glTF, defaults, mesh parented to the armature | yes, with name | yes, 21 values, peak 1.0 |
| glTF, defaults, **mesh not parented** (modifier only) | yes | **no, silently missing** |
| glTF, sampling off | yes | no |
| glTF, Apply Modifiers on (only an Armature modifier) | yes | yes |
| glTF, NLA Tracks mode without any track | yes | no clip at all |
| FBX, defaults, parented or not | yes | yes: read back 0, 0.5, 1.0 at frames 1, 6, 11 |

- [S] The old report that driven shape keys export as zero is from the first years of the exporter and no longer holds in 5.3.1 for a parented mesh. — [glTF-Blender-IO issue 377](https://github.com/KhronosGroup/glTF-Blender-IO/issues/377)
- [P] glTF: morph names are not part of the standard but written to `extras.targetNames` by common tools; "The number of morph targets is not limited. Client implementations SHOULD support at least eight morphed attributes", which means eight shapes with positions only, or four with normals too. — [glTF 2.0 specification, morph targets](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc)
- [S] In Unreal, the Pose Driver node drives corrective shapes or bones from a bone's orientation, with radial basis functions between target poses held in a Pose Asset. Epic's example uses clavicle, upper and lower arm for the shoulder. MetaHuman bodies use such solvers (`upperarm_l_UERBFSolver`) to move corrective *joints*. — [Epic: Pose Driver](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-driver?application_version=4.27); [Epic: MetaHuman body rig editing](https://dev.epicgames.com/documentation/metahuman/metahuman-stylized-character-body-rig-editing)
- [S] For Unity, an add-on for Blender writes a C# script that repeats the driver at run time; nothing built in was found. — [Corrective Shape Key Accelerator](https://railgun2mph.itch.io/corrective-shape-key-accelerator)
- [P] Practice: sculpt in the bad pose ("e.g. elbow 120° bent"), drive 0 at rest to 1 at the bend; typical places elbows, knees, raised shoulders, bent hips, wrists. The same source says 5.1 added "Apply to Basis" for shape keys. — [character-rigging-cfx](https://github.com/SaifMHAlrefay/character-rigging-cfx/blob/main/references/weights-correctives.md)
- [S] The other fix is helper bones (half rotation plus scale), shown for Blender and Rigify in December 2026. They are plain joints, so they survive export once baked. — [BlenderNation, 5 December 2026](https://www.blendernation.com/2026/12/05/fixing-ugly-deformations-with-corrective-bones-in-blender-and-rigify/)

Driver used in the test (works headless; swing-twist reading avoids the jump of Euler angles):
```python
d = key.driver_add('value').driver; d.type = 'SCRIPTED'
v = d.variables.new(); v.name = 'a'; v.type = 'TRANSFORMS'; t = v.targets[0]
t.id, t.bone_target = rig, 'fore'; t.transform_type, t.transform_space, t.rotation_mode = 'ROT_X', 'LOCAL_SPACE', 'SWING_TWIST_Y'
d.expression = 'max(0,min(1,a/1.5708))'
```

### Inferences
- Order of repair: blend width and loops, then twist or helper bones, then correctives. Correctives last, since each is tied to one mesh and one pose, and any later change of points breaks it.
- Do not use a corrective against twist loss: the girth loss is large and grows with the angle; extra joints solve it (section 3).
- Checks: (1) a driven key has a mesh parented to the armature, or glTF loses it; (2) sampling is on; (3) value 0 in the rest pose, and at least 0.99 in the pose it is meant for; (4) the pose's measure (face area, girth or crossed faces) is **better with the key than without**, otherwise the key does nothing or harm; (5) half way (value about 0.5) no measure is worse than at both ends; (6) the exported file has the shape name and a weight track in every clip that bends the joint; (7) the note to the user: "in the engine, the correction plays only in these clips; for IK or blended motion rebuild it as Pose Driver, script or helper bone".
- For a target such as three.js or a web viewer, count shapes active at once: above 8 (or 4 with normals) is not promised by the standard.

### Gaps
- Not checked in a real engine: that Unreal or Unity plays the baked weight track of the FBX. Only Blender's own importer read it back.
- No published list of angles at which correctives switch on was found, apart from the single "120" example.
- Unity: no proof that no built-in pose-driven correction exists; only that searches did not show one.

---

## 7. What "rig ready" and "production rigged" should mean as lists of checks

### Takeaway
No standard defines either term. The nearest published definitions are platform upload rules. From sections 1 to 6, two lists that a script can decide are proposed here; every line is measurable.

### Cited Findings
- [P] Roblox is the clearest public example of an automatic gate: pose, watertightness, facing, distinct neck, triangle limits, at most 4 influences, none on the root, 17 face poses, five face actions that must move landmarks, at most 20 % crossed faces. — [Avatar Setup requirements](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar-setup/auto-setup-requirements.md); [body specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/character-bodies/specifications.md); [validation system](https://github.com/Roblox/creator-docs/blob/main/content/en-us/marketplace/validation-system.md)
- [P] VRM is the clearest example of an exact rest pose. — [VRM T-pose](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/tpose.md)

### Inferences
**Rig ready (a mesh without a rig):**
1. Upright, faces -Y, soles at 0, real height, scale applied, positive and uniform.
2. Rest pose fits the named target (table in section 1); arms 0 to 60 degrees below horizontal; limbs do not touch.
3. One closed skin; eyes, teeth and hair apart; no crossed faces at rest.
4. At least 3 rings of edges at elbow, knee, wrist, ankle, and each finger joint; no points with more than 5 edges on a fold.
5. Symmetric within 0.5 % where the design is symmetric.

**Production rigged:**
1. Skeleton: one deform root, 15 required humanoid bones that map by name, no scaled bones, elbow and knee pre-bent.
2. Weights: sum 1, at most 4 influences (or the target's number), none on root or control bones, none below 0.01, no bleed to a neighbouring limb.
3. Pose suite (section 2) passes the measures of section 3 with Preserve Volume off.
4. Twist: no joint has to turn more than 52 degrees at the range the motion needs.
5. Controls apart from deform bones; control rig kept in the .blend; clean copy exported.
6. Face, if asked for: tier named, all keys really move points, blink closes, pairs do not collide.
7. Correctives, if any: parented mesh, improve their pose, tracks present in the file.
8. Round trip: the exported pose-suite clip read back into Blender, joint heads within 0.5 % of height of the original in every pose.

What the repository has today: `rig_check.check` covers most of the skeleton and weight lines, `rig_check.stress` part of the pose line. **Missing**: combined poses, twist girth, crossed faces while posed, elbow at 140, the clavicle with the arm, face keys, driven keys on an unparented mesh, a rest pose check against a target, and the flattened Rigify copy.

### Gaps
- All levels marked as proposals need a trial on characters that artists judged good and bad before they are used to refuse a model.
