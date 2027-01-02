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
| .6 | .488 | .506 | .488 | .541 |
| .7 | .483 | .474 | .455 | .509 |
| .8 | .454 | .433 | .418 | .479 |
| .9 | .386 | .380 | .363 | .443 |
| 1.0 | .221 | .276 | .299 | .368 |
| 1.04 | .072 | .218 | .249 | .329 |
| rise over the crown | .046 | .087 | .084 | .167 |

The issue's table gave the kit .89 for the width at .9 over that at .7, measured on another head of hair; this measure gives .80 for
the same code (0.79 for the kit now). So the flat lid shows in the rise more than in that ratio, and `figure_check.hair_outline` holds both: at most .90,
and a rise of at least .065.

The pictures are `gate.jpg` (stance and the first dome) and `hair.jpg` (the hair as it is now).
