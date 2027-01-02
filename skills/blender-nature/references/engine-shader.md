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

Turf and rock carry their paint in a picture (`TEXCOORD_0`); bark, grass and moss in the vertex colour (`COLOR_0`). The picture was
the smaller way to hold ground and stone, the vertex colour to hold bark. Leaf cards carry both: the colour of the cluster in `COLOR_0`,
times a grey picture of the leaves in `TEXCOORD_0` whose alpha cuts them out (`extras.meadow.card`, glTF `alphaMode: MASK`). Every material has `extras.meadow`: `kind` (`turf`, `rock`,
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

Leaf cards: `base = COLOR_0.rgb * picture.rgb`; discard where `picture.a < 0.5` (cut out, never blend: the leaves then write depth and
throw cut shadows). Both sides of a card are lit with the normal in the file, so flip back what the engine flips on a back face. Small
mipmaps lose alpha and a far crown goes thin, so the shader multiplies alpha by `1 + 0.25 * mip level`.

    open = COLOR_0.a * 2 - 1
    l    = dot(N, L) + (open - 0.5) * 1.1
    half = smoothstep(-0.32, 0.16, l)
    full = smoothstep(0.22, 0.78, l)
    base = mix(base, highlight, full * 0.8)
    tint = mix(0.8 * shade, mix(0.42 * shade + 0.58 * sun, sun, full), half)
    out  = base * tint

Grass: first `base = mix(base, dry, isDry * smoothstep(0.05, 0.85, along))`, then as turf. A blade seen from behind is lit from behind
(leave the engine's flipped normal), as Blender does. Blades throw no shadow (an engine's shadow map is too coarse for blades on blades):
the shade between them is painted into the export, the foot of a tuft at 0.55 of its colour rising to 1 at 0.8 of its height, and the
ground's picture down to 0.7 where 40 tufts or more stand on a square metre (`game.GRASS_SHADE`).

## Grass

Draw the tufts as instances (a MultiMesh, an instanced static mesh). `per_m2` in the json is the count. Thin them evenly with distance:
rank = row number / count, and a tuft is gone when `rank < smoothstep(30, 40, distance)`. The ground has the same greens and carries the
far field. A field of real meshes is reported by `game.check`.

## Levels of a tree

`drawn.foliage(level=...)` on a tree grown again with the same seed.

| Level | For | Triangles (an oak) | Crown |
|---|---|---|---|
| `picture` (default) | pictures in Blender | 940,000, no budget | every leaf real |
| `near` | a game, to 40 m | 25,000, at most 60,000 | 4,500 bent leaf cards |
| `middle` | a game, 40 to 120 m | 5,800, at most 10,000 | 2,500 larger cards |
| `far` | a game, past 120 m | 1,300, at most 1,500 | 540 large cards |

Each card shows one of four clumps of small leaves of our own (`land.card_picture`), has the normal of its mass, and a low dark ball
fills the inside of the mass. The distances (1080 lines, 40 degree view) are in the json. `nature_check.level(tree)` checks the budget.
`drawn.trunk` models bark on the picture tree only. Cards cost overdraw: a crown close to the camera is drawn many layers deep, so keep
alpha cut-out (no blending) and turn off depth sorting for it.

## Godot 4

`scripts/meadow.gd` and `scripts/meadow.gdshader`, in one folder of the project with the four files:

    var meadow = preload("meadow.gd").build("res://meadow.glb", $DirectionalLight3D)

Use the Forward+ renderer. The Compatibility renderer shows pale colours and dark grass. Shadow bias 0.05 and normal bias 1.2: under
these a stone shows stripes of its own shadow. The grass fields cast no shadow.

## In Blender, to compare

`game.load(path, sun)` reads the files back and lays the recipe on them in Eevee, beside the original's paint.

## What does not come through

- Blades of grass do not shade each other: their shade is painted, and does not move with the sun.
- Cast shadows are the engine's shadow maps.
- The torn edge of a rock's shade is gone, and its pale worn line no longer dims in shade.
- Fine grit of the turf is limited by the pixels of the picture.
- Which tufts are dry is drawn again.
- Not carried: pictures of far trees, wind in the engine (the mask is there), colliders. Unity and Unreal were not run.
