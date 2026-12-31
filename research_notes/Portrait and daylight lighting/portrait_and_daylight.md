# Portrait patterns, the distance of the camera from a face, daylight from a sky model, level cameras

The note behind issue 29 and the functions `portrait`, `daylight`, `sunset`, `sky_override`, `blocker`, `camera(lens='face', eye_height=)` and `foreground` in
`skills/blender-lighting-render/scripts/studio.py`, and `pattern` and `portrait` in `shot_check.py`. Every page under "Sources" was opened and read; what could not be opened is
listed at the end and nothing here rests on it. "Tutorial" means a number from the videos listed in issue 29, which were read for the issue and not again for this note: it was a starting point and is kept only where it was tried in Blender. "Measured" means here, on Blender 5.3.1 unless another version is named.

![The six patterns on the measuring head: loop, butterfly, clamshell, rembrandt, split, back](six_patterns.png)

_The six patterns as `studio.portrait` sets them, side=-1, on the head in `tests/portrait_head.py`. From the left: loop, butterfly, clamshell, rembrandt, split, back._

## 1. The patterns

### What photographers say

What names a pattern is **the shadow of the nose**, not a number of degrees. The angles are where to begin. Pages count them from the camera or from the face; the two agree only when the face looks into the camera.

| Pattern | What must be seen | Key, round the face | Key, height | Source |
|---|---|---|---|---|
| Loop | A small shadow of the nose on the cheek that does **not** touch the shadow of the cheek | 30 to 45 degrees from the camera [1]; 25 to 50 from the butterfly position [2] | slightly above eye level [1]; just above eye level, tilted 45 degrees [4] | 1, 2, 4 |
| Butterfly | A shadow straight under the nose | in front, behind the camera [1] | slightly above eye or head level [1], pointing down just slightly [4] | 1, 2 |
| Clamshell | Butterfly, opened by a second light from below | in front | key 45 degrees down, fill 45 degrees up [3] | 3 |
| Rembrandt | The shadow of the nose **meets** the shadow of the cheek and leaves a triangle of light on the far cheek | further round than loop: past 45 [2]; often around 45 [3] | higher and steeper than loop [4]; above the head [1] | 1 to 4 |
| Split | One half lit, the other in shadow | 90 degrees [1, 2], or slightly behind the head [1] | not given | 1, 2 |
| Back | Only the rim | behind | not given | none of the pages gives numbers; ours are house values |

Our defaults stand higher than these pages say for loop (25) and butterfly (45). They were chosen on the measuring head, where a key just above the eyes throws a very short shadow. Loop also stands nearer the nose than the pages say (25 and not 30 to 45): from 28 on, with the key 30 up, the two shadows meet on this head. The first version had 35 and 30, which the check called loop and a render showed to be closed: it counted skin as lit from 12 % of full light, and the eye loses it at about 30.

- **The ranges overlap.** At 45 degrees one page has loop and another Rembrandt. So for loop, Rembrandt and split angles cannot be the test; the shadows must be.
- The light is placed relative to **the nose**, not the camera [5]. A subject who turns toward the light gets a larger triangle, away from it a smaller one [2].
- A small nose or a flat bridge makes Rembrandt light hard to get [1].
- Fill: about half the power of the key for Rembrandt [6]; two stops under the key (a quarter) for the clamshell fill [3]. A ratio of key to fill of 8:1 is contrasty (the page ties it to male models, and 4:1 to female ones, which is not followed here), 4:1 and 3:1 or less balanced [5]. A strong fill makes Rembrandt look nearly like loop [2].
- Wikipedia says the triangle should be no wider than the eye and no longer than the nose, gives no source for it, and the article as a whole is flagged as short of citations [6]. It is not used as a rule here (see "Tried and dropped").

### Measured on a head

