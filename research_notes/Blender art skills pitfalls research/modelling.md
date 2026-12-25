# 3D modelling in Blender: beginner pitfalls, expert corrections and script-checkable rules (as of December 2026; Blender 4.2 LTS, 4.5 LTS, 5.x)

**How to read these notes (method and confidence).**
- Page fetching was blocked in this session: `developer.blender.org`, `projects.blender.org`, `docs.blender.org`, `graphics.pixar.com` and `wiki.polycount.com` are outside the session's allowed network domains. Every web claim below therefore rests on **search-result extracts**, not on a full read of the page. Where an extract did not say which of several links a quote came from, the claim is marked *(mapping not verified)*.
- To compensate, API and behaviour claims were **tested directly on Blender 5.3.1** (the `bpy` module installed in this environment, Python 3.13). Those are marked **[local test]** and the scripts are saved in `modelling_evidence/` beside this file (`api_probe.py`, `exp.py`, `defects.py`, `proto.py`, `proto2.py`). Nothing was tested on 4.2 or 4.5: version boundaries for those releases come from release notes only.
- The Polycount wiki, topologyguides.com, and the video teachers named in the brief (Blender Guru, Grant Abbitt, Josh Gambrell, Ponte Ryuurui, Dikko, Danny Mac, Royal Skies) could not be read. Their absence is recorded under Gaps, not filled from memory.
- `skills/blender-modeling/scripts/mesh_check.py` was being edited by another session while this research ran. Findings are given for both the committed version (git `e4f0e5a`) and the working tree as it stood at 04:30 UTC on 2026-12-25.

---

## 1. What are the most common beginner modelling mistakes and their visible symptoms?

### Takeaway
Most beginner faults fall into four families: transforms left unapplied, a surface that is not a clean closed skin (flipped, doubled, interior, loose or non-manifold geometry), topology that is wrong for what the surface must do (n-gons, triangles and high-valence poles where it bends or is subdivided), and shading that was never set up (no sharp edges, no bevel, no weighted normals). Nearly every one of them has a named check in Blender's own tools, so they can be tested by script.

### Cited Findings

