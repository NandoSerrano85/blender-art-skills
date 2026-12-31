# Portrait patterns, the distance of the camera from a face, daylight from a sky model, level cameras

The note behind issue 29 and the functions `portrait`, `daylight`, `sunset`, `sky_override`, `blocker`, `camera(lens='face', eye_height=)` and `foreground` in
`skills/blender-lighting-render/scripts/studio.py`, and `pattern` and `portrait` in `shot_check.py`. Every page under "Sources" was opened and read; what could not be opened is
listed at the end and nothing here rests on it. "Tutorial" means a number from the videos listed in issue 29, which were read for the issue and not again for this note: it was a starting point and is kept only where it was tried in Blender. "Measured" means here, on Blender 5.3.1 unless another version is named.

![The six patterns on the measuring head: loop, butterfly, clamshell, rembrandt, split, back](six_patterns.png)

_The six patterns as `studio.portrait` sets them, side=-1, on the head in `tests/portrait_head.py`. From the left: loop, butterfly, clamshell, rembrandt, split, back._

## 1. The patterns

### What photographers say

What names a pattern is **the shadow of the nose**, not a number of degrees. The angles are where to begin.

| Pattern | What must be seen | Key, round the face | Key, height | Source |
|---|---|---|---|---|
| Loop | A small shadow of the nose on the cheek that does **not** touch the shadow of the cheek | 30 to 45 degrees [1]; 25 to 50 from the butterfly position [2] | slightly above eye level [1]; just above eye level, tilted 45 degrees [4] | 1, 2, 4 |
| Butterfly | A shadow straight under the nose | in front, behind the camera [1] | above the face | 1, 2 |
| Clamshell | Butterfly, opened by a second light from below | in front | key 45 degrees down, fill 45 degrees up [3] | 3 |
| Rembrandt | The shadow of the nose **meets** the shadow of the cheek and leaves a triangle of light on the far cheek | further round than loop: past 45 [2]; often around 45 [3] | higher and steeper than loop [4]; above the head [1] | 1 to 4 |
| Split | One half lit, the other in shadow | 90 degrees [1, 2], or slightly behind the head [1] | not given | 1, 2 |
| Back | Only the rim | behind | not given | none of the pages gives numbers; ours are house values |

- **The ranges overlap.** At 45 degrees one page has loop and another Rembrandt. So angles cannot be the test; the shadows must be.
- The light is placed relative to **the nose**, not the camera [5]. A subject who turns toward the light gets a larger triangle, away from it a smaller one [2].
- A small nose or a flat bridge makes Rembrandt light hard to get [1].
- Fill: about half the power of the key for Rembrandt [6]; two stops under the key (a quarter) for the clamshell fill [3]. A ratio of 8:1 is contrasty, 4:1 and 3:1 balanced [5]. A strong fill makes Rembrandt look nearly like loop [2].
- Wikipedia says the triangle should be no wider than the eye and no longer than the nose, and marks that as needing a citation [6]. It is not used as a rule here (see "Tried and dropped").

### Measured on a head

`shot_check.pattern` follows straight lines from the skin to seven points on each lamp and reads the pattern from the shadows alone. Key at 8 radii, twice as wide as 0.6 head heights, a step of 4 degrees:

| Height of the key | Butterfly | Loop | Rembrandt | Split |
|---|---|---|---|---|
| 15 degrees | 0 to 12 | 16 to 44 | 48 to 56 | from 60 |
| 30 | 0 to 12 | 16 to 40 | 44 to 60 | from 64 |
| 45 | 0 to 12 | 16 to 32 | 36 to 60 | from 64 |
| 60 | 0 to 12 | 16 to 40 | 44 to 60 | 64 to 80, then no named pattern |

The line between butterfly and loop (15 degrees) is a choice of this repo, since one shadow slides into the other; the other lines are where the shadows meet or the far cheek goes dark. The defaults stand inside the ranges: loop 35 round and 30 up, butterfly 0 and 45, clamshell 0 and 45, Rembrandt 50 and 45, split 90 and 5, back 150 and 35.

**These ranges belong to one head.** It is a dummy with adult proportions (the nose stands out 18 % of the width of the face). With less nose:

| Nose stands out, in face widths | loop | butterfly | rembrandt | split |
|---|---|---|---|---|
| 18 % | yes | yes | yes | yes |
| 11.5 % | yes | yes | yes | yes |
| 8.3 % | yes | yes | **no**, it reads as loop | yes |
| 6.6 % | yes | yes | **no**, it reads as loop | yes |

An illustrated head from this repo's character kit stands out 6.7 %: an anime face cannot have a Rembrandt triangle. The check says so rather than sending the user round in circles.

**Fill** (Rembrandt, light on the lit side against light in the shadows, the weak world included): fill 0.12 gives 6.0 to 1, 0.25 gives 3.6, 0.3 gives 3.1, 0.5 gives 2.2, 0.7 gives 1.8. From there on the triangle is still in the geometry and no longer in the picture, so the check calls anything under 2 to 1 washed out (house line). The half-power fill of [6] sits just above it.

**Softness.** The pattern survives a key up to 12 face-halves wide in the check, but the triangle grows (19 % of a face width high at the default, 32 % at six times the size) and its edge melts. The docstring says over 2.

## 2. How far the camera stands from a face

