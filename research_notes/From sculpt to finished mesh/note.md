# From sculpt to finished mesh: what Blender 5 does without a window

Measured on the `bpy` module, Blender 5.0.1 and 5.3.1, 4-core Linux, 1 January 2027, on five meshes made by `probe.py`: a sculpted ball (82,000 triangles, 29 cm), a rock with flat cuts (114 cm), a creature with 6 mm ears (51 cm), a mesh of five shells (56 cm) and the kit's head. Distances are from 20,000 surface samples, both ways. Numbers came out the same on both versions unless said.

## Voxel remesh
- 0.1 to 0.3 s for 20,000 to 300,000 faces out; 1.5 s from a 1.3 million face input (Decimate to 65,000 takes 16 s, so voxel comes first).
- Follows the sculpt within 0.2 to 7 mm on these meshes. All quads, no use as a finished mesh: 37 to 61 % of the points are poles.
- Overlapping shells become one skin. A floating shell stays its own.
- A hole is not closed: a ball with one hole became 72 shells of junk. Fill holes first.
- A 2 mm plate survives a 4 mm voxel.

## QuadriFlow
- **It refuses any mesh with an edge under 0.0001 Blender units** ("needs to be manifold and have face normals that point in a consistent direction"), and a voxel skin has such edges. It does nothing but print a warning and return `CANCELLED`. Scaled to about 100 units it accepted every mesh. `quads.remesh` already scales to 10 units.
- 0.9 s at 2,000 faces, 4 s at 6,000, 13 s at 16,000. Ball: p99 0.96 mm at 2,000, 0.30 mm at 8,000.
- The face count lands within about 10 % of the target.
- The same input and seed give the same mesh; another seed gives another.
- `use_mesh_symmetry` does nothing unless the mesh itself has `use_mirror_x` set; with it the two halves match to 0.0 mm.
- `use_preserve_sharp` on the rock left 22 non-manifold edges. Not a default.
- An input denser than about 8 times the target does not help and can hurt (ball: 3 s and p99 0.9 mm at 100,000 faces in, 13 s and 1.1 mm at 350,000).
- **It can lose whole parts, and differently on each input.** Creature at 2,000 faces, worst point of the sculpt from the result: 39 mm with an input of 8 or 32 times the target, 200 mm with 4 or 16. At 6,000: 7 mm at 8 times, 37 mm at 16 times. Once it made spikes 85 mm off the head.
- So a default cannot be one run: try two or three inputs and keep the one that stays nearest.

## Shrinkwrap after it
`NEAREST_SURFACEPOINT`, `PROJECT` and `TARGET_PROJECT` changed the distances by under 0.1 mm: the points already lie on the surface and the error is the chord between them. `NEAREST_VERTEX` gave worse corners (p95 19 degrees off square against 13). Only a face budget buys small features.

## Decimate
Nearest to the sculpt by far (ball 4,000 triangles: 0.6 mm against 4 mm for 2,000 quads), 0.1 to 1.2 s, but triangles with poles at 60 to 95 % of the points. Not a route to a quad skin.

## Measuring "what was lost"
Where shells overlap, part of the sculpt lies inside another shell and no skin should reach it: counted, that read as 41 mm "lost" on the five-shell mesh. Samples inside another closed shell have to be left out of the sculpt-to-result direction.

## Multires and its bake
- `multires_subdivide`: level 4 of 1,900 faces (490,000) in 0.5 s.
- `multires_reshape` from a dense copy that was shrinkwrapped: 0.1 s, p99 from 1.5 mm to 0.02 mm. This is the way from a skin to multires levels. A Shrinkwrap applied above Multires finishes without error but is not how the levels are written.
- Bake: `scene.render.bake.use_multires = True`, `bake.type = 'NORMALS'`, `object.bake_image()`, on both versions. The old `render.use_bake_multires` is gone.

## What the skills already have
`quads.remesh` (QuadriFlow with retries and the scale-up), `quads.fit` (how far the light mesh strays) and `uv_bake.bake_hero_asset`. Run on the creature, `quads.remesh` lost up to 203 mm at 2,000 faces and 52 mm at 6,000.

