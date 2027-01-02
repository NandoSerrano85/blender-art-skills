"""blender-cel-shading, the detail in a toon shadow: a baked normal map and its mask move the shadow edge and nothing else, a rim can be
aimed, Solidify's clamp thins an outline, cel_check says where a line is wider than the gap it sits in, and what leaves Blender is said
truthfully. Without the new arguments nothing changes. The pictures need Eevee, which needs a graphics context (see run.py).
"""
SECONDS = 180
import contextlib, hashlib, io, json, math, os, struct
from harness import case, expect, main, use, out, pixels, Skip
use('blender-modeling', 'blender-cel-shading', 'blender-lighting-render', 'blender-character-modeling')
import bpy
from mathutils.bvhtree import BVHTree
import bmesh
import numpy as np
from mathutils import Matrix, Vector
import build as b, toon as t, cel_check as cc, studio as s, leaving as lv

BASE, DARK = '#e0b090', '#203060'


# ------------------------------------------------------------------ things to look at, and pictures that hold numbers
def ball(name='ball', material=None, half=False, uv=True, at=(0, 0, 0), radius=.5):
    """A ball whose UVs are laid on from the front: u runs left to right, v up, so a place in the picture is a place on the map.
    half=True: the right half and a Mirror modifier, which shares the UVs."""
    o = b.lathe(name, [(0, -radius)] + [(radius * math.cos(a), radius * math.sin(a)) for a in [-1.5708 + 3.1416 * k / 24 for k in range(1, 24)]] + [(0, radius)], at=at, segments=48, material=material)
    me = o.data
    for layer in list(me.uv_layers): me.uv_layers.remove(layer)
    if half:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x < 0], context='FACES'); bm.to_mesh(me); bm.free()
        o.modifiers.new('mirror', 'MIRROR')
    if uv:
        layer = me.uv_layers.new(name='UVMap')
        for l in me.loops: p = me.vertices[l.vertex_index].co; layer.data[l.index].uv = (p.x / (2 * radius) + .5, p.z / (2 * radius) + .5)
    for p in me.polygons: p.use_smooth = True
    return o


def picture(name, rgb, data=True, save=None):
    """An image from an array (rows from the bottom up, as Blender holds them)."""
    h, w = rgb.shape[:2]; img = bpy.data.images.new(name, w, h, alpha=True, is_data=data)
    a = np.ones((h, w, 4), np.float32); a[..., :3] = rgb; img.pixels.foreach_set(a.ravel()); img.update()
    if save:
        img.filepath_raw = out(save); img.file_format = 'PNG'; img.save()
    return img


def tilted(name='tilt', x=.6, y=0.0, size=32, **how):
    """A normal map that leans every point the same way: x toward +u, y toward +v."""
    n = np.array([x, y, math.sqrt(1 - x * x - y * y)]); return picture(name, np.zeros((size, size, 3)) + n * .5 + .5, **how)


def onfile(img):
    """The path of a saved picture that is not loaded: a file written from a scene holds pictures that are files."""
    path = img.filepath_raw; bpy.data.images.remove(img); return path


