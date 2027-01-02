# A modular kit on a grid: the sizes and rules behind `kit.py`

2 January 2027. Issue 60.

**How each source was read.** This session's network refused the pages below, so none was read in its own text.
**(S)** = read in a web search's summary of the page linked. **(R)** = from this repository. **(H)** = set here, our own choice; no source claimed.
Check (S) against the page before resting a decision on it.

## What others do
| Point | How |
|---|---|
| Fix the footprint first: a box every piece fits into, and a grid built on it; finer parts on a subgrid | (S) [Skyrim] |
| The origin in one agreed place on every piece; walls need real thickness, not a single face | (S) [London] |
| A wall one cell wide, about 3/4 as tall, centred on a wall plane; roofs as their own list of pieces; trim must not stick out of the size | (S) [Fortnite] |
| One pivot rule for the whole set, or pieces cannot be swapped | (S) [Roblox] |
| A grid cell has one size in x, y, z; by default Godot centres an item in its cell on all three | (S) [GridMap] |
| Seams where two meshes meet can catch a rolling or walking body; a T join is the fault to hunt | (R) issue 60 |

## Our grid
| What | Choice | Why |
|---|---|---|
| Cell | 2 × 2 m | (H) a door of 1.0 m with wall each side; a room of 2 × 2 cells is 4 × 4 m |
| Storey | 3.0 m floor to floor | (H) a figure of 1.7 m under 2.8 m, a band between storeys |
| Ground floor | 0.3 m above the ground | (H) a plinth and two steps of 0.15 m, inside (R) the stair rises of the Architecture note |
| Wall | 0.30 m thick | (R) the default of `house.Plan` |
| Wall face | 0.06 m inside the cell line | (H) plinth, band, sills and corner stones stand proud and stay inside the cell |
| Openings | all 1.0 m wide, middle of the wall; sill 0.9, head 2.1 | (H) and (R) one head line, so every wall is cut at the same places |
| Origin | the middle of the cell, at its storey's floor | (H), see below |
| Roof | 45°, slab 0.14, eave 0.4, verge 0.3, two or four cells deep | (H) at 45° a run of one cell (2 m) rises 2 m |

**Origin, not as the issue said.** The issue puts it on a grid corner. At a corner, a quarter turn moves the piece into the next cell,
and each turn needs its own offset. At the middle of the cell's floor a turn keeps the piece in its cell, the cell's corners are
still on the grid, and it is what [London] describes. A script or a GridMap places every piece with one rule.

**How corners close.** A corner is a piece of its own, not two walls crossed. `corner_out` is two legs cut on the diagonal;
`corner_in` is the square post left between the two walls of its neighbours. Faces that touch a neighbour are left out.

**How the roof lies on a modular wall.** It is its own layer, one level above the last walls, and sits on their top edge. The eave and
verge reach out of the cell (declared, so the check allows it). Each slope piece carries half the ridge cap and half the ridge beam,
both flat where they meet, so the light does not crease at the seam. Beside a lower roof an end piece becomes a plain one; against a
taller wall it becomes an abutment.

**Corners of roofs.** The hip and the valley are the plain slope, cut on the cell's diagonal and laid over it, so their sides are
those of the slopes beside them and no seam needs a special case. The two slopes beside a valley are mitred at the eave.

**One trim sheet.** 512 × 4096 pixels at 256 a metre, one cell wide, so a strip repeats from piece to piece. Wall strips are laid by
height and length; dirt is a vertex colour by height alone, so it cannot step at a seam.

## Where houses touch
A wall stands 6 cm inside its cell, for the plinth and the sill. Between two houses that left 12 cm of daylight. The corner piece at
such a joint now carries its front wall to the cell's line and half a column of stones; the neighbour's brings the other half.
`kit_check.party_joints` shoots 180 rays through each joint.

