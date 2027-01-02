# A drawn meadow in a game engine

The paint of `land.py` is worked out inside Blender's nodes, and no file holds nodes. So the game gets three things: the paint without sun
or shadow, baked; the numbers of the light, beside it; and this recipe, which the engine's shader follows. The sun stays the engine's own
and may move.

    import game
    r = game.export('//meadow.glb')          # the scene is left as it was; r['notes'] are findings, r['seconds'] the time
    game.check(bpy.path.abspath('//meadow.glb'))

## What is written

| File | Holds |
|---|---|
| `meadow.glb` | ground, stones, wood, crowns, moss and pebbles: paint and masks, normals as drawn |
| `meadow.grass.glb` | one mesh for each kind of tuft (`tuft_00`, ...) |
| `meadow.grass.bin` | 14 float32 to a tuft: a 3 x 4 placement row by row (metres, y up), tuft number, 1 if dry. Rows are shuffled |
| `meadow.meadow.json` | sun direction, the two tints, the step, the masks, the level distances, grass count, per square metre and distance |

Turf and rock carry their paint in a picture (`TEXCOORD_0`); bark, leaves, grass, moss in the vertex colour (`COLOR_0`). The picture was
the smaller way to hold ground and stone, the vertex colour to hold bark. Every material has `extras.meadow`: `kind` (`turf`, `rock`,
`bark`, `leaf`, `grass`, `moss`), `sun`, `shade`, `step`, and `highlight` (leaves) or `dry` (grass).

## Masks

The same on every surface, so one shader reads them all.

| Channel | turf | rock | bark | leaf | grass | moss |
|---|---|---|---|---|---|---|
| `COLOR_0.a` | 1 | 1 | 1 | 0.5 + open / 2 | 1 | 1 |
| `TEXCOORD_1.x`, wind | 0 | 0 | height squared | height squared | along squared | 0 |
| `TEXCOORD_1.y` | soil, 1 on the path | moss | 0 | mass: (ball + 0.5) / 64 | along, 0 foot, 1 tip | along |

`open` is 0 under a ball of leaves, 1 on top, lower inside. Wind is 0 where the plant meets the ground.

## The light

Colours are linear. `N` is the normal in the file (for leaves the normal of the mass, not of the leaf), `L` points to the sun, `A` is 1 in
the sun and 0 in a cast shadow, `base` is the baked paint. Nothing else lights the surface: no ambient, no specular.

Turf, bark, moss:

    s    = max(dot(N, L), 0) * A
    lit  = smoothstep(0.05, 0.075, s)            # one step; a cast shadow is the same shade as the side away from the sun
    out  = base * mix(shade, sun, lit)

Rock: the lit tone grows from half to full, `full = smoothstep(0.075, 1.41, s)`, and the sunny tint is
`mix((sun + shade) / 2, sun, full)`.

Leaves take no cast shadow: the mass turns by its normals.

    open = COLOR_0.a * 2 - 1
    l    = dot(N, L) + (open - 0.5) * 1.1
    half = smoothstep(-0.32, 0.16, l)
    full = smoothstep(0.22, 0.78, l)
    base = mix(base, highlight, full * 0.8)
    tint = mix(0.8 * shade, mix(0.42 * shade + 0.58 * sun, sun, full), half)
    out  = base * tint

Grass: first `base = mix(base, dry, isDry * smoothstep(0.05, 0.85, along))`, then as turf. A blade is lit by the normal it was given,
from either side. An engine's shadow map is too coarse for blades on blades, so darken the foot:
`lit *= mix(0.35, 1.0, smoothstep(0.0, 0.6, along))`.

## Grass

Draw the tufts as instances (a MultiMesh, an instanced static mesh). `per_m2` in the json is the count. Thin them evenly with distance:
rank = row number / count, and a tuft is gone when `rank < smoothstep(30, 40, distance)`. The ground has the same greens and carries the
far field. A field of real meshes is reported by `game.check`.

## Levels of a tree

`drawn.foliage(level=...)` on a tree grown again with the same seed: `near` is the picture's tree, `middle` under 8,000 triangles, `far`
under 2,000. Swap at 40 m and 120 m (1080 lines, 40 degree view); the distances are in the json. `nature_check.level(tree)` checks the
budget. `drawn.trunk` models bark on the near tree only.

## Godot 4

`scripts/meadow.gd` and `scripts/meadow.gdshader`, in one folder of the project with the four files:

    var meadow = preload("meadow.gd").build("res://meadow.glb", $DirectionalLight3D)

Use the Forward+ renderer. The Compatibility renderer shows pale colours and dark grass. A small shadow bias (0.02) and normal bias (0.2),
or the light slips past the blades.

## In Blender, to compare

`game.load(path, sun)` reads the files back and lays the recipe on them in Eevee, beside the original's paint.

## What does not come through

- Blades of grass no longer shade each other; the foot is darkened by a fixed rule.
- Cast shadows are the engine's shadow maps.
- The torn edge of a rock's shade is gone, and its pale worn line no longer dims in shade.
- Fine grit of the turf is limited by the pixels of the picture.
- Which tufts are dry is drawn again.
- Not carried: pictures of far trees, wind in the engine (the mask is there), colliders. Unity and Unreal were not run.
