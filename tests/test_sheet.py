"""blender-character-animation, sheet.py: 2D faces on a 3D head. A strip of drawn frames, a patch that shows one, a bone that picks it,
loop-safe keys on twos, the checks, and what reaches a .glb. The last case is a blink and a mouth over a loop of 24 frames on one mesh.
"""
SECONDS = 25
from harness import case, expect, near, metric, flagged, out, reset, main, use
use('blender-character-animation', 'blender-character-modeling', 'blender-cel-shading', 'blender-modeling')
import contextlib, io, json, math, os, struct, zlib
import bpy
import numpy as np
from mathutils import Vector
import toon as t, figure as f, motion as m, sheet


def refused(fn, *words):
    try: fn()
    except ValueError as e:
        expect(all(w in str(e) for w in words), f'refused, and does not say {words}: {e}'); return
    raise AssertionError(f'not refused: {words}')


def picture(path, colour, size=(32, 16), clear=True):
    """A square of one colour in the middle of a clear ground."""
    w, h = size; a = np.zeros((h, w, 4), np.float32)
    if not clear: a[..., 3] = 1
    a[h // 4:h * 3 // 4, w // 4:w * 3 // 4] = (*colour, 1)
    img = bpy.data.images.new('p', w, h, alpha=True); img.pixels.foreach_set(a.ravel()); img.filepath_raw = path; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return path


def colours(n=3):
    return [picture(out(f'c{i}.png'), c) for i, c in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))[:n])]


BOX = (-.2, .3, .2, .5)


def head():
    t.light((-.5, -.6, .6)); return f.Head(1.0, (0, 0, 0), material=t.toon('skin', '#ffe0cc'))


def bound(h):
    r = m.rig('rig', {'root': ((0, 0, -.3), (0, 0, 0), None), 'head': ((0, 0, 0), (0, 0, 1), 'root')})
    h.mesh.vertex_groups.new(name='head').add(range(len(h.mesh.data.vertices)), 1.0, 'REPLACE'); h.mesh.modifiers.new('rig', 'ARMATURE').object = r
    return r


def built(n=3, name='face', box=BOX):
    h = head(); r = bound(h); s = sheet.strip(colours(n), out('strip.png')); p = sheet.patch(h.mesh, s, name=name, box=box); sheet.face_control(r, p)
    return h, r, p


def offset(p):
    bpy.context.view_layer.update()
    mat = next(s.material for s in p.material_slots if s.material and sheet.SHEET in s.material)
    return mat.node_tree.nodes['frame'].inputs[1].default_value[0]


def found(*words):
    got = [str(n) for n in sheet.check(quiet=True) if all(w in str(n) for w in words)]
    return got


@case('strip lays frames side by side with a clear margin, and refuses frames that would not work')
def _():
    s = sheet.strip(colours(), out('s.png'), pad=2); img = bpy.data.images.load(s.path); a = sheet._pixels(img)
    expect(s.frames == 3 and (img.size[0], img.size[1]) == (3 * 36, 20), f'{s.frames} frames, {tuple(img.size)}')
    expect(a[:, [0, 35, 36, 71], 3].max() == 0 and a[10, 18, 0] > .9 and a[10, 54, 1] > .9 and a[10, 90, 2] > .9, 'the frames are not in order with a clear margin')
    full = picture(out('full.png'), (1, 0, 0)); img = bpy.data.images.load(full); a = sheet._pixels(img); a[:] = 1; a[0, 0] = 0; img.pixels.foreach_set(a.ravel()); img.save()
    s = sheet.strip([img, img], out('s.png')); a = sheet._pixels(bpy.data.images.load(s.path, check_existing=False))
    expect(a[:, [0, 35, 36, 71], 3].max() == 0 and a[[0, 19], :, 3].max() == 0, 'a frame drawn to its edges is given no clear margin')
    refused(lambda: sheet.strip([], out('s.png')), 'no frames')
    refused(lambda: sheet.strip([picture(out('o.png'), (1, 0, 0), clear=False)], out('s.png')), 'transparent')
    refused(lambda: sheet.strip([out('c0.png'), picture(out('big.png'), (1, 0, 0), size=(64, 16))], out('s.png')), 'one size')


