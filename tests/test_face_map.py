"""blender-cel-shading, the face shadow map (face_map.py): the picture says the drawn shapes, the shade moves without a jump under any sun,
it follows the head, it leaves Blender in the look file and the .glb, Godot draws the same shade, and check() names each way it can be
wrong. Renders are Cycles at one sample (a toon material is an emission, so no light is sampled). The Godot case needs a screen or xvfb-run.
"""
SECONDS = 200
import json, math, os, shutil, struct, subprocess, re
from harness import case, expect, main, use, out, pixels, flagged, godot, gltf_json, Skip, HERE
use('blender-modeling', 'blender-cel-shading', 'blender-character-modeling', 'blender-export', 'blender-art-director')
import bpy
import numpy as np
from mathutils import Euler, Vector, kdtree
import toon as t, face_map as fm, figure as f, look

SKIN, SHADE = '#f8d9c6', '#d99c98'
SIZE = 128


def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)


def face(size=SIZE, material=True, before=None, **how):
    """A kit head with its map and material: (head, map, material)."""
    reset(); t.setup((200, 230)); t.light((0, -1, .3)); h = f.Head(); before and before(h); m = fm.build(h, size=size, path=out('face.png'), **how)
    mat = None
    if material:
        mat = fm.toon('skin', SKIN, m, shadow=SHADE); h.mesh.data.materials.clear(); h.mesh.data.materials.append(mat)
    return h, m, mat


def sun(a, e=0):
    """A sun `a` degrees round from the front toward the character's left, `e` up: in the world, and so in an unturned head's axes."""
    a, e = math.radians(a), math.radians(e); return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def in_head(d): return (d.x, -d.y, d.z)                       # left, forward, up


def camera(h, turn=None):
    sc = bpy.context.scene; cam = bpy.data.objects.get('cam') or bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    if not cam.users_collection: sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.25 * h.size
    centre = Vector(h.at) + Vector((0, 0, .47 * h.size)); cam.location = centre + Vector((0, -3, 0)); cam.rotation_euler = (math.pi / 2, 0, 0)
    if turn:
        bpy.context.view_layer.update(); m = turn.to_matrix().to_4x4(); cam.matrix_world = m @ cam.matrix_world
    sc.camera = cam
    return centre


