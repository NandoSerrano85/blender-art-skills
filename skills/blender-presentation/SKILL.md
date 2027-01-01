---
name: blender-presentation
description: Show finished Blender work - turntables that loop without a hitch, eased camera moves (orbit, push in, pull out, crane, drift), shots from frame folders cut and cross-faded into one film, titles kept inside the safe area and readable at 16:9, 1:1 and 9:16, sound placed to the sample, WebP, GIF or MP4, and a plain edit list. Use for a turntable, product spin, showreel, portfolio clip, trailer, fly-round, camera animation, title card, lower third, captions on a render, adding music or sound to frames, or Blender's video sequencer from Python. Not for moving a character or rigging (blender-character-animation), and not for lighting or framing a single still (blender-lighting-render).
---

# Blender presentation

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

These scripts call each other. Where files cannot be put on the path, send `finding`, `studio`, `joining`, `show`, `show_check` in that order, each as a module:
`m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'; exec(compile(text, name + '.py', 'exec'), m.__dict__)`.
A WebP, a GIF, a title contrast on a GIF and the contact sheet need Pillow. An MP4 is written by the `ffmpeg` program, or by Blender itself where there is none.

```python
import bpy, studio, show, show_check
subject = [chair]                                                              # a list of objects; what hangs on them comes along
studio.settings('preview'); studio.sweep(subject); studio.softbox(subject)      # your light; studio.settings sets engine, samples, view
show.turntable(subject, 'out/turn', frames=96)                                 # 4 s a turn; 192 frames to be looked at closely
show_check.turntable('out/turn')
cam = studio.camera(subject, azimuth=30, elevation=12, size=(1200, 1200))      # frame the end of the move
show.move(cam, 'push', 1, 72, subject=subject); show_check.move(cam, subject, 1, 72)
bpy.context.scene.render.filepath = 'out/push/'; bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 72
bpy.ops.render.render(animation=True)                                         # 0001.png ...; or motion.frames (blender-character-animation)
edit = show.cut([{'folder': 'out/turn', 'loop': True, 'length': 120}, {'folder': 'out/push', 'cross': 8}],
                titles=[show.title('Maple, a fox', at=6, length=72, box=True)], sounds=[show.sound('hum.wav', at=0.5)])
path = show.write(edit, 'out/film.webp'); show_check.film(path)
```

## Order of work

1. **Say what the film is for** and where it is seen: that sets the shape (16:9, 1:1, 9:16), and every shot is rendered at that one size.
2. **Light and frame one still first** (blender-lighting-render). A turntable shows a bad light from every side.
3. **One turntable, then at most two moves.** Look at each folder on a contact sheet before cutting: `show.sheet('out/turn', 'turn.png')`.
4. **Cut, title, sound, check.** Then watch the film through once. Checks do not see dull.

## Turntable

- `show.turntable(subject, folder, frames=96, elevation=12, size=(1200, 1200))` turns the subject; camera, lamps, backdrop and world stand still. It frames the solid the turn sweeps, and leaves the scene as it was. `camera=` keeps your own, `axis=(x, y)` turns about another point.
- A scene without a lamp gets `studio.softbox` and a sweep for the time of the turn; `light=None` leaves it as it is.
- Before it renders, the turn is tried: at a few angles first, then on every frame at that frame's angle. Every point must be where a rigid turn puts it, everything else that renders must not move, and the subject must be where its own animation puts it. What fails is refused by name: a constraint, driver or simulation that holds a part, a boolean with a collection of cutters, baked cloth, live particles, motion that a shared parent gives it, a helper that the set uses too. Helpers that no picture shows (a cutter, a mirror object, a lattice, a rig, a pole) turn along. It takes about 2 s for 100,000 points and 45 s for 2 million (96 frames, 4-core container).
- A pattern that a material or a UV modifier reads from something that does not turn slides over the surface: it is said by name, not refused. Not tried: materials that take world positions, and strand hair. A lamp, a volume or grease pencil is not a subject.
- A parent is turned along only if nothing else hangs under it. A subject with its own animation must come back to how it looked (a gear may come round by one tooth); the check measures the jump.
- A turn or a film that fails or is stopped leaves the earlier one whole. What is replaced is only what was written here, unchanged since (film, frames, title pictures). One run at a time writes to a folder or film; a `.lock` of a run that is gone is taken over. In `bpy` as a Python module Ctrl-C is mostly swallowed while a picture renders.
- After the turn the subject alone is rendered small once more, so that a part the framing missed (hair, instances) is found at the edge of the picture.
- The turn starts at the view from the front (-Y). To go on from a push that ends elsewhere, give that camera as `camera=`: it must stand still. `margin=` leaves more room.
- The turn alone as a file: `show.write(show.cut(['out/turn']), 'out/turn.webp')`. Render time is frames times the time of one still, and a little more for the small pictures.
- `studio.turntable` is the other kind (the camera goes round and carries the lights): the light on the picture stays, for a plain presentation.
- A subject with its own animation plays it while turning: make its loop fit a whole number of times into `frames`.

