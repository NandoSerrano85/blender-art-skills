# A drawn meadow in a game engine

The paint of `land.py` is worked out inside Blender's nodes, and no file holds nodes. So the game gets three things: the paint without sun
or shadow, baked; the numbers of the light, beside it; and this recipe, which the engine's shader follows. The sun stays the engine's own
and may move.

    import game
    r = game.export('//meadow.glb')          # beside the .blend, which must be saved; r['notes'] are findings, r['seconds'] the time
    game.check('//meadow.glb')

The scene is left as it was. Written: what `land.py`, `flora.cover` and the plants of the skill made and the render shows, with each
mesh as its modifiers leave it; a wood brings its crown. Other visible meshes are named in a note. Copies of a tree share one mesh.

## What is written

| File | Holds |
|---|---|
| `meadow.glb` | ground, stones, wood, crowns, moss and pebbles: paint and masks, normals as drawn |
| `meadow.grass.glb` | one mesh for each kind of tuft (`tuft_00`, ...) |
| `meadow.places.json` | `float32`: base64 of 14 float32 to a tuft: a 3 x 4 placement row by row (metres, y up), tuft number, 1 if dry. Rows are shuffled. A `.json`, so that an engine packs it |
| `meadow.meadow.json` | sun direction, the two tints, the step, the masks, the level distances, grass count, per square metre and distance |

Turf and rock carry their paint in a picture (`TEXCOORD_0`); bark, grass and moss in the vertex colour (`COLOR_0`). The picture was
the smaller way to hold ground and stone, the vertex colour to hold bark. Leaf cards carry both: the colour of the cluster in `COLOR_0`,
times a grey picture of the leaves in `TEXCOORD_0` whose alpha cuts them out (`extras.meadow.card`, glTF `alphaMode: MASK`). Every material has `extras.meadow`: `kind` (`turf`, `rock`,
`bark`, `leaf`, `grass`, `moss`), `sun`, `shade`, `step`, and `highlight` (leaves) or `dry` (grass). The json has the scene's pair of tints when
all paint has one pair.

## Masks

The same on every surface, so one shader reads them all.

| Channel | turf | rock | bark | leaf | grass | moss |
|---|---|---|---|---|---|---|
| `COLOR_0.a` | grass cover, 0 bare to 1 thick (with grass) | 1 | 1 | 0.5 + open / 2 | 1 | 1 |
| `TEXCOORD_1.x`, wind | 0 | 0 | height squared | height squared | along squared | 0 |
| `TEXCOORD_1.y` | soil, 1 on the path | moss | 0 | mass: (ball + 0.5) / 64 | along, 0 foot, 1 tip | along |

`open` is 0 under a ball of leaves, 1 on top, lower inside. Wind is 0 where the plant meets the ground.

## The light

Colours are linear. `N` is the normal in the file (for leaves the normal of the mass, not of the leaf), `L` points to the sun, `A` is 1 in
the sun and 0 in a cast shadow, `base` is the baked paint. Nothing else lights the surface: no ambient, no specular.

One sun paints the picture. Its colour and energy multiply the result (white at 1 gives the picture as painted). Without a directional
light everything is black; lamps and torches do nothing; of several directional lights the strongest wins, channel by channel. A sun
under the ground lights nothing: the light fades out as it sets. Fog of the scene has no effect on this shader (`fog_disabled`).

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

Under a low sun blades shade each other, which no painted shade can know. So for grass `lit *= mix(0.25, 1, smoothstep(0.1, 0.5, up))`,
`up` the height of the unit vector to the sun (`grass_low` in the json).

## Grass

Draw the tufts as instances (a MultiMesh, an instanced static mesh). `per_m2` in the json is the count. An instanced field is drawn
whole while any of it is in view, so cut it into squares (`meadow.gd`: 9 m, one MultiMesh each) and leave a square out past
`far + 13.5 m`. Every tuft of a square that is drawn is worked through, folded or not: count the triangles of the squares, not of the
tufts you see. Godot's own count of primitives counts one tuft to a MultiMesh. Thin them evenly with distance:
rank = row number / count, and a tuft is gone when `rank < smoothstep(30, 40, distance)`, measured from the tuft's place in the world (the distance in three dimensions).
The ground carries the far field, darker as the tufts go: `base *= mix(1, far_ground, smoothstep(30, 40, distance) * COLOR_0.a)`,
`far_ground` (0.72, 0.77, 0.87), for turf only. A field of real meshes is reported by `game.check`.

## Levels of a tree

`drawn.foliage(level=...)` on a tree grown again with the same seed.

| Level | For | Triangles (an oak) | Crown |
|---|---|---|---|
| `picture` (default) | pictures in Blender | 940,000, no budget | every leaf real |
| `near` | a game, to 40 m | 25,000, at most 60,000 | 4,500 bent leaf cards |
| `middle` | a game, 40 to 120 m | 8,500, at most 10,000 | 3,900 larger cards |
| `far` | a game, past 120 m | 2,400, at most 2,500 | 1,100 large cards |

Each card shows one of four clumps of small leaves of our own (`land.card_picture`), has the normal of its mass, and a low dark ball
fills the inside of the mass. The distances (1080 lines, 40 degree view) are in the json. `nature_check.level(tree)` checks the budget.
`drawn.trunk` models bark on the picture tree only. Cards cost overdraw: a crown close to the camera is drawn many layers deep, so keep
alpha cut-out (no blending) and turn off depth sorting for it.

Seen close to one another, a card is cut out many times over: counted as whole cards over the crown's outline, about 21 layers at
`near` and `middle` and 10 at `far`, in the picture and again in the shadow maps. `middle` has fewer triangles than `near`, not less
fill. A card of a far tree that is seen edge on fades out, so that no long spike stands at the edge.

To switch the levels in Godot, export each level of a tree on its own and give `build` the metres it is shown between. A short overlap
hides the step at 120 m, where the pattern of the leaves still changes:

```text
build("res://oak_near.glb", sun, 0.0, 40.0)
build("res://oak_middle.glb", null, 40.0, 125.0)
build("res://oak_far.glb", null, 115.0, 0.0)          # 0: to any distance
```

Godot measures to the centre of each mesh, so wood and crown may change a few metres apart.

## Godot 4

Put `scripts/meadow.gd`, `scripts/meadow.gdshader` and the four files of the export in the project's folder. The scene: a `Node3D` with
this script, and under it a `DirectionalLight3D` of that name, a `Camera3D` and a `WorldEnvironment`.

```gdscript
extends Node3D

func _ready() -> void:
	var meadow = preload("meadow.gd").build("res://meadow.glb", $DirectionalLight3D)
	add_child(meadow)
```

Use the Forward+ renderer. The Compatibility renderer shows pale colours and dark grass. Shadow bias 0.05 and normal bias 1.2: under
these a stone shows stripes of its own shadow. The grass fields cast no shadow. If the `.blend` is saved inside the project, set
Blender's path in the editor or put a `.gdignore` beside it, or a headless import stops at the `.blend` and imports nothing.

## In Blender, to compare

`game.load(path, sun)` reads the files back and lays the recipe on them in Eevee, beside the original's paint.

## What does not come through

- Blades of grass do not shade each other: their shade is painted, and does not move with the sun.
- Cast shadows are the engine's shadow maps.
- The torn edge of a rock's shade is gone, and its pale worn line no longer dims in shade.
- Fine grit of the turf is limited by the pixels of the picture.
- Which tufts are dry is drawn again.
- Not carried: pictures of far trees, wind in the engine (the mask is there), colliders. Unity and Unreal were not run.
