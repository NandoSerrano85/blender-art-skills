"""blender-presentation: turntables, camera moves, the edit, titles and sound. No case needs ffmpeg or a graphics context: pictures are
Cycles at one sample, or painted here, and the checks read frame folders and the edit list."""
SECONDS = 115
import contextlib, io, json, math, os, shutil, subprocess, sys, wave

from harness import case, expect, flagged, main, metric, near, out, reset, use

use('blender-presentation')
import bpy
import numpy as np
from mathutils import Matrix, Vector
import show, show_check, studio, joining


# ------------------------------------------------------------------ what the cases are made of
def fresh(name):
    d = out(name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    return d


def box(name, size, at, colour=(.5, .2, .1)):
    me = bpy.data.meshes.new(name); x, y, z = (s / 2 for s in size)
    v = [(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at
    m = bpy.data.materials.new(name); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (*colour, 1)
    me.materials.append(m); bpy.context.view_layer.update()
    return o


def quick():
    """Cycles, one sample, no denoiser: a picture in a second on any machine."""
    sc = studio.settings('draft'); sc.cycles.samples = 1; sc.cycles.use_denoising = False
    return sc


def plank(at=(5, 2, .15)):
    """A long thing far off its origin, with a tall part at one end: what a framing on the resting shape gets wrong."""
    return [box('plank', (3, .4, .3), at), box('post', (.3, .3, 1.4), (at[0] + 1.2, at[1], at[2] + .85), (.1, .3, .6))]


def turned(folder='turn', objs=None, frames=8, **kw):
    objs = objs or plank(); quick()
    return show.turntable(objs, fresh(folder), frames=frames, size=(160, 120), **kw)


def flat(folder, colour, count=12, size=(160, 90), paint=None):
    """A folder of frames of one colour (0..255), or painted by paint(frame) -> (rows, columns, 3)."""
    d = fresh(folder)
    for i in range(count):
        a = paint(i) if paint else np.full((size[1], size[0], 3), colour, np.float32)
        show._save(a, os.path.join(d, f'{i:04d}.png'))
    return d


def tone(path, seconds, rate=48000, level=.5, channels=1):
    """A tone written by Python: a cosine, so its first sample is already loud."""
    t = np.arange(int(round(seconds * rate))) / rate; a = (np.cos(2 * math.pi * 440 * t) * level * 32767).astype('<i2')
    with wave.open(path, 'wb') as w: w.setnchannels(channels); w.setsampwidth(2); w.setframerate(rate); w.writeframes(np.repeat(a, channels).tobytes())
    return path


def samples(path):
    with wave.open(path) as w: return np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()), w.getframerate()


def subject_and_camera(dof=False):
    objs = plank((0, 0, .15)); cam = studio.camera(objs, azimuth=30, elevation=15, size=(320, 240))
    cam.data.dof.use_dof = dof
    return objs, cam


def serious(notes): return [n for n in notes if n.severity != 'note']


def scene_as_found():
    sc = bpy.context.scene
    return (sorted(o.name for o in bpy.data.objects), sorted(w.name for w in bpy.data.worlds), len(bpy.data.meshes), len(bpy.data.materials), len(bpy.data.lights), len(bpy.data.cameras), len(bpy.data.actions),
            sc.camera, sc.world, sc.frame_start, sc.frame_end, sc.frame_current, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath,
            [(o.name, o.parent, [round(v, 6) for row in o.matrix_world for v in row]) for o in sorted(sc.objects, key=lambda o: o.name)])


# ------------------------------------------------------------------ turntable
@case('a turntable turns the subject once in equal steps, holds a long one off its origin in every frame, and leaves the scene as it was')
def _():
    objs = plank(); quick(); before = scene_as_found()
    r = show.turntable(objs, fresh('turn'), frames=8, size=(160, 120))
    expect(scene_as_found() == before, f'the turntable left the scene changed:\n{before}\n{scene_as_found()}')
    expect(r['angles'] == [45.0 * k for k in range(8)], f'8 frames are 8 steps of 45 degrees, and not the ninth: {r["angles"]}')
    expect(all(b[0] > 0 and b[1] > 0 and b[2] < 1 and b[3] < 1 for b in r['box']), f'the subject leaves the picture: {r["box"]}')
    expect(max(b[2] - b[0] for b in r['box']) > .7, f'the camera stands needlessly far off: {r["box"]}')
    expect(r['lamps'][0] and all(l == r['lamps'][0] for l in r['lamps']), 'the lamps turned, or there were none')
    a, b = (show._load(os.path.join(out('turn'), f'{k:04d}.png')) for k in (0, 2))
    expect(np.abs(a - b).mean() > 2, 'the pictures a quarter turn apart are the same: nothing turned')
    got = show_check.turntable(out('turn'), quiet=True); expect(not got, f'a sound turntable is faulted: {got}')
    metric('turntable: widest share of the picture', max(b[2] - b[0] for b in r['box']), better=None)


@case('a turntable frames a tall thing, and a thing far from its origin, inside the picture')
def _():
    r = turned('tall', [box('mast', (.2, .2, 6), (-40, 30, 3))])
    expect(all(0 < b[1] and b[3] < 1 and b[3] - b[1] > .6 for b in r['box']), f'a tall thing: {r["box"]}')
    expect(all(abs((b[0] + b[2]) / 2 - .5) < .1 for b in r['box']), f'the axis does not go through the thing: {r["box"]}')


@case('a turntable turns a rig and the mesh it bends as one, and puts both back')
def _():
    objs = plank((1, 1, .15)); body = objs[0]; arm = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(arm)
    body.modifiers.new('bend', 'ARMATURE').object = arm
    expect({o.name for o in show._turning([body])[0]} == {'plank', 'rig'}, 'the rig that only a modifier names was left behind')
    objs[1].parent = arm
    expect({o.name for o in show._turning(objs)[0]} == {'plank', 'rig'}, f'what is turned: {[o.name for o in show._turning(objs)[0]]}')
    before = scene_as_found(); turned('rig', objs); expect(objs[1].parent == arm and body.parent is None, 'a parent was not put back')
    expect(scene_as_found()[-1] == before[-1], 'an object did not go back to its place')


@case('a turntable that fails half way leaves the scene as it was')
def _():
    objs = plank(); quick(); before = scene_as_found(); keep = show._tones
    def boom(*a):
        raise RuntimeError('half way')
    show._tones = boom
    try:
        try: show.turntable(objs, fresh('turn'), frames=4, size=(80, 60)); failed = False
        except RuntimeError: failed = True
    finally: show._tones = keep
    expect(failed, 'the failure was swallowed')
    expect(scene_as_found() == before, f'after a failure the scene is changed:\n{before}\n{scene_as_found()}')


@case('a turntable refuses a folder that holds frames of something else, and removes only its own of an earlier turn')
def _():
    objs = plank(); quick(); d = flat('mine', 128, count=2)
    try: show.turntable(objs, d, frames=4, size=(80, 60)); refused = False
    except ValueError: refused = True
    expect(refused and len(os.listdir(d)) == 2, 'frames that no turntable wrote were removed or written over')
    d = fresh('turn'); show.turntable(objs, d, frames=6, size=(80, 60)); show.turntable(objs, d, frames=4, size=(80, 60))
    expect(sorted(f for f in os.listdir(d) if f.endswith('.png')) == [f'{k:04d}.png' for k in range(4)], f'left-overs of the longer turn: {os.listdir(d)}')


@case('turntable check: a doubled frame, unequal steps, lamps that move, a subject out of the picture and missing frames are found')
def _():
    turned('turn', frames=8); good = json.load(open(os.path.join(out('turn'), 'turntable.json')))
    def with_(change, files=()):
        d = fresh('broken'); shutil.copytree(out('turn'), d, dirs_exist_ok=True); r = json.loads(json.dumps(good)); change(r)
        for a, b in files: shutil.copyfile(os.path.join(d, a), os.path.join(d, b))
        with open(os.path.join(d, 'turntable.json'), 'w') as f: json.dump(r, f)
        return show_check.turntable(d, quiet=True)
    def doubled(r): r['angles'] = [360 / 7 * k % 360 for k in range(8)]
    expect(flagged(with_(doubled), 'first one again'), 'eight frames over 360 degrees with both ends was not found')
    expect(flagged(with_(lambda r: None, files=[('0000.png', '0007.png')]), 'first one over again'), 'a picture copied over the last was not found')
    def uneven(r): r['angles'][3] += 9
    expect(flagged(with_(uneven), 'not equal', 'after frame'), 'one step of 54 degrees was not found')
    def lamp(r): name = sorted(r['lamps'][5])[0]; r['lamps'][5][name][3] += .5
    expect(flagged(with_(lamp), 'lamps move'), 'a lamp that moved was not found')
    def outside(r): r['box'][2][2] = 1.04; r['box'][3] = None
    expect(flagged(with_(outside), 'leaves the picture', '2 to 3'), 'a subject outside the picture was not found')
    expect(flagged(with_(lambda r: r.update(box=[[.45, .45, .55, .55]] * 8)), 'third of the picture'), 'a speck of a subject was not noted')
    os.remove(os.path.join(fresh('broken2'), '..', 'broken', '0004.png')) if os.path.isfile(os.path.join(out('broken'), '0004.png')) else None
    expect(flagged(show_check.turntable(out('broken'), quiet=True), 'should have 8 frames and has 7'), 'a missing frame was not found')


@case('a lamp that hangs on the subject turns with it, and the turntable check says so')
def _():
    objs = plank(); lamp = bpy.data.objects.new('head lamp', bpy.data.lights.new('head lamp', 'POINT')); bpy.context.scene.collection.objects.link(lamp)
    lamp.data.energy = 200; lamp.location = (6, 1, 2); bpy.context.view_layer.update(); lamp.parent = objs[0]; lamp.matrix_parent_inverse = objs[0].matrix_world.inverted()
    turned('lamp', objs, frames=4)
    expect(flagged(show_check.turntable(out('lamp'), quiet=True), 'head lamp', 'lamps move'), 'a lamp turning with the subject was not found')


@case('over-exposure is measured under Standard and under AgX: a strong lamp burns out the first and not the second')
def _():
    shares = {}
    for view in ('Standard', 'AgX'):
        for name, power in (('soft', 1.5), ('hard', 12.0)):
            reset(); o = box('white', (1, 1, 1), (0, 0, .5), (.9, .9, .9)); sc = quick(); sc.view_settings.view_transform = view; sc.view_settings.look = 'None'
            studio.sun(20, 30, power)
            r = show.turntable([o], fresh(f'{view}_{name}'), frames=4, size=(120, 120))
            shares[view, name] = max(r['blown']); got = show_check.turntable(out(f'{view}_{name}'), quiet=True)
            expect(flagged(got, 'white to the top', view) == (shares[view, name] > .02), f'{view} {name}: share {shares[view, name]}, findings {got}')
    expect(shares['Standard', 'hard'] > .2 and shares['AgX', 'hard'] < .02 and shares['Standard', 'soft'] < .02, f'shares burnt out: {shares}')
    metric('turntable: burnt out under a strong sun, Standard', shares['Standard', 'hard'], better=None)


# ------------------------------------------------------------------ camera moves
@case('the ease rests at both ends: speed and acceleration are nothing there, and the speed peaks at 1.875 times the average')
def _():
    h = 1e-3; v = lambda u: (show.ease(u + h) - show.ease(u - h)) / (2 * h); a = lambda u: (v(u + h) - v(u - h)) / (2 * h)
    expect(show.ease(0) == 0 and show.ease(1) == 1 and abs(v(0)) < 1e-4 and abs(v(1)) < 1e-4 and abs(a(.002)) < .2 and abs(a(.998)) < .2, 'the ease does not rest at its ends')
    near(v(.5), 1.875, .01, 'the peak speed')


@case('every move starts and ends at rest, without a jolt, level, with the subject in the picture and the focus on it')
def _():
    for kind in show.MOVES:
        reset(); objs, cam = subject_and_camera(dof=True)
        show.move(cam, kind, 1, 48, subject=objs)
        got = serious(show_check.move(cam, objs, 1, 48, quiet=True)); expect(not got, f'{kind}: {got}')
        sc = bpy.context.scene; sc.frame_set(1); a = cam.matrix_world.translation.copy(); sc.frame_set(48); b = cam.matrix_world.translation.copy()
        expect((a - b).length > .05, f'{kind}: the camera did not move')
        expect(cam.data.dof.focus_object is None and cam.data.animation_data.action, f'{kind}: the focus was not keyed')


@case('a push ends nearer than it starts, a pull the other way, a crane rises, an orbit swings by its degrees')
def _():
    objs, cam = subject_and_camera(); base = cam.location.copy(); look = Vector((0, 0, .775)); sc = bpy.context.scene
    def ends(kind, **kw):
        cam.animation_data_clear(); cam.location = base; bpy.context.view_layer.update()
        show.move(cam, kind, 1, 24, subject=objs, **kw); got = []
        for f in (1, 24): sc.frame_set(f); got.append(cam.matrix_world.translation - look)
        return got
    a, b = ends('push'); expect(a.length > b.length * 1.2, f'push: {a.length:.2f} to {b.length:.2f}')
    a, b = ends('pull'); expect(b.length > a.length * 1.2, f'pull: {a.length:.2f} to {b.length:.2f}')
    a, b = ends('crane', amount=10); expect(b.z > a.z + .2, f'crane: {a.z:.2f} to {b.z:.2f}')
    a, b = ends('orbit', amount=40); near(math.degrees(a.xy.angle(b.xy)), 40, 1, 'the arc of the orbit')


@case('a crane that would start under the floor rises less, and keeps one smooth path')
def _():
    objs, cam = subject_and_camera(); show.move(cam, 'crane', 1, 48, subject=objs, amount=70)
    sc = bpy.context.scene; sc.frame_set(1); expect(cam.matrix_world.translation.z >= -1e-6, f'starts under the floor at {cam.matrix_world.translation.z:.3f}')
    got = serious(show_check.move(cam, objs, 1, 48, quiet=True)); expect(not got, f'{got}')


@case('a second move keeps the first in a clip, and a camera on a parent or a constraint is refused')
def _():
    objs, cam = subject_and_camera(); show.move(cam, 'push', 1, 24, subject=objs); show.move(cam, 'orbit', 1, 24, subject=objs)
    expect(any('push' in t.name for t in cam.animation_data.nla_tracks), 'the keys of the first move are gone')
    cam.parent = objs[0]
    for bad in (dict(kind='orbit', start=1, end=24), dict(kind='spin', start=1, end=24), dict(kind='push', start=1, end=2)):
        try: show.move(cam, subject=objs, **bad); refused = False
        except ValueError: refused = True
        expect(refused, f'accepted: {bad}')


def keyed(cam, places, aim=(0, 0, .6), roll=None):
    """Keys of our own making, straight lines between frames: a fault to order."""
    cam.animation_data_clear(); cam.rotation_mode = 'XYZ'; cam.data.lens, cam.data.shift_x, cam.data.shift_y = 40, 0, 0; locs, rots = {}, {}
    for f, p in places.items():
        q = (Vector(aim) - Vector(p)).to_track_quat('-Z', 'Y'); e = q.to_euler()
        if roll: e = (q.to_matrix() @ __import__('mathutils').Matrix.Rotation(math.radians(roll), 3, 'Z')).to_euler()
        locs[f], rots[f] = tuple(p), tuple(e)
    show._keys(cam, 'location', locs); show._keys(cam, 'rotation_euler', rots)


def line(a, b, n=24, how=lambda u: u):
    return {f: Vector(a).lerp(Vector(b), how((f - 1) / (n - 1))) for f in range(1, n + 1)}


@case('move check: a jolt at the ends, a jerk in the middle, a leaning horizon and a subject out of the picture are found')
def _():
    objs, cam = subject_and_camera(); a, b = (-3, -9, 3), (3, -9, 3)
    keyed(cam, line(a, b, how=show.ease)); got = serious(show_check.move(cam, objs, 1, 24, quiet=True)); expect(not got, f'a sound move is faulted: {got}')
    keyed(cam, line(a, b)); got = show_check.move(cam, objs, 1, 24, quiet=True)
    expect(flagged(got, 'starts at a jolt') and flagged(got, 'stops at a jolt'), f'straight keys start and stop at full speed: {got}')
    keyed(cam, line(a, b, how=lambda u: show.ease(2 * u) / 2 if u < .5 else .5 + show.ease(2 * u - 1) / 2 if u < .75 else 1.0))
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'jerk'), 'a move that stops dead in the middle was not found')
    keyed(cam, line(a, b, how=show.ease), roll=8); expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'horizon leans 8'), 'a lean of 8 degrees was not found')
    got = show_check.move(cam, objs, 1, 24, roll=8, quiet=True); expect(not flagged(got, 'horizon'), f'a lean that is meant is still faulted: {got}')
    keyed(cam, line(a, b, how=show.ease), aim=(6, 0, .6)); got = show_check.move(cam, objs, 1, 24, quiet=True)
    expect(any(n.severity == 'must fix' and 'leaves the picture' in n for n in got), f'a camera aimed past the subject: {got}')
    keyed(cam, line(a, a)); expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'does not move'), 'a still camera is not noted')


