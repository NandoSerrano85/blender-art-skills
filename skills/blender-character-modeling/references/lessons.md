# Lessons: blender-character-modeling

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 Check the bone list before building the rig
- Saw: IK refused to bend a leg and poses did not mirror; both faults were already in the list of bones.
- Cause: Straight limbs, a missing partner and left named on the wrong side cannot be seen in a mesh and are cheap to fix only before the rig exists.
- Do: Run figure_check.skeleton(bones) on any list you wrote or changed by hand. The lists from figure.body() pass.
- Proof: tests/test_character.py "fault: perfectly straight legs are reported before the rig is built"
