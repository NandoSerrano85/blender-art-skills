---
name: blender-nature
description: Grow trees, flowers and ground cover in Blender with Python that read as their species - oak, beech, maple, cherry, pine, birch, poplar, weeping willow, spruce and palm in real metres, with limbs as thick as the crown asks for and every leaf on a twig; daisy, sunflower, tulip and poppy; grass, clover, moss, ivy and fallen leaves in patches; seasons, wind that loops, and for anime backgrounds drawn crowns, painted ground with a path, boulders cut to flat faces and grass in broad blades. Use for a forest, garden, meadow or park, and for trees, flowers or grass in any scene in Blender, and when a tree looks like a lollipop, a crown is too thin or too round, leaves float beside their branch, a scatter shows its repeats, or a scene is too heavy because of leaves. For the plants of another outdoor scene, its land is blender-environments. Not for realistic rocks, cliffs, terrain or water, nor for shrubs, ferns and potted plants.
---

# Blender nature

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send every file as a module, in this order, before your own code: `parts`, `nodes`, `green`, `tree`, `flora`, `wind`, `land`, `drawn`, `finding`, `nature_check`, `game`, each with
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.

```python
import tree, flora, wind, nature_check
t = tree.grow('oak', seed=3)                                        # t.wood, t.leaves, t.facts; 17 m high, a quarter of a million leaves, some seconds
b = tree.grow('birch', height=14, season='autumn', at=(12, 4, 0));  c = tree.copy(b, (18, 9, 0), turn=80, scale=.9)
grass = [flora.clump('meadow', seed=i) for i in range(5)];  meadow = flora.cover(ground, grass, per_m2=60, patch=2, avoid=[(0, 0, .8)])
wind.blow([t, b, c, meadow], strength=.5, loop=96);  nature_check.check(t);  nature_check.wind(t, loop=96)
```

## Trees

A tree is read by its outline before anything else: height against width, where the crown starts, its widest level, whether twigs hang. Choose the species for its outline, then the seed.

| Outline | Species |
|---|---|
| Broad, heavy limbs | `oak`; `beech` (an egg, leafy almost to the ground, smooth grey), `maple` (a ball on a clear trunk) |
| Low and wide | `cherry`, with `season='blossom'` |
| Bare trunk, flat clumps on top | `pine` |
| Light, hanging twigs | `birch`, `willow` (curtains to the ground) |
| Column, cone | `poplar`, `spruce` |
| One head of fronds | `palm` |

- **Real size.** Everything is in metres. `height=` scales the whole tree, the trunk a little faster than the length. Do not scale the object to make a sapling: its leaves would shrink too.
- **Neighbours change a tree.** `form='wood'` (beech, oak, spruce) grows it narrow on a long clean trunk; `form='open'` gives a pine a lower crown. A forest of open-grown oaks looks like a park.
- **Seasons:** `summer`, `autumn`, `winter` (bare twigs; conifers keep their needles), `blossom` for the cherry.
- **Number of leaves.** `detail=1` is the real number. It costs little, because one twig with its leaves is placed thousands of times. `detail=.1` has a tenth, each about three times as long: for the far distance or a game, not close up.
- **A wood** needs four or more seeds of a species, small and large ones, each copy turned. `tree.copy` shares the mesh.
- Any entry of `tree.SPECIES` can be given: `width=`, `base=` (where the crown starts), `clumps=`, `lai=` (leaf area over the ground it shades), `crook=`. `moss=.4` greens the bark.
- **For a game or an export** (a drawn meadow: `game.export`, below): grow with a small `detail`, then `tree.plain(t)`. It makes the leaves real and gives every material one flat colour. Without it a glTF or FBX file has white bark and white or missing leaves, because a file cannot hold materials built from nodes. For patterned bark in a game, unwrap and bake (blender-textures). A leaf painted by hand keeps its colour; materials of your own stay as they are, and their names are printed if a file cannot hold them. An oak has about 150,000 leaf faces at `detail=.05` and 430,000 at `.1`, with 63,000 on the wood; under `.17` its leaves are simple blades, so look at `t.facts['leaf_faces']`. `tree.realize(t)` only makes the leaves real.
- For your own look: `materials=(bark, leaf)`.

