# Pitfalls: nature

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Trees

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A branch as thick as the trunk, or swelling away from it | Thickness was guessed fork by fork | `tree.grow` works it out from the ends down; `tree.thickness` does it for a skeleton of your own | `nature_check.branches` |
| A branch that starts in the air | The wood was edited, or only one of two objects moved | Move its first ring back into the parent | `nature_check.branches` |
| Leaves beside their twig | The wood was changed after the leaves were placed, or the wind is on one of the two | Grow it again; `wind.blow(t)` takes the whole tree | `nature_check.leaves` |
| No leaves at all in the render | The collection of twigs that the nodes read is empty | Build the leaves again | `nature_check.leaves` |
| A lollipop: a green ball on a stick | No gaps between the clumps, so no sky comes through | Lower `lai`, fewer `clumps`; look for limbs through the gaps | `nature_check.habit` |
| A crown like a rack, or a sick tree | Too few leaves for its size | Raise `lai`, or `detail` nearer to 1 | `nature_check.habit` |
| A tree squeezed or stretched, so nobody can name it | It was scaled more along one axis than along another | Scale evenly, or `width=` when it is grown | `nature_check.habit` |
| A tree higher than a cathedral | The scene is not in metres, or the object was scaled up | `height=` in metres; move the camera, not the tree | `nature_check.habit` |
| A sapling with leaves like dust | A grown tree was scaled down as an object | `tree.grow(species, height=4)` keeps the leaves at their real size | `nature_check.habit` |
| Leaves as large as plates | A small `detail` close to the camera: each leaf stands for many | `detail=1` near, `.1` in the distance; `t.facts['leaf_size']` says how many times too long | eye |
| Every tree in the wood is the same | One seed, copied | Four or more seeds, each copy turned and scaled a little | `nature_check.repeats` |
| A forest that looks like a park | Broad trees that grew alone, set close together | `form='wood'` for those inside, open ones at the edge | eye |
| All species look alike in black | The leaf was changed and not the outline | Choose another species; width, `base` and `widest` make the outline, leaves only its texture | eye |
| A dark, flat crown | The light comes from the camera's side | Move the sun behind or beside the tree | eye |

## Flowers and ground

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Spokes in a sunflower's disc | The turn from floret to floret is off by a tenth of a degree or more | `parts.spiral` (137.508) | `nature_check.packing` |
| Petals of a tulip or poppy in a spiral | The golden angle was used for petals; they stand in rings | `flora.flower`: 3 + 3, or 4 | eye |
| An even carpet | The same number everywhere | `patch=` and `contrast=` in `flora.cover` | eye |
| The same tuft again and again | One source | Four or more with other seeds | `nature_check.repeats` |
| Grass through a trunk or over a path | Cover does not know what stands there | `avoid=[(x, y, radius)]`, or `land.keep_off(ground)` for a drawn path | eye |
| Grass like a blanket on a cliff | It was let grow on steep ground | `slope=` (50 degrees by default) | eye |
| A pebble-sized world: grass as high as the bench | Tufts scaled by eye | Leave `size=` near 1; the tufts are in metres | eye |

## Wind, drawing and weight

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A jump each time the clip starts again | The render is not as long as the loop, or a layer makes a broken number of swings | `wind.blow(t, loop=n)` and render frames 1 to n | `nature_check.wind` |
| A still tree though the wind is on | The wind was put on another copy | `wind.blow` on each Tree; copies made afterwards have it too | `nature_check.wind` |
| Ivy hangs in the air beside its wall | It was bent like a tree that stands free | `wind.blow` moves only its leaves, and only outward | eye |
| One tree or the grass stands still in the wind | It was left out of the call, or copied after it | `wind.blow([t, copy, grass])` | `nature_check.gusts` |
| Trees and grass lean different ways | `toward=` differs from call to call | One call for all: `wind.blow([t, copy, grass], toward=(1, .25))` | `nature_check.gusts` |
| One plant jumps when the clip starts again | Its loop does not fit in the longest | One `loop=` for all, or half of it | `nature_check.gusts` |
| Leaves off their twigs in the wind, after they were made real | The wind of one frame was baked in | `tree.realize` leaves it out; do not apply the modifiers by hand | eye |
| White trees in the game or the viewer | A file cannot hold materials built from nodes | `tree.plain(t)` before the export; bake if the bark needs its pattern | eye |
| The whole wood sways in step | One loop for all, and all with the same swings | Give some trees `swings=` of their own, still whole numbers | eye |
| A drawn tree flickers with specks of shadow | Single leaves under a two-tone material | `drawn.crown` | eye |
| Memory full, or an export of gigabytes | Every leaf was made real at full detail | `detail=.05` to `.1` before `tree.plain`; `check(faces=...)` | `nature_check.budget` |

