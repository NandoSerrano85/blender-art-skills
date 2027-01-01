"""What is wrong with a turntable, a camera move or a film, said as findings (finding.py).

    import show_check
    show_check.turntable('out/turn')                          # the folder show.turntable wrote
    show_check.move(camera, [fox], 1, 72)                     # the keys on the camera, frame by frame, in the open scene
    show_check.film('out/film.edit.json')                     # lengths, sound, titles: safe area, contrast, reading time

    blender -b -P show_check.py -- out/film.edit.json out/turn --json notes.json      # exit code 1 while a must fix stands

turntable() and film() read only files, so they need no scene and no renderer."""
import json, math, os, sys, wave
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'show_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
import finding, show
from finding import must, should, note

SUNK = .5               # the share of the subject that may be black to the bottom of the file
BLOWN = .02             # the share of the subject that may be white to the top of the file: review.measure's line
SHOT = (1.0, 12.0)      # seconds a shot is held, outside which it is noted


def _runs(frames):
    """'3', '3 to 7', '3 to 7 and 2 more': where in a long list."""
    if not frames: return ''
    a = b = frames[0]
    for f in frames[1:]:
        if f != b + 1: break
        b = f
    more = len(frames) - (b - a + 1)
    return (f'{a}' if a == b else f'{a} to {b}') + (f' and {more} more' if more else '')


def turntable(folder, quiet=False):
    """Does the loop close without a doubled frame, are the steps equal, did the lamps stand still, is the subject inside every frame and
    not burnt out? Reads folder/turntable.json and the frames beside it."""
    path = os.path.join(folder, 'turntable.json')
    if not os.path.isfile(path): raise ValueError(f'{folder} holds no turntable.json: show.turntable writes it')
    with open(path, encoding='utf-8') as f: r = json.load(f)
    N = []; n = r['frames']; there = [p for p in r['files'] if os.path.isfile(os.path.join(folder, p))]
    if len(there) != n or len(r['angles']) != n:
        N.append(must(f'the turntable should have {n} frames and has {len(there)}', 'render it again with show.turntable'))
    else:
        steps = [(r['angles'][(k + 1) % n] - r['angles'][k]) % 360 for k in range(n)]; want = 360 / n
        if min(steps[-1], 360 - steps[-1]) < want * .25:
            N.append(must('the last frame is the first one again, so the loop stops for a frame at every turn', 'N frames are N steps of 360 / N: leave the frame after the last out'))
        elif max(abs(s - want) for s in steps) > want * .02:
            k = max(range(n), key=lambda k: abs(steps[k] - want))
            N.append(must(f'the steps of the turn are not equal: {steps[k]:.2f} degrees after frame {k} where {want:.2f} is the step', 'turn at a steady speed, one step each frame, also over the join'))
        first, last = (show._load(os.path.join(folder, r['files'][k]))[..., :3] for k in (0, -1))
        if np.abs(first - last).max() == 0:
            second = show._load(os.path.join(folder, r['files'][1]))[..., :3]
            if np.abs(first - second).max() > 8: N.append(must('the last picture is the first one over again', 'take the doubled frame out, or render the turn again'))
    moved = sorted({name for places in r['lamps'][1:] for name in set(places) | set(r['lamps'][0]) if places.get(name) != r['lamps'][0].get(name)})
    if moved: N.append(should(f'lamps move during the turn ({", ".join(moved[:3])}), so the light seems to turn with the subject', 'turn the subject only: leave lamps out of it and do not parent them to it; a lamp that is meant to move can stay'))
    out = [k for k, b in enumerate(r['box']) if b is None or b[0] < 0 or b[1] < 0 or b[2] > 1 or b[3] > 1]
    if out: N.append(must(f'the subject leaves the picture on frames {_runs(out)}', 'let show.turntable frame it (camera=None), or stand the camera further off'))
    elif r['box'] and max(max(b[2] - b[0], b[3] - b[1]) for b in r['box']) < .35:
        N.append(note('the subject never fills more than a third of the picture', 'a closer camera shows more of it'))
    burnt = [k for k, v in enumerate(r['blown']) if v > BLOWN]
    if burnt: N.append(should(f'up to {max(r["blown"]):.0%} of the subject is white to the top of the file on frames {_runs(burnt)} (view transform {r["view transform"]})',
                              'lower the lamps or the exposure; under Standard a flat white tone that is meant so can stay'))
    dark = [k for k, v in enumerate(r.get('sunk', [])) if v > SUNK]
    if dark: N.append(should(f'up to {max(r["sunk"]):.0%} of the subject is black on frames {_runs(dark)}, so its form is lost there', 'add a fill or a rim from that side (studio.softbox, three_point); a black thing that is meant so can stay'))
    return finding.done(N, os.path.basename(os.path.normpath(folder)), 'show_check.turntable', quiet, 'the turn closes, steps evenly and holds the subject')


