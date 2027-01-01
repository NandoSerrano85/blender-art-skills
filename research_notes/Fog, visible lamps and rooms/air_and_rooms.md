# Fog, mist and light shafts, lamps that are seen, rooms, flicker, dusk

The note behind issue 11 and the scripts `air.py` and `rooms.py` of `skills/blender-lighting-render`, with the checks they brought to `shot_check.check`. "Source" means a page that was opened and read. "Snippet" means a line seen in a search result only:
nothing rests on it alone. "Tutorial" means a number from the videos listed in issue 11: a starting point. "Measured" means in Blender, on 5.3.1 unless another version is named; small pictures, linear light.

![Fog, low fog, a bank of mist; a room with sun and shafts, a shaded lamp, a neon ring](air_and_rooms.png)

_Cycles, draft quality. Top: `air.fog(visibility=300)`, `air.fog(visibility=90, height=4)`, `air.mist(..., .8)`. Below: `rooms.windows` with `air.shafts`, `rooms.practical` with a shade, and as neon._

## 1. Fog

- Contrast falls with distance as e to the minus density times distance, and visibility is where 2 % of it is left: 3.912 over the density [1]. Under 1 km is fog, 1 to 2 mist, 2 to 5 haze [1].
- **Density in Blender is that density.** A glowing wall 20 m away behind Principled Volume at 0.05 should keep 0.368. Measured on 5.0.1: Cycles 0.369 with a black scattering colour, Eevee 0.372. With white air 0.469, because the air then shows light of its own.
- The tutorials' 0.001 to 0.01 are visibilities of 400 m to 4 km. So the builder asks for metres, or for the contrast that the subject keeps.
- **A world volume puts the sun out**: the ground fell from 0.66 to 0 in both engines (5.0.1 and 5.3.1). The manual says so [2].
- **Scattering fog takes the light of the scene away in Cycles only.** A box 700 m wide with a visibility of 160 m, sun at 25 degrees: ground 0.218 bare, 0.028 in Cycles, 0.24 in Eevee, where volumes throw no shadow on solid things [3].
- What we do instead: air that absorbs and glows in its own colour, for camera, mirror and glass rays only. The ground stays as it was, both engines agree, and an even fog gives no noise at all. The price: no lamp lights this fog, so the glow round a street lamp is not there. Toward the sun it glows by the Henyey-Greenstein curve at 0.6 (the tutorials have 0.6 to 0.9; a review gives aerosols 0.2 to 0.7, fog up to 0.9 [4]).
- **Patchy air:** the default, unbiased way of Cycles gave a grain of 0.22 on a post behind a bank of mist, equal steps (`volume_biased`) 0.021, in a quarter of the time and as bright. For fog that thins with height there was no difference on a level view. From above there was: the steps suit the size of the box, and a layer 2 m high in a box 800 m wide kept 0.545 of the contrast where 0.383 was right. With steps about as long as the layer is high it is 0.386. Eevee gave 0.54 with 64 slices of depth and 0.46 with 128; with the range cut to the ground in view it was up to 0.4 too clear over 3000 m of ground, for the slices grew with the ground. Now the range ends where the fog has done its work, the slices grow with the distance, and there are up to 256. From 20 m up, over 150, 1000 and 3000 m of ground alike, 0.368 comes out as 0.43 and 0.509 as 0.56 (5.3).
- **A camera that comes down into low fog:** the range of Eevee began below the first viewpoint, and the air near the camera was left out. With a camera that has keys it now begins at the lens: 0.447, 0.339 and 0.162 where 0.433, 0.330 and 0.156 are right (5.0 and 5.3).
- **The clip end in Cycles:** air that goes on past it is missing before the sky, while the ground is hazed. At 1000 m and a visibility of 3000 the sky was the same with and without haze.
- **What low fog costs in Cycles** (480 by 300, 64 samples, ground of 3000 m): no fog 3.4 s, even fog 7.3 s, fog 2 m high 38.7 s with 1024 steps, 17.6 s with 128 (a difference of 0.01 %), 13.1 s with 32 (0.3 %). So 128.
- **Haze and the sky:** even haze of 3 km turned the sky grey to the top of the frame. A layer of a thirtieth of the visibility leaves it blue; the share is by eye.
- Eevee samples air in tiles of 8 pixels: a picture 48 pixels wide showed a bank of 0.7 as 0.55. With tiles of 2 it was 0.69. At normal sizes this does not show.

- **What a volume shader takes away**, measured in both engines behind 20 m of 0.05: Volume Scatter density times colour (grey 0.5 leaves 0.606), Volume Absorption density times one minus colour (0.607), Principled Volume all of the density while its absorption colour is black (0.37), less when it is not (0.528 at 0.5). The check works with that, so clear water is not called fog.

## 2. Shafts

- In real proportions a beam is hardly there: with a sun of 8 and dust that dims 15 %, the beam region went from 0.064 to 0.076, beside a patch of 0.36 on the floor.
- Raising the density hides the room as well. `volume_factor` of the lamp does it in Eevee and **does nothing in Cycles** (0.076 with 1 and with 20). A second lamp that only the air sees works in both: at 20 times 0.487 in Cycles and 0.492 in Eevee.
- `strength=1` is about 11 times, chosen by eye. In a small closed room Eevee showed 60 % (42 % in Blender 5.0 and 5.1) of the light that Cycles added in the whole picture: in Cycles the beam goes on to the walls.
- Shadows in air are off by default in Eevee, and it scatters light once [3].

## 3. Lamps that are seen

