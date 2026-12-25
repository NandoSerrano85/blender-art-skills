# Lessons: blender-character-modeling

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 The base body has no loops at its joints
- Saw: Every joint bends acceptably once bound, but close-ups show small creases in the skin, and a game needs fewer, placed edges.
- Cause: figure.body() melts soft volumes into one skin with a voxel remesh: closed and even, but with no edge loops where the body bends.
- Do: Use it for stills, soft bends and anything seen from a distance. For close-up deformation or a game, retopologise over it (references/topology.md) before binding.
- Proof: metric "body 6 heads: creased edges in the fused skin"
- Close when: body() gives loops round each joint, or a retopology helper exists.

## 2026-12-25 Small builds need a wider gap under clothes
- Saw: A shirt grown on a chibi build dipped under the skin in patches.
- Cause: The skin of a short, thick build is made of larger steps, and smoothing the garment pulls it inward by about one step.
- Do: For builds under four heads use a gap of about 0.03 at 1.6 m, above all for shorts and whole tops (0.012 is enough from six heads up), then run figure_check.through(garment, body).
- Proof: tests/test_character.py "a garment grown from the body stays outside the skin and follows the rig"
- Close when: garment() chooses its gap from the size of the steps in the skin.

## 2026-12-25 Check the bone list before building the rig
- Saw: IK refused to bend a leg and poses did not mirror; both faults were already in the list of bones.
- Cause: Straight limbs, a missing partner and left named on the wrong side cannot be seen in a mesh and are cheap to fix only before the rig exists.
- Do: Run figure_check.skeleton(bones) on any list you wrote or changed by hand. The lists from figure.body() pass.
- Proof: tests/test_character.py "fault: perfectly straight legs are reported before the rig is built"