def _path(camera, subject, start, end):
    """The camera and the subject frame by frame, as the scene plays them."""
    sc = bpy.context.scene; now = sc.frame_current; out = []
    try:
        for f in range(start, end + 1):
            sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); M = camera.matrix_world.copy(); P = show.surface_points(subject)
            out.append({'f': f, 'at': M.translation.copy(), 'q': M.to_quaternion(), 'box': show.in_frame(camera, P), 'P': P,
                        'focus': camera.data.dof.focus_distance if camera.data.dof.use_dof and not camera.data.dof.focus_object else None})
    finally: sc.frame_set(now)
    return out


def _hit(a, b):
    """The first thing that a straight line from a to b meets: (object, distance), or None."""
    d = b - a; dist = d.length
    if dist < 1e-9: return None
    got, place, _, _, obj, _ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), a, d / dist, distance=dist)
    return (obj, (place - a).length) if got else None


def _near(p, radius):
    """A thing within radius of p, or None: rays in 26 directions, so a wall that the path runs along is met as well."""
    dg = bpy.context.evaluated_depsgraph_get()
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                if not (x or y or z): continue
                got, _, _, _, obj, _ = bpy.context.scene.ray_cast(dg, p, Vector((x, y, z)).normalized(), distance=radius)
                if got: return obj.name
    return None


def _inside(p):
    """The closed thing that p stands inside, or None: looking up and down, the first faces met are both seen from behind."""
    dg = bpy.context.evaluated_depsgraph_get(); found = []
    for d in (Vector((0, 0, 1)), Vector((0, 0, -1)), Vector((1, 0, 0))):
        got, _, normal, _, obj, _ = bpy.context.scene.ray_cast(dg, p, d)
        if not got or normal.dot(d) <= 0: return None
        found.append(obj.name)
    return found[0] if len(set(found)) == 1 else None


