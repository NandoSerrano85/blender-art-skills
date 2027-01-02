# Edited face normals under a sun that moves

For issue 154. Measured on 1 January 2027 with Blender 5.3.1, Eevee through a software Vulkan driver. `face_normals.py` repeats it. The picture is `face_normals_eight_suns.png`.

## The question

The source of the issue says that edited normals go wrong in a game with a free camera and a sun that moves. Our own faces use edited normals (`toon.round_normals`). Which edits do harm?

## What was measured

The numbers here and on the sheet are the ones `figure_check.face_shade` uses.

- **Jump.** The sun goes round the head in steps of 5 degrees, 25 degrees up, and then over it from one side to the other. For each step: the share of the surface that changes between lit and shade. The largest step counts. It is taken for the whole part and for its front half, which holds the face.
- **Without the edit.** The same jump for the same mesh under its own normals and under normals pulled to its large faces. The larger of the two counts, so that a flat face that is really flat is not blamed on an edit.
- **Turned aside.** The share of the largest piece whose normal is more than 75 degrees off the mesh's own.

Heads: three shapes of `figure.Head`, and Blender's monkey as a head made by hand. No downloaded scan or anime head was at hand: the session could not reach a model site.

| Case | Jump, more than without the edit | Turned aside |
|---|---|---|
| Ball or egg (`round_normals`, 0.45 to 1, squashed or not), kit head | -1.0 to 0 points | 0 % |
| The same, monkey (ears stick out) | 0.2 to 2.4 points | 0 to 13 % |
| glTF round trips; decimated to 2 and 10 % with smooth, sharp or flat faces | -1.0 to 0.4 points | under 0.5 % |
| Flat shaded low-poly ball; box shaped heads with weighted normals, flat faces or a ball; glasses or a mask lying on the face | -11 to 0 points | 0 % |
| 120 box shapes with weighted normals | at most 0.9 points | |
| Front in two flat planes | 28 to 30 points | under 1 % |
| Front all one way | 56 to 59 points | under 1 % |
| Round head, then 20 % / 35 % / 60 % / 90 % of the front straight ahead | 12 / 22 / 37 / 54 points | 0 % |

## What follows

1. **A ball or an egg does no harm from the sun.** The shade edge stays one line and moves smoothly, at every one of the eight directions. It is cleaner than the head's own normals. So custom normals alone are no fault.
2. **Flat groups of normals do harm.** A group that points one way turns from lit to shade in one step. With the front all one way, the whole face switches at once and stays dark from 90 to 270 degrees. Such shapes are drawn for one light.
3. **A ball over a part that sticks out does a different harm.** The monkey's ears are lit as if they were part of the ball: dark with the sun in front, lit with the sun behind. This happens under a fixed light too.
4. **A fan of triangles at the mouth shows.** `mouth_fan_eight_suns.png` is a close view of the mouth. With its own normals, the fan gives a star of spikes with the sun at the side, and specks near the front. The kit's rings of quads give none. Round normals take the spikes away.

5. **Sound heads have few triangles at one point.** Triangulated, decimated to 10 and 2 %, and remeshed, the mouth area of the kit's heads and the monkey reaches 9. A planar Decimate of 3 to 40 degrees with a Triangulate brings a kit head to 14. The limit is 15.

## The rule for the check

On face parts only:

- **Jump more than 10 points over the mesh without the edit:** should fix when the target is `game`, a note when no target is stated, nothing for `drawn` and `film`. The highest sound case measured by the script is 2.4 points, and a second reader measured 8.3 on a rounded, bevelled cylinder head of 122 faces; the lowest flat case is 12.
- **Over 5 % turned aside: a note, for every target.** The monkey with a full ball has 12 to 13 %, every kit head 0 %.

Never a must fix: a person may want the drawn shapes and keep the sun still in that scene.

## Limits

- A drawn patch on under about a fifth of the front is not found (10 % of the front gives 6 points).
- The sun goes on two paths. A patch can switch at a step neither of them takes.
- Cast shadows were off, as in `toon.toon` by default.
- The head was judged from the mesh; only the front view was rendered.
- The front of the head is taken to face -Y. A head turned away is held by its whole surface only.
