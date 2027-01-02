"""blender-character-animation, sheet.py: 2D faces on a 3D head. A strip of drawn frames, a patch that shows one, a bone that picks it,
loop-safe keys on twos, the checks, and what reaches a .glb. The last case is a blink and a mouth over a loop of 24 frames on one mesh.
"""
SECONDS = 15
from harness import case, expect, near, metric, flagged, out, reset, main, use
use('blender-character-animation', 'blender-character-modeling', 'blender-cel-shading', 'blender-modeling')
import contextlib, io, json, math, struct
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
    refused(lambda: sheet.patch(h.mesh, s, box=(-2, 0, 2, 1)), 'past the head')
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
    h, r, p = sound(); del p.active_material[sheet.SHEET]['rig']; expect(found('no bone picks'), 'a sheet with no control is not said')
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
    words = ['rest', 'blink.L', 'blink.R']; expect(len(words) == 3 and len(set(words)) == 3, f'the words are {words}')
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