def left_white(name='mask', size=32, **how):
    a = np.zeros((size, size, 3)); a[:, :size // 2] = 1; return picture(name, a, **how)


def heights(h):
    """The normal map (OpenGL) of a height field given in units of one pixel; rows run up."""
    dy, dx = np.gradient(h); n = np.dstack([-dx, -dy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True); return n * .5 + .5


def render(name, objs, azimuth=0, elevation=0, engine='eevee', size=(140, 140)):
    t.setup(size, transparent=True); sc = bpy.context.scene; sc.eevee.taa_render_samples = 16
    s.camera(objs, azimuth=azimuth, elevation=elevation, size=size, margin=1.3, ortho=True)
    if engine == 'cycles': sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.device = 'CPU'
    sc.render.filepath = out(name + '.png'); bpy.ops.render.render(write_still=True)
    return pixels(sc.render.filepath)


def like(a, colour, tol=.06):
    rgb = np.array([int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    return (np.abs(a[..., :3] - rgb).max(-1) < tol) & (a[..., 3] > .9)


def differ(a, b_, where=None):
    """The share of the solid pixels (of the part `where`) that are dark in one picture and not in the other."""
    solid = (a[..., 3] > .99) & (b_[..., 3] > .99)
    if where is not None: solid &= where
    return float((like(a, DARK) != like(b_, DARK))[solid].mean())


def halves(a):
    h, w = a.shape[:2]; x = np.arange(w)[None, :].repeat(h, 0); return x < w // 2 - 3, x > w // 2 + 3


def scene(direction=(-1, -.6, .2), cast=False, smooth='smooth', half=False, **how):
    """One ball under one light. how: the arguments of toon()."""
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light(direction, cast=cast)
    m = t.toon('skin', BASE, DARK, cast=cast, **{k: (v() if callable(v) else v) for k, v in how.items()})
    o = ball(material=m, half=half)
    if smooth == 'round': t.round_normals(o, (0, 0, -.15))
    return o


# ------------------------------------------------------------------ the normal map and its mask
@case('a normal map moves the edge of the shadow where its mask is black and nowhere else, on both tone ways, with smooth and round normals', needs='eevee')
def _():
    for cast in (False, True):
        for smooth in ('smooth', 'round'):
            if cast and smooth == 'round': continue
            tag = f'{"cast" if cast else "plain"}_{smooth}'; how = dict(cast=cast, smooth=smooth)
            plain = render(f'{tag}_0', [scene(**how)])
            flat = render(f'{tag}_flat', [scene(normal_map=lambda: tilted(x=0), **how)])
            bent = render(f'{tag}_bent', [scene(normal_map=tilted, **how)])
            held = render(f'{tag}_held', [scene(normal_map=tilted, normal_mask=left_white, **how)])
            left, right = halves(plain)
            expect(differ(plain, flat) < .004, f'{tag}: a flat normal map changed {differ(plain, flat):.1%} of the tones')
            expect(differ(plain, bent, left) > .04 and differ(plain, bent, right) > .04, f'{tag}: the tilted map moved the shadow edge on {differ(plain, bent, left):.1%} of the left and {differ(plain, bent, right):.1%} of the right')
            expect(differ(held, plain, left) < .004, f'{tag}: where the mask is white {differ(held, plain, left):.1%} still differs from the plain normal')
            expect(differ(held, bent, right) < .004, f'{tag}: where the mask is black {differ(held, bent, right):.1%} differs from the map with no mask')


    toward = lambda: tilted(x=-.6)                          # leaning to the light: lit where the plain normal is not
    a, b_ = (render(f'toward_{c}', [scene(cast=c, normal_map=toward)]) for c in (False, True))
    expect(differ(a, b_) < .05, f'with nothing to cast a shadow, cast=True differs from the plain way in {differ(a, b_):.1%}: the sun\'s own edge does not read the map')


@case('a normal map reads the same in Cycles as in Eevee, and its mask holds there too', needs='eevee')
def _():
    plain = render('cycles_0', [scene()], engine='cycles'); bent = render('cycles_bent', [scene(normal_map=tilted)], engine='cycles')
    held = render('cycles_held', [scene(normal_map=tilted, normal_mask=left_white)], engine='cycles'); eevee = render('cycles_eevee', [scene(normal_map=tilted)])
    left, right = halves(plain)
    expect(differ(plain, bent) > .04, f'the map changed {differ(plain, bent):.1%} in Cycles')
    expect(differ(bent, eevee) < .02, f'Cycles and Eevee differ in {differ(bent, eevee):.1%} of the tones')
    expect(differ(held, plain, left) < .006 and differ(held, bent, right) < .006, f'in Cycles the mask lets {differ(held, plain, left):.1%} through and changes {differ(held, bent, right):.1%} outside it')


@case('a normal map on a mirrored half bends the other way there, as a mirrored surface must', needs='eevee')
def _():
    top = (0, -.5, .85)
    plain = render('mirror_0', [scene(top, half=True)])
    for engine in ('eevee', 'cycles'):
        bent = render(f'mirror_{engine}', [scene(top, half=True, normal_map=lambda: tilted(x=.5, y=.3))], engine=engine)
        left, right = halves(bent); other = float((like(bent, DARK) != like(bent, DARK)[:, ::-1]).mean())
        expect(differ(plain, bent, left) > .02 and differ(plain, bent, right) > .02, f'{engine}: the map changed {differ(plain, bent, left):.1%} and {differ(plain, bent, right):.1%} of the halves')
        expect(other < .006, f'{engine}: the two halves are not each other\'s mirror image ({other:.1%} of the picture differs)')


@case('a normal map turns and moves with the object', needs='eevee')
def _():
    d = Vector((-1, -.6, .2))
    first = render('turn_0', [scene(tuple(d), normal_map=lambda: tilted(x=.4, y=.5))])
    turn = Matrix.Rotation(math.radians(90), 4, 'Y')
    o = scene(tuple(turn @ d), normal_map=lambda: tilted(x=.4, y=.5)); o.matrix_world = turn; turned = render('turn_90', [o])
    wrong = min(float((like(turned, DARK) != np.rot90(like(first, DARK), k)).mean()) for k in (1, 3))
    expect(wrong < .012, f'turned with its light, {wrong:.1%} of the picture is not the turned picture')
    o = scene(tuple(d), normal_map=lambda: tilted(x=.4, y=.5)); o.location = (3, -2, 1); moved = render('turn_moved', [o])
    expect(differ(first, moved) < .006, f'moved, {differ(first, moved):.1%} of the tones changed')


def refused(call, *words):
    try: call()
    except ValueError as e:
        expect(all(w.lower() in str(e).lower() for w in words), f'refused, but in other words: {e}'); return
    expect(False, f'accepted (it should have said {words})')


@case('wrong pictures and directions are refused in words, and the material is left as it was')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1))
    m = t.toon('skin', BASE, DARK); before = dump(m)
    good = tilted(); o = ball('worn', m, uv=False)
    x, y = np.meshgrid(np.arange(64) / 64, np.arange(64) / 64)
    bumps = heights(1.6 * np.sin(6.283 * (x + y) * 2) + 1.6 * np.sin(6.283 * x * 3) * np.sin(6.283 * y * 3)); turned = bumps.copy(); turned[..., 1] = 1 - turned[..., 1]
    call = lambda **how: lambda: t.toon('skin', BASE, DARK, **how)
    refused(call(normal_map=good), 'worn', 'no UV map')
    bpy.data.objects.remove(o); refused(call(normal_map=good, on=ball('bare', uv=False)), 'bare', 'no UV map')
    refused(call(normal_map=tilted('col', data=False)), 'read as colour', 'Non-Color')
    refused(call(normal_map=picture('photo', np.random.default_rng(0).random((32, 32, 3)))), 'no tangent normal map')
    refused(call(normal_map=picture('black', np.zeros((32, 32, 3)))), 'black all over')
    refused(call(normal_map=picture('directx', turned)), 'green channel', 'other way up')
    refused(call(normal_map=out('nothing_here.png')), 'cannot be read')
    down = np.zeros((32, 32, 3)) + (.5, .5, 1.0); down[:10] = (.5, .5, 0.0)        # 31 % of it faces into the surface
    refused(call(normal_map=picture('inward', down)), 'no tangent normal map')
    refused(call(normal_map=picture('short', np.zeros((32, 32, 3)) + (.5, .5, .7))), 'no tangent normal map')
    for bad in (None, 'dots', 3, ['dots']): refused(call(normal_map=good, on=bad), 'on=')
    t.toon('worn_set', BASE, normal_map=good, on={ball('set')}); t.toon('worn_gen', BASE, normal_map=good, on=(x for x in [ball('gen')]))
    t.toon('worn_col', BASE, normal_map=good, on=bpy.context.scene.collection.objects[:0])
    lin = bpy.data.images.load(onfile(tilted('linear', save='linear.png'))); lin.colorspace_settings.name = 'Linear Rec.709'; t.toon('linear', BASE, normal_map=lin)
    expect(lin.colorspace_settings.name == 'Linear Rec.709', 'a linear picture is taken as it is')
    refused(call(normal_mask=good), 'normal_mask without normal_map')
    refused(call(normal_map=good, normal_mask=tilted('srgb', data=False)), 'normal_mask', 'read as colour')
    refused(call(rim_from=(0, 0, 0)), 'rim_from')
    refused(call(rim_from='no such empty'), 'no object named')
    expect(dump(m) == before, 'a refused call changed the material')
    right = picture('opengl', bumps)
    expect(t.green_of(right) == 'up' and t.green_of(bpy.data.images['directx']) == 'down', f'green_of read {t.green_of(right)} and {t.green_of(bpy.data.images["directx"])} from bumps')
    folds = picture('folds', heights(3 * np.sin(6.283 * x * 3)))
    expect(t.green_of(folds) is None and t.green_of(good) is None, f'folds that run straight up say nothing about green: {t.green_of(folds)}, {t.green_of(good)}')
    meant = bpy.data.images['directx']; meant['green'] = 'up'; t.toon('meant', BASE, normal_map=meant)
    rough = bumps + np.random.default_rng(1).normal(0, .072, bumps.shape); rough[..., 1] = 1 - rough[..., 1]       # noise enough that green can hardly be told
    rough = picture('rough', rough); expect(t.green_of(rough) is None, f'a noisy map reads {t.green_of(rough)}: too sure of itself')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): t.toon('rough', BASE, normal_map=rough)
    expect('cannot be told' in said.getvalue(), f'green was not checked and nothing says so: {said.getvalue()!r}')
    y, x = np.mgrid[0:256, 0:256] - 128.0; dot = heights(2 * np.exp(-(x * x + y * y) / 8)); dot[..., 1] = 1 - dot[..., 1]
    expect(t.green_of(picture('one bump', dot)) == 'down', 'one small bump with green turned over')
    t._READ.clear(); big = tilted('again'); t.toon('m1', BASE, normal_map=big); t.toon('m2', BASE, normal_map=big)
    expect(len(t._READ) == 1, f'one picture was judged {len(t._READ)} times')
    big.pixels.foreach_set(np.zeros(32 * 32 * 4, np.float32) + 1); refused(call(normal_map=big), 'no tangent normal map')
    t.toon('folded', BASE, normal_map=folds); t.toon('loaded', BASE, normal_map=tilted('onfile', save='onfile.png').filepath_raw)
    o = ball('dots', t.toon('dotted', BASE), uv=True)
    for bad in (-1, 1.5, 'x', True): refused(lambda: t.ink(o, .01, clamp=bad), 'clamp')
    t.ink(o, .01, clamp=np.float32(.45)); t.ink(o, .01)
    for bad in ((75, 50), (-1, 40), (50, 200)): refused(call(rim_from=(1, 0, 0), rim_from_angle=bad), 'rim_from_angle')


# ------------------------------------------------------------------ the aimed rim
def rim_at(a):
    """Where the rim colour is, as (to the right, up) from the middle of the ball in the picture, each -1 to 1."""
    mask = like(a, '#ff20ff', .1)
    expect(mask.sum() > 60, f'no rim in the picture ({mask.sum()} pixels)')
    y, x = np.nonzero(mask); ys, xs = np.nonzero(a[..., 3] > .9); cx, cy, r = (xs.max() + xs.min()) / 2, (ys.max() + ys.min()) / 2, (xs.max() - xs.min()) / 2
    return (x.mean() - cx) / r, (cy - y.mean()) / r


def rimmed(direction=(-1, -1, 1), **how):
    return scene(direction, rim_from_color='#ff20ff', rim_width=.4, **how)


@case('an aimed rim stays where it is aimed in the world, whatever the light and the camera do', needs='eevee')
def _():
    o = rimmed(rim_from=(0, 0, 1))
    for azimuth in (0, 90, 180):
        x, y = rim_at(render(f'rim_top_{azimuth}', [o], azimuth=azimuth))
        expect(y > .6 and abs(x) < .15, f'rim from above, camera at {azimuth}: the rim is at {x:.2f}, {y:.2f}')
    a = render('rim_right', [rimmed(rim_from=(1, 0, 0))]); x, y = rim_at(a)
    expect(x > .6 and abs(y) < .15, f'rim from +X seen from the front is at {x:.2f}, {y:.2f}')
    b_ = render('rim_right_other_light', [rimmed((1, -1, -1), rim_from=(1, 0, 0))])
    expect(float((like(a, '#ff20ff', .1) != like(b_, '#ff20ff', .1)).mean()) < .003, 'the rim moved with the light')
    x, y = rim_at(render('rim_right_behind', [rimmed(rim_from=(1, 0, 0))], azimuth=180))
    expect(x < -.6, f'rim from +X seen from behind should be on the left of the picture, it is at {x:.2f}')


@case('an aimed rim given as an empty follows what the empty is parented to, live', needs='eevee')
def _():
    o = rimmed(rim_from=lambda: t.light((1, 0, 0), name='rim aim').name); aim = bpy.data.objects['rim aim']
    x, y = rim_at(render('rim_empty', [o])); expect(x > .6, f'the rim from the empty is at {x:.2f}, {y:.2f}')
    aim.parent = o; o.rotation_euler = (0, -math.pi / 2, 0); bpy.context.view_layer.update()
    x, y = rim_at(render('rim_empty_turned', [o])); expect(y > .6 and abs(x) < .2, f'parented to the ball and turned up, the rim is at {x:.2f}, {y:.2f}')
    o.rotation_euler = (0, 0, 0); render('rim_empty_cam', [o]); cam = bpy.context.scene.camera
    bpy.context.view_layer.update(); keep = aim.matrix_world.copy(); aim.parent = cam; aim.matrix_world = keep
    turn = Matrix.Rotation(math.radians(90), 4, 'Z'); cam.matrix_world = turn @ cam.matrix_world; bpy.context.view_layer.update()     # walk the camera round: the rim walks with it
    sc = bpy.context.scene; sc.render.filepath = out('rim_empty_round.png'); bpy.ops.render.render(write_still=True)
    x, y = rim_at(pixels(sc.render.filepath)); expect(x > .6, f'parented to the camera and the camera walked a quarter round, the rim is at {x:.2f}, {y:.2f}')
    expect(len(bpy.data.materials['skin'].node_tree.animation_data.drivers) >= 6, 'the rim reads the empty through drivers')


@case('the aimed rim fades with the angle to its aim: full up to the first angle, gone at the second', needs='eevee')
def _():
    starts = []
    for angle in ((50, 75), (85, 89)):
        a = render(f'rim_angle_{angle[0]}', [scene((-1, -1, 1), rim_from=(1, 0, 0), rim_from_color='#ff20ff', rim_width=1.1, rim_from_angle=angle)])
        _, x = np.nonzero(like(a, '#ff20ff', .1)); _, xs = np.nonzero(a[..., 3] > .9)
        starts.append(float((x.min() - (xs.max() + xs.min()) / 2) / ((xs.max() - xs.min()) / 2)))
    expect(.3 < starts[0] < .65 and -.05 < starts[1] < .2, f'seen from the front, the rim from +X begins at {starts[0]:.2f} of the radius with (50, 75) and {starts[1]:.2f} with (85, 89)')


@case('the tones of deep and a grey mask read the map, and the old rim and the highlight do not', needs='eevee')
def _():
    third = '#30a050'
    a = render('deep_0', [scene((-1, -1, .2), deep=third, deep_at=-.2)]); b_ = render('deep_bent', [scene((-1, -1, .2), deep=third, deep_at=-.2, normal_map=tilted)])
    moved = float((like(a, third) != like(b_, third)).mean()); expect(moved > .02, f'the edge of deep moved on {moved:.1%} of the picture')
    half = math.sin(math.asin(.6) / 2); grey = lambda: picture('grey', np.zeros((8, 8, 3)) + .5)
    a = render('grey_mask', [scene((-1, -.6, .2), at=.6, normal_map=tilted, normal_mask=grey)]); b_ = render('half_tilt', [scene((-1, -.6, .2), at=.6, normal_map=lambda: tilted(x=half))])
    expect(differ(a, b_) < .006, f'a mask at half gives a normal half way, of length 1: {differ(a, b_):.1%} differs from a map that leans half as far')
    for tone in (dict(), dict(paint='p', cast=False)):
        seen = []
        for bumps in (None, tilted):
            o = scene((-1, -.6, .5), rim=1.0, rim_color='#ff20ff', rim_width=.4, normal_map=bumps, **tone)
            if tone: a_ = o.data.attributes.new('p', 'FLOAT', 'POINT'); a_.data.foreach_set('value', [.5] * len(o.data.vertices))
            seen.append(like(render(f'old_rim_{bool(bumps)}_{bool(tone)}', [o]), '#ff20ff', .1))
        wrong = float((seen[0] != seen[1]).mean()); expect(seen[0].sum() > 100 and wrong < .002, f'the old rim changed with a normal map on {wrong:.1%} of the picture')


@case('the aimed rim takes its strength, and an aim of any length', needs='eevee')
def _():
    a = render('aim_1', [scene(rim_from=(1, 0, 0), rim_from_color='#ff20ff', rim_width=.4)])
    b_ = render('aim_3', [scene(rim_from=(3, 0, 0), rim_from_color='#ff20ff', rim_width=.4)])
    none = render('aim_off', [scene(rim_from=(1, 0, 0), rim_from_color='#ff20ff', rim_width=.4, rim_from_strength=0.0)])
    expect(float((like(a, '#ff20ff', .1) != like(b_, '#ff20ff', .1)).mean()) < .001, 'an aim three long is another rim')
    expect(not like(none, '#ff20ff', .1).any(), 'at strength 0 there is still a rim')


# ------------------------------------------------------------------ nothing else changed
def dump(mat):
    """A material, node for node: every node with its settings and unlinked values, every link."""
    nt = mat.node_tree; at = {n: i for i, n in enumerate(nt.nodes)}; lines = []
    for n in nt.nodes:
        how = [getattr(n, k) for k in ('operation', 'blend_type', 'data_type', 'attribute_name') if hasattr(n, k)]
        values = []
        for i in n.inputs:
            if i.is_linked or not i.enabled or not hasattr(i, 'default_value'): continue
            v = i.default_value
            values.append((i.identifier, v if isinstance(v, str) else [round(float(x), 5) for x in v] if hasattr(v, '__len__') else round(float(v), 5)))
        lines.append(f'{n.bl_idname} {how} {values}')
    lines += sorted(f'{at[k.from_node]}.{k.from_socket.identifier}>{at[k.to_node]}.{k.to_socket.identifier}' for k in nt.links)
    for d in (nt.animation_data.drivers if nt.animation_data else []):
        lines.append(f'driver {d.data_path}[{d.array_index}] {d.driver.expression} {[v.targets[0].data_path for v in d.driver.variables]}')
    lines.append(f'cel {sorted((k, v if isinstance(v, str) else round(v, 5)) for k, v in mat.get("cel", {}).items())} {mat.use_backface_culling}')
    return lines


def plain_looks():
    """Materials and outlines made without any of the new arguments: {name: hash of their dump}."""
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-.5, -.7, .6))
    paint = picture('paint', np.zeros((4, 4, 3)) + .5, data=False)
    made = {'plain': t.toon('plain', BASE), 'all': t.toon('all', BASE, highlight='#ffffff', shine=.5, rim=.8, deep=True, fade=('#102030', -.4, .4)),
            'cast': t.toon('cast', BASE, cast=True), 'painted': t.toon('painted', BASE, picture=paint), 'layers': t.toon('layers', BASE, layers=[('m', '#112233')], band=(0, .1, '#ffffff'))}
    o = ball(material=made['plain']); m = t.ink(o, .01)
    got = {k: dump(v) for k, v in made.items()}
    got['ink'] = dump(o.data.materials[m.material_offset]) + [f'{m.type} {m.thickness:.5f} {m.offset:.2f} {m.use_flip_normals} {m.use_rim} {m.thickness_clamp:.3f} {m.material_offset} {m.use_quality_normals} {m.vertex_group!r}']
    t.ink_mesh(o, .01); me = o.data
    got['ink_mesh'] = [f'{len(me.vertices)} {len(me.polygons)} {sorted(k for k in o.keys())}'] + [' '.join(f'{x:.5f}' for x in v.co) for v in me.vertices][::37]
    return {k: hashlib.sha256('\n'.join(v).encode()).hexdigest()[:16] for k, v in got.items()}


