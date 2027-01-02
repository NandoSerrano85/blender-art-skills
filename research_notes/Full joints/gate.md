# Full knees and elbows: the gate (issue 138)

The idea of a half-turn bone, a bone in the hollow and weights by place is Andrew DiZenzo's
[anime-pilot](https://github.com/andrewtdiz/anime-pilot) (MIT). No code of theirs is used.

Measured on `figure.body` at 6 heads, bound with `motion.bind_auto`, helpers added by hand (`measure.py`, which also
prints 7.5 heads and the light skin). Each cell is **girth / thickness** as a share of rest: the skin's own rings
within 3 cm of the joint, followed into the bend, the smallest of seven. Girth is the ring's outline; thickness is its
narrow way, which is what a side view shows.

| | knee 45 | knee 90 | knee 130 | elbow 45 | elbow 90 | elbow 130 |
|---|---|---|---|---|---|---|
| `bind_auto`, as now | .96 / .94 | .85 / .72 | .72 / .44 | .96 / .92 | .87 / .71 | .76 / .42 |
| pivot moved 12 mm | .96 / .93 | .85 / .72 | .72 / .44 | .96 / .92 | .86 / .71 | .75 / .42 |
| weights by place, no new bone | .96 / .96 | .85 / .73 | .73 / .44 | .97 / .93 | .87 / .71 | .77 / .43 |
| **half-turn bone** | **.99 / 1.00** | **.97 / .97** | **.94 / .91** | **.99 / .99** | **.97 / .95** | **.94 / .90** |
| half-turn bone, weights by place | .99 / 1.00 | .96 / .94 | .92 / .86 | .99 / .98 | .97 / .94 | .94 / .88 |
| half-turn and hollow bone | 1.00 / .98 | 1.00 / .97 | .98 / .97 | 1.00 / 1.00 | .99 / 1.00 | .97 / .97 |

![knee and elbow at 90 and 130, before and after](joints.png)

## What the numbers justify

- **One helper a joint, the half-turn bone: four bones for knees and elbows.** It does nearly all the work.
- **Not the hollow bone.** It adds up to .07 for four more bones to key into every clip. In the picture, as I pushed
  it (3 cm at the knee, 2 cm at the elbow, at 130), it leaves a notch behind the knee at 90.
- **Not `bind_by_place` for fullness.** Without a new bone, weights by place change nothing: a point half on each bone
  shrinks by the cosine of half the bend wherever the step lies. With the half-turn bone, narrow steps (2 to 9 cm tried)
  are no fuller than `bind_auto`'s wide blend, and at 130 they push skin through itself: 4 to 9 % of the faces near the
  joint (8 to 21 % on the light skin). `bind_auto`'s weights with the same bone: none.
- **The weights can come from what the mesh has.** Of what two bones share at a point, move the smaller share twice to
  the half-turn bone (`half = 2·min(upper, lower)`). A point half and half then follows it alone. This works on
  `bind_auto`, on carried weights and on clothes, and never gives a point more bones than it had.
- **The pivot shift is no cure for thinning** (it changes where the bend lands, not how much is left). The rest bend is
  there already: knee 4.8°, elbow 7.7°.
- **Shoulder and hip need no helper now.** First ring clear of the trunk, `bind_auto`: hip .96 to 1.04 (forward 45, 90,
  110, apart 45); shoulder down .95, level .99, forward **.87**, overhead .92. A half-turn bone there gives .97 or more
  everywhere; it would be two more bones, for the shoulder's forward swing mostly.

**Check for `rig_check`:** at 90°, smallest ring girth at least .93 of rest (`bind_auto` reads .85 to .87, the bone .97).

## Weak

- At 130 the full knee shows a small opening behind it where a real calf would lie against the thigh. The hollow bone
  narrows it but does not close it.
- A girth is not a look: the picture decides.
- The plane through the posed joint was measured too (`H` lines of `measure.py`). Where thigh and calf pass through
  each other it counts both and reads over 1, so the table uses the rings.
- A slanted line of bend (high in front, low behind) lowered the ring numbers; a ring measure is unfair to it, and
  it was not looked at in a picture.

## Other branches and Blender

- `claude/issue-181-stance-hair`: knee and elbow the same to .01. Its hip reads lower: forward 90 .94 (here .98),
  forward 110 .92 (.96).
- Blender 5.0.1 prints the same numbers as 5.3.1.
