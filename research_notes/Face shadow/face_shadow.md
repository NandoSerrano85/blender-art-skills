# Face shade under a moving sun (issue 148)

Pictures on the standard head `CUTS['grown']` (pull request 175), faces only.

- `gate_three_ways.jpg`: egg normals, four flat directions (by hand, no edges cut along the shapes, so its borders are rough), face map; the sun every 15 degrees from front to back at heights 15, 45 and 80. `gate_egg.jpg`, `gate_four.jpg`, `gate_map.jpg`: all 24 directions. Made with the first form of the shapes; the noon shape and the blend changed since.
- `sun_round.webp`, `sun_round.jpg`: the present face map, the sun going round in 24 steps at 20 degrees up, Blender beside Godot 4.6 (one sample at each pixel centre in both). 0.14 % of the head's pixels differ on average, 0.36 % at worst.
- `sun_noon.jpg`: the noon picture comes in: 58 to 70 up at 90, 135 and 180 round, one row with hair, and 72 to 84 up with the sun behind.
- `sun_high.jpg`: the face map under a high sun, 60 and 70 degrees up, eight suns round, Blender.

The method: Genshin-style face shading is known practice; PrimoToon (GPL-3) was read for it by another session. Its code was not opened for this work.
