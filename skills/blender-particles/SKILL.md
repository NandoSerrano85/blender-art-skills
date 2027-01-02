---
name: blender-particles
description: Put weather and dust into a Blender scene with Python - dust motes that show only in a beam of light, falling snow, rain streaks and falling leaves (a tree's own), realistic or drawn for anime, worked out from the frame number so that any frame renders alone, frame 1 is full and loops close. Use for snow, rain, weather, dust in a sun ray, autumn leaves, drifting motes, a particle system that renders nothing, differs between renders or shows its emitter, and particle caches. Not for smoke, fire, sparks, hair or fur, nor for things scattered and standing still (blender-environments, blender-nature) or the fog and light shafts themselves (blender-lighting-render).
---

# Blender particles

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send `finding`, `particles`, `particle_check` in that order, each as a module:
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.

```python
import math, bpy, particles, particle_check
sc = bpy.context.scene; sc.frame_end = 96                                              # the shot first
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location, cam.rotation_euler.x = (0, -8, 1.7), math.radians(92)                    # then the camera and the light
particles.snow(wind=.4, loop=True)
particle_check.check(cam)
```

## Order of work

**The scene, the frame range, the camera and the light first.** Each effect reads them: it fills what the camera sees over the whole shot, takes sizes from the lens and the picture, and dust asks the lamp where its beam is. **What shelters must stand there too:** roofs, walls and floors, and what moves with its keys set. Change one of them and call the effect again; a second call replaces the first. Then `particle_check.check()`, then look at a frame, then at the film.

## The four effects

| Call | What it makes | Good to know |
|---|---|---|
| `dust()` | motes in the beam of a sun or a spot, nowhere else | a window, a gap or a spot's cone makes the beam; needs something darker behind it |
| `snow(wind=.3)` | flakes, about a metre a second, swaying | on a white sky or a white wall they are lost |
| `rain(wind=.6)` | streaks along the fall, 7 to 9.5 m a second | shows best against dark, with the light ahead of the camera |
| `leaves(tree)` | a tree's own leaves, turning and swinging, from under its crown | without a tree they cross the view; `color=` for petals. One effect sheds one tree: a second call takes the place of the first |

- All take `amount=` (1 usual, .3 thin, 3 heavy), `loop=`, `seed=`, `drawn=`, `camera=`, `area=`.
- `loop=True` closes over the scene's frame range, `loop=48` over so many frames. Nothing else need be done: frame 49 of 48 is frame 1. A short loop of snow has flakes in pairs, one above another; 96 frames or more hide it. In a loop the fall starts at one height above all that the camera sees in the shot, so a tilt or a climb shifts nothing.
- `drawn=True` is for a cel picture: flat flakes and dots in three sizes that face the camera, rain as tapered lines, leaves in flat colours. Render with the view transform Standard. No outline goes round them.
- Snow, rain and leaves fill a box that goes with the camera, so it may fly and turn: each piece keeps its own path through the world. `area=((x, y, z), (x, y, z))` gives a fixed box instead. Dust and the leaves of a tree always stay where they are. The tree's leaves start on its twigs.
- **One unit is one metre.** Sizes, speeds and distances are real ones; a scene in another scale is reported.
- **Cameras.** One effect follows one camera: when markers switch between several, give `area=`, or `camera=` and render each shot by itself. An orthographic camera works. A zoom is filled for its wide end and grows thinner as it closes in; more than 2.5 times: split the shot.
- Nothing falls through a roof or a floor, and it does not rain indoors: a ray down from above ends each piece at what it meets. It knows every mesh a render shows, glass too, and collection instances. A curve or a text object does not count: make a roof of one into a mesh. Fog, a sky shell or a cloud layer far off, and what is hidden from render shelter nothing. `ground=1.2` ends the fall at a height instead, without rays.
- What the rays cost, a frame, at 100,000 flakes: 4 to 12 ms over a still ground, of 100 faces or a million. **A million faces that move: 700 ms.** Then give `ground=`.
- At most 200,000 pieces; a builder says when it makes fewer than asked. A long loop that would take more repeats a shorter one, and says so.
- A builder looks at other frames and puts the scene back as it was, also what was set and not keyed. In a full or linked copy of a scene, each keeps its own effect.
- `twos=True` holds every drawing for two frames, as drawn animation does.
- Every piece's place comes from the frame number: no cache, no bake, any frame alone, on any machine.

## Dust

The motes are the sparkle; the beam itself is air. Draw it with blender-lighting-render, then add the dust:

```python
import air, particles                      # air: blender-lighting-render; walls: the meshes of your room
air.shafts(walls)                          # the beam
particles.dust()                           # the motes in it
```

A ray from each mote to the lamp decides whether it shows, against every mesh that casts a shadow (for dust, what casts none lets the light through). Glass that should let the sun through needs `pane.visible_shadow = False` (`rooms.windows` does it). A lamp that moves is followed; so is a wall that moves, if its motion was there when `dust` was called. Motes are small bright dots: close up they can read as glitter, and `gain=` under 1 quiets them. Meshes with very many faces make each frame slow.

## What leaves Blender

`particles.notes()` says it in words, and `particle_check.exported(path)` reads a written file. Deliver rendered frames, or USD and Alembic after a Realize Instances node at the end of the effect's node tree: without that node a .usd or .abc holds thousands of moving objects with **no faces**. **A .glb or .fbx holds none of the motion**: an effect in a game engine is made in the engine.

## Not here

Snow that stays on things, leaves that stay lying, puddles, splashes, smoke and fire, sparks. Pieces that must bounce off things need a particle system with collision, baked: `references/pitfalls.md` says what goes wrong with one.

## Check

`particle_check.check()`: an emitter that shows, particles that draw as nothing, too few or too many pieces in the picture, none or hardly any before the camera, a part of the shot left empty, a loop that does not fit, motes that look like balls, pieces that cannot be told from what lies behind them (it renders one small frame with and without; `render=False` leaves that out), a house that moved after the effect was built, and a particle system that is not baked or baked for a shorter shot. The two frames it renders are up to 720 lines: on a heavy scene that takes about as long as two such frames. Then look at the film: does one see weather, or dots?

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
