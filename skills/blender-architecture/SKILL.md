---
name: blender-architecture
description: Build houses and small buildings in Blender from a plan in metres - walls with thickness, doors and windows, floors, gable, hip, shed and flat roofs, gutters, chimneys, porch, steps, true-size bricks and tiles, and scale and construction checks. Use for a house, cottage, room, wall with windows, roof or town model for a game or a picture, and when a building looks like a box with holes, a door is the wrong size for a person, bricks are huge or a roof floats. Not for furniture or props (blender-modeling), nor ground and planting (blender-environments).
---

# Blender architecture

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send `finding`, `house`, `house_check` in that order, each as a module:
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.

```python
import house, house_check as hc
p = house.Plan([(0, 1.6), (5, 1.6), (5, 0), (8.8, 0), (8.8, 6.6), (0, 6.6)], storeys=2, storey=2.6, upper='render')
p.door(0, at=3.7); p.window(0, at=1.6, width=1.35)                # wall 0 runs from the first point to the second; at= from its first point
p.window(0, at=1.6, storey=1, height=1.0); p.window(2, at=1.9, width=1.7)
p.partition((5.5, 0), (5.5, 6.6)); p.door('p0', at=2.2)          # an inner wall, outline to outline
p.roof('gable', pitch=45); p.chimney(); p.steps(); p.porch()      # porch and steps: call again for another door
made = house.build(p, name='cottage')                            # {'walls': [...], 'leaf': [...], ...}
hc.check(); print(house.triangles(made), 'triangles')
```

## The plan

- `Plan(points)`: the outer face of the walls, in metres, clockwise or not. Walls square to each other within 5 mm (a turned plan typed in whole millimetres) are made exactly square. Wall 0 runs from point 0 to point 1; a point in the middle of a straight wall is dropped, and the numbers after it move down one. `wall=.3`, `storey=2.7` (floor to floor, .3 of it floor), `plinth=.3`, `walls=` and `upper=` `'brick'` or `'render'`.
- `door(wall, at, width=.96, height=2.1)`, `window(wall, at, width=1.1, height=1.2, sill=.9, storey=0)`: width and height are the hole. Keep one head line (sill + height = 2.1) and stand windows of two storeys over each other.
- One and a half storeys: `Plan(..., knee=1.35)` runs the walls over the top floor into the roof; `window(..., storey=storeys)` is a low window there. Keep the overhang small, or the eaves hide it.
- `partition(a, b, storey=0)`: straight, from outline to outline; doors go in it as `'p0'`. Partitions that meet each other are not built, so rooms are strips from wall to wall.
- `roof(kind, pitch=40, overhang=.3, verge=.15)`: `gable` over a rectangle or an L with square corners (the L is hipped at its outer corner), `hip` and `shed` over a rectangle, `flat` with a parapet over any plan. A T, U or plus shape under a pitched roof is not possible here yet, nor two houses joined: give it a flat roof or make it an L. Without `roof()` such a plan gets the flat roof without a word.
- `chimney(at=)`, `steps()`, `porch()`: one porch and one flight to a door; `door=` is the number of its wall or `(wall, at)`, and without it the next door that has none. Under low eaves the porch is flattened to fit; with a wide overhang or a storey under about 2.6 m there is no room, and it says so. Curtains hang in some windows (`seed=` picks others, `curtains=False` none). No window goes in a gable, and no balcony is built.
- `build` refuses in words, or `check` names, what does not fit; a refusal leaves nothing behind. Refused: openings in a corner or in each other, eaves or a porch before a window, crossing walls, a chimney in the air or in another, a porch or flight in another wall, a flat roof under .1 of parapet. A pitch under 17.5 degrees is built, and `check` says no tile lies so flat; a flat roof is drawn level, without its fall.

## Order of work

1. Write the plan as points; doors first, then windows on shared lines. 2. `build`, `check`. 3. Put a 1.7 m figure at the door and look from eye height, from above and close to a window. 4. Make it more than a box (below). 5. Light and materials. 6. Export.

## More than a box with holes

Big shapes: an L with a second gable, not one rectangle. Middle: porch, chimneys, roof overhang, another finish upstairs. Small: sills, lintels, gutter, downpipe, panelled door, bars in the windows (the kit makes these). At thumbnail size the roof and the gable must read first. Steeper roofs (40 to 50 degrees) read as older and kinder.

## A modular kit: pieces on a grid

For a town of many houses or a game level: `kit` builds pieces of 2 by 2 m cells and 3 m storeys (walls, corners, floor, roof, step) with one trim sheet, and places instances from a small text plan (`kit.read` has the form; `examples/town.py` one of each).