`references/botany.md` says why: how trees fork, how thick a branch may be, how leaves sit, with the source of each number.

## Flowers and ground

- `flora.flower(kind)`: daisy, oxeye, sunflower, tulip, poppy. `open=` opens the tulip and the poppy, from bud to wide. One plant, one mesh.
- `flora.clump(kind)`: lawn, meadow, clover, moss, litter (fallen leaves, `species='maple'`). Tufts for `flora.cover`.
- `flora.cover(ground, sources, per_m2, patch)` spreads tufts or flowers in patches. Plants come in company: use `contrast=.8` or more for flowers, less for grass. Start with lawn 1,500 a square metre and `contrast=.3`, meadow 50 to 150, moss 900, poppies 2. More than 200,000 plants are refused: 130 square metres of lawn; `limit=` allows more.
- Cover densely only what the camera sees, and use a second, thin cover with a larger `size=` for the distance. Lay it where the ground colour is already right: bare grey between blades looks like a mistake.
- `flora.ivy(wall, start, reach)` creeps over any object.

## Light and wind

- Light from behind or the side makes leaves glow; light from the camera makes a crown flat. The leaf materials let light through. `golden_hour` of blender-lighting-render suits every plant.
- `wind.blow(what, strength, loop)`: the trunk bends, limbs swing out of step, leaves flutter. It reads the frame, so there are no keys; render frames 1 to `loop`. Small trees are quick, tall ones slow. Give everything in the picture to one call, `wind.blow([t, copy, grass], loop=96, toward=(1, .25))`, copies too: what is left out stands still, and the check says so. Ivy stays on its wall and only its leaves move. Shorter loops must fit in the longest (48 in 96). In a file that was opened again give it the wood objects.

## Drawn

For anime and cel shading, thousands of small leaves flicker. `drawn.crown(t, material)` puts a few big masses with a leafy edge in their place, shaded as calm balls, and takes off the twigs. Give it a two-tone material from blender-cel-shading. Birch, willow and palm keep their own leaves: give them the flat material.

The rest of a drawn meadow is in `land`, for Eevee:

```python
import land, drawn
land.sun((-.6, -.4, .7));  g = land.ground((30, 30), path=[(-15, -2), (-3, 1), (15, 3)])       # the attribute 'soil' is the path
land.rock((1.6, 1.2, .9), at=(-4, 3, 0), moss=.5, on=g);  land.pebbles(g)                                         # a block cut into flat faces; stones on the path
flora.cover(g, [land.tuft(seed=i) for i in range(4)], per_m2=90, contrast=.3, avoid=land.keep_off(g));  land.verge(g)   # tall grass, then the short strip onto the path
t = tree.grow('oak', detail=.15, at=(7, 10, 0));  drawn.foliage(t, land.painted('leaf'));  drawn.trunk(t);  t.wood.data.materials[0] = land.painted('bark')
```

