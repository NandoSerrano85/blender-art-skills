# Pitfalls: presentation

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking will.

## Turntable

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A hitch at every turn | The last frame is the first one again (360 degrees keyed on the last frame) | N frames are N steps of 360 / N; `show.turntable` | `show_check.turntable` |
| The turn speeds up and slows down | Eased keys on a loop | Linear keys, equal steps | `show_check.turntable` |
| The light turns with the thing | A lamp is parented to it, or camera and lamps were turned instead | Turn the subject only | `show_check.turntable` |
| A long thing leaves the picture as it turns | Framed on the pose it stood in | Frame the swept solid: leave `camera=` out | `show_check.turntable` |
| A part of the turn is a black shape | No light from that side | A fill or a rim light | `show_check.turntable` |
| A part of the subject stays where it was | A constraint or a simulation places it, not its parent | Mute it, bake it, or turn what it follows | `show.turntable` refuses |
| A hole or a mirrored half slides about as the thing turns | The cutter or mirror object stayed where it was | `show.turntable` turns it along; by hand, parent it to the spin | `show.turntable` |
| A part stands still, or turns twice as far | A constraint in world space, Child Of inside the subject, a baked simulation, a driver that reads the world | Mute or apply it; `show.turntable` names the part | `show.turntable` refuses |
| A turn is right at 90 degrees and wrong later | A limit, a late influence, a parent's NLA strip | Fix what is named with its frame | `show.turntable` measures every frame |
| A sound boolean is refused | Float and Manifold give the points in another order | Compare as sets where the order does not fit | `show.turntable` does |
| A pattern swims over the turning subject | Coordinates or a projector that stays behind | Give it to subject= or use object coordinates of itself | `show_check.turntable` |
| Fog or grass of the set counts as the subject | The edge was read with the whole scene rendered | Read it in a scene of the subject alone; `show.turntable` does | `show_check.turntable` |
| The whole set goes round | The subject shares a parent with floor, walls and props | Turn the subject, not the parent | `show.turntable` |
| A jump at the join although the steps are equal | The subject's own animation does not fit the turn | Loop it a whole number of times in `frames` | `show_check.turntable` |
| White areas with no shape in them | Standard cuts off at white; strong lamps | Less light or exposure; AgX for realistic light | `show_check.turntable` |
| The thing wobbles round the middle | Turned about its origin, which lies elsewhere | `show.turntable` takes the middle of the footprint; `axis=` | eye |
| One side of the turn is black | One lamp from one side | `studio.softbox` or `three_point` with fill | eye |

## Camera moves

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The move starts and stops with a bump | Linear keys, or a shot cut out of the middle of a move | `show.move` eases; render from its first to its last frame | `show_check.move` |
| A kink half way | Two moves set end to end, or a value clamped on the way | One curve from start to end | `show_check.move` |
| The camera dips into the ground or passes a wall | A large arc in a small room | Smaller `amount`, another starting frame | `show_check.move` |
| A wall beside the path is cut open | The camera passes nearer than the near clip | Keep further off | `show_check.move` |
| The horizon tips | Keys on rotation made by hand | Aim with `to_track_quat('-Z', 'Y')` | `show_check.move` |
| Focus drifts off as the camera travels | One focus distance for the whole move | `show.move` keys it; or `dof.focus_object` | `show_check.move` |
| A push on an orthographic camera looks like nothing | Distance does not change its picture | Key `ortho_scale`; `show.move` does | `show_check.move` |
| Keys on `rotation_euler` move nothing | The camera is in quaternion mode | Set `rotation_mode = 'XYZ'` before keying | eye |
| The background stutters | It crosses the picture in under about 7 s at 24 a second | A longer shot, a smaller move | `show_check.move` |

## Film, titles and sound

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A title vanishes over part of a shot | The picture behind it changes | `box=True`, another `position=` or `color=` | `show_check.film` |
| Words under a phone app's buttons | Margins of a broadcast frame on a 9:16 picture | Leave `safe=` out | `show_check.film` |
| Arabic or Hebrew comes out backwards, Hindi with its marks in the wrong place | Blender sets one letter after another, left to right | `title(image=)`: a picture of the words made elsewhere | eye |
| Boxes instead of letters | No font in use has the character | Give a `font=` that has it | eye |
| A title gone before it was read | Too few frames | Leave `length=` out, or say less | `show_check.film` |
| Sound ends before or after the picture | `bpy.ops.sound.mixdown` writes more than the frame range | `show.mix`, which `show.write` uses | `show_check.film` |
| A sound a fraction of a frame off | Sound strips start at whole frames only | `show.sound(sample=)` | eye |
| Crackle where two sounds meet | Their sum is over full scale | Lower `volume=` | `show_check.film` |
| A film loses its last frame, or stops where a short sound stops | `-shortest` cuts to the shorter stream | Pad the sound (`-af apad`) and give `-frames:v` | `show_check.film` |
| The voice is missing from a surround file | Only its first two channels were taken | Mix the centre and back channels in; `show.mix` does | eye |
| Transparent places turn black in the video | MP4 and GIF keep no soft transparency | `background=`, or a WebP | `show.write` refuses |
| A person's own film is gone | A file was replaced because a list beside it named it | Replace only what matches the recorded size and hash; `show.write` does | `show.write` refuses |
| `aud` ends Blender 5.0 | It was opened on an MP4 without a sound track | Look for the `soun` handler first | `show_check.film` |
| A silent video | WebP and GIF hold no sound | Write `.mp4`, or ship the WAV beside it | eye |
| A title that reads in the WebP and not in the GIF | A GIF has 255 colours for the whole frame | `box=True`, or ship WebP or MP4 | `show_check.film` |

## Version traps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Every colour of a film from the sequencer is paler or darker | The sequencer's output goes through the view transform, AgX in a new scene | `view_settings.view_transform = 'Standard'`; `show.to_sequencer` does | eye |
| A cross-fade is gone | Removing a strip removes the effect built on it | Remove effects first, or clear the editor | eye |
| `strips.sequences` is unknown | Blender 5 calls them `strips` | `sequence_editor.strips` | eye |
| `new_effect(frame_end=)` is refused | Blender 5 takes `length=` | `length=` | eye |
| Rendering a scene of strips by name gives an empty picture | Seen when called from a scene that had rendered a turntable | Make it the window's scene first | eye |
| A warning that `frame_start` goes away in Blender 6.0 | 5.3 renamed the strip properties | Set strips up through `new_image` and `new_effect` arguments | eye |
