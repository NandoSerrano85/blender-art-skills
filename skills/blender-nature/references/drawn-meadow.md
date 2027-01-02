# A drawn meadow

How an anime field is put together: ground, path, grass, boulders, trees and the light that joins them. `scripts/land.py` builds the first four; `drawn.foliage` does the trees.

The method is taken from a making-of film of a meadow built entirely in code (a web engine, shared by OEG Cyber Hub in December 2026), stepped through frame by frame. Its source was not published, and no link to it is known: the numbers below are the ones its code panels showed on screen, and cannot be checked from here: each is marked (not verified). It is in the style of Andrew DiZenzo's character repository, https://github.com/andrewtdiz/anime-pilot, which holds the character method and no scenery.

## What makes it read as painted

- **One sun tint and one shade tint for everything.** Every surface is its own flat paint multiplied by one of two colours: a warm one where the sun reaches, a cool blue-violet one in shade. Grass, rock, bark and earth then shift together, as on a painted background. This is `land.SUN` and `land.SHADE`. Hand the pair to every material in the picture, with `land.tones(paint)` for materials from blender-cel-shading.
- **Two tones, with the border between them drawn.** Light and shade meet on a clean edge. Cast shadows are part of the shade, not a second darkening.
- **Shapes that are few and large.** A crown is a dozen masses, a boulder a dozen flat faces, a field two greens.
- **Detail near the camera only.** Real blades stand where the camera is; farther off the ground colour carries the grass.

## Ground and path: `land.ground`

The film paints the field in the material, not in the mesh:

