# A drawn meadow

How an anime field is put together: ground, path, grass, boulders, trees and the light that joins them. `scripts/land.py` builds the first four; `drawn.foliage` does the trees.

The method is taken from a making-of film of a meadow built entirely in code (a web engine, shared by OEG Cyber Hub in December 2026), stepped through frame by frame. Its source was not published, and no link to the film was kept: the numbers below are the ones its code panels showed on screen, and cannot be checked from here. It is in the style of Andrew DiZenzo's character repository, https://github.com/andrewtdiz/anime-pilot, which holds the character method and no scenery.

## What makes it read as painted

- **One sun tint and one shade tint for everything.** Every surface is its own flat paint multiplied by one of two colours: a warm one where the sun reaches, a cool blue-violet one in shade. Grass, rock, bark and earth then shift together, as on a painted background. This is `land.SUN` and `land.SHADE`. Hand the pair to every material in the picture, with `land.tones(paint)` for materials from blender-cel-shading.
- **Two tones, with the border between them drawn.** Light and shade meet on a clean edge. Cast shadows are part of the shade, not a second darkening.
- **Shapes that are few and large.** A crown is a dozen masses, a boulder a dozen flat faces, a field two greens.
- **Detail near the camera only.** Real blades stand where the camera is; farther off the ground colour carries the grass.

## Ground and path: `land.ground`

The film paints the field in the material, not in the mesh:

1. Soft noise stretched along one direction makes brush strokes. A step through it mixes **two greens** (#6CAD42 and #AAD152 on screen). The film blends over a wide band (0.28 to 0.72); `painted('turf')` uses a narrower one for a cleaner cel.
2. A second mask says where the **earth** is. Its border is torn by noise at two sizes, so a path looks worn rather than ruled. Earth is two tones too (#DAC388, #ECDAA2), with a few pale pebbles.
3. The earth is not one colour: soft blotches, bleached streaks, darker damp patches, fine grit, and real pebbles that throw their own small shadows.
4. The path lies a little lower than the field.

Flat, evenly coloured earth is the first thing that gives a built scene away. So `land.ground` treads the path in: a bed 7 cm below the turf, two ruts beside a middle that stands, and lumps. It writes how low the earth lies as the attribute `damp`, and the paint is darker there, so the ruts read as ruts even where the light is flat. `land.pebbles(ground)` lays the stones.

`land.ground(size, path=[...])` stores the mask as the attribute `soil` and the material tears its edge further. `land.keep_off(ground)` gives the same mask to `flora.cover(avoid=...)`.

## Grass: `land.tuft`

- **A blade is a strip** of a few rows, two points to a row and one at the tip. It is widest about a third of the way up and ends in a point.
- **It bends with the square of its height**, so the foot stands and the tip leans.
- **A tuft is a handful of blades a golden angle apart** (2.399 radians), each farther out than the last by the square root of its number. None hides another.
- **The film's tufts stand on a grid, each moved within its cell** and turned at random. `flora.cover` places them at random instead, in patches.
- **Colour runs from a dark foot to a light tip.** A few blades are dry and yellow.
- **Every blade is shaded as if it looked straight up.** A field lit by its real blade normals flickers into noise; with one normal the light adds none. The colours still differ, foot to tip and tuft to tuft, so a thick field stays lively, and far off it reads as a fine even texture. Cover thinly there.
- The film draws about 11,000 blades near the camera and lets their height fall away toward the rim of that patch. Here: cover thickly what the camera sees, and thinly beyond.

Do not give blades an outline: a line on both sides turns a blade black.

## Boulders: `land.rock`

1. **Block it in:** a few rounded blocks, a large one and smaller ones at its foot.
2. **Cut it with planes.** Each plane leaves one flat face with crisp edges. About ten cuts turn a pebble shape into a boulder. This is the step that makes it look carved.
3. **Break flakes off:** shallow cuts that take only a corner or an edge. The film does it with cell patterns at three sizes, 20 cm and 6 cm deep.
4. **One tone to a face,** between a cool grey (#9B9F9F) and a warm stone (#CDC3AD). Faces in shade take the shade tint, which is why they turn blue.
5. **Moss where the stone looks up** (#4B8033 to #88B64C). One number moves the line: `moss=`.
6. The film also lays a painted crack texture over it from three sides. `land.rock` has no cracks yet.

## Trees: `drawn.foliage`

The film builds a tree as a trunk of rings with a radius each, limbs that fork into the crown, and a **table of about eleven balls** (place, width, height) that say where the crown is. Some 1,500 cards of leaf clusters are scattered over the balls, and **each card takes the shading of the ball it sits on**. That gives clean tones across thousands of leaves, and a leafy outline.

`drawn.foliage(tree, land.painted('leaf'))` does this from a grown tree, with real leaves in place of pictures of leaves:

- About eleven balls, found from where the tree's own leaves are, wide enough to overlap into a closed crown.
- Clusters only on the outside of the heap, never where one ball is inside another. Otherwise lit leaves poke through a shaded side as crumbs.
- Every leaf of a cluster has one normal, halfway between its ball's and the whole crown's. The border between tones is then made of whole leaves.
- **Three tones, from the sun's direction alone:** deep shade under each ball, a middle tone, and yellow-green leaves where the sun is full on. Leaves take no cast shadow from each other, which would break the tones up.
- A dark ball inside each mass, so that no sky shows through.
- Each cluster has its own tint between two greens.

`drawn.crown` is the plainer way: solid masses with leaves on the rim only. Bark is two browns (#6E5A48, #9E866B); the leaf paint starts from #569E40.

## Light

The paint reads one sun of 50 or more, in Eevee, under a world no brighter than 1, with the view transform Standard. `nature_check.check()` reports what is off. Nothing of it travels in a glTF or FBX file.

The film's sun stands at about 45 degrees, from the left and a little in front. With the sun behind the camera everything is lit and flat; with it behind the trees everything is shade. From the side, every crown and stone shows both tones and shadows cross the ground.
