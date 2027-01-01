"""When do edited face normals do harm under a sun that moves? Run with Blender 5.0 or later:

    python face_normals.py out_folder            # or: blender -b -P face_normals.py -- out_folder
                                                 # Eevee (a software driver is enough) and Pillow

Prints one line for each case, with the numbers figure_check.face_shade uses, and writes face_normals_eight_suns.png and
mouth_fan_eight_suns.png. See face_normals.md."""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for s in ('blender-modeling', 'blender-cel-shading', 'blender-art-director', 'blender-character-modeling'): sys.path.append(os.path.join(HERE, '..', '..', 'skills', s, 'scripts'))
import build as b
import figure as f
import figure_check as fc
import toon as t

OUT = os.path.abspath(([a for a in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else sys.argv[1:] or ['out'])[0])


def fresh(): bpy.ops.wm.read_factory_settings(use_empty=True)
def kit(**more): return f.Head(size=.24, **more).mesh


def monkey():                                              # Blender's own hand-made head
    bpy.ops.mesh.primitive_monkey_add(size=.24); o = bpy.context.object
    o.modifiers.new('s', 'SUBSURF').levels = 2; bpy.ops.object.modifier_apply(modifier='s')
    return own(o)


def own(o):
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o


def _own_normals(me):
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); n = [v.normal.copy() for v in bm.verts]; bm.free(); return n


def _write(o, fn):
    own(o); me = o.data; n = _own_normals(me); c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    me.normals_split_custom_set_from_vertices([fn(v.co - c, n[v.index]).normalized() for v in me.vertices]); return o


def two_planes(d, n): return Vector((math.copysign(.5, d.x), -.866, 0)) if n.y < -.25 else n


def one_way(d, n):                                         # the front all one way, the sides another: drawn for one light
    if n.y < -.25: return Vector((0, -1, 0))
    return Vector((math.copysign(1, n.x), 0, 0)) if n.y < .5 and abs(n.x) > .5 else n


EDITS = {'own normals': own, 'round 0.45': lambda o: t.round_normals(o, amount=.45), 'round 0.6': lambda o: t.round_normals(o, amount=.6),
         'round 1 (what hero does)': lambda o: t.round_normals(o), 'two planes': lambda o: _write(o, two_planes), 'front one way': lambda o: _write(o, one_way)}


def sun(az, el=25):                                        # 0 from the front of the face (-Y), 90 from +X
    a, e = math.radians(az), math.radians(el); return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def say(name, o):
    got = fc._measure(o)
    if got is None: print(f'{name:58s} no edited normals', flush=True); return
    now, was, aside = got; print(f'{name:58s} jump {now:.3f}  without the edit {was:.3f}  more {now - was:+.3f}  aside {aside:.3f}', flush=True)


def through_gltf(o):
    p = os.path.join(OUT, 'head.glb'); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=p, use_selection=True); fresh(); bpy.ops.import_scene.gltf(filepath=p); os.remove(p)
    return next(x for x in bpy.context.scene.objects if x.type == 'MESH')


def cases():
    heads = {'kit': kit, 'kit square jaw, full cheeks': lambda: kit(jaw=1, cheeks=1), 'kit sharp chin, big cranium': lambda: kit(jaw=0, cheeks=0, cranium=1.2), 'monkey': monkey}
    for name, make in heads.items():
        for label, edit in EDITS.items():
            fresh(); o = make(); edit(o); say(f'{name}: {label}', o)
        for sq in ((1, 1, 1.4), (1, .8, 1), (1.4, 1, 1)):
            fresh(); o = make(); t.round_normals(o, squash=sq); say(f'{name}: round, squash {sq}', o)
    for name, make in (('kit', kit), ('monkey', monkey)):
        for label in ('own normals', 'round 1 (what hero does)', 'front one way'):
            fresh(); o = make(); EDITS[label](o); say(f'{name}: {label}, through glTF', through_gltf(o))
        for ratio in (.02, .1):
            for label in ('smooth', 'sharp at 30', 'flat'):
                fresh(); o = make(); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
                if label == 'sharp at 30': o.data.set_sharp_from_angle(angle=math.radians(30))
                if label == 'flat': o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons))
                say(f'{name}: decimated to {ratio}, {label}, through glTF', through_gltf(o))
    for share in (.9, .6, .35, .2):                        # a hand edit of part of the front on a head that is otherwise round
        fresh(); o = t.round_normals(kit()); g = _own_normals(o.data); per = [None] * len(o.data.vertices)
        for l, c in zip(o.data.loops, [c.vector.copy() for c in o.data.corner_normals]): per[l.vertex_index] = c
        for i in sorted(range(len(g)), key=lambda i: g[i].y)[:int(share * sum(n.y < -.25 for n in g))]: per[i] = Vector((0, -1, 0))
        o.data.normals_split_custom_set_from_vertices(per); say(f'round, then {share:.0%} of the front straight ahead', o)


