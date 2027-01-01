# Showing the work: turntables, camera moves, cuts, titles, sound

Gate note for issue 47. Every line is marked **tested** (run here, with the command), **derived** (arithmetic), **recorded** (said by others, source given, not tested) or **house** (our own choice, no source settles it).

Tested lines come from `probe.py` beside this note, run on Blender 5.0.1 and 5.3.1 (the `bpy` module, Linux, no graphics card). The two gave the same output for every line below.

## 1. A turntable that reads

| What | Status |
|---|---|
| Turn the subject, not the camera. Then the lights, the backdrop and the world stand still, and the light runs over the form, which shows it. `studio.turntable` turns the camera and carries the lights along: that is the other choice, and it stays. | derived from what each turns |
| Photographers of 360 views lock camera and light and turn the thing ([Wikipedia](https://en.wikipedia.org/wiki/360_product_photography), [a studio's answer](https://www.uniquephoto.com/community/qa/how-do-you-shoot-a-360-rotating-product-image-with-a-turntable)). | recorded |
| N frames at k x 360 / N for k = 0 to N-1. Frame N would be frame 0 again, so it is not rendered: a doubled frame is a hitch at every join. | derived |
| Seconds a turn: sources say 3 to 4 for a shop spin, 8 to 12 for looking at a model ([a guide](https://www.tripo3d.ai/blog/explore/turntable-preview-video-workflow-for-3d-model-listings), a generator maker's marketing page: the weakest kind of source, so the number below is a house choice). We default to 96 frames at 24 a second, 4 s, and say that 8 s suits a model looked at closely. | recorded; the default is house |
| The axis stands upright through the middle of the subject's footprint, not through its origin, which may be anywhere. | house |
| Frame the solid that the turn sweeps, not the subject as it stands: a plank seen end-on is small and a quarter turn later it leaves the picture. | derived |
| Steady speed, no easing: a loop has no start and no end. | derived |
| Neutral ground: a plain backdrop of one colour (`studio.sweep`), soft light (`studio.softbox`). | recorded, as above |
| Exposure: under Standard everything over 1 in linear light is cut off at 255; AgX rolls it off. So a turntable is checked for burnt-out points on the subject under the view transform that is set. The line is `review.measure`'s 2 %. | derived; the line is house |

## 2. Camera moves

| Move | What it is for |
|---|---|
| orbit | shows the form; part of a circle round the subject, never the whole (that is a turntable) |
| push in / pull out | gives weight to one thing, or shows where it is |
| crane | rises or sinks while it keeps looking at the subject |
| drift | a few degrees and a few percent: a still picture that breathes |

House: these four. A pan from a fixed place shows surroundings, not a subject, and is left out.

- **Easing.** `s(u) = 10u³ - 15u⁴ + 6u⁵`. Speed and acceleration are 0 at both ends ([derivatives](https://www.socsci.ru.nl/wilberth/physics/smooth.html)); it is the minimum-jerk path of [human arm movement](https://mplab.ucsd.edu/75/media/minimumJerk.pdf). The common cubic `3u² - 2u³` also rests at both ends but its acceleration jumps from 0 to its greatest at the first frame. Peak speed is 1.875 times the average (cubic: 1.5). **derived**
- The camera looks at one point and has no roll: the horizon is level. **house**
- **Focus** is keyed frame by frame as the distance to the point looked at, so it follows without a focus object left in the scene. **derived**
- **Panning speed.** At 24 pictures a second, what crosses the frame in less than about 7 s can stutter ([RED](https://www.reddigitalcinema.com/red-101/camera-panning-speed), who say it is no hard limit). On a subject held in the middle it is the background that sweeps. **recorded**; the check only notes it.
- A camera must not pass through a wall or the ground. Tested by casting a ray from each frame's place to the next. **derived**

## 3. How long a shot is held

- Average shot length in English-language films fell from about 12 s in 1930 to about 2.5 s now (Cutting, as [summed up by Cinemetrics](https://cinemetrics.uchicago.edu/article/59b00696-9610-400c-82e1-5dd379419c0a); sources differ). **recorded**
- A film that shows a piece of work is looked at for the piece: 2 to 6 s a shot, a turntable one whole turn or more. Under 1 s or over 12 s is noted. **house**
- A title stays long enough to read twice over at a slow pace: at least 1.5 s, and one second for every 12 characters. Subtitle guides allow 17 to 20 characters a second ([Netflix](https://backlothelp.netflix.com/hc/en-us/articles/219375728)), which is for people who read all the time. **recorded**; our line is house.
- A cross-fade takes its frames from both shots, so the film is shorter than the sum by that many. **derived**

## 4. Titles

### Where a title is safe

| Frame | Inside | Status |
|---|---|---|
| 16:9, 1:1 and other | 5 % from every edge | recorded: [EBU R95](https://tech.ebu.ch/docs/r/r095.pdf) graphics safe; [SMPTE ST 2046-1](https://pub.smpte.org/doc/st2046-1/20091123-pub/st2046-1-2009.pdf) title safe is 90 % of width and height, the same. Both speak of 16:9 television; using it for 1:1 is house |
| 9:16 | 15 % from the top, 35 % from the bottom, 5 % from the left, 18 % from the right | recorded: phone apps draw their buttons there. No official guide for ordinary posts was found and the third-party ones (blogs, the weakest kind of source, so these margins are a house choice) disagree ([one](https://www.ignitesocialmedia.com/content-creation/what-are-the-safe-zones-for-tiktoks-and-instagram-reels/), [two](https://reap.video/blog/short-form-video-safe-zones)). Ours is near the most careful. `safe=` takes other margins |

### Readable

Contrast as [WCAG 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) defines it: (L1 + 0.05) / (L2 + 0.05) of relative luminance; 4.5:1 for text, 3:1 for large text. **recorded**. Titles are large, so 3:1 is the line under which it is a must fix and 4.5 under which it should be fixed (house). It is measured against the pixels just round the letters, on every frame the title is fully there, and the worst frame counts: a moving picture behind a title changes.

### Fonts and scripts

- Blender's own font has Latin, Greek, Cyrillic, Chinese, Japanese, Korean and many more: `blf` draws them. **tested**
- **Blender does not shape text.** `blf` sets one letter after another from left to right: Arabic comes out unjoined and backwards, Devanagari without its joined and reordered forms (`हिन्दी` is 138 wide and its letters one by one 208: something is combined, but the vowel sign stays on the wrong side and the virama shows). **tested** by looking at the drawn picture. Blender's tracker says the same of [complex scripts](https://projects.blender.org/blender/blender/issues/67452). So a title in a right-to-left or Indic script is refused, with the way out: give the words as a picture made by a program that shapes them.
- A character no font has is drawn as a box. Private-use and unassigned code points are refused. **derived**
- Fonts: Blender's own, or a file the person gives. We ship none.

## 5. Sound

- A sound strip starts at a whole frame only: set to 3.5, it starts at 3. **tested**. At 24 frames and 48,000 samples a second a frame is 2,000 samples, so an offset given in samples cannot be kept by a strip.
- `bpy.ops.sound.mixdown` gives a file **longer than the picture** (24,448 samples for 24,000; 96,768 for 96,000), and a strip can land one sample late. **tested**. So the mixdown is not used.
- `aud`, which ships in Blender, reads a sound file to an array (frames x channels) and resamples it: 22,050 samples at 44,100 become exactly 24,000 at 48,000. **tested**. The mix is then plain arithmetic: silence of the film's length, each sound added at its sample, written by Python's `wave`. The length is `round(frames x 48000 / fps)`.
- WebP and GIF carry no sound. The mix lies beside them as WAV.
- MP4: Blender's built-in FFmpeg writes one with sound (`media_type='VIDEO'`, **tested**). The issue asks for MP4 where the `ffmpeg` program is there, as `motion.join` does; where it is not, `joining.py` has Blender write it, so an MP4 needs no other program. Both writers drop transparency the same way, keep the frame count and pad or cut the sound to the picture.

## 6. Blender 5's sequencer from Python

| What | 5.0.1 and 5.3.1 |
|---|---|
| `scene.sequence_editor_create()`, `editor.strips.new_image(name, filepath, channel, frame_start)`, then `strip.elements.append(file_name)` for each further picture | tested |
| `strips.new_sound(name, filepath, channel, frame_start)` | tested |
| `strips.new_effect(name, 'CROSS', channel, frame_start, length=, input1=, input2=)`; frame k of n shows k/n of the second strip, so it never quite arrives inside the fade | tested |
| **Removing a strip silently removes the effect built on it** | tested |
| **The sequencer's output goes through the scene's view transform.** A new scene has AgX: a stored (128, 64, 191) comes out as (122, 89, 177). With `view_settings.view_transform = 'Standard'` it comes out as stored | tested |
| `bpy.context.sequencer_scene` exists (the scene the sequencer editor shows) and is None in background; rendering a scene that has strips uses them | tested |
| `bpy.ops.render.render(scene=other)` of a scene of strips, called from a scene that had rendered a turntable, wrote an empty picture; with that scene made the window's scene first, the same strips matched our frames (seen on 5.3.1 while building; not in the probe) | tested |
| 5.3 adds `duration`, `content_start`, `left_handle` and more and says `frame_start` and `frame_final_*` go away in Blender 6.0; 5.0 has only the old names. A script for both may set a strip up through the constructor and needs neither | tested (the warnings) |

So the film is put together by us, in numpy, from the frame folders: the same result on every version, exact sizes, and tests that need no renderer. `show.to_sequencer` then builds the same film as strips, with the view set to Standard, for a person to go on with in Blender.

## Not looked into

Motion blur, lens breathing, music licences, subtitles as files, and what any app does to a video after it is uploaded.