- **Set up the picture:** Eevee, view transform Standard (AgX greys the paint), a world no brighter than 1, one sun. `nature_check.check()` reports each.
- **Blender only, as it is.** A glTF or FBX file cannot hold the paint: turf and rock glow white in a `.glb`, and `tree.plain` turns the ground one green, without its path. A game takes it through `game.export`, below.
- **One pair of tints for the picture.** Every paint is multiplied by a sun tint where it is lit and by a shade tint elsewhere, cast shadows included. `land.painted(kind)` does this for turf, rock, grass, bark and leaf. For a crown or bark, give a toon material the two colours of `land.tones('#569e40')`, and call `toon.light` with the sun's direction, without `cast=True`.
- **Leaves in clusters.** `drawn.foliage` covers about eleven balls, each with two smaller ones on it, with clusters of small leaves that stand in and out of them. Every leaf is shaded as its place on its ball: each mass turns softly from a lit top to a dark underside, darker still in the folds between masses, and the outline is lumpy and leafy. It is the look of a tree in an anime game; `drawn.crown` is the plainer one of a painted background. About 380,000 faces at the defaults, which is for the trees near the camera: `twigs=False, full=False` is about 130,000, for the ones behind. A leaf is about 30 cm long: close to the camera give a smaller `size=` and more `cards=`.
- **Modelled, not only painted,** for what is seen from near by. A cluster of `drawn.foliage` is a sprig: a twig with stalked leaves folded along the rib, whose two halves catch the light differently (`twigs=False` is flat leaves, a third of the faces). `drawn.trunk(t)` cuts plates and furrows into the bark and spreads the foot, and the bark paint then colours those very furrows. Moss is cushions of real shape with grass in them, on boulders and on stones (`tufts=False` paints it on). A crown is full: every sprig is bent onto its mass and its twig comes out of it, and two more layers of leaves lie behind the outer one, so nothing hangs in the air and a gap shows darker crown.
- **The path is trodden in:** a bed below the turf, two ruts, lumps, and earth that is darker where it lies low. Grass never ends on a line: `land.verge` is the strip of short, pale tufts that thins out onto the earth.
- **A boulder is not a large stone.** `land.boulder(size)` joins a few cut blocks of different heights into one solid. Shape, light and paint agree on it, because all three come from the mesh: each facet is one flat face with one tone and one shading, the crevice between two blocks is a dark strip, the worn outer edges carry a pale line, and a crack ends where its facet ends. Shallow second cuts flake it (`flakes=`), and the whole stack leans a little (`lean=`, degrees) a way its seed picks; `lean_to=` aims it, such as at the sun. Use it for what stands over knee height, and `land.rock` for the stones round it. `land.ground` and `land.height` are a meadow's patch; a whole landscape's ground is blender-environments.
- **A rock is worn and painted,** stones and boulders with one paint: rounded edges (`soft=0` for crisp ones) with a pale line that is uneven, broken and faint in shade; soft and hard brush patches inside a plane, lichen at the edges, cracks, moss; larger rocks have more marks (from `size=`; scaling an object scales them). Joined stones lose where their broad planes are, so lichen comes back there. Change the weather with `material=land.painted('rock', weather={'lichen': .8})` (keys: `land.WEATHER`) and share one such material. The old look: `flakes=0, lean=0` is the old boulder's shape, `weather` all 0 but `line_break=1` is near the old stones' paint.
- **On a slope** `on=` leans a stone with the ground (`tilt=` 1 all the way, 0 upright; a tall stone leans less, so that it does not tip).
- Put the sun to the side. Behind the camera everything is lit and flat; behind the trees everything is shade.
- `land.sun` is far too bright for other materials: its light is only read to tell lit from shaded.

Why each part is built as it is, with the numbers: `references/drawn-meadow.md`.

**The meadow in a game** (a free camera, a sun that moves): `import game; game.export('//meadow.glb')` bakes the paint without sun or shadow, writes the masks, the tints and the grass as places, and leaves the scene as it was; `game.check(path)` reads the files. A game's trees are leaf cards: `drawn.foliage(t, material, level='near')`, `'middle'` or `'far'` (the default `'picture'`, every leaf real, is for renders), checked by `nature_check.level(t)`. The engine's shader, with a Godot one: `references/engine-shader.md`.

## Check

`nature_check.check(t)`, or with nothing for the whole scene: branches thicker than their parent or hanging beside it, leaves in the air, a crown like a ball or a rack, a tree out of scale or squeezed, one tree too often, two winds in one picture, faces. `check(faces=50000)` holds a budget. After `wind.blow`, `nature_check.wind(t, loop)` steps through the loop.

Then look. Render the tree black on white at 100 pixels high: can you name it? `nature_check.crown(t)` gives the numbers of the outline without a render. Then look from below into the crown, and at the foot of the trunk.

## Not here yet

Leaves that fall from a tree are blender-particles. Realistic rocks, cliffs, terrain (a whole landscape's ground is blender-environments), snow, water plants, ferns, shrubs. Simple stones: `blob` and `scatter` of blender-modeling. `nature_check` judges a drawn meadow's surroundings, not its looks: look at it.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