1. Soft noise stretched along one direction makes brush strokes. A step through it mixes **two greens** (#6CAD42 and #AAD152 on screen, not verified). The film blends over a wide band (0.28 to 0.72, not verified); `painted('turf')` uses a narrower one for a cleaner cel.
2. A second mask says where the **earth** is. Its border is torn by noise at two sizes, so a path looks worn rather than ruled. Earth is two tones too (#DAC388, #ECDAA2, not verified), with a few pale pebbles.
3. The earth is not one colour: soft blotches, bleached streaks, darker damp patches, fine grit, and real pebbles that throw their own small shadows.
4. The path lies a little lower than the field.

Flat, evenly coloured earth is the first thing that gives a built scene away. So `land.ground` treads the path in: a bed 7 cm below the turf, two ruts beside a middle that stands, and lumps. It writes how low the earth lies as the attribute `damp`, and the paint is darker there, so the ruts read as ruts even where the light is flat. `land.pebbles(ground)` lays the stones.

`land.ground(size, path=[...])` stores the mask as the attribute `soil` and the material tears its edge further. `land.keep_off(ground)` gives the same mask to `flora.cover(avoid=...)`.

**Grass does not end on a line.** In the film the tall grass gives way to a strip of short, paler grass about half a metre to a metre wide (not verified), which reaches onto the earth in tongues, and a few single tufts stand out on the path. Bare turf colour between the last blades and the earth reads as a green stripe and gives the scene away. `land.verge(ground)` is that strip: many tufts by the turf, few and low on the earth. The turf paint is dark under it, like the foot of the grass.

## Grass: `land.tuft`

- **A blade is a strip** of a few rows, two points to a row and one at the tip. It is widest about a third of the way up and ends in a point.
- **It bends with the square of its height**, so the foot stands and the tip leans.
- **A tuft is a handful of blades a golden angle apart** (2.399 radians), each farther out than the last by the square root of its number. None hides another.
- **The film's tufts stand on a grid, each moved within its cell** and turned at random. `flora.cover` places them at random instead, in patches.
- **Colour runs from a dark foot to a light tip.** A few blades are dry and yellow.
- **Every blade is shaded as if it looked straight up.** A field lit by its real blade normals flickers into noise; with one normal the light adds none. The colours still differ, foot to tip and tuft to tuft, so a thick field stays lively, and far off it reads as a fine even texture. Cover thinly there.
- The film draws about 11,000 blades (not verified) near the camera and lets their height fall away toward the rim of that patch. Here: cover thickly what the camera sees, and thinly beyond.

Do not give blades an outline: a line on both sides turns a blade black.

## Boulders: `land.rock`

1. **Block it in:** a few rounded blocks, a large one and smaller ones at its foot.
2. **Cut it with planes.** Each plane leaves one flat face with crisp edges. About ten cuts turn a pebble shape into a boulder. This is the step that makes it look carved.
3. **Break flakes off:** shallow cuts that take only a corner or an edge. The film does it with cell patterns at three sizes, 20 cm and 6 cm deep (not verified).
4. **One tone to a face,** between a cool grey (#9B9F9F) and a warm stone (#CDC3AD; both greys not verified). Faces in shade take the shade tint, which is why they turn blue.
5. **Moss where the stone looks up** (#4B8033 to #88B64C, not verified). One number moves the line: `moss=`.
6. **Paint over the faces.** Seen close, the film's boulder is not flat colour: soft blotches, pale brush strokes, cool grey-blue where it is weathered or turned from the light, and a few thin dark cracks that fork and stop. It lays this on from three sides, so it needs no unwrapping. `painted('rock')` does the same in the stone's own space.
7. **Edges are worn.** The faces are flat but meet softly. Every cut edge is taken off into a narrow strip; `soft=0` keeps the edges crisp. The paint draws the pale line inside that strip: the mesh says how far across a strip each point is (`across`, measured from the two faces the strip joins; where three strips meet there is no line), noise in the paint says how wide the line is there and where it is rubbed out, and in shade it is nearly gone. A short strip gets none, so about 38 % of the strip area has no line before `line_break` takes its share (about half at `soft=2.5`). A line of one width round every facet reads as a net.
8. **Moss is patches, not a lid.** Soft-edged, lighter in the middle, only on part of what looks up, with grass growing in it. Small stones lie at the foot, and the stone is darker where it meets the ground.

### A boulder is built differently: `land.boulder`

One cut block, however well painted, reads as a cut gem. The film's large rocks are a main block and lower, smaller ones round it, each turned its own way and cut by planes, joined into one mass. That gives steps, ledges and a broken outline.

**What is modelled must be what is lit and what is painted.** Two ways of getting this wrong, both tried here and both visible at once:

- Shading a smooth skin as if it had facets (normals that say "flat" on a mesh that is not). Light and cast shadow then disagree, and lit patches float across the stone.
- Painting seams, cracks and worn edges from a pattern that does not know where the edges are. The lines then run beside the corners instead of on them.

So `land.boulder` takes everything from the mesh itself:

1. The blocks are joined by a real union, so the place where two meet is a real edge. Slivers are taken out, and a skin that is not closed is built again.
2. Every cut is one flat face. It is lit with exactly its own normal and has one tone.
3. An outer edge that turns by more than 15 degrees is worn off into a narrow flat face, in which the paint draws its pale line. A crevice that turns by more than 32 degrees becomes a narrow dark strip. The paint only colours those strips, so a line can be nowhere but on an edge.
4. Cracks are drawn on some facets and not on others, so a crack ends where its facet ends. Moss lies on the faces that look up.
5. What no cut touched stays round and is lit as round.

A boulder is a few hundred faces. Stand two or three together with stones from `land.rock` at their feet, and let grass grow up to them. **Weathered, not only cut.** After the first cuts each block is flaked: up to eight second cuts, each tilted a little off a first one, 0.11 or 0.035 of the block's smallest side deep (the film's two depths, as shares; `flakes=`). The stack then leans 2 degrees a way its seed picks and is cut flat again where it stands, so no bed of it is level (`lean=`; `lean_to=(x, y)` aims it). The light and `turn=` are no inputs of the shape. At 6 degrees the meadow's boulder lost its dark tone. The film's skin is also pushed in by a pattern of cells, which is not done here.

### One paint for stones and boulders

`painted('rock')` is what both builders wear, and both hand it the same things: one tone to a face, strips with `across`, flat faces lit as flat. `land.WEATHER` holds its numbers, each 0 to 1: `line_vary`, `line_break`, `line_shade`, `patches`, `tear`, `blots`, `lichen`. From a second film (Kristof Dedene, Ghibli style procedural rocks, transcript only) come patches with edges soft in one place and hard in the next, patches tearing the edge of the shade (here on the round skin only: on a flat face, lit evenly, a tear closes into a hole), and large washes with a darker rim. The film's patches cross the facets; here each plane has its own, and one takes under a third of the step between two tones, or the planes turn to mud at meadow distance. Washes are off (`blots` 0): unseen when weak, targets when strong. Lichen keeps off the middle of the broadest planes. The marks grow as the square root of the rock's size, so a rock of 20 m shows more of them than one of 2.6 m. Each other `weather=` is another material to prepare: make one and share it.

On a slope, `on=` fits a plane to the ground under the base, leans the stone with it (`tilt=`, at most 45 degrees, and less for a tall one, so that its own weight stays over its base, which is printed) and sinks it until no point of the base is in the air. At 25 degrees 11 to 25 % of a stone's or boulder's points are below the ground (the base itself is sunk on purpose); upright, 48 to 83 %.

## Trees: `drawn.foliage`

The film builds a tree as a trunk of rings with a radius each, limbs that fork into the crown, and a **table of about eleven balls** (place, width, height; not verified) that say where the crown is. Some 1,500 cards (not verified) of leaf clusters are scattered over the balls, and **each card takes the shading of the ball it sits on**. That gives clean tones across thousands of leaves, and a leafy outline.

`drawn.foliage(tree, land.painted('leaf'))` does this from a grown tree, with real leaves in place of pictures of leaves:

- About eleven balls, found from where the tree's own leaves are, wide enough to overlap into a closed crown. The film's balls are large against the crown (1.3 to 2 m in a crown 8 m wide, not verified), so no single ball shows.
- **No mass is a ball.** Each carries two smaller ones, and clusters stand in and out of the surface by a tenth of its radius. A crown of clean spheres looks like balloons. The film gets the same from clusters nearly as wide as a ball.
- Clusters only on the outside of the heap, never where one ball is inside another. Otherwise lit leaves poke through a shaded side as crumbs.
- Every leaf is shaded as its place on its ball, mixed half and half with its place on the whole crown. Each mass then turns from light to dark by itself, and the crown does so as a whole.
- **A soft turn, not a hard step:** deep shade under each ball, a middle tone, and yellow-green leaves where the sun is full on, with the leaves themselves as the grain. Leaves take no cast shadow from each other, which would break the tones up.
- **Darker in the folds between two balls,** from how near a leaf is to the next ball. This is what separates the masses.
- A small dark ball inside each mass, always in shade, so that no sky shows through.
- Each cluster has its own tint between two greens.

**Near the camera the parts are modelled, and the paint follows the model.** A cluster is a sprig: a twig lying along its ball and drooping, with a dozen leaves left and right of it, each with a stalk, folded along its rib and bent down toward the tip. The two halves of a leaf are lit a little differently, which is what shows the fold in two flat tones. `drawn.trunk` gives the thick wood four times its points and cuts the bark into plates about 11 cm wide with furrows between them; each plate breaks at its own height, since breaks at one height all round read as a hoop. It writes where the furrows are, and `painted('bark')` colours those, so the painted plates are the modelled ones. On a boulder, moss is many small cushions pressed into a lumpy mat, higher toward the heart of each patch, with blades of grass in it, and nothing is painted under it.

**A leaf must never hang before nothing.** Three things made leaves look as if they floated, and each has its own cure: a sprig laid straight leaves the curve of its ball at both ends, so every leaf is put back onto the ball; a twig that starts in the air has nothing to hang from, so it starts a tenth of a radius inside; and where the outer leaves thin out one saw a smooth dark ball or the sky, so two more layers of leaves lie at 0.84 and 0.70 of the radius, each darker than the one outside it. Bark plates of one width that all break at the same spacing read as bricks: the ridges wander as they climb, every plate has its own length from half a metre to nearly two, and only about half of them break.

`drawn.crown` is the plainer way: solid masses with leaves on the rim only. The film's trunk forks low into five or six limbs that stay visible under the crown. Its bark is long plates that run along trunk and limbs, dark and lighter brown with hard edges (#6E5A48, #9E866B on screen, not verified), mostly in the crown's shade. `painted('bark')` draws such plates along each branch, from the attribute `grain`. The leaf paint starts from #569E40 (not verified).

## Light

The paint reads one sun of 50 or more, in Eevee, under a world no brighter than 1, with the view transform Standard. `nature_check.check()` reports what is off. Nothing of it travels in a glTF or FBX file.

The film's sun stands at about 45 degrees (not verified), from the left and a little in front. With the sun behind the camera everything is lit and flat; with it behind the trees everything is shade. From the side, every crown and stone shows both tones and shadows cross the ground.