@case('move check: under the floor, through a wall, through the subject, inside a thing and something in the way are found')
def _():
    objs, cam = subject_and_camera()
    keyed(cam, line((0, -9, 3), (0, -9, -1), how=show.ease))
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'under the floor'), 'a camera that sinks under the floor')
    keyed(cam, line((-4, -9, 2), (4, -9, 2), how=show.ease)); wall = box('wall', (.2, 3, 6), (0, -9, 2))
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'passes through wall'), 'a move through a wall')
    wall.location = (0, -4.5, 1)                            # now beside the path, and between camera and subject
    wall.scale = (10, .1, 1); bpy.context.view_layer.update()
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'wall stands between'), 'a wall in front of the subject')
    bpy.data.objects.remove(wall); room = box('crate', (2, 2, 2), (0, -9, 2)); keyed(cam, line((-.3, -9, 2), (.3, -9, 2), how=show.ease))
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'stands inside crate'), 'a camera inside a closed thing')
    bpy.data.objects.remove(room); keyed(cam, line((-6, 0, .15), (6, 0, .15), how=show.ease), aim=(0, 0, .15))
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'passes through the subject'), 'a move through the subject')


@case('move check: depth of field with the focus off the subject is found')
def _():
    objs, cam = subject_and_camera(dof=True); keyed(cam, line((-3, -9, 3), (3, -9, 3), how=show.ease)); cam.data.dof.focus_distance = 2.0
    expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'focus is not on the subject'), 'a focus at 2 m on a subject 9 m off')
    cam.data.dof.focus_distance = 9.5
    got = show_check.move(cam, objs, 1, 24, quiet=True); expect(not flagged(got, 'focus'), f'a sound focus is faulted: {got}')


# ------------------------------------------------------------------ the edit
@case('cut and write: shots follow one another, a loop starts again, a cross-fade takes its share, and the edit file carries it all')
def _():
    red, blue = flat('red', (200, 40, 40), 6), flat('blue', (40, 40, 200), 30)
    e = show.cut([{'folder': red, 'loop': True, 'length': 20}, {'folder': blue, 'cross': 4, 'first': 2, 'length': 24}], fps=24)
    expect(e['length'] == 40 and [s['start'] for s in e['shots']] == [0, 16], f'20 + 24 - 4 = 40: {e["length"]} {e["shots"]}')
    three = show.cut([{'folder': flat('three', (9, 9, 9), 3), 'loop': True, 'length': 7}])['shots'][0]
    got = [os.path.basename(show._frame_of(three, f)) for f in range(7)]
    expect(got == [f'{k % 3:04d}.png' for k in range(7)], f'three frames in a loop of seven: {got}')
    p = show.write(e, os.path.join(fresh('film'), 'film.webp')); d = show.load_edit(p)
    frames = sorted(os.listdir(d['frames'])); expect(len(frames) == 40 and os.path.getsize(d['film']) > 100, f'{len(frames)} frames')
    px = lambda f: [int(round(v)) for v in show._load(os.path.join(d['frames'], f'f{f:05d}.png'))[45, 80, :3]]
    expect(px(0) == [200, 40, 40] and px(16) == [200, 40, 40] and px(39) == [40, 40, 200], f'the colours are changed: {px(0)} {px(16)} {px(39)}')
    expect(px(18) == [120, 40, 120], f'half way through the fade: {px(18)}')
    raw = json.load(open(p)); expect(raw['shots'][0]['folder'] == '../red' and raw['frames'] == 'film.webp.frames', f'paths relative to the edit file: {raw["shots"][0]["folder"]}, {raw["frames"]}')
    got = serious(show_check.film(p, quiet=True)); expect(not got, f'a sound film is faulted: {got}')
    from PIL import Image
    im = Image.open(d['film']); expect(getattr(im, 'n_frames', 1) > 1, 'the film does not move')


@case('cut refuses what cannot be put together: no frames, a gap in the numbers, two sizes, a length or a fade that does not fit', needs='pillow')
def _():
    a, b = flat('a', 100, 6), flat('b', 100, 6, size=(90, 90)); g = flat('gap', 100, 5); os.remove(os.path.join(g, '0002.png'))
    for shots in ([], [fresh('empty')], [g], [a, b], [{'folder': a, 'length': 9}], [{'folder': a, 'first': 6}], [{'folder': a, 'cross': 2}], [a, {'folder': a, 'cross': 6}], [{'folder': a, 'speed': 2}]):
        try: show.cut(shots); refused = False
        except ValueError: refused = True
        expect(refused, f'accepted: {shots}')
    for dst in ('film.avi', 'film'):
        try: show.write(show.cut([a]), os.path.join(fresh('film'), dst)); refused = False
        except ValueError: refused = True
        expect(refused, f'wrote {dst}')


@case('an MP4 is written without the ffmpeg program, by Blender: read back, its length, size, sound and colour are right', needs='pillow')
def _():
    a = flat('a', (200, 90, 40), 12); t = tone(os.path.join(fresh('snd'), 't.wav'), .5); e = show.cut([a], sounds=[show.sound(t)]); d = fresh('film')
    keep = shutil.which; scenes = len(bpy.data.scenes), len(bpy.data.images), bpy.context.scene.name
    try:
        shutil.which = lambda name: None
        show.write(e, os.path.join(d, 'film.mp4'))
    finally: shutil.which = keep
    expect((len(bpy.data.scenes), len(bpy.data.images), bpy.context.scene.name) == scenes, 'writing the film left something behind in the file')
    path = os.path.join(d, 'film.mp4'); sc = bpy.data.scenes.new('read'); ed = sc.sequence_editor_create()
    movie = ed.strips.new_movie('m', path, 1, 1); el = movie.elements[0]
    expect((movie.frame_final_duration, el.orig_width, el.orig_height) == (12, 160, 90), f'{movie.frame_final_duration} frames of {el.orig_width} x {el.orig_height}')
    r = sc.render; r.resolution_x, r.resolution_y = 160, 90; sc.view_settings.view_transform = 'Standard'; r.image_settings.file_format = 'PNG'; r.filepath = os.path.join(d, 'back.png')
    window = bpy.context.window; before = window.scene; window.scene = sc
    try: sc.frame_set(6); bpy.ops.render.render(write_still=True)
    finally: window.scene = before; bpy.data.scenes.remove(sc)
    colour = show._load(os.path.join(d, 'back.png'))[45, 80, :3]
    expect(np.abs(colour - (200, 90, 40)).max() <= 4, f'the flat frame came back as {colour}')
    import aud
    heard = np.array(aud.Sound(path).data())
    expect(24000 <= len(heard) <= 24000 + 4096 and .4 < np.abs(heard).max() < .65, f'sound: {len(heard)} samples, loudest {np.abs(heard).max():.2f}')


@case('with the ffmpeg program, it gets the frames and the sound', needs='pillow')
def _():
    import subprocess
    a = flat('a', 100, 12); t = tone(os.path.join(fresh('snd'), 't.wav'), .2); e = show.cut([a], sounds=[show.sound(t)]); d = fresh('film')
    keep = shutil.which, subprocess.run; calls = []
    try:
        shutil.which = lambda name: '/usr/bin/ffmpeg'
        subprocess.run = lambda args, **k: (calls.append(args), open(args[-1], 'wb').write(b'made'))
        show.write(e, os.path.join(d, 'film.mp4'))
    finally: shutil.which, subprocess.run = keep
    expect(calls and any(a.endswith('track.wav') for a in calls[0]) and 'apad' in calls[0] and calls[0][calls[0].index('-frames:v') + 1] == '12' and 'bt709' in calls[0] and '-shortest' in calls[0] and calls[0][-1].endswith('film.mp4'), f'the sound was not put into the MP4: {calls}')
    expect(bytes_of(os.path.join(d, 'film.mp4')) == b'made' and os.path.isfile(os.path.join(d, 'film.mp4.wav')), 'what was made did not reach its place')


# ------------------------------------------------------------------ sound
@case('sound is as long as the picture to the sample, and lands on the sample asked for, at any rate it comes in')
def _():
    d = fresh('snd'); t = tone(os.path.join(d, 't.wav'), .25); slow = tone(os.path.join(d, 'slow.wav'), .5, rate=44100, channels=2)
    facts = show.mix([show.sound(t, sample=12345)], 24, 24, os.path.join(d, 'mix.wav')); a, rate = samples(facts['file'])
    loud = np.nonzero(np.abs(a[:, 0]) > 1000)[0]
    expect(rate == 48000 and len(a) == 48000 and loud[0] == 12345 and loud[-1] == 12345 + 12000 - 1, f'{len(a)} samples at {rate}, heard {loud[0]} to {loud[-1]}')
    facts = show.mix([show.sound(slow, at=.5)], 48, 24, os.path.join(d, 'mix.wav')); a, _ = samples(facts['file']); loud = np.nonzero(np.abs(a[:, 1]) > 200)[0]
    expect(len(a) == 96000 and abs(int(loud[0]) - 24000) <= 2 and facts['sounds'][0]['samples'] == 24000, f'a 44100 sound: starts at {loud[0]}, {facts["sounds"][0]["samples"]} samples')
    facts = show.mix([], 100, 30000 / 1001, os.path.join(d, 'mix.wav')); expect(facts['samples'] == round(100 * 48000 * 1001 / 30000), f'at 29.97 a second: {facts["samples"]}')
    facts = show.mix([show.sound(t, sample=-6000)], 24, 24, os.path.join(d, 'mix.wav')); expect(facts['sounds'][0]['heard'] == 6000, f'a sound that starts before the film: {facts["sounds"]}')


@case('sound refuses a file that is not there or not a sound')
def _():
    d = fresh('snd'); open(os.path.join(d, 'x.wav'), 'w').write('not a sound')
    for bad in (lambda: show.sound(os.path.join(d, 'none.wav')), lambda: show.mix([show.sound(os.path.join(d, 'x.wav'))], 24, 24, os.path.join(d, 'm.wav'))):
        try: bad(); refused = False
        except ValueError: refused = True
        expect(refused, 'accepted')


def film(shots=None, **kw):
    """A film written from flat frames, and its edit file."""
    shots = shots or [flat('a', (60, 70, 90), 48)]
    return show.write(show.cut(shots, **kw), os.path.join(fresh('film'), 'film.webp'))


def faults(p, change=None):
    if change:
        with open(p) as f: d = json.load(f)
        change(d)
        with open(p, 'w') as f: json.dump(d, f)
    return show_check.film(p, quiet=True)


