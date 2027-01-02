# Lessons: blender-cel-shading

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.

## 2027-01-02 The side of the nearest line says nothing about a point far from it
- Saw: Dark ellipses above trouser hems and under a collar, on points that nothing covered, worse on finer meshes.
- Cause: Each point took its sign from the side of the nearest edge line, and near a hem that line can be the one on the rim or the lining.
- Do: Trust the side only where the line passes next to the point (a neighbour on the other side); otherwise keep what the point is itself.
- Proof: tests/test_contact.py "no point of a garment that nothing covers is drawn in shade"

## 2027-01-02 A drawn edge is a distance cut by the shader
- Saw: A shade stored as on or off at each vertex had a torn edge, and a soft ramp added to the light moved the sun's own shadow into blotches.
- Cause: A value can only turn at a vertex, and anything added to the light moves with the light.
- Do: Keep each point's signed distance to a smoothed edge line in its own attribute and cut it at zero in the material, as toon.contact does.
- Proof: tests/test_contact.py "the edge of the shade on a garment of the kit is a calm line"

## 2027-01-01 After an edit, vertex.normal is the edited normal
- Saw: A measure of how far edited normals had been turned read zero on a head that was plainly rounded.
- Cause: Once a mesh has custom normals, `vertex.normal` and `vertex_normals` give those back, not the surface's (Blender 5.0.1 and 5.3.1).
- Do: To compare with the surface, take a copy of the mesh, remove its `custom_normal` attribute and read `corner_normals`, as `figure_check.face_shade` does; or use bmesh `normal_update()`.
- Proof: tests/test_target.py "fault: edited normals that snap on and off are a should fix for the game target, and a note with none stated"

## 2026-12-25 Without a graphics context Eevee ends the process
- Saw: A script stopped in the middle of the first Eevee render with no Python error and no picture.
- Cause: On a machine with no window and no graphics driver Blender cannot draw, and it aborts instead of raising an error.
- Do: Before a cel job on a server, run doctor.py from blender-art-director. On Linux a software driver works: point VK_ICD_FILENAMES at the Mesa lavapipe json. Otherwise use a machine with a graphics card.
- Proof: tests/test_director.py "the doctor reports the version, the engines and whether Eevee can draw"

## 2026-12-25 Measure outlines in pixels, not in metres
- Saw: The same outline width looked right on the face and like a sticker edge on a distant prop.
- Cause: ink() takes a width in the world. How wide that is in the picture depends on distance, lens and render size.
- Do: Take every width from toon.px(pixels, object) after the camera and the final size are set. cel_check.check reports lines over 9 or under 0.6 pixels.
- Proof: tests/test_cel.py "the outline is as wide as asked, all the way round"
- Close when: ink() takes its width in pixels.

## 2026-12-25 A soft shadow edge turns the drawing into soft 3D
- Saw: With soft= raised for a gentler look the picture stopped reading as drawn.
- Cause: A drawn picture is a few flat tones. Past a narrow band, the edge between two tones becomes a gradient.
- Do: Keep soft under about 0.05 for cel work; use fade= or a painted map for an airbrushed wash. After rendering, cel_check.tones(path) counts the flat tones and what lies between.
- Proof: tests/test_cel.py "at moves the shadow edge and soft widens it"