def move(camera, subject=None, start=1, end=None, floor=None, roll=0.0, quiet=False):
    """Looks at the keys of a camera frame by frame: starts and ends at rest, no jolt between, never under the floor (a height; default the
    foot of the subject), never through a wall or the subject, the subject in the picture, focus on it, the horizon level (roll= the lean
    that is meant, in degrees)."""
    sc = bpy.context.scene; end = sc.frame_end if end is None else end; subject = show._shown(subject)
    if end - start < 2: raise ValueError('move: a move needs at least 3 frames')
    N = []; path = _path(camera, subject, start, end); mine = {o.name for o in subject}
    at = np.array([tuple(p['at']) for p in path]); view = np.array([tuple(p['q'] @ Vector((0, 0, -1))) for p in path])
    pts = np.array([tuple(v) for v in path[0]['P']]); size = float(np.linalg.norm(pts.max(0) - pts.min(0))) or 1.0
    moving = False
    for what, x, tiny in (('moves', at, size * .001), ('turns', view, .001)):
        step = np.linalg.norm(np.diff(x, axis=0), axis=1); top = step.max()
        if step.sum() < tiny: continue
        moving = True
        for where, v, word in (('start', step[0], 'starts'), ('end', step[-1], 'stops')):
            if v > .35 * top: N.append(should(f'the camera {word} at a jolt: it {what} at {v / top:.0%} of its fastest on the {where} frames', 'ease in and out (show.move does), or begin the move earlier than the shot'))
        if len(step) > 3:
            jolt = np.linalg.norm(np.diff(x, 3, axis=0), axis=1); n = len(x); line = max(.25, 100 / n ** 2) * top
            if jolt.max() > line:
                f = path[int(jolt.argmax()) + 2]['f']
                N.append(should(f'the camera {what} with a jerk about frame {f}', 'one eased curve from start to end, not several movements set end to end'))
    if not moving: N.append(note('the camera does not move between these frames', 'if a still shot is meant, this is no fault'))
    lean = []
    for p in path:                                          # the turn about the view itself; looking straight up or down there is no horizon
        right, up = p['q'] @ Vector((1, 0, 0)), p['q'] @ Vector((0, 1, 0))
        lean.append(0.0 if math.hypot(right.z, up.z) < .05 else math.degrees(math.atan2(right.z, up.z)) - roll)
    bad = [p['f'] for p, v in zip(path, lean) if abs(v) > .5]
    if bad: N.append(should(f'the horizon leans {max(map(abs, lean)):.1f} degrees on frames {_runs(bad)}', 'aim the camera with no roll (to_track_quat("-Z", "Y")), or say roll= when the lean is meant'))
    out = [p['f'] for p in path if p['box'] is None or p['box'][0] < 0 or p['box'][1] < 0 or p['box'][2] > 1 or p['box'][3] > 1]
    if out: N.append(must(f'the subject leaves the picture on frames {_runs(out)}', 'draw the camera back (show.move does it by itself) or make the move smaller'))
    low = min(p.z for p in path[0]['P']) if floor is None else floor
    under = [p['f'] for p in path if p['at'].z < low]
    if under: N.append((should if floor is None else must)(f'the camera goes under the floor on frames {_runs(under)}', 'end the move higher; floor= names the height of the ground'))
    now = sc.frame_current; through, inside, between, soft, close = [], [], [], [], []
    radius = max(camera.data.clip_start, size * .02)
    try:
        for a, b in zip(path, path[1:]):
            sc.frame_set(b['f'])
            hit = _hit(a['at'], b['at'])
            if hit: through.append((b['f'], hit[0].name))
        for p in path:
            sc.frame_set(p['f'])
            thing = _inside(p['at'])
            near = _near(p['at'], radius)
            if near: close.append((p['f'], near))
            if thing: inside.append((p['f'], thing))
            P = p['P']; mid = sum(P, Vector()) / len(P); hit = _hit(p['at'], mid)
            if hit and hit[0].name not in mine and hit[1] < (mid - p['at']).length - size * .5: between.append((p['f'], hit[0].name))
    finally: sc.frame_set(now)
    for found, words, fix in ((through, 'the camera passes through {}', 'take the move round it, or make it smaller'),
                              (inside, 'the camera stands inside {}', 'move the camera out of it')):
        if found:
            name = found[0][1]; what = 'the subject' if name in mine else name
            N.append((must if found is through or name in mine else should)(words.format(what) + f' on frames {_runs([f for f, _ in found])}', fix))
    known = {name for _, name in through + inside}
    close = [(f, name) for f, name in close if name not in known]
    if close: N.append(should(f'the camera comes within {radius:.3g} of {close[0][1]} on frames {_runs([f for f, _ in close])}: closer than that the near clip cuts things open', 'keep the move further from it'))
    if between: N.append(should(f'{between[0][1]} stands between the camera and the subject on frames {_runs([f for f, _ in between])}', 'go round it, or take it out of the shot'))
    for p in path:
        if p['focus'] is None: continue
        axis = p['q'] @ Vector((0, 0, -1)); depth = [(v - p['at']).dot(axis) for v in p['P']]
        if not min(depth) - size * .05 <= p['focus'] <= max(depth) + size * .05: soft.append(p['f'])
    if soft: N.append(should(f'depth of field is on and the focus is not on the subject on frames {_runs(soft)}', 'key dof.focus_distance to the subject (show.move does), or set dof.focus_object'))
    turned = [math.degrees(math.acos(max(-1, min(1, float(a @ b))))) for a, b in zip(view, view[1:])]
    rate = max(turned) * sc.render.fps / sc.render.fps_base; cross = math.degrees(camera.data.angle) / max(rate, 1e-9)
    if camera.data.type == 'PERSP' and cross < 7:
        N.append(note(f'at its fastest the view sweeps its own width in {cross:.1f} s; under 7 s the background can stutter at 24 pictures a second', 'a longer shot or a shorter move'))
    return finding.done(N, camera.name, 'show_check.move', quiet, 'the move rests at both ends and keeps the subject')


# ------------------------------------------------------------------ the film
def _linear(c):
    c = c / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def _luminance(rgb): return _linear(rgb) @ np.array([.2126, .7152, .0722], np.float32)


