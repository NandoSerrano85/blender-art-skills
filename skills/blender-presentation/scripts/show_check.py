"""What is wrong with a turntable, a camera move or a film, said as findings (finding.py).

    import show_check
    show_check.turntable('out/turn')                          # the folder show.turntable wrote
    show_check.move(camera, [fox], 1, 72)                     # the keys on the camera, frame by frame, in the open scene
    show_check.film('out/film.webp.edit.json')                     # lengths, sound, titles: safe area, contrast, reading time

    blender -b -P show_check.py -- out/film.webp.edit.json out/turn --json notes.json      # exit code 1 while a must fix stands

turntable() and film() read only files, so they need no scene and no renderer."""
import json, math, os, sys, tempfile, wave
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'show_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
import finding, show, studio
from mathutils.bvhtree import BVHTree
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
    seen = r.get('edge') or [False] * len(r['box'])            # what the pictures show, beside what the points say
    out = [k for k, b in enumerate(r['box']) if b is None or b[0] < 0 or b[1] < 0 or b[2] > 1 or b[3] > 1 or seen[k]]
    if out: N.append(must(f'the subject leaves the picture on frames {_runs(out)}', 'let show.turntable frame it (camera=None), or stand the camera further off'))
    elif r['box'] and max(max(b[2] - b[0], b[3] - b[1]) for b in r['box']) < .35:
        N.append(note('the subject never fills more than a third of the picture', 'a closer camera shows more of it'))
    burnt = [k for k, v in enumerate(r['blown']) if v > BLOWN]
    if burnt: N.append(should(f'up to {max(r["blown"]):.0%} of the subject is white to the top of the file on frames {_runs(burnt)} (view transform {r["view transform"]})',
                              'lower the lamps or the exposure; under Standard a flat white tone that is meant so can stay'))
    if r.get('jump', 0) > .01:
        N.append(should(f'the subject itself does not come back to where it started: at the join {", ".join(r.get("jumping", [])[:3])} jumps by {r["jump"]:.0%} of the subject\'s size', 'make its animation a loop that fits a whole number of times into the turn'))
    if r.get('slides'): N.append(should(f'a pattern slides over the surface: {"; ".join(r["slides"][:3])}, which does not turn', 'give it to subject= too, or use the coordinates of the object itself'))
    if r.get('left'): N.append(should(f'{", ".join(r["left"][:5])} stands inside the subject and does not turn with it', 'give it to subject= too, or hide it from the render (hide_render)'))
    wide = [b[2] - b[0] for b in r['box'] if b is not None]
    if wide and min(wide) < .08 * max(wide): N.append(note('the subject all but vanishes at some frames of the turn: it is flat', 'give it thickness, or show it from the front'))
    if r.get('unmeasured'): N.append(should(f'strand hair on {", ".join(r["unmeasured"][:3])} is not measured, so it may leave the picture unseen', 'look at the frames (show.sheet), and raise margin= if it is cut'))
    dark = [k for k, v in enumerate(r.get('sunk', [])) if v > SUNK]
    if dark: N.append(should(f'up to {max(r["sunk"]):.0%} of the subject is black on frames {_runs(dark)}, so its form is lost there', 'add a fill or a rim from that side (studio.softbox, three_point); a black thing that is meant so can stay'))
    return finding.done(N, os.path.basename(os.path.normpath(folder)), 'show_check.turntable', quiet, 'the turn closes, steps evenly and holds the subject')


def _path(camera, subject, start, end):
    """The camera and the subject frame by frame, as the scene plays them."""
    sc = bpy.context.scene; now = sc.frame_current; out = []
    try:
        for f in range(start, end + 1):
            sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); M = camera.matrix_world.copy(); P = show.surface_points(subject)
            out.append({'f': f, 'at': M.translation.copy(), 'q': M.to_quaternion(), 'box': show.in_frame(camera, P), 'P': P, 'zoom': camera.data.ortho_scale if camera.data.type == 'ORTHO' else 0.0,
                        'focus': camera.data.dof.focus_distance if camera.data.dof.use_dof and not camera.data.dof.focus_object else None})
    finally: sc.frame_set(now)
    return out


