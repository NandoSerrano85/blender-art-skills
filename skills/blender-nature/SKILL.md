---
name: blender-nature
description: Grow trees, flowers and ground cover in Blender with Python that read as their species - oak, beech, maple, cherry, pine, birch, poplar, weeping willow, spruce and palm in real metres, with limbs as thick as the crown asks for and every leaf on a twig; daisy, sunflower, tulip and poppy; grass, clover, moss, ivy and fallen leaves in patches; seasons, wind that loops, and drawn crowns for anime backgrounds. Use for any forest, garden, meadow, park, plant, foliage or landscape planting in Blender, and when a tree looks like a lollipop, a crown is too thin or too round, leaves float beside their branch, a scatter shows its repeats, or a scene is too heavy because of leaves. Not for rocks, terrain or water.
---

# Blender nature

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

```python
import tree, flora, wind, nature_check
t = tree.grow('oak', seed=3)                                        # t.wood, t.leaves, t.facts; 17 m high, a quarter of a million leaves, some seconds
b = tree.grow('birch', height=14, season='autumn', at=(12, 4, 0));  tree.copy(b, (18, 9, 0), turn=80, scale=.9)
grass = [flora.clump('meadow', seed=i) for i in range(5)];  flora.cover(ground, grass, per_m2=60, patch=2, avoid=[(0, 0, .8)])
wind.blow(t, strength=.5, loop=96);  nature_check.check(t);  nature_check.wind(t, loop=96)
```

## Trees

A tree is read by its outline before anything else: height against width, where the crown starts, its widest level, whether twigs hang. Choose the species for its outline, then the seed.

| Outline | Species |
|---|---|
| Broad, heavy limbs | `oak`; `beech` (egg shaped, smooth grey), `maple` (round) |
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
- For a game or an export: a small `detail`, then `tree.realize(t)`. For your own look: `materials=(bark, leaf)`.

`references/botany.md` says why: how trees fork, how thick a branch may be, how leaves sit, with the source of each number.

## Flowers and ground

- `flora.flower(kind)`: daisy, oxeye, sunflower, tulip, poppy. `open=` from bud to wide. One plant, one mesh.
- `flora.clump(kind)`: lawn, meadow, clover, moss, litter (fallen leaves, `species='maple'`). Tufts for `flora.cover`.
- `flora.cover(ground, sources, per_m2, patch)` spreads tufts or flowers in patches. Plants come in company: use `contrast=.8` or more for flowers, less for grass. Start with lawn 400 to 600 a square metre, meadow 50 to 150, moss 900, poppies 2.
- Cover densely only what the camera sees, and use a second, thin cover with a larger `size=` for the distance. Lay it where the ground colour is already right: bare grey between blades looks like a mistake.
- `flora.ivy(wall, start, reach)` creeps over any object.

## Light and wind

- Light from behind or the side makes leaves glow; light from the camera makes a crown flat. The leaf materials let light through. `golden_hour` of blender-lighting-render suits every plant.
- `wind.blow(what, strength, loop)`: the trunk bends, limbs swing out of step, leaves flutter. It reads the frame, so there are no keys; render frames 1 to `loop`. Small trees are quick, tall ones slow. Give one `loop` and one `toward` to everything in the picture.

## Drawn

For anime and cel shading, thousands of small leaves flicker. `drawn.crown(t, material)` puts a few big masses with a leafy edge in their place, shaded as calm balls, and takes off the twigs. Give it a two-tone material from blender-cel-shading. Birch, willow and palm keep their own leaves: give them the flat material.

## Check

`nature_check.check(t)`, or with nothing for the whole scene: branches thicker than their parent or hanging beside it, leaves in the air, a crown like a ball or a rack, one tree too often, faces. `check(faces=50000)` holds a budget. After `wind.blow`, `nature_check.wind(t, loop)` steps through the loop.

Then look. Render the tree black on white at 100 pixels high: can you name it? `nature_check.crown(t)` gives the numbers of the outline without a render. Then look from below into the crown, and at the foot of the trunk.

## Not here yet

Rocks, cliffs, terrain, snow, water plants, ferns, shrubs. Simple stones: `blob` and `scatter` of blender-modeling.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
