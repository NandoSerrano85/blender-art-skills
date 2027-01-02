---
name: blender-lighting-render
description: Light, frame and render Blender scenes so they look photographed - ready light setups that scale to any subject (window light with bar shadows, softbox, three-point, golden hour, moonlight, overcast, lamp at night, HDRI), fog, mist and light shafts, lamps and screens that are seen and really light, rooms lit through windows, dusk, named portrait patterns (Rembrandt, loop, butterfly, split), real daylight and sunset by the hour, a camera that frames by itself and keeps walls upright, focus blur, noise-free Cycles and Eevee settings, colour management and subtle finishing. Use for any request about lighting, mood, camera, composition, product shots, render settings, noise, fireflies, slow renders, washed-out or dark pictures, transparent backgrounds, or when a decent model still looks flat or fake.
---

# Blender lighting and rendering

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

`review` is in blender-art-director: add its `scripts` folder to the path as well. Not installed? Skip that look, or render the view yourself.

```python
import studio as s
cam = s.camera(objs, azimuth=5, elevation=21, lens=80, margin=1.1, fstop=4, focus=cup, size=(1600, 1200))
s.window(objs, side=-62);  s.panes(objs, -52, 24, 4.2, opening=.6)      # soft window, then sun through its bars
s.render('/tmp/test.png', 'draft');   s.render('/tmp/final.png', 'final')
```

Pass the subject, not the floor and walls: every function measures what it is given and scales to it. Azimuth 0 is in front of the subject (from -Y), positive is toward +X, 180 is behind.

## Light

Start with **one** light and get the shadow right: where it falls, how long, how soft. Add the next only when you can say what is missing. Set the camera first. Then, before the first lamp, check that the shape reads without light: `review.blackout(subject=objs)` of blender-art-director.

| Mood | Call | Why it works |
|---|---|---|
| Food, still life, portrait | `window` | one large source to the side and a little behind; form turns from light to dark across the subject |
| The same with a story | `window` + `panes` | patches of sun break up plain walls and tables |
| Shop picture | `softbox` | large top light and tall side strips draw long clean highlights |
| Character, anything on its own | `three_point` | the rim light cuts it out of the background |
| A face | `portrait(head, 'rembrandt')` | one of six named patterns, placed from the head's own axes |
| Real daylight, by the hour | `daylight(objs, hour=16)` | Blender's sky model, brought to one brightness by measuring; night is for `moonlight`. `sunset` hangs a sun in the sky: look toward it with `camera(objs, azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=1.6)` (`.4` of its height for something small) |
| Warm outdoors | `golden_hour` | low sun, long shadows, blue fill from the sky |
| Night | `moonlight`, `night_lamp` | dim and blue everywhere, one warm source |
| Neutral outdoors | `overcast` | for checking forms and materials |
| A room by day | `rooms.windows(panes, objs, sun=(75, 32))` | a soft lamp in every opening, the sun through it |
| A lamp, candle, screen or neon in the picture | `rooms.practical(bulb, 'bulb', objs)` | what glows is for the eye, a lamp in it does the lighting |
| Fog, haze, light shafts | `air.fog(objs, visibility=300)`, `air.mist`, `air.shafts(room)` | set by how far one sees; after light and camera; motes in a shaft are blender-particles |
| Metal, glass, cars | `hdri(path)` | they show only what they reflect, so give them a world |

- **Size makes softness.** A light as wide as the subject is soft, a tenth of that is hard. Distance only matters because it changes how large the light looks.
- **Ratio makes drama.** Key to fill 2:1 is friendly, 4:1 serious, 8:1 dramatic. `contrast=` sets it.
- **Warm against cool.** Give the key and the fill slightly different colours. Equal colours look like an office.
- Raking light shows texture, front light hides it. Light from behind flatters leaves, hair, drinks and steam.
- Shadows are never empty: some world light, around a tenth of the key, keeps detail in them.
- **See one sky, light with another:** `sky_override('#0b0f1a')` or a picture, after the light is set. A dark one shows off fur and pale subjects.
- **Take light away.** `blocker('leaves')` dapples the ground, `'cloud'` puts the surroundings in shade and leaves the subject in light, `'card'` keeps one lamp off a wall. Only the lamp it stands before is blocked.
- **Light for one thing:** `rooms.only(lamp, [vase])`, `rooms.spare(lamp, [wall])` leaves it out, `rooms.past(lamp, [bulb])` lets the light through it.
- **Light that lives:** `rooms.flicker(lamps, 'candle', 96)` loops; `rooms.dusk(objs, 240, lamps=...)` goes from day to night under one exposure. Fog, lamps in shot, rooms and their pitfalls: `references/air_and_rooms.md`.
- For metal and glass, place bright cards for them to mirror, and dark ones to draw their edges.