`shot_check.pattern` follows straight lines from the skin to seven points on each lamp. **Loop, Rembrandt and split** it reads from the shadows alone. The rest rests partly on where the lamps stand: butterfly and clamshell need a key within 15 degrees of the nose and a shadow under it, clamshell also a lamp from below with over 15 % of the key; back needs the strongest lamp over 100 degrees round and twice as strong as anything in front; a key from in front under 10 degrees high, or one that leaves no shadow under the nose, is called flat. Key at 8 radii, twice as wide as 0.6 head heights, a step of 4 degrees:

| Height of the key | Butterfly | Loop | Rembrandt | Split |
|---|---|---|---|---|
| 15 degrees | 0 to 12 | 16 to 32 | 36 to 48 | 52 to 96, then no named pattern |
| 30 | 0 to 12 | 16 to 24 | 28 to 52 | 56 to 92, then no named pattern |
| 45 | 0 to 12 | 16 | 20 to 52 | 56 to 80, then no named pattern, from 100 back |
| 60 | 8 to 12 | 16 and 48 | 20 to 44 | none: from 52 no named pattern |

The line between butterfly and loop (15 degrees) is a choice of this repo, since one shadow slides into the other; the other lines are where the shadows meet or the far cheek goes dark. The defaults stand inside the ranges: loop 25 round and 25 up, butterfly 0 and 45, clamshell 0 and 45, Rembrandt 45 and 45, split 90 and 5, back 150 and 35.

**These ranges belong to one head.** It is a dummy with adult proportions (the nose stands out 18 % of the width of the face). The same head with less nose, at the default angles only:

| Nose stands out, in face widths | loop | butterfly | rembrandt | split |
|---|---|---|---|---|
| 18 % | yes | yes | yes | yes |
| 11.5 % | yes | yes | yes | yes |
| 8.3 % | yes | yes | yes | yes |
| 6.6 % | yes | yes | yes | yes |
| 5.1 % | yes | yes | **no**, it reads as loop (50 round gives it) | yes |
| 1.9 % | yes | yes | **no**, it reads as loop | yes |

On the illustrated head of this repo's character kit (6.7 %) none of 78 positions from 10 to 70 round and 15 to 55 up gave a triangle that can be seen; the best was a graze of 0.10 by 0.08 face widths at 40 round and 55 up, which in the render is no triangle, and the check wants more than 0.12 by 0.08. So the relief of the nose is not the only thing that decides. The check advises to move the key a few degrees, and another pattern if that does not do it.

**What is judged.** The skin only: the object with the most volume, hair, hats and eyes told by their names. They still throw their shadows. Judged with its hair the kit's head passed for Rembrandt, on light between two locks. A key with its shadow switched off still shades the far side of the nose, and the triangle can be there (at 45 up, 50 round), but nothing falls on the cheek or the lip: that is reported by itself.

**Fill.** The check does not measure key to fill, the ratio of [5], but the light on the lit side against the light in the shadows, both lamps and the weak world included. For Rembrandt: fill 0.12 gives 6.2 to 1, 0.25 gives 3.7, 0.3 gives 3.3, 0.5 gives 2.3, 0.7 gives 1.9. There is no step where the triangle vanishes: it fades, and at 0.7 it is faint but visible. The line at 2 to 1 is ours, by taste, for light that is meant to show a pattern; photographers choose flatter light on purpose. The half-power fill of [6] sits just above it. Our own Rembrandt default, 0.12, is three stops under the key and so a quarter of what [6] gives: darker, so that the pattern is plain.

**Dark skin.** A tone of 0.04 comes out at about 0.025 on the lit side under a key of strength 1, and the triangle can hardly be seen. A rim lights the edge of the head and leaves the pattern as it was. At four times the light the triangle is plain and the skin still looks dark; at seven times it looks like a mid tone. The check asks for more light under 0.07 (house, by eye).

**Lamps.** The light of all four kinds agrees with a render within 3 %, with Normalize off and with a narrowed spread too. Eevee takes no notice of the spread. A node tree on a lamp is not read.