## What is reused from house.py, and what is not
| Reused | Not reused, and why |
|---|---|
| Frames, glass, sills, lintels, the door leaf and its handle (`house._fittings`) | The walls: `house` builds one closed wall round a whole plan, and a kit needs it cut at fixed places with open seams |
| The mesh of shared points (`house._Mesh`), the object maker for the fittings | The roofs: `house` solves one roof over one outline; a kit needs one cell of slope that meets any other |
| The figure of `examples/cottage.py`, for scale | Materials and UVs: `house` has one material a thing, the kit one sheet for all |

## In toon and in a game
- Each strip names its own shade colour; `kit trim shade` is the sheet as it looks in shade.
- Cast shadows in Blender: Eevee, with `toon.light(..., cast=True)`. A file carries neither the toon material nor ink lines. In an
  engine the shadows are its own, from its sun's shadow map, and move with the sun. `scripts/kit_godot.gd` of the skill has a two-tone shader of
  eight lines that reads both pictures. Godot 4.6, Forward+: matched Blender by eye; its OpenGL renderer came out washed out.
- What the engine lights itself (the ground, a figure) matches Blender's toon with ambient light `#c5c3f2` at energy 1.0 and a sun of
  `#dfe179` at energy 1.0, set for a sun about 37° high: the ground in shadow then measures `#958f9d` in both. With the dim ambient
  first tried it was nearly black. Another sun height needs another sun colour (ambient + sun × cosine = white).
- Ink is not in the Godot pictures.

## Measured: a street of ten houses (`python examples/town.py out glb`)
| What | Number |
|---|---|
| Pieces placed | 380 |
| Meshes (one a piece and form) | 83 |
| Materials, pictures | 1, 1 (512 × 4096) |
| Triangles as drawn | 81,068 |
| `.glb` | 2.5 MB |
| Godot GridMap | 380 of 380 placed again, 81 of 83 items with a collision shape, 5 GridMaps (one piece a cell each), worst distance from Blender's place under 0.1 mm |

Draw calls, measured by the reviewer of the pull request in Godot 4.6 at eye height, on a software driver, on the first form of the
street (no party walls, fewer add-ons):

| Houses | Placed as | Shadow | Forward+ | Mobile | Triangles |
|---|---|---|---|---|---|
| 10 | loose | no | 55 | 306 | 77,025 |
| 10 | GridMap | no | 134 | 134 | 48,736 |
| 10 | loose | yes | 527 | 600 | 357,751 |
| 10 | GridMap | yes | 633 | 263 | 231,334 |
| 50 | GridMap | yes | 1,987 | 1,422 | 611,415 |
| 200 | loose | yes | 1,048 | 7,797 | 1,654,912 |
| 200 | GridMap | yes | 3,876 | 3,263 | 1,101,675 |

So GridMap helps on the Mobile renderer and costs more on Forward+. Ten houses are fine for a phone; two hundred want blocks joined
into one mesh and levels of detail, which the kit does not make. Frame times were not taken, and no real phone was used.

## Weak, or not there yet
- A roof turns an L and no T; deep roofs turn no corner; an end against a taller wall for part of its depth is not built. A house
  two cells deep beside one four deep keeps its gable, and their verges cross.
- 2 m, 3 m and the 0.3 m base are fixed.
- A yard one cell wide between two roof corners is refused: its slope would need a cut on both sides.
- No sag or unevenness in ridges or eaves: a piece is the same wherever it stands. Chimneys and ridges are of one kind, and there is no lean-to.
- Windows have one size, square or arched. Runs of the same piece repeat the same plaster.
- No collision shapes and no levels of detail in the `.glb`. The walk check of issue 61 has not been run on a kit house.

## Sources
- [Skyrim] Burgess and Purkeypile, GDC 2013: <https://gamedeveloper.com/design/skyrim-s-modular-approach-to-level-design>
- [London] <https://ianlondon.github.io/posts/modular-level-kit-geometry>
- [Fortnite] <https://dev.epicgames.com/documentation/en-us/fortnite/architectural-modeling-guidelines-in-unreal-editor-for-fortnite>
- [Roblox] <https://create.roblox.com/docs/tutorials/3D-art/assembling-modular-environments>
- [GridMap] <https://docs.godotengine.org/en/4.6/classes/class_gridmap.html>