- The shape of a face in a picture depends on the **distance**, not on the lens; a longer lens only makes the photographer step back [7].
- At 12 inches a nose comes out 30 % (men) and 29 % (women) wider against the breadth of the face than with no perspective at all. At 5 feet (1.5 m), which the authors call a standard portrait distance, there is essentially no difference [8]. This is a model calculated from average measurements, not photographs of people.

So `lens='face'` works backward: it wants the camera 6.5 head heights away (1.5 m for a head of 23 cm) and takes the lens that fills the frame from there, between 50 and 135 mm. For a head alone that is 135 mm, for a whole figure 50. The check compares nose and ears at the camera's distance and at 6.5 heads and reports more than 10 % (house line).

The portrait course behind the issue chooses lens and test light **before** sculpting. The numbers above are the reason: a face corrected through a near, wide camera is corrected for a nose that is not that large.

## 3. Daylight

### What the manual and the tutorials say

- Multiple Scattering is the most accurate of the four sky kinds on Blender 5; the sun disc is for Cycles only; the sky is very bright by default and its strength or the exposure is meant to be lowered; altitude, air, aerosol and ozone are its settings, 1 being a city, and ozone makes the sky bluer [9].
- "Golden hour" has no one definition: the sun from 0 to 6 degrees, 0 to 10, or -4 to 6 [10].
- Height of the sun from hour, latitude and day: the standard formula [11], with the usual cosine approximation for the declination.
- Tutorial: lower the strength first; altitude 2,000 m for mountain air; more ozone; 26 to 28 degrees for late afternoon; then turn the sun until the shadows are interesting.

### Measured

Light that a white card facing the sun sends back (red, green, blue), Multiple Scattering, strength 1, the same on 5.0.1 and 5.3.1:

| Sun at | From the sun | From the sky |
|---|---|---|
| 3 degrees | 0.81, 0.32, 0.03 | 0.83, 1.09, 1.53 |
| 30 | 23.8, 19.5, 13.9 | 2.2, 3.7, 6.5 |
| 60 | 44.5, 38.3, 30.2 | not noted |

So one strength cannot suit all hours: the light changes about thirtyfold between 3 and 60 degrees. `daylight` therefore renders 8 by 8 pixels of that card twice (sky alone, sky with its disc), and sets the strength so that the card always gets the same light. The difference between the two is the sun, and a sun lamp of that strength and colour takes the place of the disc: Eevee has no disc, and `shot_check` can follow a lamp and not a disc. A ball under the lamp is within 5 % of a ball under the disc (test "daylight").

Blue against red in the light of the sky, sun at 30 degrees:

| Setting | Blue / red |
|---|---|
| altitude 0, 2,000, 5,000 m | 2.88, 4.09, 4.71 |
| ozone 0, 3, 7.9 | 2.72, 3.55, 5.62 |
| haze (aerosol) 0, 4, 7 | 3.88, 1.96, 1.59 |

The tutorial's 2,000 m does make shadows bluer, **on what faces the sky**. On the shaded side of an upright thing it does not: there the light comes from near the horizon (1.37 at sea level, 1.30 at 2,000 m). Ozone colours both.

**Sunset.** At the exposure of the day the sky round a low sun burns out to white under AgX and the disc cannot be seen in it. Two stops down it stands out. The real disc, half a degree, is a dot at normal lenses; 2.5 degrees reads as a sun (house value, by eye).

**Two skies.** The camera ray switch works as the tutorial says. The light on a ball does not change when the camera sees another sky (difference under 2 %, test "sky_override"); reflections keep the sky that lights.

**Blockers.** A noise crushed to black and clear gives dappled light. The share in shade does not follow the threshold in a straight line, so the curve was measured on renders with three seeds each, equal on 5.0.1 and 5.3.1; the test holds it within 13 points. Light linking keeps the blocker off the other lamps, in Cycles and in Eevee. The world cannot be linked, so the sky is shaded a little as well.

**Transparent bounces.** The manual: they limit how many see-through surfaces a ray passes [12]. Twenty clear cards in a row render exactly black at 16 and clear at 24. `settings` sets 64 when there are alpha cards.

**Animation.** A noise limit is said to flicker because every pixel stops at another point. Over five frames of a still scene the mean change was 0.00117 with the limit and 0.00104 without: about a tenth less. True, and far weaker than it is told. It is behind `animation=True` and is not made a finding.

## 4. Upright walls

- Vertical lines stay parallel in the picture only when the camera is level: pitch zero. A tilt gives a third vanishing point, to be used sparingly and never by accident [13]. Correcting it afterwards costs part of the width of the picture [14]. A lens that shifts frames the building without tilting.
- Tutorial only: eye height 1.4 to 1.9 m, 22 to 35 mm. The opened pages give neither. They are offered in the documentation as a place to begin.
- The check reports a lean of more than 1.5 degrees between two upright edges, for things over 2.5 m that are mostly made of upright edges, and only while the camera is tilted under 25 degrees: beyond that, looking up or down is taken for a decision. It is a note, not a fault. All three lines are house values.

## 5. Tried and dropped

- **"The triangle is too large" as a finding** [6]. No light on the measuring head that still read as Rembrandt made it larger than nose and eye by a clear margin, so the finding could not be tested, and its source is itself unsourced.
- **Judging the pattern from the angle of the lamp.** The published ranges overlap and the result depends on the nose.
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
- The ranges in degrees come from **one** dummy head and three kinds of nose. No scan of a real face was used.
- "Washed out", "too near", "leans" and the size of the evening sun are lines drawn by eye in this repo, not taken from a study.