# What the code on main before normal_map, rim_from and clamp makes of plain_looks(). A change that means to alter what toon() or ink()
# build by default writes the new values here: the failure prints them.
AS_BEFORE = {'plain': '6cba438ef2d0f313', 'all': '081e6a509edc7ca2', 'cast': 'a717e15e7892f000', 'painted': 'b39fc2f9f5a43c84', 'layers': 'f1eff4a2ac548396',
             'ink': 'f49bc0aec907f314', 'ink_mesh': '188cfdb9c0307f49'}


@case('without the new arguments every material and outline is what it was, node for node')
def _():
    got = plain_looks()
    expect(got == AS_BEFORE, f'changed: {sorted(k for k in got if got[k] != AS_BEFORE.get(k))}; now {got}')


# ------------------------------------------------------------------ the clamp and the gap report
def reach(o):
    """How far every shell point of an outlined mesh stands from its skin point, as drawn, and where the skin point is."""
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    try:
        n = len(me.vertices) // 2; return np.array([(me.vertices[i + n].co - me.vertices[i].co).length for i in range(n)]), np.array([ev.matrix_world @ me.vertices[i].co for i in range(n)])
    finally: ev.to_mesh_clear()


def neighbours(gap=.002, scale=1.0):
    """Two balls of radius 25 mm with this gap between them along X."""
    bpy.ops.wm.read_factory_settings(use_empty=True); m = t.toon('a', BASE)
    a, b_ = (ball(n, m, radius=.025, at=(i * (.05 + gap) * scale, 0, 0)) for i, n in enumerate(('near', 'other')))
    a.scale = b_.scale = (scale,) * 3; bpy.context.view_layer.update(); return a