**Glass** (Transmission 1) before the key lets about half of the light through in Cycles and none in Eevee, on 5.0.1 and 5.3.1; alpha lets light pass in both. The check reads it for the engine that is set.

**Softness.** The default key is 1.8 face widths across. At six times that size the check still reads Rembrandt and the triangle measures 21 by 19 % of a face width instead of 19 by 13, while its edge has melted. The check does not see the melting; that is for the eye. The docstring warns over `soft=2`.

## 2. How far the camera stands from a face

- The shape of a face in a picture depends on the **distance**, not on the lens; a longer lens only makes the photographer step back [7].
- At 12 inches a nose comes out 30 % (men) and 29 % (women) wider against the breadth of the face than with no perspective at all. At 5 feet (1.5 m), which the authors call a standard portrait distance, there is essentially no difference [8] (their own formula still gives about 6 %, by our reckoning). This is a model calculated from average measurements, not photographs of people.

So `lens='face'` works backward: it wants the camera 6.5 head heights away (1.5 m for a head of 23 cm) and takes the lens that fills the frame from there, between 50 and 200 mm. A head alone takes about 130 mm in a wide frame and 170 in an upright one, a whole figure 50, from further away. (The first version stopped at 135 mm, as portrait lenses often do, and stood at 5 heads in upright frames.) The check compares nose and ears at the camera's distance and at 6.5 heads and reports more than 10 % (house line).

The portrait course behind the issue chooses lens and test light **before** sculpting. The numbers above are the reason: a face corrected through a near, wide camera is corrected for a nose that is not that large.

## 3. Daylight

### What the manual and the tutorials say

- Multiple Scattering is the most accurate of the four sky kinds on Blender 5; the sun disc is for Cycles only; the sky is very bright by default and the exposure is meant to be lowered; altitude is metres above the sea, and air, aerosol and ozone are densities, 1 being a city; ozone makes the sky bluer [9].
- "Golden hour" has no one definition: the sun from 0 to 6 degrees, 0 to 10, -4 to 6 or -6 to 6 [10].
- Height of the sun from hour, latitude and day: the standard formula [11], with the usual cosine approximation for the declination.
- Tutorial: lower the strength first; altitude 2,000 m for mountain air; more ozone; 26 to 28 degrees for late afternoon; then turn the sun until the shadows are interesting.

### Measured

Light that a white card facing the sun sends back (red, green, blue), Multiple Scattering, strength 1, the same on 5.0.1 and 5.3.1:

| Sun at | From the sun | From the sky |
|---|---|---|
| 3 degrees | 0.81, 0.32, 0.03 | 0.83, 1.09, 1.53 |
| 30 | 23.8, 19.5, 13.9 | 2.2, 3.7, 6.5 |
| 60 | 44.5, 38.3, 30.2 | 2.70, 4.69, 8.32 |

So one strength cannot suit all hours: the light changes about thirtyfold between 3 and 60 degrees. `daylight` therefore renders 8 by 8 pixels of that card twice (sky alone, sky with its disc), and sets the strength so that the card always gets the same light. The difference between the two is the sun, and a sun lamp of that strength and colour takes the place of the disc: Eevee has no disc, and `shot_check` can follow a lamp and not a disc. A ball under the lamp is within 5 % of a ball under the disc (test "daylight").

Blue against red in the light of the sky, sun at 30 degrees:

| Setting | Blue / red |
|---|---|
| altitude 0, 2,000, 5,000 m | 2.88, 4.09, 4.71 |
| ozone 0, 3, 7.9 | 2.72, 3.55, 5.62 |
| haze (aerosol) 0, 4, 7 | 3.88, 1.96, 1.59 |

The tutorial's 2,000 m does make shadows bluer, **on what faces the sky**. On the shaded side of an upright thing it does not: there the light comes from near the horizon (1.37 at sea level, 1.30 at 2,000 m; only at 5,000 m does it rise, to 1.6). Ozone colours both.

