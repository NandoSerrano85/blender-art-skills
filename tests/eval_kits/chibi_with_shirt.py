"""Kit for evals/blender-character-modeling/chibi-with-shirt: a small figure in one skin, standing, dressed, ready for a rig."""
import bpy, bmesh
from mathutils import Vector
from harness import use
from eval_kits import kit

SKILLS = ('blender-character-modeling',); NEEDS = (); SLOW = True


def solution(folder):
    use(*SKILLS); import figure as f
    kit.new(); skin = bpy.data.materials.new('skin'); cloth = bpy.data.materials.new('cloth'); cloth.diffuse_color = (.3, .5, .8, 1)
    B = f.body(1.0, 3, material=skin, name='Body'); hd = 1.0 / 3; f.Head(hd, (0, 0, 1.0 - hd), material=skin, name='Head')
    z0, z1 = B.joints['hips'].z, B.joints['neck'].z
    f.garment(B.mesh, lambda q: z0 < q.z < z1 and abs(q.x) < B.joints['shoulder.L'].x, .02, name='Shirt', material=cloth)
    kit.save(folder, 'chibi.blend')


def naive(folder):
    kit.new(); parts = []
    def add(op, **k): op(**k); parts.append(bpy.context.object)
    add(bpy.ops.mesh.primitive_cylinder_add, radius=.12, depth=.3, location=(0, 0, .55))
    for s in (1, -1):
        add(bpy.ops.mesh.primitive_cylinder_add, radius=.04, depth=.4, location=(s * .07, 0, .2)); add(bpy.ops.mesh.primitive_cylinder_add, radius=.03, depth=.3, location=(s * .19, 0, .55))
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); parts[0].name = 'Body'
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.15, location=(0, 0, .85)); bpy.context.object.name = 'Head'
    bpy.ops.mesh.primitive_cylinder_add(radius=.115, depth=.28, location=(0, 0, .55)); bpy.context.object.name = 'Shirt'
    kit.save(folder, 'chibi.blend')


def check(folder):
    use(*SKILLS); import figure_check as fc
    bad = kit.opened(folder, 'chibi.blend')
    if bad: return [bad]
    objs, faults = kit.named('Body', 'Head', 'Shirt')
    if faults: return faults
    body, head, shirt = objs
    faults += [str(n) for n in fc.stance(objs, quiet=True)]
    z = [(o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box]; tall = max(z) - min(z)
    hz = [(head.matrix_world @ Vector(c)).z for c in head.bound_box]; heads = tall / max(max(hz) - min(hz), 1e-6)
    if not .9 <= tall <= 1.1: faults.append(f'the figure is {tall:.2f} m tall; about 1 m was asked for')
    if not 2.3 <= heads <= 3.7: faults.append(f'the figure is {heads:.1f} heads tall; a chibi of about 3 heads was asked for')
    faults += [str(n) for n in fc.through(shirt, body, quiet=True)['notes']]
    s = fc.sides(body, quiet=True)
    if s['share'] < .9: faults.append(f'only {s["share"]:.0%} of the body is the same on both sides')
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); bm.from_object(body, dg); seen = set(); pieces = 0
    for v in bm.verts:
        if v.index in seen: continue
        pieces += 1; stack = [v]; seen.add(v.index)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w.index not in seen: seen.add(w.index); stack.append(w)
    holes = sum(1 for e in bm.edges if len(e.link_faces) != 2); bm.free()
    if pieces > 1: faults.append(f'the body is {pieces} separate pieces pushed together, not one skin: the joints will open when it bends')
    if holes: faults.append(f'the body is not a closed skin ({holes} open or shared edges)')
    return faults