@case('clamp thins a line only where there is no room, the same in the modifier and in the mesh, at any scale')
def _():
    widths = {}
    for how, scale in (('ink', 1), ('ink_mesh', 1), ('ink', 3)):
        o = neighbours(scale=scale); (t.ink if how == 'ink' else t.ink_mesh)(o, .004, clamp=.4); bpy.context.view_layer.update()
        got, P = reach(o); facing = P[:, 0] > .0248 * scale; away = P[:, 0] < .01 * scale
        expect(facing.sum() and got[facing].max() < .4 * .002 * 1.6, f'{how} at scale {scale}: toward a 2 mm gap the line is {got[facing].max() * 1000:.2f} mm, over 0.4 of the gap')
        expect(np.abs(got[away] - .004).max() < 2e-4, f'{how} at scale {scale}: away from the gap the line is {got[away].min() * 1000:.2f} mm, not the 4 asked')
        widths[how, scale] = got
    expect(np.abs(widths['ink', 1] - widths['ink_mesh', 1]).max() < 2e-4, 'the modifier and the mesh differ')
    o = neighbours(gap=.00002); t.ink(o, .004, clamp=.4); bpy.context.view_layer.update()
    expect(reach(o)[0].min() > .05 * .004, f'a line is never thinned to nothing: {reach(o)[0].min() * 1000:.3f} mm')
    expect(np.abs(widths['ink', 1] - widths['ink', 3]).max() < 2e-4, 'in the object\'s own units a scale of 3 changes the widths')
    o = neighbours(); t.ink(o, .004, clamp=.4); t.ink(o, .004); bpy.context.view_layer.update()
    expect(np.abs(reach(o)[0] - .004).max() < 2e-4 and 'ink gap' not in o.vertex_groups, 'without clamp the full width, and no group left from before')
    g = o.vertex_groups.new(name='half'); g.add(range(len(o.data.vertices)), .5, 'REPLACE'); t.ink(o, .004, group='half', clamp=.4); bpy.context.view_layer.update()
    got, P = reach(o); expect(np.abs(got - widths['ink', 1] * .5).max() < 2e-4, 'a group of one half should halve what the clamp leaves')


@case('clamp measures cloth over skin that it pierces in another place')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    neck = b.lathe('neck', [(0, -.05)] + [(.04, z / 1000) for z in (-50, -20, -8, -4, 0, 4, 8, 20, 50)] + [(0, .05)], material=t.toon('skin', BASE), segments=48)
    collar = b.lathe('collar', [(.0415, -.01), (.05, -.01), (.05, .01), (.0415, .01), (.0415, -.01)], material=t.toon('cloth', BASE), segments=48)
    collar.location.x = .0018; bpy.context.view_layer.update()                   # through the neck on one side, 3.3 mm off it on the other
    left = cc._room(neck, .006, .4)[0]; far = [x for x, v in zip(left, neck.data.vertices) if v.co.x > .039 and abs(v.co.z) < .006]
    expect(far and min(far) < .4, f'3.3 mm off a 6 mm line the neck keeps {min(far):.0%} of it')


def lined(objs, width=.004):
    for o in objs: t.ink(o, width)
    bpy.context.view_layer.update(); return cc.gaps(quiet=True)


def pair(gap, mats=('a', 'a'), names=('one', 'two')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return [b.box(n, (.05, .05, .05), at=(i * (.05 + gap), 0, 0), material=t.toon(m, BASE)) for i, (n, m) in enumerate(zip(names, mats))]


@case('cel_check.gaps finds gaps that one line crosses and gaps that two close: between parts, in a collar, and not where there is room')
def _():
    got = lined(pair(.002))
    expect(got['places'] and abs(got['places'][0]['gap'] - .002) < 3e-4 and abs(got['places'][0]['width'] - .004) < 3e-4 and got['places'][0]['grade'] == 'through', f'a 2 mm gap under a 4 mm line: {got["places"][:2]}')
    said = [str(n) for n in got['notes'] if 'its outline' in str(n) or 'close the gap' in str(n)]; expect(len(said) == 2, f'one note for each of the two objects, not {said}')
    for gap in (.0045, .006, .0075):
        got = lined(pair(gap))['places']; expect(got and {p['grade'] for p in got} == {'closed'}, f'two 4 mm lines close a {gap * 1000} mm gap: {got[:2]}')
    expect(not lined(pair(.009))['places'], 'a 9 mm gap holds two 4 mm lines')
    expect(block_and_sheet(0), 'a sheet 1.5 mm off that faces the block')
    got = block_and_sheet(0, away=True); expect(not got, f'a sheet that turns its back is not what a gap is measured to: {got[:2]}')
    one = pair(.006); t.ink(one[0], .004); bpy.context.view_layer.update()
    expect(not cc.gaps(quiet=True)['places'], 'one 4 mm line in a 6 mm gap, the other side without')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    neck = b.lathe('neck', [(0, -.05), (.04, -.05), (.04, .05), (0, .05)], material=t.toon('skin', BASE), segments=48)
    collar = b.lathe('collar', [(.0415, -.01), (.05, -.01), (.05, .01), (.0415, .01), (.0415, -.01)], material=t.toon('cloth', BASE), segments=48)
    places = lined([neck, collar])['places']
    expect(places and any({p['object'], p['other']} == {'neck', 'collar'} for p in places), f'a collar 1.5 mm off the neck: {places[:3]}')


def block_and_sheet(turn, away=False, x=.0265):
    """A cube of 50 mm with an outline, and one flat sheet without, beside its face toward +X: turned about Z, and facing it or away."""
    bpy.ops.wm.read_factory_settings(use_empty=True); objs = []
    for name in ('block', 'sheet'):
        bm = bmesh.new()
        if name == 'block':
            bmesh.ops.create_cube(bm, size=.05); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=9, use_grid_fill=True)
        else:
            co = [(0, -.025, -.025), (0, -.025, .025), (0, .025, .025), (0, .025, -.025)]
            bm.faces.new([bm.verts.new(c) for c in (co[::-1] if away else co)])
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=9, use_grid_fill=True)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        me.materials.append(t.toon(name, BASE)); objs.append(o)
    objs[1].location.x = x; objs[1].rotation_euler = (0, 0, turn); bpy.context.view_layer.update()
    return lined(objs[:1], .006)['places']


