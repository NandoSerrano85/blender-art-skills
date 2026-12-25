# Baking and UVs: when it goes wrong

Prepare: both models in the same place, scale applied, the light one unwrapped without overlaps, with a triangulate modifier if it goes to a game engine, so that both programs split the quads the same way. Then `bake_set`.

| What you see | Usual cause |
|---|---|
| Checker squares stretched | Scale not applied, or a curved area with too few cuts. A larger image does not help |
| Squares of different sizes | Islands not scaled to match: average the island scale, then pack |
| Black or empty bake | The image node is not the active one, the high model is hidden from rendering, or the order of selection is wrong |
| Holes or black patches | Reach too small. Raise it from 3.5 % of the size, a little at a time |
| Ghosts of other parts | Reach too large, or parts too near each other: bake them apart, or pull them apart for the bake |
| Colour map is black in places | Those parts are metal, which has no diffuse colour. `bake_set` turns metallic off for that map |
| Light and shadow in the colour map | Direct and indirect must be off: only colour |
| Lines along the seams | Margin too small. Use a sixty-fourth of the image size: 16 pixels at 1K |
| The surface turns lilac | The normal map is plugged into Base Color |
| Lit from the wrong side | DirectX normals in an OpenGL program, or the reverse: flip green |
| Outline still blocky | A normal map cannot change an outline: give the light model more sides there |
| Painted pixels gone after reopening | The image was never saved. Images are saved apart from the .blend |

Several tiles (UDIM) are for heroes seen very close. One 2K tile is enough for most props; keep the texture density of neighbouring objects within about a factor of two.