The card has no ground under it, and below the horizon the model is black. For the picture `daylight` fills that half with the colour of the horizon, for the camera and for reflections only: as light it made things without a ground up to 2.5 times too bright at a low sun. Without a ground the card now gets 1.50 to 1.52 from 0 to 60 degrees, with one 1.53 to 1.68 (Cycles); Eevee gives 1.34 at 0 degrees and 1.44 to 1.50 above.

**What one level means.** The light is as strong at six in the evening as at noon, as a camera on automatic would make it. For the darkness of evening lower `expose`. Below the horizon the strength stays that of sunset and the sky itself falls: against a card in the light of sunset about a fifth at -2 degrees and a twentieth at -4. Under -6 `daylight` refuses; the first version multiplied a midnight sky until it was as bright as noon.

**Eevee.** Sunlit sides agree with Cycles within 2 %. The shaded side of a ball that lies on open ground, Eevee against Cycles, red: 0.72 with the sun at 60 degrees, 0.97 at 30, 1.62 at 10, 1.73 at 3, and 2.46 in `sunset`; blue stays within 0.86 to 1.24. In Eevee the ground neither hides the lower half of the sky nor throws sunlight back, and the two errors cancel near 30. Without the ground the engines are closer (0.78 to 0.86).

**A weak fill in Eevee.** Blender's light threshold, 0.01, drops it: the fill of 0.12 alone gave 0.0246 in Cycles and 0.0001 in Eevee. From 0.0001 down to 0.000001 Eevee gives 0.0241. At exactly 0 a lamp shone through the card before it on 5.3.1, and gave no picture to measure on 5.0.1, so `settings` uses 0.00001. The hour is solar time and sets only the height of the sun; where it stands round the subject is `azimuth`.

**Sunset.** At the exposure of the day the sky round a low sun burns out to white under AgX and the disc cannot be seen in it. Two stops down it stands out. The real disc, half a degree, is a dot at normal lenses; 2.5 degrees reads as a sun (house value, by eye).

**Two skies.** The camera ray switch works as the tutorial says. The light on a ball does not change when the camera sees another sky (difference under 2 %, test "sky_override"); reflections keep the sky that lights.

**Blockers.** A noise crushed to black and clear gives dappled light. The share in shade does not follow the threshold in a straight line, so the curve was measured on renders with three seeds each, equal on 5.0.1 and 5.3.1; the test holds it within 13 points. Light linking keeps the blocker off the other lamps, in Cycles and in Eevee. The world cannot be linked, so the sky is shaded a little as well.

**Transparent bounces.** The manual: they limit how many see-through surfaces a ray passes [12]. Light has to come in through the cards and out again, and both passes count. Cards in collection instances and geometry nodes count too. Behind twenty clear cards: exactly black at 16 and 20, a sixteenth of the light at 24, all but a little at 40, no more at 64. So it takes twice the number of layers. `settings` sets 64 when there are alpha cards, which by that rule serves 32 layers; the check counts the layers and asks for twice as many.

**Animation.** A noise limit is said to flicker because every pixel stops at another point. Over five frames of a still scene the mean change was 0.00117 with the limit and 0.00104 without: about a tenth less, in one small denoised test. A rerun at 16 bits gave the same tenth and also showed that the fixed run took 30 % longer, so more samples explain it as well as the usual reason does. It is offered as `animation=True` and is not made a finding.

## 4. Upright walls

- Vertical lines stay parallel in the picture only when the camera is level: pitch zero. A tilt gives a third vanishing point, to be used sparingly and never by accident [13]. Correcting it afterwards costs part of the width of the picture [14], though the author finds one corrected picture the better crop. A lens that shifts frames the building without tilting.
- Tutorial only: eye height 1.4 to 1.9 m, 22 to 35 mm. The opened pages give neither. They are offered in the documentation as a place to begin.
- The check works out how far apart upright lines lean in the picture at up to 200 points of the subject and notes more than 1.5 degrees. It takes something for a building when it is over 2.5 m high and has straight upright edges that make up 12 % of the length of all its edges or three times its height (a plain box has 26 %; boards bring the share down and not the length). Edges shorter than a twentieth of the height are not counted, so a wall that is finely divided all over is missed. Past a tilt of 25 degrees, looking up or down is taken for a decision. It is a note, not a fault. All of these are house values.

