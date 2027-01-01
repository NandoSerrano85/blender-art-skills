# Edited face normals under a sun that moves

For issue 154. Measured on 1 January 2027 with Blender 5.3.1, Eevee through a software Vulkan driver. `face_normals.py` repeats it. The picture is `face_normals_eight_suns.png`.

## The question

The source of the issue says that edited normals go wrong in a game with a free camera and a sun that moves. Our own faces use edited normals (`toon.round_normals`). Which edits do harm?

## What was measured

- **Jump.** The sun goes round the head in steps of 5 degrees, 25 degrees up. For each step: the share of the surface that changes between lit and shade. The largest step counts. It is compared with the same mesh under its own normals.
- **Turned far.** The share of the surface whose normal is more than 75 degrees off the mesh's own.

Heads: three shapes of `figure.Head`, and Blender's monkey as a head made by hand. No downloaded scan or anime head was at hand: the session could not reach a model site.

| Case | Jump, more than own normals | Turned over 75 degrees |
|---|---|---|
| Own normals | 0 | 0 % |
| Ball or egg (`round_normals`, 0.45 to 1, squashed or not), kit head | -0.8 to 0.8 points | 0 % |
| The same, monkey (ears stick out) | 0.5 to 2.6 points | 0 to 13 % |
| glTF round trips; decimated to 2 and 10 % with smooth, sharp or flat faces | -2.4 to 0.7 points | under 0.5 % |
| Front in two flat planes | 15 to 17 points | 0 to 2 % |
| Front all one way | 31 to 36 points | under 1 % |
| Round head, then 20 % / 35 % / 60 % / 90 % of the front straight ahead | 6 / 11 / 19 / 28 points | 0 % |

## What follows

1. **A ball or an egg does no harm from the sun.** The shade edge stays one line and moves smoothly, at every one of the eight directions. It is cleaner than the head's own normals. So custom normals alone are no fault.
2. **Flat groups of normals do harm.** A group that points one way turns from lit to shade in one step. With the front all one way, the whole face switches at once and stays dark from 90 to 270 degrees. Such shapes are drawn for one light.
3. **A ball over a part that sticks out does a different harm.** The monkey's ears are lit as if they were part of the ball: dark with the sun in front, lit with the sun behind. This happens under a fixed light too.

## The rule for the check

For the game target only, on face parts only:

- **Jump more than 10 points over the mesh's own: should fix.** The highest sound case is 2.6 points, the lowest flat-plane case is 15.
- **Over 5 % of the surface turned more than 75 degrees: a note.** The monkey with a full ball has 12 to 13 %, every kit head 0 %.

Never a must fix: a person may want the drawn shapes and keep the sun still in that scene.

## Limits

- A small drawn patch (under about a third of the front) is not found.
- The sun was stepped at one height. A patch that faces up or down, such as a lid, can switch unseen.
- Cast shadows were off, as in `toon.toon` by default.
- The head was judged from the mesh; only the front view was rendered.
