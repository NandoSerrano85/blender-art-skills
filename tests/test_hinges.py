"""blender-character-animation: motion.hinge keeps knees and elbows full, on the skin and the clothes, in Blender and in the exported file,
and rig_check.girth says when they are not."""
SECONDS = 400
import json, math, os, struct, tempfile
from harness import case, expect, near, metric, flagged, main, use, reset
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation', 'blender-export')
import bpy
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
import figure as f, garment as g, motion as m, rig_check as rc, joints, gait, hinges, export, build

FOUR = ['knee half.L', 'knee half.R', 'elbow half.L', 'elbow half.R']


def hole(o, rig, scale=1000, px=320):
    """Seen from the side: the area in cm2 that the leg round the knee shuts in, where the background shows through."""
    dg = bpy.context.evaluated_depsgraph_get(); me = o.evaluated_get(dg).data; J = rig.pose.bones['shin.L'].head
    P = [((v.co.y - J.y) * scale + px / 2, (J.z - v.co.z) * scale + px / 2, v.co.x) for v in me.vertices]; full = bytearray(px * px)
    for f_ in me.polygons:
        pts = [P[i] for i in f_.vertices]
        if min(p[2] for p in pts) <= 0: continue
        for a, b, c in ((pts[0], pts[i], pts[i + 1]) for i in range(1, len(pts) - 1)):
            det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-9: continue
            for y in range(max(0, int(min(a[1], b[1], c[1]))), min(px, int(max(a[1], b[1], c[1])) + 1)):
                for x in range(max(0, int(min(a[0], b[0], c[0]))), min(px, int(max(a[0], b[0], c[0])) + 1)):
                    u = ((x + .5 - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y + .5 - a[1])) / det; v = ((b[0] - a[0]) * (y + .5 - a[1]) - (x + .5 - a[0]) * (b[1] - a[1])) / det
                    if u >= -.02 and v >= -.02 and u + v <= 1.02: full[y * px + x] = 1
    edge = [i for i in range(px * px) if (i < px or i >= px * (px - 1) or i % px in (0, px - 1)) and not full[i]]
    for i in edge: full[i] = 2
    while edge:
        i = edge.pop()
        for j in (i - 1, i + 1, i - px, i + px):
            if 0 <= j < px * px and not full[j] and abs(j % px - i % px) <= 1: full[j] = 2; edge.append(j)
    return sum(1 for i, v in enumerate(full) if not v and (i % px - px / 2) ** 2 + (i // px - px / 2) ** 2 < (.11 * scale) ** 2) / scale ** 2 * 1e4


def figure(heads=6, **kw):
    reset(); body = f.body(1.6, heads, **kw); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig); return body, rig


def weights(o):
    names = {x.index: x.name for x in o.vertex_groups}
    return [{names[x.group]: x.weight for x in v.groups} for v in o.data.vertices]


def apart(a, b):
    return max((abs(x.get(k, 0) - y.get(k, 0)) for x, y in zip(a, b) for k in set(x) | set(y)), default=0.0)


def bend(rig, bone, degrees, way):
    """Fold the bone by this many degrees toward `way`, about the armature's axes."""
    b = rig.data.bones[bone]; d = (b.tail_local - b.head_local).normalized(); q = b.matrix_local.to_quaternion(); pb = rig.pose.bones[bone]
    pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q.inverted() @ Quaternion(d.cross(Vector(way)).normalized(), math.radians(degrees)) @ q; bpy.context.view_layer.update()


def turned(rig, bone):
    """How far a bone is turned against its parent, from rest, in degrees."""
    pb = rig.pose.bones[bone]; q = (pb.bone.parent.matrix_local.inverted() @ pb.bone.matrix_local).inverted() @ (pb.parent.matrix.inverted() @ pb.matrix)
    return math.degrees(q.to_quaternion().rotation_difference(Quaternion()).angle)


def crossing(o):
    """Which faces pass through another, as the mesh stands."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    P = [v.co.copy() for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]; ev.to_mesh_clear(); tree = BVHTree.FromPolygons(P, F)
    return {k for i, j in tree.overlap(tree) if i < j and not set(F[i]) & set(F[j]) for k in (i, j)}


@case('knees and elbows keep their girth with a half-turn bone, and rig_check.girth says when one is missing')
def _():
    for heads in (6, 7.5):
        body, rig = figure(heads); before = rc.girth(rig, body.mesh, quiet=True)
        expect(flagged(before['notes'], 'shin.L', 'girth', 'motion.hinge') and flagged(before['notes'], 'forearm.R', 'girth'), f'{heads} heads without half bones passes: {before}')
        expect(m.hinge(rig) == FOUR, f'hinge(rig) added {hinges.halves(rig)}')
        after = rc.girth(rig, body.mesh, quiet=True)
        expect(not after['notes'] and len(after['girth']) == 4 and min(after['girth'].values()) >= rc.GIRTH, f'{heads} heads with half bones: {after}')
        metric(f'{heads} heads, bind_auto: smallest girth of a knee or elbow at 90 degrees', min(before['girth'].values()), better='higher')
        metric(f'{heads} heads, with motion.hinge: smallest girth of a knee or elbow at 90 degrees', min(after['girth'].values()), better='higher')
    rig.data.bones.active = None
    for name in FOUR: rig.pose.bones[name].constraints[0].mute = True      # a half bone that does not turn is no help
    still = rc.girth(rig, body.mesh, quiet=True)
    expect(flagged(still['notes'], 'shin.L', 'half-turn bone can only hold'), f'half bones that do not turn pass: {still}')


@case('the half bone turns half as far as the bone below, also where IK moves it')
def _():
    body, rig = figure(); m.hinge(rig)
    bend(rig, 'shin.L', 110, (0, 1, 0)); near(turned(rig, 'knee half.L'), 55, .5, 'the turn of the half bone at a knee bent 110 degrees')
    bend(rig, 'forearm.R', 80, (0, -1, 0)); near(turned(rig, 'elbow half.R'), 40, .5, 'the turn of the half bone at an elbow bent 80 degrees')
    body, rig = figure(); m.hinge(rig); m.ik(rig, 'shin.L'); rig.pose.bones['hips'].location = rig.data.bones['hips'].matrix_local.to_3x3().inverted() @ Vector((0, 0, -.25))
    bpy.context.view_layer.update(); knee = turned(rig, 'shin.L')
    expect(knee > 60, f'the squat bends the knee by {knee:.0f} degrees only')
    near(turned(rig, 'knee half.L'), knee / 2, 1, 'the turn of the half bone under IK')


@case('bent 90 and 130 degrees the skin round a joint does not pass through itself, and calf and thigh meet no deeper than without half bones')
def _():
    found = {}
    for hinged in (False, True):
        body, rig = figure()
        if hinged: m.hinge(rig)
        at_rest = crossing(body.mesh); me = body.mesh.data
        for bone, way in (('shin.L', (0, 1, 0)), ('forearm.L', (0, -1, 0))):
            at = rig.data.bones[bone].head_local
            for degrees in (90, 130):
                bend(rig, bone, degrees, way); new = crossing(body.mesh) - at_rest; rig.pose.bones[bone].rotation_quaternion = Quaternion()
                found[hinged, bone, degrees] = (len(new), sum((me.polygons[k].center - at).length < .12 for k in new))
    for (hinged, bone, degrees), (all_, near_joint) in found.items():
        if not hinged: continue
        plain = found[False, bone, degrees]
        expect(near_joint <= plain[1], f'{bone} at {degrees}: {near_joint} faces by the joint newly cross, {plain[1]} without half bones')
        expect(all_ <= plain[0], f'{bone} at {degrees}: {all_} faces newly cross, {plain[0]} without half bones')
    metric('faces newly crossing at a knee bent 130 degrees, with motion.hinge', found[True, 'shin.L', 130][0], better='lower')


@case('the inside of a joint gives the half bone less than the outside, and a chibi all round')
def _():
    body, rig = figure(); m.hinge(rig)
    expect([round(rig.data.bones[n]['half_back'], 2) for n in FOUR] == [hinges.KNEE_BACK] * 2 + [hinges.BACK] * 2, 'an adult is not given the usual shares behind')
    knee = rig.data.bones['shin.L'].head_local; W = weights(body.mesh)
    ring = [(v.co - knee, w) for v, w in zip(body.mesh.data.vertices, W) if abs(v.co.z - knee.z) < .006 and abs(v.co.x - knee.x) < .08]
    front = [w.get('knee half.L', 0) for p, w in ring if p.y < -.8 * p.to_2d().length]; behind = [w.get('knee half.L', 0) for p, w in ring if p.y > .8 * p.to_2d().length]
    expect(front and behind, 'no points in front of or behind the knee')
    near(min(front), 1, .06, 'the half bone\'s weight in front of the knee'); near(max(behind), 0, .06, 'the half bone\'s weight behind the knee')
    expect(max(w.get('elbow half.L', 0) for w in W) > .9 and any(.3 < w.get('elbow half.L', 0) < .8 for w in W), 'the crook of the elbow has no share of its own')
    reset(); body = f.body(1.0, 3); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig); loose = rc.stress(rig, body.mesh, bones=['shin.L'], quiet=True)['pinch']; m.hinge(rig)
    expect(rig.data.bones['knee half.L']['half_back'] == 1, f'the chibi knee gives {rig.data.bones["knee half.L"]["half_back"]} behind')
    got = rc.stress(rig, body.mesh, bones=['shin.L'], quiet=True)['pinch']
    expect(got >= loose, f'the chibi knee folds more with the half bone: smallest face {got:.0%} against {loose:.0%}')
    expect(min(rc.girth(rig, body.mesh, quiet=True)['girth'].values()) >= rc.GIRTH, 'the chibi is not full at 90 degrees')


@case('behind a bent knee no hole stands open, and the half bone moves out over the kneecap from 60 degrees on')
def _():
    seen = {}
    for hinged in (False, True):
        body, rig = figure()
        if hinged: m.hinge(rig)
        for degrees in (30, 60, 90, 110, 130):
            bend(rig, 'shin.L', degrees, (0, 1, 0))
            moved = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones['knee half.L'].location.length if hinged else 0
            seen[hinged, degrees] = (hole(body.mesh, rig), moved)
    expect(seen[True, 130][0] <= seen[False, 130][0] + 1, f'seen from the side a hole of {seen[True, 130][0]:.1f} cm2 stands open behind the knee ({seen[False, 130][0]:.1f} without half bones)')
    at = {d: seen[True, d][1] for d in (30, 60, 90, 110, 130)}; wide = rig.data.bones['knee half.L']['half_wide']
    expect(at[30] < 1e-5 and .001 < at[60] < at[90] < at[110] < wide * .2 and abs(at[110] - at[130]) < .001 and abs((at[90] - at[60]) / at[110] - 3 / 7) < .08,
           f'the half bone moves by { {d: round(v, 4) for d, v in at.items()} } m, of a knee {wide:.3f} wide: not evenly from 40 to 110 degrees')
    expect(all(d.driver.is_simple_expression for d in rig.animation_data.drivers) and len(rig.animation_data.drivers) == 6, 'the drivers need Python, or are not six')
    m.hinge(rig)
    expect(len(rig.animation_data.drivers) == 6 and all(len(d.driver.variables) == 3 for d in rig.animation_data.drivers), 'called twice it stacked drivers or their variables')
    metric('see-through area behind a knee bent 130 degrees, with motion.hinge, cm2', seen[True, 130][0], better='lower')


def steps(body, rig, lower, way):
    """The girth of the rings by the joint at every 5 degrees from 30 to 145."""
    def shape(): return [v.co.copy() for v in body.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]
    l = rig.data.bones[lower]; u = l.parent; axis = ((u.tail_local - u.head_local).normalized() + (l.tail_local - l.head_local).normalized()).normalized()
    P0 = shape(); F = [tuple(p.vertices) for p in body.mesh.data.polygons]
    cuts = [c for k in range(-3, 4) if (c := rc._ring(P0, F, l.head_local + axis * (.03 * min(u.length, l.length) * k), axis))]
    base = [rc._round([P0[i].lerp(P0[j], t) for i, j, t in c])[0] for c in cuts]; out = []
    for d in range(30, 150, 5):
        bend(rig, lower, d, way); P = shape(); out.append(min(rc._round([P[i].lerp(P[j], t) for i, j, t in c])[0] / b for c, b in zip(cuts, base)))
    return out


@case('the girth of a bending knee or elbow changes evenly, and stays full to 145 degrees')
def _():
    for heads in (6, 3):
        body, rig = figure(heads); m.hinge(rig)
        for lower, way in (('shin.L', (0, 1, 0)), ('forearm.L', (0, -1, 0))):
            got = steps(body, rig, lower, way); jump = max(abs(x - y) for x, y in zip(got, got[1:]))
            expect(jump <= .02 and min(got) >= .83 and max(got) <= 1.05, f'{heads} heads, {lower}: from {min(got):.2f} to {max(got):.2f}, a step of {jump:.3f} in 5 degrees')


@case('hinge twice, and bind_auto on a rig that has half bones, give the same bones and weights')
def _():
    body, rig = figure(); m.hinge(rig); first = weights(body.mesh); bones = rig.data.bones.keys()
    expect(m.hinge(rig) == FOUR and rig.data.bones.keys() == bones, f'called twice it added bones: {rig.data.bones.keys()}')
    expect(apart(first, weights(body.mesh)) < .003, f'called twice the weights moved by {apart(first, weights(body.mesh)):.3f}')
    m.bind_auto(body.mesh, rig)
    expect(apart(first, weights(body.mesh)) < .003, f'bound again the weights differ by {apart(first, weights(body.mesh)):.3f}')
    W = weights(body.mesh)
    expect(max(len(w) for w in W) <= 4 and all(abs(sum(w.values()) - 1) < .01 for w in W), 'more than four bones a point, or sums off 1')
    reset(); body = f.body(1.6, 6); rig = m.rig('rig', body.bones); m.hinge(rig, 'knee.L'); m.bind_auto(body.mesh, rig)
    expect(max(w.get('knee half.L', 0) for w in weights(body.mesh)) > .9, 'a half bone added before binding gets no weight from bind_auto')
    got = rc.girth(rig, body.mesh, quiet=True)['girth']['shin.L']
    expect(got >= rc.GIRTH, f'a half bone added before binding keeps {got:.0%}: it was not fitted to the skin')


@case('clothes bound before and after hinge carry the skin\'s weights, and are cut as before')
def _():
    body, rig = figure(); plain = (g.trousers(body), g.tshirt(body, sleeve=1.0, name='long'))
    sizes = [len(o.data.vertices) for o in plain]; shell = f.garment(body.mesh, lambda q: .15 < q.z < .75 and abs(q.x) < .2, .0, name='shell'); m.copy_weights(body.mesh, shell, rig)
    m.hinge(rig)
    for o, at in ((plain[0], 'shin'), (plain[1], 'forearm')):
        got = rc.girth(rig, o, quiet=True)
        expect(got['girth'] and all(k.startswith(at) for k in got['girth']) and min(got['girth'].values()) >= rc.GIRTH, f'{o.name} bound before hinge: {got}')
    later = f.garment(body.mesh, lambda q: .15 < q.z < .75 and abs(q.x) < .2, .0, name='later'); m.copy_weights(body.mesh, later, rig)
    K = BVHTree.FromPolygons([v.co.copy() for v in body.mesh.data.vertices], [tuple(p.vertices) for p in body.mesh.data.polygons]); W = weights(body.mesh)
    for o in (shell, later):                       # the same place, the same weights: the skin's point nearest each cloth point
        worst = []
        for v, w in zip(o.data.vertices, weights(o)):
            p, _, face, _ = K.find_nearest(v.co); i = min(body.mesh.data.polygons[face].vertices, key=lambda i: (body.mesh.data.vertices[i].co - v.co).length)
            if (body.mesh.data.vertices[i].co - v.co).length < .002: worst.append(max(abs(w.get(k, 0) - W[i].get(k, 0)) for k in set(w) | set(W[i])))
        expect(len(worst) > 500 and sorted(worst)[int(len(worst) * .99)] < .06, f'{o.name} and the skin under it differ: {len(worst)} places, {sorted(worst)[int(len(worst) * .99):][:1]}')
    again = (g.trousers(body, name='t2'), g.tshirt(body, sleeve=1.0, name='s2'))
    expect([len(o.data.vertices) for o in again] == sizes, f'clothes cut after hinge differ: {[len(o.data.vertices) for o in again]} points against {sizes}')


@case('a half mesh under a Mirror modifier gets both sides')
def _():
    reset(); body = f.body(1.6, 6); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig); o = body.mesh
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-4], context='VERTS'); bm.to_mesh(o.data); bm.free()
    for x in [x for x in o.vertex_groups if x.name.endswith('.R')]: o.vertex_groups.remove(x)
    o.modifiers.new('Mirror', 'MIRROR'); o.modifiers.move(len(o.modifiers) - 1, 0); m.hinge(rig)
    got = rc.girth(rig, o, quiet=True)
    expect(len(got['girth']) == 4 and min(got['girth'].values()) >= rc.GIRTH, f'a mirrored figure: {got}')
    def places(): dg = bpy.context.evaluated_depsgraph_get(); return [v.co.copy() for v in o.evaluated_get(dg).data.vertices]
    was = places(); bend(rig, 'shin.R', 90, (0, 1, 0)); now = places()
    left, right = (max((a - b).length for a, b in zip(was, now) if side * a.x > .02) for side in (1, -1))
    expect(right > .2 and left < .001, f'bending the right knee of a mirrored figure moves the right leg {right:.2f} m and the left {left:.2f} m')


@case('other names, a joint by its bone, and a limb that says nothing of its bend')
def _():
    reset(); body = f.body(1.6, 6)
    new = {'upper arm': '{S}Arm', 'forearm': '{S}ForeArm', 'thigh': '{S}UpLeg', 'shin': '{S}Leg', 'hand': '{S}Hand', 'foot': '{S}Foot', 'toe': '{S}ToeBase', 'clavicle': '{S}Shoulder'}
    def name(n): stem, dot, side = n.partition('.'); return new[stem].format(S={'L': 'Left', 'R': 'Right'}[side]) if stem in new else n
    rig = m.rig('rig', {name(n): (h, t, p and name(p)) for n, (h, t, p) in body.bones.items()}); m.bind_auto(body.mesh, rig)
    expect(m.hinge(rig) == FOUR, f'Mixamo names: {hinges.halves(rig)}')
    got = rc.girth(rig, body.mesh, quiet=True)
    expect(set(got['girth']) == {'LeftLeg', 'RightLeg', 'LeftForeArm', 'RightForeArm'} and min(got['girth'].values()) >= rc.GIRTH, f'Mixamo names: {got}')
    reset(); rig = m.rig('tail', {'a': ((0, 0, 0), (0, 0, 1), None), 'b': ((0, 0, 1), (0, 0, 2), 'a'), 'c': ((0, 0, 2), (0, .3, 3), 'b')})
    for joint, said in (('b', 'drawn straight'), ('a', 'no bone above'), ('knee.L', 'upper arm')):
        try: m.hinge(rig, joint); expect(False, f'hinge(rig, "{joint}") on a tail did not refuse')
        except ValueError as e: expect(said in str(e), f'{joint}: {e}')
    expect(m.hinge(rig, 'b', fold=(0, 1, 0)) == ['b half'] and m.hinge(rig, 'c') == ['c half'], f'by bone name: {hinges.halves(rig)}')
    expect(all(rig.data.bones[n]['half_turn'] == 'joint' for n in ('b half', 'c half')) and not (rig.animation_data and rig.animation_data.drivers), 'a joint that is no knee moves its half bone')


@case('twist and hinge on one arm: at most four bones a point, and the shares still sum to one')
def _():
    body, rig = figure(); m.twist(rig, 'forearm.L'); knee = rig.data.bones['shin.L'].head_local
    full = [v.index for v in body.mesh.data.vertices if (v.co - knee).length < .07]      # points that have four bones already: the half bone is a fifth
    for name, x in (('thigh.L', .3), ('shin.L', .3), ('hips', .2), ('foot.L', .2)):
        if name == 'thigh.L':
            for g in body.mesh.vertex_groups: g.remove(full)
        body.mesh.vertex_groups[name].add(full, x, 'REPLACE')
    m.hinge(rig); W = weights(body.mesh)
    expect(full and any('knee half.L' in W[i] for i in full), 'no point by the knee got the half bone')
    expect(max(len(w) for w in W) <= 4 and all(abs(sum(w.values()) - 1) < .01 for w in W), 'more than four bones a point, or sums off 1')
    got = rc.girth(rig, body.mesh, quiet=True)['girth']
    expect(min(got['forearm.L'], got['forearm.R']) >= rc.GIRTH, f'not full with a twist bone in the forearm: {got}')


@case('the checks of a rig, the gait clips and stress take no half bone for a fault')
def _():
    said = {}
    for hinged in (False, True):
        body, rig = figure()
        if hinged: m.hinge(rig)
        rows = [str(x) for x in rc.check(rig, quiet=True)]
        gait.walk(rig); rows += [str(x) for x in gait.walk_notes(rig, quiet=True)] + [str(x) for x in joints.check(rig, quiet=True)]
        rows += [str(x) for x in rc.motion_notes(rig, quiet=True, game=True)]
        st = rc.stress(rig, body.mesh, quiet=True); rows += [str(x) for x in st['notes']]; said[hinged] = rows
        expect(not any(n in FOUR for n, _ in rc.bends(rig)), 'stress bends a half bone by itself')
    expect(said[True] == said[False], f'only with half bones: {[x for x in said[True] if x not in said[False]]}; only without: {[x for x in said[False] if x not in said[True]]}')


@case('rig_check.girth puts the rig back as it was')
def _():
    body, rig = figure(); m.hinge(rig); m.clip(rig, 'crouch'); m.pose(rig, 'shin.L', {1: (0, 0, 0), 9: (60, 0, 0)}); bpy.context.scene.frame_set(9)
    was = (rig.animation_data.action, rig.pose.bones['shin.L'].rotation_quaternion.copy()); m.ik(rig, 'shin.R'); rc.girth(rig, body.mesh, quiet=True)
    expect(rig.animation_data.action == was[0] and (rig.pose.bones['shin.L'].rotation_quaternion - was[1]).magnitude < 1e-5, 'the clip or the pose is not given back')
    expect(not any(c.mute for pb in rig.pose.bones for c in pb.constraints), 'a constraint was left muted')


def clips():
    body, rig = figure(); m.hinge(rig); gait.walk(rig); m.clip(rig, 'sit'); m.pose(rig, 'shin.L', {1: (90, 0, 0), 12: (90, 0, 0)})      # a held bend: it moves not at all
    return body, rig, tempfile.mkdtemp()


def said_of(write, path, rig):
    return [x for x in write(path, rig)['notes'] if 'half-turn' in str(x)]


@case('the half bones are keyed into every clip of a glTF and an FBX, and the reports say when they are not')
def _():
    body, rig, folder = clips()
    for ext, write in (('glb', m.export_gltf), ('fbx', m.export_fbx)):
        got = said_of(write, os.path.join(folder, 'good.' + ext), rig)
        expect(not got, f'{ext} with the half bones keyed: {got}')
    data = open(os.path.join(folder, 'good.glb'), 'rb').read(); n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n])
    takes = rc._turned(doc['accessors'], doc['bufferViews'], data[28 + n:], doc, doc['nodes'])
    expect(set(takes) == {'walk', 'sit'} and all(abs(t['knee half.L'] - t['shin.L'] / 2) < 1.5 and t['shin.L'] > 30 for t in takes.values()), f'the file: { {a: (round(t.get("shin.L", 0)), round(t.get("knee half.L", 0))) for a, t in takes.items()} }')
    node = next(i for i, x in enumerate(doc['nodes']) if x.get('name') == 'knee half.L'); sit = next(a for a in doc['animations'] if a['name'] == 'sit')
    at = [doc['accessors'][sit['samplers'][c['sampler']]['output']] for c in sit['channels'] if c['target'] == {'node': node, 'path': 'translation'}]
    far = max((math.dist(struct.unpack_from('<3f', data, 28 + n + doc['bufferViews'][x['bufferView']].get('byteOffset', 0) + x.get('byteOffset', 0) + 12 * k), doc['nodes'][node].get('translation', (0, 0, 0))) for x in at for k in range(x['count'])), default=0)
    expect(far > .007, f'the move of the half bone over the kneecap is not in the clip that sits: {far:.4f} m')
    metric('rig bones added by motion.hinge', len(FOUR), better='lower')
    for name in FOUR: rig.pose.bones[name].constraints[0].mute = True
    for ext, write in (('glb', m.export_gltf), ('fbx', m.export_fbx)):
        got = said_of(write, os.path.join(folder, 'bad.' + ext), rig)
        expect(flagged(got, 'does not follow', 'walk (', 'sit (', 'knee half.L'), f'{ext} without keys for the half bones: {got}')
    written = export.scene(os.path.join(folder, 'skill.glb'))['notes']
    expect(flagged(written, 'does not follow', 'knee half.L'), f'export.scene says nothing of half bones that stand still: {[str(x) for x in written]}')
    rig.pose.bones['knee half.L'].constraints.remove(rig.pose.bones['knee half.L'].constraints[0])
    got = [str(x) for x in m.export_gltf(os.path.join(folder, 'gone.glb'), rig)['notes']]
    expect(flagged(got, 'knee half.L', 'follows no bone'), f'a half bone without its constraint is not said: {got}')
    expect(flagged(rc.gltf_report(os.path.join(folder, 'bad.glb'), halves={'ghost half.L': 'shin.L'})['notes'], 'not among the joints'), 'a half bone that is not in the file is not said')


def full(body, rig, what, at=('shin.L', 'shin.R', 'forearm.L', 'forearm.R')):
    got = rc.girth(rig, body.mesh, quiet=True)
    expect(not got['notes'] and set(got['girth']) == set(at) and min(got['girth'].values()) >= rc.GIRTH, f'{what}: {got}')
    return got


def sums(o, what):
    W = weights(o)
    expect(max(len(w) for w in W) <= 4 and all(abs(sum(w.values()) - 1) < .01 for w in W), f'{what}: more than four bones a point, or sums off 1 (up to {max(sum(w.values()) for w in W):.2f})')


@case('bones renamed after hinge, the half bones too, are still known')
def _():
    body, rig = figure(); m.hinge(rig); first = weights(body.mesh)
    new = {'shin.L': 'calf.L', 'shin.R': 'calf.R', 'forearm.L': 'lowerarm.L', 'forearm.R': 'lowerarm.R', 'knee half.L': 'helper.L'}
    for old, name in new.items(): rig.data.bones[old].name = name
    renamed = ('calf.L', 'calf.R', 'lowerarm.L', 'lowerarm.R')
    expect(rc.halves(rig)['helper.L'] == 'calf.L', f'the half bone follows {rc.halves(rig)}')
    full(body, rig, 'after the rename', renamed)
    expect(m.hinge(rig)[0] == 'helper.L' and len(rc.halves(rig)) == 4, f'hinge after the rename: {rc.halves(rig)}')
    full(body, rig, 'hinge again after the rename', renamed)
    m.bind_auto(body.mesh, rig); sums(body.mesh, 'bound again after the rename'); full(body, rig, 'bound again after the rename', renamed)


@case('a rig whose scale is applied keeps its knees, and a half bone that moves too far is said')
def _():
    body, rig = figure(); m.hinge(rig); was = full(body, rig, 'before')['girth']
    expect(body.mesh.parent == rig, 'the mesh does not hang on the rig'); rig.scale = (.1, .1, .1)
    bpy.context.view_layer.update()
    for o in (rig, body.mesh): o.select_set(True)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    got = full(body, rig, 'after Apply Scale')['girth']
    near(got['shin.L'], was['shin.L'], .005, 'the girth of the knee after Apply Scale')
    for d in rig.animation_data.drivers:
        if 'knee half.L' in d.data_path: d.driver.expression = '12*(' + d.driver.expression + ')'
    got = rc.girth(rig, body.mesh, quiet=True)
    expect(flagged(got['notes'], 'shin.L', 'swells'), f'a knee that swells passes: {got}')


@case('cleared animation takes the drivers, girth says it, and hinge puts them back')
def _():
    body, rig = figure(); m.hinge(rig); rig.animation_data_clear(); got = rc.girth(rig, body.mesh, quiet=True)
    expect(flagged(got['notes'], 'knee half.L', 'lost the drivers'), f'nothing said: {got}')
    m.hinge(rig); full(body, rig, 'after hinge again')


@case('unhinge gives the rig and the weights back')
def _():
    body, rig = figure(); bones, order, was = rig.data.bones.keys(), list(rig.get('order', [])), weights(body.mesh)
    bpy.context.view_layer.objects.active = body.mesh; m.hinge(rig)
    expect(bpy.context.view_layer.objects.active == body.mesh, 'hinge left another object active')
    expect(not order or list(rig['order'])[list(rig['order']).index('thigh.L') + 1] == 'knee half.L', f'the half bone is not beside its thigh in the order: {list(rig["order"])}')
    for _i in range(10): m.hinge(rig)
    expect(m.unhinge(rig, 'knee.L') == ['knee half.L'], 'one joint')
    expect(sorted(m.unhinge(rig)) == ['elbow half.L', 'elbow half.R', 'knee half.R'], 'the rest')
    expect(sorted(rig.data.bones.keys()) == sorted(bones) and list(rig.get('order', [])) == order and not rc.halves(rig), f'bones left: {set(rig.data.bones.keys()) ^ set(bones)}')
    expect(not [x for x in body.mesh.vertex_groups if 'half' in x.name] and not (rig.animation_data and rig.animation_data.drivers), 'groups or drivers left')
    expect(apart(was, weights(body.mesh)) < .002, f'the weights differ by {apart(was, weights(body.mesh)):.4f} after eleven times hinge and unhinge')


@case('every constraint but those of half and twist bones is muted while girth bends, and the NLA is off')
def _():
    body, rig = figure(); m.hinge(rig); clean = full(body, rig, 'clean')['girth']
    c = rig.pose.bones['shin.L'].constraints.new('LIMIT_ROTATION'); c.use_limit_x = c.use_limit_y = c.use_limit_z = True; c.owner_space = 'LOCAL'
    near(full(body, rig, 'with a Limit Rotation')['girth']['shin.L'], clean['shin.L'], .002, 'the girth with a Limit Rotation on the shin')
    expect(not c.mute, 'a constraint was left muted'); rig.pose.bones['shin.L'].constraints.remove(c); m.ik(rig, 'shin.L')
    near(full(body, rig, 'with IK')['girth']['shin.L'], clean['shin.L'], .002, 'the girth with IK on the leg')
    body, rig = figure(); m.hinge(rig); m.clip(rig, 'held'); m.pose(rig, 'thigh.L', {1: (-70, 0, 0), 9: (-70, 0, 0)}); m.pose(rig, 'shin.L', {1: (40, 0, 0), 9: (40, 0, 0)})
    ad = rig.animation_data; track = ad.nla_tracks.new(); track.strips.new('held', 1, ad.action); ad.action = None
    near(full(body, rig, 'with an NLA track')['girth']['shin.L'], clean['shin.L'], .002, 'the girth with an NLA track')
    expect(ad.use_nla, 'the NLA was left off')
    expect(all(got < 1 for got in rc.girth(rig, body.mesh, quiet=True)['thickness130'].values()), 'no thickness at 130')


@case('a rig moved, turned and drawn Y up, and a mesh with an origin of its own, get the same knees')
def _():
    reset(); body = f.body(1.6, 6); up = lambda v: (v[0], v[2], -v[1])
    rig = m.rig('rig', {n: (up(h), up(t), p) for n, (h, t, p) in body.bones.items()})
    rig.rotation_euler = (math.radians(90), 0, 0); rig.location = (2, 1, 0)
    body.mesh.data.transform(__import__('mathutils').Matrix.Translation((0, 0, -1))); body.mesh.location = (2, 1, 1); bpy.context.view_layer.update()
    m.bind_auto(body.mesh, rig); m.hinge(rig); full(body, rig, 'Y up, moved')
    knee = rig.matrix_world @ rig.data.bones['shin.L'].head_local; M = body.mesh.matrix_world; W = weights(body.mesh)
    ring = [(M @ v.co - knee, w) for v, w in zip(body.mesh.data.vertices, W) if abs((M @ v.co - knee).z) < .006 and abs((M @ v.co - knee).x) < .08]
    front = [w.get('knee half.L', 0) for q, w in ring if q.y < -.8 * q.to_2d().length]; behind = [w.get('knee half.L', 0) for q, w in ring if q.y > .8 * q.to_2d().length]
    expect(front and behind and min(front) > .9 and max(behind) < .1, f'Y up: in front {front[:3]}, behind {behind[:3]}')


@case('twist bones count with their bone, and bind_chain shares the half bones anew')
def _():
    body, rig = figure(); m.hinge(rig); m.twist(rig, 'upper arm.L'); sums(body.mesh, 'twist after hinge')
    body, rig = figure(); m.hinge(rig); plain = [w.get('knee half.L', 0) for w in weights(body.mesh)]
    body, rig = figure(); m.twist(rig, 'thigh.L', count=3); m.hinge(rig); sums(body.mesh, 'twist before hinge')
    got = [w.get('knee half.L', 0) for w in weights(body.mesh)]
    expect(max(abs(a - b) for a, b in zip(plain, got)) < .02, f'twist bones in the thigh took from the half bone: {max(abs(a - b) for a, b in zip(plain, got)):.2f}')
    reset(); rig = m.rig('r', {'a': ((0, 0, 1), (0, 0, .5), None), 'b': ((0, 0, .5), (0, 0, 0), 'a')})
    leg = build.tube('leg', [(0, 0, z / 20) for z in range(21)], [.08] * 21, segments=24, steps=1)
    m.bind_chain(leg, rig, ['a', 'b']); m.hinge(rig, 'b', fold=(0, 1, 0)); m.bind_chain(leg, rig, ['a', 'b']); sums(leg, 'bind_chain after hinge')
    expect(set(rc.girth(rig, leg, quiet=True)['girth']) == {'b'}, 'girth leaves out a joint that is no person\'s')
    expect(max(w.get('b half', 0) for w in weights(leg)) > .9, 'bind_chain left the half bone without its share')


@case('a joint that cannot be done leaves the others, a split thigh is no obstacle, and the setting is the joint\'s')
def _():
    body, rig = figure()
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); E = rig.data.edit_bones
    t = E.new('knee half.L'); t.head, t.tail = (0, 0, 2), (0, 0, 2.2); bpy.ops.object.mode_set(mode='OBJECT')
    expect(m.hinge(rig) == FOUR[1:], f'with a bone of that name in the way: {rc.halves(rig)}')
    try: m.hinge(rig, 'knee.L'); expect(False, 'a bone of the same name was taken over')
    except ValueError as e: expect('already' in str(e), str(e))
    body, rig = figure(); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); E = rig.data.edit_bones
    thigh, shin = E['thigh.L'], E['shin.L']; low = E.new('thigh low.L'); low.head, low.tail = thigh.head.lerp(thigh.tail, .5), thigh.tail.copy(); low.roll = thigh.roll
    thigh.tail = low.head; low.parent = thigh; shin.parent = low; bpy.ops.object.mode_set(mode='OBJECT')
    expect(m.hinge(rig) == FOUR and rig.data.bones['knee half.L'].parent.name == 'thigh low.L', f'a split thigh: {rc.halves(rig)}')
    try: m.hinge(rig, 'shin.L', back=1.5); expect(False, 'back=1.5 was taken')
    except ValueError as e: expect('0 to 1' in str(e), str(e))
    body, rig = figure(); cloth = g.trousers(body); m.hinge(rig); before = weights(body.mesh); m.hinge(rig, 'knee.L', meshes=[cloth], back=1)
    expect(apart(before, weights(body.mesh)) > .2, 'back= given with one mesh did not reach the skin that the same joint bends')


main()