## 5. Tried and dropped

- **"The triangle is too large" as a finding** [6]. The rule has no source behind it. The largest triangle seen on the measuring head is 0.25 by 0.32 face widths (key at 28 round, 33 up), a longer patch on its way to loop, still closed all round: a softer Rembrandt and not a fault.
- **Telling loop, Rembrandt and split by the angle of the lamp.** The published ranges overlap and the result depends on the nose.
- **The sky's own sun disc.** Cycles only, invisible to the checks.
- **Cross light** (named in the course's outline): no opened page defines it as a portrait pattern.
- **Sun lined up with a photographed sky** (an HDRI): not built. `hdri(rotate=)` and `sun(azimuth, ...)` are there; finding the sun in the picture is left for another issue.

## Sources

Opened and read on 31 December 2026:

1. [6 portrait lighting patterns every photographer should know](https://digital-photography-school.com/6-portrait-lighting-patterns-every-photographer-should-know/), Digital Photography School
2. [Common key light patterns](https://www.slrlounge.com/common-key-light-patterns/), SLR Lounge
3. [Clamshell lighting: a two-light setup](https://digital-photography-school.com/clamshell-lighting-two-light-setup/), Digital Photography School
4. [Portrait lighting setup guide](https://www.studiobinder.com/blog/portrait-lighting-setup-guide/), StudioBinder
5. [Portrait lighting patterns and tips](https://expertphotography.com/must-know-portrait-lighting-patterns-and-tips), ExpertPhotography
6. [Rembrandt lighting](https://en.wikipedia.org/wiki/Rembrandt_lighting), Wikipedia
7. [Perspective distortion](https://en.wikipedia.org/wiki/Perspective_distortion), Wikipedia
8. [Nasal distortion in short-distance photographs](https://pmc.ncbi.nlm.nih.gov/articles/PMC5876805/), research letter, JAMA Facial Plastic Surgery
9. [Sky Texture](https://docs.blender.org/manual/en/latest/render/shader_nodes/textures/sky.html), Blender manual
10. [Golden hour (photography)](https://en.wikipedia.org/wiki/Golden_hour_(photography)), Wikipedia
11. [Solar zenith angle](https://en.wikipedia.org/wiki/Solar_zenith_angle), Wikipedia
12. [Light paths](https://docs.blender.org/manual/en/latest/render/cycles/render_settings/light_paths.html), Blender manual
13. [Architectural photography, part 1: perspective](https://photoephemeris.com/en/articles/architectural-photography-part-1-perspective/), Photo Ephemeris
14. [Architectural photography, part 3: fixing converging verticals](https://photoephemeris.com/en/articles/architectural-photography-part-3-fixing-converging-verticals/), Photo Ephemeris

**Not opened, and not relied on:** Wikipedia on the cucoloris (the site refused, too many requests), the manual's page on light linking (moved), and the pages of ppa.com, videomaker.com, livescience.com, fstoppers.com and amateurphotographer.com, which this machine's network does not allow. The article
[Butterfly (lighting)](https://en.wikipedia.org/wiki/Butterfly_(lighting)) was opened and is about cloths over a film set, not about the pattern.

## How far to trust this

- The sources for the patterns are teaching pages by photographers. They agree on what the shadow must do and differ on degrees.
- The ranges in degrees come from **one** dummy head with **one** nose; three flatter noses were tried at the default angles and round the Rembrandt window. No scan of a real face was used.
- A fill as strong as the key or stronger is taken for the key, and the light is then called by the pattern that lamp makes, usually flat.
- "Washed out", "too near", "leans" and the size of the evening sun are lines drawn by eye in this repo, not taken from a study.