def contrast(under, words):
    """The contrast of a title against one picture, as WCAG counts it: (lighter + .05) / (darker + .05), letters against the pixels just
    round them. under: the picture with the plate and without the words, (rows, columns, 3); words: the RGBA layer of show.layout. The
    figure is the one that only a twentieth of the surroundings are worse than."""
    a = words[..., 3] / 255; ink = a > .8
    if not ink.any(): return 21.0
    ys, xs = np.nonzero(a > .2); r = max(2, int((ys.max() - ys.min()) ** .5 / 3) + 2)
    y0, y1, x0, x1 = max(0, ys.min() - r), min(a.shape[0], ys.max() + r + 1), max(0, xs.min() - r), min(a.shape[1], xs.max() + r + 1)
    near = a[y0:y1, x0:x1] > .2; grown = near.copy()
    for _ in range(r):
        g = grown.copy(); g[1:] |= grown[:-1]; g[:-1] |= grown[1:]; g[:, 1:] |= grown[:, :-1]; g[:, :-1] |= grown[:, 1:]; grown = g
    ring = grown & ~near
    if not ring.any(): ring = ~near
    letters = float(np.median(_luminance(words[..., :3][ink]))); around = _luminance(under[y0:y1, x0:x1][ring])
    each = (np.maximum(around, letters) + .05) / (np.minimum(around, letters) + .05)
    return float(np.percentile(each, 5))


def _in_palette(under, words):
    """The picture behind a title, and its letters, in the 255 colours that the GIF frame gets."""
    from PIL import Image
    full = show.over(under.copy(), words)[..., :3]
    q = Image.fromarray(np.clip(full + .5, 0, 255).astype(np.uint8)).quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    back = Image.fromarray(np.clip(under[..., :3] + .5, 0, 255).astype(np.uint8)).quantize(palette=q, dither=Image.Dither.NONE)
    letters = words.copy(); ink = words[..., 3] > 250
    letters[ink, :3] = np.array(q.convert('RGB'), np.float32)[ink]
    return np.array(back.convert('RGB'), np.float32), letters


