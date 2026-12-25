# Lessons: blender-lighting-render

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 A backdrop hides any light placed behind it
- Saw: moonlight and golden_hour with a sweep rendered almost black.
- Cause: The sweep curves up into a wall behind the subject, and both setups put their sun behind the subject.
- Do: Use sweep with the studio setups (three_point, softbox, window). Outdoors use a ground plane, or turn the sun to the open side. shot_check.check names the object in the way.
- Proof: tests/test_lighting.py "fault: a backdrop between the light and the subject is reported"
- Close when: sweep() leaves the sun side open, or the outdoor setups refuse a sweep.

## 2026-12-25 A round subject sits a little off centre
- Saw: A ball or a head framed by camera() sits a few percent to one side.
- Cause: camera() frames the boxes round the objects, and the corner of a box round a ball sticks out where the ball does not.
- Do: For a round subject that must be centred, nudge it with thirds=, or check shot_check.frame(objs) and correct.
- Proof: metric "camera: farthest the subject sits from the centre of the frame"
- Close when: camera() frames by points on the surface.

## 2026-12-25 Moonlight is a light from behind
- Saw: The front of the subject was close to black under moonlight.
- Cause: The setup is a rim light by design: the moon is behind and to one side, and only a dark blue sky fills the front.
- Do: Turn the camera toward the lit side, raise the world strength, or add a weak area light in front. Judge it on the whole frame, not on the middle.
- Proof: tests/test_lighting.py "every setup lights a mid-grey ball without burning or burying it, at 5 cm and at 5 m"
