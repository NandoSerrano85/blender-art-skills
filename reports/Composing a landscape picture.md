# A landscape picture: what is measured, what is taught, what this skill does

Research note for `blender-environments` (issue #28), phases 1 to 3. Pages were opened on 1 January 2027.

**The short answer.** Little about the *composition* of a landscape has been measured, and what has been measured is weak: no source opened here gives a best horizon height, and the best known rule (thirds) found little or no support in the one large study reported. What is solid is geometry and optics: how far the horizon is, how contrast falls with distance, how steep loose ground can lie. So the skill's rules rest on those, and its composition choices are marked as house choices to be judged by eye.

## How far to trust this

| Mark | Meaning |
|---|---|
| **[M]** | Measured by the source's own authors |
| **[P]** | Physics or geometry |
| **[T]** | Taught or repeated: a rule of thumb, an encyclopedia's table without a method, a tutorial |
| **[D]** | Worked out here from figures marked above; the sum is shown |
| **[H]** | House value: my choice of a starting point, to be judged in a render |

## 1. Composition

| What | Source | Mark |
|---|---|---|
| The rule of thirds was "only a minor, if any," part of good photographs and paintings, measured on how closely pictures follow it | Amirshahi and others 2014, as reported by [Wikipedia, Rule of thirds](https://en.wikipedia.org/wiki/Rule_of_thirds). The paper itself could not be opened | [M], second hand |
| The usual advice is not to let the horizon cut the picture in half; for landscape, sky at about one third or two thirds | the same page (the second from J. T. Smith, 1797) | [T] |
| In a contest-photograph study, a horizon in the very middle is treated as the rule being broken, and some highly rated pictures do it | [Wang, Lee and Lee 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9249203/) | [M], qualitative |
| In a survey (124 people, 29 pairs of Alpine panoramas with and without clouds), a higher share of sky went with higher preference | [Tasser, Lavdas and Schirpke 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10381034/) | [M], one region, sunny days |
| Attention (simulated by software, not eye tracking) gathers on single trees, buildings and horizon transitions: 3.3 hot spots a picture over 78 panoramas | [Schirpke, Tasser and Lavdas 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9612490/) | [M] of a model |
| Attractive open scenes (mountains, lakes, coast) were liked more than attractive closed ones, 4.13 against 3.57 on a scale of 5 (51 students, 16 photographs); unattractive ones did not differ | [Franěk 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10452013/) | [M], small |
| "Half-open is preferred" held clearly only for landscape architecture students; five non-Western groups chose the densest vegetation (140 people, rendered pictures) | [Hägerhäll and others 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5987185/) | [M] |

What follows [D]: no composition number here is strong enough to refuse a picture over. The skill therefore **requires nothing about thirds, sky share or openness**. It reports one thing, whether the horizon shows at all, and only as a fact the maker should know: many landscapes want it, and a closed one (a wood, a courtyard) does not.

## 2. Distance and the horizon

- The horizon of a smooth Earth stands 3.57 × √(eye height in metres) kilometres away: 4.7 km for an eye at 1.7 m, about 5 km with refraction [P: [Wikipedia, Horizon](https://en.wikipedia.org/wiki/Horizon)]. A ground piece a few hundred metres wide therefore ends well **short** of the horizon: its edge shows as a line with nothing behind it unless the ground rises in front of it. [D]
- The edge of a flat ground at distance *d*, seen from eye height *h*, lies atan(*h*/*d*) below eye level: 0.5° for 1.7 m and 200 m. [D] To hide it, the ground behind the subject must rise above the eye, or above the line of sight at the far edge.
- Through haze, contrast falls as exp(-b·x), and the visual range is 3.912 / b (2 % threshold) [P: [Wikipedia, Visibility](https://en.wikipedia.org/wiki/Visibility), Koschmieder]. At a range of 10 km a dark shape keeps 68 % of its contrast at 1 km and 14 % at 5 km. [D] Over the tens of metres of a garden or a glade it does nothing: a blue haze there is a look, not air.
- Distant things are paler, bluer and show less detail [P/T: [Wikipedia, Aerial perspective](https://en.wikipedia.org/wiki/Aerial_perspective)]. Less detail is the licence for coarse far ground. [D]

## 3. Ground

- The steepest slope loose material holds: soil 30 to 45°, dry sand 34°, natural gravel 25 to 30°, snow 38°. The page calls these approximations and they depend on how they are measured [T: [Wikipedia, Angle of repose](https://en.wikipedia.org/wiki/Angle_of_repose)]. So ground steeper than about 40° shows rock, not soil or turf. [D] **[H]** within the range. The skill's example starts its rock at 22° and breaks it with noise, because a gentle land rarely passes 30° and would show none: a picture choice.
- A forest grows on slopes far steeper than a scatter limit of 10°; the tutorials' "trees to 10 degrees, fading over 5" (issue #28, sources 8 and 9) is a picture choice for gentle land, not botany. [T]

## 4. What the tutorials teach (from issue #28, not re-opened here)

Block out ground, camera and a figure first and light last; one surface that rises behind the subject; a small dense patch under the lens; masks by height, slope and painted maps driving colour and displacement together; scatter by slope, height, patches and a minimum distance, turned about the vertical, sunk a little; nothing built that the camera cannot see. These are practice, not measurement [T]. The skill follows them as an order of work, and takes none of their numbers as a threshold without saying so.

## 5. House values used by the skill

| Value | Why | Mark |
|---|---|---|
| A person is 1.7 m | the height used by the Horizon page's examples and by the figure kit of this repository | [H] |
| Grid cells on the ground nearest the camera a few centimetres, far cells metres | to be judged in a render: a cell should cover only a few pixels | [H], and the pixel arithmetic is [P] |
| A scattered thing counts as floating or buried by a share of its own height | no published number | [H] |

## Critic's pass

Read once more as a critic. **Opinion or repeated advice:** thirds, sky at a third, "open is preferred", every tutorial number. **Measured but narrow:** the sky-share result (Alpine panoramas, sunny), the openness ratings (51 students), the 3.3 hot spots (a software model of attention, not people's eyes). **Solid:** horizon distance, Koschmieder, the geometry of edges and pixels. **Not found:** a measured best horizon height; a measured value for how much foreground a picture wants; anything measured about leading lines that I could read. Study summaries that a fetching tool had only condensed, not quoted, are not used (the share of centred horizons in Wang and others among them).

**Could not be opened from here** (the network refused the host): Carlson's theory of angles (two teaching pages), the Palmer lab's page on the rule of thirds, the Amirshahi paper, and the prospect and refuge review by Dosen and Ostwald (Springer). Nothing rests on them.
