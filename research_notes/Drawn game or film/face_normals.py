"""When do edited face normals do harm under a sun that moves? Run with Blender 5.0 or later:

    python face_normals.py out_folder            # or: blender -b -P face_normals.py -- out_folder
                                                 # Eevee (a software driver is enough) and Pillow

Prints one line for each case and writes face_normals_eight_suns.png. See face_normals.md."""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for s in ('blender-character-modeling', 'blender-cel-shading'): sys.path.append(os.path.join(HERE, '..', '..', 'skills', s, 'scripts'))
import figure as f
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


def measure(o):
    """(largest share of the surface that changes tone in 5 degrees of sun: own normals, as edited), share turned over 75 degrees."""
    me = o.data; cn = np.array([c.vector for c in me.corner_normals]); plain = me.copy()
    if plain.has_custom_normals: plain.attributes.remove(plain.attributes['custom_normal'])
    plain.update(); mine = np.array([c.vector for c in plain.corner_normals]); bpy.data.meshes.remove(plain)
    w = np.zeros(len(me.loops))
    for p in me.polygons: w[p.loop_start:p.loop_start + p.loop_total] = p.area / p.loop_total
    w /= w.sum(); L = np.array([sun(a) for a in range(0, 360, 5)])

    def step(n):
        lit = (w[:, None] * ((n @ L.T) > .02)).sum(0); return float(np.abs(lit - np.roll(lit, 1)).max())
    return step(mine), step(cn), float(w[(cn * mine).sum(1) < math.cos(math.radians(75))].sum())


def say(name, o):
    a, b, far = measure(o); print(f'{name:52s} own {a:.3f}  edited {b:.3f}  more {b - a:+.3f}  over 75 degrees {far:.3f}', flush=True)
    return b - a, far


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


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    rows = [('kit head', kit, k) for k in ('own normals', 'round 1 (what hero does)', 'two planes', 'front one way')]
    rows += [('monkey (hand made)', monkey, k) for k in ('own normals', 'round 1 (what hero does)', 'front one way')]
    C, LAB = 150, 190
    page = Image.new('RGB', (LAB + 8 * C, 22 + len(rows) * C), 'white'); d = ImageDraw.Draw(page); font = ImageFont.load_default(13)
    for k in range(8): d.text((LAB + k * C + 52, 4), f'sun {k * 45}', fill='black', font=font)
    for i, (head, make, label) in enumerate(rows):
        fresh(); o = make(); EDITS[label](o); own_step, step, far = measure(o)
        sc = bpy.context.scene; t.setup((C, C)); sc.eevee.taa_render_samples = 8; t.light(sun(0))
        o.data.materials.clear(); o.data.materials.append(t.toon('skin', '#f2c7b0', '#b9788a'))
        sc.world = bpy.data.worlds.new('w'); bg = sc.world.node_tree.nodes['Background'] if sc.world.node_tree else None
        if bg: bg.inputs[0].default_value = (.11, .13, .17, 1)
        cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = max(o.dimensions.x, o.dimensions.z) * 1.08
        co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); bpy.context.view_layer.update()
        mid = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
        co.location, co.rotation_euler, sc.camera = (mid.x, -3, mid.z), (math.pi / 2, 0, 0), co
        for n, text in ((40, head), (58, label), (80, f'jump {step:.0%} in 5 degrees'), (96, f'turned over 75: {far:.0%}')): d.text((6, 22 + i * C + n), text, fill='black', font=font)
        for k in range(8):
            t.light(sun(k * 45)); bpy.context.view_layer.update()
            sc.render.filepath = os.path.join(OUT, f'r_{i}_{k}.png'); bpy.ops.render.render(write_still=True)
            page.paste(Image.open(sc.render.filepath).convert('RGB'), (LAB + k * C, 22 + i * C)); os.remove(sc.render.filepath)
    page.quantize(48).save(os.path.join(OUT, 'face_normals_eight_suns.png'), optimize=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); cases(); sheet()