def _cast(start, way, far, seen):
    """The first thing that a picture shows along a ray: (object, normal, place), or None. Cutters and what else is hidden from renders are
    passed through."""
    dg = bpy.context.evaluated_depsgraph_get(); gone = 0.0
    for _ in range(40):
        got, place, normal, _, obj, _ = bpy.context.scene.ray_cast(dg, start + way * gone, way, distance=far - gone)
        if not got: return None
        if obj.original.name in seen: return obj.original, normal, place
        gone = (place - start).length + 1e-4
        if gone >= far: return None
    return None


def _hit(a, b, seen):
    """The first thing that a straight line from a to b meets: (object, distance), or None."""
    d = b - a; dist = d.length
    if dist < 1e-9: return None
    got = _cast(a, d / dist, dist, seen)
    return (got[0], (got[2] - a).length) if got else None


def _near(p, radius, seen):
    """A thing within radius of p, or None: rays in 26 directions, so a wall that the path runs along is met as well."""
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                if not (x or y or z): continue
                got = _cast(p, Vector((x, y, z)).normalized(), radius, seen)
                if got: return got[0].name
    return None


def _inside(p, seen):
    """The closed thing that p stands inside, or None: looking up and down, the first faces met are both seen from behind."""
    found = []
    for d in (Vector((0, 0, 1)), Vector((0, 0, -1)), Vector((1, 0, 0))):
        got = _cast(p, d, 1e9, seen)
        if not got or got[1].dot(d) <= 0: return None
        found.append(got[0].name)
    return found[0] if len(set(found)) == 1 else None


def _holds(thing, p):
    """Is p inside this one closed thing, whatever else stands there?"""
    dg = bpy.context.evaluated_depsgraph_get(); tree = BVHTree.FromObject(thing, dg)
    if tree is None: return False
    M = thing.matrix_world.inverted(); q = M @ p
    for d in (Vector((0, 0, 1)), Vector((0, 0, -1)), Vector((1, 0, 0))):
        way = (M.to_3x3() @ d).normalized(); place, normal, _, _ = tree.ray_cast(q, way)
        if place is None or normal.dot(way) <= 0: return False
    return True


_materials, _no_surface = show._materials, show._no_surface


def _glass(o):
    for m in _materials(o):
        for n in m.node_tree.nodes:
            if n.type in ('BSDF_GLASS', 'BSDF_TRANSPARENT'): return True
            if n.type == 'BSDF_PRINCIPLED' and (n.inputs['Transmission Weight'].default_value > .5 or (n.inputs['Alpha'].default_value < .5 and not n.inputs['Alpha'].is_linked)): return True
    return False


def move(camera, subject=None, start=1, end=None, floor=None, roll=0.0, quiet=False):
    """Looks at the keys of a camera frame by frame: starts and ends at rest, no jolt between, never under the floor (a height; default the
    foot of the subject), never through a wall or the subject, the subject in the picture, focus on it, the horizon level (roll= the lean
    that is meant, in degrees)."""
    with show._as_rendered(): return _move(camera, subject, start, end, floor, roll, quiet)


