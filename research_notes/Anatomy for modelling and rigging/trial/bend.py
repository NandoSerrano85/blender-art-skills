import sys, math
for s in ('blender-character-animation', 'blender-character-modeling', 'blender-modeling', 'blender-lighting-render'): sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..', 'skills', s, 'scripts'))
import bpy, bmesh, numpy as np
from mathutils import Quaternion, Vector
import figure as f, motion as m, rig_check as rc
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

def detail(rig, mesh, name):
    """Per bend: pinch, stretch, and where the worst faces are."""
    dg = bpy.context.evaluated_depsgraph_get()
    def areas():
        dg.update(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); A = np.array([p.area for p in me.polygons]); C = np.array([p.center[:] for p in me.polygons]); ev.to_mesh_clear(); return A, C
    A0, C0 = areas(); floor = 0.25 * np.median(A0)
    for n, turn in rc.bends(rig, [name]):
        pb = rig.pose.bones[n]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = turn; bpy.context.view_layer.update()
        A, C = areas(); r = np.where(A0 > floor, A / A0, 1); i = r.argmin(); bad = (r < .2).sum()
        print(f'  {n}: pinch {r.min():.3f} at rest {np.round(C0[i], 3)}, faces under 0.2: {bad}, under 0.5: {(r < .5).sum()}')
        pb.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()

if __name__ == '__main__':
    body = f.body(1.6, 6); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig)
    print({k: tuple(round(x, 3) for x in v[0]) for k, v in body.bones.items() if k.split('.')[0] in ('upper arm', 'thigh', 'chest', 'spine', 'hips', 'shoulder', 'forearm')})
    for part in ('upper arm.L', 'thigh.L'):
        detail(rig, body.mesh, part)
        r = rc.stress(rig, body.mesh, bones=[part], quiet=True); print(part, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k != 'notes'})
