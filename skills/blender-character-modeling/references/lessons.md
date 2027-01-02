# Lessons: blender-character-modeling

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-02 Check each sheet of cloth against the sheet under it
- Saw: a skirt stood out through the coat tails in a stride while the clearance check was clean.
- Cause: the check held each sheet against the skin and the grown clothes only, never against another sheet.
- Do: list sheets innermost first in one `loose.clearance` call, and hang the outer one on the inner one's bones (`swing=`).
- Proof: tests/test_loose.py "coat tails and a cape hang on the bones of the skirt and stay behind it; without them they are reported"

## 2027-01-01 A clip test that says "clean" must also say how much it looked at
- Saw: a chibi proof was "clean" while the test looked at 2 % of the skin under its shirt, and a shirt with a 319 cm² hole was "clean" too.
- Cause: a fixed reach (3 % of the height) for cloth that stood 4 % off, and a pose test cannot miss skin that never had cloth over it.
- Do: take the reach from the garment, report the share judged, count the openings, and hold the test against rays of its own in tests/test_garment.py (`seen`).
- Proof: tests/test_garment.py "the eye and the clip test agree: sound clothes show nothing, tight clothes and a hole show"

## 2027-01-01 More room is the costly way to stop a chibi's clothes showing skin
- Saw: at 2.6 times an adult's room the clip test was clean and the shirt was a box that stood open at the sides with the arms up.
- Cause: a long sleeve over an arm that lies in the trunk, and a deep sit the body cannot make without folding the cloth between belly and thigh, were both answered with offset.
- Do: shorten the sleeve and pose the sit no deeper than the thighs allow first (garment.poses_of), then give room, and look at the clay renders, not only the clip test.
- Proof: tests/test_garment.py "chibi: no points beside the neck, and the deep sit is as deep as its thighs allow"

## 2027-01-01 Measure from a point to a garment's edge as a line, not to its points
- Saw: a cuff biting 1 mm into the skin was counted as skin showing, although the test skips what lies within a width of an edge.
- Cause: the rim of a light garment has a point every 3 to 5 cm, so skin between two of them was "far from any edge".
- Do: sample along the edges of a mesh before asking how near something is to its border.
- Proof: tests/test_garment.py "fault: a snug cuff whose very edge bites into the skin is not reported"

## 2027-01-01 Large eyes do not make a child's face
- Saw: Heads built for 1 to 8 years with large low eyes still read as small adults.
- Cause: The plain head's lower face runs in a V to a pointed chin, and `jaw=` alone does not round it. The outline says age before the eyes do.
- Do: Widen the lower face itself and round the chin from below (`face={'cheek_fullness': 1, 'chin_round': 1}`, as `age=` does), and look at the ages side by side without labels, in cel as well as clay.
- Proof: tests/test_faces.py "a young child is round in the lower face and an adult is not"

## 2027-01-01 Cut clothes by the joints: a child is not a narrow adult
- Saw: Shorts that fitted the adult came out on the infant and the toddler as a strip over the crotch.
- Cause: The where() of figure.garment took everything within .95 of the shoulder joint's x. That is 16 % narrower than an infant's hips, and 8 % narrower than an adult's, where the loss went unnoticed.
- Do: Tell arm from trunk by the distance to the segments between the arm's joints, and take heights from the joints.
- Proof: tests/test_character.py "age: a cut at the shoulder joints takes far more off the hips of an infant than of an adult"

## 2026-12-25 Check the bone list before building the rig
- Saw: IK refused to bend a leg and poses did not mirror; both faults were already in the list of bones.
- Cause: Straight limbs, a missing partner and left named on the wrong side cannot be seen in a mesh and are cheap to fix only before the rig exists.
- Do: Run figure_check.skeleton(bones) on any list you wrote or changed by hand. The lists from figure.body() pass.
- Proof: tests/test_character.py "fault: perfectly straight legs are reported before the rig is built"
