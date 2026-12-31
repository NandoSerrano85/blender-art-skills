# Close six gaps, not the whole audit

*State of the code: commit `5df01f6`, 30 December 2026. Several scripts (`quads.py`, `uv_bake.py`, `mesh_check.py`, `rig_check.py` and others) were being changed in the working tree while this was written; those changes are not judged here, and some rows below may already be out of date.*

Six gaps separate the repository from a production-standard asset: clean quads for any shape, a high-to-low bake that proves itself, sculpted detail, pose tests that twist and combine joints, a rig with fingers and a face, and print checks that see crossings. The attached audit names most of them correctly. It is wrong about the order, and it asks for a good deal that already exists. **Of its 25 claims checked below, 8 hold, 10 hold in part, 4 are already covered, and 3 should be rejected.** It also missed faults that a run brings out: at this commit `intake.clean` fills the cavity of a hollow print, `printable` passes a wedge that thins to 0.2 mm, and `rig_check.stress` does not see a twisted wrist shrink to a quarter of its girth. The audit wants a coordinator first and a Tripo connection second. Repair the wrong checks first, then finish quads and bake, then geometry checks, then pose tests, then fingers and face. Leave Tripo optional and last. One limit must be stated plainly: this work can match Tripo's *delivery form* (parts, quads, maps, pose), but nothing found here shows that scripts can match its *likeness to a photo*.

**How to read the evidence.** Every claim carries one of these marks.

| Mark | Meaning |
|---|---|
| **[M]** | Measured here in Blender 5.3.1, on a clean copy of the commit, for this report |
| **[M-notes]** | Measured by this project's researchers in the same Blender, on synthetic shapes or the kit body; not repeated by me unless said |
| **[opened]** | The source file itself was read (code, specification, vendor package) |
| **[extract]** | Only a search tool's extract of the page was seen; check before quoting |
| **[judgement]** | Our own starting value, no source; to be tuned |

Nothing was measured on Blender 5.0 to 5.2 for this report. No slicer, game engine or 3D generator was run.

## Tripo 3.0 does not deliver those four things in one file either

