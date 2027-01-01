# Three targets for a character: choose before building

Where a character sits between drawn and solid decides its camera, its face, its texture and its light. Choose first, and say it once:

```python
hero.build(parts, 'out/mio', 'stylized_toon', target='game')     # or hero.mark(parts, 'stylized_toon', target='game')
```

`game` is the usual choice: a free camera and a sun that moves. Nothing fills it in. A character with none is reported, and every review sheet prints what was said. The target is not the look: `pbr_ultra` and `stylized_toon` (the mode) go with any of the three.

Source: the scale and most of the table follow the overview "How to (Actually) Make Anime in 3D" by SunnyIsOnline with Dillon Goo, read by its transcript; the words are ours. The rows on light and cost are our reading of it and of the Guilty Gear Xrd talk, not a table the source gives.

## The table, and what does each cell today

"#" is an issue of this repository: nothing here does that part yet.

| | `drawn`: reads as 2D, as in Arc System Works' fighting games | `game`: anime that is plainly 3D, as in the open-world and action games | `film`: a film cartoon |
|---|---|---|---|
| Camera | Chosen angles only; it breaks from others. `drawing.studio` and `drawing.overlay` hold the drawn views; `review.views` shows what the others look like | Any angle, free. `review.views`, and `show.turntable` of blender-presentation | Any angle. The same two |
| Face shade | Normals edited by hand, shapes cut into the mesh. Not built: #148, #155 | The source: a black and white face map, normals left alone. No map yet: #148. Today `toon.round_normals`, an egg, which holds up under a moving sun (below), and `toon.paint` for spots always lit or shaded | Ordinary: the mesh's own normals, `toon.toon` or a baked material |
| Face mesh | A fan of triangles round the mouth. Not built: #155 | Ordinary quads. `figure.Head` is a grid of quads, without rings round eyes and mouth: #155, #130 | As for `game` |
| Texture | Islands squared, lines along the grid. Not built: #157. Lines from the mesh: `toon.ink`, `toon.creases` | Painted. `toon.toon(picture=...)` reads a painted picture; `uv_bake.bake_hero_asset` bakes one. No painted face yet: #156 | A film's way: `uv_bake.bake_hero_asset` with `mode='pbr_ultra'`, or `pbr.material` |
| Light | One fixed light a character: `toon.light(direction, name=...)`, then `toon.toon(..., light=name)` | The world's light. Toon tones follow the empty of `toon.light`, not a lamp: turn it with the sun. For an engine, `toon.look` | The world's light: `studio.three_point`, `studio.golden_hour` |
| Cost | Very high, all by hand. The parts that make it are mostly not built | Middle. `hero.build` does parts, bake and checks; the face rows are open | Ordinary. `hero.build` |

## Two mixes that cannot work

`figure_check.check` reports both; `hero.check` looks for them too.

- **Edited normals that snap under a sun that moves** (`figure_check.face_shade`, for `game` and when no target is stated). Edited normals are no fault in themselves. A ball or an egg (`toon.round_normals`) gives one clean edge that moves smoothly, at every one of eight sun directions, cleaner than the head's own. Flat groups of one direction are the fault: a group turns from lit to shade all at once. The measure is how much of a face part, or of its front half, changes in a 5 degree step of the sun, beyond what the same mesh does without the edit: at most 2.6 points on sound heads, box shaped and low-poly ones included, and 12 and more with a fifth of the front flat. A should fix from 10 when the target is `game`, a note when none is stated. A smaller patch is not found.
- **A ball over parts that stick out** (the same call, a note). Ears in the ball are lit as if they were part of it, dark toward the sun. Reported when over 5 % of a face part's largest piece is turned more than 75 degrees from its surface. Glasses or a mask joined to a head are pieces of their own.
- **A fan of triangles at the mouth with unedited normals** (`figure_check.mouth_fan`, every target; with a side sun it shows as a star of spikes round the mouth). It looks for 12 or more triangles meeting at one point in the lower middle of the face; sound heads, triangulated or decimated, reach 10. A fan made of long four-sided faces is not found. The kit builds no fan, so this is for heads from elsewhere.

A face part is an object with `head` or `face` in its name, or one listed in `kinds={'face': [...]}`. A figure whose head is one mesh with its body is not looked at.

The measurements behind these limits are in the repository, `research_notes/Drawn game or film/`.
