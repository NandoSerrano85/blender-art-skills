# High-detail sculpt to clean quad mesh with baked PBR textures (Blender 5.0+)

**How this was researched.** `docs.blender.org`, `developer.blender.org`, `marmoset.co`, `dev.epicgames.com` and `wiki.polycount.com` could not be opened from this session. Three grades of evidence are used:
- **[SRC]** = read directly in source code or a specification file (Blender tags v5.0.0, v5.1.0, v5.2.0, v5.3.0; glTF 2.0; tool repositories). Strongest. No Blender was available, so nothing was run: every [SRC] behaviour should get a one-minute test before it becomes a default.
- **[IDX]** = the wording came from a search index of the named page, not from opening the page. Good for facts, check before quoting word for word.
- **[FORUM]** = forum, blog, shop page or second-hand press.

On the source date (30 Dec 2026) Blender 5.3 is the newest release; `main` is 5.4 alpha ([version header](https://raw.githubusercontent.com/blender/blender/main/source/blender/blenkernel/BKE_blender_version.h)). No 5.4 release tag was found.

## 1. Automatic quad retopology: QuadriFlow, its failures, and the alternatives

### Takeaway
QuadriFlow is still the only automatic quad remesher built into Blender 5.0 to 5.3, and it works from a script without a window. It has several silent traps (listed below) that a script can check before and after. For sharp-edged props QuadWild-BiMDF is the best documented free option; it is GPL and command-line only.

### Cited Findings

**What Blender's QuadriFlow requires** (checked in the 5.0 to 5.3 source, same in all four)
- The input must have no edge with more than 2 faces, no loose edges, and consistent face direction. Boundary edges are allowed, so open meshes pass. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- **Small-scale trap:** an edge whose two ends differ by 0.0001 units or less on every axis also counts as "not manifold", so a dense sculpt of a small object modelled in metres (edges near 0.1 mm) is refused with a misleading message. The test uses raw mesh coordinates and ignores object scale. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc), [compare_v3v3](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenlib/intern/math_vector_inline.cc)
- When the manifold test fails, Blender reports a *warning* and returns `CANCELLED`; other failures are reported as an *error*. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- It refuses to run in Edit Mode, with dyntopo on, with a Multires modifier in the stack, or on linked data. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)

**Script behaviour**
- Called without the pop-up (the direct "exec" route) the operator runs to the end before returning, so no window or job timer is needed. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- **Mode trap:** the direct route reads only `target_faces` (default 4000). `mode='RATIO'` / `'EDGE'` with `target_ratio` / `target_edge_length` are converted to a face count only in the interface's check callback. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- Blender's own conversion is `faces = surface area / edge length squared`. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- Defaults: `use_mesh_symmetry=True`, `use_preserve_sharp=False`, `use_preserve_boundary=False`, `preserve_attributes=False`, `smooth_normals=False`, `seed=0`. Its description says all data layers are lost; `preserve_attributes` reprojects attributes. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)