**Unapplied scale and rotation**
- BlenderKit's upload guide calls forgetting to apply scale (and often rotation) one of the biggest beginner mistakes, and explains that a 1 mm bevel radius is multiplied by the object's scale values; it tells readers to try a Bevel modifier on a cube stretched along one axis — [BlenderKit](https://www.blenderkit.com/docs/tutorials/most-common-upload-problems/why-applying-scale-matters)
- Measured: a cube with object scale (1, 4, 1) and a Bevel modifier of width 0.05 gives a bevel 0.05 m wide across X and 0.20 m along Y in world space — [local test](modelling_evidence/exp.py), section A
- A Blender developer thread lists Bevel, Remesh, Skin, Solidify, Wireframe and Edge Split as modifiers affected by object scale — [devtalk.blender.org](https://devtalk.blender.org/t/mesh-tools-and-non-uniformly-scaled-objects/2580)
- The Blender manual says applying transforms can change how modifiers, constraints and parenting behave, because they depend on the object's transform values; "Scale to Deltas" is the alternative that leaves mesh data alone — [Blender manual, Apply](https://docs.blender.org/manual/en/5.1/scene_layout/object/editing/apply.html)
- Physics: rigid bodies have applied scale twice (object, then simulation), with Apply Rotation & Scale as the workaround; the first frame's collision shape was computed as if scale were 1 — [Blender issue 81814](https://projects.blender.org/blender/blender/issues/81814), [Blender issue 109108](https://projects.blender.org/blender/blender/issues/109108)
- Hair dynamics misbehaved under non-uniform scale and applying scale fixed it — [Blender T69265](https://developer.blender.org/T69265)
- Armature and export: an Unreal user with an oversized physics asset was told to apply scale on both mesh and armature before export — [Unreal forum](https://forums.unrealengine.com/t/physics-asset-blender-scale-issue/2737647)
- Blender has an open design task titled "Prompt when entering sculpt mode on non-uniform scaling" (title only; content not read) — [Blender T83927](https://developer.blender.org/T83927)
- Godot's documentation recommends applying the object transform in the modelling software before export — [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)

**Flipped normals, doubles, interior faces, non-manifold, loose and zero-area geometry**
- The 3D Print Toolbox "Solid" check looks for non-manifold edges and "bad contiguous edges"; "Degenerate" flags faces and edges with zero area or length; "Intersections" flags faces that cut through other geometry; "Distorted" flags quads or n-gons that are not flat (they are triangulated on export) — [Blender manual, 3D Print Toolbox (4.1)](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html)
- Select All by Trait offers Non Manifold (with sub-options Wire, Boundaries, Multiple Faces, Non Contiguous, Vertices in the 4.4/4.5 manual), Loose Geometry, Interior Faces and Poles by Count — [Blender manual, Select All by Trait](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html)
- A mesh that is consistently inside out has **no** non-contiguous edges, so an edge-pair test passes it; only the sign of the enclosed volume (`BMesh.calc_volume(signed=True) < 0`) catches it — [local test](modelling_evidence/defects.py) with [prototype](modelling_evidence/proto.py)
- A vertex shared by two otherwise separate closed shells ("bow-tie") is non-manifold although every edge around it is manifold; `BMVert.is_manifold` reports it and edge tests do not — [local test](modelling_evidence/proto.py)
- Shapeways required a model to be watertight/closed, with correct normals, and manifold — [Shapeways help (archived as "shapewaysdefunct")](https://shapewaysdefunct.zendesk.com/hc/en-us/articles/360007107674-Tips-for-a-successful-manifold-3D-model)
- TurboSquid's CheckMate Pro automated check tests for quads and triangles only and for isolated vertices; the checklist also bans openings that make parts of the model see-through, and asks for real-world scale in any units — [CheckMate Pro v2 checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/)

**N-gons, triangles and poles on surfaces that are subdivided or deform**
- CG Cookie: n-gons "break as soon as they are not flat" but are "perfect for flat surfaces that have a complex shape"; they can be difficult to subdivide and give odd shading — [CG Cookie, The Art of Good Topology](https://cgcookie.com/posts/the-art-of-good-topology-blender)
- Blender manual: concave n-gons may give ugly overlapping results under Subdivision Surface, and the modifier "demonstrates why good, clean topology is so important" — [Blender manual, Subdivision Surface](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/subdivision_surface.html)
- A Blender report notes that subdividing triangles and n-gons "can make for strange lighting/texturing results in certain scenarios" — [Blender T73667](https://developer.blender.org/T73667)
- Mesh Analysis "Distortion" exists because "the triangulation of a distorted n-gon is undefined" — [Blender manual, Mesh Analysis](https://docs.blender.org/manual/en/4.2/modeling/meshes/mesh_analysis.html)
- Jonathan Lampel's first rule for avoiding pinching: only use 3- or 5-sided poles, no poles with 6 or more edges — [CG Cookie community thread](https://cgcookie.com/community/4360-how-do-you-avoid-ugly-pinching-at-the-poles)
- Why poles pinch: when subdivided, 3-sided poles create high vertex density and poles of 5 or more sides create low density; the density difference is what pinches. Six-or-more poles also tend to collapse when deformed — [CG Cookie, The Art of Good Topology](https://cgcookie.com/posts/the-art-of-good-topology-blender) *(the second sentence came from a CG Cookie comment page; mapping not verified)*
- The Blender manual itself says poles can cause pinching with Subdivision Surface and that Poles by Count exists to find them — [Blender manual, Select All by Trait](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html)
- Caveat from a community reply (not Lampel): 6+ poles are not much of a problem on flat surfaces, but should be kept away from the edges of the flat area — [CG Cookie community](https://cgcookie.com/community/4360-how-do-you-avoid-ugly-pinching-at-the-poles) *(mapping not verified)*
- TurboSquid discourages T-vertices in subdividable models unless the shape needs them, and requires quads and triangles to be "intelligently distributed for good edge flow" — [CheckMate Pro v2 topology requirements](https://blog.turbosquid.com/?p=5284), [CheckMate Pro specification](https://resources.turbosquid.com/?p=18647)
- Godot: triangulation on import "may be unpredictable or incorrect, especially with N-gons"; triangulate before export — [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)

**Pinching, holding edges and loop spacing**
- Polycount replies: support loops around a shape transition resolve smoothing errors under subdivision; consistent loop spacing prevents shading artefacts where subdivision pulls unsupported areas out of shape; pinching comes from "excess smoothing stress" where edges cross a curved surface to reach a support loop — [Polycount](https://polycount.com/discussion/comment/2808767), [Polycount](https://polycount.com/discussion/comment/2775090/) *(mapping of each quote to a post not verified)*
- The same threads stress that subdivision modelling "is about trade-offs" and that "the shapes are what define the topology" — [Polycount](https://polycount.com/discussion/comment/2808557) *(mapping not verified)*
- OpenSubdiv supports semi-sharp creases with sharpness from 0 (smooth) to 10 (infinitely sharp) as an alternative to extra loops — [Pixar OpenSubdiv modelling tips](https://graphics.pixar.com/opensubdiv/docs/mod_notes.html)
- Blender manual: a higher crease weight keeps an edge sharper by resisting the smoothing — [Blender manual, Subdivision Surface](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/subdivision_surface.html)

**Shading artefacts on flat surfaces**
- Since Blender 4.1 the base state of every mesh equals the old "Auto Smooth on at 180 degrees"; sharpness now comes only from sharp edges/faces or from the Smooth by Angle modifier — [Blender 4.1 modelling notes](https://developer.blender.org/docs/release_notes/4.1/modeling/)
- A cube whose faces are all set smooth with no sharp edges, no bevel and no modifier shades as a gradient across each flat face; the pattern "all faces smooth + hard dihedral angles + no `sharp_edge` attribute + no bevel/subdivision/normal modifier" identifies it — [local test](modelling_evidence/proto.py)
- Weighted Normal's Keep Sharp preserves sharp edges, but smoothing still happens when several faces lie between two sharp edges — [Blender manual, Weighted Normal](https://docs.blender.org/manual/en/5.1/modeling/modifiers/normals/weighted_normal.html)
- "Normals on hard surface models are far more important" than on organic ones — [Squeaky Clean Topology in Blender (O'Reilly)](https://www.oreilly.com/library/view/squeaky-clean-topology/9781803244082/B18401_07.xhtml)

**Booleans**
- Blender Artists users warn that booleans "can give you nasty surprises when subdivision surface is involved" and can leave topology that takes as much work to correct as it saved — [Blender Artists](https://blenderartists.org/t/cut-window-holes-into-a-tapering-cylinder/1446137), [Blender Artists](https://blenderartists.org/t/any-tips-on-efficient-weapon-modeling-with-no-ngons/1300726) *(mapping not verified)*
- Solver limits in the API docs: FLOAT is a "simple solver with good performance, without support for overlapping geometry"; MANIFOLD is the "fastest solver that works only on manifold meshes but gives better results" — [Blender 5.3 API, BooleanModifier](https://docs.blender.org/api/5.3/bpy.types.BooleanModifier.html)
- A cutter placed flush (coplanar) with the target is exactly the "overlapping geometry" the FLOAT solver does not support — same source; the existing skill already tells users to push the cutter through.

**Scale, references, order of work**
- CG Cookie's six principles: form, detail, scale, adaptation, reuse and surface quality; the first thing to think about is the overall shape — [CG Cookie](https://cgcookie.com/articles/6-principles-of-great-3d-modeling)
- CG Cookie separates beginner errors into technical ones (accidental key presses, overlooked settings) and creative ones (a wrong approach to the problem) — [CG Cookie comment page](https://cgcookie.com/comments/385102/replies/new) *(mapping not verified)*
- A common sculpting error is "obsessing over details while ignoring shape language"; the cure is to zoom out often — [MAGES](https://mages.edu.sg/blog/common-mistakes-in-3d-character-design-how-to-avoid-them/)
- FlippedNormals: reduce every body part to basic shapes first, and draw over reference and model when stuck — [FlippedNormals](https://blog.flippednormals.com/improving-character-sculpting-in-zbrush-a-simplified-approach/)

**Modifier order**
- Order errors are real enough to have been a 4.1 bug class: the auto-added Smooth by Angle modifier landing in the wrong place in the stack produced wrong shading — [Blender issue 116395](https://projects.blender.org/blender/blender/issues/116395), [Blender issue 116922](https://projects.blender.org/blender/blender/issues/116922)
- A Mirror modifier added to a mesh that already spans the mirror plane produces two interpenetrating shells (180 self-intersecting face pairs on a subdivided, bevelled cube) — [local test](modelling_evidence/proto.py), fixture `bad_mod_order`

### Inferences
- "Apply scale" should be checked in three strengths: negative (always wrong for normals), non-uniform under a distance-based modifier (visibly wrong now), and any non-unit scale or rotation on a mesh that will be unwrapped, rigged, simulated or exported (wrong later).
- N-gon and pole rules are conditional, not absolute. Every source that bans them does so for curved, subdivided or deforming surfaces; CG Cookie explicitly endorses n-gons on flat rigid faces. A checker must know whether the object carries Subdivision, Multires or Armature, and whether the pole sits on a curved area.
- Because Blender 4.1+ treats every mesh as "auto smooth 180", a script that sets all faces smooth and stops there now produces the gradient artefact by default. This is the single most likely shading fault in script-built hard-surface models.

### Gaps
- Unapplied scale and UV unwrapping: widely repeated, but no source was found that states the mechanism. Not confirmed.
- Z-fighting from coplanar faces, object origin placement, and "destructive versus non-destructive" as beginner topics: no citable source found in this session. The checks proposed later are engineering judgement.
- "Too much geometry too early" and "over-reliance on subdivision levels": only indirect support (form-first advice). No source gave a number.
- BlenderNation's "7 most common Blender beginner mistakes" and Creative Bloq's troubleshooting list were found but their contents were not retrievable — [BlenderNation](https://www.blendernation.com/2021/08/27/the-7-most-common-blender-beginner-mistakes/), [Creative Bloq](https://www.creativebloq.com/3d/what-to-do-when-things-look-wrong-in-blender)

---

## 2. What numeric or structural rules do experts give that a script can check?

### Takeaway
Firm numbers exist for pole valence, face type, print wall thickness and overhang, and (as shipped-game data points rather than standards) triangle budgets. No authoritative number was found for quad percentage, edge-length variance, face aspect ratio or bevel width relative to object size; those have to be set empirically and labelled as house rules.

### Cited Findings

**Topology**
- Pole valence: 3 and 5 only, never 6 or more, on surfaces that are subdivided — [CG Cookie community (Lampel)](https://cgcookie.com/community/4360-how-do-you-avoid-ugly-pinching-at-the-poles)
- Face type for stock-quality subdividable models: quads and triangles only, no isolated vertices, no see-through openings, real-world scale — [CheckMate Pro v2 checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/)
- Real-time models under CheckMate need not be subdividable but should have the lowest polygon count possible — [CheckMate Pro v2 realtime specification](https://blog.turbosquid.com/?p=5937)
- Blender exposes the pole test directly: `bpy.ops.mesh.select_by_pole_count(pole_count=4, type='NOTEQUAL', extend=False, exclude_nonmanifold=True)`, present in 5.3.1 — [local test](modelling_evidence/proto.py); menu entry documented in [Blender manual](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html)
- Quad percentage alone is a weak signal: the skill's voxel-remeshed body is 100% quads yet 41.7% of its interior vertices are irregular (4,778 three-poles, 3,562 five-poles, 604 six-poles out of 21,442), against 0.4% for a lathed mug — [local test](modelling_evidence/exp.py), section C

**3D printing**
- Prusa: a wall thinner than one perimeter cannot be printed; one perimeter with a 0.4 mm nozzle is about 0.45 mm. Layer height should stay below 80% of nozzle diameter. Overhangs print cleanly between 45 and 60 degrees depending on nozzle and settings — [Prusa knowledge base, perimeters](https://help.prusa3d.com/article/layers-and-perimeters_1748), [Prusa, Modeling with 3D printing in mind](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135) *(which of the two pages holds each figure not verified)*
- Rules of thumb for minimum wall: FDM 0.8 mm, SLA/DLP 0.5 mm — [University of Melbourne NExT Lab](https://ms-kb.msd.unimelb.edu.au/next-lab/3d-printing/design-guidelines)
- Core77: 1 mm for FDM walls, more for protruding features and pins (2 mm and 3 mm) — [Core77](https://www.core77.com/posts/74401/Design-Rules-for-3D-Printing)
- Stratasys Direct scales the minimum with the process: about 4 times the layer thickness — [Stratasys FDM design guide](https://www.stratasys.com/siteassets/sdm/content---website-storage/design-guides/dg_sdm_fdm_0725a.pdf)
- Shapeways' limits were per material, for example 0.7 mm for "Strong and Flexible" plastic whether supported or not, and 0.3 mm supported / 0.6 mm unsupported for "Frosted Ultra Detail" (dated figures) — [Shapeways blog](https://shapeways.com/blog/?p=1421) *(mapping not verified)*
- Blender's own print checks, by name: Solid, Intersections, Degenerate, Distorted, Thickness, Edge Sharp, Overhang — [Blender manual, 3D Print Toolbox (4.1)](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html)
- The built-in Mesh Analysis overlay offers Overhang (angle range and axis), Thickness (ray casting within a distance range), Intersections, Distortion and Sharp Edges, with no add-on required — [Blender manual, Mesh Analysis](https://docs.blender.org/manual/en/4.2/modeling/meshes/mesh_analysis.html)
- Thickness by inward ray cast and overhang by face-normal angle both work in a few lines of `bmesh` + `BVHTree` and ran in about 1 ms on five test solids; a 0.8 mm wall, a 2 mm wall and a T-shaped overhang were classified correctly — [local test](modelling_evidence/proto2.py)

**Game and export**
- Shipped-game reference (HUNT: Showdown): primary characters about 35,000 to 70,000 triangles at LOD0, other monsters 25,000 to 35,000 — [CRYENGINE documentation](https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/23307976)
- A vendor analysis of low-poly game characters found 5,846 to 11,746 triangles including clothing and equipment — [Tripo polycount guide](https://www.tripo3d.ai/tutorials/polycount-guide) *(vendor source; mapping not verified)*
- Blender's glTF exporter converts quads and n-gons to triangles automatically; glTF normal maps are tangent space with +Y up — [Blender manual, glTF 2.0](https://docs.blender.org/manual/en/5.1/addons/import_export/scene_gltf2.html)
- Godot: add a Triangulate modifier and tick Apply Modifiers on export; apply object transforms; Godot is right-handed, Y up — [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html)
- Unity's FBX importer defaults to a 0.01 scale factor, which is the usual cause of "100 times too big/small" reports; Blender's FBX "Apply Scalings: FBX Units Scale / FBX All" is the common fix — [Unity discussions](https://discussions.unity.com/t/imported-models-from-blender-2-77-are-scaled-x100-in-unity-5-3/167005), [KatsBits](https://www.katsbits.com/codex/unity-blender-fbx-scale)
- Unreal: static meshes import correctly from a 1 m Blender unit scale, but skeletal meshes do not convert as cleanly, and community advice conflicts (unit scale 0.01 versus import scale 100) — [Unreal forum](https://forums.unrealengine.com/t/how-do-i-set-scale-when-importing-an-fbx-file-from-blender/489576), [Unreal forum](https://forums.unrealengine.com/t/blender-to-unreal-fbx-always-scales-wrong-with-skeletal-mesh-imports/2657998)

**Joints**
- Three loops per joint is a common starting point for low-poly limbs (credited in a Polycount thread to a Ben Mathis tutorial); a single collapsing edge only works if the joint sits at the optimal position — [Polycount](https://polycount.com/discussion/comment/2642414/), [Polycount](https://polycount.com/discussion/comment/828560) *(mapping not verified)*
- There is "no such thing as one perfect professional knee topology"; it depends on the poses the rig must reach — [Blender Artists](https://blenderartists.org/t/how-do-i-fix-this-knee-topology/1653202)

### Inferences
- A useful structural score for "is this mesh subdivision- or rig-ready" is the **irregular-vertex ratio** (interior vertices whose edge count is not 4, divided by interior vertices) together with the **count of 6+ poles on curved areas**. Hand-modelled subdivision meshes have a few per cent irregular vertices; voxel output has roughly 40 to 55 per cent. A threshold near 10 per cent separates them cleanly in the local measurements, but that threshold is this note's proposal, not a published figure.
- Print thresholds must be parameters, not constants: 0.45 mm (one FDM perimeter) is the physical floor, 0.8 to 1.2 mm is the safe FDM default, 0.5 mm is the SLA rule of thumb. The skill's "1.2 mm" is defensible as a conservative FDM default but should say so.
- The skill's budget of 30,000 to 80,000 triangles for a main character matches the one hard data point found (35,000 to 70,000).

### Gaps
- No authoritative source gave a numeric limit for quad percentage, edge-length variance, quad aspect ratio, or minimum bevel width as a share of object size. Any threshold for these is a house rule.
- The default thresholds of Blender's 3D Print Toolbox could not be confirmed from search. From memory of the add-on source they are overhang 45 degrees, minimum thickness 0.001 scene units, sharp-edge angle 160 degrees, distortion 45 degrees. **Unverified; check the extension's source before quoting.**
- Polycount wiki pages on polygon counts and limb topology were not reachable, so the long-standing Polycount budget tables are not cited.
- Official Unreal and Unity documentation pages were not retrieved; engine findings above are forum reports and should be labelled as such.
- Android's geometry optimisation guide was found but not read — [Android developers](https://developer.android.com/games/optimize/geometry)

---

## 3. Character-specific: what do beginners get wrong?

### Takeaway
The recurring advice is about order: approve the design as a sculpt, then retopologise starting from the loops round the eyes and mouth, then move detail across. On rest pose, sources disagree (A-pose for shoulder deformation, T-pose for alignment and retargeting), so the pose should be chosen from the character's typical motion and stated, not assumed.

### Cited Findings

**Order of work**
- Blender Studio: only once the design sculpt is done and approved should retopology begin — [Blender Studio, Realistic Character Workflow](https://studio.blender.org/training/realistic-human-research/chapter/design-blocking-sculpting)
- For the character Rain, the full body sculpt came first; retopology then went head, body, then hair and clothes — [Blender Studio, Stylized Character Workflow](https://studio.blender.org/training/stylized-character-workflow/5d52987f1afa2dafe69820c9)
- In a later chapter Julien Kaspar sculpted the head first, then body and outfit, then merged everything and refined the whole sculpt at once, and called this the better workflow — [Blender Studio training update](https://studio.blender.org/blog/stylized-character-workflow-training-update/) *(mapping not verified)*
- Tertiary clothing detail is sculpted on a separate layer — [Blender Studio, retopology and layering](https://studio.blender.org/training/realistic-human-research/chapter/retopology-layering)
- A sculpting guide lists an over-protruding brow bone as one of the most common face mistakes — [Packt, Avoiding beginner sculpting mistakes](https://subscription.packtpub.com/book/game-development/9781803235769/14/ch14lvl1sec72/avoiding-beginner-sculpting-mistakes) *(mapping not verified)*
- FlippedNormals on faces: get the main features in place, then refine surfaces with low-intensity brushes — [FlippedNormals](https://blog.flippednormals.com/how-to-improve-your-face-sculpting-in-zbrush/)

**Face topology**
- Build the loops round the eyes and mouth first, because they make the face deformable, then join the rest of the head to them — [Blender Master Class (O'Reilly)](https://www.oreilly.com/library/view/blender-master-class/9781457172434/head_topology.html)
- Lay loops round every hole in the model before adding detail — [Squeaky Clean Topology in Blender (Packt)](https://packtpub.com/en-bg/product/squeaky-clean-topology-in-blender-9781803244082/chapter/chapter-5-topology-on-a-humanoid-head-7/section/retopology-of-the-face-ch07lvl1sec31)
- The eye and mouth loops follow the ring muscles (orbicularis oculi and oris) and should be concentric rings that can expand, contract and twist; the rest of the topology connects back to them — [Tripo guide](https://www.tripo3d.ai/blog/explore/smart-mesh-facial-topology-loops-basics) *(vendor source)*
- Anecdotal, from someone with facial animation experience: a star junction on the cheek is often better moved closer to the ear — [comment on "Understanding Edge Flow"](https://art.cleberg.net/post/athey/Understanding-Edge-Flow-185809255)
- Roblox: when editing a rigged template head, move existing vertices only; adding or deleting them loses skinning and facial animation data — [Roblox creator docs](https://create.roblox.com/docs/art/characters/creating/modeling-best-practices)

**Joints**
- Elbows: angle the loops and weight them so the back of the elbow stretches and "pops out"; place the joint toward the back of the elbow when a sharp elbow is wanted — [Polycount](https://polycount.com/discussion/comment/2642421) *(mapping not verified)*
- Topology that must deform the same way should be built the same way, even on non-limb meshes — [Polycount](https://polycount.com/discussion/comment/2642414/) *(mapping not verified)*

**T-pose or A-pose**
- A T-pose forces the skin through roughly 90 degrees of shoulder rotation to reach a relaxed arm; an A-pose needs about 45 degrees and stays closer to the range used in idles and walks, giving less stretching and less armpit collapse — [Neural4D comparison](https://blog.neural4d.com/comparisons/a-pose-vs-t-pose/) *(vendor blog)*
- Blender Studio sculpts from an A-pose but says rigging and animation are ideally done from a T-pose rest pose — [Blender Studio, Realistic Character Workflow](https://studio.blender.org/training/realistic-human-research/chapter/clothing-shapes-rotation); this is in tension with the A-pose advice above
- Reallusion changed Character Creator 4's base bind pose to an A-pose for better skin rigging — [Reallusion manual](https://manual.reallusion.com/Character-Creator-4/Content/ENU/4.0/05_Character/Skin-Rigging-Improvements.htm)
- T-pose remains the default for axis-aligned joints, symmetry checks and retargeting; A-pose may suit vertex deformation at the shoulders better — [Wikipedia, T-pose](https://en.wikipedia.org/wiki/T-pose); CG Cookie suggests A-pose for everyday motion and T-pose for stylised, large-bodied characters — [CG Cookie](https://blog.cgcookie.com/?p=19909)

**Remesh and Multires pitfalls**
- Voxel remesh creates a new manifold mesh and loses all data layers of the original; it works only on original mesh data, ignoring modifiers and shape keys; it is not possible on an object with a Multiresolution modifier; its output is uniform with no inner (self-intersecting) geometry — [Blender manual, Remesh](https://docs.blender.org/manual/en/dev/sculpt_paint/sculpting/tool_settings/remesh.html)
- Quad (QuadriFlow) remesh can give better results but is slower, does not clean up intersecting geometry, and is the mode recommended before applying Subdivision Surface or Multires; paint mask, face sets and colour attributes can be transferred — same source
- Measured: a fused two-ball blob and the kit's whole body come out of the voxel path as 100% quads with 53% and 42% irregular vertices and 500 and 604 six-poles respectively — [local test](modelling_evidence/exp.py)

**Hair**
- Hair cards are the current real-time standard; reaching high quality with them is difficult and time-consuming — [EA Frostbite blog](https://www.ea.com/frostbite/news/frostbite-hair-rendering-and-simulation-2)
- MetaHuman hair uses strands at LOD 0 and cards for all other LODs by default; Unreal can generate card meshes from a strand groom — [Epic, MetaHuman hair groom](https://dev.epicgames.com/documentation/metahuman/hair-groom-component-for-unreal-editor-for-fortnite), [Epic, cards and meshes for grooms](https://dev.epicgames.com/documentation/unreal-engine/setting-up-cards-and-meshes-for-grooms-in-unreal-engine)

**Causes of an "uncanny" face**
- "Dead eyes" head the list of things to avoid — [Daz 3D](https://forum.daz3d.com/blog/the-uncanny-valley-what-it-is-why-it-happens-and-how-to-avoid-it)
- Iris size alone can tip a character into the uncanny valley — [80 Level](https://80.lv/articles/004adk-tips-for-creating-photorealistic-3d-characters)
- Eyes without subsurface scattering look too diffuse, and the sclera is often shaded too light — [80 Level](https://80.lv/articles/realism-in-3d-portraits-tips-tricks)
- Wrong foundational proportions cannot be rescued by shading; too little skin scattering makes a face look like a corpse — [RenderHub survey](https://www.renderhub.com/blog/what-s-the-hardest-part-of-creating-characters)
- Too-perfect skin reads as fake; add freckles, scars and uneven tone — [Poser](https://www.posersoftware.com/article/1078/how-to-avoid-the-uncanny-valley-in-poser-portraits)

### Inferences
- The modelling-side causes of "uncanny" that a script can see are few: proportions (heads tall, eye line, eye spacing), eyes as separate spheres with lids that have thickness, iris diameter relative to eye width, and perfect bilateral symmetry. The rest belongs to shading and animation and to the other skills.
- Voxel topology is acceptable for stills, clay looks and stylised figures with gentle bends; it is the wrong base for a face that speaks or a tight elbow. A skill that produces a voxel body should say which of those it is delivering.

### Gaps
- No source was retrieved for: hands (finger loop counts, thumb placement), when and how much to break symmetry, clothing layering and poke-through fixes, mesh hair versus cards for stylised work, or the nasolabial loop and exact pole positions. The Blender Studio lesson "Facial Retopology - Edge Flow & Articulation" was found but not readable — [Blender Studio](https://studio.blender.org/training/stylized-character-workflow/5e5408388faf011a381510de)
- The Polycount wiki pages FaceTopology and Limb Topology and topologyguides.com were not reachable.
- Julien Kaspar's "Sprite Fright: Sculpting Advice" (14 December 2021) exists but its content was not retrievable — [Blender Studio blog](https://studio.blender.org/blog/sprite-fright-sculpting-advice-for-production)
- Numeric head proportions in the existing skill (five eye widths and so on) were not re-verified against a source in this session.

---

## 4. What changed in Blender 4.x/5.x that breaks older modelling tutorials and scripts?

### Takeaway
Four changes break most pre-2024 modelling scripts: bevel weight and crease became named attributes (4.0), `calc_normals` and the dict form of operator context overrides went away (4.0), Auto Smooth was removed in favour of sharp-edge data and a Smooth by Angle modifier (4.1), and many add-ons moved out of the download to the extensions platform (4.2). In 5.x the boolean solver enum and the EEVEE identifier changed name. All of these were confirmed by running the old calls on 5.3.1.

### Cited Findings

**4.0**
- Bevel weights moved to generic float attributes `bevel_weight_vert` and `bevel_weight_edge`; the vertex and edge `bevel_weight` properties were removed — [Blender 4.0 Python API notes](https://wiki.blender.org/release_notes/4.0/python_api/), [pull request 108023](https://projects.blender.org/blender/blender/pulls/108023)
- Creases moved to `crease_vert` and `crease_edge`; `MeshEdge.crease` was removed; `Mesh.vertex_creases` / `edge_creases` returned attributes, with `vertex_creases_ensure()` / `edge_creases_ensure()` and `_remove()` added — [Blender 4.0 Python API notes](https://wiki.blender.org/release_notes/4.0/python_api/)
- `Mesh.calc_normals` "is no longer needed and has been removed"; `bmesh.from_object` and `BVHTree.FromObject` require an evaluated dependency graph — [Blender 4.0 Python API notes](https://wiki.blender.org/release_notes/4.0/python_api/)
- The FBX add-on itself broke on the crease change — [blender-addons issue 104707](https://projects.blender.org/blender/blender-addons/issues/104707)
- On 5.3.1: `mesh.edges[0].crease`, `mesh.edges[0].bevel_weight`, `bm.edges.layers.crease` and `bm.edges.layers.bevel_weight` all raise `AttributeError`; `bm.edges.layers.float.new('crease_edge')` and `mesh.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')` work; `mesh.calc_normals()` raises `AttributeError`; `Mesh.face_maps` is absent — [local test](modelling_evidence/exp.py), section B, and [API probe](modelling_evidence/api_probe.py)
- On 5.3.1 `Mesh.vertex_creases`, `Mesh.edge_creases` and both `_ensure` functions are **absent**, so the helpers the 4.0 notes introduced were removed again at some later version; only the attribute route is safe across 4.2 to 5.3 — [API probe](modelling_evidence/api_probe.py)
- Passing a dict as the first argument of an operator (`bpy.ops.object.transform_apply({'object': o}, scale=True)`) fails on 5.3.1 with `ValueError: 1-2 args execution context is supported`; `with bpy.context.temp_override(...)` works — [local test](modelling_evidence/exp.py)

**4.1**
- "Auto Smooth" was replaced by a modifier node-group asset; the base state of a mesh is now the same as Auto Smooth at 180 degrees; a "Set Sharpness by Angle" operator exists in Edit Mode and appears as "Shade Smooth by Angle" elsewhere — [Blender 4.1 modelling notes](https://developer.blender.org/docs/release_notes/4.1/modeling/)
- Add-ons that set `use_auto_smooth` broke on 4.1 — [Plumber issue 184](https://www.github.com/lasa01/Plumber/issues/184), [Diffeomorphic issue 1992](https://bitbucket.org/Diffeomorphic/import_daz/issues/1992/auto-smooth-in-blender-41) *(mapping not verified)*
- Files from older versions get the modifier added on load and have shown wrong shading; the auto-added modifier lacked the Ignore Sharpness option; older Blender versions ignore the node group and render fully smooth — [issue 116922](https://projects.blender.org/blender/blender/issues/116922), [issue 119633](https://projects.blender.org/blender/blender/issues/119633), [issue 118118](https://projects.blender.org/blender/blender/issues/118118)
- Smooth by Angle modifier: Angle is the maximum angle between face normals still treated as smooth; Ignore Sharpness smooths all edges even if marked sharp — [Blender manual, Smooth by Angle](https://docs.blender.org/manual/en/4.2/modeling/modifiers/normals/smooth_by_angle.html)
- Pre-4.1 manuals said Weighted Normal required Auto Smooth to be enabled; that instruction is obsolete — [Blender 3.5 manual, Weighted Normal](https://docs.blender.org/manual/en/3.5/modeling/modifiers/modify/weighted_normal.html)
- On 5.3.1: `mesh.use_auto_smooth`, `auto_smooth_angle`, `calc_normals_split`, `create_normals_split` and `free_normals_split` do not exist; `bpy.ops.object.shade_smooth(use_auto_smooth=True)` raises `TypeError` (the only keyword is `keep_sharp_edges`); `Mesh.set_sharp_from_angle(angle=)` exists and writes a `sharp_edge` attribute; `bpy.ops.object.shade_smooth_by_angle(angle=, keep_sharp_edges=)` does the same from an operator; `bpy.ops.object.shade_auto_smooth(use_auto_smooth=, angle=)` runs in background mode and adds a modifier named "Smooth by Angle" of type `NODES`; `Mesh.shade_smooth()`, `Mesh.shade_flat()`, `Mesh.corner_normals` and `Mesh.normals_domain` exist — [local test](modelling_evidence/exp.py), [API probe](modelling_evidence/api_probe.py)
- On 5.3.1 a flat-shaded mesh written from `bmesh` carries `sharp_face` as a stored boolean face attribute; face smoothness is attribute data, not a flag — [API probe](modelling_evidence/api_probe.py)

**4.2**
- From 4.2 the external add-ons repository is no longer shipped; most formerly bundled add-ons are on the Extensions platform, a few became "core" add-ons, and a separate legacy bundle was offered — [devtalk announcement](https://devtalk.blender.org/t/changes-to-add-on-and-themes-bundling-4-2-onwards/34593)
- The old way of creating add-ons is considered deprecated since extensions were introduced — [Blender manual, Add-ons](https://docs.blender.org/manual/en/4.4/advanced/extensions/addons.html)
- On a stock 5.3.1 `bpy`, `bpy.ops.mesh.print3d_check_all`, `print3d_clean_non_manifold` and `looptools_relax` do not exist. The bundled add-on modules are only: `bl_pkg`, `cycles`, `hydra_storm`, `io_anim_bvh`, `io_curve_svg`, `io_mesh_uv_layout`, `io_scene_fbx`, `io_scene_gltf2`, `node_wrangler`, `pose_library`, `rigify`, `ui_translate`, `viewport_vr_preview` — [API probe](modelling_evidence/api_probe.py)

**4.5 and 5.x**
- Boolean solver enum: `'FAST'`, `'EXACT'` in 4.1; `'FLOAT'`, `'EXACT'`, `'MANIFOLD'` in 5.3 — [4.1 API](https://docs.blender.org/api/4.1/bpy.types.BooleanModifier.html), [5.3 API](https://docs.blender.org/api/5.3/bpy.types.BooleanModifier.html). On 5.3.1 `solver = 'FAST'` raises `TypeError: enum "FAST" not found in ('FLOAT', 'EXACT', 'MANIFOLD')` — [local test](modelling_evidence/exp.py)
- The Geometry Nodes Mesh Boolean node already used the name "Float" for the fast solver in 2024 — [issue 128130](https://projects.blender.org/blender/blender/issues/128130)
- 5.0: EEVEE's engine identifier changed from `BLENDER_EEVEE_NEXT` back to `BLENDER_EEVEE` — [Blender 5.0 Python API notes](https://projects.blender.org/blender/blender-developer-docs/raw/branch/main/docs/release_notes/5.0/python_api.md), [5.0 EEVEE notes](https://developer.blender.org/docs/release_notes/5.0/eevee/). On 5.3.1 setting `'BLENDER_EEVEE_NEXT'` raises `TypeError` — [local test](modelling_evidence/exp.py)
- 5.0: properties defined through `bpy.props` are no longer stored with user custom properties, so dict-style access to them stops working; several undocumented bundled modules were made private — [Blender 5.0 Python API notes](https://projects.blender.org/blender/blender-developer-docs/raw/branch/main/docs/release_notes/5.0/python_api.md)
- 5.0: UV selection is shared between all UV maps; `BMLoopUV.select` was removed and replaced by new per-corner and per-face selection (for example `uv_select_vert`) — [TexTools issue 268](https://github.com/franMarz/TexTools-Blender/issues/268) *(third-party report)*. On 5.3.1 `BMesh` has `uv_select_sync_valid`, `uv_select_flush` and related methods and `BMFace` has `uv_select` — [API probe](modelling_evidence/api_probe.py)
- 5.1: Python 3.13; `mesh.validate()` also repairs non-finite Multires tangent data — [Blender 5.1 Python API notes](https://developer.blender.org/docs/release_notes/5.1/python_api/)
- On 5.3.1 `MeshPolygon.use_freestyle_mark` and `MeshEdge.use_freestyle_mark` no longer exist; `Mesh.vertex_colors` still does — [local test](modelling_evidence/exp.py), [API probe](modelling_evidence/api_probe.py)
- Agent benchmarks now list "Blender 5.0 API mismatch" as a named error class — [3DCodeBench](https://arxiv.org/pdf/2606.01057)

**bmesh habits that still bite**
- Indexing `bm.verts[i]` without `ensure_lookup_table()` raises `IndexError` — [local test](modelling_evidence/exp.py)
- `Mesh.from_pydata` accepts duplicate and degenerate faces silently; `mesh.validate()` returned `True` (it had to repair) on a three-face input containing a duplicate and a two-vertex face — [local test](modelling_evidence/exp.py)

### Inferences
- A script that must run on 4.2 through 5.3 should: write creases and bevel weights only through named attributes; choose the boolean solver with a fallback (`'EXACT'` is valid in every version and is what the skill uses); select EEVEE by testing which identifier the enum accepts (`BLENDER_EEVEE_NEXT` on 4.2 to 4.5, `BLENDER_EEVEE` on 5.x); never call print-toolbox or LoopTools operators; and use `temp_override` for every operator.
- `mesh.set_sharp_from_angle()` is a one-off edit of the base mesh. It does not follow later modifiers. The live equivalent is the Smooth by Angle modifier added by `shade_auto_smooth`, which must sit after anything that creates new edges.

### Gaps
- Not confirmed from release notes: the version that added the Manifold boolean solver (believed 4.5), the version that renamed `FAST` to `FLOAT` (believed 5.0), the version that removed `Mesh.vertex_creases` / `edge_creases`, the version that added `mesh.select_by_pole_count`, and the version that removed `use_freestyle_mark`. All are simply "true on 5.3.1".
- Geometry Nodes changes relevant to modelling (node renames, modifier input access, the 5.0 bundled node-group assets) were not researched.
- The default angle of the Smooth by Angle modifier was not confirmed.
- No test was possible on 4.2 or 4.5 in this environment.

---

## 5. What do respected teachers and studios repeatedly tell beginners?

### Takeaway
The advice that could be sourced is consistent: decide the form before the polygons, finish the design before the topology, let the shape decide the topology, and treat topology rules as conditional on whether the surface bends or is subdivided. Most of the named video teachers could not be sourced in this session.

### Cited Findings
- Form first: the first thing to think about is the overall shape; then detail, scale, adaptation, reuse and surface quality — [CG Cookie, 6 principles](https://cgcookie.com/articles/6-principles-of-great-3d-modeling)
- Topology is conditional: n-gons are right on flat surfaces with complex outlines and wrong as soon as they are not flat — [CG Cookie, The Art of Good Topology](https://cgcookie.com/posts/the-art-of-good-topology-blender)
- Lampel's pole rule: 3 or 5, never 6 or more — [CG Cookie community](https://cgcookie.com/community/4360-how-do-you-avoid-ugly-pinching-at-the-poles)
- Polycount: "the shapes are what define the topology"; subdivision modelling is about trade-offs; with good block-outs and matched segment counts, n-gons in a base mesh can be resolved to quads when required — [Polycount](https://polycount.com/discussion/comment/2775090/) *(mapping not verified)*
- A Blender Artists user: there is nothing wrong with n-gons for this kind of hard surface; it is common — [Blender Artists](https://blenderartists.org/t/any-tips-on-efficient-weapon-modeling-with-no-ngons/1300726)
- Plan boolean cutters so that their edges line up with the target's, so the join shades smoothly — [Blender Artists](https://blenderartists.org/t/cut-window-holes-into-a-tapering-cylinder/1446137) *(mapping not verified)*
- Blender Studio: approve the design sculpt before retopology; sculpt the head, then the body and outfit, merge, and refine as one — [Blender Studio](https://studio.blender.org/training/realistic-human-research/chapter/design-blocking-sculpting), [Blender Studio](https://studio.blender.org/blog/stylized-character-workflow-training-update/)
- FlippedNormals: simplify every part into basic shapes; draw over the reference — [FlippedNormals](https://blog.flippednormals.com/improving-character-sculpting-in-zbrush-a-simplified-approach/)
- A critique of an older CG Cookie edge-pole primer calls some of its pole claims questionable, so pinching rules should be read as heuristics — [CG Cookie blog, edge poles primer](https://blog.cgcookie.com/?p=16552) *(mapping not verified)*

### Inferences
- The order all sources agree on is: reference and proportions, block-out, silhouette check, primary forms over the whole model, then secondary, then topology for the job, then bevels and shading, then detail. The existing skills already teach "shape first"; what they lack is a gate that refuses to move on until the cheap checks pass.

### Gaps
- **No primary material was retrieved for Blender Guru, Grant Abbitt, Josh Gambrell, Ponte Ryuurui, Dikko, Danny Mac or Royal Skies.** Their teaching is mostly in video, which search extracts did not expose. Grant Abbitt's only hit was a beginner table exercise on Substack — [Grant Abbitt](https://grantabbitt.substack.com/p/get-good-at-blender-modelling-a-simple). Nothing here should be attributed to these teachers.
- Pablo Dobarro's sculpting design notes were not found.
- The Polycount wiki and topologyguides.com were unreachable.

---

## 6. What are the known weaknesses of procedurally or AI-generated geometry, and what counters them?

### Takeaway
Two different failure sets exist. Generated meshes (image- or text-to-3D) fail on structure: triangle soup, holes, interior floaters, non-manifold edges. Code-writing agents fail on execution and space: stale API calls, wrong argument names, and scenes where the right objects exist but sit in the wrong relation to each other. The local tests show the skills' own builders reproduce the second set in small ways.

### Cited Findings

**Generated meshes**
- Raw generator output is described as "polygon soup": dense triangles with no edge flow, scattered holes and non-manifold edges; interior "floating" faces are trapped inside; the geometry is optimised for likeness, not function — [Tripo, common failure modes](https://www.tripo3d.ai/blog/explore/common-failure-modes-of-ai-3d-generators-and-fixes), [Neural4D retopology guide](https://blog.neural4d.com/user-guide/blender-retopology-ai-3d-models/) *(vendor sources)*
- Recommended repair order: diagnose (non-manifold select, zero-area faces, duplicate vertices, holes), retopologise, and only then UV, rig or animate; treat generated output as a block-out or base sculpt — [Tripo, manifold repair](https://www.tripo3d.ai/blog/explore/ai-3d-model-generator-and-manifold-repair-automation), [Tripo, retopology pipeline](https://www.tripo3d.ai/blog/explore/retopology-pipeline-for-ai-generated-models) *(vendor sources)*

**Code-writing agents**
- BlenderGym (CVPR 2025, 245 start-goal scene pairs): failures come from syntax errors, incompatibility with the Blender Python API, or failure to use the visual difference found; models "hallucinate non-existent visual differences" — [BlenderGym](https://arxiv.org/abs/2504.01786v1). A secondary write-up of the paper adds that open-source models failed to produce any working code more than 75% of the time on procedural tasks — [deep-paper.org summary](https://deep-paper.org/en/paper/2504.01786) *(secondary source; figure not checked against the paper)*
- ReWorldBench separates code errors (syntax, wrong Blender API use) from agent failures (timeouts, invalid submissions) and reports that recovering the major objects does not guarantee accurate spatial relationships — [ReWorldBench](https://arxiv.org/pdf/2611.36206)
- BlenderFORGE: zero-shot agents struggle with spatial perception, especially estimating pose errors by eye, and fall back on trial and error — [BlenderFORGE](https://arxiv.org/pdf/2611.10768)
- 3DCodeBench's retry-loop error classes: `ERR_EXEC` (Blender 5.0 API mismatch, missing import, wrong argument name), `ERR_NO_MESH`, and render failures from invalid coordinates — [3DCodeBench](https://arxiv.org/pdf/2606.01057)

**The skills' own builders, measured on 5.3.1** — [local test](modelling_evidence/exp.py), section C
- `build.lathe` closes a profile at radius 0 with a triangle fan: the documented mug has two poles of 64 edges, 128 triangles (22% of faces) and faces up to 20:1 in aspect.
- `build.tube` caps each end with a single 16-sided n-gon; `figure.Head` closes crown and neck with two 96-sided n-gons.
- `build.blob` and `figure.body` are voxel remeshes: all quads, 53% and 42% irregular vertices, 500 and 604 six-poles, no edge loops at any joint.
- The documented mug-and-handle example leaves two interpenetrating closed shells (90 intersecting face pairs), which is fine for a render and wrong for a slicer.
- `box()` then `cut()` then `bevel()` yields the stack Bevel, Weighted Normal, Boolean, Bevel, Weighted Normal.

### Inferences
- The countermeasure the benchmarks point to is the same for all agent failure classes: do not trust the code path or a glance at a render; run cheap structural checks after every build step and feed the specific fault back. Spatial faults (floating, sunk, interpenetrating, coplanar) are exactly what agents cannot see reliably and what a BVH test sees in milliseconds.
- The "generated look" items in the brief (uniform bevel, perfect symmetry, even spacing, single-scale detail, no silhouette plan) can be approximated by statistics: every bevel modifier in a scene having the same width, every instance having identical scale and rotation, exact mirror symmetry of a character, and one object size class. These are proposals from this note, not sourced rules.

### Gaps
- No independent (non-vendor) study of generated-mesh quality was found; the Tripo and Neural4D posts are marketing-adjacent practitioner opinion.
- No source was found that names "uniform bevel", "even spacing" or "no silhouette planning" as documented weaknesses of procedural models; these remain art-direction judgement.
- The arXiv items numbered 2606, 2607 and 2611 were seen only as search extracts; their methods and numbers were not read.
- Nothing was found on BlenderMCP-specific failure analysis, SceneCraft or 3D-GPT error breakdowns.

---

## Checkable rules

Every rule below can be measured inside Blender with `bpy`, `bmesh` and `mathutils`. "Verified" means a prototype of the check ran on Blender 5.3.1 against a deliberately broken fixture and caught it (`modelling_evidence/proto.py`, `proto2.py`); all 21 fixtures were checked in about 0.12 s. "House rule" means the threshold is this note's proposal because no published figure was found.

**Transforms and scene**

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 1 | No negative scale | `obj.matrix_world.is_negative` (or determinant < 0) | must be false | [3D Print Toolbox "bad contiguous"](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html) | yes |
| 2 | Scale applied under distance-based modifiers | `matrix_world.to_scale()` with any of BEVEL, SOLIDIFY, SKIN, WIREFRAME, REMESH, EDGE_SPLIT, SUBSURF present | max/min ratio at most 1.01 | [BlenderKit](https://www.blenderkit.com/docs/tutorials/most-common-upload-problems/why-applying-scale-matters), [devtalk](https://devtalk.blender.org/t/mesh-tools-and-non-uniformly-scaled-objects/2580) | yes |
| 3 | Scale and rotation applied before unwrap, rig, physics, export | scale within 1e-4 of 1; `rotation_euler` near 0 on export-bound objects | exact | [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html), [Blender issue 81814](https://projects.blender.org/blender/blender/issues/81814) | yes |
| 4 | Armature and its mesh share unit scale | scale of armature object and of each child mesh | 1,1,1 | [Unreal forum](https://forums.unrealengine.com/t/physics-asset-blender-scale-issue/2737647) | no |
| 5 | Real-world size | `max(obj.dimensions)` against an expected range per asset class | caller-supplied range; flag outside | [CheckMate checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/) | yes |
| 6 | Origin sensible | distance from `matrix_world.translation` to bounding-box centre or base | house rule: within the bounding box; at base centre for props | none found | no |
| 7 | Nothing floats or is sunk | ray cast down from an object's lowest vertices to other objects' `BVHTree` | gap at most 1% of object size; negative means sunk | [ReWorldBench](https://arxiv.org/pdf/2611.36206) (spatial errors) | yes |
| 8 | No coincident duplicates | same vertex count, same world vertex positions | none | none found | partly |
| 9 | No coplanar overlapping faces (z-fighting) | bucket faces by quantised plane (normal, offset); test in-plane bounding-box overlap. `BVHTree.overlap` does **not** report coplanar faces | none between different objects or shells | none found | yes |

**Closed, clean surface**

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 10 | Manifold edges | `not e.is_manifold` split into `is_boundary`, `is_wire`, and more than two `link_faces` | 0 for solids; boundary allowed for declared sheets | [3D Print Toolbox](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html), [Select All by Trait](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html) | yes |
| 11 | Manifold vertices (no bow-ties) | `v.link_edges and not v.is_manifold` while all its edges are manifold | 0 | [Select All by Trait](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html) (Vertices option) | yes |
| 12 | Consistent normals | `len(e.link_faces) == 2 and not e.is_contiguous` | 0 | [3D Print Toolbox](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html) | yes |
| 13 | Not inside out | `bm.calc_volume(signed=True)` on a closed mesh | greater than 0 | [Shapeways](https://shapewaysdefunct.zendesk.com/hc/en-us/articles/360007107674-Tips-for-a-successful-manifold-3D-model) | yes |
| 14 | No loose vertices or edges | vertices with no `link_faces`; `e.is_wire` | 0 | [CheckMate checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/) | yes |
| 15 | No doubles | `bmesh.ops.find_doubles(dist=size * 1e-5)` | 0 | [3D Print Toolbox clean-up](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html) | existing |
| 16 | No degenerate faces or edges | `f.calc_area()`, `e.calc_length()` near 0 | 0 | [3D Print Toolbox "Degenerate"](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html) | existing |
| 17 | No interior faces | faces whose every edge has more than two faces (`bpy.ops.mesh.select_interior_faces`) | 0 | [Select All by Trait](https://docs.blender.org/manual/en/5.2/modeling/meshes/selecting/all_by_trait.html) | yes |
| 18 | No self-intersection | `tree.overlap(tree)` on `BVHTree.FromBMesh`, discarding pairs that share a vertex | 0 for print; report for render | [3D Print Toolbox "Intersections"](https://docs.blender.org/manual/en/4.1/addons/mesh/3d_print_toolbox.html) | yes |
| 19 | One shell when one is required | flood-fill connected components | 1 for print; report stray shells of 1 to 2 faces always | [Tripo](https://www.tripo3d.ai/blog/explore/common-failure-modes-of-ai-3d-generators-and-fixes) | yes |
| 20 | Faces are planar | angle between a face's corner-triangle normals | house rule: under 5 degrees for n-gons; toolbox default believed 45 (unverified) | [Mesh Analysis "Distortion"](https://docs.blender.org/manual/en/4.2/modeling/meshes/mesh_analysis.html) | no |
| 21 | **Check the evaluated mesh** | repeat 10 to 19 on `bm.from_object(obj, depsgraph)` | same | [Blender 4.0 notes](https://wiki.blender.org/release_notes/4.0/python_api/) (depsgraph requirement) | yes |
| 22 | Input data valid | `mesh.validate()` straight after `from_pydata` | must return `False` | [Blender 5.1 notes](https://developer.blender.org/docs/release_notes/5.1/python_api/) | yes |

**Topology for surfaces that bend or are subdivided** (apply only when SUBSURF, MULTIRES or ARMATURE is present, or when the caller says the mesh will deform)

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 23 | No n-gons | `len(f.verts) > 4` | 0 | [CG Cookie](https://cgcookie.com/posts/the-art-of-good-topology-blender), [Subdivision Surface manual](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/subdivision_surface.html) | yes |
| 24 | No concave n-gons anywhere under subdivision | `f.loops[i].is_convex` | 0 | [Subdivision Surface manual](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/subdivision_surface.html) | no |
| 25 | Pole valence | `len(v.link_edges)` on interior vertices | at most 5; on flat areas report only above 8 (house rule) | [Lampel, CG Cookie](https://cgcookie.com/community/4360-how-do-you-avoid-ugly-pinching-at-the-poles) | yes |
| 26 | Irregular-vertex ratio | interior vertices with valence other than 4, over interior vertices | house rule: under 10% for a "rig-ready" claim | local measurement only | yes |
| 27 | Few triangles | share of 3-sided faces | house rule: under 5%, none on joint rings | [Blender T73667](https://developer.blender.org/T73667) | yes |
| 28 | Face type for stock or exchange | every face has 3 or 4 sides | 100% | [CheckMate checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/) | yes |
| 29 | Loops at joints | count edge rings crossing the bone within a small distance of each joint position | at least 3 | [Polycount](https://polycount.com/discussion/comment/2642414/) | no |
| 30 | Even density | ratio of 95th to 5th percentile edge length, per connected region | house rule: report above 8 on organic meshes | [Polycount](https://polycount.com/discussion/comment/2808767) (qualitative) | measured |
| 31 | Subdivision levels sane | `mod.levels`, `mod.render_levels`, evaluated face count | house rule: viewport at most 2, render at most 3 | none found | no |

**Shading**

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 32 | No smooth shading across hard edges | all faces smooth, edges with `calc_face_angle` above 45 degrees, no `sharp_edge` attribute, no BEVEL, SUBSURF, WEIGHTED_NORMAL or Smooth by Angle modifier | 0 such objects | [Blender 4.1 notes](https://developer.blender.org/docs/release_notes/4.1/modeling/) | yes |
| 33 | Not flat shaded when round | no face has `use_smooth` and the mesh has many faces | existing rule | existing skill | existing |
| 34 | Hard edges carry a bevel or support | sharp dihedral edges with no BEVEL or SUBSURF | existing rule, but restrict to objects that will be seen close | existing skill | existing |
| 35 | Normal modifiers come last | index of WEIGHTED_NORMAL and of the "Smooth by Angle" NODES modifier in `obj.modifiers` | after every geometry-generating modifier; only one of each | [issue 116395](https://projects.blender.org/blender/blender/issues/116395) | yes |
| 36 | Modifier order | rank Mirror/Array, Solidify, Boolean, Bevel, Subdivision, Triangulate, normals; compare with stack order | non-decreasing | existing skill's own rule | yes |
| 37 | Mirror does not double the mesh | self-intersection and shell count on the evaluated mesh | no new intersecting shells | local test | yes |
| 38 | Round outlines have enough sides | segment count of rings against on-screen size | existing rule (32, 64, 96) | existing skill | no |

**3D printing** (only when the caller asks for print readiness)

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 39 | Minimum wall | ray from each face centre along the inward normal to the first hit (`BVHTree.ray_cast`) | parameter; floor 0.45 mm (0.4 mm nozzle), safe FDM 0.8 to 1.2 mm, SLA 0.5 mm | [Prusa](https://help.prusa3d.com/article/layers-and-perimeters_1748), [Melbourne NExT Lab](https://ms-kb.msd.unimelb.edu.au/next-lab/3d-printing/design-guidelines), [Core77](https://www.core77.com/posts/74401/Design-Rules-for-3D-Printing) | yes |
| 40 | Overhang | angle between face normal and straight down, excluding faces on the build plate; report area | parameter; 45 degrees default, up to 60 | [Prusa](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135), [Mesh Analysis](https://docs.blender.org/manual/en/4.2/modeling/meshes/mesh_analysis.html) | yes |
| 41 | Watertight single volume | rules 10 to 13, 18 and 19 together | all pass | [Shapeways](https://shapewaysdefunct.zendesk.com/hc/en-us/articles/360007107674-Tips-for-a-successful-manifold-3D-model) | yes |
| 42 | Units and export scale | `scene.unit_settings`, bounding box in millimetres | plausible for the printer bed | existing skill | no |

**Game and export**

| # | Rule | Measure | Threshold | Source | Verified |
|---|---|---|---|---|---|
| 43 | Triangle budget | `calc_loop_triangles()` on the evaluated mesh, with instances counted | caller-supplied; character reference 35,000 to 70,000 | [CRYENGINE](https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/23307976) | existing |
| 44 | Triangulated before export where the engine asks | presence of TRIANGULATE last in the stack, or all faces 3-sided | for Godot and for baked normal maps | [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html) | no |
| 45 | No stale API in the build script | static scan for `use_auto_smooth`, `calc_normals`, `.crease`, `.bevel_weight`, `layers.crease`, `layers.bevel_weight`, `'FAST'`, `print3d_`, `looptools_`, dict override as first operator argument | 0 hits | [4.0 notes](https://wiki.blender.org/release_notes/4.0/python_api/), [4.1 notes](https://developer.blender.org/docs/release_notes/4.1/modeling/), local test | yes |

**Characters** (proposed; none of these exists in either skill today, and none was prototyped)

| # | Rule | Measure | Threshold | Source |
|---|---|---|---|---|
| 46 | Proportion matches the brief | figure height divided by head height | within 0.25 heads of the requested value | existing skill's table |
| 47 | Feet on the ground | minimum world Z of the body | within 1 mm of the floor | [ReWorldBench](https://arxiv.org/pdf/2611.36206) |
| 48 | Symmetry is intended | mirror each vertex across X and look it up in a `mathutils.kdtree` | report exact symmetry on a finished face; report unintended asymmetry on a base mesh | none found |
| 49 | Rest pose stated and consistent | angle of shoulder-to-elbow against horizontal from the joint dictionary | about 0 for T, 30 to 50 degrees for A | [Neural4D](https://blog.neural4d.com/comparisons/a-pose-vs-t-pose/), [Blender Studio](https://studio.blender.org/training/realistic-human-research/chapter/clothing-shapes-rotation) |
| 50 | No skin through clothes | `BVHTree.overlap` between body and garment; or body vertices under the garment that lie outside it | 0 after covered skin is removed or masked | existing skill's advice |
| 51 | Features attached | each face feature's nearest distance to the head surface | within its stated lift | existing skill's advice |
| 52 | Eyes are separate objects, lids have thickness | object count and solidity of lid geometry | present for sculpted heads | existing `heads.md` |
| 53 | Deformation readiness | rules 23 to 29 on the body mesh | pass, or the skill labels the body "voxel base, not rig topology" | [Blender manual, Remesh](https://docs.blender.org/manual/en/dev/sculpt_paint/sculpting/tool_settings/remesh.html) |

---

## Gaps or errors in the existing skills

Evidence for everything in this section is in `modelling_evidence/` and was run on Blender 5.3.1.

### A. `mesh_check.py`: what it misses

Fixtures were built one fault at a time (`defects.py`) and the checker run on them. "Committed" is git `e4f0e5a`; "working tree" is the file as edited by another session by 04:30 UTC on 2026-12-25, which adds loose-geometry, stray-piece, inside-out, unapplied-scale, n-gon/pole/triangle, origin, size and duplicate checks plus a `contact()` function.

| Fixture | Committed version | Working tree | A prototype check that catches it |
|---|---|---|---|
| Closed cube, every face reversed | missed | caught | signed volume |
| Uniform scale 7, no modifiers | missed | caught (only if `data.users == 1`) | scale test |
| Scale (1, 4, 1), no modifiers | missed | caught | scale test |
| Unapplied rotation | missed | **missed** | rotation test |
| One loose vertex | missed | caught | link-face count |
| Two cubes joined at one vertex (bow-tie) | missed | **missed** | `BMVert.is_manifold` |
| Two interpenetrating shells in one mesh | missed | **missed** | BVH self-overlap + island count |
| Two cubes sharing coplanar faces (z-fighting) | missed | **missed** | plane-bucket overlap |
| 32-sided n-gon caps under Subdivision | reported clean | caught | face sides |
| 32-edge fan pole under Subdivision | "flat shaded" only | triangles reported; pole not reported because the cap is flat | valence |
| Subdivision, then Bevel, then Mirror | reported clean | **reported clean** | modifier rank order |
| A 90 m "mug" | missed | missed unless `expect_size` is passed | size range |
| Boolean result, mirror result | never inspected | **never inspected** | evaluated mesh |
| Half cube 1 mm off the mirror plane (open seam after Mirror) | missed | **missed** | evaluated mesh: 8 open edges, 2 shells |
| Smooth-shaded cube, no sharp edges | reported as "razor-sharp edges" | same | smooth-across-hard-edges test |
| Wall 0.8 mm thick; T-shaped overhang | no print checks | **no print checks** | ray-cast thickness; normal angle |

Specific defects that remain in the working-tree version:

1. **Only the base mesh is inspected** (`bm.from_mesh(o.data)`). Faults created by Boolean, Mirror, Solidify, Array or Geometry Nodes are invisible, and open edges are skipped outright whenever a Mirror or Solidify modifier is present. The skill's main construction method is modifiers, so the checker is blind to most of what the skill builds. Use `bm.from_object(o, depsgraph)` for the surface checks and keep the base mesh for topology checks.
2. **No modifier-order check**, although `SKILL.md` states the order as a rule.
3. **No print checks**, although the description says "ready for ... 3D printing" and `recipes.md` gives 1.2 mm, 0.4 mm and 45 degrees. Thickness and overhang cost about 1 ms per small object.
4. **Poles on flat or nearly flat areas are ignored whatever their valence.** The documented mug has two 64-edge poles and 128 triangles; with a Subdivision modifier it is reported clean, because adjacent fan faces differ by less than the 12-degree curvature test and triangles are under the 25% trigger. Report very high valence (for example above 8) regardless of curvature.
5. **The duplicate test compares centre, dimensions and vertex count only.** `Object.dimensions` is measured on local axes, so a rotated copy at the same centre matches: in the fixtures the rotated cube was reported as a duplicate of the unrotated ones. Crossed foliage cards, hair cards and propeller blades have exactly this arrangement and would be flagged. Compare world-space vertex positions instead.
6. **Rotation is never checked**, and the general scale note is skipped for meshes with more than one user.
7. **Size thresholds mix spaces**: `size = max(o.dimensions)` is in world units while the `bmesh` distances it is compared with are in local units, so the degenerate-face and doubles tolerances are wrong by the object's scale exactly when scale is unapplied.
8. **Results are deduplicated by mesh name**, so two objects sharing a mesh but differing in scale or modifiers produce one row.
9. The "razor-sharp edges" note fires on every low-poly box and is the wrong diagnosis when the real fault is smooth shading across those edges. Add rule 32 and give it priority.
10. `contact()` treats any overlap as "touching" and does not grade depth, so an object sunk halfway into a table passes.
11. Bow-tie vertices, self-intersection, multi-shell meshes and coplanar faces are not tested (rules 9, 11, 18, 19).

### B. `blender-modeling` SKILL.md, `recipes.md` and `build.py`

1. **The kit breaks its own modifier-order rule.** `box()` adds Bevel and Weighted Normal; `cut()` then appends Boolean; `bevel()` appends another Bevel and Weighted Normal. Measured stack: Bevel, Weighted Normal, Boolean, Bevel, Weighted Normal. The first pair acts before the cut and there are two normal modifiers. (A test named "boolean before bevel" now exists in `tests/test_modeling.py`; it may cover a different call path.)
2. **`lathe()` produces the pole the checker is meant to forbid.** Closing at radius 0 makes a triangle fan with a pole of `segments` edges (64 by default) and 20:1 faces. Options: cap flat ends with one n-gon (acceptable on flat rigid faces per CG Cookie), or inset a ring before the centre, or build a quad cap.
3. **`tube()` and `figure.Head` cap with n-gons** (16 and 96 sides). Both are reported by the working-tree checker as soon as the object is subdivided or rigged, so the kit's output fails the kit's check.
4. **`smooth_by_angle()` is a one-off edit**, not a live setting: it calls `mesh.set_sharp_from_angle()` on the base mesh. Edges created later by Boolean or Bevel are not re-evaluated. The pre-4.1 `use_auto_smooth` branch is dead code under the stated "4.2 and later". Say so, or add the live Smooth by Angle modifier with `bpy.ops.object.shade_auto_smooth` under `temp_override` (works in background on 5.3.1).
5. **`add()` never calls `mesh.validate()`** after `from_pydata`. Invalid input from an agent passes silently; `validate()` returning `True` should be treated as a build error.
6. **The mug example is not print-ready** and the text does not say so next to it: mug and handle are two interpenetrating shells (90 intersecting face pairs). `recipes.md` does say to union for printing; the checker should enforce it when print readiness is requested.
7. **Version notes are missing.** Nothing in the skill warns about `use_auto_smooth`, `calc_normals`, `.crease` / `.bevel_weight`, `'FAST'`, dict context overrides, `ensure_lookup_table()`, or the fact that 3D Print Toolbox and LoopTools operators are absent from a stock install since 4.2. These are the calls an agent will copy from older tutorials. A short "calls that no longer exist" table with replacements belongs in a reference file, and rule 45 can scan for them.
8. **"Subdivision is not detail"** gives a level limit but no measurable companion. Add the irregular-vertex ratio and the 6+ pole count as the numbers to look at before subdividing.
9. **Print numbers lack their conditions.** 1.2 mm walls and 45 degrees are sound conservative FDM defaults; the physical floor is one perimeter (about 0.45 mm on a 0.4 mm nozzle), SLA differs (about 0.5 mm), and Prusa quotes 45 to 60 degrees for overhangs. State them as parameters.
10. **Export advice is thin.** "glTF for the web and Godot, FBX for Unity and Unreal" omits: glTF triangulates automatically, Godot asks for triangulation and applied transforms before export, Unity's importer defaults to a 0.01 scale factor, and Unreal treats static and skeletal mesh scale differently. "-Y forward" is not sourced here.
11. Bevel widths ("1 to 2 mm on furniture, 0.3 on metal, 5 on stone") have no unit on two of three values and no source was found for any of them.
12. `build.py` exists as two byte-identical copies, one in each skill. They will drift.

### C. `blender-character-modeling`

1. **The skill has no checker at all.** Its "Check" section is purely visual. None of rules 46 to 53 exists, and `mesh_check.py` lives only in the other skill.
2. **The body cannot meet the skill's own topology guidance.** `figure.body()` is a voxel remesh: 21,440 quads, 41.7% irregular vertices, 604 six-poles, no loops at any joint. `references/topology.md` asks for three loops at every elbow, knee and finger. The working-tree checker reports 552 pinching poles on this body the moment a Subdivision or Armature modifier is added, so the flagship output of one skill fails the checker of the other as soon as it is rigged. Either provide a quad-remesh or retopology step, or label the body plainly as a voxel base suited to stills and gentle stylised motion.
3. **The description promises "a mesh that can be rigged"** without saying which kind of rigging the voxel body supports.
4. **Rest pose is stated without the trade-off.** The body is built in an A-pose (arms at 38 degrees). Blender Studio sculpts in A-pose but prefers a T-pose rest pose for rigging; other sources prefer A-pose for shoulder deformation. The skill should state its choice and why.
5. **`heads.md` on voxel remesh is correct but incomplete**: the manual adds that remeshing ignores modifiers and shape keys and cannot be used on an object with a Multiresolution modifier, and that the quad mode does not clean intersecting geometry.
6. **Loop counts in `topology.md` are unsourced**: "10 to 16 quads round each eye, 16 to 20 round the mouth" could not be confirmed. The principle (eye and mouth rings first, then connect) is well supported; the numbers should be marked as a starting point.
7. **Missing topics** that the brief asks about and the skill does not cover: hands, when to break symmetry (it says asymmetry gives life but offers no base-mesh symmetry check), hair cards versus mesh hair for real-time targets, and a measurable poke-through test for `garment()`.
8. **"Uncanny" guidance covers drawn faces only.** For sculpted or realistic heads the sourced modelling-side causes are iris size, eye construction and wrong proportions; shading causes (eye and skin scattering, sclera value) should be handed to the textures skill explicitly.

### D. Research limits that affect how far to trust this file

- Hosts that must be allowed for a proper second pass: `developer.blender.org`, `projects.blender.org`, `docs.blender.org`, `wiki.polycount.com`, `graphics.pixar.com`, plus `studio.blender.org`, `cgcookie.com`, `help.prusa3d.com` and `extensions.blender.org` (not attempted after the first refusals).
- Items stated from memory and not verified are confined to the Gaps lists above (print-toolbox defaults; versions in which the Manifold solver, the `FLOAT` rename, the crease-helper removal and Poles by Count arrived).
- All behaviour was tested on 5.3.1 only.
