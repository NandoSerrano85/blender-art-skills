# Print and delivery checks for finished 3D assets, and how agent pipelines decide and prove work (December 2026)

**How to read these notes.** Three grades of evidence are used.
- *[source read]*: the file in the vendor's own GitHub repository was opened and read (slicers, validators, Roblox and VRChat documentation, 3MF specification, Blender source, BlenderWorld paper).
- *[search extract]*: the site was outside this session's network (Prusa Knowledge Base, Hubs, Formlabs, Shapeways, Unity, Fab, TurboSquid, arXiv, Shopify, projects.blender.org). The claim rests on a search extract, not on a full read. Open the page before hard-coding the number.
- *[local test]*: run here on the `bpy` 5.3.1 module already installed. Small synthetic shapes only. Nothing was tested on 5.0, 5.1 or 5.2.

No slicer or validator was installed or run. Slicer behaviour is read from source code, not observed.

Versions seen: PrusaSlicer 2.9.8 (stable), 3.0.0-beta1 (pre-release, 16 December) — [releases](https://github.com/prusa3d/PrusaSlicer/releases); OrcaSlicer 2.5.5 — [release](https://github.com/OrcaSlicer/OrcaSlicer/releases/latest); Bambu Studio tag v02.09.02.65 — [repository](https://github.com/bambulab/BambuStudio); Manifold v4.0.0 — [repository](https://github.com/elalish/manifold); glTF Validator 2.0.0-dev.3.10 — [repository](https://github.com/KhronosGroup/glTF-Validator).

## 1. Self-intersection: how is it detected reliably, what are the false alarms, and when does it matter?

### Takeaway
Blender's `BVHTree.overlap(self)` is a usable and fast detector (0.18 s for 327,680 triangles), but only after three corrections: weld first, scale the mesh to a fixed size first, and sort hits by shell. It cannot be trusted for coplanar or duplicate faces, which need a separate test. For slicers, overlapping *outward-facing* shells are normally merged, so this should be a warning; crossings *within* one shell, and any inverted shell, deserve a failure.

### Cited Findings

**How Blender's own test works**
- The 3D Print Toolbox builds one tree with `BVHTree.FromBMesh(bm, epsilon=0.00001)`, calls `tree.overlap(tree)` and collects every face in any pair — [print3d mesh_helpers.py](https://github.com/blender/blender-addons/blob/main/object_print3d_utils/mesh_helpers.py) *[source read; this is the older bundled add-on]*. The current extension does the same in `lib.py` at v1.1.1 — [extension source](https://projects.blender.org/extensions/print3d_toolbox/src/tag/v1.1.1/source/lib.py) *[search extract]*. An All3DP guide tested extension version 1.5.0 in Blender 5.3 — [All3DP](https://all3dp.com/2/blender-3d-print-toolbox-simply-explained/) *[search extract]*
- When a tree is compared with itself, `overlap` already skips a triangle against itself and any pair sharing two vertices. So "minus neighbours" is built in for edge neighbours. Pairs sharing one vertex are kept only if the crossing is long enough — [mathutils_bvhtree.cc](https://github.com/blender/blender/blob/main/source/blender/python/mathutils/mathutils_bvhtree.cc) *[source read]*
- **Unit trap:** that length test compares the *squared* length with `epsilon`. With the toolbox's 0.00001, crossings shorter than about 0.00316 Blender units are ignored between triangles that share a vertex. On a model built in metres that is 3.2 mm — derived from the same [source](https://github.com/blender/blender/blob/main/source/blender/python/mathutils/mathutils_bvhtree.cc). Confirmed: with epsilon 1e-5 a vertex-sharing crossing on a shape 0.01 units across was found and one on a shape 0.001 across was missed; with 1e-12 the small one was found too *[local test]*
- **Shared vertices are recognised by index, not by position** (the code compares pointers into the coordinate array) — [same source](https://github.com/blender/blender/blob/main/source/blender/python/mathutils/mathutils_bvhtree.cc). So a triangle soup, which is what an STL file is, gives false alarms: a clean 1,280-triangle sphere split into loose triangles gave 177 false pairs; after `remove_doubles` it gave 0 *[local test]*
- **Coplanar triangles are not supported** by the underlying `isect_tri_tri_v3_ex` and return "no intersection" — [math_geom.cc](https://github.com/blender/blender/blob/main/source/blender/blenlib/intern/math_geom.cc) *[source read]*. Two identical cubes in the same place gave only 2 pairs, from the side faces rather than the matching ones *[local test]*
- Old bug reports describe false alarms on clean copies ([T35123](https://developer.blender.org/T35123)), away from the origin ([T38241](https://developer.blender.org/T38241)), and a 2.90 failure traced to `BVHTree` ([80466](https://projects.blender.org/blender/blender-addons/issues/80466)) *[search extracts]*. The distance fault did not reproduce in 5.3.1: a clean sphere moved 10,000 units from the origin gave 0 pairs *[local test]*
- With `epsilon=0`, a flat rotated grid gave 1 false pair; with 1e-5 it gave none *[local test]*. A small scaled tolerance is better than zero.
- Speed: 327,680 triangles, 0.10 s to build and 0.18 s to test *[local test]*. There is no need for sampling on ordinary meshes.

**Exact and library alternatives**
- libigl has an open (MPL 2.0) detector, `igl::predicates::find_self_intersections`, that returns the face pairs *and* a flag saying whether each is coplanar — [header](https://github.com/libigl/libigl/blob/main/include/igl/predicates/find_self_intersections.h) *[source read]*. `igl::copyleft::cgal::remesh_self_intersections` also cuts the triangles along the crossings, as the first step before extracting an outer hull — [header](https://github.com/libigl/libigl/blob/main/include/igl/copyleft/cgal/remesh_self_intersections.h)
- CGAL: `does_self_intersect()` gives yes or no, `self_intersections()` the list — [manual source](https://github.com/CGAL/cgal/blob/main/Polygon_mesh_processing/doc/Polygon_mesh_processing/Polygon_mesh_processing.txt). Degenerate faces are reported as a pair `(f,f)` and nowhere else, so remove them first. That file is GPL-3.0-or-later or commercial — [header](https://github.com/CGAL/cgal/blob/main/Polygon_mesh_processing/include/CGAL/Polygon_mesh_processing/self_intersections.h) *[source read]*
- Manifold (Apache 2.0) guarantees manifold *output* and returns an error status when the imported mesh is not manifold — [README](https://github.com/elalish/manifold/blob/master/README.md). It is a manifoldness test, not a self-intersection test. Blender's Boolean modifier has it as solver `MANIFOLD`: on an open mesh it warned "Cannot execute, object(s) have non-manifold geometry" and returned an empty mesh; on two crossing cubes in one object it left them crossing (volume 16.125, not the correct 14.805) *[local test]*
- **Measuring severity with Blender alone:** a union with `solver='EXACT', use_self=True` against a small far-away cube resolved the overlap correctly (volume 14.805 as expected). The drop in volume, 16 to 14.68, is the doubled volume. With `use_self=False` the same input silently lost one of the two cubes (volume 8.125) *[local test]*

**What slicers do with it**
- 3MF core specification 1.4: producers "SHOULD NOT produce self-intersections or overlapping objects", but consumers "MUST accept" them and fill using the Positive rule. Meshes with negative volume "will not be printed (or will become voids)" — [3MF Core Specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md) *[source read]*
- PrusaSlicer's regular mode applies a non-zero fill rule to each layer; "even_odd" and "close_holes" are the other modes — [TriangleMeshSlicer.hpp 2.9.4](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/TriangleMeshSlicer.hpp) *[source read]*
- Cura's "union overlapping volumes" setting is on by default, prints overlaps as one, and "may cause unintended internal cavities to disappear" — [Cura fdmprinter.def.json](https://github.com/Ultimaker/Cura/blob/main/resources/definitions/fdmprinter.def.json) *[source read]*
- TurboSquid CheckMate Pro forbids coincident or coplanar faces — [CheckMate Pro specification](https://resources.turbosquid.com/?p=18647) *[search extract]*
- Khronos' asset auditor has no self-intersection check at all; its geometry checks are triangle count, manifold edges, bevels and transforms — [Asset Auditor README](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/README.md) *[source read]*

**A repair trap found while testing**
- `bmesh.ops.recalc_face_normals` turns every separate shell outward, including the inside wall of a hollow object. A hollow ball went from volume 253.7 (correct, wall only) to 786.0 (cavity counted as extra solid) *[local test]*. Under a non-zero or positive fill the cavity then prints solid (inference from the fill rules above).

### Inferences
- **Recommended detector** (tested here on nine shapes; correct on all but the exact duplicate, see step 3):
  1. Copy the evaluated mesh. Centre it and scale so the bounding diagonal is 1000. Weld at 1e-6 of the diagonal. Triangulate.
  2. `BVHTree.FromBMesh(bm, epsilon=1e-6)`, i.e. ignore vertex-sharing crossings under one millionth of the diagonal; make pairs unique with `tuple(sorted(p))` because each pair comes back twice.
  3. Count faces before and after the weld: a drop beyond zero-area faces means duplicate faces. Exact duplicate shells *disappear* in the weld, so without this count they pass unseen (observed).
  4. Label connected shells and split the hits into **within one shell** and **between shells**.
  5. Coplanar pass: for each face centre, `find_nearest_range` within one millionth of the size; count faces with parallel normal that share no vertex. (A centre-only test can miss partial overlaps.)
  6. 327,680 triangles took 2.7 s in plain Python including the coplanar pass.
- **Severity by profile:**

| Hit | Print | Game | Render |
|---|---|---|---|
| Crossing within one shell | Fail | Warning (breaks baking, cloth, collision) | Note, unless glass, volume or subsurface |
| Crossing between outward shells | Warning: slicer merges; suggest union | Normal practice (hair, buttons): note | Ignore |
| Any shell with negative volume that is not inside another shell | Fail (void or missing part) | Fail (invisible with backface culling) | Fail for glass and volumes |
| Coplanar or duplicate faces | Fail | Fail (flicker) | Fail (black patches or flicker) |

- The repository's present advice that overlapping shells "confuse slicers" is too strong for PrusaSlicer and Cura. It is right for non-manifold unions, inverted shells, hollow parts and resin drain planning.
- Never call `recalc_face_normals` on a multi-shell object without comparing signed volume before and after. Orient by nesting depth instead: odd-depth shells face inward.

### Gaps
- No published false-positive rates for any of these detectors were found.
- Not tested: whether a within-shell crossing visibly spoils a real slice. Slicer source suggests a non-zero fill handles many; the sign of the winding decides.
- Severity for games and renders is judgement, not a cited rule.

## 2. Wall thickness: which methods, which errors, which minimums?

### Takeaway
No single method is right. The ray is exact between parallel walls but wrong on slopes; the sphere is right on slopes but falls to zero at every sharp edge; the shape-diameter cone overstates a flat wall by about 30%. Use ray and sphere together: call a place thin only when both agree and it is away from a sharp edge. Defaults that satisfy most published guides: filament 0.8 mm hard limit and 1.2 mm advised, resin 0.4 to 0.6 mm, nylon powder 0.8 to 1.0 mm.

### Cited Findings

**Measured errors** *[local test]*, all in mm ("true" on a wedge depends on the definition, so those two are approximate), method order ray / shape-diameter (30 rays, 60 degree half cone) / inscribed sphere:

| Place | True | Ray | Cone | Sphere |
|---|---|---|---|---|
| 2 mm slab, 2 mm or more from the edge | 2.00 | 2.00 | 2.56 to 2.59 | 2.00 |
| Same slab, 0.5 mm from the edge | 2.00 | 2.00 | 2.32 | 1.00 |
| Same slab, 0.1 mm from the edge | 2.00 | 2.00 | 2.35 | 0.20 |
| 26 degree wedge where vertical thickness is 0.69 (measured from the slope) | about 0.65 | 0.77 | 0.97 | 0.73 |
| Same wedge at 7.55 (from the slope) | about 7 | 8.41 | 8.44 | 6.94 |

- The 3D Print Toolbox casts 6 random rays per triangle, straight inward, limited to the minimum thickness, with a fixed 0.0001-unit start offset, and flags both the start face and the face hit — [mesh_helpers.py](https://github.com/blender/blender-addons/blob/main/object_print3d_utils/mesh_helpers.py) *[source read]*. That offset is 0.1 mm if the model is in metres, so walls thinner than 0.1 mm start outside and can be missed (inference).
- The ray method is ambiguous when opposing surfaces are not parallel, and the largest inscribed sphere "systematically underestimate[s] thickness" near convex edges and sharp corners — [Process-Aware Thickness Analysis, arXiv 2609.15245](https://arxiv.org/pdf/2609.15245) *[search extract]*. Volume Graphics, a CT vendor, recommends rays for near-parallel walls and spheres for organic shapes — [Spheres and Rays](https://volumegraphics.hexagon.com/en/explore-nde/our-stories/spheres-and-rays-wall-thickness-analysis.html) *[search extract, vendor]*
- The shape-diameter function can give "completely unexpected results exactly in those cases that we consider to be critical", such as a tube with a narrow neck — [Epsilon-shapes, arXiv 1704.08049](https://arxiv.org/pdf/1704.08049) *[search extract]*. libigl's version uses a 180 degree cone and a plain average, unlike the original paper — [shape_diameter_function.h](https://github.com/libigl/libigl/blob/main/include/igl/shape_diameter_function.h) *[source read]*
- Voxel local thickness is the largest inscribed ball in the voxel solid — [Robust Measurement of 3D Shape Thickness](https://www.cs.rug.nl/svcg/Shapes/Thickness) *[search extract]*. No accuracy figures found.

**Published minimum walls** (supported = joined on two or more sides)

| Process | Minimum wall | Source (all *[search extracts]*) |
|---|---|---|
| Filament, 0.4 mm nozzle | 0.45 mm is one perimeter; thinner is not printable | [Prusa Knowledge Base](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135) |
| Filament, service | 0.8 mm supported and unsupported; holes 2.0 mm | [Hubs FDM](https://www.hubs.com/3d-printing/fdm/) |
| Filament | 1.0 mm; with a 0.4 nozzle use a multiple of 0.4, so 1.2 mm in practice | [Formlabs](https://formlabs.com/blog/minimum-wall-thickness-3d-printing/) |
| Resin, service | 0.4 mm supported, 0.6 mm unsupported with filleted base; drain holes 3.5 mm; holes under 0.8 mm may close | [Hubs SLA](https://www.hubs.com/knowledge-base/how-design-parts-sla-3d-printing/) |
| Resin, Formlabs printers | 0.2 mm supported or unsupported | [Formlabs](https://formlabs.com/blog/minimum-wall-thickness-3d-printing/) |
| Resin, general | 0.5 mm supported | [Hubs thin walls](https://www.hubs.com/knowledge-base/dfm-tips-for-3d-printed-parts-with-thin-walls/) |
| Nylon powder (SLS) | 0.8 mm PA12, up to 2.0 mm carbon-filled; holes 1.5 mm; escape holes 3.5 mm | [Hubs SLS](https://www.hubs.com/knowledge-base/how-design-parts-sls-3d-printing/) |
| Nylon powder, Formlabs | 0.6 mm vertical, 0.3 mm horizontal | [Formlabs](https://formlabs.com/blog/minimum-wall-thickness-3d-printing/) |
| Nylon powder, Shapeways (old help page) | 1 mm for mechanical parts; clearance 0.5 mm or parts fuse | [Shapeways](https://shapewaysdefunct.zendesk.com/hc/en-us/articles/360023732354-Designing-mechanical-parts-for-3D-printing) |
| Binder jetting | 2.0 mm, 3.0 mm unsupported; holes 1.5 mm; two or more escape holes of 5.0 mm | [Hubs binder jetting](https://www.hubs.com/knowledge-base/how-design-parts-binder-jetting-3d-printing/) |
| Metal powder (DMLS/SLM) | 0.4 mm | [Hubs metal guide](https://www.hubs.com/guides/metal-3d-printing/) (page described as old) |

- Sources conflict: resin is 0.2 mm by the printer maker and 0.4 to 0.6 mm by a service; nylon ranges from 0.3 to 1.0 mm. Printer makers quote what their machine can do; services quote what survives cleaning and posting.
- Cura drops features thinner than 0.1 mm and widens the rest to at least 0.3 mm; supports start at 50 degrees by default — [fdmprinter.def.json](https://github.com/Ultimaker/Cura/blob/main/resources/definitions/fdmprinter.def.json) *[source read]*. So "it sliced" does not prove the wall has its designed thickness.
- PrusaSlicer fills cracks narrower than twice the "slice gap closing radius", default 0.049 mm — [PrintConfig.cpp 2.9.4](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/PrintConfig.cpp) *[source read]*. Gaps between moving parts below about 0.1 mm therefore weld shut.

### Inferences
- **Suggested profile table for a script** (millimetres; hard = fail, advised = warning):

| Profile | Hard | Advised | Moving-part gap | Escape hole |
|---|---|---|---|---|
| `fdm_0.4` | 0.8 | 1.2 | 0.4 *(practice, no source found)* | not needed |
| `resin_home` | 0.4 | 0.6, or 1.0 for a free-standing wall | 0.5 *(practice)* | 3.5 |
| `sls_pa12` | 0.8 | 1.0 | 0.5 | 3.5, at least two |
| `binder_jet` | 2.0 | 3.0 | not found | 5.0, at least two |

  Scale the filament values with nozzle: hard = 2 x nozzle, advised = 3 x nozzle.
- **Suggested method.** Area-weighted sample points rather than face centres (large flat faces otherwise get one sample). For each: ray `R` and sphere `S`. Thin if `R < limit` and `S < limit`. If only `S` is low and the point is within `limit` of an edge sharper than about 60 degrees, treat as an edge artefact. If only `S` is low elsewhere, warn. Report count, area share, smallest value and *its world position*, plus sample spacing, and call it an estimate.
- A feature smaller than the sample spacing can be missed. Print the spacing in the report, and make it at most half the limit in a second, local pass around any point under 1.5 x limit.
- Scale all offsets to the object (for example 1e-6 of the diagonal) and assert the object is in metres with a stated millimetre size.

### Gaps
- Current material pages of Shapeways, Sculpteo and Materialise could not be read. No official Bambu or Prusa resin minimum was found.
- No quantitative voxel benchmark found. Expected error is about one voxel per side, so voxel size should be a quarter of the limit or less (reasoning, not cited).

## 3. Slicers from the command line: what do they report, what do they hide, under which licence?

### Takeaway
OrcaSlicer 2.5 is now the best gate: `--slice 0 --strict` returns a failure code on "needs support" warnings, and on Linux it writes `result.json`. PrusaSlicer reports more about stability, but its 2.9 command line returns success after several failures, so read its text, never only its exit code. All four slicers are AGPL-3.0: call them as separate programs, optional, never bundled.

### Cited Findings

**Licences** *[source read]*: AGPL-3.0 for [PrusaSlicer](https://github.com/prusa3d/PrusaSlicer/blob/master/LICENSE), [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/LICENSE.txt), [Bambu Studio](https://github.com/bambulab/BambuStudio/blob/master/LICENSE) and [CuraEngine](https://github.com/Ultimaker/CuraEngine/blob/main/LICENSE).

**PrusaSlicer 2.9**
- Options: `--info`, `--slice` / `-s`, `--export-gcode` / `-g`, `--export-sla`, `--export-3mf`, `--save`, `--load`, `--output`, `--loglevel` — [PrintConfig.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/PrintConfig.cpp)
- `prusa-slicer --info part.stl` prints `key = value` lines: `size_x/y/z`, `min_*`, `max_*`, `number_of_facets`, `manifold = yes|no`, `open_edges` (only if not manifold), `degenerate_facets`, `edges_fixed`, `facets_removed`, `facets_reversed`, `backwards_edges` (only if above zero), `number_of_parts` (two spaces after `=`), `volume` — [Model.cpp print_info](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/Model.cpp) *[source read]*
- An STL is repaired on loading: exact then near edge matching (first tolerance is the shortest edge, then plus 1/10,000 of the bounding diameter), unconnected facets removed, normals fixed, all facets flipped if volume is negative. Hole filling is switched off because it "does more harm than good" — [TriangleMesh.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/TriangleMesh.cpp) *[source read]*. So `manifold = yes` with `facets_reversed = 1200` means the *file* was wrong and was repaired silently.
- Without supports it analyses stability and prints a line beginning `print warning: Detected print stability issues:`. Causes: "Long bridging extrusions", "Floating bridge anchors", "Collapsing overhang", "Loose extrusions", "Low bed adhesion", "Floating object part", "Thin fragile part" — [Print.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/Print.cpp), printed by [PrintBase.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/PrintBase.cpp) *[source read]*
- G-code export adds "Empty layer between A and B" (floating part or gap) and stops with "There is an object with no extrusions in the first layer." — [GCode.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/GCode.cpp)
- **Exit code fault:** `process_actions` returns a true/false value, but several failures do `return 1`, which counts as true. A failed `print->validate()`, an empty model in `--info`, and "Nothing to print for ..." therefore end with exit code 0. Only an exception while slicing gives 1. Read in [2.9.4 ProcessActions.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/CLI/ProcessActions.cpp) and [Run.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/CLI/Run.cpp); the same returns are in [2.9.8](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.8/src/CLI/ProcessActions.cpp) *[source read, not run]*. The 3.0.0-beta1 notes agree: "A failed model info, model export, or slicing run now returns a failure exit code" — [releases](https://github.com/prusa3d/PrusaSlicer/releases)
- 3.0.0-beta1 also adds an MCP server for agents, off by default, local only and key-protected — [releases](https://github.com/prusa3d/PrusaSlicer/releases)

**OrcaSlicer 2.5** *[source read; options confirmed present in tags v2.5.0 and v2.5.5, absent in v2.4.0 except `--repair`]*
- `--strict`: "Exit non-zero when slicing raises a non-critical warning that is otherwise only logged, such as a model that needs support while support is disabled." Cannot be combined with `--no-check` — [PrintConfig.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/v2.5.5/src/libslic3r/PrintConfig.cpp)
- Support messages: "has floating regions", "has a floating cantilever", "has large overhangs", each asking to re-orient or enable supports — [PrintObject.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/libslic3r/PrintObject.cpp)
- `result.json` (Linux only, in `--outputdir`) holds `return_code`, `error_string`, `sliced_plates[].triangle_count`, `sliced_plates[].warning_message`, `warnings[]` with `class`, `plate_id`, `text`, and `strict_mode` — [OrcaSlicer.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/OrcaSlicer.cpp)
- `--info` prints the PrusaSlicer-style lines. `--inspect-mesh` prints JSON, but only bounding boxes and hull faces the part can lie on; it is not a health check. `--export-statistics` writes time and filament as JSON. `--repair` closes holes, orients and removes self-intersections; run it only to compare, not to hide a fault — [PrintConfig.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/v2.5.5/src/libslic3r/PrintConfig.cpp)
- Default command-line limits: 1,000,000 triangles per plate (`--mtcpp`) and 300 s per plate (`--mstpp`) — same file
- Codes: 0 success, -6 bad model file, -50 nothing on the plate, -51 invalid settings, -52 partly outside, -58 too slow, -59 too many triangles, -100 slicing error, -101 path conflict — [Utils.hpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/libslic3r/Utils.hpp). A Linux shell shows them modulo 256 (-100 becomes 156).
- The development branch (2.6.0-dev) adds `--mcp`, `--mcp-stdio` and `--inspect-paint`; not in 2.5.5 — [main PrintConfig.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/libslic3r/PrintConfig.cpp)

**Bambu Studio** has the same command family and messages for its codes (including empty plate, triangle limit, time limit, object collision) — [BambuStudio.cpp](https://github.com/bambulab/BambuStudio/blob/master/src/BambuStudio.cpp) *[source read]*. It has no `--strict` option — [PrintConfig.cpp](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/PrintConfig.cpp).

**CuraEngine**: `CuraEngine slice [-v] [-p] [-j <settings.json>] [-s <key>=<value>] [-e<nr>] [-o <out.gcode>] [-l <model.stl>] [--next]` — [Application.cpp](https://github.com/Ultimaker/CuraEngine/blob/main/src/Application.cpp). It needs a full printer definition file. No mesh-health report was found in its slicing source; Cura stitches small holes and drops parts of a layer with large ones by default — [fdmprinter.def.json](https://github.com/Ultimaker/Cura/blob/main/resources/definitions/fdmprinter.def.json). Weakest choice as a checker.

**Resin islands**: UVtools' console program has `UVtoolsCmd print-issues <sliced file>` for islands, overhangs and resin traps — [README](https://github.com/sn4k3/UVtools/blob/master/README.md) *[source read]*. It works on the sliced file, not on the mesh.

**Units and formats**
- STL holds numbers only, no units — [Shapr3D forum](https://discourse.shapr3d.com/t/stl-file-measurements-wrong-when-exporting-from-shapr3d/827) *[search extract]*. PrusaSlicer guesses and warned one Blender user that a model looked saved in inches — [Blender issue 106334](https://projects.blender.org/blender/blender/issues/106334) *[search extract]*
- 3MF's `<model unit="...">` allows micron, millimeter (default), centimeter, inch, foot, meter — [3MF Core Specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md). PrusaSlicer applies that unit to every vertex on import — [3mf.cpp](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.4/src/libslic3r/Format/3mf.cpp) *[source read]*
- 3MF rules worth copying as checks: every edge shared by exactly 2 triangles; matching orientation; outward normals; at least 4 triangles; distinct vertex indices; fewer than 2^31 triangles; no zero-area triangles (SHOULD) — [same specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md)
- Manifold's authors: "Please avoid saving to STL files!", because the shared vertices are lost and the re-imported mesh may not be manifold; use 3MF — [README](https://github.com/elalish/manifold/blob/master/README.md)
- Blender 5.3.1 has built-in STL, OBJ, PLY, USD and Alembic exporters and no built-in 3MF one. `wm.stl_export` offers `global_scale`, `use_scene_unit`, `apply_modifiers`, axes *[local test]*. A 3MF extension exists — [ThreeMF io](https://extensions.blender.org/add-ons/threemf-io/) *[search extract]*

### Inferences
- **Commands** (syntax from source, not run):
  - `prusa-slicer --info part.stl` then fail on `manifold = no`; warn on any repair count above zero, on wrong size, and on `number_of_parts` different from the brief.
  - `prusa-slicer -g --load printer.ini --output out.gcode part.stl` then fail if the output file is missing or empty, or the text contains `Nothing to print`, `Empty layer`, `no extrusions in the first layer`, `Floating object part` or `Collapsing overhang`. Set the language to English, since these texts are translated.
  - `orca-slicer --load-settings "machine.json;process.json" --load-filaments "filament.json" --slice 0 --strict --outputdir out part.stl` then read `out/result.json`. (The quoted, semicolon-separated form is the one its own help text gives — [PrintConfig.cpp](https://github.com/OrcaSlicer/OrcaSlicer/blob/v2.5.5/src/libslic3r/PrintConfig.cpp).)
- Run with supports **off** as the check, then with the user's real settings. With supports on, the "needs support" message never appears.
- For a metre-based Blender scene use `global_scale=1000` in `wm.stl_export` with `use_scene_unit=False`, then re-read the file and compare the bounding box in millimetres with the brief to 0.1 mm. This one test catches most unit faults.
- Report wording should have three states: *sliced and clean*, *sliced with warnings (listed)*, *no slicer found, not checked*. The third must never look like a pass.
- Python's standard `zipfile` and `xml` are enough to write a plain 3MF with a unit and to check one, with no add-on needed.

### Gaps
- Nothing was run, so exact line layout, whether these programs need a display on Linux, and exit codes are unconfirmed.
- PrusaSlicer's resin command-line output on islands was not traced.
- No source states a slicer's rule for guessing metres or inches.

## 4. Public validators and submission rules: what are the numbers?

### Takeaway
Exact, machine-readable limits exist for glTF, Khronos 3D Commerce, Roblox and VRChat. Unity and Fab publish rules, but their text could not be read here, so no numbers from them should be hard-coded yet. Ship limits as named, dated profiles, not as one universal "game-ready" limit.

### Cited Findings

**Khronos glTF Validator** (Apache 2.0) *[source read]*
- `gltf_validator [options] <file or folder>` writes `<name>.report.json`; `-o` prints JSON to standard output, `-r` checks images and buffers, `-a` prints all messages, `-c` takes a YAML configuration — [README](https://github.com/KhronosGroup/glTF-Validator/blob/main/README.md). "Shell return code will be non-zero if at least one error was found" (same README), so warnings alone still give 0
- Four severities: error, warning, information, hint — [ISSUES.md](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)
- **A clean report is not a quality mark.** Degenerate triangles, non-power-of-two images and empty nodes are only "Information". There is no code for holes, flipped faces, overlaps, scale or face count — [ISSUES.md](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)
- Codes worth promoting to failures: `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE`, `NODE_SKINNED_MESH_PARENT_TRANSFORMS`, `NODE_SKINNED_MESH_LOCAL_TRANSFORMS`, `ACCESSOR_JOINTS_USED_ZERO_WEIGHT`, `ACCESSOR_INDEX_TRIANGLE_DEGENERATE`, `KHR_MATERIALS_VOLUME_DOUBLE_SIDED`, `IMAGE_NPOT_DIMENSIONS`, `UNUSED_OBJECT` — same file; the choice is a suggestion.

**Khronos glTF Asset Auditor** (Apache 2.0): `node index.js schema.json model.glb`, with `-o report.json` — [cli-example](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/cli-example/README.md). Documented default limits — [README](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/README.md) *[source read]*:

| Check | Default |
|---|---|
| File size | 1 to 5120 kB |
| Triangles | at most 100,000 |
| Materials | at most 5 |
| Texture width and height | 512 to 2048, power of two required |
| Base colour brightness of every pixel | 30 to 243 |
| Overlapping UVs, inverted UVs | not allowed |
| Bevelled edges, manifold edges, clean root transform, UVs inside 0 to 1, square textures | available, off by default |
| UV gutter, texel density, size with percent tolerance | available, no default |

- Draco-compressed files do not work — same README. Conflict: the README lists these defaults, but `Schema.ts` initialises most values to -1 (off) — [Schema.ts](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/src/Schema.ts). Always write every limit in the schema file.
- UV gutter is expressed at a resolution: 8 px at 1024 equals 1 px at 128 — [README](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/README.md).

**3D Commerce publishing targets, version 1.0 (2020)** — [PublishingTargets.md](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines-1.0/full-version/sec99_PublishingTargets/PublishingTargets.md) *[source read]*:

| Target | File | Triangles | Draw calls, target (max) | Texture |
|---|---|---|---|---|
| Phone AR or web product view | 3 MB | 150,000 | <20 (500) | 2K |
| Banner advert | 500 kB | 30,000 | <5 (100) | 512 |
| Web room planner, per item | 1 MB | 40,000 | <5 (50) | 1K |
| Desktop web product view | 3 MB | 250,000 | <100 (800) | 2K |
| Offline rendering | none | none | none | none |

- The same page's prose gives 1 MB and 60,000 triangles for banners, contradicting its table. The version 2.0 page (August 2025) says "work in progress" and has no numbers — [2.0 page](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/full-version/sec09_PublishingTargets/PublishingTargets.md)
- Guidelines 2.0: size 1:1 with the real item, 1 unit = 1 metre; avoid overlapping UVs except repeated logos and decals; more than one UV map "generally not recommended"; face-weighted normals for bevels — [guidelines](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md). File names: a–z, 0–9, `_`, `-`, starting with a letter, no spaces (same page)
- Shopify: GLB or USDZ up to 500 MB, advice is 4 MB or less, over 15 MB is optimised automatically, metres, one texture map, no triangle limit — [Shopify checklist](https://help.shopify.com/partners/resources/creating-3d-models/3d-model-standards-checklist) *[search extract]*

**Roblox** *[source read]*
- Any mesh: at most 20,000 triangles, watertight, no zero thickness, quads where possible, at most 4 bones per vertex, bones with scale 1 and rotation 0, no weights on the root — [specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/art/modeling/specifications.md)
- One material per mesh, one UV set, UVs inside 0 to 1, overlapping UVs allowed, OpenGL normal maps — [texture specifications](https://github.com/Roblox/creator-docs/blob/main/content/en-us/art/modeling/texture-specifications.md). The page contradicts itself on size: "up to 4096×4096" near the top, 1024×1024 in the UV section.
- Accessories: 4,000 triangles, single mesh, watertight; layered cages named `<mesh>_InnerCage` and `<mesh>_OuterCage` — [rigid](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/rigid-accessories/specifications.md), [layered](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/layered-accessories/specifications.md)
- Bodies: 15 separate meshes, limbs capped so each is watertight, Marketplace textures at most 2048 — [character bodies](https://github.com/Roblox/creator-docs/blob/main/content/en-us/avatar/character-bodies/specifications.md). Triangle limits: head 4,000, torso 1,750, each arm and leg 1,248, total 10,742.

**VRChat** — [performance ranks](https://github.com/vrchat-community/creator-docs/blob/main/Docs/docs/avatars/avatar-performance-ranking-system.md) *[source read]*, Excellent / Good / Medium / Poor; above Poor is Very Poor:

| | PC | Mobile |
|---|---|---|
| Triangles | 32,000 / 70,000 / 70,000 / 70,000 | 7,500 / 10,000 / 15,000 / 20,000 |
| Texture memory, MB | 40 / 75 / 110 / 150 | 10 / 18 / 25 / 40 |
| Skinned meshes | 1 / 2 / 8 / 16 | 1 / 1 / 2 / 2 |
| Plain meshes | 4 / 8 / 16 / 24 | 1 / 1 / 2 / 2 |
| Material slots | 4 / 8 / 16 / 32 | 1 / 1 / 2 / 4 |
| Bones | 75 / 150 / 256 / 400 | 75 / 90 / 150 / 150 |

- Size caps: mobile 10 MB download and 40 MB unpacked; PC 200 MB and 500 MB — [avatar size limits](https://creators.vrchat.com/avatars/avatar-size-limits) *[search extract]*

**TurboSquid CheckMate Pro**, version 2.1, July 2019, the newest found *[search extracts]*
- No n-gons; quads as far as possible, up to 20% triangles; poles above five edges strongly discouraged and must be declared — [specification](https://resources.turbosquid.com/?p=18647). Poles of six or more edges on curved surfaces were barred in version 2 — [Poles](https://blog.turbosquid.com/2013/08/16/checkmate-pro-v2-specification-poles/)
- Real-world scale, no isolated vertices, no coplanar faces; an inspector still looks at it — [checklist](https://blog.turbosquid.com/2013/09/11/checkmate-pro-v2-checklist/)

**Unity Asset Store** *[search extracts]*: guidelines last updated 20 May 2026 — [guidelines](https://assetstore.unity.com/publishing/submission-guidelines). A 2022 change requires models with many distinct geometries to be split into separate meshes and added a topology rule for organic models — [updates](https://assetstore.unity.com/publishing/release-updates). Unity's manual recommends assuming 1 unit = 1 metre — [manual](https://docs.unity3d.com/es/Manual/BestPracticeMakingBelievableVisuals1.html)

**Fab** *[search extracts]*: technical requirements last updated 17 March 2026 — [Fab](https://www.fab.com/technical-requirements). Uploads are scanned automatically — [Epic summary](https://dev.epicgames.com/documentation/fab/asset-file-format-and-structure-requirements-in-fab). Launcher matches textures by suffix (`_basecolor`, `_normal`, `_roughness`), recommends powers of two and avoiding more than 4K — [Launcher setup](https://dev.epicgames.com/documentation/fab/setting-up-assets-for-fab-in-launcher). Collision hulls `UCX_<Mesh>_00`, levels `<Mesh>_LOD0` — [StraySpark checklist](https://www.strayspark.studio/blog/game-ready-asset-checklist-blender-2026) (third-party)

### Inferences
- A `limits.json` per target (`khronos_3dc_web`, `roblox_accessory`, `vrchat_pc_good`, `vrchat_mobile_good`, `checkmate_pro`, `print_fdm`) with `source` and `checked_on` for every number lets the numbers be updated without touching code.
- Count what the target counts: exported triangles after modifiers, material *slots used*, and vertices after splitting at UV seams and sharp edges. Overlap rules differ (Roblox allows, Khronos forbids), so UV overlap must be a profile setting.
- Best delivery test: export, re-import into an empty scene, then compare size, triangles, material names, bone names, animation length and image sizes. This needs no third-party tool.

### Gaps
- Unity and Fab numbers (path length, texture and file caps, naming) unread; the hosts are blocked. No public IKEA rule set was found.
- Amazon figures (200,000 triangles, 5 MB) come only from vendor blogs that disagree with each other, so they are left out of the tables.

## 5. Is there an asset specification to follow, and what goes wrong in agent pipelines?

### Takeaway
No published cross-profile "asset brief" standard was found. The nearest usable parts are the Khronos auditor schema (limits), 3D Commerce targets (profiles) and BlenderWorld's rubric format (requirements with evidence). The most important lesson from the 2026 studies: agents pass their own checks while the work is wrong, because the check was written from their reading of the brief instead of the brief itself.

### Cited Findings

**Formats that exist**
- Auditor schema: JSON of minimum, maximum and required flags, plus a separate product file with real dimensions and a percent tolerance — [README](https://github.com/KhronosGroup/gltf-asset-auditor/blob/main/README.md) *[source read]*
- 3D Commerce says the publishing target "should be specified in the asset metadata" and that variants come from one high-resolution base asset — [PublishingTargets.md](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines-1.0/full-version/sec99_PublishingTargets/PublishingTargets.md)
- **BlenderWorld** (Qwen, October 2026; 223 tasks, 2,651 yes/no criteria). Each criterion has `id`, `criterion`, `pass_condition`, `fail_condition`, `importance_weight` (1 to 3) and `evidence_type` (`render`, `scene_summary`, `either`) — [dataset.md](https://github.com/QwenLM/BlenderWorld/blob/main/docs/dataset.md). 1,544 of the 2,651 need scene inspection rather than pictures — [paper, appendix B](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf) *[source read]*
- It renders 8 views chosen by the judge at 1024 × 1024, 64 samples, and scores half on criteria and half on eight visual ratings, among them "absence of floating or intersecting parts" — [README](https://github.com/QwenLM/BlenderWorld/blob/main/README.md), [paper](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf)

**What goes wrong**
- Best model: 79.9 average, yet every criterion met in only 42.2% of tasks — [paper](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf). 143 tasks reach 90% of the weight but only 94 reach 100%.
- Four recurring faults (paper, section 5.3.3): missing interaction; content that only works from the submitted camera (people were flat photo cards that "vanish in side view"); distorted fine anatomy (finger-like paws); missing contact (a body floating above grass).
- **Specification drift in a self-check:** the brief asked for 150 mm wooden legs *with* casters; the agent built 102 mm of wood plus 48 mm of caster, then its own `verify.py` measured floor to frame, 150.0 mm, "ok". The wood was 32% short (paper, appendix E.8).
- **Checking the wrong thing exactly:** another agent aligned markers to about 1e-7 and never measured the gap under the body (same appendix).
- 3DCodeBench (Google DeepMind and USC, May 2026, Blender 5.0): failures come mostly from API mismatches; successful renders still show disconnected or floating parts — [arXiv 2606.01057](https://arxiv.org/abs/2606.01057) *[search extract]*. Some feedback additions, such as retrying with the error text, gave negative or mixed results — [same paper](https://arxiv.org/pdf/2606.01057) *[search extract]*
- CodeGen-3D: a critic that looks at renders reduced misplaced parts and attribute drift versus one-shot generation — [IEEE Access 2026](https://scholarworks.sjsu.edu/cgi/viewcontent.cgi?article=7835&context=faculty_rsca) *[search extract]*
- One developer added object dimensions to scene reports and still wrote "my trees sometimes float!" — [Google AI forum](https://discuss.ai.google.dev/t/project-showcase-control-blender-3d-using-gemini-llms-via-model-context-protocol-mcp/110424) *[search extract]*

**How the main MCP server works now** (blender-mcp, renamed mcp-for-blender)
- Offers `look` with several angles, wireframe and X-ray, so the AI "checks its own work"; measured facts come from `get_scene_info` (quads, triangles, n-gons, non-manifold and boundary edges, poles) — [README](https://github.com/ahujasid/mcp-for-blender/blob/main/README.md), [retopology guide](https://github.com/ahujasid/mcp-for-blender/blob/main/src/blender_mcp/guides/retopology.md) *[source read]*
- Its scene guide: scale from the bounding box "not by eye", set on the ground with `location.z -= min_z`, check it does not intersect its neighbours — [scene guide](https://github.com/ahujasid/mcp-for-blender/blob/main/src/blender_mcp/guides/scene.md). These are advice; no pass/fail gate, brief format or print check was seen in its guides.
- Its budgets: hero character 15 to 50 thousand triangles, prop 500 to 5,000, background 50 to 500 — [retopology guide](https://github.com/ahujasid/mcp-for-blender/blob/main/src/blender_mcp/guides/retopology.md)
- The most-commented issues are about connections, timeouts and broken names such as a missing "Principled BSDF" key, not art quality — [issue list](https://github.com/ahujasid/mcp-for-blender/issues?q=is%3Aissue+sort%3Acomments-desc). An open issue reports that a rejected script comes back marked as success — [507](https://github.com/ahujasid/mcp-for-blender/issues?q=is%3Aissue+quality+OR+wrong+OR+floating+OR+accuracy+OR+modeling)

### Inferences
- **Minimum brief a tool can check** (new proposal, assembled from the parts above):

```json
{"asset": "side_table", "profile": "print_fdm|game|web|hero_render|animation",
 "size_mm": {"x": 400, "y": 400, "z": 550, "tolerance_pct": 1},
 "parts": [{"name": "leg_wood", "count": 4, "quote": "150 mm wooden legs with brass casters",
            "measure": "part_height_mm", "value": 150, "tolerance_pct": 1}],
 "shells": {"mode": "single|assembly|print_in_place", "count": 1},
 "limits": "khronos_3dc_web", "references": [{"file": "front.png", "view": "front"}],
 "deliver": ["blend", "glb"], "checks_not_run": []}
```

- **Rules that answer the observed faults:**
  1. Every measured requirement keeps the user's own words in `quote`, and names the *part* measured, not the assembly.
  2. Measure on the re-imported deliverable with code that does not reuse the builder's variables.
  3. Contact gate: every part must touch or overlap another part or the ground, or be listed as deliberately loose. Suggested limit 0.1% of the asset height.
  4. Side-view gate: compare silhouette area from the front and from 90 degrees; near-zero depth flags a flat card.
  5. Any `must` fault fails the asset. Never average; BlenderWorld shows 90% scores hiding a missed requirement.
  6. Report "not checked" as its own state.
- Profiles worth having: `hero_render` (no face limit; shading, contact and silhouette matter), `web`, `game`, `animation` (deformation test), `print_*`.

### Gaps
- LL3M, SceneCraft and BlenderGym repositories were not opened. No survey of user complaints about *artistic* quality from MCP tools was found.
- 3DCodeBench was not read in full.

## 6. Comparing a model with reference pictures: what is dependable, and what tolerance is sensible?

### Takeaway
Silhouette overlap (IoU) is dependable for a single object only when the camera matches; a 1% shift of the frame or 5 degrees of turn costs as much as a real modelling fault. Normalise for position and size, search the camera first, and pair the score with measured proportions. No study was found that sets a human-validated IoU threshold for this purpose.

### Cited Findings

**Sensitivity measured here** *[local test]*: 200 × 200 masks, camera 30 degrees round and 15 up, raw IoU / IoU after cropping both to their bounding box:

| Change | Monkey head | Chair (thin legs) | Block figure |
|---|---|---|---|
| Shift 1% of the frame | 0.94 / 1.00 | 0.83 / 1.00 | 0.91 / 1.00 |
| Shift 2.5% | 0.85 / 1.00 | 0.62 / 1.00 | 0.79 / 1.00 |
| Scale +5% | 0.91 / 0.98 | 0.85 / 0.93 | 0.91 / 0.98 |
| Turned 3 degrees | 0.97 / 0.96 | 0.89 / 0.89 | 0.98 / 0.95 |
| Turned 5 degrees | 0.95 / 0.94 | 0.85 / 0.85 | 0.96 / 0.93 |
| Turned 10 degrees | 0.90 / 0.89 | 0.75 / 0.75 | 0.94 / 0.93 |
| Perspective against orthographic | 0.91 / 0.91 | 0.80 / 0.70 | 0.93 / 0.94 |

Real faults with a perfect camera:

| Fault | IoU raw / cropped |
|---|---|
| One chair leg missing | 0.93 / 0.93 |
| Chair legs 10% longer | 0.97 / 0.92 |
| Chair legs 20% longer | 0.95 / 0.82 |
| Chair legs twice as thick | 0.81 / 0.82 |
| Figure's head 10% too large | 0.97 / 0.96 |
| Figure's head 20% too large | 0.95 / 0.94 |
| Figure's head 40% too large | 0.89 / 0.90 |

A missing leg (0.93) scores *better* than a correct chair turned by 5 degrees (0.85).

**Perceptual measures**
- PSNR, SSIM and LPIPS are sensitive to viewpoint, background, scale and crop, so one 2026 paper uses them only as helpers — [BTC3D, arXiv 2609.39709](https://arxiv.org/pdf/2609.39709) *[search extract]*
- 3DCodeBench: across 12 models, similarity of rendered views tracked human ranking closely: SigLIP-2 Pearson 0.964, DINOv3 Spearman 0.972 — [arXiv 2606.01057](https://arxiv.org/pdf/2606.01057) *[search extract]*. That ranks *models averaged over many objects*; it does not show that a score can pass or fail one object.
- DreamSim reports 96.16% agreement with people on its own image triplets — [DreamSim](https://arxiv.org/html/2306.09344v3) *[search extract]*. Two-dimensional pictures, not renders of models.
- GPTEval3D argues CLIP scores do not assess geometry and texture detail well — [CVPR 2024](https://openaccess.thecvf.com/content/CVPR2024/papers/Wu_GPT-4Vision_is_a_Human-Aligned_Evaluator_for_Text-to-3D_Generation_CVPR_2024_paper.pdf) *[search extract]*
- AI judges against people, BlenderWorld, 147 pairs with three reviewers each: best judge agreed 83.0% overall but 68.6% when the two works were close; Pearson 0.71. Others 77% falling to 56 to 59% — [paper, Table 6](https://github.com/QwenLM/BlenderWorld/blob/main/docs/BlenderWorld__Benchmarking_Visual_Agents_for_3D_Creation_from_Real_World_References.pdf) *[source read]*. So a model's opinion is good for finding large faults and near chance for choosing between two good versions.
- Silhouette IoU is in use for image-to-3D comparison (reference mask against rendered mask) without any report of its reliability — [manuscript study, arXiv 2604.08610](https://arxiv.org/pdf/2604.08610) *[search extract]*

### Inferences
- **Suggested procedure**, plain NumPy, no downloads:
  1. Get the reference mask (alpha, or a plain background). If the outline is uncertain, stop and say "not checked".
  2. Search the camera: turn ±15 degrees, tilt ±10, a few focal lengths, coarse then fine. Fit position and *uniform* size only. Never stretch width and height separately; that hides proportion faults.
  3. Report IoU, plus the largest outline distance as a share of object height, plus **where** it is. The place is more useful than the score.
  4. Compare 5 to 8 proportions: total width to height, and row-by-row width profile at tenths of the height.
- **Starting tolerances** (from the small test above; calibrate on real pairs):

| Measure | Good | Look | Wrong |
|---|---|---|---|
| IoU after camera search, compact object | 0.95 or more | 0.90 to 0.95 | below 0.90 |
| IoU after camera search, thin parts | 0.90 or more | 0.80 to 0.90 | below 0.80 |
| Any proportion against the reference | within 3% | 3 to 8% | over 8% |

- Count parts, holes and connected outline regions separately. IoU cannot see a missing leg reliably.
- Treat silhouette as a **warning**, not a gate, unless the reference is an orthographic drawing or a turnaround sheet with a known camera. Stylised drawings are often inconsistent between views, so a perfect match in all views may be impossible.
- Perceptual scores need large downloaded models. They suit comparing two versions of the same piece from the same camera, not a pass mark.
- After every change, compare the new render with the *previous* render from the same camera: exact registration makes IoU and pixel difference reliable, and it catches unintended damage.

### Gaps
- No published tolerance tied to human judgement for silhouette IoU on one object. The numbers here come from three simple shapes and one viewpoint.
- The camera search itself was not built or tested.

## 7. Shortlist: what to add to the scripts first

### Takeaway
Most of the value comes without any third-party program. Slicers and Khronos tools should be optional adapters that report "not checked" when absent.

### Cited Findings
- `mesh_check.printable()` today casts one ray from the centre of up to 3,000 faces with a fixed 1e-6 offset, reports several shells as "overlapping" without testing overlap, and has no self-intersection test — [mesh_check.py](../../skills/blender-modeling/scripts/mesh_check.py) *[read 30 December 2026]*

### Inferences
1. `self_hits()` as in section 1: within-shell, between-shell, coplanar, duplicate counts, scaled tolerance, with positions.
2. Per-shell signed volume and nesting depth; fail inverted outer shells, accept inward cavities; guard `recalc_face_normals`.
3. Thickness by ray *and* sphere on area-weighted points, with process profiles and the location of the worst point.
4. Hollow resin or powder prints: require escape holes (at least 3.5 mm; two for powder). A sealed cavity is an inward shell.
5. Export, re-import, compare size in millimetres. Write units into 3MF.
6. Slicer adapter parsing the strings and `result.json` listed in section 3; never trust PrusaSlicer 2.x exit codes.
7. `limits.json` profiles with source and date.
8. Brief file with `quote` fields and part-level measurements; contact and side-view gates.
9. Silhouette comparison as a located warning.
- Fault tests worth adding: unwelded clean sphere (must pass), exact duplicate shell (must fail), flush coplanar boxes, hollow ball with normals recalculated, sphere dented through itself (241 within-shell pairs in the local test), 2 mm slab (must not be called thin at its edges), wedge, model at millimetre scale in metres, vertex-sharing crossing of 1 mm.

### Gaps
- Costs on meshes above one million triangles were not measured.
