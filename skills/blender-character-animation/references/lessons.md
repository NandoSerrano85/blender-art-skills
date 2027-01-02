# Lessons: blender-character-animation

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-02 Godot moves an exact .glb unless two import settings are changed
- Saw: A blade on a hand socket, and the feet of a run, stood up to 19 mm off in Godot 4.6 although the .glb was exact to 0.01 mm.
- Cause: Godot reads a .glb at 30 frames a second whatever the clip has, and its animation optimizer drops keys that it takes to be near enough.
- Do: In the import of the file set Animation, FPS to the scene's frame rate and the AnimationPlayer's Optimizer off, and ask for positions at moments that do not fall on thirtieths.
- Proof: tests/test_handover.py "read back in Godot, a socket stands and turns as in Blender on posed frames, to the millimetre, with a blade hung on it, from a .glb and from an .fbx"

## 2026-12-26 A shrug stretches the light skin under the arm
- Saw: On the light skin from figure.retopo subdivided once, lifting the collarbone 25 degrees grew one short edge under the arm 2.5 times (2.9 at 7.5 heads); the fused body and the light skin at subdivide=0 stay under 2.3.
- Cause: The first ring of the arm lies close to the side of the chest there, so the weights change from trunk to arm across one short edge, and the collarbone swings that edge on a long lever.
- Do: Do not bind the subdivided light skin directly. Bind figure.retopo(body, subdivide=0) with bind_auto, then motion.carry_weights(cage.mesh, light.mesh, rig): the collarbone then stretches an edge 1.5 times and every joint holds from five heads up. At four heads the shin keeps 18 % either way; check with rig_check.stress.
- Proof: tests/test_character.py "a light skin laid over the body: all quads, closed, three rings or more round every shoulder, elbow, hip and knee"
- Close when: bind_auto itself holds the collarbone of the subdivided light skin to an edge growth of 2.5, without the detour over the lightest skin.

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