## Camera moves

| `kind` | `amount` means | For |
|---|---|---|
| `orbit` | degrees of arc (60) | the form |
| `push` / `pull` | how much further off it starts / ends, as a share (.35) | weight on one thing / where it is |
| `crane` | degrees it rises to the camera's place (20) | a reveal |
| `drift` | degrees of arc (6) | a still that breathes |

Every move rests at both ends (`show.ease`), stays upright and looks at the middle of the subject. Frame the camera first, aimed at that middle: a push ends there, a pull starts there. Where keeping the subject whole needs another place, `move` prints how far off it ends. An orthographic camera's frame grows and shrinks instead. A camera with drivers is refused. One move per camera: a second `move` mutes the first, so render each shot before making the next. With depth of field on, the focus is keyed along. Render the shot into a folder of its own, as above.

## The film

- `show.cut(shots, fps=24, titles=, sounds=)`: a shot is a folder or `{'folder', 'name', 'first', 'length', 'loop', 'cross'}`. 2 to 6 s a shot; a turntable one whole turn or more. A film of wide shots of one size is dull: give it a close one (a camera framed on a detail).
- `show.title(text, at, length, position='lower'|'centre'|'upper'|'left'|'right', size=.075, color=, box=, font=, image=)`: wraps and shrinks to stay in the safe area. Without `length` it stays long enough to read. Over a busy or moving picture use `box=True`. **The check does not know where the subject is**: look at a still of every titled shot, and move a title that covers it (`left`/`right` suit a wide picture).
- **Blender does not join or reorder letters.** Arabic, Hebrew and Indic scripts are refused: give a PNG of the words as `image=`.
- Only Blender's own font, or a file the person gives (`font=`). Ask for the licence of a font before using it; ship none.
- `show.sound(path, at=seconds)` or `sample=` (48,000 a second). The track is a WAV exactly as long as the picture; WebP and GIF are silent, an MP4 carries it. A title that does not fit even at its smallest size is refused. A white title over a light studio fails the check: give `box=True` or a dark `color=`. Between two shots of the same thing at different sizes, cut straight: a cross-fade shows it twice. Use only sound the person gives or may use.
- `show.write(edit, 'film.webp')` also leaves `film.webp.edit.json`, the folder `film.webp.frames` and, with sounds, `film.webp.wav`: a plain list another program can put together. `show.load_edit` reads it. It writes over nothing that an earlier `write` of this film did not leave, and never over an input.
- Transparent frames stay transparent in a WebP; for a GIF or an MP4 give `background='#rrggbb'`.
- `show.to_sequencer('film.webp.edit.json')` builds the same film as strips; make that scene the window's scene before rendering it.

## Check

`show_check.turntable(folder)`, `show_check.move(camera, subject, start, end)` and `show_check.film(path)`: the loop and its steps, lamps that turn, a subject out of the picture, burnt out or black; jolts, jerks, a leaning horizon, walls and floor, focus; frames and sound of the right length, titles safe, readable against every frame and long enough. From a terminal: `blender -b -P show_check.py -- film.webp.edit.json turn_folder`.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