## Decisions
1. Extend `quads`: `quads.skin` is holes filled, voxel skin, `quads.remesh`, laid back on the sculpt; `quads.compare` is the two-way report in mm and % with the lost parts. `remesh` gets `mirror` and `calm` arguments.
2. Input to QuadriFlow 8 times the target. While parts are lost it is tried again at 24, 40, 16 and 4 times. It stops when under 0.1 % of the samples are lost; the try that loses the least is kept, then the one with the smallest p99. Two extra tries were not enough for the creature's ears: at 6,000 faces, symmetric, the worst point went from 17 mm to 10 mm with five.
3. A part counts as lost where the sculpt is farther from the result than 1.5 % of its size or one whole quad, whichever is more.
4. Symmetry only when asked (`symmetric=True`), with the mesh flag set; say when the sculpt itself is not symmetric. QuadriFlow leaves the two halves unsewn (up to 5 mm apart on the creature), so the border is put on the plane and welded.
5. No smoothing of the input (`calm=False`): on a voxel skin it took small detail off.
6. Shrinkwrap `NEAREST_SURFACEPOINT` in the hand retopology set-up.
7. Openings are capped in a copy and named with width and place. One wider than 15 % of the size is refused unless `close_openings=True`: a script cannot tell a hood or a cup's rim from the open bottom of a bust. The skin over a cap is left out of both distances.
8. A skin that leaves any point more than 1 % of the size away is reported as the best try, with the place.

## Same result, and cost
The same input gave the same mesh twice in one run and in two processes (ball, creature, five shells). `quads.remesh` gives the same mesh as before this work on 20 models (blobs, the five meshes, the kit's body, head, garment and parts).

| Sculpt (triangles) | Faces asked | One try (s) | `skin` as a whole (s) |
|---|---|---|---|
| 100,000 | 2,000 / 6,000 / 16,000 | 8 / 12 / 48 | 32 / 90 / 53 |
| 500,000 | 2,000 / 6,000 / 16,000 | 27 / 49 / 80 | 56 / 157 / 369 |

## A budget for a thin part
The creature's ears and tail, by face count (parts lost, worst point in mm):

| Faces | 2,000 | 4,000 | 6,000 | 10,000 | 16,000 | 24,000 |
|---|---|---|---|---|---|---|
| Symmetric | 4, 16 | 0, 9 | 3, 10 | 0, 7 | 1, 9 | 0, 7 |
| Not | 4, 41 | 1, 10 | 3, 17 | 0, 5 | 0, 3 | 0, 3 |

More faces is not a promise. Not symmetric, everything held from 10,000 in these runs; symmetric at 4,000, 10,000 and 24,000 but not between. An ear skinned as an object of its own held at 600 faces (4.5 mm), lost a part at 300, and lost 7 small ones at 1,200. QuadriFlow has no local density, so a fused sculpt cannot be given a share by part: make the thin part an object and skin it with its own count.

## What the sheets show
Made by `sheets.py` on 5.3.1. Each sheet is the sculpt, the wire, the result and the distance in colours.

| Mesh | Faces asked / got | Missed, max / p99 (mm) | Lost parts |
|---|---|---|---|
| Ball | 2,000 / 1,624 | 5.2 / 1.4 | 0 |
| Head | 2,000 / 1,744 | 3.3 / 0.8 | 0 |
| Rock | 2,000 / 1,801 | 52.9 / 22.5 | 4, small |
| Creature | 6,000 / 5,992 | 10.2 / 3.3 | 3, worst 10 mm |
| Five shells | 6,000 / 5,640 | 12.7 / 3.4 | 3 |

What is weak:
- Thin parts stay the weakest. The creature's ear edges are wavy and there is a kink at the root of the tail.
- The rock's sharp cuts come out chamfered and its fine roughness smoothed; the small corners are reported as lost. A normal map has to carry them.
- The ball's fine bumps and the head's nostril are smoothed away.
- The edge flow ignores the features: no rings round eyes or mouth. Draw those by hand.
- Where parts keep being lost all five tries run: up to about 100 s, against 2 to 15 s for the easy meshes.
- QuadriFlow's face count lands up to 20 % under what was asked.
