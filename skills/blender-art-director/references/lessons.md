# Lessons: blender-art-director

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-01 A reading tool is tested against the truth, not against itself
- Saw: Some seventy kinds of drawing passed while pale heads and arms beside dark clothes were cut off: the figure had one colour, and the expected widths were the tool's own reading of it.
- Cause: A test that compares a reader with what it read before cannot see what it never reads right.
- Do: Draw the test picture from known numbers, give its parts their own colours, compare the whole mask with the true one, and count what comes back as unknown.
- Proof: tests/test_drawing.py "drawing: coloured figures of two to eight heads, pale head and arms beside dark clothes, are read as drawn: without a line, with a thin one, scaled down, as a cut-off bust"

## 2026-12-31 A model passes every check and still looks poorer beside another
- Saw: A chest, a teapot and a penguin were clean in every check; next to a generator's version the wood looked new, the irons lumpy and the clothes painted on.
- Cause: Checks measure whether a model is sound, not whether it is rich. Alone, there is nothing to miss.
- Do: Before calling a hero done, put it beside a reference or another model of the same subject with one camera and one light: python tools/compare.py out/ ours.glb other.glb. Write down what the other has, and fix the largest thing first.
- Proof: tests/test_director.py "the comparison tool measures models from files: triangles, parts, maps, doubled UVs, a hole, and one that cannot be read does not stop the rest"

## 2026-12-25 Ask what the machine can draw before choosing a look
- Saw: A cel-shaded job was planned, built and then could not be rendered where it ran.
- Cause: Cel shading needs Eevee, and Eevee needs a graphics context that a bare server does not have.
- Do: Run doctor.py first, on the machine that will render. If it says Eevee cannot draw, fix that or choose a look Cycles can render.
- Proof: tests/test_director.py "the doctor reports the version, the engines and whether Eevee can draw"

## 2026-12-25 Give the review its subject
- Saw: The sheet said nothing about a subject cut off by the frame.
- Cause: Whether the subject touches the edge, fills the frame or melts into the background can only be measured when the review knows which objects are the subject.
- Do: Call review.sheet(path, subject=objs) with the objects that matter, not the whole scene with its backdrop.
- Proof: tests/test_director.py "fault: the subject touches the frame, is tiny, or melts into the background"

## 2026-12-25 Run each skill's own check before the review sheet
- Saw: Review rounds were spent on faults a checker reports in a second: a floating part, a grey view transform, a clip that starts late.
- Cause: The review sheet judges the picture. Each companion skill has a check for what the picture hides.
- Do: Before review.sheet, run the check of every skill used (mesh_check, figure_check, material_check, shot_check, cel_check, rig_check). Review only what is clean.
- Proof: tests/test_static.py "every skill names its own check and its pitfalls in SKILL.md"
