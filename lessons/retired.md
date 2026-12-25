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
- Retired: 2026-12-25, bind_auto now blends as wide as the bones usually lie deep (one width for the whole mesh) and counts a bone only where it is in sight: shoulders and hips keep over a fifth of every face on the default bodies of six heads and more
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

## 2026-12-25 Small builds need a wider gap under clothes (blender-character-modeling)
- Retired: 2026-12-25, figure.garment now lifts back any point that smoothing drew nearer the skin than the gap, so the same small gap holds on a chibi and on a light skin
- Test: tests/test_character.py "a garment grown from the body stays outside the skin and follows the rig"
- Saw: A shirt grown on a chibi build dipped under the skin in patches.
- Cause: The skin of a short, thick build is made of larger steps, and smoothing the garment pulls it inward by about one step.
- Do: For builds under four heads use a gap of about 0.03 at 1.6 m, above all for shorts and whole tops (0.012 is enough from six heads up), then run figure_check.through(garment, body).
- Proof: tests/test_character.py "a garment grown from the body stays outside the skin and follows the rig"
- Close when: garment() chooses its gap from the size of the steps in the skin.
