# Lessons: blender-character-animation

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 Shoulders and hips fold under automatic weights
- Saw: Raising an arm or bringing a thigh forward folded the skin at the joint; elbows, knees and spine were fine.
- Cause: bind_auto weights by distance to the bones. A ball joint with flesh all round it needs more than distance.
- Do: Run rig_check.stress(rig, mesh) after binding. Where it reports a fold: keep the pose inside what holds, repaint that joint, or add a helper bone. Elbows and knees pass as built.
- Proof: metric "figure: smallest face kept when the upper arm bends"
- Close when: bind_auto holds a fifth of the face area at the shoulder and the hip in the bend test.

## 2026-12-25 A loop for a game keeps its last key
- Saw: A walk exported for an engine hitched once a cycle.
- Cause: Rendered frames stop one short of the repeat. A game clip is the opposite: it must end on the pose it starts with, and start at time 0.
- Do: Key the first pose again on the last frame, name the clip with motion.clip, export with motion.export_gltf and read closed and starts in its report.
- Proof: tests/test_animation.py "fault: a clip named as a loop that stops short of its first pose is reported"

## 2026-12-25 Keep keys under 120 degrees apart
- Saw: A half turn went the wrong way round, and a full spin did not move at all.
- Cause: Between two keys a bone takes the shortest way. At 180 degrees either way is as short, and 360 is the same pose as 0.
- Do: For large turns add keys in between (0, 110, 220, 330, 360). rig_check.motion_notes reports keys that are too far apart.
- Proof: tests/test_animation.py "fault: keys too far apart for one turn are reported"
- Close when: pose() adds the in-between keys by itself.
