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
| Roof | 45°, slab 0.14, eave 0.4, verge 0.3, two cells deep | (H) at 45° a one-cell run rises one cell's half: 2 m |

**Origin, not as the issue said.** The issue puts it on a grid corner. At a corner, a quarter turn moves the piece into the next cell,
and each turn needs its own offset. At the middle of the cell's floor a turn keeps the piece in its cell, the cell's corners are
still on the grid, and it is what [London] describes. A script or a GridMap places every piece with one rule.

**How corners close.** A corner is a piece of its own, not two walls crossed. `corner_out` is two legs cut on the diagonal;
`corner_in` is the square post left between the two walls of its neighbours. Faces that touch a neighbour are left out.

**How the roof lies on a modular wall.** It is its own layer, one level above the last walls, and sits on their top edge. The eave and
verge reach out of the cell (declared, so the check allows it). Each slope piece carries half the ridge cap and half the ridge beam,
both flat where they meet, so the light does not crease at the seam. Beside a lower roof an end piece becomes a plain one; against a
taller wall it becomes an abutment.

**One trim sheet.** 512 × 4096 pixels at 256 a metre, one cell wide, so a strip repeats from piece to piece. Wall strips are laid by
height and length; dirt is a vertex colour by height alone, so it cannot step at a seam. The same picture goes on the toon material.

## Weak, or not there yet
- No roof valleys: where two wings meet, one roof runs against the other. Roofs are only two cells deep.
- The door leaf is part of the piece; it does not open.
- Dirt is not in the toon look.
- Not tried yet: the export to .glb with instances, Godot, ink lines on the seams. These follow the gate.

## Sources
- [Skyrim] Burgess and Purkeypile, GDC 2013: <https://gamedeveloper.com/design/skyrim-s-modular-approach-to-level-design>
- [London] <https://ianlondon.github.io/posts/modular-level-kit-geometry>
- [Fortnite] <https://dev.epicgames.com/documentation/en-us/fortnite/architectural-modeling-guidelines-in-unreal-editor-for-fortnite>
- [Roblox] <https://create.roblox.com/docs/tutorials/3D-art/assembling-modular-environments>
- [GridMap] <https://docs.godotengine.org/en/4.6/classes/class_gridmap.html>
