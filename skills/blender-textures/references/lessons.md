# Lessons: blender-textures

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 Procedural materials do not leave Blender
- Saw: A model with a good procedural wood arrived grey in a game engine and in a glTF viewer.
- Cause: Node patterns exist only inside Blender. Exporters write pictures and plain values.
- Do: Before any export: uv_bake.unwrap, uv_bake.bake_set, then material_check.check(objs, export=True) until it is clean.
- Proof: tests/test_textures.py "fault: procedural nodes are reported when the material is meant for export"

## 2026-12-25 Ask for the strict check on the surface the eye lands on
- Saw: The hero object passed the material check and still looked like plastic.
- Cause: One even roughness and one even colour is allowed by default, because most background surfaces are fine that way.
- Do: For the main subject run material_check.check(objs, strict=True) and break up whatever it names.
- Proof: tests/test_textures.py "fault: a flat even surface is reported only when asked for strictness"
