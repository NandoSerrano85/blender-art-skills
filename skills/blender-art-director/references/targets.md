# Three targets for a character: choose before building

Where a character sits between drawn and solid decides its camera, its face, its texture and its light. Choose first, and say it once:

```python
hero.build(parts, 'out/mio', 'stylized_toon', target='game')     # or hero.mark(parts, 'stylized_toon', target='game')
```

`game` is the usual choice: a free camera and a sun that moves. Nothing fills it in, a character with none is reported, and review sheets print what was said. The target is not the look: `pbr_ultra` and `stylized_toon` go with any of the three.

A character is what somebody said is one: `figure=`, `face=`, `kinds={'face': [...]}`, a target, or `figure.Head` and `figure.body` having built it (the property `kit figure`, which a glTF export with custom properties carries). Nothing is read from names alone.

Source: the scale and most of the table follow the overview "How to (Actually) Make Anime in 3D" by SunnyIsOnline with Dillon Goo, read by its transcript; the words are ours. The rows on light and cost are our reading of it and of the Guilty Gear Xrd talk.

## The table, and what does each cell today

"#" is an issue of this repository: nothing here does that part yet.

| | `drawn`: reads as 2D, as in Arc System Works' fighting games | `game`: anime that is plainly 3D, as in open-world games | `film`: a film cartoon |
|---|---|---|---|
| Camera | Chosen angles only, held by `drawing.overlay` | Any angle: `review.views` | Any angle: `review.views` |
| Face shade | Hand-edited normals, which `hero.build` keeps; making them: #148, #155 | `toon.round_normals`, done by `hero.build` in toon; for drawn shapes under a sun that moves, a face map (`face_map` of blender-cel-shading; `hero.build` does not keep it: leave that head out of it) | The mesh's own normals, which `hero.build` bakes and keeps |
| Face mesh | A fan of triangles at the mouth: #155 | Quads, as `figure.Head`; rings: #130 | As for `game` |
| Texture | Lines along a squared unwrap: #157 | Painted, read by `toon.toon(picture=)`; painted faces: #156; colour by material: #135 | `uv_bake.bake_hero_asset` with `pbr_ultra` |
| Light | One fixed light: `toon.light(name=)` | The world's sun, with `toon.light` turned to match | `studio.three_point` or `studio.golden_hour` |
| Cost | Very high, mostly by hand | Middle: `hero.build` and `hero.check`, face rows open | Ordinary: `hero.build` |

## Two mixes that cannot work

`figure_check.check` reports both; `hero.check` looks for them too.

- **Edited normals that snap under a sun that moves** (`figure_check.face_shade`). A ball or an egg gives one clean edge that moves smoothly, so edited normals are no fault in themselves. Flat groups of one direction are: they turn from lit to shade at once. Measured: how much of a face changes in one 5 degree step of the sun, beyond the same mesh without the edit. Sound heads reach 8.3 points, a fifth of the front flat gives 12. Over 10 is a should fix for `game` and a note with no target.
- **A fan of triangles at the mouth with unedited normals** (`figure_check.mouth_fan`). With a side sun it shows as a star of spikes. It looks for 15 or more triangles at one point at the mouth, nearly flat and looking to the front; sound heads reach 14. The kit builds no fan.

The first call also notes a ball over parts that stick out, for every target: ears in it are shaded dark toward the sun.

## What is looked at

A face part is an object `figure.Head` built, one with `head` or `face` in its name, or one given as `face=`. Toon rounds the ones named so or given. **A head that is not the kit's needs `face=[...]` or `target=`, or it is not looked at.**

Not found: a drawn patch on under about a fifth of the front, a smaller one on a face turned away from -Y, a fan of long quads or on a steep snout or narrow muzzle, and a head joined to its body without eye objects. An object hidden from the viewport is not looked at when it has modifiers.

The measurements are in the repository, `research_notes/Drawn game or film/`.