@case('cel_check.gaps measures turned, mesh-outlined and curve things, small things near large faces, and names what it cannot')
def _():
    objs = pair(.002); turn = Matrix.Rotation(math.radians(90), 4, 'Z'); bpy.context.view_layer.update()
    for o in objs: o.matrix_world = turn @ o.matrix_world
    got = lined(objs)['places']; expect(got and abs(got[0]['gap'] - .002) < 3e-4, f'turned a quarter: {got[:2]}')
    objs = pair(.002)
    for o in objs: t.ink_mesh(o, .004)
    bpy.context.view_layer.update(); got = cc.gaps(quiet=True)['places']; expect(got, 'lines that ink_mesh put in the mesh are not asked about')
    objs[1].hide_render = True; got = cc.gaps(quiet=True)['places']; expect(not got, f'a part that is not rendered was measured: {got[:2]}')
    got = block_and_sheet(math.radians(40), x=.043); expect(got, 'a face 40 degrees off head on faces back')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    wall = b.box('wall', (.6, .02, .6), material=t.toon('wall', BASE)); b.box('knob', (.02, .02, .02), at=(.07, .021, .09), material=t.toon('knob', BASE))
    t.ink(wall, .004); bpy.context.view_layer.update(); got = cc.gaps(quiet=True)['places']
    expect(got and got[0]['object'] == 'wall' and got[0]['other'] == 'knob', f'a knob without a line 1 mm off a large outlined wall: {got[:2]}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cu = bpy.data.curves.new('strands', 'CURVE'); cu.dimensions, cu.bevel_depth, cu.use_fill_caps = '3D', .005, True
    for x in (0, .012):
        sp = cu.splines.new('POLY'); sp.points.add(4)
        for i, p in enumerate(sp.points): p.co = (x, 0, i * .025, 1)
    o = bpy.data.objects.new('strands', cu); bpy.context.scene.collection.objects.link(o); cu.materials.append(t.toon('hair', BASE))
    got = lined([o])['places']; expect(got, 'two strands of one curve 2 mm apart under a 4 mm line')
    refused(lambda: t.ink(o, .004, clamp=.4), 'clamp', 'mesh')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = ball(material=t.toon('a', BASE)); mb = bpy.data.metaballs.new('drop'); mb.elements.new(); bpy.context.scene.collection.objects.link(bpy.data.objects.new('drop', mb))
    got = lined([o]); expect('drop' in got['not_measured'] and any('drop' in str(n) for n in got['notes']), f'a metaball is not measured and is not named: {got["not_measured"]}')


@case('a sky ball or a room round the scene hides nothing, a closed thing close round a gap does, and no camera is asked')
def _():
    def boxed(side, camera=False):
        objs = pair(.002); b.box('lid', (side,) * 3, at=(.026, 0, 0), material=t.toon('lid', BASE))
        if camera:
            cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); cam.location = (3, 0, 0); bpy.context.scene.camera = cam
        t.ink(objs[0], .004, clamp=.4); bpy.context.view_layer.update()
        low = float(reach(objs[0])[0].min()); t.ink(objs[1], .004); bpy.context.view_layer.update()
        t.ink(objs[0], .004); bpy.context.view_layer.update()
        got = cc.gaps(objs, quiet=True)
        return low, [p for p in got['places'] if 'lid' not in (p['object'], p['other'])], [str(n) for n in got['notes']]
    for camera in (False, True):
        low, places, notes = boxed(1.0, camera); expect(low < .004 * .5 and places, f'in a room of 1 m, camera {camera}: the line keeps {low * 1000:.2g} mm, {len(places)} places')
    low, places, notes = boxed(.12)
    expect(abs(low - .004) < 2e-4 and not places and any('left out' in n and 'or in a closed room' in n for n in notes), f'shut in a small box: {low}, {places[:2]}, {notes}')


@case('the clamp thins inside a room of walls, closed or not, and leaves what a coat covers')
def _():
    def walled(walls, camera=None):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        a = ball('one', t.toon('a', BASE), radius=.05); o = ball('two', t.toon('b', BASE), radius=.05, at=(.102, 0, 0))
        stone = t.toon('wall', BASE)
        for name, size, at in list((('left', (.02, 2, 2), (-1, 0, 0)), ('right', (.02, 2, 2), (1, 0, 0)), ('front', (2, .02, 2), (0, -1, 0)),
                                    ('back', (2, .02, 2), (0, 1, 0)), ('floor', (2, 2, .02), (0, 0, -1)), ('lid', (2, 2, .02), (0, 0, 1))))[:walls]:
            b.box(name, size, at=at, material=stone)
        if camera:
            cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); cam.location = camera; bpy.context.scene.camera = cam
        bpy.context.view_layer.update(); t.ink([a, o], .004, clamp=.45); return float(shares(a).min())
    free = walled(0); expect(free < .3, f'2 mm between two balls, 4 mm line: {free:.2f}')
    for walls, camera in ((6, None), (5, None), (4, (0, 0, 3)), (6, (.5, .5, .5))):
        got = walled(walls, camera); expect(abs(got - free) < .02, f'{walls} walls, camera {camera}: the line keeps {got:.2f} of its width in place of {free:.2f}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a = ball('one', t.toon('a', BASE), radius=.05); o = ball('two', t.toon('b', BASE), radius=.05, at=(.102, 0, 0))
    coat = ball('coat', t.toon('coat', BASE), radius=.11, at=(.051, 0, 0)); bpy.context.view_layer.update(); t.ink([a, o], .004, clamp=.45)
    expect(shares(a).min() > .99, f'covered by a coat, the line keeps {shares(a).min():.2f}')


@case('one touch of two materials silences only the wedge beside it, and one material is named')
def _():
    def bars(mats):
        bpy.ops.wm.read_factory_settings(use_empty=True); m = [t.toon(x, BASE) for x in mats]
        a = b.box('a', (.5, .02, .02), material=m[0]); o = b.box('b', (.5, .02, .02), at=(0, .022, 0), material=m[1])
        for x in (a, o):
            bm = bmesh.new(); bm.from_mesh(x.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=20, use_grid_fill=True); bm.to_mesh(x.data); bm.free()
        for v in o.data.vertices:                                             # one end sunk 4 mm into the other bar
            if v.co.x < -.24 and v.co.y < 0: v.co.y -= .006
        o.data.update()
        return lined([a, o])
    got = bars(('skin', 'cloth'))['places']
    expect(any(abs(p['at'][0]) < .1 for p in got), f'2 mm between two materials that touch at one end: {got[:3]}')
    got = bars(('one', 'one'))
    expect(not got['places'] and got['joined'] == [('a', 'b')] and any('not measured against each other' in str(n) for n in got['notes']), f'one material, joined: named as not measured, {got["joined"]}')


@case('cel_check.gaps keeps quiet about a figure of the kit, about parts that grow into each other, and about what nothing can see')
def _():
    import figure as f
    bpy.ops.wm.read_factory_settings(use_empty=True); skin = t.toon('skin', BASE)
    body = f.body(height=1.6, heads=6, material=skin).mesh; got = lined([body], .0043)
    expect(not got['places'], f'a bare figure at the line of a full-body picture: {got["places"][:3]}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    balls = [ball(f'ball{i}', t.toon(f'm{i}', BASE), at=(.049 * i, 0, 0), radius=.025) for i in range(2)]
    got = lined(balls)['places']; expect(not got, f'two parts that cut into each other are joined there: {got[:2]}')
    def hair(mats):
        bpy.ops.wm.read_factory_settings(use_empty=True); m = [t.toon(x, BASE) for x in mats]
        root = b.box('root', (.2, .05, .02), material=m[0]); x = [b.box(f'lock{i}', (.03, .04, .06), at=(-.016 + .032 * i, 0, .035), material=m[1]) for i in range(2)]
        return lined([root, *x])['places']
    expect(not hair(('hair', 'hair')), 'two locks 2 mm apart that grow from one root of the same material')
    expect(hair(('skin', 'hair')), 'two parts 2 mm apart that share only a floor of another material are a gap')


@case('cel_check says when a normal map meets a mesh with no UV map')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1))
    m = t.toon('skin', BASE, normal_map=tilted()); ball('bare', m, uv=False)
    notes = [str(n) for n in cc.check(quiet=True)]
    expect(any('bare has no UV map' in n for n in notes), f'{notes}')

