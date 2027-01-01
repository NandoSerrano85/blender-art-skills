# Lessons: blender-character-modeling

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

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