def quiet():
    """Heads the check must not speak of: low-poly and flat shaded, box shaped, with glasses or a mask lying flat on them, with a modifier that sets normals."""
    def smooth(o): return own(o)
    def flat(o): o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons)); return o

    def box(bevel):
        o = b.box('head', (.24, .22, .24), round=bevel, segments=3); bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
        return o

    def weighted(o):
        m = o.modifiers.new('w', 'WEIGHTED_NORMAL'); m.weight = 100; return o

    def worn(o, wide, high):
        p = b.box('plate', (wide, .006, high)); p.location = (0, -.125, .12); bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); p.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); return o

    def low(n):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n, radius=.12); return bpy.context.object
    for n in (2, 3):
        fresh(); say(f'low-poly ball {n}, flat, through glTF', through_gltf(flat(low(n))))
        fresh(); say(f'low-poly ball {n}, weighted normals', weighted(smooth(low(n))))
    for bevel in (.005, .02, .06):
        fresh(); say(f'box head, bevel {bevel}, weighted normals', weighted(smooth(box(bevel))))
        fresh(); say(f'box head, bevel {bevel}, weighted normals, through glTF', through_gltf(weighted(smooth(box(bevel)))))
        fresh(); say(f'box head, bevel {bevel}, flat, through glTF', through_gltf(flat(box(bevel))))
        fresh(); say(f'box head, bevel {bevel}, round_normals', t.round_normals(box(bevel)))
    for what, wide, high in (('glasses', .16, .05), ('a mask', .18, .14)):
        fresh(); say(f'kit with {what}, then round_normals', t.round_normals(worn(smooth(kit()), wide, high)))
        fresh(); say(f'round kit, {what} put on after', worn(t.round_normals(kit()), wide, high))
        fresh(); say(f'kit with {what}, weighted normals', weighted(worn(smooth(kit()), wide, high)))


