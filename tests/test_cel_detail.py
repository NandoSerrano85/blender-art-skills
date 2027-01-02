"""blender-cel-shading, the detail in a toon shadow: a baked normal map and its mask move the shadow edge and nothing else, a rim can be
aimed, Solidify's clamp thins an outline, cel_check says where a line is wider than the gap it sits in, and what leaves Blender is said
truthfully. Without the new arguments nothing changes. The pictures need Eevee, which needs a graphics context (see run.py).
"""
SECONDS = 120
import hashlib, json, math, os, struct
from harness import case, expect, main, use, out, pixels, Skip
use('blender-modeling', 'blender-cel-shading', 'blender-lighting-render', 'blender-character-modeling')
import bpy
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
    t.toon('folded', BASE, normal_map=folds); t.toon('loaded', BASE, normal_map=tilted('onfile', save='onfile.png').filepath_raw)
    o = ball('dots', uv=True)
    for bad in (-1, 1.5, 'x'): refused(lambda: t.ink(o, .01, clamp=bad), 'clamp')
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
    left = cc._room(neck, .006, .4); far = [x for x, v in zip(left, neck.data.vertices) if v.co.x > .039 and abs(v.co.z) < .006]
    expect(far and min(far) < .4, f'3.3 mm off a 6 mm line the neck keeps {min(far):.0%} of it')


def lined(objs, width=.004):
    for o in objs: t.ink(o, width)
    bpy.context.view_layer.update(); return cc.gaps(quiet=True)


def pair(gap, mats=('a', 'a'), names=('one', 'two')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return [b.box(n, (.05, .05, .05), at=(i * (.05 + gap), 0, 0), material=t.toon(m, BASE)) for i, (n, m) in enumerate(zip(names, mats))]


@case('cel_check.gaps finds a line wider than its gap: between two parts, in a collar, and not where there is room')
def _():
    got = lined(pair(.002))
    expect(got['places'] and abs(got['places'][0]['gap'] - .002) < 3e-4 and abs(got['places'][0]['width'] - .004) < 3e-4, f'a 2 mm gap under a 4 mm line: {got["places"][:2]}')
    expect(len(got['notes']) == 2, f'one note for each of the two objects, not {len(got["notes"])}')
    expect(not lined(pair(.006))['places'], 'a 6 mm gap holds a 4 mm line')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    neck = b.lathe('neck', [(0, -.05), (.04, -.05), (.04, .05), (0, .05)], material=t.toon('skin', BASE), segments=48)
    collar = b.lathe('collar', [(.0415, -.01), (.05, -.01), (.05, .01), (.0415, .01), (.0415, -.01)], material=t.toon('cloth', BASE), segments=48)
    places = lined([neck, collar])['places']
    expect(places and any({p['object'], p['other']} == {'neck', 'collar'} for p in places), f'a collar 1.5 mm off the neck: {places[:3]}')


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
    objs = pair(.002); lid = b.box('lid', (.12, .12, .12), at=(.026, 0, 0), material=t.toon('a', BASE))
    got = [p for p in lined(objs)['places'] if p['object'] != 'lid' and p['other'] != 'lid']
    expect(not got, f'a gap shut inside a closed box shows to nobody: {got[:2]}')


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
    text = json.dumps(doc)
    expect('normal_map=' in text and 'rim_from=' in text, f'the look file does not say what it leaves out: {text[:600]}')


if __name__ == '__main__': main()