```python
import kit, kit_check as kc
plan = """
house a at 0,0
level 0
  ###
  ###
  south .D.  north W.W  west W.  east .W
  roof 0..2 0..1 at 1 ridge x
"""
made = kit.place(plan); kc.check(made)          # gaps, overlaps, T joins, normals and dirt across seams, off the grid, holes, texel size
```

`kit.trim(strips)` changes the sheet and its toon shade colours (before any piece is made), `kit.make(name)` builds one piece, `kit.piece(obj, cell)` makes one of your own mesh. A piece's origin is the middle of its cell's floor, so a quarter turn keeps it in its cell.

- **Roofs** are two or four cells deep. Two of two cells that share a square turn a corner (hip outside, valley inside); no T, and no corner on a deep roof. An end that meets a taller wall for only part of its depth is not built: `check` names it.
- **Doors** are pieces of their own with the origin at the hinge: turn the instance by `angle * obj['kit opens']`.
- **Variation:** `deco 3` on a house line adds shutters, window boxes, lamps, a chimney and small gable windows by that seed, never the same look twice side by side. `S` on a ground floor wall is a shop front.
- **Toon, in Blender:** `mat = kit.toon(toon)` with blender-cel-shading's module, `toon.light(direction, cast=True)` for cast shadows (Eevee), `kit.lines(toon, made)` for ink on folds and none on seams.
- **Game:** `export.prop(made.root, 'town.glb', check=False)` of blender-export keeps one mesh a piece and one material (`check=False`: see `references/lessons.md`, its picture comparison calls a square floor changed). `kit.listing(made)` is the list of cells; the repository's `tests/kit_godot.gd` places them with Godot's GridMap. Shadows are the engine's own, from its sun; export `kit trim shade` for a two-tone shader.

## What you get

One empty of the house's name; under it a mesh per thing: `walls` (one closed mesh, no T joins), `plinth`, `floor`, `ceiling`, `frame`, `glass`, `leaf` (its origin at the hinge; `rotation_euler.z = leaf['house opens'] * angle` opens it: an outer door inward, an inner one away from the side it sits flush with), `handle`, `curtain`, `sill`, `lintel`, `roof`, `ridge`, `valley`, `flashing`, `fascia`, `gutter`, `downpipe`, `chimney`, `stair`, `porch`, `coping`. `obj['house']` holds the kind. A second `build` of one name makes `cottage.001` and keeps the first: use `made['root'][0]`, not the name. Materials are `house brick`, `house tile` and so on (a material of that name that is there already is used as it is), with small pictures at true size; UVs are in metres of the face, so another picture of the same size drops in (`house.uv_true(obj)` after an edit).

## Light, drawn look, export

- **Inside, by window light** (Cycles): `studio.daylight` of blender-lighting-render, then `visible_shadow = False` on every `glass` object, or the sun reaches the floor only as noise. Walls are solids that meet on shared points, so corners do not leak; a single plane as a wall does.
- **Two tones:** first `house.drawn(share=.15)`: brick and tile as a draughtsman hints at them. Then `toon.toon` of blender-cel-shading per `house` material, those pictures as `picture=` (save them to files first), `house.fade` on the brick and tile materials, and `toon.ink` on every part but the glass. The repository's `examples/cottage.py` does both looks.
- **Game:** export the plain materials, before any two-tone material is put on: `export.prop(made['root'][0], 'cottage.glb')` of blender-export. The drawn pictures go with them; a two-tone material would arrive black and glowing white. If it says the brick of the walls "does not arrive as it looks", see `references/lessons.md`. `build(..., bevel=False)` saves about a seventh of the triangles. Glass is transmissive; many engines want their own glass. There are no collision shapes or levels of detail.
- Cost: the example is about 50 meshes, 14 materials and 56 draw calls, and `build` shares no mesh between houses. For a game, join what never moves, keep `leaf` apart, and place like houses as linked copies.

## Check

`house_check.check()`: a door or a storey wrong for a person of 1.7 m, walls with no thickness or turned inside out, a part that does not touch what carries it (plinth, walls, roof, chimney, porch, gutter, pipe, steps, door), parts inside each other, windows that do not line up over the storeys, bricks of the wrong size, stairs nobody can climb, T joins. The sizes and where they come from (none read in a rule's own text) are in `references/sizes.md`; before starting, read `references/lessons.md`; when something looks wrong, `references/pitfalls.md`.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
