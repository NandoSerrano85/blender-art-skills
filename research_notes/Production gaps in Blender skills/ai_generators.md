# AI 3D generators and measurable "production standard" (state: 30 December 2026)

**How the evidence was read.** This session's network did not allow `developers.tripo3d.ai`, `docs.comfy.org` and most other sites, so those pages could not be opened directly. Reddit is closed to the search tool. Each finding carries one of these tags:

- **[file]** = I opened the original file (Tripo's own SDK, CLI and MCP packages, licence texts, GitHub READMEs).
- **[vendor, extract]** = vendor's own page, seen only as text returned by the search tool. Wording is second hand; check before quoting.
- **[paper, extract]** = arXiv or journal page, seen the same way. Numbers not checked against the PDF tables.
- **[test, extract]** = measured by a third party, small sample, seen the same way. Several of these parties also sell access to the models.

No service was signed up for, called or paid.

---

## 1. Tripo models, versions, limits, textures, parts, rigging, API parameters

### Takeaway
Tripo has two families: H (dense triangles; H3.5 is still a public Preview) and P (low-poly; P2 is the P model with native quads; H3.1/H3.0 can also return quads). The most useful finding for this team is that "quads" and "clean light" are options, not guarantees: quads only survive in FBX, and light removal is off unless asked for in the most common call.

### Cited Findings

**Model table (from Tripo's own CLI 0.11.6, published 10 Dec 2026, "full parameter reference from the official API docs") [file]** — [tripo-cli package, skill/commands/generate.md](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)

| Name | Dated ID | Status | Triangles | Quads | Not supported |
|---|---|---|---|---|---|
| H3.5 | `v3.5-20261108` | Preview | up to 2M; 5M with `geometry_quality=detailed` | no | `quad`, `smart_low_poly` |
| H3.1 | `v3.1-20260211` | GA | see next bullets | via `quad=true` | – |
| H3.0 | `v3.0-20250812` | Legacy | – | via `quad=true` | – |
| P2 | `P2-20260801` | GA (2026-08) | 48–50,000 | 48–25,000 | `smart_low_poly`, `generate_parts`, `geometry_quality` |
| P1 | `P1-20260311` | GA | 50–20,000 | no | `quad`, `smart_low_poly`, `generate_parts`, `geometry_quality` |
| H2.5 | `v2.5-20250123` | retired, rejected | | | |

- H3.1 cap is 1,500,000 faces, 2,000,000 with detailed geometry; with `smart_low_poly=true` on H3.1/H3.0 the range is 500–20,000 triangles or 500–10,000 quads [vendor, extract] — [Tripo H3.1 page](https://developers.tripo3d.ai/en/models/v3-1). The smart low-poly range is confirmed in the CLI [file] — [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)
- Dates for H3.5: Studio preview 25 Nov 2026, press release 8 Dec 2026, API preview post 9 Dec 2026 [vendor, extract] — [PR Newswire](https://www.prnewswire.com/news-releases/tripo-ai-introduces-h3-5--a-print-ready-true-fidelity-frontier-3d-native-foundation-model-302958826.html), [Tripo blog](https://developers.tripo3d.ai/en/blog/h35-preview-launch). The page still says parameters and price may change before general availability — [H3.5 Preview page](https://developers.tripo3d.ai/en/docs/h35-model)
- P2: a preview in August 2026, then an official launch that added several versions per prompt and Mesh Edit [vendor, extract] — [Tripo P2.0 post](https://www.tripo3d.ai/blog/tripo-p2-0-preview). P1 dates from March 2026 by its ID; I found no separate dated announcement of that API build.
- Speed as Tripo states it: P2 10–40 s; P1 about 2 s "but lower quality" [vendor claim, extract] — [Models & Versions](https://developers.tripo3d.ai/en/docs/models-and-versions)
- `face_limit` is a target, not a hard cap: a reseller's reference says results can contain more faces than requested, and quad output arrives as FBX [reseller, extract] — [3D AI Studio P2 API](https://www.3daistudio.com/Platform/API/Documentation/3d-generation/tripo-p2). With no limit set, H3.5 returned 0.7–2 million faces in another reseller's examples — [Runware](https://runware.ai/docs/models/tripo-v3-5/guides/geometry-quality)
- **Quads force FBX**: "quads cannot live in GLB"; quad + GLTF is rejected [file] — [tripo-cli generate.md and common-errors.md](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)

**Separate mesh tools [file]** — [tripo-cli process.md](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)
- Retopology (`decimate`): v1.0 (basic; up to 2,000,000 tri / 150,000 quad), v2.0 (API default) and v3.0: 500–20,000 tri / 500–10,000 quad; textures are baked to the low-poly by default.
- A newer retopology v4.0 exists. Tripo's Studio MCP rules list `P-v4.0-20261209`, default 10,000 faces [file] — [credit-rules.md](https://raw.githubusercontent.com/Tripo-Developer/Tripo-Studio-MCP/main/skills/tripo-studio-mcp/references/credit-rules.md); the API price page lists v4.0 at $0.35 (tri) / $0.40 (quad) [vendor, extract] — [Pricing](https://developers.tripo3d.ai/en/pricing). The CLI (10 Dec) and SDK do **not** know v4.0 yet, so an adapter must not assume they accept it.
- Smart UV: re-unwraps and remaps textures, rig and animation; input at most 80,000 triangle equivalents (a quad counts as two); larger input fails at run time. Decimate v3.0 can unwrap in the same task.
- Part segmentation: model `v2.0-20260430`, granularity `simple/balanced/detailed`, `split_by_connectivity` default true, optional `ref_image`. `complete` then closes parts (`ai_completion` or `quick_cap`). Tripo's own recipe for "fix holes / make watertight" is segment → complete → convert.
- `generate_parts=true` works only with texture and PBR off; with `quad=true` the parts still come back as triangles.
- Convert: GLTF, USDZ, FBX, OBJ, STL, 3MF; `texture_size` default 4096, `texture_format` default JPEG, `force_symmetry` (quad only), `pivot_to_center_bottom` default false, `fbx_preset` blender/3dsmax/mixamo/bake_scale.

**Textures and maps**
- Tiers: `fast`, `standard`, `detailed`, `extreme` (8K) [file] — [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz). Tripo's Studio MCP rules name the paid tiers 2K, 4K and 8K [file] — [credit-rules.md](https://raw.githubusercontent.com/Tripo-Developer/Tripo-Studio-MCP/main/skills/tripo-studio-mcp/references/credit-rules.md)
- Pixel sizes actually returned, per reseller Runware: fast/standard 2048, detailed 4096, extreme 8192 for colour **while the material maps stay at 4096** [test, extract] — [Runware texture guide](https://runware.ai/docs/models/tripo-v3-5/guides/texture-quality)
- PBR maps: base colour, metallic, roughness, normal [vendor, extract] — [H-series image-to-model](https://developers.tripo3d.ai/en/docs/generation-image-to-model/standard). No AO, height, emission or opacity map is listed in what I saw.
- `pbr` default is `true` in the API but the CLI sends `false` unless asked [file] — [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz). The same prompt therefore gives different maps by route.
- The texture default moved from v3.0 to v3.5 on 16 Nov 2026 [vendor, extract] — [Changelog](https://developers.tripo3d.ai/en/docs/changelog). An `S-v1.0-20261209` texture model, `standard` only, appears on the P- and H-series pages [vendor, extract] — [P-series page](https://developers.tripo3d.ai/en/docs/generation-image-to-model/p)

**Rigging and pose [file unless marked]** — [tripo-cli process.md](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz), [SDK docs/API.md](https://raw.githubusercontent.com/Tripo-Developer/tripo-python-sdk/master/docs/API.md)
- Rig versions: `v1.0-20240301` (biped only), `v2.5-20260210`, `v3.0-20260909`. Types: biped, quadruped, hexapod, octopod, avian, serpentine, aquatic, others.
- Skeleton naming for bipeds: tripo, mixamo, actorcore, unity, unreal, vrm. The CLI says the last four need v3.0; the SDK says unity/unreal/vrm also work with v2.5 and actorcore with all. **Conflict between two official Tripo files.**
- Measured by Tripo's SDK team on 15 Oct 2026: v3.0 takes humanoid presets but **not** quadruped/hexapod/octopod presets; v2.5 is the reverse. The CLI defaults quadrupeds to v2.5.
- Presets: 11 biped presets on newer rigs, 90+ on v1.0; at most 5 animations per task; avian and "others" have none.
- `rig-check` returns `riggable` and a type; Tripo advises running it before paying for a rig.
- Pose: a `t_pose` template exists only for the **image** step; there is no pose parameter on the 3D call. The character guide recommends a natural standing pose or A-pose [vendor, extract] — [character path](https://developers.tripo3d.ai/en/docs/paths/char)
- Auto-rig input limit 100k faces and 150 MB [vendor, extract] — [Introduction](https://developers.tripo3d.ai/en/docs/introduction)

**API behaviour that matters to an adapter [file]** — [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz), [SDK changelog](https://raw.githubusercontent.com/Tripo-Developer/tripo-python-sdk/master/CHANGELOG.md)
- API v2 shut down 31 Oct 2026; SDK 0.x stopped working. SDK 1.0.1 is current ([PyPI](https://pypi.org/project/tripo3d/), uploaded 30 Nov 2026).
- `auto_size` (metres) defaults to **false**. Forward axis defaults to **+x**. `export_orientation` is not inherited: later steps report `success` but return a wrongly turned model. Set it on the last convert step only.
- Imports return `normalize_scale`; divide by it to get the original size back.
- Seeds (`model_seed`, `image_seed`, `texture_seed`) can be stored for repeatability.
- Task creation is never retried, because the job may already be billed. Result links expire in about 5 minutes. Files are deleted after 7 days since 1 Dec 2026 [vendor, extract] — [retention post](https://developers.tripo3d.ai/en/blog/asset-retention-policy)
- GLBs may use `EXT_meshopt_compression`; Tripo tells users to decode with glTF Transform if Blender cannot import them — [delivery.md](https://raw.githubusercontent.com/Tripo-Developer/Tripo-Studio-MCP/main/skills/tripo-studio-mcp/references/delivery.md)

**Tripo's own scenario budgets (a vendor's idea of "production") [file]** — [tripo-cli dist/knowledge/scenarios.js](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz)

| Preset | Faces | Texture | Delivery |
|---|---|---|---|
| Mobile game | 15,000 | 2K | FBX, GLB |
| PC/console | adaptive | detailed (4K) | FBX, GLTF |
| Film | quads, adaptive | detailed (4K) | FBX quad |
| AR/web | 20,000 | standard (2K) | GLB, USDZ |
| Print | adaptive, no texture | – | STL, flattened base |

**Comparison with other generators**

| Product | Newest version found | Faces | Texture | Source and level |
|---|---|---|---|---|
| Meshy | `meshy-7.5` (3D), `meshy-7` (texture); `meshy-6` retires 28 Jan 2027. Smart topology `meshy-t2.5` 100–30,000, triangles only; quads only in `meshy-t3-preview` | as listed | to 8K; colour, metallic, roughness, normal, emission | [vendor, extract] [Changelog](https://docs.meshy.ai/en/api/changelog), [API v2](https://docs.meshy.ai/en/api/v2/image-to-3d) |
| Rodin | Gen-2.5 | raw 20k/60k/500k/1M, up to 10M on "Extreme-High"; quad 4k/8k/18k/50k | "up to 12K" with HighPack (claim) | [vendor, extract] [Hyper3D docs](https://docs.hyper3d.ai/en/api-specification/rodin-gen2-5) |
| Hunyuan3D | 3.6 (Nov 2026, date disputed); 3.1 (16 Jan 2026) | 3.6 to 2M; 3.1 to 1.5M | PBR to 8K | third-party pages only: [Synexa](https://synexa.ai/models/hunyuan3d-3-6), [Supavoxel](https://supavoxel.com/models/hunyuan3d) |
| Hunyuan3D 2.1 | open weights, 13 Jun 2025 | – | PBR | [file] [README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2.1/main/README.md) |
| TRELLIS.2 | 4B, open weights | triangles from voxels 512³–1536³ | base colour, roughness, metallic, opacity | [file] [README](https://raw.githubusercontent.com/microsoft/TRELLIS.2/main/README.md) |

### Inferences
- The uploaded audit report's Tripo table is right on IDs and limits, with three corrections: H3.5 is a Preview, not a stable release; `quad=true` always means FBX; and retopology v4.0 is not yet in Tripo's own SDK/CLI.
- For matching "Tripo quality" in script-built assets, P2 is the right yardstick (at most 25k quads, 2K–4K, four maps), not H3.5's millions of triangles.
- Importing Tripo assets needs three automatic fixes: axis (+x forward), scale (unitless unless `auto_size`), meshopt decode.

### Gaps
- H3.5 general-availability date: not found. H3.0 marketing launch date and H3.0's own face cap: not found.
- Changelog could not be opened, so there is no complete release calendar.
- P1 pricing: the CLI says "no published price"; the pricing page extract says $0.30–0.50.

---

## 2. "Delighted" albedo: meaning, measurement, and removal without a neural network

### Takeaway
Delighting means the colour map holds only surface colour, with no shadows, highlights or occlusion. No agreed standard score exists for it. A workable non-neural method is known: fit ambient plus directional light × occlusion to the texture's brightness by least squares, then divide it out.

### Cited Findings

**In the products**
- Tripo `delight`: "remove lighting baked into the reference **before texturing**". So it cleans the input picture; it is not a check on the output map. Default `false` when the texture model is omitted or set to v3.0; `true` only when v3.5 is named explicitly [file] — [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz). The changelog page states "default true" without the condition [vendor, extract] — [Changelog](https://developers.tripo3d.ai/en/docs/changelog): treat the default as unsafe and always send a value.
- Tripo recommends it on for realistic games and off for rendering, VFX and CG, to keep stylised light [vendor, extract] — [Tripo Texture](https://developers.tripo3d.ai/en/models/texture)
- Runware on the same model: "A photo has its lighting baked in", and light removal "stays off unless you turn it on" [reseller, extract] — [Runware](https://runware.ai/docs/models/tripo-v3-5/guides/texture-quality)
- Meshy `remove_lighting`: default true, but only Meshy 6 texturing uses it; Meshy 7 ignores it [vendor, extract] — [Meshy API v2](https://docs.meshy.ai/en/api/v2/text-to-3d)

**In papers**
- "Existing methods like Hunyuan3D and Hyper3D often suffer from illumination leakage", giving albedo maps with baked-in light. Shown by figures; no number for leakage [paper, extract] — [UltraTex, arXiv 2611.24941](https://arxiv.org/pdf/2611.24941)
- A survey of production readiness says no widely adopted metric exists for how well PBR materials are separated [paper, extract] — [arXiv 2604.23629](https://arxiv.org/pdf/2604.23629)
- What papers measure instead [paper, extract]:
  - Albedo compared with a true albedo by FID, CLIP-FID, CMMD, CLIP-I, LPIPS; metallic and roughness by MSE. LPIPS on albedo: UltraTex 0.0988, LumiTex 0.1110 — [arXiv 2611.24941](https://arxiv.org/html/2611.24941v1)
  - Relighting: render under random environment maps from 32 views and compare with the true asset. LPIPS: 0.062 (UltraTex), 0.105 (LumiTex), 0.117 (Hunyuan3D 2.1) — [arXiv 2609.23169, a different paper of the same name](https://arxiv.org/html/2609.23169v1); protocol from [LumiTex, 2511.19437](https://arxiv.org/pdf/2511.19437)
  - Photo decomposition uses scale-invariant MSE and LMSE (windows of 10% of the image's longer side) — [arXiv 2311.12792](https://arxiv.org/pdf/2311.12792)
  - "Albedo Drift" (2611.37510): vary the light and see whether albedo changes; it should not. The authors warn that a plain drift ratio ranks methods wrongly — [arXiv 2611.37510](https://arxiv.org/pdf/2611.37510)
- All of these need a ground-truth asset or several lightings. None works on a single unknown texture.

**Colour range checks used in practice**
- Dielectric base colour about 30–240 sRGB, stricter floor 50; metals 180–255 sRGB [extract] — [ArtStation PBR Value Checker](https://dominiquebuttiens.artstation.com/blog/Y3ja/unreal-engine-pbr-value-checker-2-0), [ACEScentral thread](https://community.acescentral.com/t/pbr-safe-range-in-aces/5211). One source notes truly dark diffuse surfaces can lie below 50, so it is a warning, not a law. I did not reach an official Adobe, Unity or Epic page.

**Methods without a neural network**
1. **Fit and divide (best documented open example) [file].** SlashEngine `model.cleanup --delight`, merged 28 Oct 2026: place each texel on the model with its normal; trace sky visibility against the model itself (16 rays, reach = half the model's size); fit "an ambient part and a direction" to brightness by least squares; divide. Its test crate: top face 176 → 144, underside 100 → 145, light direction recovered within one degree. It leaves textures alone when evenly lit or when all surfaces face one way — [example README](https://raw.githubusercontent.com/zerojunz/SlashEngine/main/examples/model-delighting/README.md), [PR 213](https://github.com/zerojunz/SlashEngine/pull/213). One project's own test on one synthetic object.
2. **Unity De-Lighting Tool (2017, experimental) [extract].** Uses the object as its own light probe; needs the lit texture plus AO, normal and bent-normal maps, optional position map and mask; other material such as dust upsets the estimate and should be masked — [80.lv](https://80.lv/articles/photogrammetry-de-lighting-tool-for-unity), [practitioner test](https://petemcnally.com/2017/07/26/afternoon-de-lighting/)
3. **Agisoft De-Lighter (2019, free) [extract].** A person marks lit and shaded areas with brush strokes; not automatic — [secondary overview](https://the3dai.com/ai-3d-texturing/blog/remove-baked-lighting-from-textures)
4. **Wide blur and divide.** Estimate the slow brightness change with a wide blur and divide it out [extract] — [same overview](https://the3dai.com/ai-3d-texturing/blog/remove-baked-lighting-from-textures)
- Retinex, the classic image-only method, scored worse than assuming one constant albedo on the Sintel test (si-LMSE 3.66 against 2.40) [paper, extract] — [arXiv 1512.02311](https://arxiv.org/pdf/1512.02311). Geometry-aware fitting is the better route when the mesh is known.

### Inferences
- **Usable automatic check for a single asset (my proposal, not from a source):** in Blender, bake AO and object-space normals to the UV layout, regress log-luminance of base colour on [1, normal x/y/z, log AO], per material. Report R² and brightness spread explained by the fit. High R² means light is painted in. This is method 1 used as a detector. Starting guess: warn at R² above 0.15, fail above 0.35; **must be calibrated** on known clean and known baked textures.
- False alarms: a character with a pale belly and dark back, painted gradients, or dirt in creases. Fit per material and allow a "stylised gradient intended" flag. Tripo itself recommends keeping light for stylised rendering.
- For assets built by script the simple rule is stronger: base colour must not be connected to, or baked with, AO, lights, or shader output. Check the bake settings (diffuse pass, colour only) before checking pixels.
- Hard cast shadows and specular spots do not fit an ambient-plus-direction model; method 1 will leave them.

### Gaps
- No paper was found that gives a pass threshold for baked light in a lone albedo map.
- The formula in Unity's tool was not found (repository not reachable).

---

## 3. Known, repeated faults of generated meshes and textures

### Takeaway
Independent-style tests agree on loose fragments, open edges, hidden second shells and missing real-world scale. Results per brand conflict between tests, so the checks matter more than the brand. Published numbers for edge flow, UV quality and baked light in commercial tools are missing.

### Cited Findings

**Measured by third parties**

| Fault | What was measured | Source |
|---|---|---|
| Not watertight | Same six images, raw: Tripo 3.5 closed in 4 of 6, Tripo 3.1 in 3 of 6, Hunyuan 3.6 in 0 of 6; worst case 5, 3 and 324 open edges | [test, extract] [3D AI Studio](https://www.3daistudio.com/blog/tripo-3-5-vs-tripo-3-1-vs-hunyuan-3-6) (sells these models) |
| Not watertight | 80 files, 8 models, 19 Nov 2026: Hunyuan3D 3 closed 11/11; Rodin 2.5 main body closed 11/11; Tripo 6/11 (the extract does not name the version; probably H3.1, since P2 is described separately); Meshy 0/33 | [test, extract] [Voyager](https://voyager.so/blog/ai-stl-generator) (sells software) |
| Loose fragments | Meshy 1–449 per file; Rodin slivers in 6 of 11; Tripo extra pieces in 5 of 11 | same Voyager audit |
| Second inner shell | TRELLIS.2: inverted surface about 0.2 mm inside the first, in all 3 files | same Voyager audit |
| Open overlapping parts | Tripo P2 "builds objects from overlapping parts that are mostly open" | same Voyager audit |
| Wrong scale | All 80 files normalised to about one or two units on the longest side | same Voyager audit |
| Separate pieces though closed | A watertight treehouse came out as 12 pieces | [test, extract] [3D AI Studio](https://www.3daistudio.com/blog/tripo-3-5-3d-printing) |
| **False alarm** | 193,710 "open" edges in a Hunyuan GLB became 0 after merging vertices split by texture seams | [test, extract] [Layer Journey](https://layerjourney.com/articles/photo-to-3d-portrait-test) |
| Quads lost, more bad edges | Tripo Smart Mesh: GLB turned quads into triangles and had clearly more non-manifold geometry; FBX kept quads; merge-doubles barely lowered the count; skirts followed the head until voxel binding was used | [user, extract] [note.com/snapreplica](https://note.com/snapreplica/n/n3aacec2d7457?hl=en) |
| Fused sleeves | Arms not held out can fuse with the body before auto-rig | [user, extract] [note.com / Zenn group](https://zenn.dev/nuhemugames/articles/pixel-4view-to-3d-and-ai-video?locale=en) (search text did not make clear which article; unverified) |

**User reports on GitHub**
- TRELLIS wrapper: the raw mesh has holes that join the inner shell to the outer one. "Remove inner faces" then left tens of thousands of small holes. The user's fix: cast rays from each face centre and delete faces no ray can leave [extract] — [ComfyUI-Trellis2 issue 176](https://github.com/visualbruno/ComfyUI-Trellis2/issues/176)
- Same "thin shell" double surface in Pixal3D; proposed fix: render from many views and keep only visible vertices [extract] — [Pixal3D issue 18](https://github.com/TencentARC/Pixal3D/issues/18)

**In papers**
- Generated low-poly meshes "commonly contain holes, stray faces, and duplicated faces", plus edges shared by more than two faces [paper, extract] — [MeshRepair, arXiv 2610.14113](https://arxiv.org/pdf/2610.14113)
- Survey of 105 practitioners (Maithani 2026): 35.6% of 90 AI users who answered spend 2–5 hours per mesh on topology fixes, 47.8% among those who actually corrected meshes. Mean severity of the assessed faults 2.35–2.81 of 5. The author calls it exploratory [paper, extract] — [Springer, Multimedia Tools and Applications](https://link.springer.com/article/10.1007/s11042-026-21944-w)
- Generated albedo with baked light in Hunyuan3D and Hyper3D — [arXiv 2611.24941](https://arxiv.org/pdf/2611.24941)
- Automatic unwrapping shatters generated meshes: at about 40K faces, median 968 charts with xatlas and 493 with PartUV [paper, extract] — [AtlasField, arXiv 2612.08203](https://arxiv.org/html/2612.08203)

**Admitted by vendors**
- TRELLIS.2: raw meshes "may occasionally contain small holes or minor topological discontinuities"; hole-filling scripts supplied [vendor, extract] — [model card](https://huggingface.co/microsoft/TRELLIS.2-4B). Its format deliberately allows open surfaces, non-manifold geometry and enclosed inner structures [file] — [README](https://raw.githubusercontent.com/microsoft/TRELLIS.2/main/README.md)
- Tripo: no mesh is guaranteed watertight, rig-ready or engine-clean until the downloaded file is checked [vendor, extract] — [Tripo blog](https://www.tripo3d.ai/blog/image-to-3d-usable-mesh-not-just-preview)

**What is claimed but not measured**
- Tripo claims for P2 "clean edge flow". Digital Production (29 Sep 2026) states there is no published measurement for edge flow, pole count, non-manifold geometry or share of assets needing manual correction [extract] — [Digital Production](https://digitalproduction.com/2026/09/29/tripo-p2-0-put-quad-mesh-generation-to-the-test/)
- "Print-ready" for H3.5: the press release gives no accuracy or watertightness figures [extract] — [PR Newswire](https://www.prnewswire.com/news-releases/tripo-ai-introduces-h3-5--a-print-ready-true-fidelity-frontier-3d-native-foundation-model-302958826.html)

### Inferences
Fault list turned into checks for script-built assets. The faults are sourced above; the check design is mine.

| Fault | Check in Blender |
|---|---|
| Holes | Weld copies of vertices at the same position **first**, then count edges with one face. Zero for closed parts; planes such as leaves and cloth must be declared open |
| Bad edges | Edges with three or more faces = 0 |
| Fragments | Connected parts below, say, 0.1% of total area = 0; number of parts equals the number declared by the script |
| Inner shell / hidden faces | Rays from face centres over the hemisphere; share of faces that never escape = 0, unless declared (mouth, eye socket) |
| Fused parts | Script-built assets should keep one named object or part per component; compare with the parts list |
| Turned normals | Positive volume per closed part; no neighbouring faces with opposite winding |
| Scale | Bounding box in metres within the declared range, scale transform applied (1,1,1), base at z = 0 |
| Baked light | Regression check from section 2 |
| Quads lost at export | Count quads in Blender and again after re-import; GLB always triangulates, so judge quads on the .blend or FBX |

Assets built by script already avoid some generator faults (scale, hidden shells, fused parts). The likeliest ones to share are intersecting parts, open ends, chart count and stretched UVs.

### Gaps
- Reddit could not be searched; no Polycount or r/gamedev thread naming Tripo, Meshy or Hunyuan was found. The user evidence is therefore thin and leans on companies' tests.
- No independent count of seams, UV overlap, pole count or real quad share for any commercial tool was found.

---

## 4. How papers and benchmarks score 3D assets, and their thresholds

### Takeaway
Papers use shape distance (chamfer, F-score, normal consistency), silhouette overlap, and simple mesh counts. Hard pass limits are rare. The few that exist: boundary edges above 0.2% are suspicious, quad share at least 97% (one pipeline's gate), and silhouette overlap 0.95 (one camera gate).

### Cited Findings

| Measure | Definition | Threshold or typical value | Source [paper, extract] |
|---|---|---|---|
| Boundary Edge Ratio | edges with one face ÷ all edges | 0 for a closed mesh; "typically above 0.002 … suggests holes, discontinuities, or damage" | [Mesh-RFT 2505.16761](https://arxiv.org/pdf/2505.16761) |
| Topology Score | 0.4 quad ratio + 0.2 angle quality + 0.3 aspect ratio + 0.1 neighbour consistency, after merging triangles to quads | none | [Mesh-RFT](https://arxiv.org/pdf/2505.16761) |
| Quad ratio | quads ÷ (quads + triangles) | gate ≥ 0.97 in QuadLoom; about 80% average in Mesh-Pro (Tencent) | [QuadLoom 2612.09587](https://arxiv.org/html/2612.09587), [Mesh-Pro 2603.00526](https://arxiv.org/html/2603.00526) |
| Open / inverted / non-manifold edge ratios | shares of unique edges; needs no reference | none | [P3D-Bench 2606.11152](https://arxiv.org/html/2606.11152) |
| Non-manifold edges | edges with more than two faces | mean 0.14 per mesh for Meshy T2 (own paper), 70.1% triangles mergeable to quads | [Meshy T2 2607.28675](https://arxiv.org/html/2607.28675v1) |
| Chamfer distance | mean nearest-point distance after alignment | P3D-Bench scores max(0, 1 − CD/0.01): 0.01 counts as worst | [P3D-Bench](https://arxiv.org/html/2606.11152) |
| F-score | share of points within a distance | varies: 0.01 and 0.05 (P3D-Bench); 1% of object diameter on Toys4K, 2% on real data (GATOR); 0.05 (Fast-SAM3D) | [P3D-Bench](https://arxiv.org/html/2606.11152), [GATOR 2610.11215](https://arxiv.org/pdf/2610.11215), [Fast-SAM3D 2602.05293](https://arxiv.org/html/2602.05293v1) |
| Normal consistency | mean absolute dot product of nearest-point normals, both ways | reported raw, no pass limit found | [GATOR](https://arxiv.org/pdf/2610.11215) |
| Silhouette IoU | overlap of outline masks | Code2Object (Blender code generation, closest to this project): mean over 4 orthographic views at 384×384; camera gate ≥ 0.95; a repair is kept only if the mean drops ≤ 0.01 and no view drops > 0.04 | [Code2Object 2612.39734](https://arxiv.org/pdf/2612.39734v1) |
| Silhouette IoU, real values | one image against rendered mask | best image-to-3D models about 0.73–0.85 on manuscript figures | [arXiv 2604.08610](https://arxiv.org/pdf/2604.08610) |
| UV | chart count, seam length, angle and area distortion | PartUV: xatlas mean 249.6 charts (median 56) against 74.0 (18) on ABC; SeamFlow: xatlas 178 islands, angle 0.14, area 0.06. Scales differ between papers | [PartUV 2511.16659](https://arxiv.org/html/2511.16659v1), [SeamFlow 2609.04751](https://arxiv.org/html/2609.04751) |
| Production readiness (rigging) | Topological Integrity Score: manifold (pass/fail gate first), edge loops, UV layout, subdivision, weight mapping, normals | weights are "a conceptual starting point", not validated | [Springer 2026](https://link.springer.com/article/10.1007/s11042-026-21944-w) |

- Silhouette alone is weak: five systems fell within 0.04 IoU of each other, because outlines miss fine structure — [Hi3D 3.0, arXiv 2610.11685](https://arxiv.org/html/2610.11685v1)
- PartUV leaves out stretch L2/L∞ because flipped or near-zero triangles make it explode; it also reports a 95th-percentile distortion — [PartUV](https://arxiv.org/html/2511.16659v1)
- The "production-ready" definition in a 2026 survey: an engine can use the asset with no manual repair, with manifold, watertight topology suited to deformation and LODs, and UV charts that do not overlap. It says today's benchmarks leave out topology, UV, rigging and engine import, and so overstate readiness — [arXiv 2604.23629](https://arxiv.org/html/2604.23629v1)
- What generators report about themselves is mostly picture likeness. Hunyuan3D 2.1: ULIP, Uni3D, CLIP-FID, CMMD, CLIP-I, LPIPS; no topology or UV figure [file] — [README](https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2.1/main/README.md)

### Inferences
Proposed gates. "Sourced" = the number comes from a source above. "Judgement" = my starting value, to be tuned.

| Gate | Limit | Basis |
|---|---|---|
| Non-manifold edges after weld | 0 | sourced definition; zero is judgement in line with the survey |
| Boundary edges on parts declared closed | 0; warn at > 0.2% on the whole asset | sourced (Mesh-RFT) |
| Degenerate or duplicate faces | 0 | judgement; fault sourced (MeshRepair) |
| Quad share, deforming mesh | ≥ 97% of faces in the .blend | sourced from one pipeline |
| Face budget | mobile 15k, AR/web 20k, low-poly ceiling 50k tri / 25k quad | sourced (Tripo presets and P2 limits), vendor's choice |
| UV overlap | 0, except mirrored charts that are declared | survey definition |
| UV distortion | report median and 95th percentile, not the maximum | sourced method, no limit |
| UV charts | report; warn at > 100 for a prop | judgement |
| Silhouette against reference | mean of 4 views; accept a change only if mean falls ≤ 0.01 and no view > 0.04 | sourced (Code2Object) |
| Silhouette against a drawing or photo | 0.85 good, below 0.75 fail | judgement from the 0.73–0.85 range; depends on camera match |
| Texture size | 2K normal, 4K hero, maps equal in size | sourced for sizes, judgement for the rule |

- Without a true 3D model for comparison, chamfer, F-score and normal consistency cannot judge a design. They are useful for **regression** (new build against old) and for **low-poly against high-poly**, with F-score at 1% of the diameter.
- Never average these into one score: put manifold and similar gates first, as the Springer paper does.

### Gaps
- No accepted industry pass limits for silhouette overlap, normal consistency or UV distortion were found.
- The formulas for Mesh-RFT's angle and aspect terms came through garbled; read the PDF before copying them.
- arXiv IDs from late 2026 are preprints; peer review not checked.

---

## 5. Terms, ownership, commercial use, prices, MCP and Blender add-ons

### Takeaway
For Tripo, paid and private output can be used commercially; its own pages contradict each other about the free plan, so free output should not be shipped. Hunyuan3D 2.1's open licence excludes the EU, UK and South Korea, **including use of its outputs there**. Tripo has official MCP servers, a CLI and a Blender bridge.

### Cited Findings

**Tripo: ownership**
- Paid plan: the user owns output when the model is set to private, with full commercial rights [vendor, extract] — [Pricing & Credits](https://www.tripo3d.ai/product-doc/studio/getting-started/pricing-credits). The Legal Center says paid content keeps its status after the plan ends — [Legal Center](https://studio.tripo3d.ai/sitehost-legal/legal-center/)
- Free plan, **three conflicting official statements** [vendor, extract]:
  - "IP belongs to Tripo", non-commercial, public — [Pricing & Credits](https://www.tripo3d.ai/product-doc/studio/getting-started/pricing-credits)
  - CC0 1.0, commercial use without attribution allowed — [Legal Center](https://studio.tripo3d.ai/sitehost-legal/legal-center/)
  - CC BY 4.0 — [Tripo blog](https://www.tripo3d.ai/blog/commercial-use-ai-3d-models)
- API: the developer terms (about 537 days old) say Tripo keeps all rights for free users, and section 3.2 allows lawful commercial use of outputs. A clear sentence on ownership of **paid API** output was not found [vendor, extract] — [Developer terms](https://developers.tripo3d.ai/en/terms)

**Tripo: API price** (1 credit = $0.01; shown in dollars since 1 Dec 2026) [vendor, extract; credits confirmed in file where marked]

| Item | Price | Source |
|---|---|---|
| H3.5 | $0.30 no texture, 0.40 standard, 0.50 detailed, 0.60 8K; detailed geometry +0.15; parts +0.30 | [file] [tripo-cli](https://registry.npmjs.org/tripo-cli/-/tripo-cli-0.11.6.tgz), [Pricing](https://developers.tripo3d.ai/en/pricing) |
| H3.1 | text 0.10–0.40, image 0.20–0.50; detailed +0.20; quad +0.05; smart low-poly +0.10; parts +0.20 | [file] same |
| P2 | $1.00 no texture to 1.30 with 8K, for any input | [file] same |
| P1 | $0.30–0.50 | [Pricing](https://developers.tripo3d.ai/en/pricing) |
| Texture only | 0.10 / 0.20 / 0.30 | [file] same |
| Retopology | v1 0.10, v2 0.30, v3 0.35/0.40, v4 0.35/0.40 | [file] v1–v3; v4 [Pricing](https://developers.tripo3d.ai/en/pricing) |
| Smart UV 0.20, segmentation 0.40, rig 0.25, retarget 0.10 per clip, rig check free | | [Pricing](https://developers.tripo3d.ai/en/pricing), [Tripo rigging](https://developers.tripo3d.ai/en/models/rig) |

- Studio plans and API credits are separate — [Billing](https://developers.tripo3d.ai/en/docs/billing). Studio plan prices differ between Tripo's own pages (Pro shown as $19.90, $13.93 and $11.94 a month), so I report no figure as firm.

**Tripo: MCP, CLI and Blender**
- **Studio MCP** (official, hosted): `https://msapi.tripo3d.ai/mcp`, OAuth sign-in, uses the Studio plan; Claude Code plugin available. P2 not available on the Basic plan through MCP [file] — [README](https://raw.githubusercontent.com/Tripo-Developer/Tripo-Studio-MCP/main/README.md), [credit-rules.md](https://raw.githubusercontent.com/Tripo-Developer/Tripo-Studio-MCP/main/skills/tripo-studio-mcp/references/credit-rules.md)
- **CLI with local MCP** (official, uses the API key): `npx -y tripo-cli mcp`, `--toolset full` for 26 tools; `--dry-run` shows a plan before payment [file] — [tripo-cli](https://www.npmjs.com/package/tripo-cli). It sends usage analytics unless turned off (`TRIPO_ANALYTICS_ENABLED=0`).
- **tripo-mcp** (official, alpha): works through the Tripo Blender add-on; last release 0.1.2 on 12 Apr 2025, so effectively dormant [file] — [PyPI](https://pypi.org/project/tripo-mcp/)
- **Blender DCC Bridge**: Blender 4.1 or newer, paid Studio plan [vendor, extract] — [plugin tutorial](https://www.tripo3d.ai/blog/tripo-blender-plugin-tutorial)

**Others**

| Product | Ownership and commercial use | Price or access | MCP / add-on |
|---|---|---|---|
| Meshy [vendor, extract] | Paid: user owns, unless published to the Community. Free: CC BY 4.0 — [Pricing](https://www.meshy.ai/pricing), [Help](https://help.meshy.ai/en/articles/9992001-can-i-use-my-generated-assets-for-commercial-projects) | meshy-6: 20 credits, 30 with texture; 7.5 same cost — [tutorial](https://www.meshy.ai/tutorials/api-quickstart-image-to-3d), [changelog](https://docs.meshy.ai/en/api/changelog) | Official CLI, remote and local MCP — [AI integration](https://docs.meshy.ai/en/api/ai). Blender add-on not verified |
| Rodin [mixed] | Not found | API from the Business plan, $120 a month; 0.5 credit base, +0.5 for Extreme-High — [Hyper3D docs](https://docs.hyper3d.ai/en/api-specification/rodin-gen2-5); $0.40 through fal (third party) | not checked |
| Hunyuan3D 2.1 [file] | Tencent claims no rights in outputs, **but** the licence does not apply in the EU, UK and South Korea, and forbids using "Output or results" outside the permitted territory. Above 1M monthly users a separate licence is needed. Output may not be used to improve other AI models — [LICENSE](https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2.1/main/LICENSE) | open weights | – |
| Hunyuan3D 3.6 | Terms not found | International site from $0.50 (shape), $1.10 for a texture job per third-party pages — [Synexa](https://synexa.ai/models/hunyuan3d-3-6) | – |
| TRELLIS.2 [file] | Code under MIT licence — [README](https://raw.githubusercontent.com/microsoft/TRELLIS.2/main/README.md) | free; NVIDIA GPU with 24 GB, Linux | – |

### Inferences
- If this project adds a generator, the CLI's local MCP or the plain API fits scripts best; Studio MCP needs a personal sign-in.
- Hunyuan3D 2.1 weights are not a safe default backend for a public skill, because users in the EU and UK are not licensed.
- An adapter should save: model ID, texture model ID, all seeds, explicit `pbr`, explicit `delight`, plan type, and date of terms.

### Gaps
- Tripo's full current terms (section 5.2) could not be opened. A person should read them before anyone ships Tripo output.
- Ownership of paid API output: not confirmed. Rodin's and Hunyuan3D 3.x's terms: not found.
- This is a reading of published terms, not legal advice.
