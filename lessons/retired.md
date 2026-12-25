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
