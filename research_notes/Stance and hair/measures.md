# Stance and hair: what was measured (issue 181)

Models: Sendagaya Shino and Sakurada Fumiriya by the VRoid project, CC0 (https://opengameart.org/content/vroid-studio-cc0-models).
Downloaded to a folder outside the repository, measured, not committed, no vertex copied. They face +Y.

## Stance

Middle of the outline seen from the side (skin and clothes without hair, |x| under 7.5 % of the height), percent of the height,
forward is plus. The kit at 7.5 heads.

| height | kit before | kit after | Shino | Fumiriya |
|---|---|---|---|---|
| chest, 70 % | +0.3 | +1.8 | +2.6 | +1.6 |
| mid thigh, 40 % | +1.4 | 0.0 | 0.0 | -0.2 |
| knee, 31 % | +0.8 | -1.0 | -0.8 | -1.2 |
| calf, 19 % | -0.9 | -2.3 | -2.7 | -2.2 |

Sources for the adult: the line of gravity passes in front of the ankle by 47 to 58 mm and within a few mm of the hip joint
(Frontiers in Physiology 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6593307), and in front of or through the shoulder joint
(https://humananatomy.host.dartmouth.edu/BHA/public_html/part_3/chapter_18.html; the sources differ on the shoulder). The kit now
has the ankle joint 2.2 % of the height behind the hip joint and the shoulder joint 0.8 % before it. These agree with the models;
nothing here had to be decided between them. No published number was found for where the *outline* lies, so the floor and ceiling of
`figure_check.CHEST_BEFORE_THIGH` (.008 to .040) are this repository's own, set round the models and the kit.

## Hair

Half width from the front, head heights. Measured on all hair objects of the kit on the default head, `length=.12`.

| above the chin | kit before | kit after | Shino | Fumiriya |
|---|---|---|---|---|
| .6 | .488 | .497 | .488 | .541 |
| .7 | .483 | .461 | .455 | .509 |
| .8 | .454 | .431 | .418 | .479 |
| .9 | .386 | .383 | .363 | .443 |
| 1.0 | .221 | .280 | .299 | .368 |
| 1.04 | .072 | .231 | .249 | .329 |
| rise over the crown | .046 | .087 | .084 | .167 |

The head here is `f.Head(1.0)`, the drawn standard head. The issue's table gave the old kit .89 for the width at .9 over that at .7; the
same code measures .80 on this head and .86 to .89 on a head from cuts. So a flat lid shows in the rise more than in that ratio, and
`figure_check.hair_outline` holds three things: the ratio at most .90, the outline turning at most 33 degrees at once, and a rise of at
least .062 across the middle half of the head (the median of ten slices, not the single highest point). After review the kit measures
.065 to .077 smooth, about .087 by default and .134 ruffled; the old boxes measure .025 to .055.

The pictures after review are `turns.jpg` (twelve views and the side shape at 4, 5.5 and 7.5 heads, child and elder) and `hair_settings.jpg`
(length, fringe and wild). `gate.jpg`, `hair.jpg`, `figure.jpg`, `walk.jpg` and `run.jpg` show the state before review.
