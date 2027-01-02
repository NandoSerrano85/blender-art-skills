"""What the two test files of rig_check's rig faults share: kit figures built once, bones moved about, cures done as worded.
Imported after harness.use()."""
import math, os, tempfile
from harness import expect, flagged, reset
import bpy
from mathutils import Vector, Quaternion
import build as b, figure as f, motion as m, rig_check as rc


KEPT = {}


def built(change=None, **kw):
    """A kit figure and its rig, the bones first changed by change(bones). Unchanged ones are built once and opened from a file after that."""
    key = tuple(sorted(kw.items()))
    if not change and key in KEPT:
        bpy.ops.wm.open_mainfile(filepath=KEPT[key][0]); body = KEPT[key][1]; body.mesh = bpy.data.objects[body.name]; return body, bpy.data.objects['rig']
    reset(); body = f.body(**(kw or dict(heads=6))); bones = dict(body.bones)
    if change: change(bones)
    rig = m.rig('rig', bones); m.bind_auto(body.mesh, rig)
    if not change:
        body.name = body.mesh.name; KEPT[key] = (os.path.join(tempfile.mkdtemp(), 'kit.blend'), body); bpy.ops.wm.save_as_mainfile(filepath=KEPT[key][0], copy=True)
    return body, rig


def only(got, *words): return [x for x in got if all(w in x for w in words)]


def put(rig, upper, lower, bend, way):
    """Move the joint between two bones so that the limb is bent by `bend` degrees, the joint standing off the straight line toward `way`."""
    def change(B):
        a, c = B[upper].head.copy(), B[lower].tail.copy(); d = (c - a).normalized(); w = Vector(way); w = (w - d * w.dot(d)).normalized()
        s = B[upper].length / (B[upper].length + B[lower].length); L = (c - a).length; lo, hi = 0.0, L
        for _ in range(50):
            h = (lo + hi) / 2; got = math.degrees(math.atan2(h, s * L) + math.atan2(h, (1 - s) * L)); lo, hi = (h, hi) if got < bend else (lo, h)
        k = a.lerp(c, s) + w * h; B[upper].tail = k; B[lower].head = k
    edit(rig, change)


def copy_roll(rig, named, against):
    """The cure of a roll line, word for word: select the named bones, then the other last, Armature, Bone Roll, Recalculate Roll, Active Bone."""
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.armature.select_all(action='DESELECT'); B = rig.data.edit_bones
    for n in (named, against): B[n].select = B[n].select_head = B[n].select_tail = True
    B.active = B[against]; bpy.ops.armature.calculate_roll(type='ACTIVE'); bpy.ops.object.mode_set(mode='OBJECT')


def move(bones, name, head=(0, 0, 0), tail=(0, 0, 0)):
    h, t, p = bones[name]; bones[name] = (h + Vector(head), t + Vector(tail), p)


def joint(bones, upper, lower, by):
    move(bones, upper, tail=by); move(bones, lower, head=by)


def edit(rig, change):
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); change(rig.data.edit_bones); bpy.ops.object.mode_set(mode='OBJECT')


def notes(rig, **kw): return rc.check(rig, quiet=True, **kw)


def said(rig, *words, **kw):
    got = notes(rig, **kw); expect(flagged(got, *words), f'no finding with {words}: {got}')
    return got


def silent(rig, what):
    got = notes(rig); expect(not got, f'{what}: {got}')


def roll_by(rig, names, degrees):
    def change(B):
        for n in names: B[n].roll += math.radians(degrees)
    edit(rig, change)


def across(rig, joint, off):
    """Set the roll of both bones of a left limb so that their X axis stands `off` degrees from the line the joint folds about (0: the cure)."""
    import joints; p = joints.person(rig); upper, lower = joints.BASE[joint]
    way = joints._flat(p.fold(joint, '.L'), p.rest(upper + '.L')); hinge = p.frame.inverted() @ p.rest(upper + '.L').cross(way)
    def change(B):
        for n in (p.bone[upper + '.L'], p.bone[lower + '.L']):
            y = (B[n].tail - B[n].head).normalized(); x = (hinge - y * hinge.dot(y)).normalized(); x.rotate(Quaternion(y, math.radians(off))); B[n].align_roll(x.cross(y))
    edit(rig, change)


def boxes(*parts, weights=None):
    """A mesh of boxes (x from, x to, thickness across), every point weighted as `weights` says."""
    o = None
    for a, c, t in parts:
        x = b.box('part', (c - a, t, t), at=((a + c) / 2, 0, 0)); b.bake(x)
        if o: bpy.context.view_layer.objects.active = o; o.select_set(True); x.select_set(True); bpy.ops.object.join()
        else: o = x
    for n, w in (weights or {}).items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add(range(len(o.data.vertices)), w, 'REPLACE')
    return o


def shift(rig, names, by):
    def change(B):
        for n in names:
            h, t = B[n].head + Vector(by), B[n].tail + Vector(by); B[n].use_connect = False; B[n].head, B[n].tail = h, t
    edit(rig, change)


def swap_all(rig, bones):
    for n in bones: rig.data.bones[n].name = n[:-1] + ('~R' if n.endswith('L') else '~L')
    for n in bones: b_ = rig.data.bones[n[:-1] + ('~R' if n.endswith('L') else '~L')]; b_.name = b_.name.replace('~', '')


def skirt(off, n=8, thick=0):
    """An open tube with bones hung down its outside, `off` metres from the cloth."""
    reset(); bones = {'root': ((0, 0, .9), (0, 0, 1), None)}
    for k in range(n):
        a = 2 * math.pi * k / n; bones[f'skirt.{k}'] = ((math.cos(a) * (.3 + off), math.sin(a) * (.3 + off), .8), (math.cos(a) * (.3 + off), math.sin(a) * (.3 + off), .3), 'root')
    rig = m.rig('thing', bones); sides = 32; P = [(math.cos(2 * math.pi * i / sides) * .3, math.sin(2 * math.pi * i / sides) * .3, .2 + .7 * j / 8) for j in range(9) for i in range(sides)]
    o = b.add('skirt', P, [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i) for j in range(8) for i in range(sides)])
    for k in range(n): o.vertex_groups.new(name=f'skirt.{k}').add([i for i, v in enumerate(o.data.vertices) if round(math.atan2(v.co.y, v.co.x) / (2 * math.pi) * n) % n == k], .8, 'REPLACE')
    if thick: o.modifiers.new('Solidify', 'SOLIDIFY').thickness = thick
    o.modifiers.new('Armature', 'ARMATURE').object = rig
    return rc.check(rig, [o], quiet=True)