@case('render draws the kit\'s faces into a strip in one window, and leaves the parts and the scene as they were')
def _():
    h = head(); mats = {k: t.flat(k, c) for k, c in dict(white='#ffffff', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46', inside='#a8404e', tongue='#f2828a').items()}
    parts = f.expressions(h, mats); eyes = [o for o in parts if o.name.startswith(('eye', 'iris', 'pupil', 'glint', 'lash', 'lower', 'fold', 'brow'))]
    before = (len(bpy.data.scenes), len(bpy.data.objects), [k.value for o in eyes for k in o.data.shape_keys.key_blocks])
    s = sheet.render(eyes, [{}, {'blink.L': 1, 'blink.R': 1}], out('eyes.png'), size=128)
    expect((len(bpy.data.scenes), len(bpy.data.objects), [k.value for o in eyes for k in o.data.shape_keys.key_blocks]) == before, 'render left something behind')
    img = bpy.data.images.load(s.path); a = sheet._pixels(img); w = img.size[0] // 2
    opened, shut = (a[:, :w, 3] > .5).sum(), (a[:, w:, 3] > .5).sum()
    expect(s.frames == 2 and shut > 20 and shut < .5 * opened, f'open eyes {opened} drawn pixels, shut {shut}')
    xs = [(o.matrix_world @ v.co).x for o in eyes for v in o.data.vertices]
    x0, z0, x1, z1 = s.box; expect(x0 < min(xs) and x1 > max(xs) and x1 - x0 < 1.35 * (max(xs) - min(xs)), f'the window {s.box} does not sit round the eyes')
    near((x1 - x0) / (z1 - z0), w / img.size[1], .06, 'the shape of the window against the shape of a frame')
    refused(lambda: sheet.render(eyes, [{'smile': 1}], out('e.png')), 'smile', 'blink.L')
    refused(lambda: sheet.render([], [{}], out('e.png')), 'parts')


@case('patch lies just off the head, shows one frame, and refuses a box that is not on the head')
def _():
    h = head(); s = sheet.strip(colours(), out('s.png'))
    refused(lambda: sheet.patch(h.mesh, s), 'box')
    refused(lambda: sheet.patch(h.mesh, s, box=(-2, 0, 2, 1)), 'past the head'); refused(lambda: sheet.patch(h.mesh, s, box=(3, 0, 4, 1)), 'past the head')
    clear = np.zeros((16, 32, 4), np.float32); img = bpy.data.images.new('clear', 32, 16, alpha=True); img.pixels.foreach_set(clear.ravel())
    refused(lambda: sheet.patch(h.mesh, sheet.strip([img], out('clear.png')), box=(3, 0, 4, 1)), 'everywhere')
    wide = sheet.patch(h.mesh, sheet.strip([picture(out('n.png'), (1, 0, 0), size=(160, 16))], out('n_s.png')), name='wide', box=(-.5, .3, .5, .5))
    xs = [v.co.x for v in wide.data.vertices]; expect(.2 < max(xs) < .48 and len(xs) < 1369, f'clear cells past the head are not left open: {len(xs)} points to x {max(xs):.2f}'); bpy.data.objects.remove(wide)
    p = sheet.patch(h.mesh, s, box=BOX); bpy.context.view_layer.update()
    gaps = []
    for v in p.data.vertices:
        ok, hit, _, _ = h.mesh.ray_cast(Vector((v.co.x, -3, v.co.z)), Vector((0, 1, 0))); gaps.append(hit.y - v.co.y)
    near(min(gaps), .006, .001, 'the least lift'); near(max(gaps), .006, .001, 'the most lift')
    near(max(d.uv.x for d in p.data.uv_layers['UVMap'].data), 1 / 3, 1e-6, 'the width of one frame in the UVs')
    expect(sum(f_.normal.y for f_ in p.data.polygons) < 0, 'the patch faces into the head')


@case('the bone picks whole frames, stops at the ends, goes with the head, and asks for what it needs')
def _():
    h, r, p = built(); b = r.pose.bones['face frame']; step = p.active_material[sheet.SHEET]['step']
    expect(r.data.bones['face frame'].parent.name == 'head' and 'face frame' in r.data.collections['face'].bones, 'not under the head, or not in its collection')
    for x, want in ((0, 0), (.4, 0), (.6, 1), (1, 1), (2, 2), (7, 2), (-3, 0)):
        b.location.x = x * step; near(offset(p), want / 3, 1e-5, f'the picture at {x} steps')
    limit = b.constraints[0]; was = limit.mute; limit.mute = True
    for x, want in ((7, 2), (-3, 0)):
        b.location.x = x * step; near(offset(p), want / 3, 1e-5, f'the picture at {x} steps with the limit off')
    limit.mute = was
    b.location = (step, .3, .2); bpy.context.view_layer.update(); here = b.matrix.translation - (r.pose.bones['head'].matrix @ r.data.bones['head'].matrix_local.inverted() @ r.data.bones['face frame'].head_local)
    near(here.length, step, 1e-5, 'how far the bone may go off its one axis')
    b.location = (step, 0, 0)
    m.pose(r, 'head', {1: (0, 0, 40)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    near(offset(p), 1 / 3, 1e-5, 'the picture on a turned head')
    ev = p.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; moved = max((ev.vertices[i].co - p.data.vertices[i].co).length for i in range(len(ev.vertices)))
    expect(moved > .05, f'the patch stayed behind when the head turned ({moved:.3f})')
    refused(lambda: sheet.face_control(r, p), 'already')
    s = sheet.strip(colours(2), out('s2.png')); q = sheet.patch(h.mesh, s, name='other', box=BOX)
    refused(lambda: sheet.face_control(r, q, bone='neck'), 'neck')
    refused(lambda: sheet.face_control(r, h.mesh), 'no face sheet')
    refused(lambda: sheet.key(r, 'other', {1: 0}), 'face_control')


@case('key holds each drawing, on twos, and closes the loop')
def _():
    h, r, p = built()
    refused(lambda: sheet.key(r, 'face', {1: 0, 4: 1}), 'twos')
    refused(lambda: sheet.key(r, 'face', {1: 3}), '0 to 2')
    refused(lambda: sheet.key(r, 'face', {1: 0.5}), '0 to 2')
    refused(lambda: sheet.key(r, 'face', {3: 1}, loop=24), 'frame 1')
    refused(lambda: sheet.key(r, 'face', {1: 0, 27: 1}, loop=24), '25')
    refused(lambda: sheet.key(r, 'face', {1: 0, 25: 1}, loop=24), 'again')
    m.clip(r, 'talk'); sheet.key(r, 'face', {1: 1, 9: 2, 13: 0}, loop=24)
    got = []
    for frame in (1, 4, 8, 9, 12, 13, 24, 25):
        bpy.context.scene.frame_set(frame); got.append(round(offset(p) * 3))
    expect(got == [1, 1, 1, 2, 2, 0, 0, 1], f'frames of the strip over the clip: {got}')
    with contextlib.redirect_stdout(io.StringIO()): expect(m.check_loop(r, 24), 'the loop does not close')
    sheet.key(r, 'face', {2: 1}, twos=False)


@case('check says nothing of a sound sheet, and each fault when it is there')
def _():
    def sound():
        reset(); h, r, p = built(); m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2}, loop=24); return h, r, p
    h, r, p = sound(); got = sheet.check(quiet=True); expect(not got, f'a sound sheet: {[str(n) for n in got]}')
    curve = next(c for c in m.of(r) if 'face frame' in c.data_path and c.array_index == 0)
    curve.keyframe_points[1].co.y *= 2; curve.update(); expect(found('strip of frames 0 to 2'), 'a key past the strip is not said')
    curve.keyframe_points[1].co.y = p.active_material[sheet.SHEET]['step'] * .5; curve.update(); expect(found('at 0.50'), 'a key between two frames is not said')
    h, r, p = sound()
    for c in m.of(r):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'
    expect(found('slides'), 'a key that slides is not said')
    h, r, p = sound(); cs = r.pose.bones['face frame'].constraints; cs.remove(cs[0]); expect(found('dragged past'), 'a bone with no limit is not said')
    h, r, p = sound(); p.active_material.node_tree.driver_remove('nodes["frame"].inputs[1].default_value'); expect(found('driver'), 'a lost driver is not said')
    h, r, p = sound(); p.data.transform(__import__('mathutils').Matrix.Translation((0, .03, 0))); expect(found('in the head'), 'a sunk patch is not said')
    h, r, p = sound(); p.data.transform(__import__('mathutils').Matrix.Translation((0, -.08, 0))); expect(found('floats'), 'a floating patch is not said')
    h, r, p = sound(); img = next(n.image for n in p.active_material.node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage')
    a = sheet._pixels(img); a[:, 36, :] = 1; img.pixels.foreach_set(a.ravel()); expect(found('very edge'), 'a frame that touches the next is not said')
    img.scale(107, 20); expect(found('not 3 frames'), 'a strip that does not divide is not said')
    reset(); expect(found('nothing was checked'), 'an empty scene is reported as sound')


def glb(path):
    d = open(path, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; return json.loads(d[20:20 + n]), d[28 + n:]


def track(g, data, node, path):
    def read(i):
        a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; k = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
        return [struct.unpack_from(f'<{k}f', data, v.get('byteOffset', 0) + a.get('byteOffset', 0) + 4 * k * i) for i in range(a['count'])]
    at = next(i for i, x in enumerate(g['nodes']) if x.get('name') == node)
    for an in g['animations']:
        for ch in an['channels']:
            if ch['target'].get('node') == at and ch['target']['path'] == path:
                s = an['samplers'][ch['sampler']]; return [x[0] for x in read(s['input'])], read(s['output'])
    return [], []


@case('frames have words, a key takes them, and a glance is a frame of other drawn parts')
def _():
    reset(); h = head(); mats = {k: t.flat(k, c) for k, c in dict(white='#ffffff', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46').items()}
    ahead = f.eyes(h, mats); aside = f.eyes(h, mats, look=(1, 0))
    for o in aside: o.hide_render = True                    # render shows each frame's own parts, whatever was set
    s = sheet.render(ahead, [{}, (aside, {})], out('glance.png'), size=192)
    a = sheet._pixels(bpy.data.images.load(s.path, check_existing=False)); w = a.shape[1] // 2
    moved = int((np.abs(a[:, :w] - a[:, w:]).max(axis=2) > .3).sum())
    expect(moved > 40, f'the glance is the same picture as the look ahead ({moved} pixels differ)')
    expect(all(not o.hide_render for o in ahead) and all(o.hide_render for o in aside), 'the parts are not left as they were')
    expect(s.names == ['rest', 'look 1'], f'the words are {s.names}')
    ahead_ = f.expressions(head(), mats | {k: t.flat(k, c) for k, c in dict(inside='#a8404e', tongue='#f2828a').items()}); ahead_ = [o for o in ahead_ if not o.name.startswith(('mouth', 'tongue', 'lip', 'crease'))]
    wink = sheet.render(ahead_, [{}, {'blink.L': 1}], out('wink.png'), size=192); a = sheet._pixels(bpy.data.images.load(wink.path, check_existing=False)); w = a.shape[1] // 2
    halves = [int((np.abs(a[:, i * w // 2:(i + 1) * w // 2] - a[:, w + i * w // 2:w + (i + 1) * w // 2]).max(axis=2) > .3).sum()) for i in (0, 1)]
    expect(wink.names == ['rest', 'blink.L'] and max(halves) > 40 and min(halves) == 0, f'a wink shuts one eye: {halves} pixels change left and right, words {wink.names}')
    reset(); h, r, p = built(); words = list(p.active_material[sheet.SHEET]['names'])
    m.clip(r, 'talk'); sheet.key(r, 'face', {1: words[0], 9: words[2]}, loop=24); b = r.pose.bones['face frame']; step = p.active_material[sheet.SHEET]['step']
    bpy.context.scene.frame_set(9); near(b.location.x, 2 * step, 1e-6, 'the bone at frame 9, keyed by its word')
    refused(lambda: sheet.key(r, 'face', {1: 'wink'}), 'wink', words[0])


@case('a smile barely open is filled under its lip line, with no corner, and so is the tongue, when band=True asks for it')
def _():
    reset(); h = head(); mats = {k: t.flat(k, c) for k, c in dict(line='#8c3b46', inside='#a8404e', tongue='#f2828a').items()}
    z, width, smile = h.face['mouth_z'], h.face['mouth_width'] * 1.15, 1.3
    made = f.mouth(h, mats, smile=smile, width=width, open=.03, band=True)
    for o in made:
        if o.name.startswith(('mouth', 'tongue')):
            over = max(v.co.z - (z + smile * .030 * ((2 * v.co.x / width) ** 2 - .45)) for v in o.data.vertices)
            expect(over < .001, f'{o.name} rises {over:.4f} over the lip line')


def png16(path, rgba, size=(32, 16)):
    """A 16-bit PNG written by hand: the colour in the middle of a clear ground."""
    w, h = size; a = np.zeros((h, w, 4)); a[h // 4:h * 3 // 4, w // 4:w * 3 // 4] = rgba
    def chunk(k, d): return struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    rows = b''.join(b'\0' + (a[j] * 65535).round().astype('>u2').tobytes() for j in range(h))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
    return path


def corners(path, w=64, h=32):
    """A different colour in each corner of a square in the middle: upside down or mirrored shows."""
    a = np.zeros((h, w, 4), np.float32)
    for (y, x), c in zip(((0, 0), (0, 1), (1, 0), (1, 1)), ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0))):       # low left, low right, top left, top right
        a[h // 8 + y * h * 3 // 8:h // 2 + y * h * 3 // 8, w // 8 + x * w * 3 // 8:w // 2 + x * w * 3 // 8] = (*c, 1)
    img = bpy.data.images.new('p', w, h, alpha=True); img.pixels.foreach_set(a.ravel()); img.filepath_raw = path; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return path


def loaded(path):
    img = bpy.data.images.load(path, check_existing=False); a = sheet._pixels(img); bpy.data.images.remove(img); return a


def texture(p): return next(n for n in p.active_material.node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage')


@case('a 16-bit picture keeps its colours, the margin grows with the frame, and a strip made again shows the new pictures')
def _():
    for al in (1.0, .6):
        s = sheet.strip([png16(out('deep.png'), (188 / 255, 137 / 255, 89 / 255, al))], out('s16.png'), pad=0); got = loaded(s.path)[8, 16] * 255
        expect(np.abs(got - (188, 137, 89, al * 255)).max() < 2.5, f'a 16-bit (188, 137, 89, {al * 255:.0f}) arrives as {got.round()}')
    wide = sheet.strip([corners(out('w.png'), 320, 160)], out('s.png')); expect(loaded(wide.path).shape[:2] == (164, 360) and wide.pad == 20, f'a 320 pixel frame gets {wide.pad} pixels of margin')
    expect(loaded(sheet.strip([out('w.png')], out('s.png'), pad=5).path).shape[:2] == (164, 330), 'pad= is not taken')
    expect(wide.names == ['w'], f'the words are the pictures\' names, not {wide.names}')
    red, green = picture(out('r.png'), (1, 0, 0)), picture(out('g.png'), (0, 1, 0)); h = head()
    sheet.patch(h.mesh, sheet.strip([red, red], out('a.png')), box=BOX); q = sheet.patch(h.mesh, sheet.strip([green, red], out('a.png')), name='b', box=BOX)
    got = sheet._pixels(texture(q).image)[10, 18, :3]; expect(got[1] > .9 and got[0] < .1, f'made again under one path, the patch still shows {got}')


@case('the patch shows the picture the right way round, packed, clear at the back, and as far off and as fine as asked')
def _():
    h = head(); s = sheet.strip([corners(out('k.png'))], out('s.png')); p = sheet.patch(h.mesh, s, box=BOX, lift=.02, cuts=6)
    img, mat = texture(p).image, p.active_material
    expect(img.packed_file and texture(p).extension == 'CLIP' and mat.use_backface_culling and mat.surface_render_method == 'BLENDED', 'not packed, repeating, seen from behind or dithered')
    expect(len(p.data.vertices) == 49, f'cuts=6 gives {len(p.data.vertices)} points'); ok, hit, _, _ = h.mesh.ray_cast(Vector((0, -3, .3)), Vector((0, 1, 0))); near(hit.y - p.data.vertices[3].co.y, .02, 1e-4, 'lift=')
    a = seen(out('k_seen.png')); at = lambda x, z: tuple(int(v > .6) for v in a[int((z - .5) / 1.1 * 110 + 55), int(x / 1.1 * 110 + 55), :3])
    got = [at(-.08, .35), at(.08, .35), at(-.08, .45), at(.08, .45)]
    expect(got == [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0)], f'low left, low right, top left, top right show {got}')


@case('render is not overruled by keys or drivers on the shape keys, and touches no file of yours')
def _():
    h = head(); mats = {k: t.flat(k, c) for k, c in dict(white='#ffffff', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46', inside='#a8404e', tongue='#f2828a').items()}
    parts = f.expressions(h, mats); eyes = [o for o in parts if not o.name.startswith(('mouth', 'tongue', 'lip', 'crease'))]; f.express(eyes, {}, frame=1)
    first = eyes[0].data.shape_keys; other = next(o for o in eyes if o is not eyes[0] and 'blink.R' in o.data.shape_keys.key_blocks).data.shape_keys
    d = other.key_blocks['blink.R'].driver_add('value').driver; d.expression = '0'
    mine = picture(out('e.00.png'), (1, 0, 1)); before = open(mine, 'rb').read(); action = first.animation_data.action
    s = sheet.render(eyes, [{}, {'blink.L': 1, 'blink.R': 1}], out('e.png'), size=128); a = loaded(s.path); w = a.shape[1] // 2
    halves = lambda i: [int((a[:, i * w + k * w // 2:i * w + (k + 1) * w // 2, 3] > .5).sum()) for k in (0, 1)]
    expect(all(shut < .5 * opened for opened, shut in zip(halves(0), halves(1))), f'open {halves(0)} and shut {halves(1)} pixels, left and right')
    expect(open(mine, 'rb').read() == before and sorted(x for x in os.listdir(os.path.dirname(mine)) if x.startswith('e.')) == ['e.00.png', 'e.png'], 'a file of yours is gone or one is left behind')
    expect(first.animation_data.action == action and not other.animation_data.drivers[0].mute, 'the keys and drivers are not given back')
    white = a[(a[..., 3] > .99) & (a[..., :3].min(axis=2) > .9)]; expect(len(white) and white[:, :3].min(axis=1).max() > .995, f'white is {white[:, :3].max(axis=0) if len(white) else None}: the view is not Standard')
    refused(lambda: sheet.render(eyes, [{'nope': 1}], out('e.png')), 'nope'); expect(first.animation_data.action == action, 'a refusal takes the action')


@case('the control bone is listed, locked and level, a second sits above it, and nothing else is changed')
def _():
    h = head(); r = bound(h); other = bpy.data.objects.new('other', None); bpy.context.scene.collection.objects.link(other)
    bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='POSE'); bpy.context.view_layer.objects.active = other
    for name in ('eyes', 'mouth'): sheet.face_control(r, sheet.patch(h.mesh, sheet.strip(colours(), out(f'{name}.png')), name=name, box=BOX))
    expect(bpy.context.view_layer.objects.active == other and r.mode == 'POSE', f'active {bpy.context.view_layer.objects.active.name}, rig in {r.mode} mode')
    a, b = r.data.bones['eyes frame'], r.data.bones['mouth frame']; p = r.pose.bones['eyes frame']
    expect(list(r['order'])[-2:] == ['eyes frame', 'mouth frame'], f'order: {list(r["order"])}')
    expect(list(p.lock_location) == [False, True, True] and all(p.lock_rotation) and all(p.lock_scale), 'the locks are gone')
    near((a.matrix_local.to_3x3().col[0] - Vector((1, 0, 0))).length, 0, 1e-5, 'how far the axis is from the world\'s X')
    expect(b.head_local.z > a.tail_local.z, 'the two bones sit on each other')
    long = sheet.patch(h.mesh, sheet.strip(colours(), out('l.png')), name='ь' * 30, box=BOX); bones = len(r.data.bones)
    refused(lambda: sheet.face_control(r, long), 'shorter'); expect(len(r.data.bones) == bones, 'a refused name leaves a bone behind')
    p_ = next(o for o in bpy.context.scene.objects if o.name == 'eyes'); p_.active_material.node_tree.driver_remove(sheet.LOC)
    expect(sheet.face_control(r, p_) == 'eyes frame' and len(r.data.bones) == bones, 'a lost driver is not laid again on its bone')
    got = [str(n) for n in sheet.check(quiet=True) if n.severity == 'must fix' and str(n).startswith('eyes')]; expect(not got, f'still faulted after laying the driver again: {got}')


@case('key replaces the range of a loop, starts where asked, and takes a quoted name')
def _():
    h, r, p = built(name='eyes "L"'); m.clip(r, 'talk')
    def got(frames):
        out_ = []
        for fr in frames: bpy.context.scene.frame_set(fr); out_.append(round(offset(p) * 3))
        return out_
    sheet.key(r, 'eyes "L"', {1: 0, 9: 1, 11: 0}, loop=24); expect(got((8, 9, 10, 11)) == [0, 1, 1, 0], f'with a quote in the name: {got((8, 9, 10, 11))}')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): sheet.key(r, 'eyes "L"', {1: 0, 13: 2, 15: 0}, loop=24)
    expect(got((9, 13, 15)) == [0, 2, 0] and 'replaced' in said.getvalue(), f'keyed again: {got((9, 13, 15))}, said {said.getvalue()!r}')
    sheet.key(r, 'eyes "L"', {5: 1}); expect(got((5, 13)) == [1, 2], 'without loop= the keys are not added to those there')
    m.clip(r, 'late'); sheet.key(r, 'eyes "L"', {3: 1, 9: 2}, loop=12, start=3)
    xs = sorted(k.co.x for c in m.of(r) for k in c.keyframe_points if c.array_index == 0); expect(xs == [3, 9, 15], f'a loop from 3: keys at {xs}')
    expect(not sheet.check(quiet=True), f'{[str(n) for n in sheet.check(quiet=True)]}')


@case('check says each fault of the wiring, and nothing when a rig or bone is renamed or there are two figures')
def _():
    def sound():
        reset(); h, r, p = built(); m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2}, loop=24); return h, r, p
    def said(*words): got = found(*words); return got
    drv = lambda p: p.active_material.node_tree.animation_data.drivers[0]
    h, r, p = sound(); drv(p).mute = True; expect(said('muted'), 'a muted driver is not said')
    h, r, p = sound(); drv(p).driver.expression = '0'; expect(said('no longer picks'), 'a changed expression is not said')
    h, r, p = sound(); drv(p).driver.variables[0].targets[0].bone_target = 'head'; expect(said('not the bone of this sheet'), 'a driver that reads the head is not said')
    h, r, p = sound(); r.pose.bones['face frame'].constraints[0].max_x = 99; expect(said('dragged past'), 'a limit opened to 99 is not said')
    h, r, p = sound(); c = r.pose.bones['face frame'].constraints[0]; c.max_x *= 3; expect(said('dragged past'), 'a limit three times as wide is not said')
    h, r, p = sound(); r.pose.bones['face frame'].constraints[0].mute = True; expect(said('dragged past'), 'a muted limit is counted')
    h, r, p = sound(); p.data.uv_layers.new(name='x'); p.data.uv_layers['UVMap'].name = 'Other'; expect(said('UV map'), 'a renamed UV map is not said')
    refused(lambda: sheet.write(out('x.glb'), r), 'UV map')
    h, r, p = sound(); nt = p.active_material.node_tree; nt.links.remove(texture(p).inputs['Vector'].links[0]); expect(said('no longer moved'), 'an unlinked Mapping node is not said')
    h, r, p = sound(); p.modifiers.clear(); p.parent = None; expect(said('not bound'), 'a patch without its armature is not said')
    h, r, p = sound(); bpy.data.objects.remove(h.mesh); expect(said('head it was laid on'), 'a deleted head is not said')
    h, r, p = sound(); texture(p).image = None; expect(said('picture is gone'), 'a missing picture is not said')
    h, r, p = sound(); r.name = 'fox'; h.mesh.name = 'face of the fox'
    got = sheet.check(quiet=True); expect(not got, f'renamed rig and head: {[str(n) for n in got]}'); sheet.key(r, 'face', {1: 1}, loop=24)
    r.data.bones['face frame'].name = 'wink'; got = [str(n) for n in sheet.check(quiet=True)]
    if got:                                                 # Blender 5.3 leaves the driver of a renamed bone invalid; 5.0 keeps it working
        expect(said('no longer picks', 'face_control'), f'{got}'); expect(sheet.face_control(r, p) == 'wink', 'the driver is not laid again on the renamed bone')
    got = sheet.check(quiet=True); expect(not got, f'after laying it again: {[str(n) for n in got]}'); sheet.key(r, 'face', {1: 0, 9: 2}, loop=24); bpy.context.scene.frame_set(9); near(offset(p), 2 / 3, 1e-5, 'the picture after the rename')
    h, r, p = sound(); p.active_material.node_tree.driver_remove(sheet.LOC); refused(lambda: sheet.write(out('n.glb'), r), 'face_control'); refused(lambda: sheet.write(out('n.glb')), 'no control')
    h, r, p = sound(); bpy.data.libraries.write(out('fig.blend'), {r, h.mesh, p})
    with bpy.data.libraries.load(out('fig.blend')) as (there, here): here.objects = list(there.objects)
    for o in here.objects: bpy.context.scene.collection.objects.link(o)
    again = next(o for o in here.objects if o.type == 'ARMATURE'); got = [str(n) for n in sheet.check(quiet=True)]
    expect(not got, f'the same figure appended: {got}'); sheet.key(again, 'face', {1: 1}, loop=24)
    h, r, p = sound(); r2 = r.copy(); r2.data = r.data.copy(); r2.animation_data.action = None; bpy.context.scene.collection.objects.link(r2)
    q = sheet.patch(h.mesh, sheet.strip(colours(2), out('two.png')), box=BOX); r2.data.bones['face frame'].name = 'unused'; del r2.data.bones['unused'][sheet.SHEET]
    sheet.face_control(r2, q); m.clip(r, 'a'); sheet.key(r, 'face', {1: 2}, loop=24); m.clip(r2, 'b'); sheet.key(r2, 'face', {1: 1}, loop=24)
    got = [str(n) for n in sheet.check(quiet=True)]; expect(not got, f'two figures, strips of 3 and 2: {got}')
    refused(lambda: sheet.write(out('both.glb')), 'rig=')
    one = json.load(open(sheet.write(out('one.glb'), r2)))['sheets']; expect([x['frames'] for x in one] == [2], f'write(glb, rig) lists {one}')


@case('a patch laid on a posed head sits on it, and one joined into a head with its own UV map is read through that map')
def _():
    h = head(); r = bound(h); m.pose(r, 'head', {1: (0, 0, 30)}); bpy.context.scene.frame_set(1); h.mesh.data.uv_layers.new(name='Body')
    p = sheet.patch(h.mesh, sheet.strip(colours(), out('s.png')), box=BOX); sheet.face_control(r, p)
    got = sheet.check(quiet=True); expect(not got, f'laid while the head is turned: {[str(n) for n in got]}'); expect(r.data.pose_position == 'POSE', 'the rig is left in its rest pose')
    for o in bpy.context.view_layer.objects: o.select_set(o in (p, h.mesh))
    bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.join()
    expect([x.name for x in h.mesh.data.uv_layers] == ['Body'], f'maps after the join: {[x.name for x in h.mesh.data.uv_layers]}')
    got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')


@case('the side file lists the keys of each clip, in seconds from its start, with the words and the step of the file')
def _():
    h, r, p = built(); step = p.active_material[sheet.SHEET]['step']
    m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2, 13: 1}, loop=24); m.clip(r, 'look'); sheet.key(r, 'face', {3: 2, 7: 0}, start=1)
    said = json.load(open(sheet.write(out('c.glb'), r)))['sheets'][0]; fps = bpy.context.scene.render.fps
    want = {'talk': [[0, 0], [8 / fps, 2], [12 / fps, 1], [24 / fps, 0]], 'look': [[0, 2], [4 / fps, 0]]}
    got = said['clips']; expect(set(got) == set(want) and all(np.allclose(got[k], want[k], atol=1e-4) for k in want), f'clips: {got}')
    near(said['step'], step, 1e-5, 'the step'); expect(said['names'] == ['c0', 'c1', 'c2'] and said['node'] == 'face frame', f'{said}')


@case('the sheets of the standard head are sound, and a patch is judged where it draws')
def _():
    t.light((-.5, -.6, .6)); h = f.Head.from_cuts(size=1.0, material=t.toon('skin', '#ffe0cc')); mats = {k: t.flat(k, c) for k, c in dict(white='#ffffff', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46', inside='#a8404e', tongue='#f2828a').items()}
    r = bound(h); parts = f.expressions(h, mats); eyes = [o for o in parts if not o.name.startswith(('mouth', 'tongue', 'lip', 'crease'))]
    strip = sheet.render(eyes, [{}, {'blink.L': 1, 'blink.R': 1}], out('std.png'), size=384)
    for o in parts: bpy.data.objects.remove(o)
    p = sheet.patch(h.mesh, strip, name='eyes'); sheet.face_control(r, p); got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')
    p.data.transform(__import__('mathutils').Matrix.Translation((0, .03, 0))); expect(found('in the head'), 'a sunk patch is not said')


FACE = dict(white='#ffffff', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46', inside='#a8404e', tongue='#f2828a')


def drawn_eyes(h):
    parts = f.expressions(h, {k: t.flat(k, c) for k, c in FACE.items()})
    return parts, [o for o in parts if not o.name.startswith(('mouth', 'tongue', 'lip', 'crease'))]


def gaps(h, p):
    """How far each point of a patch stands before the bare skin."""
    bpy.context.view_layer.update(); got = []
    with sheet._no_outline(h.mesh):
        skin = sheet._skin(h.mesh)
        for v in p.data.vertices: got.append(skin.ray_cast(Vector((v.co.x, -3, v.co.z)), Vector((0, 1, 0)))[0].y - v.co.y)
    return got


@case('an ink line is no skin: a patch is laid and checked under it, whether the line came before or after')
def _():
    def by_hand(o, width):                                  # an outline of one's own: the skin's material on it, so only the modifier tells
        x = o.modifiers.new('rim', 'SOLIDIFY'); x.thickness, x.offset, x.use_flip_normals, x.use_rim = width, 1, True, False
    for before, line in ((True, t.ink), (False, t.ink), (True, t.ink_mesh), (True, by_hand), (False, by_hand)):
        reset(); h = head(); r = bound(h)
        if before: line(h.mesh, .008)
        p = sheet.patch(h.mesh, sheet.strip(colours(), out('s.png')), box=BOX); sheet.face_control(r, p)
        if not before: line(h.mesh, .008)
        what = f'{line.__name__} {"before" if before else "after"}'
        got = sheet.check(quiet=True); expect(not got, f'{what}: {[str(n) for n in got]}')
        g = gaps(h, p); near(min(g), .006, .001, f'{what}: the least lift'); near(max(g), .006, .001, f'{what}: the most lift')
        expect(all(x.show_viewport for x in h.mesh.modifiers), f'{what}: the line is left switched off')


@case('a strip drawn and a patch laid while the head is turned are as at rest, and the pose is put back')
def _():
    reset(); h = head(); r = bound(h); parts, eyes = drawn_eyes(h)
    for o in eyes:
        o.vertex_groups.new(name='head').add(range(len(o.data.vertices)), 1.0, 'REPLACE'); o.modifiers.new('rig', 'ARMATURE').object = r
    still = sheet.render(eyes, [{}], out('still.png'), size=128)
    m.pose(r, 'head', {1: (0, 12, 12)}); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    turned = sheet.render(eyes, [{}], out('turned.png'), size=128)
    expect(np.allclose(still.box, turned.box, atol=1e-4), f'the window moves with the pose: {still.box} and {turned.box}')
    a, b = loaded(still.path), loaded(turned.path); expect(a.shape == b.shape and np.abs(a - b).mean() < .002, 'the drawing is turned with the head')
    expect(r.data.pose_position == 'POSE', 'render leaves the rig at rest')
    for o in eyes: o.parent = r; o.parent_type = 'BONE'; o.parent_bone = 'head'; o.modifiers.clear()
    bpy.context.view_layer.update(); hung = sheet.render(eyes, [{}], out('hung.png'), size=128)
    r.data.pose_position = 'REST'; bpy.context.view_layer.update(); want = sheet.render(eyes, [{}], out('want.png'), size=128); r.data.pose_position = 'POSE'
    expect(np.allclose(hung.box, want.box, atol=1e-4), f'parts hung on the bone are drawn posed: {hung.box} and {want.box}')


@case('the control bone carries no skin: bind_auto leaves it out, and check says weight on it')
def _():
    h, r, p = built(); bpy.ops.mesh.primitive_uv_sphere_add(radius=.6, location=(0, 0, .6), segments=24, ring_count=16); hair = bpy.context.object
    m.bind_auto(hair, r); g = hair.vertex_groups.get('face frame')
    on = sum(1 for v in hair.data.vertices for x in v.groups if g and x.group == g.index and x.weight > .001)
    expect(not on, f'bind_auto ties {on} points to the control bone'); got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')
    hair.vertex_groups.new(name='face frame').add([0, 1, 2], .3, 'REPLACE')
    expect(found('3 points', 'must fix') or [n for n in sheet.check(quiet=True) if n.severity == 'must fix' and '3 points' in str(n)], 'weight on the control bone is not said')


def two(path, first, second, size=(128, 64)):
    """Two frames, each with a block in one place, given as shares of the frame: (u0, v0, u1, v1), v up."""
    w, h = size; frames = []
    for i, where in enumerate((first, second)):
        a = np.zeros((h, w, 4), np.float32)
        if where: u0, v0, u1, v1 = where; a[int(v0 * h):int(v1 * h), int(u0 * w):int(u1 * w)] = (1, 0, 0, 1)
        img = bpy.data.images.new(f'two{i}', w, h, alpha=True); img.pixels.foreach_set(a.ravel()); frames.append(img)
    s = sheet.strip(frames, path, pad=0)
    for img in frames: bpy.data.images.remove(img)
    return s


@case('the cells a patch leaves open and the cells check judges are those that some frame draws, the right way up and round')
def _():
    h = head(); wide = (-.45, .02, .45, .5)                  # the lower corners hang past the chin
    for where in ((0, 0, .1, .15), (.9, 0, 1, .15)):         # drawn only by the second frame, low left or low right
        refused(lambda: sheet.patch(h.mesh, two(out('lo.png'), (.45, .4, .55, .6), where), box=wide), 'with a drawing on it')
    p = sheet.patch(h.mesh, two(out('hi.png'), (.45, .4, .55, .6), (.15, .8, .3, .95)), name='hi', box=wide)
    r = bound(h); sheet.face_control(r, p); got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')
    img = texture(p).image; a = sheet._pixels(img); kept = a.copy(); a[2:6, 3:9] = 1; img.pixels.foreach_set(a.ravel())
    expect(found('no face'), 'a drawing added in an open cell is not said'); img.pixels.foreach_set(kept.ravel())
    bpy.data.objects.remove(p)
    p = sheet.patch(h.mesh, two(out('d.png'), (.2, .2, .35, .4), (.65, .65, .8, .85)), name='d', box=BOX); sheet.face_control(r, p)
    was = [v.co.y for v in p.data.vertices]
    def sunk(x0, z0, x1, z1):
        for v, y in zip(p.data.vertices, was): v.co.y = y + (.03 if x0 < v.co.x < x1 and z0 < v.co.z < z1 else 0)
        p.data.update(); return bool(found('in the head'))
    at = lambda u, v: (BOX[0] + (BOX[2] - BOX[0]) * u, BOX[1] + (BOX[3] - BOX[1]) * v)
    got = [sunk(*at(u - .06, v - .06), *at(u + .06, v + .06)) for u, v in ((.27, .3), (.72, .75), (.72, .3), (.27, .75))]
    expect(got == [True, True, False, False], f'sunk where frame 1 draws, where frame 2 draws, and in two clear places: {got}')


@case('a figure copied with Shift+D is told to have its own material, and face_control gives it one')
def _():
    h, r, p = built()
    for o in bpy.context.view_layer.objects: o.select_set(o in (r, h.mesh, p))
    bpy.context.view_layer.objects.active = r; bpy.ops.object.duplicate()
    r2, q = bpy.data.objects['rig.001'], bpy.data.objects['face.001']
    got = [str(n) for n in sheet.check(quiet=True)]; expect(len(got) == 1 and 'share one material' in got[0] and 'face_control(rig.001' in got[0], f'{got}')
    sheet.face_control(r2, q); got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')
    expect(p.active_material != q.active_material and q.active_material[sheet.SHEET]['skin'] != h.mesh, 'one material, or the copy is judged against the first head')
    r.pose.bones['face frame'].location.x = p.active_material[sheet.SHEET]['step'] * 2; r2.pose.bones['face frame'].location.x = p.active_material[sheet.SHEET]['step']
    near(offset(p), 2 / 3, 1e-5, 'the first face'); near(offset(q), 1 / 3, 1e-5, 'the second face')


@case('a driver laid again keeps the step, and what cannot be done is refused in words')
def _():
    h, r, p = built(); step = p.active_material[sheet.SHEET]['step']
    bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='EDIT'); b = r.data.edit_bones['head']; b.tail = b.head + (b.tail - b.head) * .6; bpy.ops.object.mode_set(mode='OBJECT')
    p.active_material.node_tree.driver_remove(sheet.LOC); sheet.face_control(r, p); near(p.active_material[sheet.SHEET]['step'], step, 1e-6, 'the step laid again')
    q = sheet.patch(h.mesh, sheet.strip(colours(), out('q.png')), name='q', box=BOX); bones = len(r.data.bones); other = bpy.data.objects.new('other', None); bpy.context.scene.collection.objects.link(other)
    bpy.context.view_layer.objects.active = other; r.hide_viewport = True
    refused(lambda: sheet.face_control(r, q), 'hidden'); expect(len(r.data.bones) == bones and bpy.context.view_layer.objects.active == other, 'a refusal changes the scene')
    r.hide_viewport = False; s = sheet.strip(colours(), '//rel.png'); expect(os.path.isabs(s.path) and os.path.isfile(s.path), f'{s.path}'); os.remove(s.path)
    long = sheet.strip([picture(out('l.png'), (1, 0, 0), size=(1400, 16))] * 3, out('long.png')); sheet.face_control(r, sheet.patch(h.mesh, long, name='long', box=BOX))
    expect(found('4096'), 'a strip of over 4096 pixels is not said')


@case('the side file starts a clip where the exporter does, counts time as it does, and lists a clip with no face keys')
def _():
    h, r, p = built(); m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2, 15: 1}); act = r.animation_data.action
    act.use_frame_range = True; act.frame_start, act.frame_end = 7, 25
    m.clip(r, 'walk'); m.pose(r, 'head', {1: (0, 0, 0), 25: (0, 0, 10)})
    sc = bpy.context.scene; sc.render.fps_base = 2.0; rate = sc.render.fps * 2.0
    got = json.load(open(sheet.write(out('c.glb'), r)))['sheets'][0]['clips']
    expect(set(got) == {'talk', 'walk'} and got['walk'] == [], f'{got}')
    expect(np.allclose(got['talk'], [[-6 / rate, 0], [2 / rate, 2], [8 / rate, 1]], atol=1e-4), f'times from the start of the range: {got["talk"]}')
    expect(found('base of 2'), 'a base of the frame rate is not said')
    if hasattr(bpy.ops.export_scene, 'gltf'):
        with contextlib.redirect_stdout(io.StringIO()): m.export_gltf(out('b.glb'), r)
        g, data = glb(out('b.glb')); an = next(x for x in g['animations'] if x['name'] == 'talk')
        longest = max(g['accessors'][x['input']]['max'][0] for x in an['samplers']); near(longest, 18 / rate, 1e-3, 'how long the exporter writes the clip')


@case('the tongue of a head with age= is filled in columns, as its mouth is')
def _():
    reset(); h = f.Head(1.0, (0, 0, 0), age=8, material=t.flat('skin', '#ffe0cc')); mats = {k: t.flat(k, c) for k, c in dict(line='#8c3b46', inside='#a8404e', tongue='#f2828a').items()}
    got = {o.name: len(o.data.vertices) for o in f.mouth(h, mats, open=.6)}; expect(got['tongue'] == 105, f'{got}')


@case('a .glb holds the strips with their alpha and the bones\' keys, and the file beside it says how to read them')
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): return
    h, r, p = built(); m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2, 13: 1}, loop=24)
    refused(lambda: (reset(), sheet.write(out('none.glb'))), 'no face sheet')
    h, r, p = built(); m.clip(r, 'talk'); sheet.key(r, 'face', {1: 0, 9: 2, 13: 1}, loop=24); bpy.context.scene.frame_set(1)
    with contextlib.redirect_stdout(io.StringIO()): m.export_gltf(out('face.glb'), r)
    said = json.load(open(sheet.write(out('face.glb'))))['sheets']; g, data = glb(out('face.glb'))
    mat = next(x for x in g['materials'] if x['name'] == 'face')
    expect(mat.get('alphaMode') == 'BLEND' and 'KHR_materials_unlit' in mat.get('extensions', {}), f'the patch arrives as {mat}')
    times, moves = track(g, data, said[0]['node'], 'translation'); fps = bpy.context.scene.render.fps
    s = said[0]; frames = {round(x * fps) + 1: round(sum((v[i] - s['rest'][i]) * s['axis'][i] for i in range(3)) / s['step']) for x, v in zip(times, moves)}
    got = [frames.get(k) for k in (1, 8, 9, 12, 13, 24, 25)]
    rest = next(x for x in g['nodes'] if x.get('name') == s['node']).get('translation', [0, 0, 0])
    expect(max(abs(a - c) for a, c in zip(s['rest'], rest)) < 1e-4, f'the side file says the bone rests at {s["rest"]}, the .glb at {rest}')
    expect(s['frames'] == 3 and got == [0, 0, 2, 2, 1, 1, 0], f'read from the file as its side file says: {got}')


def seen(path):
    sc = bpy.context.scene; cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 1.1; eye = bpy.data.objects.new('c', cam); sc.collection.objects.link(eye)
    eye.location = (0, -4, .5); eye.rotation_euler = (math.pi / 2, 0, 0); sc.camera = eye
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 8; sc.render.resolution_x = sc.render.resolution_y = 110; sc.view_settings.view_transform = 'Standard'; sc.render.filepath = path
    bpy.ops.render.render(write_still=True); img = bpy.data.images.load(path, check_existing=False); a = sheet._pixels(img); bpy.data.images.remove(img)
    bpy.data.objects.remove(eye); return a


@case('a blink and a mouth over 24 frames, on one mesh: the picture changes where it is keyed and comes back', slow=True)
def _():
    h = head(); r = bound(h)
    eyes = sheet.patch(h.mesh, sheet.strip(colours(2), out('eyes.png')), name='eyes', box=(-.2, .4, .2, .55))
    mouth = sheet.patch(h.mesh, sheet.strip([picture(out(f'm{i}.png'), c) for i, c in enumerate(((0, 0, 1), (1, 1, 0), (1, 0, 1)))], out('mouth.png')), name='mouth', box=(-.1, .12, .1, .24))
    for p in (eyes, mouth): sheet.face_control(r, p)
    for o in bpy.context.view_layer.objects: o.select_set(o in (eyes, mouth, h.mesh))
    bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.join()
    expect([o for o in bpy.data.objects if o.type == 'MESH'] == [h.mesh], 'not one mesh')
    m.clip(r, 'talk'); sheet.key(r, 'eyes', {1: 0, 9: 1, 11: 0}, loop=24); sheet.key(r, 'mouth', {1: 0, 5: 1, 13: 2, 19: 0}, loop=24)
    got = sheet.check(quiet=True); expect(not got, f'{[str(n) for n in got]}')
    with contextlib.redirect_stdout(io.StringIO()): expect(m.check_loop(r, 24), 'the loop does not close')
    def at(frame):
        bpy.context.scene.frame_set(frame); a = seen(out(f'f{frame}.png'))
        px = lambda x, z: a[int((z - .5) / 1.1 * 110 + 55), int(x / 1.1 * 110 + 55), :3]
        name = lambda c: {(1, 0, 0): 'red', (0, 1, 0): 'green', (0, 0, 1): 'blue', (1, 1, 0): 'yellow', (1, 0, 1): 'pink'}.get(tuple(int(v > .6) for v in c), str(np.round(c, 2)))
        return name(px(0, .475)), name(px(0, .18))
    want = {1: ('red', 'blue'), 5: ('red', 'yellow'), 9: ('green', 'yellow'), 11: ('red', 'yellow'), 13: ('red', 'pink'), 24: ('red', 'blue'), 25: ('red', 'blue')}
    got = {k: at(k) for k in want}
    expect(got == want, f'(eyes, mouth) by frame: {got}')


main()