def _move(camera, subject, start, end, floor, roll, quiet):
    sc = bpy.context.scene; end = sc.frame_end if end is None else end; subject = show._family(show._shown(subject))
    if end - start < 2: raise ValueError('move: a move needs at least 3 frames')
    N = []; path = _path(camera, subject, start, end); mine = {o.name for o in subject}
    at = np.array([tuple(p['at']) for p in path]); view = np.array([tuple(p['q'] @ Vector((0, 0, -1))) for p in path])
    pts = np.array([tuple(v) for v in path[0]['P']]); size = float(np.linalg.norm(pts.max(0) - pts.min(0))) or 1.0
    moving = False
    zoom = np.array([p['zoom'] for p in path])[:, None]
    for what, x, tiny in (('moves', at, size * .001), ('turns', view, .001), ('zooms', zoom, .001)):
        d = np.diff(x, axis=0); step = np.linalg.norm(d, axis=1); top = step.max()
        if step.sum() < tiny: continue
        moving = True
        if len(x) < 6: continue                             # three to five frames cannot ease: there is nothing to judge
        for where, v, word in (('start', step[0], 'starts'), ('end', step[-1], 'stops')):
            if v > .35 * top: N.append(should(f'the camera {word} at a jolt: it {what} at {v / top:.0%} of its fastest on the {where} frames', 'ease in and out (show.move does), or begin the move earlier than the shot'))
        jolt = np.abs(np.diff(step, 2)); line = max(.25, 100 / len(x) ** 2) * top          # the speed: an arc turns all the way and is no jerk
        kink = [k for k in range(len(d) - 1) if min(step[k], step[k + 1]) > .35 * top and float(d[k] @ d[k + 1]) < .7 * step[k] * step[k + 1]]
        if jolt.max() > line or kink:
            f = path[kink[0] + 1 if kink else int(jolt.argmax()) + 1]['f']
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
    rendered = studio.shown(); seen = {n for n in rendered if sc.objects[n].visible_camera and not _no_surface(sc.objects[n])}; glass = []
    try:
        for a, b in zip(path, path[1:]):
            sc.frame_set(b['f'])
            hit = _hit(a['at'], b['at'], seen)
            if hit: through.append((b['f'], hit[0].name))
        for p in path:
            sc.frame_set(p['f'])
            P = p['P']; mid = sum(P, Vector()) / len(P)
            thing = _inside(p['at'], seen)
            if thing and thing not in mine and _holds(sc.objects[thing], mid): thing = None          # a room, or a fog round the scene
            near = _near(p['at'], radius, seen)
            if near: close.append((p['f'], near))
            if thing: inside.append((p['f'], thing))
            hit = _hit(p['at'], mid, seen)
            if hit and hit[0].name not in mine and hit[1] < (mid - p['at']).length - size * .5: (glass if _glass(hit[0]) else between).append((p['f'], hit[0].name))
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
    if glass: N.append(note(f'the subject is seen through {glass[0][1]} on frames {_runs([f for f, _ in glass])}', 'no fault if that is meant; a pane that should not show can have its camera ray visibility off'))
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


def _sound_track(path):
    """Has the MP4 a sound track? Asked before aud is: on Blender 5.0 aud ends the whole program on a file without one."""
    with open(path, 'rb') as f: data = f.read()
    i = data.find(b'hdlr')
    while i >= 0:
        if data[i + 12:i + 16] == b'soun': return True
        i = data.find(b'hdlr', i + 4)
    return False


def _opened(path, fps, sound, at):
    """What the film file holds: {'seconds', 'size', 'pictures': {frame number: pixels 0..255} for the frames asked}, and for an MP4 also
    'frames', 'fps', 'heard' (seconds of sound) and 'loudest'."""
    if not path.lower().endswith('.mp4'):
        from PIL import Image
        with Image.open(path) as im:
            ms = 0.0; pictures = {}; todo = sorted(at)
            for k in range(getattr(im, 'n_frames', 1)):
                im.seek(k); im.load(); ms += im.info.get('duration', 0)
                while todo and (todo[0] + .5) * 1000 / fps < ms: pictures[todo.pop(0)] = np.asarray(im.convert('RGBA'), np.float32).copy()
            return {'seconds': ms / 1000, 'size': list(im.size), 'pictures': pictures}
    sc = bpy.data.scenes.new('film check'); sounds = set(bpy.data.sounds); window = bpy.context.window; was = window.scene if window else None
    try:
        if window: window.scene = sc
        sc.render.fps = max(1, round(fps)); sc.render.fps_base = sc.render.fps / fps
        movie = sc.sequence_editor_create().strips.new_movie('m', path, 1, 1); el = movie.elements[0]
        got = {'frames': movie.frame_final_duration, 'size': [el.orig_width, el.orig_height], 'fps': el.orig_fps, 'pictures': {}}
        r = sc.render; r.resolution_x, r.resolution_y = got['size']; r.resolution_percentage = 100; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
        r.image_settings.file_format = 'PNG'; r.use_sequencer = True
        with tempfile.TemporaryDirectory() as d:
            for f in at:
                if f >= got['frames']: continue
                sc.frame_set(1 + f); r.filepath = os.path.join(d, f'{f}.png'); bpy.ops.render.render(write_still=True, scene=sc.name)
                got['pictures'][f] = show._load(r.filepath)
    finally:
        if window: window.scene = was
        bpy.data.scenes.remove(sc)
        for x in set(bpy.data.sounds) - sounds: bpy.data.sounds.remove(x)
    if sound and not _sound_track(path): got['heard'] = 0.0
    elif sound:
        import aud
        try:
            data = aud.Sound(path).data(); got['heard'] = len(data) / aud.Sound(path).specs[0]; got['loudest'] = float(np.abs(data).max()) if len(data) else 0.0
        except Exception: got['heard'] = 0.0
    return got


