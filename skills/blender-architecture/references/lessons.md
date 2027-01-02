# Lessons: blender-architecture

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-02 The export check can call a house's brick changed when it is not
- Saw: `export.prop` on a plain bungalow gave a must fix, "house brick does not arrive as it looks", the walls differing by 0.17 of full white on 37 % of the picture
- Cause: The comparison of blender-export rolls its camera along the long way of what it sees; the sign of that way follows the order of the points, which differs in the file, so one picture is turned half round
- Do: Import the file and compare UVs and normals of the walls, or look at both; do not bake to silence it
- Proof: tests/test_architecture.py "walls come back from a .glb with the same UVs"