`nature_check.check` runs those that need no more to be said: branches, leaves, habit, repeats, gusts, budget, meadow.

## Drawn meadow (`land`)

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Everything in the shade tint | Cycles, no `land.sun`, or a sun under 50 | Render with Eevee; `land.sun(direction)` | `nature_check.meadow` |
| No shadows at all | A world brighter than 1 lights the shade too | Lower the world | `nature_check.meadow` |
| Grey, dull greens and path | AgX, Blender's default view transform | `view_transform = 'Standard'` | `nature_check.meadow` |
| Shadows half filled in | A second strong sun | One sun for the picture | `nature_check.meadow` |
| Shadows half filled in, with only one sun | An area, point or spot lamp in the scene | Hide it from the render; the paint is lit by the one sun | `nature_check.meadow` |
| The whole meadow in shade under a strong sun | The sun was turned below the horizon | `land.sun(direction)` with a direction above the ground | `nature_check.meadow` |
| A rock in the air on one side of a field | It stands over the edge of its ground | Move it inward; `on=` stands it on what is under it | `nature_check.meadow` |
| A rock floats on one side | It was placed at a guessed height | `land.rock(..., on=ground)` | `nature_check.meadow` |
| A stone half swallowed by a hillside | It stands upright on a slope, so it had to be sunk to its lowest corner | `on=` leans it (`tilt=1`); not a hand-set rotation | eye |
| A boulder reads as a net of pale lines | One width of worn edge round every facet, in shade too | `painted('rock')` breaks and fades them; `weather={'line_break': .7}` for fewer | eye |
| Rocks turn to mud, or wear targets, at a distance | `weather` values tuned close up | Lower `patches`, `tear`, and look from where the camera stands | eye |
| Foliage flat or lit from nowhere | Its paint reads a sun that was deleted, or one of another scene | `land.painted('leaf')` again, in this scene | `nature_check.meadow` |
| A crown lit from another side than the ground | A toon material reads `toon.light`, not `land.sun` | `toon.light` with the same direction, without `cast=True` | eye |
| Grass on the path | `flora.cover` was not given the path | `avoid=land.keep_off(ground)`, asked for after the ground is scaled or turned | eye |
| The meadow glows white in a .glb, or the path is gone | A file cannot hold the paint; `export.scene` writes the emission nodes as white | `game.export`, and the engine's shader (`references/engine-shader.md`) | `game.check` |
| A .glb holds thousands of grass meshes, or no grass at all | A scatter is instances of Geometry Nodes: one exporter writes each, another none | `game.export`: a few tufts and a list of places | `game.check` |
| A game crawls on a few trees | They are picture trees, near a million triangles each | `drawn.foliage(level='near')`, `'middle'` or `'far'`, on a tree grown again | `nature_check.level` |
| A blue hole in a lit face of a rock | Noise disturbed the normal of a face the light only grazes | Tear only what the light does not light evenly | eye |
| The same seed gives another rock after the sun moved | The shape read the scene's light | Shape from the seed alone; a direction is an argument (`lean_to=`) | eye |
| `land.rock` or `land.boulder` says it did not close | A few seeds and sizes leave a tear that no rebuild mends | Take another `seed` | `land.rock`, `land.boulder` |
| A hole, slivers or loose pieces in a drawn rock | It was edited or cut after it was made | Make it again, or merge by distance and fill the holes | `nature_check.meadow` |

## Version traps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| `index 1 out of range` at the Random Value node | Blender 5.3 lists only the output in use, 5.0 lists all | Take the output that is enabled, not one by number (`wind.py` does) | eye |
| An input of a Geometry Nodes modifier does not change | It is `modifier[identifier]` in older versions and a property in newer ones | `tree.set_input(modifier, name, value)` | eye |
| The Sapling or A.N.T. add-on is not found | Blender 4.2 moved them out of the program | `tree.grow` needs no add-on | eye |