def _film_file(e, N):
    """Is the film that the edit list names there, and does it hold what the list says?"""
    path = e.get('film'); total, fps = e['length'], e['fps']; W, H = e['size']
    if not path or not os.path.isfile(path): N.append(must(f'the film is gone ({path})', 'write it again with show.write')); return
    at = sorted({0, total // 4, total // 2, 3 * total // 4, total - 1})
    try: got = _opened(path, fps, bool(e.get('track')), at)
    except Exception as x: N.append(must(f'the film cannot be opened ({str(x)[:80]})', 'write it again with show.write')); return
    mp4 = path.lower().endswith('.mp4'); want = [W + W % 2, H + H % 2] if mp4 else [W, H]
    if got['size'] != want: N.append(must(f'the film is {got["size"][0]} x {got["size"][1]} and the edit says {W} x {H}', 'write the film again'))
    if mp4:
        if got['frames'] != total: N.append(must(f'the film holds {got["frames"]} frames and the edit says {total}', 'write the film again'))
        if abs(got['fps'] - fps) > .01: N.append(must(f'the film plays at {got["fps"]:.3f} pictures a second and the edit says {fps}', 'write the film again'))
        if 'heard' in got and got['heard'] < total / fps - .05: N.append(must(f'the film has {got["heard"]:.2f} s of sound for {total / fps:.2f} s of picture', 'write the film again'))
    if mp4 and (e.get('track') or {}).get('peak', 0) > .01 and got.get('loudest', 1.0) < .001: N.append(must('the film\'s sound is silent and the sound track is not', 'write the film again'))
    wrong = []
    def flat(x): return x[..., :3] * (x[..., 3:] / 255 if x.shape[-1] == 4 and not mp4 else 1)
    meant = {f: flat(show._load(p)) for f, p in ((f, os.path.join(e.get('frames') or '', f'f{f:05d}.png')) for f in at) if os.path.isfile(p)}
    for f, shown in got.get('pictures', {}).items():
        if f not in meant: continue
        a = meant[f]; b = flat(shown[:H, :W])
        if b.shape != a.shape: continue
        off = np.abs(a - b).mean() > 20
        for other in meant.values():                        # a small thing on a plain ground: only where two pictures differ
            where = np.abs(a - other).max(-1) > 40
            if where.sum() >= 20 and np.abs(b - other)[where].mean() < np.abs(b - a)[where].mean(): off = True
        if off: wrong.append(f)
    if wrong: N.append(must(f'the film\'s pictures are not the ones of the edit (frames {_runs(wrong)})', 'write the film again with show.write'))
    if not mp4 and abs(got['seconds'] - total / fps) > max(.012, .5 / fps): N.append(must(f'the film lasts {got["seconds"]:.2f} s and the edit says {total / fps:.2f} s', 'write the film again'))


def film(edit_path, quiet=False):
    """The film that show.write made: as many frames as the edit says, sound as long as the picture to the sample, titles inside the safe
    area, readable against every frame they stand on, and long enough to read. Reads the edit file and what lies beside it."""
    e = show.load_edit(edit_path); N = []; W, H = e['size']; fps, total = e['fps'], e['length']
    frames = [os.path.join(e.get('frames') or '', f'f{f:05d}.png') for f in range(total)]
    gone = [f for f, p in enumerate(frames) if not os.path.isfile(p)]
    extra = [n for n in os.listdir(e['frames']) if n.startswith('f') and n.endswith('.png') and n[1:-4].isdigit() and int(n[1:-4]) >= total] if e.get('frames') and os.path.isdir(e['frames']) else []
    _film_file(e, N)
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
            if a.shape[-1] == 4:                            # over what the film is laid on, or, where it stays transparent, over white and over black
                grounds = [show._rgb(e['background'])] if e.get('background') else [np.full(3, 255.0, np.float32), np.zeros(3, np.float32)]
                pictures = [show.over(np.broadcast_to(g, a.shape[:2] + (3,)), a) for g in grounds]
            else: pictures = [a]
            for a in pictures:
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