@case('film check: a track of another length, a sound never heard, one clipped, cut or silent are found', needs='pillow')
def _():
    d = fresh('snd'); t = tone(os.path.join(d, 't.wav'), .5); loud = tone(os.path.join(d, 'l.wav'), .5, level=.8); quiet = tone(os.path.join(d, 'q.wav'), .5, level=0)
    p = film(sounds=[show.sound(t)]); expect(not serious(faults(p)), f'{faults(p)}')
    with wave.open(p.replace('.edit.json', '.wav'), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(bytes(4 * 95999))
    expect(flagged(faults(p), 'differ in length', '95999', '96000'), f'one sample short: {faults(p)}')
    os.remove(p.replace('.edit.json', '.wav')); expect(flagged(faults(p), 'sound track is gone'), 'a missing track')
    expect(flagged(faults(film(sounds=[show.sound(t, at=9)])), 'never heard'), 'a sound after the end')
    expect(flagged(faults(film(sounds=[show.sound(loud), show.sound(loud)])), 'clipped'), 'two loud sounds over each other')
    expect(flagged(faults(film(sounds=[show.sound(t, at=1.75)])), 'is cut'), 'a sound that runs past the end')
    expect(flagged(faults(film(sounds=[show.sound(quiet)])), 'silent'), 'a silent track')
    p = film(sounds=[show.sound(t)]); expect(flagged(faults(p, lambda d: d.pop('track')), 'no sound track'), 'sound without a track')


@case('film check: frames missing, a gap between shots, shots gone and shots too short or long are found', needs='pillow')
def _():
    p = film(); os.remove(os.path.join(os.path.dirname(p), 'film.webp.frames', 'f00007.png'))
    expect(flagged(faults(p), '1 missing'), 'a missing frame')
    def gap(d): d['shots'][0]['start'] = 3
    expect(flagged(faults(film(), gap), 'gap or an overlap'), 'a gap at the start')
    def longer(d): d['length'] = 60
    expect(flagged(faults(film(), longer), 'shots end at frame 48'), 'an edit that says more frames than the shots hold')
    p = film(); shutil.rmtree(show.load_edit(p)['shots'][0]['folder']); expect(flagged(faults(p), 'frames of shot a are gone'), 'a shot folder gone')
    expect(flagged(faults(film([flat('a', 90, 12)])), 'held 0.50 s'), 'a shot of half a second')
    expect(flagged(faults(film([{'folder': flat('a', 90, 4), 'loop': False}, {'folder': flat('b', 90, 4), 'length': 320, 'loop': True}])), 'shot a is held'), 'a short shot beside a loop')


# ------------------------------------------------------------------ titles
LONG = 'A very long title that will not fit on one line of any picture and goes on to say more than a title should'


@case('titles sit inside the safe area at 16:9, 1:1 and 9:16, long ones wrap, and other scripts than Latin are set')
def _():
    widest = 0
    for size in ((640, 360), (480, 480), (360, 640), (1920, 800)):
        top, right, bottom, left = show.safe_margins(size)
        for words in ('Maple', LONG, 'Ελληνικά и кириллица', '漢字ひらがなカタカナだけで書かれた長い題名です空白はありません', '한글 제목', 'two\nlines'):
            for position in ('lower', 'centre', 'upper'):
                _, _, info = show.layout(show.title(words, position=position), size); x0, y0, x1, y1 = info['ink']
                expect(not info['overflow'] and x1 > x0 + 10, f'{size} {words[:12]}: {info}')
                expect(x0 >= left - 1 and x1 <= size[0] - right + 1 and y0 >= top - 1 and y1 <= size[1] - bottom + 1, f'{size} {position} "{words[:12]}": letters at {info["ink"]}, safe {left, top, size[0] - right, size[1] - bottom}')
                widest = max(widest, len(info['lines']))
    expect(widest >= 3, 'the long title never wrapped')
    expect(show.safe_margins((360, 640)) == (96, pytest_near(64.8), pytest_near(224), 18), f'the margins of a tall picture: {show.safe_margins((360, 640))}')


def pytest_near(v):
    class N(float):
        def __eq__(self, o): return abs(o - float(self)) < 1e-6
    return N(v)


@case('a title in a script that Blender cannot set is refused with the way out, and a picture of the words goes in instead')
def _():
    for words in ('مرحبا', 'שלום', 'हिन्दी', 'বাংলা', 'ខ្មែរ', 'x\ue000', 'a\x07b'):
        try: show.title(words); refused = ''
        except ValueError as e: refused = str(e)
        expect(refused, f'{words!r} was accepted')
        if words == 'مرحبا': expect('right to left' in refused and 'image=' in refused, refused)
    for words in ('ไทย', 'naïve – “quoted”', '100 %'): show.title(words)
    d = fresh('img'); a = np.zeros((40, 900, 4), np.float32); a[10:30, 100:800] = 255; p = show._save(a, os.path.join(d, 'words.png'))
    _, _, info = show.layout(show.title(image=p), (320, 180)); x0, _, x1, _ = info['ink']
    expect(info['shrunk'] and x0 >= 15 and x1 <= 305, f'a picture of words wider than the film: {info}')
    e = show.cut([flat('a', (20, 20, 20), 48)], titles=[show.title(image=p)]); q = show.write(e, os.path.join(fresh('film'), 'film.webp'))
    expect(not serious(faults(q)), f'{faults(q)}')


@case('film check: a title that cannot be read on some frames is found, with the frame, and a plate behind it puts it right', needs='pillow')
def _():
    def turns_white(i): return np.full((90, 160, 3), 235 if 30 <= i < 40 else 30, np.float32)
    shot = flat('a', 0, 60, paint=turns_white)
    t = lambda **k: [show.title('Read me', at=0, length=60, size=.16, **k)]
    got = faults(film([shot], titles=t())); bad = [n for n in got if 'cannot be read' in n]
    expect(bad and bad[0].severity == 'must fix' and 'frame 30' in bad[0], f'white letters on a picture that turns white: {got}')
    got = serious(faults(film([shot], titles=t(box=True)))); expect(not got, f'with a plate: {got}')
    got = faults(film([flat('a', (128, 128, 128), 60)], titles=t())); expect(any('faint' in n and n.severity == 'should fix' for n in got), f'white on middle grey is between 3 and 4.5: {got}')
    expect(not serious(faults(film([flat('a', (10, 10, 10), 60)], titles=t()))), 'white on black is faulted')


@case('contrast is counted as WCAG does: black and white 21 to 1, the same colour 1 to 1')
def _():
    words, _, _ = show.layout(show.title('XXXX', size=.2), (320, 180))
    near(show_check.contrast(np.zeros((180, 320, 3), np.float32), words), 21, .05, 'white on black')
    near(show_check.contrast(np.full((180, 320, 3), 255, np.float32), words), 1, .001, 'white on white')


@case('film check: a title outside the safe area, too big for the picture, too short, past the end or over another is found', needs='pillow')
def _():
    base = [flat('a', (10, 10, 10), 96)]
    def with_(*titles): return faults(film(base, titles=list(titles)))
    words = np.zeros((16, 80, 4), np.float32); words[:] = 255; edge = show._save(words, os.path.join(fresh('img'), 'w.png'))
    expect(flagged(with_(show.title(image=edge, length=60, safe=(0, 0, 0, 0))), 'outside the safe area', 'leave out safe='), 'a title on the bottom edge')
    made = film(base, titles=[show.title('words', length=90, size=.2)]); d = json.load(open(made)); d['titles'][0]['text'] = ('words ' * 200).strip(); json.dump(d, open(made, 'w'))
    expect(flagged(faults(made), 'does not fit'), 'a page of words, put into the edit file by another program')
    expect(flagged(with_(show.title(LONG, length=90, size=.2)), 'made smaller'), 'a long title is noted when it shrinks')
    expect(flagged(with_(show.title('A fairly long title to read', length=20)), 'takes about'), 'twenty frames for 27 characters')
    expect(flagged(with_(show.title('Maple', at=80, length=60)), 'runs on past'), 'past the end')
    expect(flagged(with_(show.title('One', length=60), show.title('Two', length=60)), 'over each other'), 'two titles in one place')
    got = serious(with_(show.title('One', length=60), show.title('Two', length=60, position='upper'))); expect(not got, f'two titles apart: {got}')


@case('a title fades in and out, and its time to read is counted at full strength')
def _():
    t = show.title('x', at=10, length=20, fade=4)
    got = [round(show._fade(t, f), 2) for f in (9, 10, 13, 14, 25, 26, 29, 30)]
    expect(got == [0, .2, .8, 1, 1, .8, .2, 0], f'{got}')
    e = show.cut([flat('a', 0, 96)], titles=[show.title('twelve chars', at=0)])
    expect(e['titles'][0]['length'] == 36 + 12, f'without length= it stays long enough to read: {e["titles"][0]["length"]}')


# ------------------------------------------------------------------ the sequencer
@case("the same film as strips in Blender's sequencer gives the same pictures, and Standard keeps the colours")
def _():
    red, blue = flat('red', (200, 40, 40), 24), flat('blue', (40, 40, 200), 24); d = fresh('snd')
    p = film([red, {'folder': blue, 'cross': 6}], titles=[show.title('Same', at=8, length=30, box=True)], sounds=[show.sound(tone(os.path.join(d, 't.wav'), .3))])
    s = show.to_sequencer(p); bpy.context.window.scene = s; snd = next(x for x in s.sequence_editor.strips if x.type == 'SOUND'); expect(snd.frame_start == 1 and s.render.fps == 24, f'the sound starts on frame {snd.frame_start} at {s.render.fps} a second')
    expect(s.view_settings.view_transform == 'Standard' and s.frame_end == 42, f'{s.view_settings.view_transform}, {s.frame_end}')
    s.render.image_settings.file_format = 'PNG'; worst = 0.0
    for f in (0, 9, 10, 12, 20, 21, 30, 36, 41):
        s.frame_set(1 + f); s.render.filepath = os.path.join(d, f'seq{f}.png'); bpy.ops.render.render(write_still=True)
        a = show._load(s.render.filepath)[..., :3]; b = show._load(os.path.join(os.path.dirname(p), 'film.webp.frames', f'f{f:05d}.png'))[..., :3]
        worst = max(worst, float(np.abs(a - b).mean())); expect(np.percentile(np.abs(a - b), 99) < 5, f'frame {f}: {np.percentile(np.abs(a - b), 99):.0f} apart where the title is')
    expect(worst < 1.0, f'the sequencer and the film differ by {worst:.2f} of 255 on average')
    t12 = show.to_sequencer(film([red], fps=12), name='twelve'); expect(t12.render.fps == 12, f'{t12.render.fps}')
    metric('sequencer against the film: mean difference', worst, better='lower')


@case('numbers that cannot be meant are refused by name, before anything is built', needs='pillow')
def _():
    objs = plank(); cam = studio.camera(objs); d = flat('one', (9, 9, 9), 3)
    wav = os.path.join(fresh('snd'), 'a.wav')
    with wave.open(wav, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(bytes(960))
    def refused(what, word, fn):
        before = len(bpy.data.objects)
        try: fn()
        except ValueError as e: expect(word in str(e), f'{what}: refused, but by another name: {e}')
        else: raise AssertionError(f'{what} was taken')
        expect(len(bpy.data.objects) == before, f'{what}: something was built before it was refused')
    for kw in ({'size': (0, 0)}, {'lens': 0}, {'fps': 0}, {'margin': -1}, {'elevation': 90}):
        refused(f'turntable {kw}', 'turntable: size', lambda: show.turntable(objs, fresh('turn'), **{'frames': 3, 'size': (32, 32), **kw}))
    for kw in ({'margin': 0}, {'kind': 'push', 'amount': -1}):
        refused(f'move {kw}', 'move: margin', lambda: show.move(cam, kw.get('kind', 'orbit'), 1, 24, subject=objs, margin=kw.get('margin', 1.05), amount=kw.get('amount')))
    for kw in ({'at': -1}, {'fade': -1}, {'length': 0}, {'size': 0}, {'box_opacity': 5}):
        refused(f'title {kw}', 'title: at', lambda: show.title('Hello', **kw))
    refused('a negative volume', 'volume', lambda: show.sound(wav, volume=-1))
    refused('fps 0', 'fps', lambda: show.cut([d], fps=0))
    refused('a shot of no frames', 'take none', lambda: show.cut([{'folder': d, 'length': 0}]))


@case('a turntable turns parents, a held follower and a rig in a clip as one, and every matrix is as before, also when it fails')
def _():
    objs = plank(); quick(); body, other = objs[0], objs[1]; bpy.context.view_layer.update()
    arm = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(arm); show._keys(arm, 'location', {1: (5, 2, 0), 8: (5, 2, .2)})
    body.modifiers.new('bend', 'ARMATURE').object = arm
    c = other.constraints.new('COPY_ROTATION'); c.target = body
    bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    def where(): return {o.name: ([round(v, 4) for row in o.matrix_world for v in row], o.parent and o.parent.name, [round(v, 4) for row in o.matrix_parent_inverse for v in row]) for o in bpy.context.scene.objects}
    before = where(); turned('both', objs); bpy.context.view_layer.update()
    expect(where() == before, 'a matrix or a parent is not as before')
    keep = show._tones
    def boom(*a): raise RuntimeError('half way')
    show._tones = boom
    try:
        try: turned('both2', objs)
        except RuntimeError: pass
    finally: show._tones = keep
    bpy.context.view_layer.update(); expect(where() == before, 'after a failure a matrix or a parent is not as before')


@case('a turntable refuses what would stay behind: a constraint on something that does not turn, and an active rigid body')
def _():
    objs = plank(); quick(); post = box('post', (.1, .1, 1), (8, 8, .5))
    c = objs[0].constraints.new('COPY_LOCATION'); c.target = post
    def refused(word):
        before = len(bpy.data.objects)
        try: show.turntable(objs, fresh('turn'), frames=4, size=(64, 48))
        except ValueError as e: expect(word in str(e), str(e))
        else: raise AssertionError('it was turned')
        expect(len(bpy.data.objects) == before, 'something was built first')
    refused('constraint'); objs[0].constraints.remove(c)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.rigidbody.object_add(type='ACTIVE'); refused('rigid body')


@case('turntable check: a side of the turn that is black is found')
def _():
    objs = plank(); quick(); turned('dark', objs, frames=4); path = os.path.join(out('dark'), 'turntable.json')
    r = json.load(open(path)); expect(max(r['sunk']) <= show_check.SUNK, f'a lit plank is called black: {r["sunk"]}')
    for m in bpy.data.materials: m.node_tree.nodes.clear()
    bpy.context.scene.view_settings.view_transform = 'Standard'; turned('dark2', objs, frames=4)
    got = show_check.turntable(out('dark2'), quiet=True); expect(flagged(got, 'is black'), f'a black subject: {got}')


@case('move check: a wall that the camera runs along, nearer than it may, is found')
def _():
    objs, cam = subject_and_camera()
    keyed(cam, line((-1, -6, 1.5), (1, -6, 1.5), how=show.ease))
    clean = show_check.move(cam, objs, 1, 24, quiet=True); expect(not flagged(clean, 'comes within'), f'{clean}')
    box('long wall', (8, .02, 3), (0, -6.02, 1.5))
    got = show_check.move(cam, objs, 1, 24, quiet=True); expect(flagged(got, 'comes within', 'long wall'), f'{got}')


@case('film check: the contrast of a GIF title is measured in the 255 colours of the GIF', needs='pillow')
def _():
    rng = np.random.default_rng(1); noise = flat('noise', None, 6, paint=lambda i: rng.integers(0, 256, (90, 160, 3)).astype(np.float32))
    e = show.cut([noise], titles=[show.title('Hello', at=0, length=6, fade=0)]); keep = show_check._in_palette; seen = []
    def counted(under, words):
        a, b = keep(under, words); seen.append((len(np.unique(under[..., :3].reshape(-1, 3), axis=0)), len(np.unique(a.reshape(-1, 3), axis=0)))); return a, b
    show_check._in_palette = counted
    try:
        show_check.film(show.write(e, os.path.join(fresh('film'), 'a.webp')), quiet=True); expect(not seen, 'a WebP was measured as a GIF')
        show_check.film(show.write(e, os.path.join(fresh('film'), 'a.gif')), quiet=True)
    finally: show_check._in_palette = keep
    expect(seen and all(before > 5000 and after <= 255 for before, after in seen), f'colours before and after: {seen[:2]}')


@case('a title that cannot be made to fit is refused before a frame is written', needs='pillow')
def _():
    d = flat('a', 100, 4); e = show.cut([d], titles=[show.title('a long word list ' * 400, at=0, length=4)]); where = fresh('film')
    try: show.write(e, os.path.join(where, 'a.webp')); refused = False
    except ValueError as x: refused = 'does not fit' in str(x)
    expect(refused and not os.listdir(where), f'written: {os.listdir(where)}')


@case('the contact sheet has every frame of a folder in order', needs='pillow')
def _():
    d = flat('a', None, 5, paint=lambda i: np.full((90, 160, 3), i * 50, np.float32))
    a = show._load(show.sheet(d, os.path.join(fresh('sheet'), 's.png'), columns=3, width=32))
    expect(a.shape[:2] == (36, 96), f'{a.shape}'); got = [int(round(a[y, x, 0])) for y in (9, 27) for x in (16, 48, 80)]
    expect(got[:5] == [0, 50, 100, 150, 200], f'{got}')


# ------------------------------------------------------------------ review round 1
def refusal(word, fn):
    try: fn()
    except ValueError as e: expect(word in str(e), f'refused by another name: {e}'); return
    raise AssertionError(f'taken, where "{word}" had to be refused')


def bytes_of(path):
    with open(path, 'rb') as f: return f.read()


@case('write never touches an input or a file it did not write, and takes away only its own earlier frames', needs='pillow')
def _():
    a = flat('a', 100, 12); d = fresh('film'); song = tone(os.path.join(d, 'song.wav'), .5); was = bytes_of(song)
    show.write(show.cut([a], sounds=[show.sound(song, volume=.3)]), os.path.join(d, 'song.webp')); expect(bytes_of(song) == was, 'the song was written over')
    mine = tone(os.path.join(d, 'x.webp.wav'), .2); was = bytes_of(mine)
    refusal('input', lambda: show.write(show.cut([a], sounds=[show.sound(mine)]), os.path.join(d, 'x.webp'))); expect(bytes_of(mine) == was and not os.path.exists(os.path.join(d, 'x.webp')), 'something was written')
    open(os.path.join(d, 'y.webp'), 'w').write('mine'); refusal('not the file', lambda: show.write(show.cut([a]), os.path.join(d, 'y.webp')))
    os.makedirs(os.path.join(d, 'z.webp.frames')); stranger = os.path.join(d, 'z.webp.frames', 'f00123.png'); open(stranger, 'w').write('mine')
    refusal('no earlier write', lambda: show.write(show.cut([a]), os.path.join(d, 'z.webp'))); expect(os.path.exists(stranger), 'a stranger\'s frame was removed')
    p = show.write(show.cut([a], sounds=[show.sound(song)]), os.path.join(d, 'f.webp'))
    e = show.load_edit(p); e['sounds'] = []; e['shots'][0]['length'] = 5; e['length'] = 5; p = show.write(e, os.path.join(d, 'f.webp'))
    expect(len(os.listdir(os.path.join(d, 'f.webp.frames'))) == 5, 'frames of the longer film are left')
    expect('track' not in show.load_edit(p) and not os.path.exists(os.path.join(d, 'f.webp.wav')), 'the old sound track stayed')
    two = show.write(show.cut([a]), os.path.join(d, 'f.gif')); expect(two != p and not serious(show_check.film(p, quiet=True)) and not serious(show_check.film(two, quiet=True)), 'a WebP and a GIF of one name cannot both be checked')


@case('a turntable turns along what the subject reads and nobody sees, and refuses what is seen and would stay')
def _():
    objs = plank(); body = objs[0]; sc = bpy.context.scene
    cutter = box('cutter', (.3, .3, .6), (4.5, 2, .15)); cutter.hide_render = True
    m = body.modifiers.new('hole', 'BOOLEAN'); m.object = cutter
    axis = bpy.data.objects.new('mirror at', None); sc.collection.objects.link(axis); body.modifiers.new('mirror', 'MIRROR').mirror_object = axis
    arm = bpy.data.armatures.new('a'); rig = bpy.data.objects.new('rig', arm); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); bone = arm.edit_bones.new('b'); bone.head, bone.tail = (0, 0, 0), (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    body.modifiers.new('bend', 'ARMATURE').object = rig
    aim = bpy.data.objects.new('aim', None); sc.collection.objects.link(aim); rig.pose.bones['b'].constraints.new('DAMPED_TRACK').target = aim
    names = {o.name for o in show._turning(objs)[0]}; expect({'cutter', 'mirror at', 'rig', 'aim'} <= names, f'left behind: {names}')
    objs[1].constraints.new('LIMIT_ROTATION'); show._turning(objs)
    ng = bpy.data.node_groups.new('g', 'GeometryNodeTree'); ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    info = ng.nodes.new('GeometryNodeObjectInfo'); away = bpy.data.objects.new('named in nodes', None); sc.collection.objects.link(away); info.inputs[0].default_value = away
    objs[1].modifiers.new('n', 'NODES').node_group = ng; expect('named in nodes' in {o.name for o in show._turning(objs)[0]}, 'an object that geometry nodes name is left behind')
    cutter.hide_render = False; quick(); refusal('does not turn as one', lambda: show.turntable(objs, fresh('seen'), frames=4, size=(64, 48))); cutter.hide_render = True
    body.modifiers.new('cloth', 'CLOTH'); refusal('simulate', lambda: show._turning(objs))


@case('a set under one parent with the subject stays; a parent with its own inverse is put back as it was')
def _():
    sc = bpy.context.scene; top = bpy.data.objects.new('SCENE', None); sc.collection.objects.link(top); top.location = (1, 2, 0)
    chair = box('chair', (1, .6, .8), (0, 0, .4)); floor = box('floor', (6, 6, .1), (0, 0, -.05)); bpy.context.view_layer.update()
    for o in (chair, floor): o.parent = top; o.matrix_parent_inverse = Matrix.Translation((.5, .25, 0))
    expect([o.name for o in show._turning([chair])[0]] == ['chair'], f'turned: {[o.name for o in show._turning([chair])[0]]}')
    quick(); bpy.context.view_layer.update()
    def where(): return {o.name: ([round(v, 4) for row in o.matrix_world for v in row], o.parent and o.parent.name, [round(v, 4) for row in o.matrix_parent_inverse for v in row]) for o in (chair, floor, top)}
    before = where(); r = show.turntable(chair, fresh('turn'), frames=4, size=(96, 72)); bpy.context.view_layer.update()
    expect(where() == before, f'not as before:\n{before}\n{where()}'); expect(r['jump'] < .01 and not [n for n in show_check.turntable(out('turn'), quiet=True) if n.severity == 'must fix'], 'the chair does not turn as one')
    a, b = (show._load(os.path.join(out('turn'), f'{k:04d}.png')) for k in (0, 1)); expect(np.abs(a - b).mean() > 1, 'one object given alone does not turn')


@case('instances of geometry nodes, of a collection and of particles, and a single spike, are all inside the picture\'s points')
def _():
    sc = bpy.context.scene; base = box('base', (1, 1, 1), (0, 0, .5))
    ng = bpy.data.node_groups.new('ring', 'GeometryNodeTree'); ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes.new; i, o, join, on, circle, cube = N('NodeGroupInput'), N('NodeGroupOutput'), N('GeometryNodeJoinGeometry'), N('GeometryNodeInstanceOnPoints'), N('GeometryNodeMeshCircle'), N('GeometryNodeMeshCube')
    circle.inputs['Radius'].default_value = 3; cube.inputs['Size'].default_value = (.2, .2, .2)
    L = ng.links.new; L(circle.outputs[0], on.inputs['Points']); L(cube.outputs[0], on.inputs['Instance']); L(on.outputs[0], join.inputs[0]); L(i.outputs[0], join.inputs[0]); L(join.outputs[0], o.inputs[0])
    base.modifiers.new('ring', 'NODES').node_group = ng
    wide = lambda objs: max(abs(p.x) for p in show.surface_points(objs))
    expect(wide([base]) > 3, f'the ring of instances is not seen: {wide([base])}')
    many = bpy.data.collections.new('many'); far = box('far', (.2, .2, .2), (4, 0, 0)); many.objects.link(far); sc.collection.objects.unlink(far)
    holder = bpy.data.objects.new('holder', None); sc.collection.objects.link(holder); holder.instance_type = 'COLLECTION'; holder.instance_collection = many; bpy.context.view_layer.update()
    expect(wide(show._shown(holder)) > 4, 'a collection instance alone is not seen')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64); ball = bpy.context.object; ball.data.vertices[5001].co.x = 7
    expect(wide([ball]) > 6.9, f'one spike on a dense ball is missed: {wide([ball])}')


@case('a turn that is broken off keeps the earlier one; an animated subject that does not come back is said; a camera that moves is refused')
def _():
    objs = plank(); turned('turn', objs, frames=4); had = sorted(os.listdir(out('turn'))); keep = show._tones
    def boom(*a): raise RuntimeError('stopped')
    show._tones = boom
    try:
        try: show.turntable(objs, out('turn'), frames=6, size=(160, 120))
        except RuntimeError: pass
    finally: show._tones = keep
    expect(sorted(os.listdir(out('turn'))) == had, f'{sorted(os.listdir(out("turn")))}'); show.turntable(objs, out('turn'), frames=4, size=(160, 120))
    show._keys(objs[1], 'location', {1: tuple(objs[1].location), 9: (objs[1].location.x, objs[1].location.y, 2.5)})
    turned('jumps', objs); expect(flagged(show_check.turntable(out('jumps'), quiet=True), 'does not come back'), 'an animation that jumps at the join')
    r = json.load(open(os.path.join(out('jumps'), 'turntable.json'))); expect(not [b for b in r['box'] if b is None or b[3] > 1], f'framed on one frame only: {r["box"]}')
    cam = studio.camera(objs); show._keys(cam, 'location', {1: (0, -9, 2), 8: (1, -9, 2)}); refusal('stands still', lambda: turned('moving', objs, camera=cam))
    objs = plank(); rider = studio.camera(objs); bpy.context.view_layer.update(); rider.parent = objs[0]; rider.matrix_parent_inverse = objs[0].matrix_world.inverted(); refusal('stands still', lambda: turned('riding', objs, camera=rider))


@case('camera=, axis=, light=None, the backdrop and the settings of the scene are what a turntable says they are')
def _():
    objs = plank(); sc = quick(); other = studio.camera(objs, azimuth=90, elevation=20); sc.camera = None
    r = turned('own', objs, camera=other, axis=(0, 0), light=None); expect(r['axis'] == [0, 0] and not [o for o in sc.objects if o.type == 'LIGHT'], f'{r["axis"]}')
    expect(flagged(show_check.turntable(out('own'), quiet=True), 'leaves the picture'), 'a turn about a far point keeps inside a camera framed on the spot')
    seen = []; keep = studio.sweep
    studio.sweep = lambda *a, **k: (seen.append(1), keep(*a, **k))[1]
    mark = sc.timeline_markers.new('m', frame=1); mark.camera = other; sc.render.use_border = sc.render.use_crop_to_border = True
    sc.render.border_max_x = .5; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.color_mode = 'BW'
    sc.sequence_editor_create().strips.new_effect(name='black', type='COLOR', channel=1, frame_start=1, length=20).color = (0, 0, 0)
    try: show.turntable(objs, fresh('set'), frames=8, size=(160, 120))
    finally: studio.sweep = keep
    expect(seen == [1], 'no backdrop was built for a scene without one')
    expect(show._load(os.path.join(out('set'), '0000.png'))[..., :3].mean() > 5, 'the strips of the sequencer were rendered, not the subject')
    expect(show._png_size(os.path.join(out('set'), '0000.png'))[0] == [160, 120], 'the render border was obeyed')
    im = sc.render.image_settings; expect(mark.camera == other and sc.render.use_border and im.file_format == 'JPEG' and im.color_mode == 'BW', f'a setting was not put back: {mark.camera}, {sc.render.use_border}, {im.file_format}, {im.color_mode}')


@case('a push or a pull moves an orthographic camera, ends where it stood, keeps a zoom, and refuses drivers and a camera in the middle')
def _():
    objs = plank((0, 0, .15)); cam = studio.camera(objs, ortho=True, size=(320, 240)); was = cam.data.ortho_scale
    show.move(cam, 'push', 1, 24, subject=objs, margin=1.0); sc = bpy.context.scene
    sizes = [(sc.frame_set(f), cam.data.ortho_scale)[1] for f in (1, 24)]; expect(sizes[0] > 1.25 * sizes[1], f'nothing zooms: {sizes}')
    got = show_check.move(cam, objs, 1, 24, quiet=True); expect(not serious(got) and not flagged(got, 'does not move'), f'{got}')
    objs, cam = subject_and_camera(dof=True); cam.data.lens = 70
    for f, v in ((1, 70.0), (24, 35.0)): cam.data.lens = v; cam.data.keyframe_insert('lens', frame=f)
    show.move(cam, 'orbit', 1, 24, subject=objs); sc.frame_set(1); expect(abs(cam.data.lens - 70) < .1, f'the zoom is lost: {cam.data.lens}'); sc.frame_set(24); expect(abs(cam.data.lens - 35) < .1, f'the zoom is lost: {cam.data.lens}')
    P = show.surface_points(objs); mid = Vector([(min(p[i] for p in P) + max(p[i] for p in P)) / 2 for i in range(3)]); far = (cam.matrix_world.translation - mid).length
    expect(cam.data.dof.focus_distance < far - .05, f'focus behind the middle of the subject: {cam.data.dof.focus_distance:.2f} of {far:.2f}')
    for kind, frame in (('push', 24), ('pull', 1)):
        objs, cam = subject_and_camera(); bpy.context.view_layer.update(); P = show.surface_points(objs)
        mid = Vector([(min(p[i] for p in P) + max(p[i] for p in P)) / 2 for i in range(3)]); cam.location = mid + Vector((0, -14, 3)); cam.rotation_euler = (mid - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.rotation_mode = 'XYZ'
        cam.data.shift_x = cam.data.shift_y = 0; bpy.context.view_layer.update(); stood = cam.matrix_world.translation.copy()
        show.move(cam, kind, 1, 24, subject=objs); sc.frame_set(frame); expect((cam.matrix_world.translation - stood).length < .01 * (stood - mid).length, f'{kind} does not end where the camera stood: {(cam.matrix_world.translation - stood).length:.2f}')
        sc.frame_set(1); a = cam.matrix_world.translation - mid; sc.frame_set(24); b = cam.matrix_world.translation - mid
        expect(a.angle(b) < 1e-3 and (b.length > 1.25 * a.length if kind == 'pull' else a.length > 1.25 * b.length), f'{kind}: {a.length} to {b.length}, {math.degrees(a.angle(b))} degrees aside')
    cam.animation_data_clear(); cam.driver_add('location', 0).driver.expression = '1'; refusal('drivers', lambda: show.move(cam, 'orbit', 1, 24, subject=objs)); cam.driver_remove('location', 0)
    said = io.StringIO()
    with contextlib.redirect_stdout(said): show.move(cam, 'push', 1, 8, subject=objs[0])
    show_check.move(cam, objs[0], 1, 8, quiet=True)
    cam.animation_data_clear(); sc.frame_set(1); cam.data.shift_x = .2; said = io.StringIO()
    with contextlib.redirect_stdout(said): show.move(cam, 'push', 1, 8, subject=objs)
    expect('is not where' in said.getvalue(), f'a changed framing was not said: {said.getvalue()!r}'); cam.animation_data_clear()
    cam.location = mid; bpy.context.view_layer.update(); refusal('middle', lambda: show.move(cam, 'orbit', 1, 24, subject=objs))


@case('move check: rays meet only what renders, a room round the subject is a place, short and wide moves of show.move pass, and floor= is a must')
def _():
    objs, cam = subject_and_camera(); keyed(cam, line((-1, -8, 1.5), (1, -8, 1.5), how=show.ease))
    cut = box('cutter', (4, .1, 4), (0, -6, 1)); cut.hide_render = True
    sc = bpy.context.scene; sc.frame_set(7); got = show_check.move(cam, objs, 1, 24, quiet=True); expect(not [n for n in got if 'cutter' in n], f'a cutter that no picture shows: {got}')
    expect(sc.frame_current == 7, 'the check left the scene on another frame')
    wall = box('unshown', (9, .1, 9), (0, -4, 1)); wall.hide_viewport = True; got = show_check.move(cam, objs[0], 1, 24, quiet=True); expect(flagged(got, 'unshown') and wall.hide_viewport, f'hidden from view only, and in every picture: {got}'); bpy.data.objects.remove(wall)
    box('room', (40, 40, 20), (0, 0, 5)); got = show_check.move(cam, objs, 1, 24, quiet=True); expect(not [n for n in got if 'inside' in n], f'a room round the scene: {got}')
    bpy.data.objects.remove(bpy.data.objects['room'])
    got = show_check.move(cam, objs, 1, 24, floor=3, quiet=True); expect([n for n in got if 'under the floor' in n and n.severity == 'must fix'], f'{got}')
    for bad in ((-9.0, .6), (.0, -.9)):          # out to the left, out below
        keyed(cam, line((0, -8, 1.5), (0, -8, 1.5)), aim=(-bad[0], 0, .6 - bad[1] * 6)); expect(flagged(show_check.move(cam, objs, 1, 24, quiet=True), 'leaves the picture'), f'{bad}')
    objs, cam = subject_and_camera()
    for end, amount in ((3, None), (4, None), (24, 360)):
        show.move(cam, 'orbit', 1, end, subject=objs, amount=amount); got = show_check.move(cam, objs, 1, end, quiet=True); expect(not serious(got), f'show.move\'s own {end} frames: {got}')
    expect(flagged(got, 'sweeps its own width'), f'a very fast pan: {got}')


@case('transparent frames stay transparent in a WebP, and a GIF or an MP4 asks what to lay them on', needs='pillow')
def _():
    def half(i):
        a = np.zeros((90, 160, 4), np.float32); a[:, :, :3] = 200; a[:, 80:, 3] = 255; return a
    d = flat('alpha', None, 6, paint=half); e = show.cut([d]); folder = fresh('film')
    p = show.write(e, os.path.join(folder, 'a.webp')); from PIL import Image
    im = Image.open(os.path.join(folder, 'a.webp')).convert('RGBA'); expect(im.getpixel((20, 45))[3] == 0 and im.getpixel((120, 45))[3] == 255, f'{im.getpixel((20, 45))}')
    refusal('background', lambda: show.write(e, os.path.join(folder, 'a.gif')))
    show.write(e, os.path.join(folder, 'a.gif'), background='#3366cc'); expect(Image.open(os.path.join(folder, 'a.gif')).convert('RGB').getpixel((20, 45)) == (0x33, 0x66, 0xcc), 'not laid on the colour asked')
    t = show.title('Hello', at=0, length=6, fade=0, position='centre'); got = show_check.film(show.write(show.cut([d], titles=[t]), os.path.join(folder, 'b.webp')), quiet=True)
    expect(flagged(got, 'cannot be read'), f'white words over what may be a white page: {got}')


@case('film check opens the film: gone, not a picture, too short, and an MP4 of another rate or without its sound', needs='pillow')
def _():
    a = flat('a', 100, 12); folder = fresh('film'); t = tone(os.path.join(fresh('snd'), 't.wav'), .5)
    p = show.write(show.cut([a]), os.path.join(folder, 'f.webp')); film_ = os.path.join(folder, 'f.webp'); good = bytes_of(film_)
    expect(not serious(show_check.film(p, quiet=True)), f'{show_check.film(p, quiet=True)}')
    os.remove(film_); expect(flagged(faults(p), 'film is gone'), 'no film')
    open(film_, 'w').write('x'); expect(flagged(faults(p), 'cannot be opened'), 'a letter for a film')
    short = show.write(show.cut([{'folder': a, 'length': 6}]), os.path.join(folder, 'g.webp')); shutil.copyfile(os.path.join(folder, 'g.webp'), film_); expect(flagged(faults(p), 'lasts'), 'half a film')
    keep = shutil.which; shutil.which = lambda name: None
    try:
        p = show.write(show.cut([a], fps=30, sounds=[show.sound(t)]), os.path.join(folder, 'G.MP4')); expect(os.path.isfile(os.path.join(folder, 'G.MP4')), 'an ending in capitals')
        expect(not serious(show_check.film(p, quiet=True)), f'a sound MP4 is faulted: {show_check.film(p, quiet=True)}')
        film_ = os.path.join(folder, 'G.MP4'); d = show.load_edit(p)
        joining.join([os.path.join(d['frames'], f) for f in d['wrote']], film_, 24); got = faults(p); expect(flagged(got, 'pictures a second') and flagged(got, 'of sound'), f'{got}')
        joining.join([os.path.join(d['frames'], f) for f in d['wrote'][:6]], film_, 30, sound=t, scale=.5); got = faults(p); expect(flagged(got, '6 frames') and flagged(got, '80 x 46'), f'{got}')
        open(film_, 'w').write('x'); expect(flagged(faults(p), 'cannot be opened') or flagged(faults(p), 'frames and the edit'), f'a letter for a video: {faults(p)}')
        window = bpy.context.window; now = window.scene; joining.join([os.path.join(d['frames'], f) for f in d['wrote']], film_, 30); expect(window.scene == now, 'the window shows another scene')
        odd = flat('odd', 90, 6, size=(161, 91)); p = show.write(show.cut([odd]), os.path.join(folder, 'o.mp4')); expect(not serious(show_check.film(p, quiet=True)), f'odd sides: {show_check.film(p, quiet=True)}')
    finally: shutil.which = keep


@case('frames of two sizes are refused; a centre channel is heard; mono is on both sides; volume holds; a cut sound fades; a clipped one is said', needs='pillow')
def _():
    d = flat('a', 100, 4); show._save(np.full((60, 80, 3), 100, np.float32), os.path.join(d, '0002.png')); refusal('one size', lambda: show.cut([d]))
    snd = fresh('snd'); six = os.path.join(snd, '6.wav'); t = np.zeros((4800, 6), '<i2'); t[:, 2] = 12000
    with wave.open(six, 'wb') as w: w.setnchannels(6); w.setsampwidth(2); w.setframerate(48000); w.writeframes(t.tobytes())
    mixed = os.path.join(snd, 'm.wav'); show.mix([show.sound(six)], 12, 24, mixed); a, _ = samples(mixed); expect(a[:4000].max(0).min() > 5000, f'the centre is lost: {a[:4000].max(0)}')
    mono = tone(os.path.join(snd, 't.wav'), 1.0, level=.5); show.mix([show.sound(mono, volume=.5)], 12, 24, mixed); a, _ = samples(mixed)
    expect(np.array_equal(a[:, 0], a[:, 1]) and abs(int(a[:, 0].max()) - 8192) < 40, f'mono at half volume: {a[:, 0].max()} {a[:, 1].max()}')
    expect(np.abs(a[-3:]).max() < 300 and np.abs(a[-2000:-1000]).max() > 7000, f'cut at full level: {a[-3:]}')
    loud = tone(os.path.join(snd, 'l.wav'), .5, level=.6); facts = show.mix([show.sound(loud), show.sound(loud)], 12, 24, mixed); a, _ = samples(mixed)
    expect(facts['peak'] > 1.15 and a[0, 0] == 32767, f'clipped, not wrapped: {facts["peak"]} {a[0]}')
    p = show.write(show.cut([flat('b', 100, 12)], sounds=[show.sound(loud), show.sound(loud)]), os.path.join(fresh('film'), 'c.webp')); expect(flagged(faults(p), 'clipped'), 'a sum over full')


@case('long words shrink before they break; a still film keeps its length; plate, box opacity and font do what they say', needs='pillow')
def _():
    long = 'Donaudampfschifffahrtsgesellschaft'; info = show.layout(show.title(long, size=.16), (360, 640))[2]
    expect(''.join(info['lines']) == long and len(info['lines']) == 1 and info['shrunk'], f'broken before it was shrunk: {info["lines"]}')
    d = flat('a', 100, 6); folder = fresh('film'); p = show.write(show.cut([d]), os.path.join(folder, 's.webp'))
    expect(not serious(show_check.film(p, quiet=True)), f'a still film: {show_check.film(p, quiet=True)}')
    t = show.title('x', box=True, box_opacity=.25, position='centre'); words, plate, _ = show.layout(t, (160, 90)); expect(abs(plate[..., 3].max() - 63.75) < 1, f'{plate[..., 3].max()}')
    p = show.write(show.cut([flat('b', 200, 12)], titles=[show.title('i', at=0, length=12, fade=4, box=True, box_opacity=1.0, position='centre')]), os.path.join(folder, 't.webp'))
    e = show.load_edit(p); ys, xs = np.nonzero(show.layout(e['titles'][0], (320 // 2, 90))[1][..., 3]); y, x = int(ys.min()) + 1, int(xs.min()) + 1
    first = show._load(os.path.join(e['frames'], 'f00000.png'))[y, x, 0]; expect(150 < first < 170, f'the plate does not fade with the words: {first}')
    refusal('font', lambda: show.layout(show.title('a', font=os.path.join(folder, 's.webp')), (160, 90)))
    gray = show.cut([flat('g', 118, 24, size=(320, 180))], fps=12, titles=[show.title('Read me please', at=0, length=19, fade=0)])
    got = show_check.film(show.write(gray, os.path.join(folder, 'g.webp')), quiet=True); expect(not [n for n in got if 'takes about' in n], f'at 12 a second 19 frames are 1.6 s: {got}')
    mid = show.cut([flat('m', 150, 24, size=(320, 180))], titles=[show.title('Maple', at=0, length=24)]); got = show_check.film(show.write(mid, os.path.join(folder, 'm.webp')), quiet=True)
    expect([n for n in got if 'cannot be read' in n and n.severity == 'must fix'], f'2.96 to 1 is under 3: {got}')


@case('a flat thing that vanishes in the turn is noted, strand hair is said, and an edit file that lacks a part is a sentence')
def _():
    sign = box('sign', (2, .01, 1), (0, 0, .5)); turned('flat', [sign]); expect(flagged(show_check.turntable(out('flat'), quiet=True), 'vanishes'), 'a flat sign')
    ball = box('head', (1, 1, 1), (0, 0, .5)); ball.modifiers.new('hair', 'PARTICLE_SYSTEM'); ps = ball.particle_systems[0].settings; ps.type = 'HAIR'; ps.count = 10
    turned('hair', [ball], frames=4); expect(flagged(show_check.turntable(out('hair'), quiet=True), 'hair'), 'hair is not said')
    p = os.path.join(fresh('film'), 'x.edit.json'); json.dump({'format': 'blender-art-skills/edit'}, open(p, 'w')); refusal('lacks', lambda: show.load_edit(p))


@case('a run that stops leaves the earlier film whole, and no file of a person at any output path is replaced', needs='pillow')
def _():
    a = flat('a', 100, 8); d = fresh('film'); t = tone(os.path.join(fresh('snd'), 't.wav'), .3); dst = os.path.join(d, 'f.webp')
    p = show.write(show.cut([a]), dst)
    def everything(): return {os.path.relpath(os.path.join(r, f), d): bytes_of(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs}
    had = everything(); keep = joining.join
    def boom(*a, **k): raise RuntimeError('stopped')
    joining.join = boom
    try:
        try: show.write(show.cut([flat('b', 30, 5)]), dst)
        except RuntimeError: pass
        else: raise AssertionError('not stopped')
    finally: joining.join = keep
    expect(everything() == had, f'a stopped run changed: {sorted(set(everything().items()) ^ set(had.items()), key=str)[:2]}'[:200])
    open(dst + '.wav', 'w').write('mine'); refusal('not the file', lambda: show.write(show.cut([a], sounds=[show.sound(t)]), dst)); expect(bytes_of(dst + '.wav') == b'mine', 'a wav of a person was replaced'); os.remove(dst + '.wav')
    other = os.path.join(d, 'g.webp'); open(other + '.edit.json', 'w').write('{"mine": 1}'); refusal('not an edit list', lambda: show.write(show.cut([a]), other))
    p = show.write(show.cut([a], titles=[show.title('x', box=True)]), dst)
    mine = os.path.join(dst + '.frames', 'title0.png'); open(mine, 'w').write('mine'); refusal('not the file that was written here', lambda: show.to_sequencer(p)); expect(bytes_of(mine) == b'mine', 'a title picture of a person was replaced')
    os.remove(mine); show.to_sequencer(p); show.to_sequencer(p, name='again'); show.write(show.load_edit(p), dst)
    expect(not os.path.exists(mine) and not [f for f in os.listdir(d) if f.startswith('.')], f'left over: {os.listdir(d)}')
    turn = fresh('turn'); open(os.path.join(turn, 'turntable.json'), 'w').write('{"my": "notes"}'); objs = plank(); quick()
    refusal('no turntable wrote', lambda: show.turntable(objs, turn, frames=4, size=(96, 72))); expect(bytes_of(os.path.join(turn, 'turntable.json')) == b'{"my": "notes"}', 'a file of a person was replaced')
    os.remove(os.path.join(turn, 'turntable.json')); os.makedirs(os.path.join(turn, '.rendering')); open(os.path.join(turn, '.rendering', 'mine'), 'w').write('mine')
    show.turntable(objs, turn, frames=4, size=(96, 72)); expect(os.path.isfile(os.path.join(turn, '.rendering', 'mine')), 'a folder of a person was removed')


@case('the check looks at the pictures as well as the points: a part that the points miss is found, and what turns along is measured')
def _():
    objs = plank(); keep = show.surface_points
    show.surface_points = lambda o: keep([x for x in o if x.name != 'post'])          # the builder is blind to the tall part
    try: turned('blind', objs, frames=4, margin=1.0)
    finally: show.surface_points = keep
    r = json.load(open(os.path.join(out('blind'), 'turntable.json'))); expect(not [b for b in r['box'] if b[1] < 0 or b[3] > 1], 'the points see it after all')
    expect(any(r['edge']) and flagged(show_check.turntable(out('blind'), quiet=True), 'leaves the picture'), f'cut in the pictures and not said: {r["edge"]}')
    sc = bpy.context.scene; expect(sc.render.engine and not sc.render.film_transparent and not any(o.hide_render for o in sc.objects), 'the look at the pictures left its settings')
    objs = plank(); bpy.context.view_layer.update(); objs[1].parent = objs[0]; objs[1].matrix_parent_inverse = objs[0].matrix_world.inverted()
    turned('child', [objs[0]], frames=4); r = json.load(open(os.path.join(out('child'), 'turntable.json')))
    expect(not any(r['edge']) and max(b[3] - b[1] for b in r['box']) > .5, f'a child that turns along is not framed: {r["box"]} {r["edge"]}')


def _empty(name, at=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.location = at
    return o


def _rod(): return box('rod', (2, .2, .2), (0, 0, 1))


def _con(o, kind, **kw):
    c = o.constraints.new(kind)
    for k, v in kw.items(): setattr(c, k, v)
    return c


@case('a table of subjects: what would not turn as one is refused by its name, and what does is taken, with nothing said by the measuring')
def _():
    quick()
    def limit(space):
        r = _rod(); _con(r, 'LIMIT_ROTATION', use_limit_z=True, owner_space=space); return [r]
    def child():
        r = _rod(); sword = box('sword', (.2, .2, 1), (1.5, 0, 1)); bpy.context.view_layer.update(); c = _con(sword, 'CHILD_OF', target=r); c.inverse_matrix = r.matrix_world.inverted(); return [r, sword]
    def cutters():
        r = _rod(); cut_ = bpy.data.collections.new('cuts'); o = box('knife', (.3, .6, .6), (.7, 0, 1)); cut_.objects.link(o); o.hide_render = True
        m = r.modifiers.new('holes', 'BOOLEAN'); m.operand_type = 'COLLECTION'; m.collection = cut_; return [r]
    def nodes():
        r = _rod(); away = box('away', (.2, .2, .2), (0, 3, 1)); away.hide_render = True
        ng = bpy.data.node_groups.new('join', 'GeometryNodeTree'); ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        hold = bpy.data.collections.new('held'); hold.objects.link(away)
        N = ng.nodes.new; i, o_, join, info = N('NodeGroupInput'), N('NodeGroupOutput'), N('GeometryNodeJoinGeometry'), N('GeometryNodeCollectionInfo'); info.inputs[0].default_value = hold; info.transform_space = 'RELATIVE'
        L = ng.links.new; L(info.outputs[0], join.inputs[0]); L(i.outputs[0], join.inputs[0]); L(join.outputs[0], o_.inputs[0]); r.modifiers.new('n', 'NODES').node_group = ng; return [r]
    def driven():
        r = _rod(); w = box('wheel', (.5, .5, .1), (0, 2, 1)); d = w.driver_add('rotation_euler', 2).driver; v = d.variables.new(); v.type = 'TRANSFORMS'; v.targets[0].id = r; v.targets[0].transform_type = 'ROT_Z'; v.targets[0].transform_space = 'WORLD_SPACE'; d.expression = v.name; return [r, w]
    def textured(wall):
        def make():
            r = _rod(); e = _empty('grain'); m = r.data.materials[0]; tc = m.node_tree.nodes.new('ShaderNodeTexCoord'); tc.object = e
            if wall: box('wall', (.2, 4, 3), (-3, 0, 1.5)).data.materials[0] = m
            return [r]
        return make
    def mirror():
        r = _rod(); e = _empty('middle'); wall = box('wall', (.5, .5, .5), (3, 3, .25))
        for o in (r, wall): o.modifiers.new('m', 'MIRROR').mirror_object = e
        return [r]
    def lamp():
        r = _rod(); l = bpy.data.objects.new('bulb', bpy.data.lights.new('bulb', 'POINT')); bpy.context.scene.collection.objects.link(l); return [r, l]
    def curves():
        r = _rod(); d = bpy.data.hair_curves.new('fur'); d.add_curves([3]); d.attributes['position'].data.foreach_set('vector', [0, 0, 1, 0, 0, 2, 0, .5, 2.5]); o = bpy.data.objects.new('fur', d); bpy.context.scene.collection.objects.link(o); return [r, o]
    def sign():
        r = _rod(); cam = bpy.data.objects.new('eye', bpy.data.cameras.new('eye')); bpy.context.scene.collection.objects.link(cam); cam.location = (0, -9, 2)
        s_ = box('label', (.6, .05, .3), (0, 0, 1.6)); _con(s_, 'TRACK_TO', target=cam, track_axis='TRACK_NEGATIVE_Y', up_axis='UP_Z'); return [r, s_]
    def follower():
        r = _rod(); post = box('post', (1, .2, .2), (0, 3, .1)); _con(post, 'COPY_ROTATION', target=r); return [r]
    def gear(jump):
        def make():
            bpy.ops.mesh.primitive_circle_add(vertices=24, fill_type='NGON'); g = bpy.context.object; g.name = 'gear'
            for i, v in enumerate(g.data.vertices):
                if i % 2: v.co.xy *= .8
            show._keys(g, 'rotation_euler', {1: 0.0, 9: jump}, index=2); return [g]
        return make
    def parent(): top = _empty('top'); r = _rod(); bpy.context.view_layer.update(); r.parent = top; return top
    wrong = [('limit', lambda: limit('WORLD'), 'rod stands still'), ('child of', child, 'sword turns twice'), ('boolean collection', cutters, 'rod does not turn'), ('collection in nodes', nodes, 'rod does not turn'),
             ('driver', driven, 'wheel'), ('texture empty shared', textured(True), 'wall would move'), ('mirror shared', mirror, 'wall would move'), ('lamp', lamp, 'stay where they are'), ('billboard', sign, 'label'), ('a follower outside', follower, 'post moves with the subject')]
    right = [('limit, own space', lambda: limit('LOCAL')), ('texture empty', textured(False)), ('hair curves', curves), ('gear one tooth on', gear(math.pi / 6)), ('an empty with a child, given alone', parent)]
    for name, make, word in wrong:
        reset(); quick(); subject = make(); bpy.context.view_layer.update()
        try: show.turntable(subject, fresh('table'), frames=8, size=(64, 48), _look=False)
        except ValueError as e: expect(word in str(e), f'{name}: refused by another name: {e}')
        else: raise AssertionError(f'{name}: taken')
    for name, make in right:
        reset(); quick(); subject = make(); bpy.context.view_layer.update()
        r = show.turntable(subject, fresh('table'), frames=8, size=(64, 48), _look=False)
        expect(r['jump'] <= .01, f'{name}: a jump of {r["jump"]} where there is none')
    reset(); quick(); subject = gear(.3)(); r = show.turntable(subject, fresh('table'), frames=8, size=(64, 48), _look=False); expect(r['jump'] > .01, f'a gear that stops short of a tooth: {r["jump"]}')


@case('a moved camera frames what hangs on the subject and what is hidden from view only; glass is a note, fog and unseen walls are passed, a room holds')
def _():
    chair = box('chair', (1, 1, 1.5), (0, 0, .75)); bpy.context.view_layer.update(); mast = box('mast', (.1, .1, 3), (0, 0, 3)); mast.parent = chair; mast.matrix_parent_inverse = chair.matrix_world.inverted()
    part = box('part', (.2, .2, .2), (7, 0, .1)); part.parent = chair; part.matrix_parent_inverse = chair.matrix_world.inverted(); part.hide_viewport = True; bpy.context.view_layer.update()
    cam = studio.camera([chair], azimuth=0, elevation=10, lens=24, margin=1.5, size=(320, 240)); cam.data.dof.use_dof = False
    show.move(cam, 'push', 1, 24, subject=chair); expect(part.hide_viewport, 'left shown')
    bpy.context.scene.frame_set(24); bpy.context.view_layer.update(); part.hide_viewport = False; bpy.context.view_layer.update()
    box_ = show.in_frame(cam, show.surface_points([chair, mast, part])); expect(box_ and min(box_[:2]) >= 0 and max(box_[2:]) <= 1, f'a child or a hidden part is cut off: {box_}')
    def said(): return show_check.move(cam, chair, 1, 24, quiet=True)
    mast.parent = part.parent = None; bpy.data.objects.remove(mast); bpy.data.objects.remove(part)
    cam.animation_data_clear(); cam = studio.camera([chair], azimuth=0, elevation=10, lens=24, margin=1.5, size=(320, 240)); cam.data.dof.use_dof = False; show.move(cam, 'push', 1, 24, subject=chair)
    bpy.context.scene.frame_set(1); expect(cam.matrix_world.translation.z > .5, 'the camera of this case stands under the floor')
    room = box('room', (60, 60, 20), (0, 0, 10)); expect(not [n for n in said() if 'inside' in n], f'a chair on the floor of a room: {said()}'); bpy.data.objects.remove(room)
    y = cam.matrix_world.translation.y / 2
    def pane(name, glass):
        o = box(name, (9, .05, 9), (0, y, 1)); m = o.data.materials[0]; p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        if glass: p.inputs['Transmission Weight'].default_value = 1
        return o
    o = pane('pane', True); got = [n for n in said() if 'pane' in n and 'seen through' in n]; expect(got and got[0].severity == 'note' and not [n for n in said() if 'stands between' in n], f'{said()}'); bpy.data.objects.remove(o)
    o = pane('unseen', False); expect(flagged(said(), 'unseen'), 'a wall in the way'); o.visible_camera = False; expect(not [n for n in said() if 'unseen' in n], f'the camera does not see it: {said()}'); bpy.data.objects.remove(o)
    fog = box('fog', (40, 40, 20), (0, 0, 10)); m = fog.data.materials[0]; t = m.node_tree
    out_ = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'); t.links.remove(out_.inputs['Surface'].links[0]); v = t.nodes.new('ShaderNodeVolumePrincipled'); t.links.new(v.outputs[0], out_.inputs['Volume'])
    small = box('cloud', (.5, .5, .5), (0, y, 1)); small.data.materials.clear(); small.data.materials.append(m)
    expect(not [n for n in said() if 'fog' in n or 'cloud' in n], f'a fog has no surface: {said()}')


@case('only the very file written here is replaced: a copied list, a changed or protected film and a name outside the folder are no leave to', needs='pillow')
def _():
    a = flat('a', 100, 6); d = fresh('film'); dst = os.path.join(d, 'f.webp')
    open(dst, 'w').write('mine'); show.save_edit(show.cut([a]), dst + '.edit.json'); refusal('no write() left', lambda: show.write(show.cut([a]), dst)); expect(bytes_of(dst) == b'mine', 'a copied list let a film be replaced')
    os.remove(dst); os.remove(dst + '.edit.json'); p = show.write(show.cut([a]), dst)
    open(dst, 'w').write('changed'); refusal('not the file', lambda: show.write(show.cut([a]), dst)); expect(bytes_of(dst) == b'changed', 'a changed film was replaced'); os.remove(dst); p = show.write(show.cut([a]), dst)
    os.chmod(dst, 0o444); refusal('write-protected', lambda: show.write(show.cut([a]), dst)); os.chmod(dst, 0o644)
    keep = os.path.join(d, 'keep.png'); open(keep, 'w').write('mine'); e = json.load(open(p)); e['wrote'].append('../keep.png'); e['strips'] = ['../keep.png']; json.dump(e, open(p, 'w'))
    show.write(show.cut([a]), dst); expect(os.path.isfile(keep), 'a file outside the folder was deleted')
    turn = os.path.join(fresh('turns'), 't'); objs = plank(); quick(); show.turntable(objs, turn, frames=4, size=(96, 72))
    outside = os.path.join(turn, '..', 'keep.png'); open(outside, 'w').write('mine'); r = json.load(open(os.path.join(turn, 'turntable.json'))); r['marks']['../keep.png'] = show._mark(outside); json.dump(r, open(os.path.join(turn, 'turntable.json'), 'w'))
    show.turntable(objs, turn, frames=3, size=(96, 72)); expect(os.path.isfile(outside) and sorted(os.listdir(turn)) == ['0000.png', '0001.png', '0002.png', 'turntable.json'], f'{os.listdir(turn)}')
    open(os.path.join(turn, '0001.png'), 'w').write('mine'); refusal('not the file', lambda: show.turntable(objs, turn, frames=3, size=(96, 72)))


@case('stopped at any file of the swap, the earlier film and the earlier turn are whole', needs='pillow')
def _():
    d = fresh('film'); dst = os.path.join(d, 'f.webp'); t = tone(os.path.join(fresh('snd'), 't.wav'), .3)
    show.write(show.cut([flat('a', 100, 6)], sounds=[show.sound(t)]), dst); turn = fresh('turn'); objs = plank(); quick(); show.turntable(objs, turn, frames=4, size=(96, 72))
    def all_of(folder): return {os.path.relpath(os.path.join(r, f), folder): bytes_of(os.path.join(r, f)) for r, _, fs in os.walk(folder) for f in fs}
    longer = show.cut([flat('b', 30, 8)], sounds=[show.sound(t, volume=.5)])
    for folder, run in ((d, lambda: show.write(longer, dst)), (turn, lambda: show.turntable(objs, turn, frames=6, size=(96, 72)))):
        had = all_of(folder); keep = os.replace
        for stop in (1, 3, 7, 11, 14):
            calls = []
            def broken(a, b):
                calls.append(1)
                if len(calls) == stop: raise KeyboardInterrupt
                keep(a, b)
            os.replace = broken
            try:
                try: run()
                except KeyboardInterrupt: pass
                else: continue
            finally: os.replace = keep
            expect(all_of(folder) == had, f'stopped at move {stop}: {sorted(set(all_of(folder)) ^ set(had))}')


@case('a list that is none, a film in place of its list, and a list that write() did not write are sentences; left and right keep their half', needs='pillow')
def _():
    d = fresh('film'); p = show.write(show.cut([flat('a', 100, 6)]), os.path.join(d, 'f.webp'))
    expect(not serious(show_check.film(os.path.join(d, 'f.webp'), quiet=True)), 'the film in place of its list')
    bad = os.path.join(d, 'x.edit.json'); json.dump([], open(bad, 'w')); refusal('not an edit list', lambda: show.load_edit(bad))
    e = json.load(open(p)); del e['shots'][0]['folder']; json.dump(e, open(bad, 'w')); refusal('lacks', lambda: show.load_edit(bad))
    show.save_edit(show.cut([flat('a', 100, 6)]), bad); before = len(bpy.data.scenes); refusal('did not write', lambda: show.to_sequencer(bad)); expect(len(bpy.data.scenes) == before, 'an empty scene stays')
    open(os.path.join(d, 'g.webp.frames'), 'w').write('x'); refusal('is a file', lambda: show.write(show.cut([flat('a', 100, 6)]), os.path.join(d, 'g.webp')))
    for side, low, high in (('left', 0, 320), ('right', 320, 640)):
        ink = show.layout(show.title('Maple, a fox of the north', position=side), (640, 360))[2]['ink']; expect(low <= ink[0] and ink[2] <= high, f'{side}: {ink}')


@case('the film check looks at the pictures and hears the sound: another order, a frame short, a black and silent video are found', needs='pillow')
def _():
    ramp = flat('ramp', None, 12, paint=lambda i: np.full((90, 160, 3), 20 + i * 20, np.float32)); d = fresh('film'); t = tone(os.path.join(fresh('snd'), 't.wav'), .5)
    keep = shutil.which; shutil.which = lambda name: None
    try:
        for ext in ('webp', 'gif', 'mp4'):
            p = show.write(show.cut([ramp], sounds=[show.sound(t)]), os.path.join(d, f'f.{ext}')); e = show.load_edit(p); paths = [os.path.join(e['frames'], f) for f in e['wrote']]
            expect(not serious(show_check.film(p, quiet=True)), f'{ext}: {show_check.film(p, quiet=True)}')
            joining.join(paths[::-1], e['film'], 24, sound=t if ext == 'mp4' else None); expect(flagged(faults(p), 'not the ones'), f'{ext} in reverse: {faults(p)}')
            if ext != 'mp4': joining.join(paths[:-1], e['film'], 24); expect(flagged(faults(p), 'lasts'), f'{ext} a frame short: {faults(p)}')
        quiet = os.path.join(d, 'q.wav'); w = wave.open(quiet, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(bytes(4 * 24000)); w.close()
        joining.join(paths, e['film'], 24, sound=quiet); expect(flagged(faults(p), 'silent and the sound track is not'), f'{faults(p)}')
    finally: shutil.which = keep


@case('the sequencer lays transparent frames on the background of the film, across a cross-fade', needs='pillow')
def _():
    def half(v):
        def paint(i):
            a = np.zeros((90, 160, 4), np.float32); a[:, :, :3] = v; a[:, 80:, 3] = 255; return a
        return paint
    one, two = flat('one', None, 12, paint=half(220)), flat('two', None, 12, paint=half(40)); d = fresh('film')
    p = show.write(show.cut([one, {'folder': two, 'cross': 6}]), os.path.join(d, 'f.mp4'), background='#3366cc'); s = show.to_sequencer(p); bpy.context.window.scene = s; s.render.image_settings.file_format = 'PNG'
    for f in (0, 9, 17):
        s.frame_set(1 + f); s.render.filepath = os.path.join(d, f'seq{f}.png'); bpy.ops.render.render(write_still=True)
        a = show._load(s.render.filepath)[..., :3]; b = show._load(os.path.join(d, 'f.mp4.frames', f'f{f:05d}.png'))[..., :3]
        expect(np.abs(a - b).max() < 4, f'frame {f}: {a[45, 20]} for {b[45, 20]}')
    show.to_sequencer(p, name='again'); show.write(show.load_edit(p), os.path.join(d, 'f.mp4'), background='#3366cc')
    expect(not [x for x in os.listdir(os.path.join(d, 'f.mp4.frames')) if x.startswith('ground')], 'left over')


@case('the camera is asked where it is on every frame, and the edge of a turn is read without fog, hair of the set or keyed walls')
def _():
    objs = plank(); sc = quick(); cam = studio.camera(objs, size=(160, 120)); post = _empty('post', (5, 2, 1)); _con(cam, 'TRACK_TO', target=post, track_axis='TRACK_NEGATIVE_Z', up_axis='UP_Y'); _con(cam, 'LIMIT_LOCATION').mute = True
    turned('still', objs, camera=cam)
    cam.animation_data_clear(); show._keys(cam, 'location', {1: tuple(cam.location), 8: (cam.location.x + 2, cam.location.y, cam.location.z)}); act = cam.animation_data.action; slot = cam.animation_data.action_slot
    strip = cam.animation_data.nla_tracks.new().strips.new('walk', 1, act); cam.animation_data.action = None; bpy.context.view_layer.update()
    refusal('stands still', lambda: turned('walked', objs, camera=cam))
    reset(); objs = plank(); sc = quick(); wall = box('wall', (30, .2, 20), (5, 8, 0)); wall.keyframe_insert('hide_render', frame=1)
    sc.world = bpy.data.worlds.new('fog'); sc.world.use_nodes = True; t = sc.world.node_tree; v = t.nodes.new('ShaderNodeVolumeScatter'); v.inputs['Density'].default_value = .2; t.links.new(v.outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_WORLD').inputs['Volume'])
    hair = bpy.data.hair_curves.new('grass'); hair.add_curves([2]); hair.attributes['position'].data.foreach_set('vector', [-20, 0, 0, 20, 0, 0]); sc.collection.objects.link(bpy.data.objects.new('grass', hair))
    before = len(bpy.data.scenes); turned('set', objs, frames=4, light=None); r = json.load(open(os.path.join(out('set'), 'turntable.json')))
    expect(not any(r['edge']) and len(bpy.data.scenes) == before and not wall.hide_render, f'{r["edge"]}')
    ball = box('chimney', (1, 1, 1), (0, 0, .5)); ball.modifiers.new('smoke', 'PARTICLE_SYSTEM'); ps = ball.particle_systems[0].settings; ps.count = 50; ps.frame_start = 1; ps.frame_end = 40; ps.lifetime = 20; ps.render_type = 'OBJECT'; ps.instance_object = box('puff', (.2, .2, .2), (9, 9, 9))
    refusal('particles that simulate', lambda: turned('smoke', [ball], frames=8))


@case('back channels are heard, a sound that starts before the film fades in, alpha lives through a cross-fade and a title, inputs and soft bodies are safe', needs='pillow')
def _():
    snd = fresh('snd'); quad = os.path.join(snd, '4.wav'); t = np.zeros((4800, 4), '<i2'); t[:, 2] = 12000
    with wave.open(quad, 'wb') as w: w.setnchannels(4); w.setsampwidth(2); w.setframerate(48000); w.writeframes(t.tobytes())
    mixed = os.path.join(snd, 'm.wav'); show.mix([show.sound(quad)], 12, 24, mixed); a, _ = samples(mixed); expect(a[100, 0] > 7000 and abs(int(a[100, 1])) < 100, f'back left: {a[100]}')
    mono = tone(os.path.join(snd, 't.wav'), 1.0); show.mix([show.sound(mono, at=-.5)], 12, 24, mixed); a, _ = samples(mixed); expect(np.abs(a[:3]).max() < 300, f'starts at full level: {a[:3]}')
    def half(v):
        def paint(i):
            p = np.zeros((90, 160, 4), np.float32); p[:, :, :3] = v; p[:, 80:, 3] = 255; return p
        return paint
    one, two = flat('one', None, 12, paint=half(220)), flat('two', None, 12, paint=half(40)); d = fresh('film')
    p = show.write(show.cut([one, {'folder': two, 'cross': 6}], titles=[show.title('x', box=True, position='centre', fade=0)]), os.path.join(d, 'f.webp')); f9 = show._load(os.path.join(d, 'f.webp.frames', 'f00009.png'))
    expect(f9[5, 20, 3] < 1 and f9[5, 140, 3] > 254 and 90 < f9[5, 140, 0] < 170, f'a cross-fade: {f9[5, 20]} {f9[5, 140]}')
    ys, xs = np.nonzero(show.layout(show.load_edit(p)['titles'][0], (160, 90))[1][..., 3] > 0); y, x = int(ys.min()), int(xs.min()); expect(x < 80 and 100 < f9[y, x, 3] < 200, f'a plate over nothing is as thick as itself: {f9[y, x]}')
    open(os.path.join(d, 'k.webp'), 'w').write('font'); e = show.cut([one]); e['titles'] = [show.title('a', font=os.path.join(d, 'k.webp'))]
    refusal('input', lambda: show._guard({**e, 'titles': e['titles']}, os.path.join(d, 'k.webp'))); refusal('input', lambda: show._guard(e, one))
    objs = plank(); quick(); objs[0].modifiers.new('soft', 'SOFT_BODY'); refusal('simulate', lambda: show._turning(objs))
    objs[0].modifiers.clear(); bpy.context.scene.render.film_transparent = True; bpy.context.scene.render.image_settings.color_mode = 'RGBA'; show.turntable(objs, fresh('clear'), frames=4, size=(160, 120)); expect(not [o for o in bpy.data.objects if o.name.startswith('sweep')] and show._load(os.path.join(out('clear'), '0000.png'))[2, 2, 3] < 1, 'a backdrop for a transparent render')


@case('a piece left out of subject= and standing inside it is said by name; a plinth under it, a dome round it and a plant beside it are not')
def _():
    body = box('body', (1, 1, 2), (0, 0, 1.2)); hem = box('hem', (.8, .1, .3), (0, -.2, .9)); box('plinth', (1, 1, .08), (0, 0, .16)); box('dome', (9, 9, 6), (0, 0, 2.5)); box('plant', (.4, .4, .8), (2, 0, .4))
    bpy.context.view_layer.update(); quick(); turned('left', [body], frames=4); r = json.load(open(os.path.join(out('left'), 'turntable.json')))
    got = show_check.turntable(out('left'), quiet=True); expect(r['left'] == ['hem'] and flagged(got, 'hem stands inside') and [n for n in got if 'hem stands' in n and n.severity == 'should fix'], f'{r["left"]} {got}')
    quick(); turned('whole', [body, hem], frames=4); expect(not flagged(show_check.turntable(out('whole'), quiet=True), 'stands inside'), 'said though nothing is left out')


@case('a hold that works only between or after the first angles, and one that is keyed in late, is found on the frame where it works')
def _():
    r = _rod(); c = r.constraints.new('LIMIT_ROTATION'); c.use_limit_z = True; c.min_z = -math.pi / 2; c.max_z = math.pi; quick(); refusal('rod does not turn as one', lambda: turned('limit', [r], frames=8))
    reset(); r = _rod(); c = r.constraints.new('LIMIT_ROTATION'); c.use_limit_z = True; c.min_z = c.max_z = 0.0
    for f, v in ((10, 0.0), (12, 1.0)): c.influence = v; c.keyframe_insert('influence', frame=f)
    quick(); refusal('frame 1', lambda: show.turntable([r], fresh('late'), frames=12, size=(96, 72), _look=False))


@case('motion that the subject has from a shared parent, by an NLA strip, is not lost without a word; a still parent with a key or a muted hold is taken')
def _():
    def build(moves):
        r = _rod(); deck = _empty('deck', (0, 0, 0)); floor = box('floor', (6, 6, .1), (0, 0, -.1)); r.parent = floor.parent = deck
        for f, z in ((1, 0.0), (5, 1.5 if moves else 0.0), (9, 0.0)): deck.location.z = z; deck.keyframe_insert('location', frame=f)
        a = deck.animation_data; t = a.nla_tracks.new(); t.strips.new('up', 1, a.action); a.action = None
        return r
    r = build(True); quick(); refusal('is not where your animation puts it', lambda: show.turntable([r], fresh('deck'), frames=8, size=(96, 72), _look=False))
    reset(); r = build(False); r.parent.constraints.new('COPY_LOCATION').mute = True; quick(); show.turntable([r], fresh('still'), frames=8, size=(96, 72), _look=False)


@case('a part in a collection that is off on screen only is framed and measured, and the collection is off again, also after a refusal')
def _():
    r = _rod(); far = box('far', (.4, .4, .4), (0, 4, .2)); k = bpy.data.collections.new('aside'); bpy.context.scene.collection.children.link(k)
    bpy.context.scene.collection.objects.unlink(far); k.objects.link(far); k.hide_viewport = True; quick(); turned('aside', [r, far], frames=8)
    rec = json.load(open(os.path.join(out('aside'), 'turntable.json'))); expect(k.hide_viewport and not [b for b in rec['box'] if b[0] < 0 or b[2] > 1], f'{rec["box"]}')
    c = far.constraints.new('LIMIT_ROTATION'); c.use_limit_z = True; c.min_z = c.max_z = 0.0; refusal('far does not turn as one', lambda: turned('aside2', [r, far], frames=8)); expect(k.hide_viewport, 'left on')


@case('an IK rig with a loose target and pole turns; a pattern read from what does not turn is said by name')
def _():
    r = _rod(); pole = _empty('pole', (0, 2, 1)); o = _empty('aim', (1, 1, 1))
    rig = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); last = None
    for i in range(3):
        b = rig.data.edit_bones.new(f'b{i}'); b.head = (0, .05 * (i == 1), .5 * i); b.tail = (0, .05 * (i == 0), .5 * (i + 1)); b.parent = last; last = b
    bpy.ops.object.mode_set(mode='OBJECT'); c = rig.pose.bones['b1'].constraints.new('IK'); c.target = o; c.pole_target = pole; c.chain_count = 2
    r.parent = rig; r.parent_type = 'BONE'; r.parent_bone = 'b1'; quick(); _, got = show._turning([rig, r]); expect({'pole', 'aim'} <= {x.name for x in got}, f'{[x.name for x in got]}')
    show.turntable([rig, r], fresh('ik'), frames=6, size=(96, 72), _look=False)
    reset(); bpy.ops.mesh.primitive_grid_add(size=2); g = bpy.context.object; g.name = 'sheet'; g.data.uv_layers.new(); lens = _empty('projector', (0, 0, 3)); box('stand', (.2, .2, .2), (0, 0, 3)).parent = lens
    m = g.modifiers.new('p', 'UV_PROJECT'); m.uv_layer = g.data.uv_layers[0].name; m.projectors[0].object = lens; quick()
    got = show.turntable([g], fresh('slide'), frames=4, size=(96, 72), _look=False); expect(got['slides'] == ['sheet reads projector'], f'{got["slides"]}')


@case('points that come in another order, and blades that change places over a loop, are the same shape')
def _():
    def pts(*p): return np.array(p, float)
    a = {'x': pts((0, 0, 0), (1, 0, 0), (0, 2, 0))}; expect(show._same(a, {'x': a['x'][::-1]}, 1e-4), 'another order')
    expect(show._same({'a': pts((1, 0, 0)), 'b': pts((0, 1, 0))}, {'a': pts((0, 1, 0)), 'b': pts((1, 0, 0))}, 1e-4), 'changed places')
    expect(not show._same(a, {'x': a['x'] + (0, 0, .01)}, 1e-4), 'moved'); expect(show._same({'x': pts((0, 0, 0), (0, 0, 0), (1, 0, 0))}, {'x': pts((1, 0, 0), (0, 0, 0))}, 1e-4), 'other counts')
    for solver in ('FLOAT', 'MANIFOLD'):
        reset(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=(0, 0, 1)); ball = bpy.context.object
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=.5, location=(.8, 0, 1.2)); cut = bpy.context.object; cut.hide_render = True
        m = ball.modifiers.new('b', 'BOOLEAN'); m.object = cut; m.solver = solver; quick(); show.turntable([ball], fresh(solver), frames=8, size=(96, 72), _look=False)
    reset(); hub = _empty('hub', (0, 0, 1))
    for i in range(3):
        a = i * 2 * math.pi / 3; b = box(f'blade{i}', (1, .15, .05), (0, 0, 1)); b.rotation_euler.z = a; b.location = (.7 * math.cos(a), .7 * math.sin(a), 0); b.parent = hub
    for f, z in ((1, 0.0), (9, 2 * math.pi / 3)): hub.rotation_euler.z = z; hub.keyframe_insert('rotation_euler', index=2, frame=f)
    ac = hub.animation_data.action
    for layer in ac.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
    quick(); got = show.turntable([hub], fresh('fan'), frames=8, size=(96, 72), _look=False); expect(got['jump'] == 0, f'a fan of three blades a third on: {got["jump"]}')


@case('a changed frame or title picture of a film, and what another run writes meanwhile, are left alone; a claimed folder is refused', needs='pillow')
def _():
    d = fresh('film'); shots = [flat('a', 120, 4)]; e = show.cut(shots, titles=[show.title('Hi', box=True, position='centre', fade=0)]); p = show.write(e, os.path.join(d, 'f.webp')); frames = os.path.join(d, 'f.webp.frames')
    mine = os.path.join(frames, 'f00002.png'); had = bytes_of(mine); open(mine, 'wb').write(had[:-1] + bytes([had[-1] ^ 1])); changed = bytes_of(mine)
    refusal('not the file that was written here', lambda: show.write(e, os.path.join(d, 'f.webp'))); expect(bytes_of(mine) == changed, 'a painted frame was replaced'); open(mine, 'wb').write(had)
    os.remove(mine); os.makedirs(mine); refusal('not the file', lambda: show.write(e, os.path.join(d, 'f.webp'))); os.rmdir(mine); open(mine, 'wb').write(had)
    show.to_sequencer(p); title = os.path.join(frames, 'title0.png'); had = bytes_of(title); open(title, 'wb').write(b'painted')
    for call in (lambda: show.to_sequencer(p), lambda: show.write(e, os.path.join(d, 'f.webp'))): refusal('not the file', call); expect(bytes_of(title) == b'painted', 'a painted title picture was replaced')
    open(title, 'wb').write(had)
    dst = os.path.join(d, 'g.webp'); keep = joining.join
    def late(paths, made, *a, **k):
        keep(paths, made, *a, **k); open(dst, 'w').write('theirs')
    joining.join = late
    try: refusal('not the file', lambda: show.write(e, dst))
    finally: joining.join = keep
    expect(bytes_of(dst) == b'theirs' and not [f for f in os.listdir(d) if f.startswith('.') or f.endswith('.lock')], f'{os.listdir(d)}')
    objs = plank(); quick(); turn = fresh('turn'); keep = show._at_edge
    def arrive(*a):
        open(os.path.join(turn, '0000.png'), 'w').write('theirs'); return keep(*a)
    show._at_edge = arrive
    try: refusal('no turntable wrote', lambda: show.turntable(objs, turn, frames=4, size=(96, 72)))
    finally: show._at_edge = keep
    expect(os.listdir(turn) == ['0000.png'] and bytes_of(os.path.join(turn, '0000.png')) == b'theirs', f'{os.listdir(turn)}'); os.remove(os.path.join(turn, '0000.png'))
    lock = os.path.join(turn, '.lock'); open(lock, 'w').write(f'{os.getpid()} now'); refusal('another run', lambda: show.turntable(objs, turn, frames=4, size=(96, 72))); expect(os.listdir(turn) == ['.lock'], f'{os.listdir(turn)}')
    gone = subprocess.Popen([sys.executable, '-c', '']); gone.wait(); open(lock, 'w').write(f'{gone.pid} then'); show.turntable(objs, turn, frames=4, size=(96, 72)); expect(not os.path.exists(lock), 'the lock stays')


@case('a lens that is keyed is refused; a film in reverse or of one picture is seen though only a small thing moves', needs='pillow')
def _():
    objs = plank(); quick(); cam = studio.camera(objs, azimuth=0, elevation=10, size=(160, 120))
    for f, v in ((1, 70.0), (4, 35.0)): cam.data.lens = v; cam.data.keyframe_insert('lens', frame=f)
    refusal('lens', lambda: show.turntable(objs, fresh('zoom'), frames=4, size=(160, 120), camera=cam))
    def dot(i):
        a = np.full((180, 320, 4), 128, np.float32); a[:, :, 3] = 255; a[60:130, 20 + 25 * i:50 + 25 * i, :3] = 40; return a
    shot = flat('dot', None, 8, paint=dot); d = fresh('film'); dst = os.path.join(d, 'f.webp'); p = show.write(show.cut([shot]), dst); expect(not flagged(show_check.film(p, quiet=True), 'pictures'), 'a sound film')
    frames = [os.path.join(dst + '.frames', f'f{i:05d}.png') for i in range(8)]
    for order in (frames[::-1], frames[:1] * 8):
        joining.join(order, dst, 24); expect(flagged(show_check.film(p, quiet=True), 'pictures are not'), f'not seen: {len(set(order))} pictures')


@case('after a turn a part hidden on screen stands where it stood; a rigid body that follows its parent is taken')
def _():
    r = _rod(); shy = box('shy', (.3, .3, .3), (0, 1, .2)); shy.hide_viewport = True; quick(); bpy.context.view_layer.update(); had = np.array(shy.matrix_world)
    turned('shy', [r, shy], frames=6); bpy.context.view_layer.update(); expect(np.abs(np.array(shy.matrix_world) - had).max() < 1e-6, f'{shy.matrix_world}')
    bpy.context.view_layer.objects.active = r; bpy.ops.rigidbody.object_add(); r.rigid_body.kinematic = True; show._turning([r])


@case('the checks run as a command: exit code 1 while a must fix stands, with the findings written', needs='pillow')
def _():
    import subprocess, sys
    p = film(titles=[show.title('x', length=40, color='#3c465a')]); j = os.path.join(fresh('cmd'), 'n.json')
    r = subprocess.run([sys.executable, show_check.__file__, '--', p, '--json', j], capture_output=True, text=True, timeout=300)
    expect(r.returncode == 1 and os.path.isfile(j) and 'cannot be read' in r.stdout, f'exit {r.returncode}: {r.stdout[-400:]} {r.stderr[-400:]}')
    good = film(); r = subprocess.run([sys.executable, show_check.__file__, '--', good], capture_output=True, text=True, timeout=300)
    expect(r.returncode == 0, f'exit {r.returncode}: {r.stdout[-400:]} {r.stderr[-400:]}')


main()