**Where it fails**
- *Watertightness is not guaranteed.* The authors say the "flip removal" (SAT) solver is what removes flips and guarantees a watertight result. Blender hard-codes that solver off, and the minimum-cost-flow solver off. [SRC] — [QuadriFlow README](https://raw.githubusercontent.com/blender/blender/v5.3.0/extern/quadriflow/README.md), [mesh_remesh_voxel.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenkernel/intern/mesh_remesh_voxel.cc)
- *Sharp edges:* "Preserve Sharp" uses a fixed 60 degree angle between faces; it cannot be changed, and marks on the mesh are not passed in. A 45 degree chamfer is therefore not kept. [SRC] — [parametrizer-mesh.cpp v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/extern/quadriflow/src/parametrizer-mesh.cpp)
- *Sharp + symmetry:* Preserve Sharp made triangular holes on a default cube; turning symmetry off stopped it (2019 report; status in 5.x not verified). A developer replied that QuadriFlow has many limitations and can fail in quite a few cases. [IDX] — [issue 70546](https://projects.blender.org/blender/blender/issues/70546)
- *Symmetry:* Blender cuts the mesh at the object's origin plane, remeshes one half with half the face target per axis, then mirrors and welds with a fixed 0.005 unit tolerance. [SRC] — [object_remesh.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc). Reports of holes and unwelded vertices on the centre line match this; one says no fixed threshold suits every scale (older versions). [IDX] — [issue 70342](https://projects.blender.org/blender/blender/issues/70342), [issue 79778](https://projects.blender.org/blender/blender/issues/79778)
- *Open meshes:* developers called border support partial, with the tool designed for closed manifold input; non-manifold input could crash it before the check was added (2019). [IDX] — [issue 70095](https://developer.blender.org/T70095)
- *Several shells:* one face target covers the whole mesh; there is no per-shell setting. [SRC] — [quadriflow_capi.cpp](https://raw.githubusercontent.com/blender/blender/main/intern/quadriflow/quadriflow_capi.cpp)
- *Quality:* the authors report about four times fewer irregular points than Instant Meshes, and under 10 seconds per model. [IDX] — [QuadriFlow paper](https://stanford.edu/~jingweih/papers/quadriflow/)

**Blender 5's newer tools**
- Between 5.0.0 and 5.3.0 the remesh operator changed only in code style, and the bundled QuadriFlow mesh-preparation file is identical. A file-name search of the 5.3 source showed no second quad remesher. [SRC] — [v5.0.0](https://raw.githubusercontent.com/blender/blender/v5.0.0/source/blender/editors/object/object_remesh.cc), [v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_remesh.cc)
- 5.1: loop selection can stop at chosen limits; Exact Boolean over 35% faster. [IDX] — [5.1 modeling notes](https://developer.blender.org/docs/release_notes/5.1/modeling/)
- 5.2 LTS (July 2026): built-in circle and edge-loop spacing operators (from LoopTools), and an operator that selects flipped UV faces. [IDX] — [5.2 modeling notes](https://developer.blender.org/docs/release_notes/5.2/modeling/)
- 5.3 (Nov 2026): Quad Sphere primitive, useful for eyeballs without poles. [IDX] — [CG Channel](https://www.cgchannel.com/?p=180007)

**Alternatives**

| Tool | Licence | Runs without a window | Notes |
|---|---|---|---|
| QuadriFlow (in Blender) | MIT | Yes, by operator | Weaknesses above. [SRC] [README](https://raw.githubusercontent.com/blender/blender/v5.3.0/extern/quadriflow/README.md) |
| Instant Meshes | BSD-style | Yes: `-o out.obj` runs and exits before any window is made. Options `-f` faces, `-c` crease degrees, `-b` align to borders, `-S` smoothing (default 2), `-d` repeatable result | More irregular points; pure quads unless `-D`. The Linux build lists `zenity` and X11 libraries. [SRC] [main.cpp](https://raw.githubusercontent.com/wjakob/instant-meshes/master/src/main.cpp), [README](https://raw.githubusercontent.com/wjakob/instant-meshes/master/README.md), [licence](https://raw.githubusercontent.com/wjakob/instant-meshes/master/LICENSE.txt) |
| QuadWild (original) | GPL3 | Yes, no interface at all | Needs Gurobi and Boost. Sharp edges kept by construction; borders count as sharp. Mechanical preset: `sharp_feature_thr 35`, `alpha 0.02`. Under 0.5% failures on the Thingi10K set. [SRC] [README](https://raw.githubusercontent.com/nicopietroni/quadwild/master/README.md) |
| QuadWild-BiMDF | GPL3 | Yes, two commands | Builds without Gurobi; ready binaries for Linux, Windows, macOS. Remeshes to at least 10,000 triangles first. [SRC] [README](https://raw.githubusercontent.com/cgg-bern/quadwild-bimdf/main/README.md). The solver step took 17.06 s against 3491 s for original QuadWild over 300 models. [IDX] [paper page](https://history.siggraph.org/learning/min-deviation-flow-in-bi-directed-graphs-for-t-mesh-quantization-by-heistermann-warnett-and-bommes) |
| Quad Remesher (Exoside) | Commercial, closed engine | **Not verified** | Listed at $109.90 for one application, perpetual; paid versions work offline, trials check online; licence forbids use as an SDK. [IDX] [Exoside](https://exoside.com/quadremesher/quadremesher-buy/). Default Adaptive Size 50%; the count is approximate. [IDX] [user guide](https://www.exoside.com/quadremesherdata/QuadRemesher_1.2_UserDoc.pdf) |
| AutoRemesher 1.0 (July 2026) | MIT (was GPLv3) | Yes: `--input --output --target-quads --sharp-edge --report` | New; no independent quality test found. [SRC] [README](https://raw.githubusercontent.com/huxingyi/autoremesher/master/README.md), [IDX] [licence change](https://digitalproduction.com/2026/07/28/autoremesher-final-goes-mit/) |

### Inferences
Proposed defaults and checks (mine, built on the source above):
1. **Before:** apply scale; fail on edges with more than 2 faces, loose edges, flipped faces; if the shortest edge is 0.0001 units or less, scale the mesh up for the remesh and back afterwards.
2. **Always pass `target_faces`.** To aim for an edge length, compute area / length² yourself.
3. **Always pass `use_mesh_symmetry` explicitly**, and only use True when the sculpt is truly symmetric about its origin; otherwise one side's design is discarded. Safer: remesh a half with borders preserved, then weld with a tolerance tied to edge length (for example 0.1 to 0.25 of it) instead of the fixed 0.005.
4. **One shell at a time.** Split loose parts and share the budget by area, with a floor per part so buttons and fingers do not vanish. As a rule of thumb (not sourced), send a part to hand-built geometry when its thickness is under about 2 target quads.
5. **Preserve Sharp only on closed meshes.** The source looks up the missing neighbour of a border edge as if it were the first face, so borders can be tagged sharp by accident. This is my reading; it also offers an explanation for the old hole reports.
6. **After:** treat `CANCELLED` as a failure (a warning does not raise a Python error); check all quads, border-edge count unchanged from input, shell count unchanged, face count within about ±20% of target, and measure distance both ways between sculpt and result (for example 99th percentile under 0.5% of height). If it fails, retry with 3 to 5 seeds and keep the best.
7. Automatic output does not place face loops for deformation (no tool here is documented to do so), so animated faces and hands still need a fitted template mesh or hand retopology.
8. For Blender skills, calling GPL tools as separate optional programs is simpler than bundling them. Not legal advice.

### Gaps
- No run was done to confirm the mode, small-scale or border-sharp findings.
- No independent benchmark of all these tools on character sculpts was found. "Thin parts" is not covered by the QuadriFlow text I could reach.
- The 5.2 and 5.3 release notes could only be seen in part.
- Whether Quad Remesher can be driven in background mode was not verified.

## 2. Face budgets actually used

### Takeaway
Published console hero characters cluster at **35,000 to 120,000 triangles or polygons**, with the head taking a very large share (40% for Kratos 2018, about 38% for a MetaHuman). Per-part numbers for hair and clothes are rarely published by studios.

### Cited Findings

| Character | Figure | Strength |
|---|---|---|
| Kratos, God of War 2018 (Santa Monica) | 80,000 polygons total, **32,000 in the face**, over 140 textures | Official blog [IDX] [PlayStation Blog](https://blog.playstation.com/2019/12/16/the-polygonal-evolution-of-5-iconic-playstation-characters/) |
| Kratos, God of War 3 | 64,000 total, 5,700 face | Same source |
| Hunt: Showdown hunters (Crytek) | LOD0 35,000 to 70,000 triangles; LOD3 5,000 to 8,000 | Official docs [IDX] [CRYENGINE](https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/23307976) |
| Marius, Ryse (Crytek) | 85,000 final, cut from about 150,000 at E3; Crytek's head said 85k with better shading looked better | Press quoting Crytek [FORUM] [DualShockers](https://www.dualshockers.com/ryses-armor-compared-between-130-million-polygons-per-character-and-the-final-85000-on-xbox-one/) |
| The Order: 1886 mains | Over 100,000 polygons (pre-release) | Press [FORUM] [Wccftech](https://wccftech.com/order-1886-polygon-count-100k-character-ryses-marius/amp/) |
| inFAMOUS Second Son | Up to 120,000 polygons per character | Press citing a GDC 2014 talk [FORUM] [Gameranx](https://gameranx.com/updates/id/21382/article/infamous-second-son-used-120-000-polygons-per-character/) |
| MetaHuman LOD0 (UE 5.6) | 124,910 triangles: body about 60,800, head about 48,000, teeth about 8,350, each eye 1,536, lashes about 1,722 | One developer's own notes on Epic's community site, some marked uncertain [IDX] [notebook](https://dev.epicgames.com/community/learning/tutorials/B3Yy/metahuman-living-notebook-ue5-6) |
| Roblox avatar body | 10,742 triangles max: head 4,000, torso 1,750, each limb 1,248 | Official [SRC] [creator docs](https://raw.githubusercontent.com/Roblox/creator-docs/main/content/en-us/avatar/character-bodies/specifications.md) |
| Ready Player Me hero | 30,000 triangles max | Official [IDX] [docs](https://docs.readyplayer.me/ready-player-me/customizing-guides/create-hero-characters) |

- *Hair:* Epic's hair card example uses 2,000 triangles for one card group at LOD0 and 1,000 at LOD1, and advises fixing the triangle target first. [IDX] — [Epic hair cards](https://dev.epicgames.com/documentation/unreal-engine/creating-hair-cards-and-lods-using-hair-card-generator). A claim of about 100,000 triangles for Aloy's hair in Horizon Zero Dawn is disputed in the same thread. [FORUM] — [Unreal forum](https://forums.unrealengine.com/t/is-200k-triangles-per-character-too-much/122336)
- *LOD steps:* CRYENGINE advises roughly halving triangles per level. [IDX] — [CRYENGINE LODs](https://docs.cryengine.com/display/CEMANUAL/LODs)
- *Film:* studio polygon counts were not found. Film-style base meshes on sale run about 11,800 to 21,000 quads before subdivision ([FORUM] shop listing, [CGTrader](https://www.cgtrader.com/3d-models/character/man/superhero-base-mesh); exact listing match not verified). DNEG textured 11 Jaegers for Pacific Rim: Uprising at 4K per tile over their whole tile range ([IDX] [Adobe](https://www.adobe.com/products/substance3d/magazine/texturing-hero-assets-on-the-movie-pacific-rim-uprising-with-dneg.html)), reported as over 1,000 tiles ([IDX] [80.lv](https://80.lv/articles/pacific-rim-uprising-s-jaegers-had-over-1000-udims-at-4k/)).

### Inferences
- Default tiers in **triangles** (quads are about half): light 10k to 15k; standard 30k to 50k; console hero 70k to 120k. For renders in Blender, use a 10k to 25k quad cage plus subdivision and displacement.
- Default split for a clothed hero: head and neck 30 to 40%, hair 10 to 25%, clothes and gear 25 to 40%, body and hands 10 to 20%, eyes and teeth 3 to 8%. Only the head and eye shares are anchored in the data above; the others are my estimate.
- Report budgets in triangles after triangulating, because press figures mix "polygons" and "triangles".
- Hidden body under clothes should be removed or left out of the budget (common practice, not sourced here).

### Gaps
- No studio-published split across hair, eyes and clothes. No Naughty Dog, Guerrilla or Epic (Paragon, Fortnite) official count could be confirmed.
- No reliable hero-**prop** or weapon budget was found; only a forum guess of 10,000 to 15,000 triangles for an Overwatch weapon ([FORUM] [Unreal forum](https://forums.unrealengine.com/t/polygons-pr-character/1652695.md)).

## 3. High-to-low baking

### Takeaway
All sources agree on four rules: split UVs at every hard edge, triangulate before baking, use MikkTSpace at both ends, and isolate parts by name. In Blender, a script must also set `use_cage=True`, pass every option, and test for missed rays, because Blender paints misses as a clean-looking flat normal.

### Cited Findings

**Rays and cage**
- With a cage, Blender's rays follow smoothed normals and leave no gaps at hard edges. Without it, rays follow the split normals (or the flat face normal), which opens gaps at hard edges. [SRC] — [render/bake.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/render/intern/bake.cc), [object_bake_api.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_bake_api.cc)
- `cage_extrusion` moves ray starts outward along that normal. `max_ray_distance=0` means **no limit**, so rays can hit the far side or a neighbour. [SRC] — [render/bake.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/render/intern/bake.cc)
- Conflict: the manual says ray distance is only available without a cage ([IDX] [5.3 manual](https://docs.blender.org/manual/en/latest/render/cycles/baking.html)), but the 5.3 code applies it in both cases and shows it in both. [SRC] — [Cycles ui.py](https://raw.githubusercontent.com/blender/blender/main/intern/cycles/blender/addon/ui.py)
- A custom cage object must match the low mesh in face and corner count or the bake stops. [SRC] — [object_bake_api.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_bake_api.cc)
- **Silent miss:** a pixel whose ray hits nothing is written as flat normal (0.5, 0.5, 1.0) and treated as empty, so the margin step can fill it from its neighbours. No warning is given. [SRC] — [render/bake.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/render/intern/bake.cc)
- Marmoset: extend the cage only far enough to cover the highest points of the high mesh; a cage that is too large causes trouble at overlaps and tight corners. Smoothed cage recommended for most work. [IDX] — [Marmoset tutorial](https://marmoset.co/posts/toolbag-baking-tutorial/), [cage docs](https://docs.marmoset.co/docs/cage/)
- Substance: front and rear distances are relative to the bounding box unless that option is off, and are ignored when a cage file is used. "Average normals" plays the smoothed-cage role. [IDX] — [Adobe common parameters](https://helpx.adobe.com/substance-3d-bake/bakers-settings/common-parameters.html)

**Hard edges and UV splits**
- Marmoset: a hard edge without a UV split makes a seam artefact. Polycount wiki: split UVs at every hard edge. [IDX] — [Marmoset](https://marmoset.co/posts/toolbag-baking-tutorial/), [Polycount](http://wiki.polycount.com/wiki/Texture_Baking)
- The reverse is optional: a UV seam need not be hard. Marmoset says it helps hard-surface assets (holds up better at low resolution, mip levels and LODs); Polycount users disagree on making it a rule. [IDX] — [Marmoset](https://marmoset.co/posts/toolbag-baking-tutorial/), [Polycount thread](https://polycount.com/discussion/145681/)
- Substance Painter has a display that highlights hard edges lacking a UV seam. [IDX] — [Adobe](https://helpx.adobe.com/substance-3d-painter/baking/baking-visualization-settings.html)

**Triangulate first**
- Marmoset: untriangulated quads are split differently by different programs and give X-shaped shading errors. Adobe: a mismatch gives black artefacts. [IDX] — [Marmoset tips](https://docs.marmoset.co/docs/tips-tricks/), [Adobe](https://substance3d.adobe.com/documentation/bake/triangulating-before-baking-159451841.html)
- Blender computes tangents on a quad as a quad, not as two triangles, while glTF stores triangles only. [SRC] — [mesh_tangent.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenkernel/intern/mesh_tangent.cc), [Khronos guidelines](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)
- Bakes evaluate modifiers at **render** settings, so a leftover Subdivision modifier on the low mesh changes the target. [SRC] — [object_bake_api.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_bake_api.cc)

**Match by name or explode**
- Substance: matching is off by default ("Always"); switch to "By Mesh Name", suffixes `_low` and `_high`, case sensitive. AO has its own "Self Occlusion" name filter, meant to replace exploding. [IDX] — [matching by name](https://experienceleague.adobe.com/en/docs/substance-3d/bakers/features/matching-by-name), [AO baker](https://experienceleague.adobe.com/en/docs/substance-3d/bakers/bakers-settings/ambient-occlusion-from-mesh)
- Marmoset: same suffixes, not case sensitive; `Name_high_bolt` joins group `Name`. Groups ignore each other. AO can cross groups, with an exclude option for moving or swappable parts. [IDX] — [Quick Loader handbook](https://marmoset.co/posts/the-toolbag-baking-texturing-and-rendering-handbook/), [5.02 notes](https://marmoset.co/posts/marmoset-toolbag-5-02-available-now/)
- Blender has no name matching: rays only test the selected objects against the active one. [SRC] — [object_bake_api.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_bake_api.cc)

**Margin**
- Polycount minimums: **256 = 2 px, 512 = 4, 1024 = 8, 2048 = 16**; best is to fill all empty space. [IDX] — [Polycount edge padding](http://wiki.polycount.com/wiki/Edge_padding). A user adds that the gap between islands should be twice the padding. [FORUM] — [Polycount](https://polycount.com/discussion/191707/padding)
- Substance offers unlimited dilation. [IDX] — [Adobe padding](https://helpx.adobe.com/substance-3d-painter/technical-support/workflow-issues/export-issues/texture-dilation-or-padding.html)
- Blender's default is 16 px at any size, type "Adjacent Faces"; for tangent normals and UV passes it always uses "Extend". [SRC] — [DNA_scene_types.h v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/makesdna/DNA_scene_types.h), [object_bake_api.cc v5.3.0](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/object/object_bake_api.cc)

**Bit depth**
- Marmoset: 8-bit normals can band; dithering hides it with slight noise and is on by default; 16-bit is smoother, though many renderers need 8-bit. It uses 16-bit for displacement. [IDX] — [Marmoset tutorial](https://marmoset.co/posts/toolbag-baking-tutorial/), [displacement guide](https://marmoset.co/posts/enhancing-realism-with-displacement-materials-in-marmoset-toolbag/)
- Blender snaps nearly flat pixels to 128 in 8-bit normal bakes to avoid visible dents, and skips this for float images (which includes 16-bit formats). [SRC] — [object_bake_api.cc](https://raw.githubusercontent.com/blender/blender/main/source/blender/editors/object/object_bake_api.cc)

**Tangent space and green channel**
- Blender uses MikkTSpace. [SRC] — [mesh_tangent.cc](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenkernel/intern/mesh_tangent.cc). glTF names it as the default when tangents are missing. [SRC] — [glTF 2.0](https://raw.githubusercontent.com/KhronosGroup/glTF/main/specification/2.0/Specification.adoc). Unity defaults to it. [IDX] — [Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/FBXImporter-Model.html). Marmoset recommends it for Unity and Unreal. [IDX] — [tips](https://docs.marmoset.co/docs/tips-tricks/)
- Substance: "compute tangent space per fragment" on for Unreal, Blender and Unity HDRP; off for xNormal and Unity 5.3+ standard. [IDX] — [Adobe tangent space](https://helpx.adobe.com/substance-3d-bake/features/tangent-space.html)
- Green up (OpenGL): Blender and Unity. [IDX] — [Blender](https://docs.blender.org/manual/en/latest/render/shader_nodes/displacement/normal_map.html), [Unity](https://docs.unity3d.com/2022.3/Documentation/Manual/StandardShaderMaterialParameterNormalMap.html). glTF maps green 0 to 1 onto Y -1 to +1. [SRC] — [glTF 2.0](https://raw.githubusercontent.com/KhronosGroup/glTF/main/specification/2.0/Specification.adoc). Green down (DirectX): Unreal, by user consensus; Epic's own page not reached. [FORUM] — [Unreal forum](https://forums.unrealengine.com/t/opengl-or-directx-for-normal-maps/1931367.md)
- In Blender, bake for DirectX with `normal_g='NEG_Y'`. [SRC] — [rna_scene.cc](https://raw.githubusercontent.com/blender/blender/main/source/blender/makesrna/intern/rna_scene.cc). Displaying a DirectX map directly with the Normal Map node's `convention` setting works in **5.1 and later, not 5.0**. [SRC] — [v5.0.0](https://raw.githubusercontent.com/blender/blender/v5.0.0/source/blender/nodes/shader/nodes/node_shader_normal_map.cc), [v5.1.0](https://raw.githubusercontent.com/blender/blender/v5.1.0/source/blender/nodes/shader/nodes/node_shader_normal_map.cc)

**AO samples and distance**
- Substance: 64 secondary rays by default; at least 128 with 2x2 anti-aliasing suggested for quality against speed; max occluder distance 0.1. [IDX] — [AO baker](https://experienceleague.adobe.com/en/docs/substance-3d/bakers/bakers-settings/ambient-occlusion-from-mesh), [performance guide](https://helpx.adobe.com/substance-3d-bake/guides/performances-and-optimizations.html)
- Blender has no bake-specific sample count; the scene default is 4096. AO reach comes from the World's ambient occlusion distance, default **10 units**. [SRC] — [Cycles properties.py](https://raw.githubusercontent.com/blender/blender/main/intern/cycles/blender/addon/properties.py), [DNA_world_types.h](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/makesdna/DNA_world_types.h), [Cycles shader.cpp](https://raw.githubusercontent.com/blender/blender/v5.3.0/intern/cycles/blender/shader.cpp)

### Inferences
Suggested defaults:

| Setting | Default | Basis |
|---|---|---|
| `use_cage` | True | Source |
| `cage_extrusion` | 1.2 × the largest outward distance from low to high, measured per part; fall back to 1 to 2% of part size | Marmoset rule, my numbers |
| `max_ray_distance` | 2 to 3 × extrusion, never 0 | Mine |
| Margin | size / 128 minimum, size / 64 comfortable (2048 = 16 or 32; 4096 = 32 or 64) | Polycount, extended to 4096 |
| Normal map | bake to float, save 16-bit master; dithered 8-bit copy for delivery | Marmoset |
| Data maps | Non-Color, linear | glTF |
| AO | 128 to 256 samples; distance 5 to 10% of height for shading AO, 0.5 to 1% for cavity | Substance, my scaling |

Checks to automate:
1. Every sharp edge is also a UV island border. Count failures; must be 0.
2. Low mesh is all triangles, and no geometry-changing modifier is left on it.
3. **Miss test:** give the high mesh a white emission material, bake `EMIT` with margin 0, and count pixels inside UV islands that are not white. Over 0.1% should block; print where they are.
4. **Wrong-part test:** give each high part a flat ID colour, bake once, and count pixels whose colour differs from the expected part.
5. Normal map: blue above 0.5 nearly everywhere (glTF says values at or below 0.5 should not occur), mean near (0.5, 0.5, >0.8). Then compare a render of low + map with the high mesh.
6. Green-channel test: bake one known raised bump; its upper side must be brighter in green for OpenGL.
7. Pass **every** bake option. The operator fills unset ones from the scene's saved bake settings (source).
8. Match by name in Blender by looping over pairs. For normals this replaces exploding. For AO, hide other parts from render when they move or can be removed, and keep them visible when they are fixed.

Against the current repo (`/home/user/blender-art-skills/skills/blender-textures/scripts/uv_bake.py`, `bake_set`): it does not set `use_cage`; takes one high object; uses 16 AO samples; never sets AO distance; does not triangulate or test for misses. Its size // 64 margin and 16-bit normal map fit the evidence.

### Gaps
- No vendor gives a percentage for cage size; all say "just enough". Marmoset's and Substance's default distances were not confirmed.
- Epic's own text on MikkTSpace and the green channel was not reached.
- No source for padding at 4096 or 8192; the scaling above is an extension.

## 4. UV practice for hero assets

### Takeaway
Bake with no overlap in the 0 to 1 square. Common density is 10.24 px/cm, and 20.48 px/cm for close-up heroes. Use "Fraction" margins in Blender, because only that method maps to pixels.

### Cited Findings
- *Overlap:* Khronos says generally avoid it, except for repeated logos or decals; unique textures stay within 0 to 1, which matters for AO. [SRC] — [Khronos guidelines](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md). NVIDIA SimReady: no overlapping shells, minimum 512 px/m. [IDX] — [NVIDIA](https://docs.omniverse.nvidia.com/simready/latest/simready-asset-creation/uv-best-practices.html). Adobe staff call overlap unsupported in Painter. [FORUM] — [Adobe community](https://community.adobe.com/bug-reports-58/world-space-normal-bake-issue-1554622) (page match not verified)
- *Mirrored halves:* Autodesk says move the second half out of the 0 to 1 square while baking. [IDX] — [Maya LT](https://help.autodesk.com/cloudhelp/2017/ENU/MayaLT/files/GUID-A8BE0CCD-C144-4822-853E-EDA45FE392BD.htm)
- *Texel density:* most modern games target 10.24 to 20.48 px/cm, perhaps more for heroes. [FORUM] — [Polycount](https://polycount.com/discussion/comment/2802620). Maxon's examples: 5.12 for third person, 10.24 for first person. [IDX] — [Maxon](https://help.maxon.net/c4d/en-us/Content/html/Texel_Density.html). CRYENGINE says raise it for main characters and cutscene assets. [IDX] — [CRYENGINE](https://cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/52199429)
- *Packing in Blender:* "Scaled" (default) has no direct link to texture size. "Fraction" does: 1/1024 on a 1024 map gives each island 1 px and keeps islands 2 px apart. Fraction is slower (about 10 times, says the code). [IDX] [5.3 manual](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/uv.html), [SRC] [uv_pack.cc](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/geometry/intern/uv_pack.cc)
- Blender defaults are too small for baking: pack margin 0.001, Smart UV Project island margin **0.0**. [SRC] — [uvedit_unwrap_ops.cc](https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/editors/uvedit/uvedit_unwrap_ops.cc)
- *UDIM or one square:* film evidence is one 4K map per tile across many tiles (DNEG, section 2). Khronos targets one 0 to 1 square, and advises against a second UV set because support varies. [SRC] — [Khronos](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)

### Inferences
- Pack with `margin_method='FRACTION'`, `margin = padding_px / size` (16 / 2048 = 0.0078), giving a 32 px gap at 2K.
- Worked size: a 1.8 m human has roughly 1.8 m² of skin. At 10.24 px/cm that is about 1.9 million pixels; at 70% use, one 2048 map (4.2 million) holds it with room. At 20.48 px/cm it is about 7.5 million, so one 4096 map, or split sets for head, body and clothes.
- Default for game or web: separate 0 to 1 materials (head, body, hair, clothes). Use UDIM only for renders, since engine support differs.
- Checks: overlap under 0.1% for baked parts; smallest gap in pixels at least 2 × padding; density within ±20% across islands except a deliberate boost (up to 2 times) on the face; flipped islands reported.

### Gaps
- No studio-published density for a named hero character. Naughty Dog artists only say "as much as possible" ([IDX] [80.lv](https://80.lv/articles/how-naughty-dog-created-the-immersive-world-of-the-last-of-us-part-ii)).
- The Khronos full UV chapter with padding numbers was not reached.

## 5. AO: multiply, keep separate, or use as a mask?

### Takeaway
Keep it separate. glTF, Unity, Epic and Marmoset all treat AO as an input for indirect light only. The one accepted exception is a **cavity** map (very short range), which Epic itself multiplies into base colour and specular.

### Cited Findings
- **Khronos glTF:** occlusion affects indirect light only; "direct lighting is not affected". Red channel, linear, 0 = occluded. Path tracers should ignore it. Red may share one texture with roughness (green) and metallic (blue). [SRC] — [glTF 2.0](https://raw.githubusercontent.com/KhronosGroup/glTF/main/specification/2.0/Specification.adoc)
- **Unity HDRP:** AO goes in the **green** channel of the mask map (metallic is red). It darkens indirect light and also reduces reflections in corners. [SRC] [HDRP docs](https://raw.githubusercontent.com/Unity-Technologies/Graphics/master/Packages/com.unity.render-pipelines.high-definition/Documentation~/Ambient-Occlusion.md), [IDX] [Lit shader](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@14.0/manual/Lit-Shader.html)
- **Epic:** the AO input simulates self-shadowing in crevices and is ignored with Movable lights. [IDX] — [Material inputs](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine). Lumen can use it on characters with extra setup. [IDX] — [Lumen](https://dev.epicgames.com/documentation/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine)
- **Epic on cavity:** a cavity map is an AO map with very short trace distance. `BaseColor = Cavity * OldBaseColor`, `Specular = Cavity * 0.5`. [IDX] — [Physically based materials](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine)
- **Marmoset:** remove baked light from albedo; put AO and cavity in their own textures. AO blocks only ambient diffuse light, and should not be multiplied onto specular or gloss. A cavity map holds only the recessed parts. [IDX] — [PBR texture conversion](https://marmoset.co/posts/pbr-texture-conversion/)
- Moving parts make baked AO wrong. [SRC] — [Khronos](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)

### Inferences
- Default: never multiply wide AO into base colour. Write AO to its own file and to the red channel of the packed map.
- In Cycles renders, leave AO unconnected: light is already traced, so it would darken twice.
- Allow a cavity multiply at low strength (suggest 10 to 30%), and use AO as a *mask* to drive dirt, roughness and hue shifts.
- Stylised or unlit looks are an art choice: allow baked shading, but make it an explicit option.
- Check: correlation between base colour brightness and AO. A strong positive link (suggest over 0.5) on a "PBR" asset is a warning.

### Gaps
- No Epic sentence saying "do not multiply AO into base colour" was found; that comes from Marmoset and from how the engines define the input.

## 6. Roughness variation

### Takeaway
There is wide agreement that a flat roughness value looks fake, but **no authoritative number for how much variation to use**. Any threshold in a script is our own choice and should say so.

### Cited Findings
- Epic: start skin at a constant roughness of about **0.4**, then adjust for distance, age and wetness. [IDX] — [Epic skin guide](https://dev.epicgames.com/documentation/unreal-engine/creating-human-skin-in-unreal-engine)
- Roblox reference values: leather 0.62, fur 0.75, brass zip 0.25. [IDX] — [Roblox](https://create.roblox.com/docs/art/modeling/material-reference)
- One guide puts skin, leather and painted walls at 0.3 to 0.7 ([FORUM] [Tripo](https://www.tripo3d.ai/blog/roughness-map)). A Polycount user starts very rough surfaces at 200 to 255 of 255 and smooth ones at 50 to 100 ([FORUM] [Polycount](https://polycount.com/discussion/comment/2570403/)).
- Epic: roughness maps are often used to add scuffs and smudges. [IDX] — [Epic PBR](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine)
- Wear should follow logic (touch points, exposed edges, recessed grime), not cover everything evenly. [FORUM] — [World of Level Design](https://worldofleveldesign.com/categories/substance/painter/roughness-variation.php) (source match not verified)
- Substance shaders use roughness directly, with no remapping. [IDX] — [Adobe PBR guide 2](https://www.adobe.com/learn/substance-3d-designer/web/the-pbr-guide-part-2)
- Useful companion limits from the same guide: base colour not darker than sRGB 30 (tolerant) or 50 (strict) except raw metal; metal reflectance 180 to 255 sRGB; common non-metals 4% reflectance. [IDX] — [Adobe PBR guide 2](https://www.adobe.com/learn/substance-3d-designer/web/the-pbr-guide-part-2)

### Inferences
Suggested measures **per material region**, inside UV islands only (all numbers mine; calibrate on good assets):
- Range between 5th and 95th percentile: under 0.03 = flat (warn); 0.08 to 0.25 = normal; over 0.4 = noisy, or two materials mixed.
- Two scales: broad variation (wear, oil) should hold more of the change than fine noise. Blur by about 2% of the map width and check that at least a third of the spread remains.
- Mean should sit in the band for that material; neighbouring materials should differ by at least 0.1 so they read apart in highlights.
- Warn if roughness is just a copy of base colour (correlation above 0.9).
- Skin starting point: 0.4 average, nose and forehead 0.05 to 0.10 lower, cheeks and neck a little higher.

### Gaps
- No measured spread from a studio or vendor. Measuring CC0 sets (Poly Haven, ambientCG) would give real percentiles; not done here.

## 7. Naming and material IDs for segmented assets

### Takeaway
Use Epic's asset prefixes for files, `_low` / `_high` pairs for baking, and flat ID colours assigned per material for masks. There is no cross-industry standard for naming character parts.

### Cited Findings
- Epic's pattern: `[TypePrefix]_[AssetName]_[Descriptor]_[Variant]`, with `SK_` skeletal mesh, `SM_` static mesh, `M_` material, `MI_` material instance, `T_` texture. [IDX] — [Epic naming](https://dev.epicgames.com/documentation/unreal-engine/recommended-asset-naming-conventions-in-unreal-engine-projects)
- Suffixes `_D`, `_N`, `_ORM` (occlusion, roughness, metallic) come from a community tutorial, not Epic's official table. [IDX] — [tutorial](https://dev.epicgames.com/community/learning/tutorials/k8E08/production-workflow-for-archviz-in-unreal-engine-organizing-a-studio-project)
- Bake pairs: `Name_low`, `Name_high`, extras as `Name_high_bolt` (Marmoset). Substance is case sensitive, so keep it lower case. Sources in section 3.
- Roblox requires exact part names ending in `_Geo`: `Head_Geo`, `UpperTorso_Geo`, `LeftHand_Geo` and so on, 15 parts, each closed. [SRC] — [Roblox](https://raw.githubusercontent.com/Roblox/creator-docs/main/content/en-us/avatar/character-bodies/specifications.md)
- NVIDIA SimReady: pick one style (camelCase or snake_case), no special characters; examples use `mesh_` and `material_`. [IDX] — [NVIDIA](https://nvidia.github.io/simready-foundation/latest/rules_and_reqs/core/naming_paths/capability-naming_paths.html)
- Substance ID maps can come from vertex colour, material colour, mesh ID or polygroup; vertex colour fails if the high mesh has none. [IDX] — [colour map baker](https://helpx.adobe.com/substance-3d-bake/bakers-settings/color-map-from-mesh.html), [failure page](https://helpx.adobe.com/substance-3d-bake/common-issues/baking-failed-with-color-map-from-mesh.html)
- glTF export splits a vertex that carries more than one normal, UV or material, so extra material slots add vertices. [SRC] — [Khronos](https://raw.githubusercontent.com/KhronosGroup/3DC-Asset-Creation/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)

### Inferences
- Default object name: `asset_part_side_low` / `_high`, for example `mira_glove_L_low`. Strip Blender's `.001` endings before export; they break name matching.
- Default ID map: evenly spaced hues at full brightness, one per material, baked as `EMIT` to a Non-Color 8-bit PNG with **no anti-aliasing and 1 sample**, so masks can be selected by exact value. Save a JSON file with colour to material name.
- Checks: every `_low` has a `_high` and the reverse; names unique ignoring case; ASCII only; no empty or unused material slots; ID colours at least 20/255 apart; packed-map order recorded (glTF and Unreal ORM: red occlusion, green roughness, blue metallic; Unity HDRP differs).

### Gaps
- No published naming rules from a named film studio were found.
- Epic's guidance on naming material slots was not found.