def fan(o):
    """A mouth made by hand as a fan: the faces round the mouth become one, and it is poked."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); s = .24
    gone = [q for q in bm.faces if .10 * s < q.calc_center_median().z < .36 * s and abs(q.calc_center_median().x) < .16 * s and q.calc_center_median().y < 0]
    one = bmesh.ops.dissolve_faces(bm, faces=gone)['region']; bmesh.ops.poke(bm, faces=one); bm.to_mesh(o.data); bm.free(); o.data.update(); return o


def counts():
    """The two counts the limits rest on: the most triangles at one point in the mouth area of a sound head, and box heads of many shapes."""
    def tri(o):
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o

    def apply(o, kind, **k):
        m = o.modifiers.new('m', kind); [setattr(m, n, v) for n, v in k.items()]; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=m.name); return o
    most, fewest = 0, fc.FAN
    fc.FAN = 3                                             # count every point
    for name, make in (('kit', kit), ('kit jaw', lambda: kit(jaw=1, cheeks=1)), ('monkey', monkey)):
        for how, edit in (('triangulated', tri), ('decimated to 10 %', lambda o: apply(o, 'DECIMATE', ratio=.1)), ('decimated to 2 %', lambda o: apply(o, 'DECIMATE', ratio=.02)),
                          ('remeshed', lambda o: tri(apply(o, 'REMESH', mode='VOXEL', voxel_size=.008))), ('remeshed fine', lambda o: tri(apply(o, 'REMESH', mode='VOXEL', voxel_size=.004)))):
            fresh(); o = make(); edit(o); n = fc._mouth_fan(o)[0]; most = max(most, n); print(f'triangles at one point, {name} {how}: {n}')
    fc.FAN = fewest; print(f'most triangles at one point in the mouth area of a sound head: {most}')
    worst, many = -1, 0
    for size in ((.24, .22, .24), (.24, .24, .24), (.3, .2, .22), (.2, .24, .28)):
        for bevel in (.01, .03, .045, .06, .075, .09):
            for seg in (2, 3, 4, 6, 10):
                fresh(); o = b.box('head', size, round=bevel, segments=seg); bpy.context.view_layer.objects.active = o
                for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
                o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); o.modifiers.new('w', 'WEIGHTED_NORMAL').weight = 100
                got = fc._measure(o); many += 1
                if got: worst = max(worst, got[0] - got[1])
    print(f'{many} box heads with weighted normals, the most over without the edit: {worst:+.3f}')


def picture(name, rows, close=None):
    """One row for each (title lines, maker), eight suns across. close: (height, width) of a view of the mouth instead of the whole head."""
    from PIL import Image, ImageDraw, ImageFont
    C, LAB = 150, 220
    page = Image.new('RGB', (LAB + 8 * C, 22 + len(rows) * C), 'white'); d = ImageDraw.Draw(page); font = ImageFont.load_default(13)
    for k in range(8): d.text((LAB + k * C + 52, 4), f'sun {k * 45}', fill='black', font=font)
    for i, (title, make) in enumerate(rows):
        fresh(); o = make(); got = fc._measure(o)
        words = [*title, 'no edited normals' if got is None else f'jump {got[0]:.0%}, without edit {got[1]:.0%}', '' if got is None else f'turned aside: {got[2]:.0%}']
        sc = bpy.context.scene; t.setup((C, C)); sc.eevee.taa_render_samples = 8; t.light(sun(0))
        o.data.materials.clear(); o.data.materials.append(t.toon('skin', '#f2c7b0', '#b9788a'))
        sc.world = bpy.data.worlds.new('w'); bg = sc.world.node_tree.nodes['Background'] if sc.world.node_tree else None
        if bg: bg.inputs[0].default_value = (.11, .13, .17, 1)
        bpy.context.view_layer.update(); mid = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
        cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = close[1] if close else max(o.dimensions.x, o.dimensions.z) * 1.08
        co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co)
        co.location, co.rotation_euler, sc.camera = (mid.x, -3, close[0] if close else mid.z), (math.pi / 2, 0, 0), co
        for n, text in enumerate(words): d.text((6, 22 + i * C + 36 + 18 * n), text, fill='black', font=font)
        for k in range(8):
            t.light(sun(k * 45)); bpy.context.view_layer.update()
            sc.render.filepath = os.path.join(OUT, f'r_{i}_{k}.png'); bpy.ops.render.render(write_still=True)
            page.paste(Image.open(sc.render.filepath).convert('RGB'), (LAB + k * C, 22 + i * C)); os.remove(sc.render.filepath)
    page.quantize(48).save(os.path.join(OUT, name), optimize=True)


def sheets():
    def made(make, label): return lambda: EDITS[label](make())
    picture('face_normals_eight_suns.png', [((head, label), made(make, label)) for head, make, labels in (
        ('kit head', kit, ('own normals', 'round 1 (what hero does)', 'two planes', 'front one way')),
        ('monkey (hand made)', monkey, ('own normals', 'round 1 (what hero does)', 'front one way'))) for label in labels])
    picture('mouth_fan_eight_suns.png', [(('kit mouth', 'rings of quads, own'), made(kit, 'own normals')), (('fan at the mouth', 'own normals'), lambda: own(fan(kit()))),
                                         (('fan at the mouth', 'round_normals'), lambda: t.round_normals(fan(kit())))], close=(.23 * .24, .45 * .24))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); cases(); quiet(); counts(); sheets()
