# Pitfalls: architecture

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Size

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The figure does not fit the door, or the door is a barn's | Sizes guessed, or a scale left on the house | Leaf about 0.8 by 2.0 m; apply or remove the scale | `house_check.scale` |
| Bricks the size of doors, or smeared along a wall | UVs from 0 to 1 per face, or not laid again after an edit | `house.uv_true(obj)`: UVs in metres over the picture's size | `house_check.texture` |
| A stair that no one could use | Rise and going set apart from each other | Rise 150 to 220 mm, going 220 to 300, 2R + G 550 to 700 | `house_check.stairs` |

## Walking

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A level that looks right cannot be played: a step, a door or a ramp stops the walker | Sizes judged by eye | Rise under the walker's step, door as wide as the body in motion, ramp under the slope | `walk.check` |
| "shut door (...)" | Nothing opens a door by itself | `leaf.rotation_euler.z = leaf['house opens'] * 1.6` before the check, or `doors='open'` | `walk.check` |
| "the start is in the air" | No ground under the start: a house alone has no land round it | Put the ground in, or start on a floor | `walk.check` |
| "headroom" in a meadow | A tree's low crown | A higher crown, or take the path round it | `walk.check` |
| A wall walked through by a check of your own | A ray down inside a wall misses its underside | Refuse a floor that is inside a closed solid; `walk.py` does | eye |

## Building

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A wall that vanishes from inside, light through corners | A wall is a single plane | Give it thickness; `house.Plan` does | `house_check.walls` |
| Flicker on a face, dark blotches, boolean scraps | Parts pushed into each other, or two faces in one place | End a part at the face it meets; build round an opening, do not cut it | `house_check.inside` |
| Windows at random over one another | Each storey placed by eye | One `at=` for both, or one shared side | `house_check.openings` |
| A character or ball trips on a smooth wall, sparkling seams | A point in the middle of a neighbour's edge | Cut both faces at the same places | `house_check.joins` |
| The roof floats, a door stands before its wall, steps hang in the air | A part moved, or built by eye | Carry each wall up to the roof; leaf in its frame; steps to the ground | `house_check.sits` |
| Walls poke through the roof | Wall tops set to one height under a pitched roof | Carry each wall up to the roof's underside; `house.Plan` does | `house_check.inside` |
| The ridge is a bare fold, the roofs meet in a crease | Nothing lies over the joint | Ridge caps, a lead valley, lead at the chimney; `house.build` does | eye |
| Loft windows that cannot be seen | The eaves come down over them: overhang × tan(pitch) under the wall head | A smaller overhang or a higher knee wall | eye |
| The house reads as a box with holes | One size of shape only | A second gable, porch, chimneys, overhang, sills and lintels | eye |

## Kits

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Light leaks or a thin line between two pieces | One side is cut at other places, or a piece is a millimetre off | Cut every piece at the same heights; `kit.position` | `kit_check.fit`, `kit_check.grid` |
| A shading line where two flat walls meet | Each piece shades its edge by its own faces | Same plane, same shading; split a slope or a cap so both halves agree | `kit_check.fit` |
| A turned floor or wall no longer meets its neighbour | A side has a middle point and the side it meets has none | Every side alike in all four turns | `kit_check.joints` |
| One wall is blurred or brick changes size | A piece was scaled, or its UVs stretched | Place at scale one; lay again with `kit.on_trim` | `kit_check.texture` |
| A wall missing seen from behind a house | A face left out for a neighbour that is not there | Stand the neighbour, or use an end piece | `kit_check.open_seams` |
| A big file for a small town | Each placed piece has its own mesh | Linked copies: `kit.place` | `kit_check.instances` |

## Looks

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Black windows | Nothing behind the glass to mirror or to see | Curtains (`Plan(curtains=True)`, the default), a sky in the world, a faint glow of sky on the glass | eye |
| Drawn brick crawls and flickers as the camera moves | Every joint drawn at a size under a pixel | `house.drawn(share=.15)`: a few groups of joints; `house.fade` for renders | eye |
| A drawn house arrives black and glowing white in the game | A file holds none of a two-tone material | Export the plain `house` materials with the drawn pictures on them; shade in the engine | eye |
| A noisy floor indoors | Sun through glass is found by chance | `visible_shadow = False` on the glass | eye |
| A white wall burns, brick looks pink | Too much exposure on a pale wall in full sun | Lower `expose=` until the brick keeps its colour | eye |

## Version traps

| In tutorials | In Blender 5 |
|---|---|
| Boolean solver `FAST` for window holes | Gone; build round the opening, or `EXACT` / `MANIFOLD` |
| Collada (`.dae`) import of a downloaded house | Removed; convert outside Blender |
| Sky type "Nishita" | `SINGLE_SCATTERING` or `MULTIPLE_SCATTERING` |
