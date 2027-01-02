# The far eye on a turned head: how flat should the face be across the eyes? (issue 130, the gate)

Measured on 2 January 2027 with Blender 5.3.1. The method of a head from level cuts with an exponent each is Andrew DiZenzo's anime-pilot (MIT); the code and these numbers are ours.

## What was measured

The width of the far eye that can still be seen, as a share of its width from the front (`figure_check.far_eye`). The camera is straight-on (no perspective) and goes round the head. What the nose or the side of the head hides does not count.

The new heads are `Head.from_cuts` on the rows of today's head, with today's middle line (nose, lips, chin) as the side line, and only the exponent raised: it is 2.35 at chin and crown, as today, and climbs to the number in the table at the height of the eyes. Width and profile are the same as today's. They have no eye sockets; today's head has.

| Head | 20 degrees | 30 degrees | 40 degrees | near eye seen from the side (90) |
|---|---|---|---|---|
| today | 0.81 | 0.67 | 0.52 | 0.42 |
| from cuts, exponent 2 everywhere | 0.76 | 0.61 | 0.44 | 0.53 |
| from cuts, 2.35 (today's outline) | 0.81 | 0.67 | 0.52 | |
| from cuts, 3 | 0.85 | 0.75 | 0.61 | 0.27 |
| from cuts, 4 | 0.90 | 0.81 | 0.70 | 0.14 |
| from cuts, 5 | 0.91 | 0.84 | 0.73 | |
| from cuts, 6 | 0.92 | 0.85 | 0.75 | 0.08 |

A flat plane would give the cosine of the turn: 0.94, 0.87, 0.77.

![front, 20, 30, 40 and 90 degrees: today's head, exponent 4 and exponent 6](far_eye.jpg)

## What it says

- The method works. At 30 degrees today's far eye has lost a third of its width; at exponent 4 it has lost a fifth.
- Above 4 little more is gained (0.70 to 0.75 at 40 degrees).
- **It has a price.** A flat face turns the drawn eyes with it, so from the side the near eye becomes a sliver: 42 % of its front width today, 14 % at exponent 4, 8 % at 6. With a free camera that is seen. Issue 132 (the face right from front and side) is the cure for it; until then a lower exponent keeps more of the eye.

## A face laid out as a drawing lays it out

The table above keeps the kit's own eye places. The drawn test face of `tests/test_cuts.py` has a narrower face (0.60 of the head height at the eyes, not 0.75) and its eyes further toward the sides, as the anime proportions ask. The far eye starts nearer the turn there, so the same exponent keeps less of it:

| Exponent at the eyes | 2 | 4 | 5 | 6 |
|---|---|---|---|---|
| far eye at 30 degrees | 0.40 | 0.70 | 0.77 | 0.81 |

## Proposed, and waiting for the owner

- Exponent **4 to 5** at the eyes for an anime face from cuts.
- The check (`figure_check.face(head, parts, table='anime')`) asks for a far eye of at least **0.70 at 30 degrees**. Today's head keeps 0.67 and a round drawn face 0.40; both are reported.

No default is set by these yet: `from_cuts` takes the exponent from the rows, and the kit's own `Head()` is unchanged.
