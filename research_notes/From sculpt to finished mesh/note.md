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
1. Extend `quads`: `quads.skin` is openings capped, voxel skin, QuadriFlow, laid back on the sculpt; `quads.compare` is the two-way report in mm and % with the lost parts. `quads.remesh` is unchanged for its callers.
2. Up to five tries, each on another input: 8, 8 thickened, 24, 40 thickened and 16 thickened faces of rough skin to a quad. A try is the last when nothing is lost or narrowed, nothing stands more than 2 % off, nothing crosses, the pieces are as the sculpt has them and it is closed.
3. The choice between tries: one that holds together before one that does not; then the one with no pieces melted together; then the share of the sculpt lost plus what stands off over 2 %; then crossing faces; then how much a thin part narrowed; then p99.
4. A part counts as lost where the sculpt is farther from the result than 1.5 % of its size or one whole quad, whichever is more.
5. Symmetry only when asked. QuadriFlow leaves the two halves unsewn, each often closed by a lid of its own in the mirror plane: the lids are deleted, each border point is paired with its mirror image on the other half, and pairs are welded or, across a gap of at most a quad, bridged. Nothing is filled. A try that cannot be sewn into one piece, or comes out inside out, is thrown away; where none can, the skin is laid without symmetry and that is said.
6. Openings up to three quads across, and under 15 % of the size, are capped in a copy and named; a wider one is refused unless `close_openings=True`. Distances are measured against the sculpt as it is.
7. A skin that leaves any point more than 1 % of the size away is reported as the best try, with the place.
8. No smoothing of the input (`calm=False`): on a voxel skin it took small detail off.
9. Shrinkwrap `NEAREST_SURFACEPOINT` in the hand retopology set-up.

## Thickening what is thin
QuadriFlow spreads its faces evenly, so an ear gets too few. Trial: the rough skin pushed out along its normals, by up to 0.3 of a quad, where what is behind is thinner than three quads; the points are laid back on the sculpt after. Every try thickened against every try plain:

| Mesh, faces | Plain: parts lost, p99 mm, s | Thickened: parts lost, p99 mm, s |
|---|---|---|
| Creature 6,000 | 3, 3.27, 97 | 0, 1.96, 15 |
| Five shells 6,000 | 3, 3.35, 158 | 0, 2.72, 110 |
| Horned head 5,000 | 2, 3.49, 74 | 1, 3.03, 84 |
| Hand 5,000 | 0, 1.04, 10 | 0, 1.13, 9 |
| Chair 5,000 | 0, 4.87, 11 | 0, 4.17, 13 |

At 0.6 of a quad it was worse than at 0.3 (webs, crossing faces). On the hand plain is a little better, so thickening does not replace the plain input: both are among the tries and the score picks. An own share of the budget for thin parts was not built: QuadriFlow has no local density.

## What the sheets show
Made by `sheets.py` on 5.3.1. `ball.jpg` to `shells.jpg`: sculpt, wire, result, distance in colours. `review.jpg`: the shapes the first review round broke the skin with, sculpt beside skin.

| Mesh | Faces asked / got | Missed, max / p99 (mm) | Lost parts |
|---|---|---|---|
| Ball | 2,000 / 1,827 | 2.4 / 0.9 | 0 |
| Head | 2,000 / 1,954 | 5.1 / 0.7 | 0 |
| Rock | 2,000 / 1,939 | 36 / 18 | 0 |
| Creature | 6,000 / 5,850 | 5.2 / 2.0 | 0 |
| Five shells | 6,000 / 5,627 | 9.2 / 1.9 | 0 |
| Dumbbell | 1,500 / 1,440 | 2.3 / 1.2 | 0 |
| Chair | 5,000 / 4,958 | 5.4 / 2.8 | 0 |
| Sleeve, 8 mm wall | 1,500 / 1,482 | 1.5 / 0.4 | 0 |
| Horned head | 5,000 / 4,824 | 11.0 / 3.5 | 2 |
| Sword, 1 m, blade 50 x 6 mm | 1,500 / 1,418 | 8.8 / 6.7 | 0 |

What is weak:
- The sword's blade comes out wavy and in places 35 of 50 mm wide; at 5,000 faces it was worse (24 of 50 mm, 5 parts lost). The skin says so with both widths. The voxel step wears thin edges off, and laying the points back does not bring them out.
- The chair's slats and the dumbbell's bar are wavy.
- The horned head loses two small parts and has 6 crossing faces; the five shells have 16.
- The sleeve's rim is uneven; the chair's sharp edges are rounded.
- The rock's sharp cuts come out chamfered and its fine roughness smoothed. A normal map has to carry them.
- The ball's fine bumps and the head's nostril are smoothed away.
- The edge flow ignores the features: no rings round eyes or mouth. Draw those by hand.
- The figures in the two tables above (thin parts, budgets) and the times were measured before the second review round; the picture differs by a few millimetres since.

## Same result, and cost
The same input gave the same mesh twice in one run and in two processes (ball, creature, five shells, measured before the thickened tries). It is not promised: where faces of a try cross, Blender's voxel remesh and QuadriFlow can differ from run to run. `quads.remesh` gives the same mesh as before this work on 20 models (blobs, the five meshes, the kit's body, head, garment and parts).

| Sculpt (triangles) | Faces asked | One try (s) | `skin` as a whole (s) |
|---|---|---|---|
| 100,000 | 2,000 / 6,000 / 16,000 | 7 / 11 / 34 | 11 / 93 / 58 |
| 500,000 | 2,000 / 6,000 / 16,000 | 21 / 33 / 48 | 49 / 103 / 220 |

## A budget for a thin part
The creature's ears and tail, by face count (parts lost, worst point in mm):

| Faces | 2,000 | 4,000 | 6,000 | 10,000 | 16,000 | 24,000 |
|---|---|---|---|---|---|---|
| Symmetric | 0, 9 | 0, 8 | 0, 5 | 0, 4 | 2, 15 | 0, 3 |
| Not | 3, 21 | 1, 10 | 3, 9 | 0, 4 | 0, 4 | 0, 3 |

More faces is not a promise: symmetric at 16,000 is the worst of its row. An ear skinned as an object of its own held at 600 faces (4.5 mm), lost a part at 300, and lost 7 small ones at 1,200 (measured before the thickened tries). QuadriFlow has no local density, so a fused sculpt cannot be given a share by part: make the thin part an object and skin it with its own count.
