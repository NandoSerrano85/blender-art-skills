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

The picture of the gate (`picture.py`) is in commit ace8962.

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
  `bind_auto`, on carried weights and on clothes. As gated (all round the limb) it never gives a point more bones than it
  had; as built it can (below), so the four largest are kept.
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

## As built (`motion.hinge`, `final.py`)

![before and after: a knee at 60 to 145 degrees from the side and the front, an elbow at 130, a sprint frame, a deep crouch](final.jpg)

- **A knee gets nothing behind.** With .6 there (the first build, commit 28d2223) a see-through hole of 10 cm2 stood open
  behind the knee at 130 and dimples showed in the crouch. Moving the bone does not shut it (a quarter of the knee's width
  into the crook left 7 cm2); the share behind does: .6, .35, .15, 0 leave 9.8, 5.0, 1.8, 0.4 cm2, and plain skin 0.4.
- **So the bone moves out over the kneecap** to give the girth back: nothing up to 40 degrees, from there evenly to .13 of
  the knee's width at 110, along the line that halves the bend, by drivers with simple expressions, written as a share of
  the half bone's own length (Apply Scale keeps them; a Transformation constraint was tried instead and keeps its
  metres under Apply Scale). Exports bake it. An elbow keeps .6 behind and does not move.
- **A limb as short and wide as a chibi's gets it all round and does not move** (shorter than twice its half-width).
- **The 6-head figure, girth / thickness**, plain and with the bone:

| bent | 30 | 60 | 75 | 90 | 110 | 130 | 145 |
|---|---|---|---|---|---|---|---|
| knee, `bind_auto` | .98 / .98 | .93 / .88 | .89 / .81 | .85 / .72 | .79 / .60 | .72 / .45 | .68 / .32 |
| knee, `hinge` | .99 / .99 | .97 / .97 | .96 / .95 | .94 / .93 | .92 / .87 | .88 / .81 | .85 / .75 |
| elbow, `bind_auto` | .98 / .97 | .93 / .87 | .90 / .79 | .87 / .71 | .81 / .58 | .76 / .42 | .72 / .30 |
| elbow, `hinge` | 1.00 / .99 | .98 / .96 | .97 / .94 | .96 / .92 | .94 / .87 | .92 / .83 | .90 / .80 |

  Girth steps by at most .01 in 5 degrees from 30 to 145 (3, 4.5, 6 and 7.5 heads). The see-through area and the faces
  passing through another by the joint are as on plain skin: calf meets thigh as it does there.
- **The elbow's shade in the fold at 130** is the half bone's skin creasing where the two arms meet. Tried: the share
  behind at .6, .35, .15, 0 and 1 (the shade does not change), and the weights round the elbow smoothed 4, 16 and 64
  times (64 makes it smaller and does not remove it). Left as it is.
- **Not solved.** The front of the knee is fuller and blunter, not a drawn kneecap. The shoulder's forward .87 is left over.
- A half bone follows turning only: with the shin stretched it does not move with the stretch.
- On `claude/issue-181-stance-hair` the girth numbers are the same to .002.
- Cost on a 1.6 m, 6-head figure with a sword bone and four clips: 24 to 28 bones, glb +19 KB (1.4 %), fbx +141 KB (7 %).

## Left for later

- A drawn kneecap and a pointed elbow (mesh or corrective shape).
- A second bone in the hollow. The round 1 review tried one on the first build (full weight all round, 20 mm along the half
  angle): the opening at 145 degrees went from 9.0 cm2 to 0.
- The issue's retopology question (whether a retopology keeps the loops these joints need): not answered here.
