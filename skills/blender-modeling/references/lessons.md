# Lessons: blender-modeling

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-01 Being outside the layer over it does not make a point a fault
- Saw: Counting every point of the inner layer on the outer side of the outer one named every arm beyond its sleeve, every leg under a hem and a hand held in front of the chest.
- Cause: "Outside" is also where a layer ends. A fault is where the inner mesh goes through the layer over it, at any angle; past the layer's open edge is past its end, and only the back of cloth is cover (the other trouser leg is not).
- Do: Run mesh_check.layers with the layers innermost first, faces outward, and read the line it prints: it names the tolerance and what was not looked for. Loose strands cover nothing, so do not name them as the outer layer. Try a change to it on a limb square through a sheet, two legs side by side and a dent between points: a check tried only on gentle bumps passed all three. Try it on a dressed body too, thickness as a modifier and applied, sound and with a hole planted.
- Proof: tests/test_modeling.py "layers that end, touch or sink, and sheets, are not taken for a layer poking through"

## 2026-12-25 Subdivision pinches where lathes and tubes close
- Saw: A dark star or a pinch at the pole of a lathed shape, or on the end of a tube, once a Subdivision modifier is added.
- Cause: lathe() closes its ends with a fan of triangles and tube() with one many-sided face; subdivision turns both into a point where many edges meet.
- Do: Keep Subdivision off shapes that close on the axis, or hide the pole (a lid, a cap, a foot ring). Run mesh_check.check after adding the modifier: it names the faces.
- Proof: tests/test_modeling.py "fault: triangles and stars on a subdivided surface are reported"
- Close when: lathe() and tube() close their ends with a grid of four-sided faces.

## 2026-12-25 Tell the checker how big the thing should be
- Saw: A prop built twelve metres tall passed every check, then lights, textures and focus all came out wrong.
- Cause: Nothing is wrong with a twelve-metre mesh as a mesh; only the intended size says it is wrong.
- Do: Pass the size you mean: mesh_check.check(objs, expect_size=(0.05, 0.3)) for a mug. Work in metres from the first box.
- Proof: tests/test_modeling.py "fault: an object the size of a building that should be a prop is reported"

## 2026-12-25 Parts that should touch are only checked when asked
- Saw: A handle hung two millimetres off its mug; check() was clean and the gap showed in the shadow.
- Cause: check() looks at each object alone. Whether two objects meet is a separate question.
- Do: After assembling, run mesh_check.contact(objs): every part must touch another or the ground.
- Proof: tests/test_modeling.py "fault: a part floating above everything is reported"
- Close when: check() runs contact() by itself when given several objects.
