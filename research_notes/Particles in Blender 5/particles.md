# Particles: the particle system, a formula in geometry nodes, or a simulation zone

Gate note for issue 9. Every number comes from `measure.py` beside this note, run on Blender 5.0.1 and 5.3.1 (the `bpy` module, headless Linux, no graphics card, 4 cores). The two gave the same answer everywhere below unless it says otherwise.

The three things compared make the same fall: 500 pieces through a box 4 m high at 1 m a second.

- **Particles:** the particle system, born before frame 1, rendered as an object.
- **Formula:** geometry nodes that work out each place from the piece's number, the seed and Scene Time. Nothing is carried from frame to frame.
- **Zone:** a geometry nodes simulation zone that moves the pieces a step each frame.

## What was measured

| Question | Particles | Formula | Zone |
|---|---|---|---|
| Frame 60 rendered alone, in order, on a second run (`same`) | in order twice: alike. Jumped to: **other places** | **the same all four times** | in order twice: alike. Jumped to: **other places** |
| Needs a baked cache (`cache`) | yes, for a frame alone | no | yes, for a frame alone |
| After a bake, count changed, no new bake | other pieces than asked; `is_outdated` stays False | - | **the old 500 are still shown** |
| Loops (`loop`) | no: other places one loop later | **yes: frame 1 is frame 49** | not by itself |
| Motion blur (`blur`) | Cycles and Eevee | Cycles and Eevee | not measured |
| Collides (`collide`) | **yes** (0 of 195 under a floor, 88 without it) | no | only what is built |
| 1,000 / 10,000 / 100,000: work for a frame (`cost`) | 0.1 / 1 / 8 ms | 0.3 / 0.7 / 3 ms | 0.2 / 0.6 / 3 ms |
| 100,000: to reach frame 48 | 1.2 s | 0.16 s | 0.12 s |
| Draws in Cycles and Eevee | yes | yes | yes |

- `count` of a particle system is the births over the whole span, not the pieces in the air: 500 asked, 162 there. The formula's count is what is there.
- A still takes about the same time either way: at 320x180 both engines stay under 11 s with 100,000 pieces here (Eevee through a software driver, so its times say little).

## What leaves in a file (`export`)

Each file was read back in an empty scene and looked at on frames 1 and 12.

| From | .glb | .fbx | .usd | .abc |
|---|---|---|---|---|
| Formula, instances | nothing | nothing | nothing | nothing |
| Formula, points | nothing | nothing | nothing | nothing |
| Formula, realized | one still pose | one still pose | **moves** | **moves** |
| Particle system | one still pose | nothing of use | **moves** | **moves** |

So an effect leaves as rendered frames, or as USD or Alembic after a Realize Instances node. No format for a game engine holds the motion: that is issue 74.

## Motion blur and the wrap

A formula that wraps (a flake that reaches the floor starts again at the top) moves a piece 4 m within one frame. With motion blur that is drawn as a smear:

| Engine, 180 px high picture | Bare | No size within half a frame of fall of both ends |
|---|---|---|
| Eevee, longest upright streak | **178 to 180 px** | 42 to 56 px (one frame of fall is 25 px) |
| Cycles, 256 samples, most lit pixels in one column | **177** | 70 |

The fade costs one Compare node and is built in. Eevee draws streaks about twice as long as the shutter says.

## Recommendation

**Your expectation holds.** A formula of the frame in geometry nodes for dust, snow, rain and leaves. It needs no cache, renders any frame alone, loops, and gives one result for a seed.

- **Particle system:** only where pieces must hit things. Bake it, and bake again after every change. Nothing in this phase needs it.
- **Simulation zone:** not for these effects. It has the particle system's need for a cache and does not collide by itself.
- **Rain streaks:** stretched geometry along the fall, not motion blur. The length is then the same in both engines and in a drawn picture.

## Not measured

- Collisions in a formula, beyond the ray down that ends a piece at a roof or a floor: a piece that slides or lies on what it hits.
- Motion blur of the zone, and any GPU.
- Whether Unity, Unreal or Godot read the Alembic or USD files.
- The numbers of the tutorials (5,000 motes, 0.02 to 0.03 units, turbulence 2) are for the particle system. The builders take sizes from real sizes and the lens instead, and are judged by their pictures.

## Pictures

`sheet.jpg`: the four effects, realistic and drawn, rendered by the skill's builders with Cycles at 48 samples. Below them, parts of four frames of rain and of falling leaves, side by side.

`loop.webp`: a loop of 48 frames of snow and of falling leaves, every second frame.

Measured after the builders were written (5.3.1): the ray down that ends each piece at a roof or floor adds 4 to 12 ms a frame at 100,000 pieces and 8 to 14 ms at 200,000, over a still ground of 100 faces or of a million. A still mesh is joined once. A moving mesh of a million faces is joined on every frame and costs about 700 ms.

## Sizes and speeds

All are **house values**, chosen by looking at pictures. None was taken from a source that was opened.

| What | Value |
|---|---|
| Rain, falling speed | 7 to 9.5 m a second (the review of pull request 172 names Wikipedia, "Drop (liquid)", for about 8 m a second at 3 mm; not opened here) |
| Snow, falling speed | 0.7 to 1.3 m a second |
| Leaves, falling speed | 0.55 to 1.1 m a second |
| Snow flake | 7 to 24 mm wide, made larger where the picture would lose it |
| Rain streak | 4.5 mm half width times 0.5 to 1.3, half a frame of fall long |
| Dust mote | sized by the pixel, not by a real mote, which would not show |
