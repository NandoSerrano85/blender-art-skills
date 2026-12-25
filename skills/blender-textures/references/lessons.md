# Lessons: blender-textures

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 The download sites were never reached from the test machine
- Saw: Every downloader test passes, but against a stand-in server: both real sites were blocked where the tests were written.
- Cause: The stand-in answers in the shapes read from client source code. If a site has changed its answer, only a live call shows it.
- Do: On the first machine that can reach them, run fetch_textures.py search oak and one get from each site. If anything differs, fix the script and the stand-in in tests/test_fetch.py together.
- Proof: tests/test_fetch.py "Poly Haven set: the maps a material needs, one normal map, no packed copy, and a record of the source"
- Close when: A live run of search and get from both sites is recorded here or in a test.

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