### A face

`portrait(head, pattern)`: **loop** (friendly, suits most faces), **rembrandt** (serious: a triangle of light on the far cheek), **butterfly** (glamour), **clamshell** (the same, softened from below), **split** (drama), **back** (outline only). Then `shot_check.portrait(head, 'rembrandt')` says whether the pattern is really there: it depends on the nose, so a flat illustrated face may have no Rembrandt. Pass a whole figure or a bust with `head=` its height from chin to crown. Dark skin needs `strength=4` for the pattern to show, and `rim=.5` to stand out from a dark backdrop.

Choose the lens and a test light **before** sculpting a face: from close by, the nose is drawn too large, and you would correct a fault that is not there. `camera(..., lens='face')` stands where a portrait photographer would.

## Camera

- **Lens is about distance.** 24 to 35 mm from close by exaggerates, for places and drama. 50 to 85 for objects and people. 100 and more flattens, good for logos and an illustrated look.
- Look at objects from where a person would, a little above. Look at characters from their chest height. Low makes them grand, high makes them small.
- **Buildings: hold the camera level.** `camera(house, lens=28, eye_height=1.6)` stands at the height of a person's eyes (1.4 to 1.9 m, 22 to 35 mm) and shifts the lens instead of tilting, so walls stay upright. For stills only.
- Leave air: `margin=1.1` to `1.3`, more on the side toward which the subject looks. `thirds=(.1, 0)` moves it off centre without changing the perspective.
- Focus blur follows real scale. f/2.8 to f/5.6 for a tabletop, f/8 for a portrait at one metre. Focus on the front of the main thing or the near eye. If a building looks like a toy, the blur is too strong. With blur on, `foreground([leaf])` hangs soft leaves round the edge of the picture, for depth.
- Camera set? `review.top_with_camera()` of blender-art-director shows from above what stands outside the camera's view.

## Render

| Quality | Samples | For |
|---|---|---|
| `draft` | 24 at half size | light and composition, many times |
| `preview` | 64 | showing someone |
| `final` | 256, noise limit 0.015 | delivery, with the denoiser |
| `hero` | 1024 | glass, thick skin, large prints |

- **Cycles** for realism; **Eevee** (`engine='EEVEE'`) for speed, animation and anything cel shaded.
- **AgX** for realistic light: highlights fade toward white as film does. **Standard** when colours must match a palette exactly (logos, flat work, cel shading). AgX makes colours calmer, so choose materials a little richer than you want them.
- With no graphics card, render at half size first. Time grows with the number of pixels: twice the width is four times the wait.
- Blotches after denoising mean too few samples, not a bad denoiser. Double the samples or enlarge the light.
- Bright single dots (fireflies) come from small bright lights seen in reflections: enlarge the light, or lower `sample_clamp_indirect`.
- Leaves, hair cards and fences with alpha: `settings` raises the transparent bounces when it finds them and says so; a higher number of yours stays. With too few they render black.
- Moving pictures: `animation=True` in `settings` or `render`. `turntable(objs, 120)` turns the camera once round, the lights with it.
- Cut-outs: `transparent=True` saves RGBA. Check the result on both a light and a dark background.

## Finish

`finish.apply(src, dst, glow=.15, vignette=.12, grain=.008, contrast=.1)` works on the saved file. If someone can point at the effect, halve it. It cannot rescue bad light.

## Check

`shot_check.check(objs)` takes a second and saves a wasted render: a subject out of frame, cut off or out of focus, a light that something blocks, a sun set in lamp watts, a sunset without its sun, air that hides the subject, a lamp shut in by its bulb, a bulb that glows and lights nothing, settings that give noise or lose the transparent background. Add `final=True` before the delivery render.

Then turn the picture grey. The subject must still stand out from its background; if it does not, change the light behind it, not its colour. Then look at the shadow side: can you still read the form? Then at the brightest spot: is it where you want the eye?

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
