# Retired lessons

Lessons that code or a check has made automatic, with the reason. Kept outside the skills so that they cost no reading.

## 2026-12-25 Downloads from the live sites are not yet proven (blender-textures)
- Retired: 2026-12-25, search and one download from each live site were run on 25 December 2026 (recorded in sources.md); the stand-in now packs what the live zip held, and fetch_textures.py check reports a changed answer
- Test: tests/test_fetch.py "ambientCG zip: pictures only, by bare name, nothing lands outside the folder"
- Saw: Search against the live sites works (25 December 2026: 12 Poly Haven and 2 ambientCG results for oak). Every download test passes, but against a stand-in server.
- Cause: The stand-in answers in the shapes read from client source code. If a site has changed its file list or its zip, only a live download shows it.
- Do: On a machine that can reach them, run one get from each site (get polyhaven oak_veneer_01, get ambientcg Wood049) and read SOURCES.json. If anything differs, fix the script and the stand-in in tests/test_fetch.py together.
- Proof: tests/test_fetch.py "Poly Haven set: the maps a material needs, one normal map, no packed copy, and a record of the source"
- Close when: A live get from both sites is recorded here or in a test.

## 2026-12-25 Shoulders and hips fold under automatic weights (blender-character-animation)
- Retired: 2026-12-25, bind_auto now blends each joint as wide as its bone lies deep and counts a bone only where it is in sight: shoulders and hips keep over a quarter of every face on bodies of five heads and more
- Test: tests/test_animation.py "the bound figure survives bending every joint"
- Saw: Raising an arm or bringing a thigh forward folded the skin at the joint; elbows, knees and spine were fine.
- Cause: bind_auto weights by distance to the bones. A ball joint with flesh all round it needs more than distance.
- Do: Run rig_check.stress(rig, mesh) after binding. Where it reports a fold: keep the pose inside what holds, repaint that joint, or add a helper bone. Elbows and knees pass as built.
- Proof: metric "figure: smallest face kept when the upper arm bends"
- Close when: bind_auto holds a fifth of the face area at the shoulder and the hip in the bend test.

## 2026-12-25 The base body has no loops at its joints (blender-character-modeling)
- Retired: 2026-12-25, figure.retopo lays a light skin of quads over the body with three or more rings of edges round every shoulder, elbow, hip and knee, and figure_check.loops counts them
- Test: tests/test_character.py "a light skin laid over the body: all quads, closed, three rings or more round every shoulder, elbow, hip and knee"
- Saw: Every joint bends acceptably once bound, but close-ups show small creases in the skin, and a game needs fewer, placed edges.
- Cause: figure.body() melts soft volumes into one skin with a voxel remesh: closed and even, but with no edge loops where the body bends.
- Do: Use it for stills, soft bends and anything seen from a distance. For close-up deformation or a game, retopologise over it (references/topology.md) before binding.
- Proof: metric "body 6 heads: creased edges in the fused skin"
- Close when: body() gives loops round each joint, or a retopology helper exists.
