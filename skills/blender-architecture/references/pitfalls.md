# Pitfalls: architecture

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Size

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The figure does not fit the door, or the door is a barn's | Sizes guessed, or a scale left on the house | Leaf about 0.8 by 2.0 m; apply or remove the scale | `house_check.scale` |
| Bricks the size of doors, or smeared along a wall | UVs from 0 to 1 per face, or not laid again after an edit | `house.uv_true(obj)`: UVs in metres over the picture's size | `house_check.texture` |
| A stair that no one could use | Rise and going set apart from each other | Rise 150 to 220 mm, going 220 to 300, 2R + G 550 to 700 | `house_check.stairs` |

## Building

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A wall that vanishes from inside, light through corners | A wall is a single plane | Give it thickness; `house.Plan` does | `house_check.walls` |
| Flicker on a face, dark blotches, boolean scraps | Parts pushed into each other, or two faces in one place | End a part at the face it meets; build round an opening, do not cut it | `house_check.inside` |
| Windows at random over one another | Each storey placed by eye | One `at=` for both, or one shared side | `house_check.openings` |
| A character or ball trips on a smooth wall, sparkling seams | A point in the middle of a neighbour's edge | Cut both faces at the same places | `house_check.joins` |
| The roof floats, or walls poke through it | Wall tops set to one height under a pitched roof | Carry each wall up to the roof's underside; `house.Plan` does | eye |
| The house reads as a box with holes | One size of shape only | A second gable, porch, chimneys, overhang, sills and lintels | eye |

## Looks

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Black windows | Nothing behind the glass to mirror or to see | A sky in the world; furniture or a pale curtain inside | eye |
| A noisy floor indoors | Sun through glass is found by chance | `visible_shadow = False` on the glass | eye |
| A white wall burns, brick looks pink | Too much exposure on a pale wall in full sun | Lower `expose=` until the brick keeps its colour | eye |

## Version traps

| In tutorials | In Blender 5 |
|---|---|
| Boolean solver `FAST` for window holes | Gone; build round the opening, or `EXACT` / `MANIFOLD` |
| Collada (`.dae`) import of a downloaded house | Removed; convert outside Blender |
| Sky type "Nishita" | `SINGLE_SCATTERING` or `MULTIPLE_SCATTERING` |