@case('a thickness, a mirror or an armature after the line is said; the line last is not')
def _():
    def drawn_with(order):
        bpy.ops.wm.read_factory_settings(use_empty=True); o = ball('cloth', t.toon('skin', BASE), half=False)
        for step in order:
            if step == 'ink': t.ink(o, .012)
            else: o.modifiers.new('thick', 'SOLIDIFY').thickness = .02
        bpy.context.view_layer.update(); said = [str(n) for n in cc.check([o], quiet=True)]
        return reach_max(o), said
    width, said = drawn_with(('thick', 'ink')); expect(not any('comes before' in n for n in said), f'the line last: {said}')
    thick, said = drawn_with(('ink', 'thick')); expect(any('comes before solidify' in n for n in said), f'{said}')
    expect(thick > width * 1.5, f'why it is said: the line reaches {thick:.3f} where {width:.3f} was asked')


def reach_max(o):
    """How far the outline stands from the ball at most."""
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    try: return max(v.co.length for v in me.vertices) - .5
    finally: ev.to_mesh_clear()


@case('clamp works with shape keys, in the mesh with a group, and under the modifiers; the measure of another pose is said')
def _():
    o = neighbours(); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='wide')
    for d, v in zip(k.data, o.data.vertices): d.co = v.co * 1.0
    g = o.vertex_groups.new(name='half'); g.add(range(len(o.data.vertices)), .5, 'REPLACE'); n = len(o.data.vertices)
    t.ink_mesh(o, .004, group='half', clamp=.4); me = o.data
    wide = lambda key: np.array([(key.data[i + n].co - key.data[i].co).length for i in range(n)])
    near = np.array([me.vertices[i].co.x > .0248 for i in range(n)])
    for key in me.shape_keys.key_blocks:
        w = wide(key); expect(w[near].max() < .5 * .4 * .002 * 1.6 and abs(w.max() - .002) < 2e-4, f'shape {key.name}: {w[near].max() * 1000:.2f} mm toward the gap and {w.max() * 1000:.2f} away, with a group of one half')
    o = pair(.002)[0]
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=9, use_grid_fill=True); bm.to_mesh(o.data); bm.free()
    o.modifiers.new('sub', 'SUBSURF').levels = 2; bpy.context.view_layer.update()
    t.ink_mesh(o, .008, modifiers=True, clamp=.4); bpy.context.view_layer.update(); got = cc.shell_width(o)
    w = [x.weight for v in o.data.vertices for x in v.groups if x.group == o.vertex_groups['ink gap'].index]
    expect(float(o['ink_mesh_scale']) > 1.05, f'this case needs a modifier that changes the scale: {o["ink_mesh_scale"]}')
    expect(got and abs(got - .008) < 8e-4 and min(w) < .8 and max(w) == 1.0, f'under a subdivision the line is {got} wide where 8 mm is asked, shares {min(w):.2f} to {max(w):.2f}')

    o = neighbours(); t.ink(o, .004, clamp=.4); bpy.context.view_layer.update()
    state = lambda: (len(o.data.vertices), [(m.type, getattr(m, 'thickness', 0), getattr(m, 'vertex_group', '')) for m in o.modifiers], [g.name for g in o.vertex_groups],
                     sorted(a.name for a in o.data.attributes), [v.groups[0].weight for v in o.data.vertices if v.groups])
    before = state(); said = [str(x) for x in cc.check(quiet=True)]; cc.gaps(quiet=True)
    expect(state() == before, 'check() or gaps() changed the object')
    expect(not any('another shape' in x for x in said), f'just measured: {said}')
    o.location = (0, .3, 0); o.rotation_euler = (1, 0, 0); bpy.context.view_layer.update()
    expect(not any('another shape' in str(x) for x in cc.check(quiet=True)), 'moved and turned as a whole it is the same shape')
    for v in o.data.vertices:
        if v.co.x > 0: v.co.x *= 1.6
    o.data.update(); bpy.context.view_layer.update()
    for name, found in (('check', cc.check(quiet=True)), ('gaps', cc.gaps(quiet=True)['notes'])):
        expect(any('another shape' in str(x) for x in found), f'{name}() is silent about a measure taken on another shape')
    t.ink(o, .004, clamp=.4); bpy.context.view_layer.update(); expect(not any('another shape' in str(x) for x in cc.check(quiet=True)), 'measured again')


@case('cel_check says which UV map a normal map is read on, when a mesh has more than one')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1)); o = ball('cloth', t.toon('skin', BASE, normal_map=tilted()))
    expect(not any('UV maps' in str(n) for n in cc.check(quiet=True)), 'one UV map is no question')
    o.data.uv_layers.new(name='second'); o.data.uv_layers['second'].active_render = True
    expect(any('2 UV maps' in str(n) and '"second"' in str(n) for n in cc.check(quiet=True)), f'{[str(n) for n in cc.check(quiet=True)]}')


# ------------------------------------------------------------------ the clamp: what it is measured from, and what it leaves alone
def shares(o):
    """The share of the width that the clamp left at every point of the stored mesh."""
    g = o.vertex_groups['ink gap'].index
    return np.array([next((x.weight for x in v.groups if x.group == g), 0.0) for v in o.data.vertices])


def mesh_of(name, verts, faces, material=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o); me.materials.append(material or t.toon(name, BASE)); return o


def grid(name, x, y0, y1, away=False, material=None, n=10, z=.025):
    """A flat sheet across X at x, from y0 to y1, facing -X (toward what stands at the origin) or away."""
    P = [(x, y0 + (y1 - y0) * j / n, -z + 2 * z * k / n) for k in range(n + 1) for j in range(n + 1)]
    F = [(k * (n + 1) + j, (k + 1) * (n + 1) + j, (k + 1) * (n + 1) + j + 1, k * (n + 1) + j + 1) for k in range(n) for j in range(n)]
    return mesh_of(name, P, [f[::-1] for f in F] if away else F, material)