def film(edit_path, quiet=False):
    """The film that show.write made: as many frames as the edit says, sound as long as the picture to the sample, titles inside the safe
    area, readable against every frame they stand on, and long enough to read. Reads the edit file and what lies beside it."""
    e = show.load_edit(edit_path); N = []; W, H = e['size']; fps, total = e['fps'], e['length']
    frames = [os.path.join(e.get('frames') or '', f'f{f:05d}.png') for f in range(total)]
    gone = [f for f, p in enumerate(frames) if not os.path.isfile(p)]
    extra = [n for n in os.listdir(e['frames']) if n.startswith('f') and n.endswith('.png') and n[1:-4].isdigit() and int(n[1:-4]) >= total] if e.get('frames') and os.path.isdir(e['frames']) else []
    if gone or extra: N.append(must(f'the edit says {total} frames and the frames do not: {len(gone)} missing, {len(extra)} over', 'write the film again with show.write'))
    at = 0
    for s in e['shots']:
        if s['start'] != at - s['cross'] or s['length'] < 1: N.append(must(f'shot {s["name"]} starts at frame {s["start"]}, which leaves a gap or an overlap that no cross-fade covers', 'make the edit with show.cut'))
        at = s['start'] + s['length']
        if not os.path.isdir(s['folder']): N.append(must(f'the frames of shot {s["name"]} are gone ({s["folder"]})', 'render them again; the edit list needs them to put the film together again'))
        seconds = s['length'] / fps
        if seconds < SHOT[0]: N.append(note(f'shot {s["name"]} is held {seconds:.2f} s, hardly long enough to be seen', f'2 to 6 s shows a piece of work'))
        elif seconds > SHOT[1] and not s['loop']: N.append(note(f'shot {s["name"]} is held {seconds:.0f} s', 'cut it shorter unless it is meant to be studied'))
    if at != total: N.append(must(f'the shots end at frame {at} and the edit says {total}', 'make the edit with show.cut'))
    track = e.get('track')
    if e['sounds'] and not track: N.append(must('the edit has sound and no sound track was written', 'write the film with show.write'))
    if track:
        want = int(round(total * track['rate'] / fps))
        if not os.path.isfile(track['file']): N.append(must(f'the sound track is gone ({track["file"]})', 'write the film again'))
        else:
            with wave.open(track['file']) as w: got, rate = w.getnframes(), w.getframerate()
            if rate != track['rate'] or got != want: N.append(must(f'sound and picture differ in length: {got} samples at {rate} where the picture takes {want} at {track["rate"]}', 'write the track with show.mix, which pads and cuts to the sample'))
        for s in track['sounds']:
            name = os.path.basename(s['path'])
            if s['heard'] <= 0: N.append(must(f'the sound {name} is never heard: it starts at sample {s["sample"]} of {want}', 'give it a time inside the film'))
            elif s['heard'] < s['samples'] - max(0, -s['sample']) or s['sample'] < 0: N.append(note(f'the sound {name} is cut: {s["heard"] / rate:.2f} s of {s["samples"] / rate:.2f} s are in the film', 'move it, or make the film longer'))
        if track['peak'] > 1: N.append(should(f'the sound is clipped: its loudest sample is {track["peak"]:.2f} of full', 'lower volume= of the sounds that overlap'))
        elif track['peak'] == 0 and e['sounds']: N.append(should('the sound track is silent', 'check the files and volume='))
    cache = {}
    run = {**e, 'shots': [s for s in e['shots'] if os.path.isdir(s['folder'])]}
    boxes = []
    for i, t in enumerate(e['titles']):
        label = f'title {i} "{(t["text"] or os.path.basename(t["image"] or ""))[:30]}"'
        words, plate, info = show.layout(t, (W, H)); top, right, bottom, left = show.safe_margins((W, H)); x0, y0, x1, y1 = info['ink']
        if x1 <= x0 or y1 <= y0: N.append(must(f'{label} draws nothing', 'give it words that the font has, or a picture with an alpha')); continue
        if info['overflow']: N.append(must(f'{label} does not fit the picture even at its smallest size', 'shorter words, or two titles one after the other'))
        elif info['shrunk']: N.append(note(f'{label} was made smaller to fit', 'fewer words read better'))
        if x0 < left - 1 or y0 < top - 1 or x1 > W - right + 1 or y1 > H - bottom + 1:
            N.append(should(f'{label} reaches outside the safe area: its letters span {x0} to {x1} across and {y0} to {y1} down, and {left:.0f} to {W - right:.0f} and {top:.0f} to {H - bottom:.0f} are safe', 'let show.title place it (position=), with smaller letters or fewer words' + (' and leave out safe=' if t.get('safe') else '')))
        if t['at'] < 0 or t['at'] + t['length'] > total: N.append(should(f'{label} runs on past the film: frames {t["at"]} to {t["at"] + t["length"] - 1} of {total}', 'give at= and length= inside the film'))
        read = max(1.5, len(t['text']) / 12); full = t['length'] - 2 * t['fade']
        shown = max(0, min(total, t['at'] + t['length'] - t['fade']) - max(0, t['at'] + t['fade']))
        if shown / fps < read - 1 / fps: N.append(should(f'{label} stands {shown / fps:.1f} s at full strength and takes about {read:.1f} s to read', 'make length= longer, or say less'))
        for j, (u, other) in enumerate(boxes):
            if u['at'] < t['at'] + t['length'] and t['at'] < u['at'] + u['length'] and other[0] < x1 and x0 < other[2] and other[1] < y1 and y0 < other[3]:
                N.append(should(f'titles {j} and {i} lie over each other while both are on', 'another position=, or one after the other'))
        boxes.append((t, info['ink']))
        span = range(max(0, t['at']), min(total, t['at'] + t['length']))
        solid = [f for f in span if show._fade(t, f) >= .999] or list(span)
        worst, where = 21.0, None
        for f in solid:
            if not any(s['start'] <= f < s['start'] + s['length'] for s in run['shots']): continue
            a = show.picture(run, f, cache)
            if plate is not None: a = show.over(a, plate)
            c = contrast(*_in_palette(a, words)) if str(e.get('film', '')).lower().endswith('.gif') else contrast(a, words)
            if c < worst: worst, where = c, f
        if worst < 3: N.append(must(f'{label} cannot be read on frame {where}: contrast {worst:.1f} to 1 against the picture behind it', 'add box="#000000", or change color= or position='))
        elif worst < 4.5: N.append(should(f'{label} is faint on frame {where}: contrast {worst:.1f} to 1, and text wants 4.5', 'add box="#000000", or change color= or position='))
    return finding.done(N, os.path.basename(edit_path), 'show_check.film', quiet, 'the film has the length its edit says, its titles read and its sound fits')


def _command():
    args = finding.arguments()[0]
    if not args: print('give the .edit.json of a film or the folder of a turntable after --'); sys.exit(2)
    finding.command(*[(lambda a=a: turntable(a)) if os.path.isdir(a) else (lambda a=a: film(a)) for a in args])


if __name__ == '__main__' and '--' in sys.argv: finding.run(_command)