def render(name='shot'):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.render.filter_size = .01; sc.render.dither_intensity = 0
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
    sc.render.filepath = out(name + '.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)


def shade_share(a):
    """Of the figure's pixels: how many are the shade colour, on the left and on the right half of the picture."""
    dark = np.array([int(SHADE[i:i + 2], 16) / 255 for i in (1, 3, 5)]); figure = a[..., 3] > .99; is_dark = figure & (np.abs(a[..., :3] - dark).max(-1) < 6 / 255)
    w = a.shape[1] // 2
    return [float(is_dark[:, s].sum() / max(1, figure[:, s].sum())) for s in (slice(0, w), slice(w, None))]


def lit(m, d):
    v, w = fm.value(m, d); return v > .02, w


@case('face map: the picture is 16-bit data, the UVs mirror each other, and at each drawn angle it says the drawn shape')
def _():
    h, m, _ = face(material=False); img = m.image
    expect(img.is_float and img.colorspace_settings.is_data and tuple(img.size) == (3 * SIZE, SIZE), f'{img.is_float} {img.colorspace_settings.name} {tuple(img.size)}')
    with open(m.path, 'rb') as fh: head = fh.read(26)
    expect(head[24] == 16 and head[25] == 0, 'the file is not a 16-bit grey PNG')
    T, W = m.values[:, :SIZE], m.values[:, 2 * SIZE:] > .5
    for a, drawn in zip(m.angles[1:-1], m.masks[1:-1]):
        off = float((((T > a / 180) != drawn) & W).sum() / W.sum()); expect(off < .01, f'at {a} degrees the picture differs from the drawn shape on {off:.1%} of the face')
    shares = [float((x & W).sum() / W.sum()) for x in m.masks]
    expect(shares[0] > .97 and shares[-1] == 0 and all(a >= b for a, b in zip(shares, shares[1:])), f'lit share of the face, angle by angle: {[round(x, 2) for x in shares]}')
    me = h.mesh.data; uv = me.uv_layers[fm.UV].data; at = {}
    for l in me.loops: at.setdefault(l.vertex_index, uv[l.index].uv.copy())
    P = fm._local(h); on = fm._weights(h, P) > .01
    tree = kdtree.KDTree(len(P))
    for i, p in enumerate(P): tree.insert(p, i)
    tree.balance()
    pairs = [(i, tree.find((-p[0], p[1], p[2]))) for i, p in enumerate(P) if p[0] > .05 and on[i]]
    pairs = [(i, j) for i, (_, j, d) in pairs if d < .004]
    bad = [i for i, j in pairs if abs(at[i].x + at[j].x - 1) > 1e-3 or abs(at[i].y - at[j].y) > 1e-3]
    expect(len(pairs) > 500 and not bad, f'{len(bad)} of {len(pairs)} twin points do not mirror each other in the UVs')


@case('face map: between two drawn angles the edge goes one way only, and masks of your own are taken')
def _():
    h, m, _ = face(material=False)
    W = m.values[:, 2 * SIZE:] > .5; before = None
    for a in range(1, 180, 3):
        now = (m.values[:, :SIZE] > a / 180) & W
        if before is not None: expect(not (now & ~before).any(), f'at {a} degrees a spot is lit again')
        before = now
    own = [x.astype(np.float32) for x in m.masks]
    img = bpy.data.images.new('drawn', SIZE, SIZE, is_data=True); img.pixels.foreach_set(np.dstack([own[1]] * 3 + [np.ones_like(own[1])]).ravel())
    other = fm.build(h, shapes=[own[0], img, *own[2:]], noon=m.noon.astype(np.float32), size=SIZE, path=out('own.png'))
    expect(np.abs(other.values - m.values).max() < 2e-3, f'the same masks, given as pictures, make another face map ({np.abs(other.values - m.values).max():.3f})')


def refused(words, make):
    try: make()
    except ValueError as e: expect(all(w in str(e) for w in words), f'the message does not say {words}: {e}'); return
    expect(False, f'nothing was refused ({words})')


@case('face map: shapes swapped, a face with unlike halves, or a lopsided front shape are refused in words')
def _():
    reset(); h = f.Head(); S = list(fm.SHAPES)
    refused(('only shrink',), lambda: fm.build(h, shapes=[*S[:5], S[6], S[5], *S[7:]], size=64))
    refused(('shapes for',), lambda: fm.build(h, shapes=S[1:], size=64))
    refused(('rise from 0',), lambda: fm.build(h, angles=(10, *fm.ANGLES[1:]), size=64))
    refused(('not the same on both sides',), lambda: fm.build(h, shapes=[dict(shade=[[(-1.2, 1.5), (-.3, 2.5), (-1.2, 2.8)]]), *S[1:]], size=64))
    refused(('edge, light, shade',), lambda: fm.build(h, shapes=[dict(shadow=[]), *S[1:]], size=64))
    for v in h.mesh.data.vertices:
        if v.co.x > .02 * h.size and v.co.y < 0: v.co.x *= 1.15
    refused(('not the same on both sides', 'mirror'), lambda: fm.build(h, size=64))


@case('face map: under no sun on the sphere do two degrees flip more than a small part of the face, overhead and underneath included')
def _():
    h, m, _ = face(size=96, material=False)
    normals = np.array([v.normal for v in h.mesh.data.vertices]); nn = fm._raster(h, normals, m.size); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    W = m.values[:, 2 * m.size:] > .5
    def shade(d):
        v, w = fm.value(m, in_head(d)); own = nn @ np.array(d)
        return (own + (v - own) * w)[W] > .02
    worst, mean = (0, None), []
    for e in range(-90, 91, 9):
        for a in [*range(-180, 180, 12), -1, 179]:
            d = sun(a, e); here = shade(d)
            one = d.orthogonal().normalized(); two = d.cross(one)
            for side in (one, two):
                change = float((shade(d * math.cos(math.radians(2)) + side * math.sin(math.radians(2))) != here).mean()); mean.append(change)
                if change > worst[0]: worst = (change, (a, e))
    expect(worst[0] < .22, f'{worst[0]:.0%} of the face flips within 2 degrees of sun at (round, up) = {worst[1]}')
    expect(float(np.mean(mean)) < .03, f'on average {np.mean(mean):.1%} of the face flips in 2 degrees')
    for a in (0, 180):                                     # crossing to the other side mirrors the picture: nothing may move with it
        swap, e = max((float((shade(sun(a - .5, e)) != shade(sun(a + .5, e))).mean()), e) for e in range(-87, 88, 3))
        expect(swap < .02, f'{swap:.0%} of the face jumps as the sun crosses {a} degrees round, {e} up')
    above, below = shade(Vector((0, 0, 1))), shade(Vector((1e-4, -1e-4, 1)).normalized())
    expect((above != below).mean() < .001 and above.mean() > .7, f'straight overhead is one noon shape: {above.mean():.0%} lit, {(above != below).mean():.1%} moved by a hair of tilt')


@case('face map: rendered, the sun in front lights the face, from the side half of it, from behind none; painted shade is kept')
def _():
    h, m, mat = face(); camera(h)
    t.light(sun(0)); front = shade_share(render('front'))
    t.light(sun(90)); left_lit = shade_share(render('left'))
    t.light(sun(-90)); right_lit = shade_share(render('right'))
    t.light(sun(180)); behind = shade_share(render('behind'))
    expect(max(front) < .06, f'sun in front: {front} of each half in shade')
    expect(left_lit[0] > .8 and left_lit[1] < .2, f'sun on the character\'s left (the right of the picture): {left_lit}')
    expect(right_lit[1] > .8 and right_lit[0] < .2, f'sun on the character\'s right: {right_lit}')
    expect(min(behind) > .93, f'sun behind: {behind}')
    t.paint(h.mesh, lambda co, n: 0.0)
    painted = fm.toon('painted', SKIN, m, shadow=SHADE, paint='shade'); h.mesh.data.materials[0] = painted
    t.light(sun(0)); expect(min(shade_share(render('painted'))) > .93, 'paint= at 0 does not put the face in shade, as it does with toon.toon')


@case('face map: kind= goes with a face map, and gives the face the kind\'s shade')
def _():
    h, m, _ = face(material=False); mat = fm.toon('skin', SKIN, m, kind='skin'); h.mesh.data.materials.clear(); h.mesh.data.materials.append(mat)
    found = fm.check(m, mat, quiet=True); expect(not found, f'{found}')
    e = look.build([h.mesh])['materials'][0]
    expect(e['kind'] == 'toon' and 'face_map' in e and e['shadow'].lower() == t.kind_shade(SKIN, 'skin').lower(), f'{e["kind"]} {e.get("shadow")}')


@case('face map: a head that turns, nods and tilts takes its shapes along')
def _():
    h, m, _ = face(); camera(h); t.light(sun(55, 20)); a = render('upright')
    turn = Euler((math.radians(25), math.radians(-18), math.radians(40)))
    h.mesh.matrix_world = turn.to_matrix().to_4x4(); camera(h, turn); t.light(turn.to_matrix() @ sun(55, 20)); b = render('turned')
    off = float((np.abs(a - b).max(-1) > 10 / 255)[a[..., 3] > .99].mean())
    expect(off < .02, f'turned with its sun, {off:.1%} of the head\'s pixels differ')


def rigged(**how):
    h, m, _ = face(material=False, **how)
    arm = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    neck = arm.edit_bones.new('neck'); neck.head, neck.tail = (0, 0, -.1), (0, 0, 0)
    bone = arm.edit_bones.new('head'); bone.head, bone.tail = (0, 0, 0), (0, 0, .2); bone.parent = neck
    bpy.ops.object.mode_set(mode='OBJECT')
    h.mesh.vertex_groups.new(name='head').add(range(len(h.mesh.data.vertices)), 1.0, 'REPLACE'); h.mesh.vertex_groups.new(name='neck')
    h.mesh.parent = rig; h.mesh.modifiers.new('rig', 'ARMATURE').object = rig
    mat = fm.toon('skin', SKIN, m, shadow=SHADE, bone=(rig, 'head')); h.mesh.data.materials.clear(); h.mesh.data.materials.append(mat)
    return h, m, mat, rig


@case('face map: the axes of a rigged head follow its head bone')
def _():
    h, m, mat, rig = rigged(); ax = mat[fm.AXES]
    rig.pose.bones['head'].rotation_mode = 'XYZ'; rig.pose.bones['head'].rotation_euler = (0, math.radians(90), 0); bpy.context.view_layer.update()
    forward = -(ax.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    expect((forward - Vector((-1, 0, 0))).length < .05 or (forward - Vector((1, 0, 0))).length < .05, f'the head bone turned a quarter and the face looks to {tuple(round(x, 2) for x in forward)}')
    expect(not fm.check(m, mat, quiet=True), f'a sound rigged head: {fm.check(m, mat, quiet=True)}')


@case('face map: check() is silent on sound heads, with the kit\'s shapes and young ones')
def _():
    h, m, mat = face(); found = fm.check(m, mat, quiet=True); expect(not found, f'a sound head: {found}')
    reset(); t.light((0, -1, .3)); h = f.Head(age='child'); m = fm.build(h, size=SIZE, path=out('child.png')); mat = fm.toon('skin', SKIN, m); h.mesh.data.materials.clear(); h.mesh.data.materials.append(mat)
    found = fm.check(m, mat, quiet=True); expect(not found, f'a child\'s head: {found}')


def has(notes, words, what):
    expect(flagged(notes, *words), f'{what} was not reported: {list(notes)}')


@case('fault: face map check() names a crumb of light or shade, and build() takes a drawn one out')
def _():
    h, m, _ = face(material=False); S = m.size; good = m.image
    a = np.empty(S * 3 * S * good.channels, np.float32); good.pixels.foreach_get(a); a = a.reshape(S, 3 * S, good.channels)
    r, c = int(S * .72), S // 2                                                   # the middle of the forehead
    a[r:r + 2, c:c + 2] = 0
    dotted = bpy.data.images.new('dotted', 3 * S, S, float_buffer=True, is_data=True); dotted.pixels.foreach_set(a.ravel()); m.image = dotted
    has(fm.check(m, quiet=True), ('patch of shade', 'crumb'), 'a dot of shade on a lit forehead')
    shapes = list(fm.SHAPES); shapes[0] = dict(shape for shape in shapes[0].items()); shapes[0]['shade'] = list(shapes[0].get('shade', [])) + [[(-.046, 4.36), (.046, 4.36), (.046, 4.515), (-.046, 4.515)]]
    for k in range(1, len(shapes)): shapes[k] = dict(shapes[k], shade=list(shapes[k].get('shade', [])) + shapes[0]['shade'][-1:])
    plain = face(size=256, material=False)[1].masks[1]
    h, m, _ = face(size=256, material=False, shapes=shapes)
    dot = plain & ~m.masks[1] & (m.values[:, 2 * m.size:] > .5)                     # the texels the drawn dot took
    expect(dot.any() and (m.values[:, :m.size][dot] > 5 / 180).all(), f'{dot.sum()} texels of a drawn dot, and they are still shade')
    expect(not flagged(fm.check(m, quiet=True), 'crumb'), f'the drawn dot is still there: {list(fm.check(m, quiet=True))}')


@case('fault: face map check() names a nose shade that is too large or a mere dot, and build() keeps the kit\'s small one')
def _():
    h, m, _ = face(size=256, material=False)
    x, up = fm._where(m); front = (m.values[:, :m.size] <= 2 / 180) & fm._nose_box(x, up)
    expect(front.sum() > 5, f'the nose\'s shade under a sun in front is gone: {front.sum()} texels')
    for wide, high, word in ((.075, .03, 'too large'), (.008, .004, 'so small')):
        mark = [(-wide / 2, -.004), (wide / 2, -.004), (wide / 2, -.004 - high), (-wide / 2, -.004 - high)]
        shapes = [dict(shape, nose=[mark]) if shape.get('nose') else shape for shape in fm.SHAPES]
        _, m, _ = face(size=256, material=False, shapes=shapes, noon=dict(fm.NOON_SHAPE, nose=[mark]))
        if word == 'so small':                                       # build() takes a dot that small out: paint one into the picture
            P = m.values.copy(); x, up = fm._where(m); S = m.size
            P[:, :S][(np.abs(x) < .007) & (up > -.012) & (up < -.008)] = 0
            good = m.image; a = np.ones((S, 3 * S, 4), np.float32); a[..., :3] = P[..., None]
            m.image = bpy.data.images.new('dotted nose', 3 * S, S, float_buffer=True, is_data=True); m.image.pixels.foreach_set(a.ravel())
        has(fm.check(m, quiet=True), ('nose', word), f'a nose shade {wide} wide and {high} high')


@case('fault: face map check() names swapped shapes, a spot with two answers, and shapes drawn for the other side')
def _():
    h, m, _ = face(material=False); keep = list(m.masks)
    m.masks[3], m.masks[7] = m.masks[7], m.masks[3]
    has(fm.check(m, quiet=True), ('swapped',), 'two swapped shapes')
    m.masks = list(keep); m.masks[6] = m.masks[6] | m.masks[1]
    has(fm.check(m, quiet=True), ('two answers',), 'a spot with two answers')
    m.masks = [x[:, ::-1] for x in keep]
    has(fm.check(m, quiet=True), ('mirrored the wrong way',), 'shapes drawn for a sun on the right')


@case('fault: face map check() names an 8-bit picture, one read as colour, and UVs that do not mirror')
def _():
    h, m, _ = face(material=False); good = m.image
    m.image.colorspace_settings.name = 'sRGB'; has(fm.check(m, quiet=True), ('read as colour',), 'a picture read as colour')
    low = bpy.data.images.new('low', 3 * SIZE, SIZE, is_data=True)
    a = np.ones((SIZE, 3 * SIZE, 4), np.float32); a[..., :3] = m.values[..., None]; low.pixels.foreach_set(a.ravel()); m.image = low
    has(fm.check(m, quiet=True), ('8 bits',), 'an 8-bit picture')
    h, m, _ = face(material=False); lay = h.mesh.data.uv_layers[fm.UV].data
    for l in h.mesh.data.loops:
        if h.mesh.data.vertices[l.vertex_index].co.x > 0: lay[l.index].uv.x += .04
    has(fm.check(m, quiet=True), ('UVs', 'not symmetric'), 'UVs that do not mirror')


@case('fault: face map check() names axes turned the wrong way, axes of the wrong bone, and a changed material')
def _():
    h, m, mat = face(); ax = mat[fm.AXES]
    ax.rotation_euler.z += math.pi; has(fm.check(m, mat, quiet=True), ('stand', 'degrees off'), 'axes turned half round')
    h, m, mat = face()
    n = next(x for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeMath' and x.operation == 'LESS_THAN'); n.operation = 'GREATER_THAN'
    has(fm.check(m, mat, quiet=True), ('does not draw', 'wires'), 'the mirrored half taken on the wrong side')
    h, m, mat, rig = rigged()
    wrong = fm.toon('wrong', SKIN, m, axes_of=fm.axes(h, (rig, 'neck'), name='neck axes'))
    has(fm.check(m, wrong, quiet=True), ('neck', 'head'), 'axes on the neck bone')
    loose = fm.toon('loose', SKIN, m, axes_of=fm.axes(h, name='loose axes'))
    has(fm.check(m, loose, quiet=True), ('on no bone',), 'axes that do not follow the rig')


@case('fault: face map check() names a side of the face that disagrees with the normals beside it')
def _():
    rim = [(1.05, -.5), (2.6, -.5), (2.6, 5.5), (1.05, 5.5)]            # the side toward the sun, in shade from the first step on
    shapes = [fm.SHAPES[0]] + [dict(x, shade=[*x.get('shade', []), rim]) for x in fm.SHAPES[1:]]
    h, m, _ = face(size=256, material=False, shapes=shapes)
    has(fm.check(m, quiet=True), ('disagree', 'border'), 'shade drawn along the lit side')


def exported(h, mat, rig=None, parent=None):
    ears = f.ears(h, t.toon('ears', SKIN, SHADE)); objs = [h.mesh, *ears]
    bpy.ops.object.select_all(action='DESELECT')
    if rig:                                                          # the ears ride on the head bone
        for o in ears: m = o.matrix_world.copy(); o.parent, o.parent_type, o.parent_bone = rig, 'BONE', 'head'; bpy.context.view_layer.update(); o.matrix_world = m
    for o in [*objs, *([rig] if rig else []), *([parent] if parent else [])]: o.select_set(True)
    glb = out('face.glb'); bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_extras=True, export_rest_position_armature=False)
    file = out('face.look.json'); r = t.look(objs, file, glb=glb)
    return glb, file, r


def png_rg(path):
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'
    a = np.array(img.pixels[:]).reshape(img.size[1], img.size[0], 4); return np.round(a[..., 0] * 255) * 256 + np.round(a[..., 1] * 255)


@case('face map: the picture, its numbers and the two axes are in the look file and in the .glb')
def _():
    h, m, mat = face(before=lambda h: h.mesh.data.uv_layers.new(name='paint_uv')); glb, file, r = exported(h, mat)
    d = look.load(file); e = next(x for x in d['materials'] if x['name'] == 'skin'); g = e['face_map']
    expect(e['kind'] == 'toon' and g['left'] == [1, 0, 0] and g['forward'] == [0, 0, 1] and g['node'] == [h.mesh.name] and g['size'] == SIZE and g['texcoord'] == 1, f'{e["kind"]} {g}')
    expect(not [n for n in r['notes'] if n.severity == 'must fix'] and 'animation' not in d['not_carried'], f'{r["notes"]} {d["not_carried"]}')
    got = png_rg(os.path.join(os.path.dirname(file), g['picture'])); expect(np.abs(got / 65535 - m.values).max() < 1e-4, 'the engine\'s picture does not hold the 16 bits')
    doc = gltf_json(glb); extras = next(x for x in doc['nodes'] if x.get('extras', {}).get(fm.PROPERTY))['extras'][fm.PROPERTY]
    extras = json.loads(extras); expect(extras['left'] == [1, 0, 0] and extras['noon'] == list(fm.NOON) and extras['size'] == SIZE, f'{extras}')
    other = t.toon('mine', SKIN, SHADE); h.mesh.data.materials.append(other)
    d_ = other.node_tree.nodes.new('ShaderNodeValue').outputs[0].driver_add('default_value').driver; d_.expression = '1.0 * v'
    var = d_.variables.new(); var.name = 'v'; var.targets[0].id, var.targets[0].data_path = h.mesh, 'matrix_world[0][0]'
    expect('animation' in look.build([h.mesh])['not_carried'], 'a driver of one\'s own on a node is not carried, and the file does not say so')
    h.mesh.data.materials.pop()
    mat.node_tree.nodes.new('ShaderNodeMath')
    n = next(x for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeMath' and x.operation == 'LESS_THAN'); n.inputs[1].default_value = .5
    e = next(x for x in look.build([h.mesh])['materials'])
    expect(e['kind'] == 'unread' and 'face map' in e['why'], f'a changed face map must not be written as the kit\'s: {e}')


@case('face map: on a rigged head the look file gives the axes in the head bone\'s own coordinates')
def _():
    h, m, mat, rig = rigged(); glb, file, _ = exported(h, mat, rig)
    d = look.load(file); g = next(x for x in d['materials'] if x['name'] == 'skin')['face_map']
    expect(g['node'][-1] == 'head', f'{g["node"]}')
    doc = look.gltf(glb)
    for key, want in (('left', (1, 0, 0)), ('forward', (0, 0, 1))):
        v = look.node_turn(doc, g['node'], g[key]); expect((Vector(v) - Vector(want)).length < 1e-3, f'{key} turns back to {v}, not {want}')


@case('face map: built again, the materials made before read the new picture; one head\'s materials share its axes')
def _():
    h, m, mat = face(); again = fm.build(h, size=SIZE, path=out('face.png'))
    read = [n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE']
    expect(read and all(i == again.image for i in read) and again.image.packed_file, f'after a second build the material reads {read}')
    h, m, mat, rig = rigged(); ax = mat[fm.AXES]; second = fm.toon('wet', SKIN, m)
    expect(second[fm.AXES] == ax and ax.parent_bone == 'head', 'a second material moved the first one\'s axes')
    refused(('in use',), lambda: fm.toon('wet', SKIN, m, bone=(rig, 'neck')))
    rig.data.bones['head'].name = 'skull'; mat[fm.PICTURE].name = 'renamed'; ax.name = 'renamed axes'
    info = fm.read(mat, next(s for n in mat.node_tree.nodes if n.type == 'MATH' and n.operation == 'ADD' for s in n.outputs if fm.read(mat, s)))
    expect(info and info['axes'] == ax, 'after renaming, the material no longer reads as a face map')


@case('face map: axes made while the head bone is posed are the rest pose\'s')
def _():
    h, m, _, rig = rigged(); bone = rig.pose.bones['head']; bone.rotation_mode = 'XYZ'; bone.rotation_euler = (.4, .9, .2); bpy.context.view_layer.update()
    mat = fm.toon('posed', SKIN, m, axes_of=fm.axes(h, (rig, 'head'), name='posed axes')); h.mesh.data.materials[0] = mat
    found = fm.check(m, mat, quiet=True); expect(not found and rig.data.pose_position == 'POSE', f'{found}')


@case('face map: silent at the default size on the heads that had crumbs')
def _():
    for age in (None, 'child', 'preteen'):
        reset(); t.light((0, -1, .3)); h = f.Head(age=age) if age else f.Head(); m = fm.build(h, path=out('default.png'))
        found = fm.check(m, quiet=True); expect(not found, f'{age or "standard"}: {found}')


@case('face map: no step of a high sun behind flips more than a fiftieth of the face')
def _():
    h, m, _ = face(material=False)
    for round_ in (120, 150, 180):
        last = None; worst = (0, 0)
        for i in range(2300):
            up = 41 + i * .02; now, w = lit(m, in_head(sun(round_, up)))
            if last is not None:
                step = float(((now != last) & (w > .5)).sum() / (w > .5).sum())
                if step > worst[0]: worst = (step, up)
            last = now
        expect(worst[0] < .02, f'{round_} degrees round: {worst[0]:.1%} of the face flips in .02 degrees at {worst[1]:.2f} up')


@case('face map: no tenth of a degree of the sun flips more than 4 % of the face, through the heights where noon comes in')
def _():
    h, m, _ = face(material=False); worst = (0, None)
    for round_ in [*range(-180, 180, 12), -1, 179]:
        last = None
        for i in range(301):                                  # 55 to 85 up
            up = 55 + i * .1; now, w = lit(m, in_head(sun(round_, up)))
            if last is not None:
                step = float(((now != last) & (w > .5)).sum() / (w > .5).sum())
                if step > worst[0]: worst = (step, (round_, round(up, 1)))
            last = now
    expect(worst[0] < .04, f'{worst[0]:.1%} of the face flips in a tenth of a degree at (round, up) = {worst[1]}')


@case('face map: a sun near straight ahead or behind is drawn from both sides, and the noon shape comes in only when the sun is high')
def _():
    h, m, mat = face(size=256); camera(h)
    for a_, up in ((0, 65), (180, 62), (180, 65)):
        t.light(sun(a_ + .2, up)); a = render('a_hair_left'); t.light(sun(a_ - .2, up)); b = render('a_hair_right')
        off = float((np.abs(a - b).max(-1) > 10 / 255)[a[..., 3] > .99].mean())
        expect(off < .01, f'a sun crossing the middle at {a_} round, {up} up moves {off:.1%} of the head')
    keep = m.values.copy(); S = m.size
    low, _ = fm.value(m, in_head(sun(90, 38))); high, _ = fm.value(m, in_head(sun(90, 60)))
    m.values[:, S:2 * S] = 1 - keep[:, S:2 * S]
    low2, _ = fm.value(m, in_head(sun(90, 38))); high2, _ = fm.value(m, in_head(sun(90, 60))); m.values = keep
    expect(np.array_equal(low, low2) and not np.array_equal(high, high2), 'the noon shape counts at 60 degrees up and not at 38')
    P = fm._local(h); W = fm._weights(h, P); n = np.array([v.normal.z for v in h.mesh.data.vertices])
    under = (P[:, 1] < -.05) & (P[:, 2] < .05) & (n < -.8)
    expect((W[under] > .99).sum() > 150, f'the front under the chin is the map\'s: {(W[under] > .99).sum()} of {under.sum()} points down there')


@case('face map: refusals in words, and nothing left behind')
def _():
    h, m, _ = face(material=False)
    refused(('two or more',), lambda: fm.build(h, size=SIZE, shapes=[dict(edge=[(0, 0)])] + fm.SHAPES[1:]))
    reset(); h = f.Head()
    refused(('only shrink',), lambda: fm.build(h, size=SIZE, shapes=fm.SHAPES[::-1]))
    expect(fm.UV not in h.mesh.data.uv_layers, 'a refused build left its UV map on the head')
    bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.mode_set(mode='EDIT')
    refused(('Edit Mode',), lambda: fm.build(h, size=SIZE)); bpy.ops.object.mode_set(mode='OBJECT')
    for i in range(2): h.mesh.data.uv_layers.new(name=f'other {i}')
    refused(('UV maps',), lambda: fm.build(h, size=SIZE))
    h, m, _ = face(material=False); os.remove(out('face.png'))
    bare = bpy.data.images.new('gone', 3 * SIZE, SIZE); bare.source = 'FILE'; bare.filepath = out('no_such.png'); m.image = bare
    has(fm.check(m, quiet=True), ('no pixels',), 'a picture whose file is gone')


@case('face map: a drawn mask is read from disk as it is now')
def _():
    h, m, _ = face(material=False); size = m.size; paths = []
    def write(i, mask):
        a = np.ones((size, size, 4), np.float32); a[..., :3] = mask[..., None]
        img = bpy.data.images.new('m', size, size, is_data=True); img.pixels.foreach_set(a.ravel()); img.filepath_raw = out(f'mask_{i}.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    for i, mask in enumerate(m.masks): write(i, mask); paths.append(out(f'mask_{i}.png'))
    count = len(bpy.data.images); a = fm.build(h, shapes=paths, size=SIZE, path=out('drawn.png'))
    expect(len(bpy.data.images) <= count + 1, f'{len(bpy.data.images) - count} pictures left in the file')
    held = bpy.data.images.load(paths[4]); held.colorspace_settings.name = 'Non-Color'; held.pixels[0]                   # the file is open in Blender already
    write(4, m.masks[5]); b = fm.build(h, shapes=paths, size=SIZE, path=out('drawn.png'))
    expect(np.array_equal(b.masks[4], m.masks[5]) and not np.array_equal(a.masks[4], b.masks[4]), 'a mask redrawn on disk is not read again')


@case('fault: face map check() names moved UVs, a stretched head and a material that is not on the head')
def _():
    h, m, mat = face(); lay = h.mesh.data.uv_layers[fm.UV].data
    for l in lay: l.uv.y += .08
    has(fm.check(m, quiet=True), ('not where',), 'UVs moved up')
    h, m, mat = face()
    for v in h.mesh.data.vertices: v.co.z *= 1.15
    has(fm.check(m, quiet=True), ('changed its shape',), 'a stretched head')
    h, m, mat = face(); h.mesh.data.materials.clear()
    has(fm.check(m, mat, quiet=True), ('is not on',), 'a material that is not on the head')


@case('face map: two rigs, two heads with names in other letters, and what the look file and the .glb say of the bone')
def _():
    h, m, mat, rig = rigged(); h.mesh.name = 'ミオ'
    other = f.Head(); other.mesh.name = 'アキ'; other.mesh.location.x = 2; bpy.context.view_layer.update()
    arm = bpy.data.armatures.new('B rig'); rig_b = bpy.data.objects.new('B rig', arm); bpy.context.scene.collection.objects.link(rig_b)
    bpy.context.view_layer.objects.active = rig_b; bpy.ops.object.mode_set(mode='EDIT')
    neck = arm.edit_bones.new('neck'); neck.head, neck.tail = (2, 0, -.1), (2, 0, 0)          # the same two bones as the first rig
    bone = arm.edit_bones.new('head'); bone.head, bone.tail = (2, 0, 0), (2.08, .03, .18); bone.parent = neck; bpy.ops.object.mode_set(mode='OBJECT')
    other.mesh.parent = rig_b; other.mesh.vertex_groups.new(name='head').add(range(len(other.mesh.data.vertices)), 1.0, 'REPLACE')
    other.mesh.modifiers.new('rig', 'ARMATURE').object = rig_b
    m2 = fm.build(other, size=SIZE + 8, path=out('other.png')); mat2 = fm.toon('skin B', SKIN, m2, bone=(rig_b, 'head')); other.mesh.data.materials.clear(); other.mesh.data.materials.append(mat2)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (h.mesh, other.mesh, rig, rig_b): o.select_set(True)
    glb = out('two.glb'); bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_extras=True)
    file = out('two.look.json'); t.look([h.mesh, other.mesh], file, glb=glb)
    d = look.load(file); a, b = (next(x for x in d['materials'] if x['name'] == n)['face_map'] for n in ('skin', 'skin B'))
    expect(a['node'][0] == 'rig' and a['node'][-1] == b['node'][-1] == 'head' and b['node'][0] == 'B rig' and b['skeleton'] == ['B rig'], f'{a["node"]} {b["node"]}')
    expect(a['picture'] != b['picture'] and all(os.path.isfile(os.path.join(os.path.dirname(file), x['picture'])) for x in (a, b)), f'{a["picture"]} {b["picture"]}')
    extras = [json.loads(x['extras'][fm.PROPERTY]) for x in gltf_json(glb)['nodes'] if x.get('extras', {}).get(fm.PROPERTY)]
    expect(len(extras) == 2 and all(x['bone'] == 'head' and x['skeleton'] in ('rig', 'B rig') for x in extras), f'{extras}')
    tilted = next(x for x in extras if x['skeleton'] == 'B rig')
    expect(all(max(abs(p - q) for p, q in zip(tilted[k], b[k])) < 1e-4 for k in ('left', 'forward')) and abs(tilted['left'][0]) < .995, f'a tilted bone: the .glb says {tilted}, the look file {b["left"]} {b["forward"]}')
    m.image.name, m2.image.name = 'x y', 'x_y'; t.look([h.mesh, other.mesh], file, glb=glb)
    a, b = (next(x for x in look.load(file)['materials'] if x['name'] == n)['face_map'] for n in ('skin', 'skin B'))
    expect(a['picture'] != b['picture'], f'two pictures in one file: {a["picture"]}')
    rig_b.parent = rig; bpy.context.view_layer.update()              # one rig under the other: each face keeps its own bone
    for o in (h.mesh, other.mesh, rig, rig_b): o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_extras=True); t.look([h.mesh, other.mesh], file, glb=glb)
    a, b = (next(x for x in look.load(file)['materials'] if x['name'] == n)['face_map'] for n in ('skin', 'skin B'))
    expect(a['node'] == ['rig', 'neck', 'head'] and b['node'] == ['rig', 'B rig', 'neck', 'head'], f'the bone of a rig below was taken: {a["node"]} {b["node"]}')
    rig_b.parent = None; bpy.context.view_layer.update(); rig.parent = rig_b; bpy.context.view_layer.update()      # and the other way round
    for o in (h.mesh, other.mesh, rig, rig_b): o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_extras=True); t.look([h.mesh, other.mesh], file, glb=glb)
    a, b = (next(x for x in look.load(file)['materials'] if x['name'] == n)['face_map'] for n in ('skin', 'skin B'))
    expect(a['node'] == ['B rig', 'rig', 'neck', 'head'] and b['node'] == ['B rig', 'neck', 'head'], f'the bone of a rig below was taken: {a["node"]} {b["node"]}')
    rig.parent = None
    d['materials'][0]['face_map']['left'] = [2, 0, 0]
    notes = look.validate(d); expect(any("not of length 1" in str(n) for n in notes), f'{notes}')


def noon_head(size):
    reset(); t.setup((200, 230)); t.light((0, -1, .3)); h = f.Head.from_cuts(); return h, fm.build(h, size=size, path=out('noon.png'))


@case('face map: on the standard head, two degrees of a sun coming up or going down over toward noon flip about a fifth of the face at most')
def _():
    h, m = noon_head(SIZE); worst = (0, None)
    for round_ in [*range(-180, 180, 10), -1, 179]:
        seen = [lit(m, in_head(sun(round_, 50 + i * .5)))[0][m.values[:, 2 * SIZE:] > .5] for i in range(59)]      # 50 to 79 up
        for i in range(55):
            step = float((seen[i] != seen[i + 4]).mean())
            if step > worst[0]: worst = (step, (round_, 50 + i * .5))
    expect(worst[0] < .22, f'{worst[0]:.1%} of the face flips in 2 degrees from (round, up) = {worst[1]}')


@case('face map: nose and lip within their most at every height of the sun, and the socket under the brow is there at noon')
def _():
    h, m = noon_head(256); x, up = fm._where(m); S = m.size; W = m.values[:, 2 * S:] > .5
    step = np.abs(np.diff(x, axis=1)).mean(), np.abs(np.diff(up, axis=0)).mean()
    boxes = dict(nose=(fm._nose_box(x, up), .095, fm.NOSE_MOST[1]),     # the bridge's bar holds on to the mark at a few angles: .093 wide
                 lip=((np.abs(x) < .08) & (up > -.16) & (up < -.075), .064, .032))
    over = []
    for e in range(50, 91, 2):
        for round_ in range(0, 181, 5):
            shade = ~lit(m, in_head(sun(round_, e)))[0] & W
            for patch in fm._islands(shade):
                r = np.concatenate([np.full(b - a, row) for row, a, b in patch]); c = np.concatenate([np.arange(a, b) for _, a, b in patch])
                for name, (box, wide, high) in boxes.items():
                    if box[r, c].any() and np.abs(x[r, c]).max() < .08 and (np.ptp(x[r, c]) > wide + step[0] or np.ptp(up[r, c]) > high + step[1]):
                        over.append((name, round_, e, round(float(np.ptp(x[r, c])), 3), round(float(np.ptp(up[r, c])), 3)))
    expect(not over, f'{len(over)} marks larger than their most (name, round, up, wide, high): {over[:4]}')
    for patch in fm._islands(~lit(m, in_head(sun(0, 90)))[0] & W):     # overhead the lip's mark stands alone: no width lets it off
        r = np.concatenate([np.full(b - a, row) for row, a, b in patch]); c = np.concatenate([np.arange(a, b) for _, a, b in patch])
        if boxes['lip'][0][r, c].any(): expect(np.ptp(x[r, c]) <= .064 + step[0], f'the lip\'s mark at noon is {np.ptp(x[r, c]):.3f} wide')
    brow = (np.abs(np.abs(x) - h.face['eye_x']) < .03) & (up > h.face['eye_z'] - h.face['nose_z'] + .07) & (up < h.face['eye_z'] - h.face['nose_z'] + .16) & W
    shade = ~lit(m, in_head(sun(0, 90)))[0]
    expect((shade & brow).sum() > 20, f'no socket under the brow at noon: {(shade & brow).sum()} texels')


@case('face map: the material draws what value() says, where the map hands over between its shapes too')
def _():
    h, m, mat = face(size=256); camera(h); S = m.size; me = h.mesh.data
    uv = np.zeros((len(me.vertices), 2))
    for l in me.loops: uv[l.vertex_index] = me.uv_layers[fm.UV].data[l.index].uv
    co = np.array([v.co for v in me.vertices]); n = np.array([v.normal for v in me.vertices])
    W = fm._weights(h, fm._local(h)); front = np.flatnonzero((W > .99) & (n[:, 1] < -.5))
    cam = bpy.context.scene.camera; wide, tall = 200, 230; scale = cam.data.ortho_scale
    px = np.clip((wide / 2 + (co[front, 0] - cam.location.x) / scale * tall).astype(int), 0, wide - 1)
    pz = np.clip((tall / 2 - (co[front, 2] - cam.location.z) / scale * tall).astype(int), 0, tall - 1)
    at_ = np.clip((uv[front] * S).astype(int), 0, S - 1)
    dark = np.array([int(SHADE[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    for round_, e in ((5, 60), (120, 58), (120, 64), (60, 20), (180, 68), (-100, 30)):
        d = sun(round_, e); t.light(d); a = render('value')
        v, _ = fm.value(m, in_head(d))
        near = np.stack([v[np.clip(at_[:, 1] + i, 0, S - 1), np.clip(at_[:, 0] + j, 0, S - 1)] for i in (-4, 0, 4) for j in (-4, 0, 4)])
        sure = (near > .06).all(0) | (near < -.02).all(0)            # away from an edge
        got = np.abs(a[pz, px, :3] - dark).max(-1) > 6 / 255
        off = float((got != (v[at_[:, 1], at_[:, 0]] > .02))[sure].mean())
        expect(sure.sum() > 1000 and off < .004, f'sun {round_} round, {e} up: the picture differs from value() on {off:.1%} of {sure.sum()} points')


@case('face map: a second head with a material name of the first is refused, a head of an opened file can be had again, painting is not thrown away')
def _():
    h, m, mat = face(); other = f.Head(); other.mesh.location.x = 2; m2 = fm.build(other, size=SIZE, path=out('second.png'))
    refused(('name of its own',), lambda: fm.toon('skin', SKIN, m2))
    fm.toon('skin 2', SKIN, m2)
    again = fm.head_of(h.mesh, f.Head(name='spare')); n = fm.build(again, size=SIZE, path=out('face.png'))
    expect(again.mesh == h.mesh and 'spare' not in bpy.data.objects and not fm.check(n, mat, quiet=True), f'{list(bpy.data.objects.keys())} {list(fm.check(n, mat, quiet=True))}')
    refused(('same call',), lambda: fm.head_of(h.mesh, f.Head(name='spare', size=.3)))
    n = fm.build(again, size=SIZE * 2, path=out('face.png'))
    has(fm.check(n, mat, quiet=True), ('earlier picture',), 'a map built at another size')
    fm.toon('skin', SKIN, n, shadow=SHADE); mat = bpy.data.materials['skin']; h.mesh.data.materials[0] = mat
    n.image.name = 'other'; has(fm.check(n, mat, quiet=True), ('earlier picture',), 'a renamed picture')
    img = bpy.data.images.new('m', SIZE, SIZE, is_data=True); img.filepath_raw = out('paint.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    img = bpy.data.images.load(out('paint.png')); img.colorspace_settings.name = 'Non-Color'; img.pixels.foreach_set(np.ones(SIZE * SIZE * 4, np.float32))
    expect(img.is_dirty, 'the picture is not seen as painted')
    refused(('save it',), lambda: fm.build(again, shapes=[out('paint.png')] * len(fm.ANGLES), size=SIZE))
    expect(img.is_dirty and img.pixels[0] == 1, 'the painting is gone')


@case('fault: hero.build says so when a part has a face map, which the light part does not keep')
def _():
    import hero
    h, m, _ = face()
    said = hero.build([h.mesh], out('hero'), mode='stylized_toon', size=128, line=0, quiet=True)['notes']
    has(said, ('face map', 'without it'), 'a head with a face map')


@case('face map: a material nobody wears does not hold the axes, and what a refused build or call finds, it leaves')
def _():
    h, m, mat, rig = rigged(); h.mesh.data.materials.clear(); fm.toon('new', SKIN, m, bone=(rig, 'head'))
    for x in (mat, bpy.data.materials['new']): expect(not x.users, f'{x.name} has {x.users} users')
    fm.toon('to neck', SKIN, m, bone=(rig, 'neck'))
    h, m, _ = face(material=False); refused(('only shrink',), lambda: fm.build(h, size=SIZE, shapes=fm.SHAPES[::-1]))
    expect(fm.UV in h.mesh.data.uv_layers, 'a refused build took away the UV map the head had')
    refused(('does not go with',), lambda: fm.toon('c', SKIN, m, cast=True))
    ax = fm.axes(h, name='bent'); ax.rotation_euler.z += math.radians(10)
    has(fm.check(m, fm.toon('bent', SKIN, m, axes_of=ax), quiet=True), ('degrees off',), 'axes 10 degrees off')
    h.mesh.data.materials.append(bpy.data.materials['bent'])
    for v in h.mesh.data.vertices: v.co.y = abs(v.co.y)
    refused(('face',), lambda: fm.build(h, size=SIZE))


@case('fault: a look file says so when a face map picture lies past the second UV map, or a bone and a mesh have one path')
def _():
    h, m, mat, rig = rigged(); glb, file, r = exported(h, mat, rig); d = look.load(file)
    e = next(x for x in d['materials'] if x['name'] == 'skin'); e['face_map']['texcoord'] = 2
    expect(any('texcoord' in str(n) for n in look.validate(d)), f'{look.validate(d)}')
    rig.data.pose_position = 'REST'; bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    rig.data.edit_bones['head'].parent = None; bpy.ops.object.mode_set(mode='OBJECT'); rig.data.pose_position = 'POSE'
    h.mesh.name = 'head'; glb, file, r = exported(h, mat, rig)
    expect(any('one path' in str(n) for n in r['notes']), f'a mesh and a bone both at rig/head: {r["notes"]}')


@case('face map: the export writes over no picture that it did not write, and keeps its own in the record')
def _():
    import export
    h, m, mat = face(); mine = out('x.head_face_map.png')
    for x in ('x.glb', 'x.look.json', '.x.glb.export.json'):
        if os.path.exists(out(x)): os.remove(out(x))
    with open(mine, 'wb') as fh: fh.write(b'mine')
    refused(('would write over', 'x.head_face_map.png'), lambda: export.prop(h.mesh, out('x.glb'), check=False))
    with open(mine, 'rb') as fh: expect(fh.read() == b'mine', 'the file of one\'s own is gone')
    os.remove(mine); export.prop(h.mesh, out('x.glb'), check=False); export.prop(h.mesh, out('x.glb'), check=False)
    expect(os.path.getsize(mine) > 100, 'no picture was written')


@case('Godot draws the face map from the .glb and the look file as Blender does, for twelve suns', needs='godot', slow=True)
def _():
    xvfb = shutil.which('xvfb-run')
    if not xvfb and not os.environ.get('DISPLAY'): raise Skip('needs a screen or xvfb-run for Godot to draw')
    h, m, mat, rig = rigged(size=256, before=lambda h: h.mesh.data.uv_layers.new(name='paint_uv'))
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 300, 345
    rig.name, h.mesh.name = 'hero.rig', 'head.001'                  # Godot turns the dots into _
    parent = bpy.data.objects.new('turned.001', None); bpy.context.scene.collection.objects.link(parent); rig.parent = parent
    parent.rotation_euler = (0, 0, math.radians(30))
    bone = rig.pose.bones['head']; bone.rotation_mode = 'XYZ'; bone.rotation_euler = tuple(math.radians(a) for a in (15, 25, -12))
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT'); parent.select_set(True)
    glb, file, _ = exported(h, mat, rig, parent)
    g = next(x for x in look.load(file)['materials'] if x['name'] == 'skin')['face_map']
    expect(g['texcoord'] == 1 and g['bone'] == 'head' and g['skeleton'][-1] == 'hero.rig', f'{g}')
    seen = h.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    corners = [seen.matrix_world @ Vector(c) for c in seen.bound_box]; centre = sum(corners, Vector()) / 8
    camera(h); cam = bpy.context.scene.camera; cam.data.ortho_scale = 1.5 * h.size; cam.location = centre + Vector((0, -3, 0))
    suns = [(0, 10), (45, 20), (-60, 15), (90, 30), (135, 45), (-160, 10), (2, 60), (70, 88), (120, 58), (120, 64), (5, 60), (180, 68)]
    mine = []
    for i, (a, e) in enumerate(suns): t.light(sun(a, e)); mine.append(render(f'blender_{i}'))
    proj = out('godot_face'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj)
    with open(os.path.join(proj, 'project.godot'), 'w') as fh: fh.write('config_version=5\n')
    shutil.copy(os.path.join(HERE, 'look_face.gd'), proj)
    page = open(os.path.join(HERE, '..', 'skills', 'blender-cel-shading', 'references', 'face-map.md'), encoding='utf-8').read()
    with open(os.path.join(proj, 'face.gdshader'), 'w') as fh: fh.write(re.search(r'```gdshader\n(.*?)```', page, re.S).group(1))
    with open(os.path.join(proj, 'face_axes.gd'), 'w') as fh: fh.write('extends RefCounted\n' + re.search(r'```gdscript\n(.*?)```', page, re.S).group(1))
    yup = lambda v: [v[0], v[2], -v[1]]
    def draw(look_file, prefix):
        job = dict(glb=glb, look=look_file, shader=os.path.join(proj, 'face.gdshader'), suns=[yup(sun(a, e)) for a, e in suns], size=[300, 345],
                   view=1.5 * h.size, centre=yup(centre), out=os.path.join(proj, prefix))
        with open(os.path.join(proj, 'job.json'), 'w') as fh: json.dump(job, fh)
        cmd = ([xvfb, '-a'] if xvfb else []) + [godot(), '--path', proj, '--rendering-driver', 'opengl3', '--audio-driver', 'Dummy', '--script', 'look_face.gd', '--', os.path.join(proj, 'job.json')]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        expect(f'DREW {len(suns)}' in r.stdout, f'Godot drew nothing: {r.stdout[-600:]} {r.stderr[-900:]}')
        whole, inner = [], []
        for i, a in enumerate(mine):
            b = pixels(os.path.join(proj, f'{prefix}{i}.png'))[..., :3]; figure = a[..., 3] > .99; flat = a[..., :3] * figure[..., None]
            off = np.abs(flat - b).max(-1) > 8.5 / 255; hi = lo = flat
            for axis in (0, 1):
                hi = np.maximum.reduce([np.roll(hi, k, axis) for k in range(-2, 3)]); lo = np.minimum.reduce([np.roll(lo, k, axis) for k in range(-2, 3)])
            whole.append(float(off[figure].mean())); inner.append(float(off[figure & ((hi - lo).max(-1) < 8.5 / 255)].mean()))
        return whole, inner
    whole, inner = draw(file, 'godot_')
    expect(max(inner) < .001 and max(whole) < .015, f'away from edges {[f"{x:.2%}" for x in inner]}, whole figure {[f"{x:.2%}" for x in whole]}')
    d = look.load(file)
    for e in d['materials']:
        if 'face_map' in e: e['face_map']['left'] = [-x for x in e['face_map']['left']]
    wrong = os.path.join(os.path.dirname(file), 'wrong.look.json')
    with open(wrong, 'w') as fh: json.dump(d, fh)
    whole, _ = draw(wrong, 'wrong_'); expect(max(whole) > .1, f'the comparison does not notice a mirrored engine: {whole}')


if __name__ == '__main__': main()