- **A bulb that keeps its colour lights nothing.** One of 5 cm radius at strength 2, over a floor that a lamp of 10 W brings to 0.171: 0.0034 in Cycles, 0.0001 in Eevee. It needs 50 times that, and is white long before.
- What AgX leaves of a colour (saturation of a warm bulb): 0.28 at 1, 0.19 at 2, 0.13 at 4, 0.08 at 8, 0.03 at 16. Neon pink: 0.64, 0.44, 0.29, 0.18, 0.09. Hence 1 to 4, and a note from 10.
- **A closed bulb swallows its lamp**: 0.0034 of 0.171 left. With the bulb left out of the shadows it is 0.175 in Cycles and 0.171 in Eevee.
- No source gave a figure for how bright a lamp in shot should be against the key. That a second, hidden light does its work is common practice in film [5].
- Colours start from the usual temperatures: candle 1850 K, bulb 2400 to 2700, screens 6500 and more [6]. They are set by eye, not computed.

## 4. Rooms

Room of 5 by 6 m, one window of 1.4 by 1.3 m, against a picture with 3000 samples:

| Way | Noise at 128 samples | After the denoiser | Time |
|---|---|---|---|
| Light from the world | 0.21 | 0.053 | 2.5 s |
| With path guiding | 0.24 | 0.056 | 3.3 s |
| With a portal in the window | 0.115 | 0.049 | 3.4 s |
| An area lamp in the window, the sky for the eye only (against its own picture with 3000 samples) | 0.035 | 0.012 | 1.3 s |

- Portals halve the noise, but they do nothing for Eevee. An area lamp in the opening has a sixth of it and works in both, so `rooms.windows` uses that; the sky is then for the eye only.
- **Eevee against Cycles** in a room with one window: mean 0.161 against 0.235, median 0.073 against 0.160, with the sun 0.168 against 0.253. An even fill from the world of 0.2 brings the mean to 0.22 and makes the darkest corners brighter than in Cycles (0.083 against 0.063); at 0.1 they are 0.055. So 0.15. That was on 5.3; the versions differ. The same room with the sun, mean / median:

| | Cycles | Eevee | Eevee, fill 0.05 | 0.10 | 0.15 |
|---|---|---|---|---|---|
| 5.0, 5.1 | 0.253 / 0.175 | 0.239 / 0.159 | 0.257 / 0.178 | 0.274 / 0.196 | 0.292 / 0.215 |
| 5.2, 5.3 | 0.253 / 0.174 | 0.168 / 0.075 | 0.183 / 0.090 | 0.198 / 0.104 | 0.213 / 0.119 |

  So 0.15 since 5.2 and none before. The fill is multiplied by `strength`, or it would be all the light there is in a room at dusk.
- Bounces: with 2 the room has 93 % of its light, with 4 (the default for diffuse) 97 % and its darkest corner 92 %, with 8 99.6 % and 99 %. So 8.
- A window that a photographer accepts is a matter of opinion: 1 to 3 stops over the room, in forum threads (snippet). Real ones are 4 to 6: under 2 % of the light outside a room counts as too dark, over 5 % as well lit [8], and between the two lie 4.3 to 5.6 stops. The default is 2.

## 5. Light for one thing

`light_linking` works for lamps in both engines, receivers and blockers, on 5.0.1 and 5.3.1. For glowing meshes only in Cycles [9].

## 6. Flicker and dusk

- One candle in still air does not swing at a steady beat; bundles do, near 10 a second [10]. So the candle is slow waves with dips now and then. How far it wavers (12 %, fire 30 %) is by eye: no measurement was found.
- More than three flashes in a second can set off a seizure [11]. The source counts changes of a tenth of what the screen can show. A lamp's strength is not what the screen shows, so the check counts falls by a fifth of its best, a house value; `flicker` counts its own flashes by that rule, with the loop repeated, and wavers less deeply until there are three at most. Before that, a reviewer counted more in `fire` with 8 seeds of 60, in a loop of 12 frames at 24 a second.
- **What Blender's sky gives as the sun sinks** (from 8 degrees to 0 to -6, haze 1): ground 4.82, 0.42, 0.010; a card facing the sun 23.9 and 0.70 at the horizon; the lower sky away from the sun 3.5, 0.71, 0.022. All fall all the way, so one exposure can never flare. `studio.daylight` brings the card to one level at each height, and as keys that made a picture four times brighter at sunset. `dusk` opens the exposure slowly instead: the sky falls by the power 0.3 or more of what it really does, and no measured part may rise.
- Light at sunset is about 400 lux, at the end of civil twilight, 6 degrees under, 3.4 [12]. Switches for street lamps go at some 35 to 70 lux (snippet), which by interpolation is 2 to 3 degrees under the horizon. The lamps in `dusk` come on between 1 and 4.

## Sources

1. https://en.wikipedia.org/wiki/Visibility
2. https://docs.blender.org/manual/en/latest/render/materials/components/volume.html
3. https://docs.blender.org/manual/en/latest/render/eevee/limitations/limitations.html
4. https://arxiv.org/pdf/1403.2977
5. https://www.studiobinder.com/blog/what-is-motivated-lighting-in-film/
6. https://en.wikipedia.org/wiki/Color_temperature
7. https://docs.blender.org/manual/en/latest/render/cycles/light_settings.html
8. https://en.wikipedia.org/wiki/Daylight_factor
9. https://docs.blender.org/manual/en/latest/render/lights/light_linking.html
10. https://arxiv.org/pdf/2207.02019
11. https://pmc.ncbi.nlm.nih.gov/articles/PMC11872230/
12. https://en.wikipedia.org/wiki/Lux

A fresh session read this note, the scripts and the checks critically and ran them on scenes of its own; its corrections are in. It could not open the pages of the Blender manual, so sources 2, 3, 7 and 9 were read once, not twice.

Not reached: Blender's own release notes and the text of WCAG at w3.org. What is said about them comes from the manual, from measuring, or from source 11.
