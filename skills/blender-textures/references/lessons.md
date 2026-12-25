# Lessons: blender-textures

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2026-12-25 Downloads from the live sites are not yet proven
- Saw: Search against the live sites works (25 December 2026: 12 Poly Haven and 2 ambientCG results for oak). Every download test passes, but against a stand-in server.
- Cause: The stand-in answers in the shapes read from client source code. If a site has changed its file list or its zip, only a live download shows it.
- Do: On a machine that can reach them, run one get from each site (get polyhaven oak_veneer_01, get ambientcg Wood049) and read SOURCES.json. If anything differs, fix the script and the stand-in in tests/test_fetch.py together.
- Proof: tests/test_fetch.py "Poly Haven set: the maps a material needs, one normal map, no packed copy, and a record of the source"
- Close when: A live get from both sites is recorded here or in a test.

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