The owner's yardstick is right as a goal but does not describe one product output. Tripo's own command-line package, dated 10 December 2026, lists **H3.0 as "Legacy"**, behind H3.1 (current) and H3.5 (preview) ([tripo-cli 0.11.6](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened]. The same file shows that each named quality is an option with a price or a condition:

| What the owner names | What Tripo's own files say | What to aim for |
|---|---|---|
| Clean part segmentation | `generate_parts` works only with texture and PBR switched off, and parts come back as triangles; otherwise segmentation is a separate paid step ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened] | One named object per part. Scripts can do this better, because they know the parts |
| Clean quad topology | Quads exist only in FBX: "quads cannot live in GLB". Smart low-poly gives 500 to 10,000 quads on H3.0 and H3.1; P2 gives up to 25,000 ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened] | **5,000 to 25,000 quads**, judged in the .blend or FBX, never in the GLB |
| Full 2K/4K PBR with clean albedo | Maps are colour, metallic, roughness and normal ([Tripo H-series page](https://developers.tripo3d.ai/en/docs/generation-image-to-model/standard)) [extract]. `delight` cleans the *input picture* before texturing, and is **off by default with the 3.0 texture model** ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened] | The same four plus AO, with a check on the *output* colour map |
| A or T pose | A `t_pose` template exists only for the picture step; the 3D call has no pose setting ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened] | A measured rest pose, checked against a named target |

Outside tests show that generated output needs checking as well. In one test of 80 files from 8 models, 6 of 11 Tripo files were closed, 11 of 11 from Hunyuan3D 3 and 0 of 33 from Meshy, and every file had lost its real size ([Voyager](https://voyager.so/blog/ai-stl-generator)) [extract; the tester sells software]. Tripo itself says no mesh is guaranteed watertight, rig-ready or engine-clean until the downloaded file is checked ([Tripo blog](https://www.tripo3d.ai/blog/image-to-3d-usable-mesh-not-just-preview)) [extract]. A trade magazine notes that Tripo has published no figures for edge flow, poles or the share of assets needing manual repair ([Digital Production](https://digitalproduction.com/2026/09/29/tripo-p2-0-put-quad-mesh-generation-to-the-test/)) [extract]. So "Tripo quality" cannot be copied as a number. It has to be turned into limits of our own.

## Six gaps remain once the code is read and run

**Quads for any shape.** `figure.retopo` lays good loops, but only on the kit's own body. Given Blender's monkey head it stops with an `AttributeError` [M]. Blender's built-in remesher, QuadriFlow, is the obvious helper and has silent traps. Asked from a script for a tenth of 5,120 faces by ratio, or for a given edge length, it ignored both and returned the same 4,170 faces; only `target_faces` worked. On a 1 mm ball it cancelled with a misleading message about manifold geometry [M]. The source explains both: the script route reads only the face count, and edges of 0.0001 units or less count as broken ([object_remesh.cc](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)) [opened]. It also places no joint loops, so bodies that bend must keep using `figure.retopo`.

**A bake that proves itself.** `bake_set(low, high)` exists and writes colour, normal (16-bit), roughness, AO and metallic. It takes **one** high object, uses 16 AO samples, and never tests for rays that hit nothing ([uv_bake.py](../skills/blender-textures/scripts/uv_bake.py), read at the commit). Baked from a model whose whole top face was missing, it finished without a word [M]. Blender's code writes such misses as a clean flat normal ([bake.cc](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/render/intern/bake.cc)) [opened], so the picture looks fine. The missing `use_cage` matters less than the notes suggest: on a bevelled cube, 12.3 % of the pixels carried the bevel without a cage and 12.7 % with one [M, one shape].

**Sculpted detail.** Scripts here can fold a cloth ring and roughen a surface with noise, but none makes muscles, wrinkles or carved detail. The repository's own guide says hand sculpting is for a person and that an agent can do the first two stages ([heads.md](../skills/blender-character-modeling/references/heads.md)). This is the largest visual gap, and the one where research offers least. The practical route is displacement on Multires levels plus procedural bump, baked down. It will give convincing *surface*, not a likeness.

**Pose tests that twist and combine.** `rig_check.stress` bends one bone at a time, stops elbows at 100 degrees and never twists a limb. Three routes of binding the kit's light body show what that hides [M]:

| Pose, outside the present test | Bound as the docs advise (`carry_weights`) | Lightest skin, bound directly | Subdivided skin, bound directly (docs warn against it) |
|---|---|---|---|
| Worst edge growth reported by `stress` | 2.32 | 2.05 | 2.53 |
| Collarbone up 25 and arm up 100: edge growth | 2.31 | 2.00 | **3.94** |
| Elbow at 140: smallest face keeps | **7 %** | 14 % | 8 % |
| Wrist turned 150: girth kept | **27 %** | 26 % | 26 % |
| Same wrist: whole-body volume kept | 99.5 % | 99.5 % | 99.7 % |

The research notes report the shoulder tear as a new fault of the kit. It is one only on the route the documents already warn about; bound as advised, the shoulder holds. The wrist fails on every route, and neither volume nor edge growth shows it. The pitfalls file already names the twist fault, but marks it "eye": no script looks for it.

**Fingers, face and an animator's controls.** The kit's hand is a mitten and its drawn face cannot change expression without being rebuilt. This rules out finger animation and lip sync, and falls short of the 17 face poses that Roblox requires of a head ([specification](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/dynamic-heads/specifications.md)) [opened], however good the skin.

**Print checks that see crossings.** `printable` gives two cubes that overlap and two cubes that stand 3 cm apart the *same* message: "overlapping shells confuse slicers" [M]. It has no crossing test. Its thickness test sends one ray from each face centre, so the thinning wedge came back with no findings at all [M].

One more fault costs little to fix and does real harm. A hollow ball with a correct inner wall has 76.9 cm³ of material. After `intake.clean` it had 141.7, because the inner wall was turned outward as "inside out" [M]. A slicer that fills by winding would then print it solid. `clean` does list "1 closed pieces were inside out", but the user cannot know that the change was wrong.

## The audit's diagnosis is mostly right; its remedies often are not

The audit says it did not run the test suite, and this shows. On a clean copy of the commit, **330 cases passed, none failed and 4 were skipped** because this machine has no Godot, in 15 minutes on Blender 5.3.1 [M]. Those tests hold faults that the audit lists as future work. In the table, a verdict covers both the gap and the remedy.

| # | Audit claim | What the code or research shows | Verdict | What to do |
|---|---|---|---|---|
| 1 | Retopology fits only the kit's own body | True; it fails on any foreign mesh [M] | **Holds** | Build now |
| 2 | No general high-poly organic modelling | True. The art director's loop already orders primary, secondary and tertiary forms ([SKILL.md](../skills/blender-art-director/SKILL.md)) | **Holds** | Displacement and Multires helper (issue 23), not brush scripts |
| 3 | Add dynamic topology, masks and face sets | Built for hand brushes. QuadriFlow refuses a mesh with dyntopo on or a Multires modifier ([source](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)) [opened] | **Reject** | Leave to a person |
| 4 | High-to-low baking must be added | `bake_set(low, high)` exists, but takes one high object and checks nothing afterwards [M] | **In part** | Parts, misses, wrong hits, triangulation |
| 5 | Add padding, texel density, UV overlap and stretch checks | All present: `uv_bake.report`, `pbr.texel_density`, margin of 1/64 of the size | **Covered** | Only move the limits into profiles |
| 6 | Standard map set with colour-space checks | Colour, normal, roughness, metallic, AO, packed ORM and base-colour range are present. Height and a baked-light check are not | **In part** | Add the light check; height only on request |
| 7 | Rigging lacks a full control rig | True: IK only, no fingers, no face | **Holds** | See 8 and 9 |
| 8 | Use Rigify instead of rebuilding | Sound: all eight templates generate without a window [M-notes]. The audit omits the cost: the human rig has **98 separate deform roots** and must be flattened before export | **In part** | Optional, with a flattening script |
| 9 | Hand and face rigs, corrective shapes | Missing. Drivers do not leave Blender; only baked values do [M-notes] | **Holds** | Fingers, then face (issue 46), correctives last |
| 10 | Tests cover only rig parts, not poses | `stress` measures volume, edges and faces per joint, on ten builds. It lacks twist, deep elbows and combined poses [M] | **In part** | Pose suite |
| 11 | No self-intersection check | True [M] | **Holds** | Build |
| 12 | Wall thickness is a heuristic | True, and weaker than the audit says: the wedge passes [M] | **Holds** | Ray plus sphere, with location |
| 13 | Tell assemblies from single solids | True: overlap and separation get one message [M] | **Holds** | Declare parts in the brief |
| 14 | Slicer round trip | Missing. The audit does not know that PrusaSlicer 2.9 returns exit code 0 after several failures ([ProcessActions.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/CLI/ProcessActions.cpp)) [opened] | **Holds** | Optional adapter; read the text, not only the code |
| 15 | Neutral inspection renders, turntable, fixed views | `review.sheet` shows picture, greys, silhouette, clay, thumbnails and turns; `review.views` repeats five cameras | **In part** | Add a wireframe panel; material spheres are a nice extra |
| 16 | Compare with reference images | Missing. But a chair with a leg gone scored 0.93 overlap, and a correct chair turned 5 degrees 0.85 [M-notes] | **In part** | A located warning, never a gate |
| 17 | Machine-readable reports with severity | Done: one finding format, JSON, exit code 1, a stamp on each sheet ([finding.py](../skills/blender-modeling/scripts/finding.py)) | **Covered** | Join them into one report per asset |
| 18 | Never average scores | Agreed. The best agent on BlenderWorld averaged 79.9, yet met every criterion in only 42.2 % of tasks ([paper](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf)) [opened] | **Covered** | Keep the "must fix" rule |
| 19 | Khronos validation, engine import, skeleton re-import | CI already runs the validator, three.js and Godot 4.6 on exported files, and `gltf_report` reads the file back. A *user's* own file gets only the read-back; positions are not compared | **In part** | Pose clip out and back, compare joints |
| 20 | Pin Blender versions and run the suite there | CI runs 5.0, 5.1, 5.2 and 5.3 ([tests.yml](../.github/workflows/tests.yml)) | **Covered** | Nothing |
| 21 | A benchmark library | Eleven eval tasks with kits exist; the paid agent runs have never been made (README) | **In part** | Run them before writing new ones |
| 22 | Asset specification and profiles | Missing as data; today the brief is three written lines | **In part** | A small brief file and `limits.json` |
| 23 | A new coordinator skill, `src/`, `integrations/` | The art director is already the entry point, and each skill folder is made to work alone. A second one competes for the same requests | **Reject** | Extend the art director |
| 24 | Tripo model table "verified" | IDs and limits are right. Missing: H3.5 is a preview, quads mean FBX, and Tripo's own tools do not know retopology v4.0 yet ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened] | **In part** | Correct before use |
| 25 | Build a Tripo adapter as step two | Tripo ships a CLI with a local MCP server, and its terms conflict (below) | **Reject** as step two | Optional; use theirs, own the intake |

Three of these deserve an argument. **The coordinator (23)** would be a router to stations that do not exist yet; a profile that demands a pose suite is useful only once there is one. The data behind it is worth having, which is why it survives as row 22. **The Tripo adapter (25)** may well give the quickest jump in first-look quality, as the audit says, and nobody here has tested that. But it needs a paid account and a network, and the skills promise to work without either. Tripo's own pages also give three different answers on who owns free-plan output: Tripo with no commercial use ([pricing](https://www.tripo3d.ai/product-doc/studio/getting-started/pricing-credits)), CC0 ([Legal Center](https://studio.tripo3d.ai/sitehost-legal/legal-center/)) and CC BY 4.0 ([blog](https://www.tripo3d.ai/blog/commercial-use-ai-3d-models)) [all extracts]. Either way, imported models need every check in the next section first, so building those loses nothing. **The reference comparison (16)** sounds like the obvious gate, yet the small measurement above shows it can rank a broken model over a sound one.

## Build in this order, against these limits

| Step | What | Size | Why here |
|---|---|---|---|
| 0 | Repair wrong answers: nested shells in `intake.clean`, the shells message in `printable`, and the `stress` note that recommends Preserve Volume, which neither exporter carries [M-notes] | S | The tools give wrong advice today |
| 1 | Named parts, quads for any mesh, proven bake, light check on colour | L | Three of the owner's four points; work has begun |
| 2 | Crossings, shell nesting, thickness by ray and sphere, `limits.json` | M | Serves print, game and imported models alike |
| 3 | Rest-pose check, pose suite, twist girth | M | Turns "rig-ready" into a test |
| 4 | Fingers and twist bones; then the Rigify route with a flattened export copy | L | Hands that hold and point; twist bones cure the girth loss in an engine |
| 5 | Face shapes, smallest set first (issue 46) | M | Needs step 3's crossing test |
| 6 | Displacement and Multires detail helper (issues 22, 23) | L | Pays off only once the bake is proven |
| 7 | Brief file with the user's own words, one report per asset | S | Now there is something to route to |
| 8 | Optional adapters: slicer, validator, then Tripo intake | M | None may be required |

Step 6 is late although detail is the largest visual gap, because detail that cannot be baked and checked is lost at delivery. An owner who mostly wants still renders should move it up to step 2.

The limits below are what "done" means. Most are judgement, and saying so matters: **no source gives a pass mark for baked light, girth or silhouette.** Each needs a trial on models that an artist has called good and bad.

These were the limits proposed before anything was built. Some of the ones that shipped differ, because a trial on real models moved them: quads 95 % (85 % when the quads cover 97 % of the skin, since rounded corners end in tiny triangles); missed rays 0.5 % for a warning and 10 % for a refusal (the worst of 58 sound parts misses 0.18 %); light in the colour over 35 % **and** over 1.25 times from side to side, as a warning only, because paint that fades from top to bottom looks the same to the measure. The limits in force, each with its basis, are in `tests/README.md`.

| Gate | Limit | Basis |
|---|---|---|
| Parts | Objects match the parts list; no loose piece under 0.1 % of the area | [judgement] |
| Closed parts | 0 open edges, 0 edges with three or more faces, after welding split points | The 3MF print format demands two triangles per edge ([specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md)) [opened] |
| Quads | 97 % or more, 5,000 to 25,000 for a hero without hair | One pipeline's gate ([QuadLoom](https://arxiv.org/html/2612.09587)) [extract]; ceiling from Tripo P2 [opened] |
| Low against high | 99 % of points within 0.5 % of the height, both ways | [judgement] |
| Bake | Missed rays under 0.1 % of island pixels; the same for hits on a wrong part; margin at least 1/128 of the size | [judgement]; margin from [Polycount](http://wiki.polycount.com/wiki/Edge_padding) [extract] |
| UVs | Overlap 0 except declared mirrors; stretch under 2 (as today) | [Khronos](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md) advises against overlap [opened]; stretch is a house rule |
| Clean colour | Fit brightness against surface direction and AO: warn when they explain over 15 %, fail over 35 %. AO never multiplied into colour | [judgement], after a published [fit-and-divide method](https://raw.githubusercontent.com/zerojunz/SlashEngine/main/examples/model-delighting/README.md) [opened]; glTF gives AO [indirect light only](https://raw.githubusercontent.com/KhronosGroup/glTF/main/specification/2.0/Specification.adoc) [opened] |
| Rest pose | Arms 0 to 60 degrees below level; elbow and knee bent at least 0.5 degree; no crossed faces | Bend from Rigify tests [M-notes]; exact T-pose rules from [VRM](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/tpose.md) [opened] |
| Pose suite | About 20 named poses. Edge growth: warn over 2.5, fail over 3.5. Crossed faces: warn over 1 %, fail over 5 % | [judgement]; Roblox refuses over 20 % at rest ([validation](https://github.com/Roblox/creator-docs/blob/main/content/en-us/marketplace/validation-system.md)) [opened] |
| Twist | Girth: warn under 0.9, fail under 0.75; no joint turns over 52 degrees | Girth follows cos(angle / 2) [M-notes, two points repeated here]; the lines are judgement |
| Weights | At most 4 bones a point, sum 1 (as today) | Our own house rule from glTF; [Roblox](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/character-bodies/specifications.md) sets the same [opened] |
| Filament wall | Fail under 0.8 mm, warn under 1.2 mm, at a 0.4 mm nozzle | [Hubs](https://www.hubs.com/3d-printing/fdm/), [Formlabs](https://formlabs.com/blog/minimum-wall-thickness-3d-printing/) [extracts] |
| Delivered size | Within 0.1 mm of the brief for print, measured on the re-imported file | [judgement] |

Four design rules carry more weight than any single number. Test skins with Preserve Volume **off** for any engine target. Accept a closed inner shell that faces inward as a cavity, by nesting depth, before calling it inside out. Keep the user's own words beside each measured requirement: in BlenderWorld, one agent's own check passed a 150 mm leg that was 102 mm of wood and 48 mm of caster ([paper, appendix E.8](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf)) [opened]. And report "not checked" as its own state, so that a missing slicer never reads as a pass.

If a Tripo route is added later, three things must be automatic at intake: the forward axis (it arrives as +X), the scale (`auto_size` is off by default) and compressed files ([tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)) [opened]. Hunyuan3D 2.1 is no substitute default, because its licence excludes the EU, the UK and South Korea, and use of its output there ([LICENSE](https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2.1/main/LICENSE)) [opened].

## Conclusion

The gap is narrower than the audit suggests, and in a different place. The repository does not lack structure; its habit of building a broken thing and demanding that a check names it is worth more than a coordinator. What it lacks is reach. The good tools work on shapes it made itself, and the checks look at one joint, one face centre or one object at a time. Most faults found for this report came from combining two things that each pass alone: two shells, a joint and a twist, a wall and its slope. New fault tests should be written as *pairs*.

What would change this plan is a cheap experiment nobody has run: the eleven existing eval tasks, done once by an agent, and one Tripo model taken through the finished steps 1 to 3 beside a scripted one. If the generated model still looks better after the same clean-up, the audit's second priority was right after all, and the checks needed to use it safely will already be there.

---

**What was run for this report.** On a copy of `5df01f6` with `bpy` 5.3.1: six small solids through `printable`, `check` and a crossing test; two hollow balls through `intake.clean`; a wedge from 0.2 to 10 mm; the default six-head body through `retopo`, three ways of binding, `stress` and five extra poses; three bakes; five QuadriFlow calls. Research notes: [generators](../research_notes/Production%20gaps%20in%20Blender%20skills/ai_generators.md), [retopology and baking](../research_notes/Production%20gaps%20in%20Blender%20skills/retopology_and_baking.md), [rigging](../research_notes/Production%20gaps%20in%20Blender%20skills/rigging_and_pose_tests.md), [print and delivery](../research_notes/Production%20gaps%20in%20Blender%20skills/print_delivery_and_asset_checks.md).