def face(away=False, y0=-.025, y1=.025):
    """A sheet at the origin that faces +X, and another 2 mm before it. Returns the shares of the first, by column along y."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = grid('near', 0, -.025, .025, away=True); grid('far', .002, y0, y1, away=away)
    bpy.context.view_layer.update(); t.ink(o, .006, clamp=.4)
    w = shares(o); y = np.array([round(v.co.y, 4) for v in o.data.vertices])
    return o, {k: float(w[y == k].min()) for k in sorted(set(y))}


@case('the clamp looks aslant too, eases into a thin place, and counts only what faces back')
def _():
    o, w = face(); expect(max(w.values()) < .2, f'1 mm of a 6 mm line across a 2 mm gap: {w}')
    expect('ink_rest' not in o.data.attributes, 'a helper attribute stayed in the mesh')
    o, w = face(y0=.0008); expect(w[0.0] < .55, f'0.8 mm aside of a sheet 2 mm off, a ray 30 degrees aslant meets it: the share is {w[0.0]:.2f}')
    expect(w[-.005] < .99 and w[-.015] == 1.0, f'the line eases into the thin place and no further: {w[-.005]:.2f}, {w[-.015]:.2f}')
    o, w = face(away=True); expect(min(w.values()) == 1.0, f'a sheet that turns its back is not what a gap is measured to: {w}')


@case('the clamp leaves a point its own neighbourhood, and measures mirrored sides and an object hidden in the view')
def _():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a = math.radians(30)                                      # a groove of two faces, 60 degrees between them
    rim = [(.02 * math.cos(s * a), y, .02 * math.sin(s * a)) for s in (1, -1) for y in (-.01, .01)]
    o = mesh_of('groove', [(0, -.01, 0), (0, .01, 0), *rim], [(0, 1, 3, 2), (1, 0, 4, 5)])
    bpy.context.view_layer.update(); t.ink(o, .02, clamp=.4); expect(shares(o).min() > .99, f'a point takes its own faces for a gap: {shares(o)}')
    def mirrored(hide=False):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        o = ball('half', t.toon('a', BASE), half=True, radius=.025); ball('other', t.toon('a2', BASE), radius=.025, at=(-.052, 0, 0))
        if hide: o.hide_set(True)
        bpy.context.view_layer.update(); t.ink(o, .004, clamp=.4); return o
    for hide in (False, True):
        o = mirrored(hide); w = shares(o)
        x = np.array([v.co.x for v in o.data.vertices])       # the stored half: its outermost points are the ones that mirror over to the neighbour
        expect(w[x > .0245].max() < .35 and w[x < .005].min() > .9 and 'ink_rest' not in o.data.attributes, f'the neighbour is on the mirrored side only, object hidden {hide}: {w[x > .0245].max():.2f} where it faces, {w[x < .005].min():.2f} at the seam')


@case('points at one place take one share: split edges, and a mesh that went out to a .glb and came back')
def _():
    o = neighbours(); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(o.data); bm.free()
    t.ink(o, .004, clamp=.4); bpy.context.view_layer.update(); got, P = reach(o); facing = P[:, 0] > .0248
    expect(got[facing].max() < .4 * .002 * 1.6, f'split at every edge, the line toward a 2 mm gap is still {got[facing].max() * 1000:.2f} mm somewhere')
    if not hasattr(bpy.ops.export_scene, 'gltf'): return
    o = neighbours(); other = bpy.data.objects['other']
    for x in (o, other):
        for p in x.data.polygons: p.use_smooth = False       # flat: the file holds a point for every face that meets at it
    bpy.ops.export_scene.gltf(filepath=out('split.glb'), use_selection=False)
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=out('split.glb'))
    objs = [x for x in bpy.context.scene.objects if x.type == 'MESH']
    for x in objs: x.data.materials.clear(); x.data.materials.append(t.toon('back', BASE))
    before = len(objs[0].data.vertices); t.ink(objs, .004, clamp=.4); bpy.context.view_layer.update()
    got = cc.gaps(quiet=True)['places']; expect(before > 2000 and not got, f'{before} points out of the file, {len(got)} places: {got[:2]}')


@case('two objects on one mesh keep the thinnest line either needs; unlike ones are refused; a lost group is said')
def _():
    def shared():
        o = neighbours(); free = bpy.data.objects.new('free', o.data); bpy.context.scene.collection.objects.link(free); free.location = (0, 1, 0)
        bpy.context.view_layer.update(); return o, free
    tight, free = shared(); t.ink(tight, .004, clamp=.4); low = shares(tight).min()
    said = io.StringIO()
    with contextlib.redirect_stdout(said): t.ink(free, .004, clamp=.4)
    expect(abs(shares(tight).min() - low) < 1e-6 and 'shares its mesh' in said.getvalue(), f'the second call left {shares(tight).min():.2f} of {low:.2f}: {said.getvalue()}')
    t.ink(free, .004); expect('ink gap' in tight.vertex_groups and tight.modifiers['ink'].vertex_group == 'ink gap', 'the line of one took the weights of the other away')
    tight, free = shared(); free.scale = (2, 2, 2); refused(lambda: t.ink(free, .004, clamp=.4), 'same mesh', 'its own')
    o = neighbours(); t.ink(o, .004, clamp=.4); o.vertex_groups.remove(o.vertex_groups['ink gap'])
    expect(any('no longer has' in str(n) for n in cc.check(quiet=True)), 'a modifier that names a group that is gone is not said')


@case('the clamp says which joined pieces it left, refuses edit mode, takes a list, and leaves nothing behind')
def _():
    def bars():
        bpy.ops.wm.read_factory_settings(use_empty=True); m = t.toon('one', BASE)
        a = b.box('a', (.5, .02, .02), material=m); o = b.box('b', (.5, .02, .02), at=(0, .022, 0), material=m)
        for x in (a, o):
            bm = bmesh.new(); bm.from_mesh(x.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=20, use_grid_fill=True); bm.to_mesh(x.data); bm.free()
        for v in o.data.vertices:
            if v.co.x < -.24 and v.co.y < 0: v.co.y -= .006
        o.data.update(); bpy.context.view_layer.update(); return a, o
    a, o = bars(); said = io.StringIO()
    with contextlib.redirect_stdout(said): got = t.ink([a, o], .004, clamp=.4)
    expect(len(got) == 2 and said.getvalue().count('joined pieces of one material') == 1, f'{said.getvalue()!r}')
    together = [shares(x) for x in (a, o)]; a, o = bars()
    with contextlib.redirect_stdout(io.StringIO()): t.ink(a, .004, clamp=.4); t.ink(o, .004, clamp=.4)
    expect(all(np.abs(x - shares(y)).max() < 1e-6 for x, y in zip(together, (a, o))), 'a list and one by one differ')
    o = neighbours(); t.ink(o, .004, clamp=.4); expect('.ink pose near' in bpy.data.texts and not o.keys(), f'{list(o.keys())}, {list(bpy.data.texts.keys())}')
    t.ink(o, .004); expect('.ink pose near' not in bpy.data.texts, 'the record of the shape stayed after the clamp was taken off')
    bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT')
    refused(lambda: t.ink(o, .004, clamp=.4), 'edit mode'); refused(lambda: t.ink_mesh(o, .004, clamp=.4), 'edit mode')
    bpy.ops.object.mode_set(mode='OBJECT')


@case('a shape measured is told apart at any scale, and by its number of points')
def _():
    def far(x):
        return any('another shape' in str(n) for n in cc.check([x], quiet=True))
    o = neighbours(); o.data.transform(Matrix.Scale(100, 4)); o.scale = (.01,) * 3; bpy.context.view_layer.update()
    t.ink(o, .4, clamp=.4); expect(not far(o), 'just measured')
    for v in o.data.vertices:
        if v.co.x < 0: v.co.x -= 1.5                          # 15 mm in the world
    o.data.update(); bpy.context.view_layer.update(); expect(far(o), 'in centimetres, a side pushed out 15 mm is not noticed')
    o = neighbours(); t.ink(o, .004, clamp=.4); o.modifiers.new('sub', 'SUBSURF'); o.modifiers.move(len(o.modifiers) - 1, 0); bpy.context.view_layer.update()
    expect(far(o), 'another number of points is another shape')


@case('cel_check.gaps asks only about what it is asked, by the lines as they are drawn, and counts places by the width asked')
def _():
    objs = pair(.006)
    for o in objs: t.ink(o, .004)
    g = objs[1].vertex_groups.new(name='thin'); g.add(range(len(objs[1].data.vertices)), .1, 'REPLACE'); t.ink(objs[1], .004, group='thin'); bpy.context.view_layer.update()
    got = cc.gaps([objs[0]], quiet=True)['places']; expect(not got, f'4 mm and 0.4 mm of line leave 6 mm open: {got[:2]}')
    objs = pair(.002)
    for o in objs: t.ink(o, .004)
    bpy.context.view_layer.update(); got = cc.gaps([objs[0]], quiet=True)['places']; expect(got and {p['object'] for p in got} == {'one'}, f'{got[:3]}')
    bpy.ops.wm.read_factory_settings(use_empty=True); m = t.toon('a', BASE)
    o = grid('long', 0, -.2, .2, away=True, n=80, material=m); grid('across', .002, -.2, .2, n=80, material=t.toon('b', BASE))
    count = []
    for share in (1.0, .6):
        g = o.vertex_groups.get('g') or o.vertex_groups.new(name='g'); g.add(range(len(o.data.vertices)), share, 'REPLACE'); t.ink(o, .01, group='g'); bpy.context.view_layer.update()
        count.append(len(cc.gaps([o], quiet=True)['places']))
    expect(count[0] == count[1] and count[0] > 3, f'places at the full line and at a thinner one: {count}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = b.box('wide', (.05, .05, .05), material=t.toon('a', BASE)); o.data.transform(Matrix.Scale(.125, 4, (1, 0, 0))); o.scale = (8, 1, 1)
    b.box('other', (.05, .05, .05), at=(.052, 0, 0), material=t.toon('a', BASE)); bpy.context.view_layer.update(); t.ink(o, .001); bpy.context.view_layer.update()
    got = cc.gaps(quiet=True)['places']; expect(got, 'a line 8 mm wide along X from an uneven scale, 2 mm from its neighbour')


@case('what the eye hides is named, a floor changes nothing, and nothing is seen up an opening from below')
def _():
    objs = pair(.002); t.ink(objs[0], .004); bpy.context.view_layer.update(); objs[1].hide_set(True)
    got = cc.gaps(quiet=True); expect('two' in got['not_measured'] and any('hidden in the view' in str(n) for n in got['notes']), f'{got["not_measured"]}')
    def hem(floor):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        o = grid('leg', 0, -.02, .02, away=True); grid('cloth', .002, -.02, .02)
        cloth = t.toon('wall', BASE)                          # walls round the two and a lid, open downward
        for name, size, at in (('left', (.004, .08, .1), (-.03, 0, .01)), ('right', (.004, .08, .1), (.03, 0, .01)), ('front', (.06, .004, .1), (0, -.04, .01)),
                               ('back', (.06, .004, .1), (0, .04, .01)), ('lid', (.07, .09, .004), (0, 0, .062))):
            b.box(name, size, at=at, material=cloth)
        if floor: b.box('floor', (3, 3, .01), at=(0, 0, -.06), material=t.toon('floor', BASE))
        t.ink(o, .004); bpy.context.view_layer.update()
        return len(cc.gaps([o], quiet=True)['places'])
    a, b_ = hem(False), hem(True); expect(a == b_ == 0, f'places up the inside of an opening: {a} without a floor, {b_} with one')
    def holed(angle):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0); up = Vector((0, 0, 1)); side = up.orthogonal().normalized()
        to = side * math.cos(math.radians(35)) + up * math.sin(math.radians(35))       # one of the rays that _open casts
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().angle(to) < math.radians(angle)], context='FACES')
        tree = BVHTree.FromBMesh(bm); bm.free(); return cc._open(tree, Vector(), up, 10.0)
    expect(not holed(8) and holed(45), f'a hole that one ray gets through does not make a point seen: {holed(8)}, {holed(45)}')


@case('the look file gives an aim from an empty as none, and refuses a rim gate moved by hand beside a map', slow=True)
def _():
    import look
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1))
    m = t.toon('a', BASE, rim_from=t.light((1, 0, 0), name='aim').name); e, _ = look.read_toon(m)
    expect(e['aimed_rim']['towards'] is None, f'{e["aimed_rim"]}')
    m = t.toon('b', BASE, rim=.5, normal_map=tilted())
    gate = next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeMapRange' and abs(n.inputs[1].default_value + .1) < 1e-5)
    nodes = m.node_tree.nodes                                # the gate takes the tones' bent n.L, where the kit asks the plain normal
    bent = next(n for n in nodes if getattr(n, 'operation', '') == 'DOT_PRODUCT' and n.inputs[0].links and n.inputs[0].links[0].from_node.bl_idname != 'ShaderNodeNewGeometry')
    m.node_tree.links.new(bent.outputs['Value'], gate.inputs[0])
    try: got = look.read_toon(m)[0]
    except look._Unread: return
    expect('rim' not in got, f'a rim gated by something else is written as the kit\'s rim: {got.get("rim")}')


# ------------------------------------------------------------------ what leaves
@case('what leaves: leaving and the look file say what a normal map and an aimed rim lose, and no file takes the mask', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    for painted in (False, True):
        for cast in (False, True):
            bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1), cast=cast)
            maps = {'normal_map': onfile(tilted('NORMALS', save='NORMALS.png')), 'normal_mask': onfile(left_white('MASK', save='MASK.png')), 'rim_from': (1, 0, 0), 'cast': cast}
            if painted: maps['picture'] = onfile(picture('PAINT', np.zeros((8, 8, 3)) + .5, data=False, save='PAINT.png'))
            m = t.toon('skin', BASE, **maps); o = ball(material=m); tag = f'{"painted" if painted else "plain"}{"_cast" if cast else ""}'
            note = lv.note(m)
            expect('normal map' in note and 'rim_from' in note and 'mask' in note, f'{tag}: {note}')
            path = out(tag + '.glb'); bpy.ops.export_scene.gltf(filepath=path)
            with open(path, 'rb') as fh: d = fh.read()
            doc = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]]); names = [i.get('name') for i in doc.get('images', [])]
            path_ = out(tag + '.fbx'); bpy.ops.export_scene.fbx(filepath=path_, path_mode='COPY', embed_textures=True)
            with open(path_, 'rb') as fh: raw = fh.read()
            expect(b'MASK' not in raw and b'NORMALS' not in raw and b'PAINT' not in raw, f'{tag}: fbx holds mask {b"MASK" in raw}, normals {b"NORMALS" in raw}, paint {b"PAINT" in raw}')
            expect(names == ['PAINT' if painted else 'NORMALS'], f'{tag}: the .glb holds {names}')
            expect('normalTexture' not in doc['materials'][0], f'{tag}: the .glb claims a normal map it was not said to hold')
            path = out(tag + '.usda'); bpy.ops.wm.usd_export(filepath=path)
            with open(path) as fh: text = fh.read()
            expect('MASK' not in text and 'PAINT' not in text and ('NORMALS' in text) == cast, f'{tag}: usd holds mask {"MASK" in text}, paint {"PAINT" in text}, normals {"NORMALS" in text}')
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1))
    o = ball(material=t.toon('bumpy', BASE, normal_map=tilted())); q = ball('aimed', t.toon('rimmed', BASE, rim_from=(1, 0, 0)), at=(2, 0, 0))
    said = lv.note(o.data.materials[0])
    expect(lv.drawn(o.data.materials[0]) == 'toon' and 'normal map' in str(said), f'a material with a normal map and nothing else: {lv.drawn(o.data.materials[0])}, {said}')
    t.look([o, q], out('detail.look.json'))
    with open(out('detail.look.json')) as fh: doc = json.load(fh)
    mats = {m['name']: m for m in doc['materials']}; a, c = mats['bumpy'], mats['rimmed']
    expect(a['kind'] == c['kind'] == 'toon' and a['base'] == c['base'] == BASE, f'the colours must not be lost: {a}, {c}')
    expect(a['not_carried'] == ['normal_map'] and a['normal_map']['picture'] == 'tilt', f'{a}')
    expect(c['not_carried'] == ['aimed_rim'] and c['aimed_rim']['towards'] == [1.0, 0.0, 0.0], f'{c}')
    expect(doc['version'] == '1.1' and {'normal_map', 'aimed_rim'} <= set(doc['not_carried']), f'{doc["version"]}, {doc["not_carried"]}')
    import look
    wrong = [str(n) for n in look.validate(doc) if n.severity == 'must fix']; expect(not wrong, f'{wrong}')
    bpy.ops.wm.read_factory_settings(use_empty=True); t.light((-1, -1, 1), cast=True)
    o = ball(material=t.toon('all', BASE, normal_map=tilted(), normal_mask=left_white(), rim=.5, rim_from=(0, 0, 1), cast=True, deep=True))
    t.ink(o, .01, clamp=.4); t.look([o], out('all.look.json'))
    with open(out('all.look.json')) as fh: doc = json.load(fh)
    m = next(x for x in doc['materials'] if x['name'] == 'all')
    expect(m['kind'] == 'toon' and m['rim'] and m['cast'] and m['deep'] and m['aimed_rim']['towards'] == [0.0, 1.0, 0.0] and m['normal_map']['mask'] == 'mask', f'{m}')
    objs = neighbours(); t.ink(objs, .004, clamp=.4); t.look([objs], out('clamped.look.json'))
    with open(out('clamped.look.json')) as fh: doc = json.load(fh)
    line = doc['outlines'][0]
    expect(abs(line['width_m'] - .004) < 1e-5 and 'tapered_lines' in line['not_carried'] and doc['version'] == '1.0', f'a clamped line: {line}, version {doc["version"]}')


if __name__ == '__main__': main()
