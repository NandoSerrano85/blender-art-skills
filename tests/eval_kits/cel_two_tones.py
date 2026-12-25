"""Kit for evals/blender-cel-shading/cel-two-tones: a render that reads as drawn, in the colours that were asked for."""
import os
import bpy
from harness import pixels, use
from eval_kits import kit

SKILLS = ('blender-cel-shading', 'blender-lighting-render'); NEEDS = ('eevee',)
LIT = '#f2c8a0'


def _ball():
    kit.new(); bpy.ops.mesh.primitive_uv_sphere_add(radius=.5, segments=48, ring_count=24, location=(0, 0, .5)); o = bpy.context.object; o.name = 'Ball'
    for p in o.data.polygons: p.use_smooth = True
    return o


def solution(folder):
    use(*SKILLS); import toon as t, studio as s
    o = _ball(); t.setup((400, 400)); o.data.materials.append(t.toon('skin', LIT)); t.light((-1, -.6, .5))
    cam = s.camera([o], size=(400, 400), margin=1.4); t.ink(o, t.px(3, o, cam)); sc = bpy.context.scene; sc.world.color = (1, 1, 1)
    sc.render.filepath = os.path.join(folder, 'cel.png'); bpy.ops.render.render(write_still=True); kit.save(folder, 'cel.blend')


def naive(folder):
    o = _ball(); sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE_NEXT' if (4, 2) <= bpy.app.version[:2] < (5, 0) else 'BLENDER_EEVEE'
    m = bpy.data.materials.new('skin'); m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.89, .58, .35, 1); o.data.materials.append(m)
    bpy.ops.object.light_add(type='SUN', rotation=(.9, 0, -1)); bpy.context.object.data.energy = 3
    bpy.ops.object.camera_add(location=(0, -3, .5), rotation=(1.5708, 0, 0)); sc.camera = bpy.context.object
    sc.render.resolution_x = sc.render.resolution_y = 400; sc.render.filepath = os.path.join(folder, 'cel.png'); bpy.ops.render.render(write_still=True); kit.save(folder, 'cel.blend')


def check(folder):
    use(*SKILLS); import cel_check
    faults = kit.file_faults(folder, 'cel.png'); bad = kit.opened(folder, 'cel.blend')
    if bad: return faults + [bad]
    objs, missing = kit.named('Ball')
    if missing: return faults + missing
    faults += [str(n) for n in cel_check.check(objs, quiet=True)]
    if kit.file_faults(folder, 'cel.png'): return faults
    r = cel_check.tones(os.path.join(folder, 'cel.png'), quiet=True); faults += [str(n) for n in r['notes']]
    want = tuple(int(LIT[i:i + 2], 16) for i in (1, 3, 5)); got = [tuple(int(h.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) for h, share in r['tones'] if share > .03]
    if not any(max(abs(a - b) for a, b in zip(want, g)) <= 3 for g in got): faults.append(f'the lit skin colour {LIT} is nowhere in the picture as a flat tone (the tones are {", ".join(h for h, _ in r["tones"][:5])})')
    px = pixels(os.path.join(folder, 'cel.png'))[..., :3]; dark = float((px.max(-1) < .35).mean())
    if dark < .004: faults.append('there is no ink line in the picture')
    return faults
