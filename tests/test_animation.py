"""blender-character-animation: rigs, weights, keys and loops do what the skill says on this Blender, and rig_check catches each rigging
fault it claims to catch.
"""
SECONDS = 1100
import math, os, shutil
from harness import case, expect, near, between, metric, flagged, main, use, out, reset, Skip, gltf_problems, SKILLS
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation', 'blender-textures', 'blender-lighting-render')
import bpy
import numpy as np
from mathutils import Vector, Euler, Quaternion, Matrix
import build as b, figure as f, motion as m, rig_check as rc, runs, studio as s, finding, joints, gait

ARM = {'root': ((0, 0, 0), (0, 0, .2), None), 'upper': ((0, 0, .2), (0, 0, .6), 'root'), 'lower': ((0, 0, .6), (0, 0, 1.0), 'upper')}
TWO_SIDES = {'root': ((0, 0, 0), (0, 0, .5), None), 'arm.L': ((.1, 0, .5), (.6, 0, .5), 'root'), 'arm.R': ((-.1, 0, .5), (-.6, 0, .5), 'root')}


def pole(name='limb', height=1.0, radius=.08, rings=20):
    """A closed tube standing on the origin, with enough rings to bend."""
    return b.lathe(name, [(0, 0)] + [(radius, height * k / rings) for k in range(rings + 1)] + [(0, height)], segments=16)


def figure():
    body = f.body(1.6, 6); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig)
    return body, rig


def limb():
    o = pole(); rig = m.rig('rig', ARM); m.bind_chain(o, rig, ['upper', 'lower'])
    for v in o.data.vertices:                                 # the part below the first joint belongs to the root bone's child
        if not v.groups: o.vertex_groups['upper'].add([v.index], 1, 'REPLACE')
    return o, rig


def world_point(obj, index):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = obj.evaluated_get(dg); me = ev.to_mesh(); p = obj.matrix_world @ me.vertices[index].co.copy(); ev.to_mesh_clear(); return p


# ------------------------------------------------------------------ the kit
@case('rig builds the bones it is given, parents included, ready for quaternion keys')
def _():
    rig = m.rig('rig', ARM)
    expect(list(rig.data.bones.keys()) == ['root', 'upper', 'lower'], f'bones are {list(rig.data.bones.keys())}')
    expect(rig.data.bones['lower'].parent.name == 'upper', 'parent lost')
    near(rig.data.bones['upper'].length, .4, 1e-5, 'length of a bone')
    expect(all(pb.rotation_mode == 'QUATERNION' for pb in rig.pose.bones), 'bones are not in quaternion mode')


@case('bind makes a whole object follow one bone')
def _():
    o = b.box('hat', (.2, .2, .2), at=(0, 0, 1.1)); b.bake(o); rig = m.rig('rig', ARM); m.bind(o, rig, 'lower')
    before = world_point(o, 0)
    m.pose(rig, 'lower', {1: (0, 0, 0), 10: (90, 0, 0)}); bpy.context.scene.frame_set(10)
    after = world_point(o, 0)
    expect((after - before).length > .2, 'the object did not move with its bone')
    expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')


@case('bind_chain blends across the joint and every point adds up to 1')
def _():
    o, rig = limb(); total, count, _ = rc.weights(o, rig)
    near(float(total.min()), 1, .01, 'smallest weight sum'); near(float(total.max()), 1, .01, 'largest weight sum')
    expect(int((count == 2).sum()) > 16, 'no points are shared between the two bones: the joint is a hard break')
    expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')


@case('bind_auto weights a whole figure: nothing left out, at most four bones a point, no leaks across the middle')
def _():
    body, rig = figure(); total, count, _ = rc.weights(body.mesh, rig)
    expect(float(total.min()) > .97, f'{int((total < .97).sum())} points are under-weighted')
    expect(int(count.max()) <= 4, f'a point follows {int(count.max())} bones')
    notes = rc.check(rig, quiet=True, game=True)
    expect(not notes, f'{notes}')
    metric('bind_auto: bones on the busiest point', int(count.max()), better='lower')


@case('four bones a point without a step: a tie of five is cut plainly, and a dropped bone gives its share to its parent')
def _():
    import numpy as np
    from types import SimpleNamespace as Bone
    legs = [Bone(name=f'leg{i}', parent=None) for i in range(8)]
    def through(row, bones=legs): return m._four(np.array([list(row) + [0] * (len(bones) - len(row))], float), bones)[0]
    for row in ([.2] * 5, [.125] * 8):                        # five or eight bones with the same weight and no kin: nothing fades to nothing, the first four share
        W = through(row); expect(sorted(np.round(W, 3))[-4:] == [.25] * 4 and (W > 0).sum() == 4, f'{row} came out as {np.round(W, 3)}')
    W = through([.21, .2, .2, .2, .19])                       # nearly a tie: lowering all five by the fifth and scaling up gave 0.43, 0.40, 0.09, 0.08
    expect((W > 0).sum() == 4 and W.max() < .3 and W[W > 0].min() > .2, f'a near tie came out skewed: {np.round(W, 3)}')
    for row in ([.5, .5], [1.0], [.4, .3, .2, .06, .04], [.6, .2, .1, .05, .03, .02]):
        W = through(row); near(float(W.sum()), 1, 1e-9, f'sum of {row}'); expect((W > 0).sum() <= 4 and not np.isnan(W).any(), f'{row} came out as {W}')
    expect(list(np.round(through([.97, .03]), 3)[:2]) == [1, 0], 'a share at the floor (TAIL) was kept')
    hips = Bone(name='hips', parent=None); spine = Bone(name='spine', parent=hips); chest = Bone(name='chest', parent=spine)
    chain = [hips, spine, chest, Bone(name='clavicle.L', parent=chest), Bone(name='clavicle.R', parent=chest)]
    for row in ([.05, .44, .41, .05, .05], [.02, .44, .43, .06, .05], [.08, .40, .38, .07, .07]):       # the front of the chest: both collarbones and the hips compete for two places
        W = through(row, chain); near(float(W[2:].sum()), sum(row[2:]), .005, f'the share of {row} that moves with the chest'); expect((W > 0).sum() <= 4, f'{row}: {W}')
    for count in (5, 8):                                      # the same on a mesh: a ball with legs all round and no body bone, at the point equally far from all
        reset(); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=.3, location=(0, 0, 1)); ball = bpy.context.object; bones = {}
        for i in range(count):
            a = 2 * math.pi * i / count; d = Vector((math.cos(a), math.sin(a), -.6)).normalized(); bones[f'leg{i}'] = (Vector((0, 0, 1)) + d * .2, Vector((0, 0, 1)) + d * .8, None)
        rig = m.rig('legs', bones); m.bind_auto(ball, rig); top = max(ball.data.vertices, key=lambda v: v.co.z); w = sorted((g.weight for g in top.groups if g.weight > 0), reverse=True)
        expect(len(w) == 4 and w[0] < .3, f'{count} legs: the top point follows {np.round(w, 3)}')
        total, most, _ = rc.weights(ball, rig); expect(int(most.max()) <= 4 and float(total.min()) > .99, f'{count} legs: {int(most.max())} bones on a point, smallest sum {float(total.min()):.3f}')


@case('the four-bone limit on rigs that are not a person: several roots, a parent that takes no weight or is no deform bone, two to four bones')
def _():
    import numpy as np
    from types import SimpleNamespace as Bone
    def through(row, bones): return m._four(np.array([row], float), bones)[0]
    # Two animals in one mesh, or a creature with several bodies: chains that share no bone. What a bone loses goes up its own chain only.
    a = Bone(name='a', parent=None); a1 = Bone(name='a1', parent=a); b_ = Bone(name='b', parent=None); b1 = Bone(name='b1', parent=b_); c = Bone(name='c', parent=None); d = Bone(name='d', parent=None)
    def same(W, want, what): expect(float(np.abs(W - np.array(want)).max()) < 1e-6, f'{what}: {np.round(W, 4)}, expected {want}')
    part = .04 - m.TAIL * (1 - (.04 - m.TAIL) / (4 * m.TAIL)) ** 2          # what a bone at 4 % keeps beside the 3 % floor; the rest is handed on
    same(through([.40, .04, .30, .0, .26, .0], [a, a1, b_, b1, c, d]), [.44 - part, part, .30, 0, .26, 0], "several roots: a1's share goes to its own parent, and the other chains are not touched")
    # A parent with no weight at this point (the middle of a chain is far away): the share passes through it to the grandparent
    root = Bone(name='root', parent=None); mid = Bone(name='mid', parent=root); tip = Bone(name='tip', parent=mid); x, y, z = (Bone(name=n, parent=None) for n in 'xyz')
    same(through([.50, .0, .04, .30, .16, .0], [root, mid, tip, x, y, z]), [.54 - part, 0, part, .30, .16, 0], "a parent that takes nothing: tip's share reaches the grandparent")
    # A control bone between two deform bones is not in the list at all: the nearest ancestor that is takes its place. Without that the
    # share would be lost and every other bone scaled up to make the sum.
    ctrl = Bone(name='ctrl', parent=root); leaf = Bone(name='leaf', parent=ctrl)
    same(through([.50, .04, .30, .16, .0], [root, leaf, x, y, z]), [.54 - part, part, .30, .16, 0], "a control bone in between: leaf's share reaches the deform bone above it")
    orphan = Bone(name='orphan', parent=Bone(name='not in the rig list', parent=None))        # and a bone whose only ancestor is no deform bone is a root
    W = through([.5, .3, .2], [orphan, x, y]); near(float(W.sum()), 1, 1e-9, 'sum with an orphan'); expect(abs(W[0] - .5) < 1e-9, f'{W}')
    # Two to four bones: no point can have a fifth, so there is nothing to limit and the weights come back exactly as they went in
    rng = np.random.default_rng(7)
    for count in (1, 2, 3, 4):
        chain = [Bone(name='c0', parent=None)]
        for i in range(1, count): chain.append(Bone(name=f'c{i}', parent=chain[-1]))
        for _ in range(50):
            row = rng.dirichlet(np.ones(count) * rng.choice([.3, 1, 3])); expect((through(list(row), chain) == row).all(), f'{count} bones: {row} was changed')
    # Five to eight bones, in a chain and with no kin: sums stay 1, four at most, no bone loses more than the floor it fades against, a
    # bone well above that floor loses nothing, and whatever is kept keeps its order
    most = 0.0
    for count in (5, 6, 8):
        chain = [Bone(name='c0', parent=None)]
        for i in range(1, count): chain.append(Bone(name=f'c{i}', parent=chain[-1]))
        for bones in (chain, [Bone(name=f'r{i}', parent=None) for i in range(count)]):
            for _ in range(300):
                row = rng.dirichlet(np.ones(count) * rng.choice([.3, 1, 3])); W = through(list(row), bones); floor = max(np.sort(row)[-5], m.TAIL)
                near(float(W.sum()), 1, 1e-9, f'sum of {count} bones'); expect(not np.isnan(W).any() and (W >= 0).all() and (W > 0).sum() <= 4, f'{np.round(row, 3)} came out as {np.round(W, 3)}')
                if bones is chain:                            # in a chain nothing is lost, only handed on, so the rule can be read off each bone
                    lowered = float((row - W).max()); most = max(most, lowered / floor); expect(lowered <= floor + 1e-9, f'{count} bones: {np.round(row, 3)} became {np.round(W, 3)}: a bone lost more than the floor of {floor:.3f}')
                    big = row >= 5 * floor; expect((W[big] >= row[big] - 1e-9).all(), f'{count} bones: a weight five times over the floor was lowered: {np.round(row, 3)} to {np.round(W, 3)}')
    metric('rigs of five to eight bones in a chain: the most any bone loses, in floors', most, better='lower')
    # And on a mesh: a two-bone arm bound whole bends as it did (nothing to report), with no point on more than two bones
    reset(); bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.1, depth=2, location=(0, 0, 1)); tube = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=24); bpy.ops.object.mode_set(mode='OBJECT')
    rig = m.rig('two', {'lower': ((0, 0, 0), (0, 0, 1), None), 'upper': ((0, 0, 1), (0, 0, 2), 'lower')}); m.bind_auto(tube, rig)
    total, count_, _ = rc.weights(tube, rig); expect(int(count_.max()) <= 2 and float(total.min()) > .99, f'two bones: {int(count_.max())} on a point, smallest sum {float(total.min()):.3f}')
    r = rc.stress(rig, tube, quiet=True); expect(not r['notes'] and r['natural'] == [], f'a two-bone tube: {r["notes"]}, bent by name: {r["natural"]}')


@case('the bend test says which bones it bent by their names, and a rig that is not a person can turn that off or name its joints')
def _():
    B = f.body(1.6, 6, name='roles'); rig = m.rig('roles rig', B.bones); m.bind_auto(B.mesh, rig)
    r = rc.stress(rig, B.mesh, bones=['clavicle.L', 'toe.L', 'hand.L'], quiet=True)
    expect(r['natural'] == ['clavicle.L', 'toe.L'], f'bent by name: {r["natural"]}')        # the hand has no joint of its own in the list: both ways
    both = rc.stress(rig, B.mesh, bones=['clavicle.L', 'toe.L'], natural=False, quiet=True)
    expect(both['natural'] == [] and both['stretch'] > r['stretch'] + .5, f'natural=False did not bend the collarbone both ways by 60 degrees: {both["stretch"]:.2f} against {r["stretch"]:.2f}')
    expect(len(rc.bends(rig, ['clavicle.L'], natural=False)) == 4 and len(rc.bends(rig, ['clavicle.L'])) == 2, 'the number of poses for a collarbone')
    named = rc.stress(rig, B.mesh, bones=['clavicle.L', 'toe.L'], natural={'clavicle.L': 'clavicle'}, quiet=True)
    expect(named['natural'] == ['clavicle.L'], f'with the joints named, only those are bent their own way: {named["natural"]}')
    # A rig of one's own: the names say nothing, the joints are named
    own = m.rig('own', {'Root': ((0, 0, 0), (0, 0, .5), None), 'L_UpArm': ((0, 0, .5), (.4, 0, .5), 'Root'), 'toenail': ((0, 0, .5), (0, -.3, .5), 'Root')})
    expect(len(rc.bends(own, natural={'L_UpArm': 'upper arm'})) == 2 + 4, 'a bone named as an upper arm gets its two poses, the other bone four')
    expect(len(rc.bends(own)) == 4 + 1, 'by name, "toenail" is taken for a toe: that is what natural= is for')
    try: rc.bends(own, natural={'toenail': 'wing'}); expect(False, 'a joint the test does not know was accepted')
    except ValueError as e: expect('not a joint this test knows' in str(e), str(e))
    import io, contextlib
    said = io.StringIO()
    with contextlib.redirect_stdout(said): rc.stress(rig, B.mesh, bones=['clavicle.L', 'hand.L'])
    expect('because of their names: clavicle.L' in said.getvalue() and 'natural=False' in said.getvalue(), f'the report does not say which bones were bent by name: {said.getvalue()!r}')


@case('the bound figure survives bending every joint', slow=True)
def _():
    body, rig = figure()
    hinges = [n for n in rig.data.bones.keys() if n.split('.')[0] in ('forearm', 'shin', 'spine', 'chest', 'neck', 'head', 'hand', 'foot', 'toe')]
    r = rc.stress(rig, body.mesh, bones=hinges, quiet=True)
    expect(not r['notes'], f'elbows, knees, spine, neck, ankles and toes: {r["notes"]}')
    metric('figure: volume kept when elbows, knees and spine bend', r['volume'], better='higher'); metric('figure: worst edge growth at elbows, knees and spine', r['stretch'], better='lower')
    metric('figure: smallest face kept at elbows, knees and spine', r['pinch'], better='higher')
    # Shoulders and hips are ball joints with flesh all round, where weights from distance alone used to fold (2.5 % of a face left at the
    # shoulder, 16 % at the hip). They are held to the same line as every other joint: rig_check.stress has nothing to say. So is the
    # collarbone, which lifts and carries the whole shoulder with it.
    for part in ('upper arm', 'thigh', 'clavicle'):
        r = rc.stress(rig, body.mesh, bones=[f'{part}.L', f'{part}.R'], quiet=True)
        expect(not r['notes'], f'{part}: {r["notes"]}')
        metric(f'figure: smallest face kept when the {part} bends', r['pinch'], better='higher'); metric(f'figure: worst edge growth when the {part} bends', r['stretch'], better='lower')


JOINTS = ('upper arm', 'thigh', 'forearm', 'shin', 'clavicle', 'hand', 'foot', 'toe', 'spine', 'chest', 'neck', 'head')


@case('every joint holds on every default build from 3.5 to 8 heads, and at any size', slow=True)
def _():
    # The claim in the README and in bind_auto is about every build in the range, so builds between the round numbers are bent too: a
    # review found a face on the front of the chest folding at 5.5 heads (16 % kept) and at 6.25 (13 %) while 5, 6 and 7.5 passed.
    low, high = 9, 0
    for heads, height in ((3.5, 1.0), (4, 1.2), (4.5, 1.3), (5, 1.4), (5.5, 1.6), (6.25, 1.6), (7, 1.7), (7.5, 1.8), (8, 1.8), (6, .4)):
        reset(); body = f.body(height, heads); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig)
        r = rc.stress(rig, body.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] in JOINTS], quiet=True)
        expect(not r['notes'], f'{heads} heads, {height} m: {r["notes"]}')
        low, high = min(low, r['pinch']), max(high, r['stretch'])
        if heads in (4, 5, 5.5, 7.5): metric(f'{heads:g} heads: smallest face kept at any joint', r['pinch'], better='higher'); metric(f'{heads:g} heads: worst edge growth at any joint', r['stretch'], better='lower')
    metric('3.5 to 8 heads: smallest face kept at any joint on any build', low, better='higher'); metric('3.5 to 8 heads: worst edge growth at any joint on any build', high, better='lower')


LIMBS = ('upper arm', 'thigh', 'forearm', 'shin')


@case('what the skill says of other builds is what is measured: under 3.5 heads folds, and a fault is named where it is', slow=True)
def _():
    def bent(parts=LIMBS, **build):
        reset(); body = f.body(**build); rig = m.rig('rig', body.bones); m.bind_auto(body.mesh, rig)
        each = {part: rc.stress(rig, body.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] == part], quiet=True) for part in LIMBS}
        return each, rc.stress(rig, body.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] in parts], quiet=True)
    each, r = bent(JOINTS, height=1.0, heads=3)               # three heads: the knee folds and the collarbone stretches an edge. Said, not hidden
    expect(r['notes'] and r['pinch'] > .1, f'three heads was said to fold a little at a full bend: {r}')
    metric('3 heads: smallest face kept at any joint', r['pinch'], better='higher'); metric('3 heads: worst edge growth at any joint', r['stretch'], better='lower')
    each, r = bent(height=.9, heads=2.5)
    expect(r['notes'] and r['pinch'] < .2, f'the chibi was said to fold at a full bend: {r}')
    metric('2.5 heads: smallest face kept at shoulders, hips, elbows and knees', r['pinch'], better='higher')
    # Arms built hanging near the body leave little skin under the arm: the shoulder stretches an edge and nothing else is wrong. The note
    # must name the joint where it happens, also when eight bones are bent in one call.
    each, r = bent(height=1.6, heads=6, arms=70)
    expect(all(not each[part]['notes'] for part in ('thigh', 'forearm', 'shin')), f'arms down: {[each[p]["notes"] for p in LIMBS]}')
    expect(each['upper arm']['notes'] and each['upper arm']['pinch'] > .15, f'arms down: the shoulder was said to stretch an edge and no more: {each["upper arm"]}')
    expect(r['stretched'].startswith('upper arm') and all('upper arm' in n for n in r['notes']), f'arms down: fault at the shoulder, reported as {r["stretched"]}: {r["notes"]}')
    metric('6 heads, arms built 70 degrees down: worst edge growth at the shoulder', each['upper arm']['stretch'], better='lower')
    # Builds off the defaults, and a finer skin. Wide shoulders, a fine skin and limbs a third thicker hold: thick
    # ones folded at the hip (19 %) until hips were bound over a wider band.
    for label, build, least in (('wide shoulders', dict(shoulders=1.3), .2), ('thick limbs', dict(limbs=1.3), .27), ('a skin of 7 mm steps', dict(voxel=.007), .2)):
        each, r = bent(height=1.6, heads=6, **build)
        expect(r['pinch'] > least and (least < .2 or not r['notes']), f'{label}: a face keeps {r["pinch"]:.0%}: {r["notes"]}')
        metric(f'6 heads, {label}: smallest face kept at shoulders, hips, elbows and knees', r['pinch'], better='higher'); metric(f'6 heads, {label}: worst edge growth', r['stretch'], better='lower')


@case('a mesh with no edges still gets weights')
def _():
    reset(); me = bpy.data.meshes.new('cloud'); me.from_pydata([(x, 0, z / 10) for x in (0, .1) for z in range(11)], [], []); o = bpy.data.objects.new('cloud', me); bpy.context.scene.collection.objects.link(o)
    rig = m.rig('rig', {'a': ((0, 0, 0), (0, 0, .5), None), 'b': ((0, 0, .5), (0, 0, 1), 'a')}); m.bind_auto(o, rig)
    expect(all(abs(sum(g.weight for g in v.groups) - 1) < .02 for v in me.vertices), 'weights of a point cloud do not sum to one')


@case('a bone counts only where it is in sight: a thin limb beside a thick one does not take its skin')
def _():
    """A hand that hangs beside a thigh. On the side that faces the hand, the thigh's skin is nearer to the hand's bone than to its own
    (1 cm of air and 2 cm of hand against 10 cm of thigh), so distance alone hands it to the wrong bone. The two parts are separate skins
    here, so no smoothing can explain a mix: only the line of sight keeps them apart."""
    import bmesh
    thick = pole('thigh', .5, .10); thin = pole('hand', .5, .02); thin.location.x = .13; bpy.context.view_layer.update()
    bm = bmesh.new(); bm.from_mesh(thick.data); n = len(bm.verts); bm.from_mesh(thin.data); bm.verts.ensure_lookup_table()
    for v in bm.verts[n:]: v.co.x += .13
    bm.to_mesh(thick.data); bm.free(); bpy.data.objects.remove(thin)
    rig = m.rig('rig', {'thigh': ((0, 0, 0), (0, 0, .5), None), 'hand': ((.13, 0, 0), (.13, 0, .5), None)}); m.bind_auto(thick, rig)
    g = thick.vertex_groups['hand'].index; h = thick.vertex_groups['thigh'].index
    stolen = sum(1 for v in thick.data.vertices[:n] if any(x.group == g and x.weight > .01 for x in v.groups))
    lent = sum(1 for v in thick.data.vertices[n:] if any(x.group == h and x.weight > .01 for x in v.groups))
    expect(stolen == 0 and lent == 0, f'{stolen} points of the thigh follow the hand bone, {lent} points of the hand follow the thigh bone')
    total, count, _ = rc.weights(thick, rig); expect(float(total.min()) > .97, f'smallest weight sum {float(total.min()):.2f}')


@case('clothes take the weights of the skin beneath them')
def _():
    body, rig = figure()
    shirt = f.garment(body.mesh, lambda q: .72 < q.z < 1.32 and abs(q.x) < .36, .014, name='shirt'); m.copy_weights(body.mesh, shirt, rig)
    expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')
    expect(len(rc.skins(rig)) == 2, 'the shirt is not bound to the rig')


@case('pose turns a bone about the world axes, however the bone was drawn')
def _():
    rig = m.rig('rig', {'up': ((0, 0, 0), (0, 0, 1), None), 'side': ((0, 0, 0), (1, 0, 0), None), 'slant': ((0, 0, 0), (.5, .5, .5), None)})
    want = Euler((math.radians(30), 0, math.radians(40)), 'XYZ').to_matrix()
    for name in ('up', 'side', 'slant'):
        m.pose(rig, name, {1: (0, 0, 0), 5: (30, 0, 40)})
    bpy.context.scene.frame_set(5)
    for name in ('up', 'side', 'slant'):
        pb = rig.pose.bones[name]; got = (pb.matrix @ pb.bone.matrix_local.inverted()).to_3x3()
        err = max(abs(got[i][j] - want[i][j]) for i in range(3) for j in range(3))
        expect(err < 1e-4, f'{name}: the world rotation is off by {err:.4f}')


@case('keys can be read back on this Blender, whatever its action format')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 12: (20, 0, 0)})
    cs = m.of(rig)
    expect(len(cs) == 4 and all(len(c.keyframe_points) == 2 for c in cs), f'{len(cs)} curves found')
    o = b.box('cube', (1, 1, 1)); m.key(o, 'location', {1: (0, 0, 0), 12: (0, 0, 1)}, ease='LINEAR')
    expect(len(m.of(o)) == 3, 'object keys not found')
    expect(all(k.interpolation == 'LINEAR' for c in m.of(o) for k in c.keyframe_points), 'ease was not set')


@case('stretch keeps the volume')
def _():
    rig = m.rig('rig', ARM); pb = m.pose(rig, 'upper', stretch={1: 1, 5: 1.3})
    bpy.context.scene.frame_set(5); near(pb.scale.x * pb.scale.y * pb.scale.z, 1, 1e-4, 'product of the three scales')


@case('long turns keep quaternion keys on one side')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 8: (0, 0, 110), 16: (0, 0, 220), 24: (0, 0, 330), 26: (0, 0, 360)})
    expect(not rc.motion_notes(rig, quiet=True), f'{rc.motion_notes(rig, quiet=True)}')
    bpy.context.scene.frame_set(12); z = rig.pose.bones['upper'].matrix.to_3x3() @ Vector((1, 0, 0))
    near(math.degrees(math.atan2(z.y, z.x)) % 360, 165, 6, 'the turn reached at frame 12 of a spin keyed every 110 degrees')


@case('fault: keys too far apart for one turn are reported')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 12: (0, 0, 170)})
    expect(flagged(rc.motion_notes(rig, quiet=True), 'degrees between the keys'), 'a 170 degree jump between two keys went unnoticed')


@case('a closed loop is accepted and a loop with a jump is refused')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 12: (25, 0, 0), 25: (0, 0, 0)})
    expect(m.check_loop(rig, 24), 'a loop that returns to its start was refused')
    rig2 = m.rig('rig2', ARM); m.pose(rig2, 'upper', {1: (0, 0, 0), 12: (25, 0, 0), 25: (12, 0, 0)})
    expect(not m.check_loop(rig2, 24), 'a loop that ends 12 degrees from its start was accepted')


@case('a loop that eases out of its first key and into its last is not called rough')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 7: (0, 0, 30), 19: (0, 0, -30), 25: (0, 0, 0)})
    expect(m.check_loop(rig, 24), 'a loop at rest at its join was refused')


@case('a loop with a corner only at the join is refused')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)})
    for c in m.of(rig):
        for k in (c.keyframe_points[0], c.keyframe_points[-1]): k.handle_left_type = k.handle_right_type = 'VECTOR'
        c.update()
    expect(not m.check_loop(rig, 24), 'a loop that arrives at speed and leaves the other way was accepted')


@case('on_twos holds every drawing for two frames, and cycle repeats for ever')
def _():
    rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (48, 0, 0)}); m.ease(rig, 'LINEAR'); m.on_twos(rig)
    c = next(c for c in m.of(rig) if c.array_index == 1)
    expect(abs(c.evaluate(1) - c.evaluate(2)) < 1e-6 and abs(c.evaluate(3) - c.evaluate(2)) > 1e-4, 'frames 1 and 2 differ, or 2 and 3 are the same')
    rig2 = m.rig('rig2', ARM); m.pose(rig2, 'upper', {1: (0, 0, 0), 13: (30, 0, 0), 25: (0, 0, 0)}); m.cycle(rig2)
    c = next(c for c in m.of(rig2) if c.array_index == 1)
    near(c.evaluate(13 + 48), c.evaluate(13), 1e-5, 'value two loops later')


@case('follow makes the tail swing late and still close the loop')
def _():
    bones = {'body': ((0, 0, 1), (0, 0, 1.4), None), 'tail.1': ((0, 0, 1), (0, .3, 1), 'body'), 'tail.2': ((0, .3, 1), (0, .6, 1), 'tail.1')}
    rig = m.rig('rig', bones); m.pose(rig, 'body', {1: (0, 0, 0), 7: (0, 0, 30), 19: (0, 0, -30), 25: (0, 0, 0)})
    m.follow(rig, ['tail.1', 'tail.2'], loop=24)
    tail = [c for c in m.of(rig) if 'tail.2' in c.data_path]
    expect(tail and max(len(c.keyframe_points) for c in tail) >= 24, 'no keys on the tail')
    swing = max(max(k.co[1] for k in c.keyframe_points) - min(k.co[1] for k in c.keyframe_points) for c in tail if c.array_index > 0)
    expect(swing > .01, 'the tail does not swing')
    expect(m.check_loop(rig, 24), 'the swing does not close at the join')
    metric('follow: tail swing', swing)


@case('frames, strip and join give a looping picture file', needs='pillow', slow=True)
def _():
    from PIL import Image
    o, rig = limb(); m.pose(rig, 'lower', {1: (0, 0, 0), 3: (40, 0, 0), 5: (0, 0, 0)})
    s.three_point([o]); s.camera([o], size=(96, 128)); s.settings('draft')
    paths = m.frames(out('frames'), 1, 4)
    expect(len(paths) == 4 and all(os.path.exists(x) for x in paths), 'frames were not written')
    sheet = m.strip(paths, out('strip.png'), columns=4, width=96); loop = m.join(paths, out('loop.webp'), fps=12)
    im = Image.open(loop); expect(getattr(im, 'n_frames', 1) == 4, f'the loop holds {getattr(im, "n_frames", 1)} frames')
    expect(Image.open(sheet).size[0] == 4 * 96, 'the strip has the wrong width')


def _stage(keys={1: (0, 0, 0), 9: (50, 0, 0), 17: (-30, 0, 0), 25: (0, 0, 0)}, size=(96, 128)):
    o, rig = limb(); m.clip(rig, 'nod'); m.pose(rig, 'lower', keys); s.three_point([o]); s.camera([o], size=size); s.settings('draft')
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; return o, rig, sc


def _refuses(what, do, *words):
    try: do()
    except ValueError as e: expect(all(w in str(e) for w in words), f'{what}: refused in other words: {e}'); return
    expect(False, f'{what}: not refused')


@case('fault: a loop whose curves close and whose posed skeleton jumps is found: by an IK target, by a driver, and by a corner in speed')
def _():
    def leg(target):
        reset(); rig = m.rig('rig', LEG); m.ik(rig, 'shin'); e = bpy.data.objects.new('stone', None); bpy.context.scene.collection.objects.link(e); c = rig.pose.bones['shin'].constraints[0]
        c.target, c.subtarget = e, ''; m.pose(rig, 'hips', move={1: (0, 0, -.1), 13: (0, 0, -.2), 25: (0, 0, -.1)}); m.key(e, 'location', target); return rig
    rig = leg({1: (0, 0, 0), 13: (0, .15, .1), 25: (0, 0, 0)}); bpy.context.scene.frame_set(7)
    expect(m.check_loop(rig, 24, posed=True), f'a stone that returns: {m.loop_notes(rig, 24, posed=True)}'); expect(bpy.context.scene.frame_current == 7, 'the check left the scene on another frame')
    rig = leg({1: (0, 0, 0), 25: (0, .15, .1)}); expect(m.check_loop(rig, 24), 'the curves of the rig do close: this case needs them to')
    notes = m.loop_notes(rig, 24, posed=True); expect(len(notes) == 1 and 'shin' in notes[0] and 'mm at the join' in notes[0] and notes[0].severity == 'should fix', f'a foot that jumps 18 cm went unnoticed: {notes}'); expect(not m.check_loop(rig, 24, posed=True), 'check_loop says it closes')
    rig = leg({1 + k: (0, 0, .2 * math.sin(math.pi * k / 24)) for k in range(25)}); expect(m.check_loop(rig, 24), 'the curves of the rig do close')
    expect(flagged(m.loop_notes(rig, 24, posed=True), 'changes speed'), f'a foot that lands and lifts with a corner at the join went unnoticed: {m.loop_notes(rig, 24, posed=True)}')
    reset(); rig = m.rig('rig', ARM); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (20, 0, 0), 25: (0, 0, 0)}); pb = rig.pose.bones['upper']; pb.rotation_mode = 'XYZ'; pb.driver_add('rotation_euler', 1).driver.expression = 'frame * .02'
    expect(m.check_loop(rig, 24) and flagged(m.loop_notes(rig, 24, posed=True), 'jumps'), 'a bone turned by a driver that never returns went unnoticed')
    e = b.box('crate', (.4, .4, .4)); m.key(e, 'location', {1: (0, 0, 0), 12: (0, 0, .5), 25: (0, 0, 0)}); expect(m.check_loop(e, 24, posed=True), 'an object without bones that returns was refused')


@case('moments picks the first frame, the extremes, the fastest and the last, and its seam panel glows only where the loop does not close', needs='pillow', slow=True)
def _():
    from PIL import Image
    o, rig, sc = _stage(); sc.frame_set(5); held = rig.pose.bones['lower'].rotation_quaternion.copy(); size = sc.render.resolution_x, sc.render.resolution_percentage, sc.render.filepath, sc.camera
    r = m.moments(rig, dst=out('moments.png'), width=96)
    expect((r['first'], r['last']) == (1, 25) and len(r['extremes']) == 2 and abs(r['extremes'][0] - 9) <= 1 and abs(r['extremes'][1] - 17) <= 1, f'{r}'); between(r['fastest'], 11, 15, 'fastest frame (50 to -30 degrees in eight frames)')
    near(r['jump'], 0, 1e-5, 'jump of a closed loop'); near(r['changed'], 0, .002, 'share of the picture that differs at a closed seam'); expect(not r['notes'], str(r['notes']))
    expect((sc.frame_current, sc.render.resolution_x, sc.render.resolution_percentage, sc.render.filepath, sc.camera) == (5, *size) and rig.pose.bones['lower'].rotation_quaternion == held, 'the scene was not put back')
    im = Image.open(r['sheet']); expect(im.width == 96 * len({1, r['fastest'], *r['extremes'], *r['between'], *r['ground']}), f'the sheet is {im.width} wide'); expect(finding.marked(r['sheet'])['engine'] == 'CYCLES', 'the sheet has no stamp')
    m.clip(rig, 'open-loop'); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (25, 0, 0)}); sc.frame_set(25); now = rig.pose.bones['lower'].rotation_quaternion.copy()
    r = m.moments(rig, dst=out('moments_open.png'), width=96); expect(r['jump'] > .1 and r['changed'] > .01 and flagged(r['notes'], 'jumps'), f'a loop left 25 degrees open: {r}')
    r = m.moments(rig, 'nod', out('moments_nod.png'), width=96); expect(r['jump'] < 1e-5 and len(r['extremes']) == 2, f'the other clip was not the one shown: {r}')
    expect(rig.animation_data.action.name == 'open-loop' and rig.pose.bones['lower'].rotation_quaternion == now, 'the clip or the pose was not put back')
    r = m.moments(rig, 'nod', out('moments_most.png'), width=96, most=1); expect(len(r['extremes']) == 1 and r['left_out'], 'what was left out is not said')
    _refuses('a clip that is not there', lambda: m.moments(rig, 'nob', out('x.png')), 'nob', 'nod'); m.clip(rig, 'hollow'); _refuses('a clip without keys', lambda: m.moments(rig, dst=out('x.png')), 'no keys')
    m.clip(rig, 'still'); m.pose(rig, 'lower', {1: (9, 0, 0)}); _refuses('a clip of one frame', lambda: m.moments(rig, dst=out('x.png')), 'one frame')


@case('the frames that carry a walk: contacts are extremes, legs that pass are named so, a hold counts once')
def _():
    legs = {'hips': ((0, 0, 1), (0, 0, 1.2), None)}
    for k, x in (('L', .1), ('R', -.1)): legs.update({f'thigh.{k}': ((x, 0, 1), (x, -.02, .5), 'hips'), f'shin.{k}': ((x, -.02, .5), (x, 0, 0), f'thigh.{k}')})
    rig = m.rig('rig', legs)
    for k, a in (('L', 30), ('R', -30)): m.pose(rig, f'thigh.{k}', {1: (a, 0, 0), 13: (-a, 0, 0), 25: (a, 0, 0)})
    m.pose(rig, 'shin.L', {1: (0, 0, 0), 13: (0, 0, 0), 19: (-50, 0, 0), 25: (0, 0, 0)}); m.pose(rig, 'shin.R', {1: (0, 0, 0), 7: (-50, 0, 0), 13: (0, 0, 0), 25: (0, 0, 0)})
    got = {f + 1: top for f, top, _ in m._extremes(m._track(rig, 1, 25)[1])}
    expect(any(abs(f - 13) <= 1 and top for f, top in got.items()), f'the contact on frame 13 is not an extreme: {got}'); expect(any(abs(f - 7) <= 1 for f in got) and any(abs(f - 19) <= 1 for f in got), f'the passing poses are missing: {got}')
    rig2 = m.rig('rig2', ARM); m.pose(rig2, 'upper', {1: (0, 0, 0), 9: (40, 0, 0), 17: (40, 0, 0), 25: (0, 0, 0)}); got = [f + 1 for f, top, _ in m._extremes(m._track(rig2, 1, 25)[1]) if top]
    expect(len(got) == 1 and 12 <= got[0] <= 14, f'a pose held from 9 to 17 gives {got}')
    body = f.body(1.6, 6); rig3 = m.rig('rig3', body.bones); m.pose(rig3, 'head', {1: (0, 0, 0), 9: (6, 0, 0), 14: (-3, 0, 0), 25: (0, 0, 0)}); got = sorted(k + 1 for k, top, _ in m._extremes(m._track(rig3, 1, 25)[1]) if top)
    expect(len(got) == 2 and abs(got[0] - 9) <= 1 and abs(got[1] - 14) <= 1, f'a nod of the head alone, on a whole figure, gives {got}'); expect(not m._extremes(m._track(m.rig('rig4', ARM), 1, 25)[1]), 'a rig that does not move has extremes')


@case('frames takes a list of times in one batch, beside a full run, and says which frame each picture is', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(32, 48)); sc.render.fps = 30; whole = m.frames(out('batch'), 1, 2); some = m.frames(out('batch'), at=[9, 1, 9.5])
    expect([os.path.basename(p) for p in some] == ['at_0009.png', 'at_0001.png', 'at_0009.50.png'] and all(os.path.exists(p) for p in whole + some), f'{some}')
    said = [finding.marked(p) for p in some]; expect([x['frame'] for x in said] == [9, 1, 9.5] and said[0]['fps'] == 30, str(said)); expect(len({x['state'] for x in said}) == 1, 'one scene, several states')
    _refuses('a run and a list at once', lambda: m.frames(out('batch'), 1, 2, at=[1]), 'at='); _refuses('neither', lambda: m.frames(out('batch')), 'at=')


@case('fault: a sheet or a film from frames older than the last edit is refused, whatever was edited, and only then', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(32, 48)); mat = bpy.data.materials.new('skin'); o.data.materials.append(mat); rough = mat.node_tree.nodes['Principled BSDF'].inputs['Roughness']
    lamp = next(x for x in sc.objects if x.type == 'LIGHT'); c = next(c for c in m.of(rig) if c.array_index == 1); free = rig.pose.bones['upper']; paths = m.frames(out('old'), 1, 3); sheet = lambda: m.strip(paths, out('old.png'), columns=3, width=32)
    sheet(); m.join(paths, out('old.webp')); sc.frame_set(17); o.select_set(True); sc.render.resolution_percentage = 50; sc.render.filepath = 'x'; sheet()          # none of these is an edit
    g = o.vertex_groups['upper']; most = next(v.index for v in o.data.vertices if any(x.group == g.index and x.weight > .9 for x in v.groups))
    edits = {'a key': (c.keyframe_points[1].co, 'y'), 'the shape': (o.data.vertices[9].co, 'x'), 'a material': (rough, 'default_value'), 'a lamp': (lamp.data, 'energy'), 'the camera': (sc.camera.location, 'x'), 'an unkeyed bone': (free.location, 'x')}
    for what, (thing, name) in edits.items():
        was = getattr(thing, name); setattr(thing, name, was + .1); _refuses(what, sheet, 'older than the last edit', 'stale=True'); _refuses(what, lambda: m.join(paths, out('old.webp')), 'older'); setattr(thing, name, was); sheet()
    g.add([most], .3, 'REPLACE'); _refuses('weights', sheet, 'older'); g.add([most], 1, 'REPLACE')
    con = rig.pose.bones['lower'].constraints.new('LIMIT_ROTATION'); _refuses('a constraint', sheet, 'older'); m.strip(paths, out('old.png'), columns=3, width=32, stale=True); m.join(paths, out('old.webp'), stale=True)
    new = m.frames(out('new'), at=[2]); _refuses('half of them new', lambda: m.strip(paths[:1] + new + paths[2:], out('old.png'), columns=3, width=32), '2 different states')
    lamp.hide_render = False; lamp.keyframe_insert('hide_render', frame=1); lamp.hide_render = True; lamp.keyframe_insert('hide_render', frame=9); second = bpy.data.objects.new('second', bpy.data.cameras.new('second')); sc.collection.objects.link(second); second.matrix_world = sc.camera.matrix_world
    for f, cam in ((1, sc.camera), (9, second)): sc.timeline_markers.new(f'cut {f}', frame=f).camera = cam
    cut = m.frames(out('cut'), at=[2, 10]); sc.frame_set(3); m.strip(cut, out('cut.png'), columns=2, width=32)      # a lamp that goes out and a cut to another camera are part of the clip, not an edit
    paths = new; reset(); sheet()                  # an empty file holds nothing to compare them with


@case('join plays at the scene\'s own speed, three times round, in every format', needs='pillow', slow=True)
def _():
    from PIL import Image
    import subprocess
    o, rig, sc = _stage(size=(32, 48)); sc.render.fps = 30; paths = m.frames(out('pace'), 1, 8, 2); expect(len(paths) == 4, 'every second of eight frames is four')
    for name in ('look.webp', 'look.gif'):
        im = Image.open(m.join(paths, out(name), times=3)); long = 0
        for k in range(im.n_frames): im.seek(k); im.load(); long += im.info['duration']
        near(long, 1000 * 3 * 8 / 30, 11, f'milliseconds of {name}: 8 frames at 30 a second, three times')
        if name.endswith('webp'): expect(im.n_frames == 12, f'{im.n_frames} pictures, 12 expected')
    seen = {}; run, which = subprocess.run, shutil.which
    def stand_in(cmd, **k): seen.update(cmd=cmd, files=sorted(os.listdir(os.path.dirname(cmd[cmd.index('-i') + 1]))))       # no test needs ffmpeg: what it would be given is looked at instead
    subprocess.run, shutil.which = stand_in, lambda name: '/usr/bin/ffmpeg'          # with the program: without it Blender writes the MP4 itself
    try: m.join(m.frames(out('pace'), at=[1, 3]), out('look.mp4'), times=3)
    finally: subprocess.run, shutil.which = run, which
    expect(seen['files'] == [f'{k:05d}.png' for k in range(6)] and float(seen['cmd'][seen['cmd'].index('-framerate') + 1]) == 15, f'{seen}')


@case('fault: a foot that creeps too slowly for slide shows in the foot strip, in its measure and in its pictures', needs='pillow', slow=True)
def _():
    from PIL import Image
    def leg(far):
        reset(); rig = m.rig('rig', LEG); o = b.tube('leg', [(0, 0, 1), (0, -.02, .5), (0, 0, .005)], [.04, .04, .04], segments=12); m.bind_chain(o, rig, ['thigh', 'shin']); mat = bpy.data.materials.new('dark'); mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.01, .01, .01, 1); o.data.materials.append(mat)
        m.pose(rig, 'hips', move={1: (0, 0, 0), 13: (0, far, 0)}); m.ease(rig, 'LINEAR'); s.three_point([o]); s.settings('draft'); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; return rig, sc
    def middle(path, k):                                    # where the dark leg stands in a panel, in pixels from its middle
        a = np.asarray(Image.open(path).convert('L'), float)[24:90, k * 100 + 2:k * 100 + 98]; dark = a < 18; return float((dark * np.arange(96)).sum() / max(dark.sum(), 1)) - 48
    rig, sc = leg(.048); before = (sc.camera, len(bpy.data.cameras), m.state()); expect(not rc.slide(rig, ['shin'], 1, 13, quiet=True)['notes'], 'this case needs a creep that slide lets pass')
    r = m.foot_strip(rig, 'shin', out('creep.png'), 1, 13, width=100); c = r['contacts']; expect(len(c) == 1 and (c[0]['end'], c[0]['first'], c[0]['last']) == ('tail', 1, 13), str(c)); near(c[0]['drift'], .048, .001, 'drift in metres'); expect(len(r['notes']) == 1 and 'drifts 48 mm' in r['notes'][0], str(r['notes']))
    expect((sc.camera, len(bpy.data.cameras), m.state()) == before, 'the camera of the strip was left in the scene')
    per = 96 / .3; near(abs(middle(r['sheet'], 11) - middle(r['sheet'], 0)), .044 * per, 3, 'pixels the leg moved between the first panel and the twelfth')
    rig, sc = leg(0); r = m.foot_strip(rig, 'shin', out('planted.png'), 1, 13, width=100); expect(not r['notes'] and r['contacts'][0]['drift'] < 1e-4, f'a foot that stands still: {r}'); near(middle(r['sheet'], 11), middle(r['sheet'], 0), .5, 'pixels a still leg moved')
    r = m.foot_strip(rig, 'shin', out('air.png'), 1, 13, ground=-1); expect(not r['contacts'] and r['sheet'] is None and flagged(r['notes'], 'never on the ground'), str(r))


@case('moments shows the clip of the character it was asked about, alone, and leaves every value a clip keys as it was', needs='pillow', slow=True)
def _():
    o, fox, sc = _stage(size=(32, 48)); m.clip(fox, 'idle'); m.pose(fox, 'lower', {1: (0, 0, 0), 9: (40, 0, 0), 25: (0, 0, 0)})
    bear = m.rig('bear', ARM); m.clip(bear, 'idle'); m.pose(bear, 'lower', {1: (0, 0, 0), 17: (40, 0, 0), 25: (0, 0, 0)}); expect(bear.animation_data.action.name == 'idle.001', 'this case needs two clips of one name')
    r = m.moments(bear, 'idle', out('m.png'), width=32); expect([abs(f - 17) <= 1 for f in r['extremes']] == [True], f'the bear was shown with the clip of the fox: {r["extremes"]}')
    _refuses('the clip of another character', lambda: m.moments(bear, 'nod', out('m.png'), width=32), 'bear has no clip called nod', 'idle.001')
    # everything that either clip keys comes back: the place of the rig, an axis and angle, a constraint, a property
    pb = fox.pose.bones['upper']; pb.rotation_mode = 'AXIS_ANGLE'; con = pb.constraints.new('LIMIT_ROTATION'); con.name = 'lim'; fox['glow "x"'] = .25; con.influence = .5
    m.clip(fox, 'go'); m.pose(fox, 'lower', {1: (0, 0, 0), 13: (20, 0, 0), 25: (0, 0, 0)}); sc.frame_set(1)
    for f, v in ((1, 0), (25, .4)):
        fox.location.x = v; fox.keyframe_insert('location', frame=f); con.influence = v; con.keyframe_insert('influence', frame=f); fox['glow "x"'] = v; fox.keyframe_insert('["glow \\"x\\""]', frame=f)
    m.clip(fox, 'idle'); fox.location.x = 0; con.influence = .5; fox['glow "x"'] = .25; pb.rotation_axis_angle = (.2, 1, 0, 0); sc.frame_set(3); kept = lambda: (fox.location.x, con.influence, fox['glow "x"'], tuple(pb.rotation_axis_angle)); was = kept(), m.state()
    r = m.moments(fox, 'go', out('m.png'), width=32); expect((kept(), m.state()) == was, f'the look changed the scene: {was} became {kept(), m.state()}'); expect(r['jump'] > .3, 'the other clip was not shown')
    # a clip is looked at without what lies on the tracks, and with unkeyed bones at rest
    reset(); o, rig, sc = _stage({1: (0, 0, 0), 13: (60, 0, 0), 25: (0, 0, 0)}, (32, 48)); act = rig.animation_data.action; m.clip(rig, 'wave'); m.pose(rig, 'upper', {1: (0, 0, 0), 9: (15, 0, 0), 25: (0, 0, 0)})
    for tr in rig.animation_data.nla_tracks: tr.mute = False
    r = m.moments(rig, 'wave', out('m.png'), width=32); expect(len(r['extremes']) == 1 and abs(r['extremes'][0] - 9) <= 1, f'the clip on the track is mixed in: {r["extremes"]}'); expect(rig.animation_data.use_nla, 'the tracks stay silent')
    rig.animation_data.use_nla = False; m.clip(rig, 'bow'); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (10, 0, 0)}); rig.pose.bones['lower'].rotation_quaternion = (.7, .7, 0, 0)
    with m._Showing(rig, *m._find(rig, 'wave')): sc.frame_set(1); expect(tuple(rig.pose.bones['lower'].rotation_quaternion) == (1, 0, 0, 0), 'a bone without keys keeps the pose of another clip')
    expect(abs(rig.pose.bones['lower'].rotation_quaternion.x - .7) < 1e-6, 'the unkeyed pose was not put back')


@case('moments and foot_strip work in a scene that is set to write a film, and touch nothing of its output', needs='pillow', slow=True)
def _():
    import shutil
    o, rig, sc = _stage(size=(32, 48)); i = sc.render.image_settings; how = lambda: (i.media_type, i.file_format, i.color_mode, i.color_depth, sc.cycles.use_animated_seed); sc.cycles.use_animated_seed = True
    tree = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); sc.compositing_node_group = tree; file = tree.nodes.new('CompositorNodeOutputFile'); layers = tree.nodes.new('CompositorNodeRLayers'); folder = out('finals'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    file.directory = folder; file.file_name = 'final'; file.file_output_items.new('RGBA', 'picture'); tree.links.new(layers.outputs['Image'], file.inputs[0])
    def film(): i.media_type = 'VIDEO'
    def multi(): i.media_type = 'MULTI_LAYER_IMAGE'
    def exr(): i.media_type = 'IMAGE'; i.file_format = 'OPEN_EXR'; i.color_depth = '32'
    for set_so in (film, multi, exr):
        set_so(); was = how(); r = m.moments(rig, dst=out('film/new/m.png'), width=32); m.foot_strip(rig, 'root', out('film/new/f.png'), 1, 2, width=32); expect(how() == was, f'{set_so.__name__}: {was} became {how()}'); expect(os.path.exists(r['sheet']), 'no sheet')
    expect(not os.listdir(folder) and not file.mute, f'the compositor wrote {os.listdir(folder)} during a look')
    film(); paths = m.frames(out('film'), at=[1]); expect(os.path.exists(paths[0]) and finding.marked(paths[0]) and how()[0] == 'VIDEO', 'frames writes no pictures in a scene set to write a film')


@case('the seam panel says so when the loop is open without the name of a loop, when a face jumps, and when there is nothing to see', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage({1: (0, 0, 0), 13: (50, 0, 0), 25: (25, 0, 0)}, (48, 64)); said = lambda r: [(n.severity, n.seen) for n in r['notes']]
    r = m.moments(rig, dst=out('s.png'), width=48); expect(len(r['notes']) == 1 and r['notes'][0].severity == 'note' and 'if this clip repeats' in r['notes'][0] and 'mm at the join' in r['notes'][0], f'an open seam without a word: {said(r)}')
    expect(not m.moments(rig, dst=out('s.png'), width=48, loop=False)['notes'], 'a clip that does not repeat is told off')
    lamps = [x for x in sc.objects if x.type == 'LIGHT']; world = sc.world; sc.world = None
    for x in lamps: x.hide_render = True
    r = m.moments(rig, dst=out('s.png'), width=48); expect(flagged(r['notes'], 'nothing to see'), f'a black sheet passes: {said(r)}'); sc.world = world
    for x in lamps: x.hide_render = False
    turn = sc.camera.matrix_world.copy(); crate = b.box('crate', (.4, .4, .4)); crate.location = (0, 5, 0); sc.camera.location = (0, 8, 1); sc.camera.rotation_euler = (math.radians(75), 0, 0); bpy.context.view_layer.update(); side = b.box('wall', (4, .1, 4)); side.location = (0, 6, 0); crate.location = (0, 7, .2)
    sc.camera.rotation_euler = (math.radians(75), 0, math.radians(180)); r = m.moments(rig, dst=out('s.png'), width=48); expect(flagged(r['notes'], 'does not see it') or flagged(r['notes'], 'nothing to see'), f'a camera that looks elsewhere: {said(r)}')
    reset(); o, rig, sc = _stage(size=(48, 64)); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='wide')
    for p in k.data: p.co.x *= 3
    rig.animation_data.action.name = 'talk-loop'
    for fr, v in ((1, 0), (25, 1)): k.value = v; k.keyframe_insert('value', frame=fr)
    r = m.moments(rig, dst=out('s.png'), width=48); expect(flagged(r['notes'], 'the picture does not') and r['notes'][0].severity == 'should fix', f'a face that jumps passes: {said(r)}')


@case('the frames of a jump are its landings, a long clip is shown to its end, and a frame that turns nowhere is not called an extreme')
def _():
    rig = m.rig('rig', LEG); path = {1: 0, 9: -.15, 13: 0, 19: .5, 25: 0, 28: -.12, 37: 0}; m.pose(rig, 'hips', move={f: (0, .02 * (f - 1), z) for f, z in path.items()})
    P = m._track(rig, 1, 37)[1]; on = m._landings(P - np.minimum(P[:, :, :, 2:3].min((1, 2, 3), keepdims=True), 0) * np.array([0, 0, 1])); expect(list(on.values()) == ['last on the ground', 'lands'] and abs(list(on)[0] + 1 - 13) <= 1 and abs(list(on)[1] + 1 - 25) <= 1, f'the ground of a jump: {on}')
    expect(any(top and f + 1 == 19 for f, top, _ in m._extremes(P)), f'the top of the jump: {m._extremes(P)}')
    reset(); rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 3: (-20, 0, 0), 46: (100, 0, 0), 49: (80, 0, 0)}); m.ease(rig, 'LINEAR'); got = {f + 1 for f, top, _ in m._extremes(m._track(rig, 1, 49)[1]) if top}; expect(got == {3, 46}, f'anticipation on 3, overshoot on 46: {got}')
    line = [(k, 1) for k in range(20)]; got = m._choose(line, 5); expect(got == [0, 5, 10, 14, 19] or (got[0] == 0 and got[-1] == 19 and len(got) == 5), f'of twenty alike, five from the whole length: {got}'); expect(m._choose([(1, 1), (5, 9), (9, 1), (13, 1)], 2)[-1] in (5, 13) and 5 in m._choose([(1, 1), (5, 9), (9, 1), (13, 1)], 2), 'the largest was left out')


@case('what was left out of a long clip is said, a stretch is a movement, and helper bones are not looked at', needs='pillow', slow=True)
def _():
    import io, contextlib
    o, rig, sc = _stage({1 + 6 * k: ((30 if k % 2 else -30), 0, 0) for k in range(21)}, (32, 48)); said = io.StringIO()
    with contextlib.redirect_stdout(said): r = m.moments(rig, dst=out('long.png'), width=32)
    turns = [1 + 6 * k for k in range(1, 20)]; expect(len(r['extremes'] + r['between']) == 8 and len(r['extremes']) >= 6 and r['extremes'][0] < 20 and r['extremes'][-1] > 100, f'a long clip is shown only in part: {r["extremes"]}')
    expect(f'{len(r["left_out"])} more turns are left out' in said.getvalue() and {g for g in turns if not any(abs(f - g) <= 1 for f in r['extremes'])} <= {f + k for f in r['left_out'] for k in (-1, 0, 1)} and not set(r['left_out']) & {*r['extremes'], *r['between']}, f'{r["left_out"]}, {said.getvalue()}')
    c = b.box('ball', (.4, .4, .4)); m.clip(c, 'squash')
    for f, v in ((1, (1, 1, 1)), (9, (1.4, 1.4, .5)), (17, (.8, .8, 1.5)), (25, (1, 1, 1))): c.scale = v; c.keyframe_insert('scale', frame=f)
    got = [f + 1 for f, top, _ in m._extremes(m._track(c, 1, 25)[1]) if top]; expect(len(got) == 2 and abs(got[0] - 9) <= 1 and abs(got[1] - 17) <= 1, f'squash on 9, stretch on 17: {got}')
    rig = m.rig('rig9', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 13: (9, 0, 0), 25: (0, 0, 0)}); d = rig.pose.bones['lower'].driver_add('scale', 0).driver; d.expression = '1 + frame * .05'; expect(flagged(m.loop_notes(rig, 24, posed=True), 'jumps'), 'a bone that a driver makes wider and wider closes cleanly')
    rig = m.rig('rig10', ARM, helpers=['root']); expect('root' not in m._track(rig, 1, 2)[0], 'a bone that only steers is looked at')
    rig = m.rig('big', ARM); rig.location = (0, 0, 0)
    for f, x in ((1, 0), (13, 2), (25, .035)): rig.location.x = x; rig.keyframe_insert('location', frame=f)
    expect(flagged(m.loop_notes(rig, 24, posed=True), 'posed skeleton jumps 35 mm'), 'a wide swing hides a jump of 35 mm')


@case('every edit that changes the picture is a change of the scene, and what does not is none')
def _():
    o, rig, sc = _stage(size=(32, 48)); mod = o.modifiers.new('fat', 'SOLIDIFY'); rem = o.modifiers.new('re', 'REMESH'); bev = o.modifiers.new('bev', 'BEVEL'); mat = bpy.data.materials.new('skin'); o.data.materials.append(mat); tree = mat.node_tree; second = tree.nodes.new('ShaderNodeOutputMaterial')
    coll = bpy.data.collections.new('props'); sc.collection.children.link(coll); crate = b.box('crate', (.2, .2, .2)); far = bpy.data.collections.new('far'); stone = b.box('stone', (.2, .2, .2))
    for c in list(stone.users_collection): c.objects.unlink(stone)
    far.objects.link(stone); inst = bpy.data.objects.new('copy', None); inst.instance_type = 'COLLECTION'; inst.instance_collection = far; coll.objects.link(inst); sc['wind'] = 1.0; lay = bpy.context.view_layer.layer_collection.children['props']; r = sc.render
    rope = bpy.data.objects.new('rope', bpy.data.curves.new('rope', 'CURVE')); sc.collection.objects.link(rope); view = [v.identifier for v in sc.view_settings.bl_rna.properties['view_transform'].enum_items]
    edits = {'exposure': (sc.view_settings, 'exposure', 1.0), 'a modifier off for render': (mod, 'show_render', False), 'transparent film': (r, 'film_transparent', not r.film_transparent), 'frame rate': (r, 'fps', 12), 'the mode of a modifier': (rem, 'mode', 'BLOCKS' if rem.mode != 'BLOCKS' else 'SMOOTH'),
             'the width of a bevel': (bev, 'width', .3), 'holdout': (o, 'is_holdout', True), 'shadow catcher': (o, 'is_shadow_catcher', True), 'the output of a material': (second, 'is_active_output', True), 'a hidden collection': (coll, 'hide_render', True), 'an excluded one': (lay, 'exclude', True),
             'an object of an instanced collection': (stone.location, 'x', 3.0), 'its mesh': (stone.data.vertices[0].co, 'x', 3.0), 'a sharp edge': (o.data.edges[5], 'use_edge_sharp', not o.data.edges[5].use_edge_sharp), 'a flat face': (o.data.polygons[5], 'use_smooth', not o.data.polygons[5].use_smooth), 'a flat curve': (rope.data, 'dimensions', '3D' if rope.data.dimensions == '2D' else '2D')}
    code = m.state()[0]
    for what, (thing, name, v) in edits.items():
        was = getattr(thing, name); setattr(thing, name, v); expect(m.state()[0] != code, f'{what}: not noticed'); setattr(thing, name, was)
        if name == 'exclude': lay = bpy.context.view_layer.layer_collection.children['props']
        if name == 'is_active_output': next(n for n in tree.nodes if n != second and n.type == 'OUTPUT_MATERIAL').is_active_output = True
        expect(m.state()[0] == code, f'{what}: put back, and still another scene')
    sc['wind'] = 2.0; expect(m.state()[0] != code, 'a property that a driver may read: not noticed'); sc['wind'] = 1.0; expect(m.state()[0] == code, 'the property put back')
    for thing, name, v in ((sc, 'frame_current', 9), (r, 'resolution_x', 640), (sc.cycles, 'samples', 9), (o, 'show_name', True), (o, 'display_type', 'WIRE'), (second, 'location', (9, 9)), (second, 'width', 300), (mod, 'show_viewport', False), (mod, 'show_expanded', False), (o, 'hide_select', True)): setattr(thing, name, v); expect(m.state()[0] == code, f'{name} is no edit of the picture')


@case('a rewired node, a moved joint, an axis without keys, custom normals, easing, a slot, an override and a drawing are edits; controls, empties and saving are not')
def _():
    o, rig, sc = _stage(size=(32, 48)); mat = bpy.data.materials.new('skin'); o.data.materials.append(mat); tree = mat.node_tree; bsdf = tree.nodes['Principled BSDF']; red, blue = (tree.nodes.new('ShaderNodeRGB') for _ in range(2)); r = sc.render; code = lambda: m.state()[0]
    def changes(what, do):
        was = code(); do(); expect(code() != was, f'{what}: not noticed')
    wire = lambda a, b: tree.links.new(a.outputs[0], bsdf.inputs[b]); wire(red, 'Base Color'); changes('another colour wired in', lambda: wire(blue, 'Base Color')); tree.links.clear(); wire(red, 'Base Color')
    def other_socket(): tree.links.clear(); wire(red, 'Emission Color')
    changes('the same node wired elsewhere', other_socket)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.object.mode_set(mode='OBJECT')
    def edit(do): bpy.ops.object.mode_set(mode='EDIT'); do(rig.data.edit_bones['lower']); bpy.ops.object.mode_set(mode='OBJECT')
    changes('the roll of a bone', lambda: edit(lambda e: setattr(e, 'roll', e.roll + .5))); changes('a joint', lambda: edit(lambda e: setattr(e, 'tail', e.tail + type(e.tail)((.1, 0, 0)))))
    crate = b.box('crate', (.2, .2, .2)); crate.keyframe_insert('location', index=0, frame=1); sc.frame_set(1); changes('z of a thing with keys on x', lambda: setattr(crate.location, 'z', .5)); crate.location.x = 9; was = code(); crate.location.x = 3; expect(code() == was, 'the value that keys move is counted')
    changes('custom normals', lambda: crate.data.normals_split_custom_set([(0, 0, 1)] * len(crate.data.loops))); changes('other custom normals', lambda: crate.data.normals_split_custom_set([(1, 0, 0)] * len(crate.data.loops)))
    k = m.of(rig)[1].keyframe_points[1]; changes('easing', lambda: setattr(k, 'easing', 'EASE_IN')); k.interpolation = 'BACK'; changes('how far a key overshoots', lambda: setattr(k, 'back', 3))
    act = rig.animation_data.action; act.slots.new('OBJECT', 'empty'); changes('the slot of a clip', lambda: setattr(rig.animation_data, 'action_slot', act.slots[1])); rig.animation_data.action_slot = act.slots[0]
    layer = bpy.context.view_layer; changes('one material over all', lambda: setattr(layer, 'material_override', mat)); changes('that material', lambda: setattr(bsdf.inputs['Roughness'], 'default_value', .9)); layer.material_override = None
    for thing, name, v in ((r, 'use_motion_blur', True), (r, 'frame_map_new', 200), (r, 'pixel_aspect_x', 2), (sc.cycles, 'film_exposure', 3)): changes(name, lambda: setattr(thing, name, v))
    loose = bpy.data.materials.new('loose'); crate['look'] = loose; changes('a material in a custom property', lambda: setattr(loose.node_tree.nodes['Principled BSDF'].inputs['Roughness'], 'default_value', .9))
    gp = bpy.data.grease_pencils.new('line'); go = bpy.data.objects.new('line', gp); sc.collection.objects.link(go); d = gp.layers.new('ink').frames.new(1).drawing; d.add_strokes([3]); changes('a stroke', lambda: setattr(d.strokes[0].points[1], 'position', (1, 1, 1)))
    lamp = next(x for x in sc.objects if x.type == 'LIGHT'); c = lamp.data.driver_add('energy').driver; c.expression = 'frame * 10'; sc.frame_set(1); was = code(); sc.frame_set(20); expect(code() == was, 'the value that a driver moves is counted')
    # what no render shows
    was = code(); no = lambda what: expect(code() == was, f'{what} is no edit of the picture'); marker = bpy.data.objects.new('marker', None); sc.collection.objects.link(marker); no('an added empty'); second = bpy.data.objects.new('second', bpy.data.cameras.new('second')); sc.collection.objects.link(second); no('a camera nobody looks through')
    ghost = b.box('ghost', (.1, .1, .1)); ghost.hide_render = True; no('an object hidden from the render'); pb = rig.pose.bones['upper']; pb.hide = True; pb.custom_shape = ghost; pb.color.palette = 'THEME01'; rig.data.bones['upper'].color.palette = 'THEME02'; rig.data.collections.new('face').is_visible = False; no('how a control is drawn'); sc.camera.data.passepartout_alpha = .9; no('the frame round the camera')
    con = pb.constraints.new('COPY_LOCATION'); con.target = marker; con.influence = 0; was = code(); marker.location.x = 1; expect(code() != was, 'an empty that a bone follows is part of the scene')
    cut = o.modifiers.new('cut', 'BOOLEAN'); cut.object = ghost; was = code(); ghost.location.x = 1; expect(code() != was, 'a hidden object that cuts another is part of the scene')
    # a picture by its absolute path, which the first save makes relative
    from PIL import Image
    file = out('skin.png'); Image.new('RGB', (4, 4)).save(file); n = tree.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(file); was = code(); bpy.ops.wm.save_as_mainfile(filepath=out('first.blend'), relative_remap=True); n.image.filepath = '//skin.png'; expect(code() == was, 'the first save counts as an edit')


@case('frames of two clips go on one sheet, a clip of the face is a clip too, and frames of another Blender are not called edited', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(32, 48)); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='smile'); k.keyframe_insert('value', frame=1); keys = o.data.shape_keys; one = m.frames(out('one'), 1, 2)
    keys.animation_data.action = bpy.data.actions.new('other face'); k.value = .5; k.keyframe_insert('value', frame=1); m.clip(rig, 'walk'); m.pose(rig, 'lower', {1: (0, 0, 0), 25: (30, 0, 0)}); two = m.frames(out('two'), 1, 2); was = m.state()
    m.strip(one, out('s.png'), columns=2, width=32); m.strip(one + two, out('s.png'), columns=2, width=32); m.join(one + two, out('s.webp')); expect(m.state() == was and rig.animation_data.action.name == 'walk' and keys.animation_data.action.name == 'other face', 'the check changed the clips')
    o.data.vertices[0].co.x += .1; _refuses('two clips after an edit', lambda: m.strip(one + two, out('s.png'), columns=2, width=32), '2 different states', 'older than the last edit')
    said = finding.marked(two[0]); finding.mark(two[0], {**said, 'blender': '4.2.0'}); _refuses('another Blender', lambda: m.strip(two[:1], out('s.png'), columns=2, width=32), 'made in Blender 4.2.0')
    sc.render.fps, sc.render.fps_base = 30, 1.001; near(finding.marked(m.frames(out('one'), at=[1])[0])['fps'], 29.97, .001, 'frames a second'); _refuses('a start beside at', lambda: m.frames(out('one'), 5, at=[2]), 'start has nothing to say')
    for kind in ('JPEG', 'OPEN_EXR'): sc.render.image_settings.file_format = kind; p = m.frames(out(kind), 1, 1); expect(os.path.exists(p[0]) and finding.marked(p[0]) and sc.render.image_settings.file_format == kind, f'frames in a scene set to {kind}')


@case('the hit of a punch that settles by a little is an extreme, so is every pose of one who travels, and a shake is counted whole')
def _():
    rig = m.rig('rig', ARM); tops = lambda P: sorted(f + 1 for f, top, _ in m._extremes(P) if top); m.pose(rig, 'upper', {1: (0, 0, 0), 6: (8, 0, 0), 14: (-80, 0, 0), 20: (-72, 0, 0), 30: (-72, 0, 0)}); got = tops(m._track(rig, 1, 30)[1]); expect(any(abs(f - 14) <= 1 for f in got) and any(abs(f - 6) <= 1 for f in got), f'hit on 14, anticipation on 6: {got}')
    reset(); rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 7: (30, 0, 0), 19: (-40, 0, 0), 25: (0, 0, 0)})
    for speed in (0, 2, 8):
        for f in (1, 25): rig.location.y = speed * (f - 1) / 24; rig.keyframe_insert('location', frame=f)
        m.ease(rig, 'LINEAR'); got = tops(m._track(rig, 1, 25)[1]); expect(got == [7, 19], f'travelling {speed} m, extremes on 7 and 19: {got}')
    reset(); rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 5: (20, 0, 0), 7: (-20, 0, 0), 9: (20, 0, 0), 11: (-20, 0, 0), 13: (20, 0, 0), 25: (0, 0, 0)}); got = tops(m._track(rig, 1, 25)[1]); expect(set(got) >= {5, 7, 9, 11, 13}, f'a shake every second frame: {got}')
    reset(); rig = m.rig('rig', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 2: (40, 0, 0), 13: (0, 0, 0)}); got = tops(m._track(rig, 1, 13)[1]); expect(2 in got, f'a hit on the second frame: {got}')
    P = lambda z: np.array([[[[0, 0, v], [0, 0, v + 1], [0, 0, v], [0, 0, v]]] for v in z], float); got = m._landings(P([0] * 6 + [.2, .5, .7, .6] + [.4] * 6)); expect(got == {5: 'last on the ground', 10: 'lands'}, f'a jump onto a box: {got}'); got = m._landings(P([0] * 4 + [.2, .5, .7, .7, .7, .7, .5, .2] + [0] * 4)); expect(got == {3: 'last on the ground', 12: 'lands'}, f'a hold at the top is no ground: {got}')


@case('fault: a rig in edit mode, at rest or with a strip open for tweaking is refused, and a clip is as long as its own keys', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(32, 48)); look = lambda *a, **k: m.moments(rig, *a, dst=out('m.png'), width=32, **k); foot = lambda: m.foot_strip(rig, 'lower', out('f.png'), 1, 3, width=32)
    rig.data.pose_position = 'REST'
    for do in (look, foot, lambda: m.loop_notes(rig, 24, posed=True)): _refuses('at rest', do, 'rest position')
    rig.data.pose_position = 'POSE'; bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    for do in (look, foot): _refuses('in edit mode', do, 'in edit mode')
    bpy.ops.object.mode_set(mode='OBJECT'); act = rig.animation_data.action; bear = m.rig('bear', ARM); ad = bear.animation_data_create(); ad.action = act; ad.action_slot = act.slots.new('OBJECT', 'bear')
    for f, v in ((1, 0), (100, 2)): bear.location.x = v; bear.keyframe_insert('location', frame=f)
    r = look(); expect((r['first'], r['last']) == (1, 25), f'the clip of another is part of the length: {r["last"]}')
    P = m._track(rig, 1, 25)[1]; pace = max(np.linalg.norm(P[f] - P[f - 1], axis=-1).max() for f in range(1, 25)) * sc.render.fps; expect(f'{r["pace"]:.2g}' in '%.2g' % pace and abs(r['pace'] - pace) < .02 * pace and r['bone'] == 'lower', f'the fastest is {r["bone"]} at {r["pace"]:.3g}, measured {pace:.3g} m a second')
    bear.animation_data_clear(); m.clip(rig, 'go'); m.pose(rig, 'lower', {1: (0, 0, 0), 25: (9, 0, 0)}); ad = rig.animation_data; ad.action_slot = None; look('nod'); expect(ad.action.name == 'go' and ad.action_slot is None, 'a clip without a slot has one after the look'); ad.action = None
    look(); tr = ad.nla_tracks[0]; tr.mute = False; bpy.context.view_layer.update(); tr.strips[0].select = True; ad.nla_tracks.active = tr
    try: ad.use_tweak_mode = True
    except (AttributeError, RuntimeError): pass
    if ad.use_tweak_mode: _refuses('tweak mode', look, 'open for tweaking'); ad.use_tweak_mode = False
    rig = m.rig('small', {n: (tuple(.02 * x for x in h), tuple(.02 * x for x in t), p) for n, (h, t, p) in ARM.items()})
    for f, x in ((1, 0), (13, .01), (25, .0007)): rig.location.x = x; rig.keyframe_insert('location', frame=f)
    expect(flagged(m.loop_notes(rig, 24, posed=True), 'jumps 0.7 mm'), f'a jump of 0.7 mm: {m.loop_notes(rig, 24, posed=True)}')


@case('the foot strip looks at a planted foot of a travelling walk from the outside, rings it at its height, and says when the foot rests elsewhere too', needs='pillow', slow=True)
def _():
    from PIL import Image
    shoot = m._shoot; seen = []; m._shoot = lambda f, width, code, camera=None: (seen.append(camera.matrix_basis.copy()), shoot(f, width, code, camera))[1]
    try:
        for turn in (0, 20):
            reset(); bones = {'hips': ((0, 0, 1), (0, 0, 1.2), None), **{f'shin.{s_}': ((x, .02, .5), (.9 * x, 0, 0), 'hips') for s_, x in (('L', .12), ('R', -.12))}}; rig = m.rig('rig', bones); rig.rotation_euler.z = math.radians(turn); s.three_point([b.box('q', (.1, .1, .1))]); s.settings('draft'); sc = bpy.context.scene; sc.cycles.samples = 1; go = rig.rotation_euler.to_matrix() @ Vector((0, 1, 0))
            for f in (1, 13): rig.location = go * (.44 * (f - 1) / 12); rig.keyframe_insert('location', frame=f)
            m.ease(rig, 'LINEAR')
            for side, x in (('L', 1), ('R', -1)):          # the foot stays where it is while the body goes over it
                pb = rig.pose.bones[f'shin.{side}']
                for f in range(1, 14): pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, .22 - .44 * (f - 1) / 12, 0)); pb.keyframe_insert('location', frame=f)
                m.ease(rig, 'LINEAR'); seen.clear(); r = m.foot_strip(rig, pb.name, out('plant.png'), 1, 13, width=48); expect(len(r['contacts']) == 1 and r['contacts'][0]['drift'] < .002, f'the foot is not planted: {r["contacts"]}'); out_ = rig.rotation_euler.to_matrix() @ Vector((x, 0, 0)); expect(seen[0].col[2].xyz.dot(out_) > .9, f'turned by {turn}, the {side} foot is seen from {tuple(seen[0].col[2].xyz)}')
    finally: m._shoot = shoot
    # the ring is on the foot in height too
    reset(); rig = m.rig('rig', LEG); s.three_point([b.box('q', (.02, .02, .02))]); s.settings('draft'); bpy.context.scene.cycles.samples = 1; r = m.foot_strip(rig, 'shin', out('ring.png'), 1, 2, width=100); a = np.asarray(Image.open(r['sheet']).convert('RGB'), int)[:, 2:98]; ring = (a[..., 0] > 200) & (a[..., 1] > 150) & (a[..., 2] < 90); rows = np.nonzero(ring.any(1))[0]; line = np.nonzero(((a[..., 0] > 150) & (a[..., 1] < 90) & (a[..., 2] < 90)).any(1))[0]; near((rows[0] + rows[-1]) / 2, line[0] + 48 + .3 * 96 * math.cos(math.radians(15)), 3, 'row of the ring: the foot is three tenths of the panel below its middle')
    # a step up on which the foot slides, and a pole far in front that does not make the figure larger
    path = {1: (0, 0, 0), 8: (0, 0, 0), 15: (0, .1, .2), 24: (0, .3, .2)}; reset(); far = {**LEG, 'pole': ((0, -8, .5), (0, -8, .6), None)}; rig = m.rig('rig', far, helpers=['pole']); m.pose(rig, 'hips', move=path); m.ease(rig, 'LINEAR'); s.three_point([b.box('q', (.1, .1, .1))]); s.settings('draft'); bpy.context.scene.cycles.samples = 1
    r = m.foot_strip(rig, 'shin', out('step.png'), 1, 24, width=32); expect(flagged(r['notes'], 'also rests 200 mm higher'), f'a slide on a step passes: {r["notes"]}'); up = m.foot_strip(rig, 'shin', out('step.png'), 15, 24, width=32); expect(flagged(up['notes'], 'drifts 200 mm') and not flagged(up['notes'], 'also rests'), str(up['notes']))
    m.clip(rig, 'slip'); m.pose(rig, 'hips', move={1: (0, 0, 0), 9: (0, .0095, 0)}); expect(flagged(m.foot_strip(rig, 'shin', out('step.png'), 1, 9, width=32)['notes'], 'drifts'), 'a pole target makes the limits wider')
    m.clip(rig, 'swing'); m.pose(rig, 'hips', move={1: (0, 0, 0), 5: (0, 0, 0), 53: (0, .2, .12), 101: (0, .4, 0), 105: (0, .4, 0)}); expect(not flagged(m.foot_strip(rig, 'shin', out('step.png'), 1, 105, width=32)['notes'], 'also rests'), 'the top of a swing is taken for a step')


@case('a scene that is played, exported, or saved and opened again is still the same scene')
def _():
    o, rig, sc = _stage(size=(16, 24)); crate = b.box('crate', (.2, .2, .2)); crate.modifiers.new('dust', 'PARTICLE_SYSTEM'); mat = bpy.data.materials.new('skin'); crate.data.materials.append(mat)
    for f, v in ((1, 0), (25, 2)): sc.view_settings.exposure = v; sc.keyframe_insert('view_settings.exposure', frame=f); sc['wind'] = float(v); sc.keyframe_insert('["wind"]', frame=f)
    code = m.state()[0]; same = lambda what: expect(m.state()[0] == code, f'{what} counts as an edit')
    for f in (9, 25, 1): sc.frame_set(f)
    same('playing'); m.export_gltf(out('same.glb'), rig, [o]); same('an export'); file = out('same.blend'); bpy.ops.wm.save_as_mainfile(filepath=file); same('saving'); bpy.ops.wm.open_mainfile(filepath=file); same('opening the file again')


@case('frames of one clip stay good while the next clip is made, and not when the first one is changed', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(32, 48)); act = rig.animation_data.action; paths = m.frames(out('one'), 1, 2); sheet = lambda: m.strip(paths, out('one.png'), columns=2, width=32); m.clip(rig, 'walk'); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (30, 0, 0)}); sc.frame_set(20); was = m.state(); sheet(); expect(rig.animation_data.action.name == 'walk' and m.state() == was, 'the check changed the clip')
    c = m.curves(act)[1]; c.keyframe_points[1].co.y += .1; _refuses('an edit of the clip that is put away', sheet, 'older than the last edit')


@case('frames takes whole numbers however they are written, and refuses two times that would share a file', needs='pillow', slow=True)
def _():
    o, rig, sc = _stage(size=(16, 24)); paths = m.frames(out('at'), at=[9.0, np.float64(5.5), np.int64(2)]); expect([os.path.basename(p) for p in paths] == ['at_0009.png', 'at_0005.50.png', 'at_0002.png'], str(paths))
    expect(finding.marked(paths[2])['frame'] == 2 and len(m.frames(out('at'), np.int64(1), np.int64(2))) == 2, 'numbers of numpy'); _refuses('two times in one file', lambda: m.frames(out('at'), at=[1.001, 1.002]), 'at_0001.00.png')
    from PIL import Image
    sc.render.fps = 60; paths = m.frames(out('at'), 1, 9); im = Image.open(m.join(paths, out('new folder/fast.gif'))); long = []
    for k in range(im.n_frames): im.seek(k); im.load(); long.append(im.info['duration'])
    expect(min(long) >= 20 and abs(sum(long) - 150) <= 10, f'nine pictures at 60 a second as a GIF: {long} ms')


@case('fault: the foot strip keeps the foot in its panel however far it slides, rings the point it measures, and sizes itself by the figure', needs='pillow', slow=True)
def _():
    from PIL import Image
    def stand(tall=1.2, moves=None, up=False, name='walk'):
        reset(); k = tall / 1.2; bones = {n: (tuple(k * x for x in h), tuple(k * x for x in t), p) for n, (h, t, p) in LEG.items()}
        if up: bones = {n: ((h[0], h[2], -h[1]), (t[0], t[2], -t[1]), p) for n, (h, t, p) in bones.items()}
        rig = m.rig('rig', bones); rig.rotation_euler.x = math.radians(90) if up else 0; m.clip(rig, name); bpy.context.view_layer.update(); m.pose(rig, 'hips', move={f: tuple(k * x for x in v) for f, v in (moves or {1: (0, 0, 0), 13: (0, 0, 0)}).items()}); m.ease(rig, 'LINEAR')
        s.three_point([b.box('floor mark', (.1 * k, .1 * k, .1 * k))]); s.settings('draft'); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; return rig, sc
    def spots(path, k, wide=100):                         # the columns of the red line and of the yellow ring in a panel
        a = np.asarray(Image.open(path).convert('RGB'), int)[:120, k * wide + 2:(k + 1) * wide - 2]; red = (a[..., 0] > 150) & (a[..., 1] < 90) & (a[..., 2] < 90); ring = (a[..., 0] > 200) & (a[..., 1] > 150) & (a[..., 2] < 90)
        return [float(np.nonzero(x)[1].mean()) if x.any() else None for x in (red, ring)]
    rig, sc = stand(moves={1: (0, 0, 0), 13: (0, .6, 0)}); picture = lambda p: np.asarray(Image.open(p).convert('RGB'), int)[:120]; alone = picture(m.foot_strip(rig, 'shin', out('alone.png'), 1, 13, width=100)['sheet']); cut = bpy.data.objects.new('cut', bpy.data.cameras.new('cut')); sc.collection.objects.link(cut); sc.timeline_markers.new('cut', frame=1).camera = cut
    seen = []; shoot = m._shoot; m._shoot = lambda at, width, code, camera=None: (seen.append((camera.matrix_world.copy() if camera.matrix_world.translation.length else camera.matrix_basis.copy(), camera.data.ortho_scale)), shoot(at, width, code, camera))[1]
    try: r = m.foot_strip(rig, 'shin', out('far.png'), 1, 13, width=100)
    finally: m._shoot = shoot
    first, last = spots(r['sheet'], 0), spots(r['sheet'], 11); near(first[0], 48, 2, 'column of the red line'); near(first[1], 48, 2, 'column of the ring where the foot first stood'); expect(last[1] is not None and 0 < last[1] < 96, f'a foot that slides 0.6 m has left its panel: {last}'); near(last[1], 48 + seen[0][0].col[0].y * .55 / seen[0][1] * 100, 2, 'column of the ring after 0.55 m'); expect(seen[0][1] > 1.4, f'the panel is {seen[0][1]:.2f} m wide')
    expect(np.abs(picture(r['sheet']) - alone).max() < 40, 'the strip looks through the camera of a marker'); expect(sc.timeline_markers[0].camera == cut, 'the camera of the marker was not put back')
    # the camera stands on the outside: a leg on the left is seen from the left
    for x in (.3, -.3):
        reset(); bones = {'hips': ((0, 0, 1), (0, 0, 1.2), None), 'shin': ((x, 0, .5), (x, 0, 0), 'hips')}; rig = m.rig('rig', bones); s.three_point([b.box('q', (.1, .1, .1))]); s.settings('draft'); bpy.context.scene.cycles.samples = 1; at = []
        m._shoot = lambda f, width, code, camera=None: (at.append(camera.location.x), shoot(f, width, code, camera))[1]
        try: m.foot_strip(rig, 'shin', out('side.png'), 1, 2, width=48)
        finally: m._shoot = shoot
        expect(at[0] * x > .3 * abs(x), f'the leg at x = {x} is seen from x = {at[0]:.2f}')
    # a small figure steps by millimetres
    step = {1: (0, 0, 0), 13: (0, 0, 0), 19: (0, .15, .08), 25: (0, .3, 0), 37: (0, .3, 0)}
    for tall in (.12, 1.2, 12): rig, sc = stand(tall, step); r = m.foot_strip(rig, 'shin', out('small.png'), 1, 37, width=32); got = [(c['first'], c['last']) for c in r['contacts'] if c['end'] == 'tail']; expect(len(got) == 2 and abs(got[0][1] - 13) <= 1 and abs(got[1][0] - 25) <= 1 and not r['notes'], f'{tall} m tall, a good step: {got}, {r["notes"]}')
    rig, sc = stand(.12, {1: (0, 0, 0), 13: (0, .03, 0)}); expect(flagged(m.foot_strip(rig, 'shin', out('small.png'), 1, 13, width=32)['notes'], 'drifts 3 mm'), 'a small figure may slide a fortieth of its height')
    # drawn lying down and turned upright, as many imports are
    rig, sc = stand(1.2, up=True); wide = []; m._shoot = lambda f, width, code, camera=None: (wide.append(camera.data.ortho_scale), shoot(f, width, code, camera))[1]
    try: m.foot_strip(rig, 'shin', out('up.png'), 1, 3, width=48)
    finally: m._shoot = shoot
    between(wide[0], .25, .35, 'metres across a panel, for a figure of 1.2 m')
    # one contact that the join of the loop cuts in two
    path = {1: (0, 0, 0), 7: (0, .006, 0), 12: (0, 0, .2), 18: (0, -.006, 0), 25: (0, 0, 0)}
    for name, many in (('walk-loop', 1), ('walk', 2)): rig, sc = stand(1.2, path, name=name); r = m.foot_strip(rig, 'shin', out('join.png'), 1, 24, width=32); got = [(c['first'], c['last']) for c in r['contacts'] if c['end'] == 'tail']; expect(len(got) == many and bool(r['notes']) == (many == 1), f'{name}: {got} {r["notes"]}')


@case('a rigged, animated figure survives export to glTF', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    body, rig = figure(); m.pose(rig, 'upper arm.L', {1: (0, 0, 0), 12: (0, -60, 0), 25: (0, 0, 0)})
    m.clip(rig, 'wave', new=False); extra = pole('bystander')
    r = m.export_gltf(out('figure.glb'), rig); path = out('figure.glb')
    expect(r['skins'] == 1 and r['joints'] == len(rig.data.bones), f'{r["skins"]} skins with {r["joints"]} joints for {len(rig.data.bones)} bones')
    expect(r['meshes'] == 1, f'{r["meshes"]} meshes in the file: only the character should be written')
    expect(list(r['animations']) == ['wave'], f'clips: {r["animations"]}')
    near(r['animations']['wave'], 1.0, 1e-3, 'length of a clip keyed from frame 1 to 25 at 24 frames a second'); near(r['starts']['wave'], 0, 1e-4, 'start of the clip')
    expect(r['roots'] == 1, f'{r["roots"]} skeleton roots in the file')
    expect(not r['notes'], f'{r["notes"]}')
    metric('glTF export: file size', os.path.getsize(path) / 1e6, better='lower', unit='MB')


def _pictured(o, name='hide'):
    """A material that reads a small packed picture, and a UV map to place it."""
    img = bpy.data.images.new(name + '_px', 32, 32); img.pixels.foreach_set(np.tile(np.array([.8, .5, .3, 1], np.float32), 1024)); img.pack()
    mat = bpy.data.materials.new(name); t = mat.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; mat.node_tree.links.new(t.outputs['Color'], mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    o.data.materials.clear(); o.data.materials.append(mat)
    if not o.data.uv_layers: o.data.uv_layers.new(name='UVMap')
    return mat, img


def _two_clips(rig):
    m.pose(rig, 'lower', {1: (0, 0, 0), 13: (60, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False)
    m.clip(rig, 'lean'); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (0, 30, 0)})


@case('every bone of a branching rig, set off from the origin and turned, rests within a millimetre of its place after an FBX export and import')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    reset(); bones = {'hip': ((0, 0, 1), (0, 0, 1.3), None), 'chest': ((0, 0, 1.3), (0, .05, 1.7), 'hip'), 'arm.L': ((.2, 0, 1.6), (.7, .1, 1.5), 'chest'), 'arm.R': ((-.2, 0, 1.6), (-.7, .1, 1.5), 'chest'),
                      'leg.L': ((.12, 0, 1), (.15, .02, .5), 'hip'), 'shin.L': ((.15, .02, .5), (.15, 0, .05), 'leg.L')}
    rig = m.rig('Walker', bones); body = pole('body', height=1.8); m.bind(body, rig, 'hip'); rig.location = (.4, -.3, .2); rig.rotation_euler = (0, 0, math.radians(30)); bpy.context.view_layer.update()
    want = {b.name: (rig.matrix_world @ b.head_local).copy() for b in rig.data.bones}; tall = max(body.dimensions)
    for name, default in (('walker.fbx', False), ('walker_default.fbx', True)):
        path = out(name)
        if default:
            for x in bpy.context.view_layer.objects: x.select_set(x in (rig, body))
            bpy.context.view_layer.objects.active = rig; bpy.ops.export_scene.fbx(filepath=path, use_selection=True)
        else: m.export_fbx(path, rig)
        before = set(bpy.data.objects); bpy.ops.wm.fbx_import(filepath=path); new = [o for o in bpy.data.objects if o not in before]; back = next(o for o in new if o.type == 'ARMATURE'); bpy.context.view_layer.update()
        got = {b.name: back.matrix_world @ b.head_local for b in back.data.bones}; worst = max((got[n] - want[n]).length for n in want)
        expect(set(want) <= set(got), f'{name}: every bone comes back: {sorted(got)}'); metric(f'FBX {"default" if default else "export_fbx"}: furthest a bone rests from its place after export and import (mm)', worst * 1000)
        expect(worst < .001, f'{name}: a bone rests {worst * 1000:.2f} mm from where it stood')
        skin = next(o for o in new if o.type == 'MESH'); near(max(skin.dimensions), tall, .002, f'{name}: height of the skinned mesh after the round trip')
        for o in new: bpy.data.objects.remove(o)
    # which is why opening the file again in Blender proves the bones and not the scale: the default export passes this case too, with scale 100 on its rig node


@case('fault: when the FBX add-on\'s parser no longer answers as it did, fbx_report says so in one sentence and export_fbx still hands back its notes')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    from io_scene_fbx import parse_fbx
    o, rig = limb(); path = out('guarded.fbx'); real = parse_fbx.parse; m.export_fbx(path, rig); expect(os.path.exists(path), 'no file to read'); o.scale = (2, 2, 2)      # set last: nothing may refresh the scene for it
    class Other: pass
    for stand_in, word in ((lambda p: (Other(), 7400), 'no list of objects'), (lambda p: (type('E', (), {'elems': [type('C', (), {'id': b'Objects', 'elems': [type('X', (), {'id': b'Model', 'props': ()})()]})()]})(), 7400), 'Error')):
        parse_fbx.parse = stand_in
        try:
            try: rc.fbx_report(path); expect(False, 'a parser of another shape must be an error, not a wrong report')
            except RuntimeError as e: expect('not a public interface' in str(e) and bpy.app.version_string in str(e) and word in str(e), f'{e}')
            got = m.export_fbx(path, rig)
        finally: parse_fbx.parse = real
        expect(os.path.exists(path) and any('written but could not be read back' in n and 'not a public interface' in n for n in got['notes']), f'the file is written and the failure to read it is a note: {got["notes"]}')
        expect(any('scale' in n and 'not applied' in n for n in got['notes']), f'what was found before writing is still told: {got["notes"]}')
    del parse_fbx.parse
    try:
        try: rc.fbx_report(path); expect(False, 'a parser without parse() must be an error')
        except RuntimeError as e: expect('it has no parse()' in str(e), f'{e}')
    finally: parse_fbx.parse = real
    try: rc.fbx_report(out('no_such.fbx')); expect(False, 'a file that is not there')
    except FileNotFoundError: pass
    expect(rc.fbx_report(path)['bones'], 'and with the parser back, the same file reads')


@case('a rigged limb with two clips goes to FBX in metres, as triangles, with its picture inside, and comes back the same size')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    o, rig = limb(); _pictured(o); _two_clips(rig); extra = pole('bystander'); extra.select_set(True); path = out('limb.fbx')
    r = m.export_fbx(path, rig)
    expect(r['meshes'] == ['limb'] and sorted(r['bones']) == ['lower', 'root', 'upper'] and r['skins'] == 1, f'only the character is written, with its three bones and its skin: {r["meshes"]}, {r["bones"]}, {r["skins"]} skins')
    expect(sorted(r['animations']) == ['rig|bend', 'rig|lean'], f'both clips are takes, named <rig>|<action>: {r["animations"]}')
    expect(r['corners'] == [3], f'every face is a triangle in the file: {r["corners"]}'); expect(r['unit'] == 100 and not r['scaled'], f'the file counts in metres and no node carries a scale: unit {r["unit"]}, scaled {r["scaled"]}')
    expect(list(r['pictures']) == ['hide_px'] and r['pictures']['hide_px'] > 100, f'the picture is inside the file: {r["pictures"]}'); expect(not r['notes'], f'nothing to say about a clean hand-over: {r["notes"]}')
    expect(extra.select_get() and not o.select_get(), 'the selection is put back as it was')
    size = tuple(o.dimensions); reset(); bpy.ops.wm.fbx_import(filepath=path); back = bpy.data.objects['limb']; rig2 = bpy.data.objects['rig']
    expect(all(abs(a - c) < 1e-4 for a, c in zip(back.dimensions, size)) and all(abs(x - 1) < 1e-5 for x in tuple(back.scale) + tuple(rig2.scale)), f'opened again it has its size and no scale: {tuple(back.dimensions)} for {size}')
    expect(sorted(a.name for a in bpy.data.actions) == ['rig|bend', 'rig|lean'] and bpy.data.images['hide_px'].packed_file is not None and bpy.data.images['hide_px'].size[0] == 32, 'both clips and the picture come back out of the file')
    metric('FBX export: file size', os.path.getsize(path) / 1e6, better='lower', unit='MB')


@case('fault: an FBX written with Blender\'s defaults is read back and each fault in it is named')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    o, rig = limb(); mat, img = _pictured(o); bpy.data.images.remove(img)
    lost = bpy.data.images.load(out('never_saved.png'), check_existing=False) if os.path.exists(out('never_saved.png')) else bpy.data.images.new('never_saved', 8, 8)
    next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE').image = lost
    for x in bpy.context.view_layer.objects: x.select_set(True)
    bpy.context.view_layer.objects.active = rig; path = out('defaults.fbx'); bpy.ops.export_scene.fbx(filepath=path, use_selection=True)          # as the menu writes it
    r = rc.fbx_report(path)
    expect(r['unit'] == 1 and r['scaled'].get('rig', (0,))[0] == 100 and flagged(r['notes'], 'rig (100)', 'FBX Units Scale'), f'the scale the default leaves on the rig: unit {r["unit"]}, {r["scaled"]}, {r["notes"]}')
    expect(4 in r['corners'] and flagged(r['notes'], 'faces with 4', 'Triangulate'), f'quads in the file: {r["corners"]}')
    expect(any(x.endswith('_end') for x in r['bones']) and flagged(r['notes'], '*_end', 'Add Leaf Bones'), f'leaf bones: {r["bones"]}')
    expect(flagged(r['notes'], 'no animation in the file'), f'a skin and no take: {r["notes"]}')
    expect(r['pictures'] == {'never_saved': 0} and flagged(r['notes'], 'never_saved', 'not inside it'), f'a picture named and not held: {r["pictures"]}, {r["notes"]}')
    open(out('not.fbx'), 'w').write('; FBX 7.4.0 project file\n')
    try: rc.fbx_report(out('not.fbx')); expect(False, 'a text FBX must be refused')
    except ValueError as e: expect('binary' in str(e), str(e))


@case('fault: what must be put right before a hand-over is named by export_fbx: scale, inside out, a picture in memory, names, a cel material, shape keys under modifiers')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    o, rig = limb(); mat, img = _pictured(o); _two_clips(rig)
    clean = m.export_fbx(out('before.fbx'), rig); expect(not clean['notes'], f'the limb is clean before the faults are put in: {clean["notes"]}')
    rig.scale = (2, 2, 2); o.data.flip_normals(); img.unpack(method='REMOVE') if img.packed_file else None; img.pixels[0] = .1; o.name = 'Limb.001'; mat.name = 'Hide'; second = bpy.data.materials.new('hide')
    nt = second.node_tree; nt.nodes.clear(); d = nt.nodes.new('ShaderNodeBsdfDiffuse'); s2 = nt.nodes.new('ShaderNodeShaderToRGB'); e = nt.nodes.new('ShaderNodeEmission'); om = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(d.outputs[0], s2.inputs[0]); nt.links.new(s2.outputs[0], e.inputs['Color']); nt.links.new(e.outputs[0], om.inputs['Surface']); o.data.materials.append(second)
    o.shape_key_add(name='Basis'); o.shape_key_add(name='swell'); o.modifiers.new('Bevel', 'BEVEL'); bpy.context.view_layer.update()
    r = m.export_fbx(out('faulty.fbx'), rig); N = r['notes']
    for words in (('rig has a scale of 2, 2, 2', 'intake.clean'), ('Limb.001 is inside out', 'Recalculate'), ('hide_px', 'only in memory'), ('names end in a number', 'Limb.001'), ('differ only in capitals', 'Hide and hide'), ('hide: a cel material', 'plain white'), ('has shape keys', 'Bevel', 'were not written')):
        expect(flagged(N, *words), f'the hand-over must name {" / ".join(words)}: {N}')
    expect(r['shape_keys'] == 1 and r['pictures'].get('hide_px') == 0 and flagged(N, 'hide_px', 'not inside it'), f'the file keeps the shape key, and the read-back agrees that the picture is missing: {r["shape_keys"]}, {r["pictures"]}')
    # helper bones stay out, and a model without a rig is written without bones or takes
    reset(); o, rig = limb(); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); h = rig.data.edit_bones.new('ik_target'); h.head = (.5, 0, 1); h.tail = (.5, 0, 1.2); h.use_deform = False; bpy.ops.object.mode_set(mode='OBJECT')
    _pictured(o); _two_clips(rig); r = m.export_fbx(out('helper.fbx'), rig); expect(sorted(r['bones']) == ['lower', 'root', 'upper'] and not r['notes'], f'a bone that deforms nothing is left out: {r["bones"]}, {r["notes"]}')
    crate = b.box('crate', (1, 1, 1)); _pictured(crate, 'wood'); r = m.export_fbx(out('crate.fbx'), None, [crate])
    expect(r['meshes'] == ['crate'] and not r['bones'] and not r['animations'] and r['corners'] == [3] and r['pictures']['wood_px'] > 0 and not r['notes'], f'a prop without a rig: {r}')
    try: m.export_fbx(out('none.fbx')); expect(False, 'nothing to write must be an error')
    except ValueError: pass


@case('an outline kept in the mesh is not taken for a mesh turned inside out at the hand-over')
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    import bmesh
    o, rig = limb(); _pictured(o); _two_clips(rig)
    bm = bmesh.new(); bm.from_mesh(o.data); layer = bm.faces.layers.int.new('ink_shell'); new = bmesh.ops.duplicate(bm, geom=bm.faces[:])['geom']       # what toon.ink_mesh leaves: a larger copy, turned inside out, marked
    for v in [g for g in new if isinstance(g, bmesh.types.BMVert)]: v.co.x *= 1.3; v.co.y *= 1.3
    for f in [g for g in new if isinstance(g, bmesh.types.BMFace)]: f[layer] = 1; f.normal_flip()
    expect(bm.calc_volume(signed=True) < 0, 'counted with its outline the mesh has a negative volume, which is what a mesh turned inside out has'); bm.to_mesh(o.data); bm.free()
    r = m.export_fbx(out('outlined.fbx'), rig); expect(not flagged(r['notes'], 'inside out') and not flagged(r['notes'], 'opposite ways'), f'the skin is judged without its outline: {r["notes"]}')
    o.data.flip_normals(); r = m.export_fbx(out('outlined_flipped.fbx'), rig); expect(flagged(r['notes'], 'limb is inside out'), f'and a skin that really is inside out under its outline is still named: {r["notes"]}')


# ------------------------------------------------------------------ fault injection: the checker must name each of these
@case('fault: points with no weight are reported')
def _():
    o, rig = limb()
    for g in o.vertex_groups: g.remove(range(0, 40))
    expect(flagged(rc.check(rig, quiet=True), 'no weight'), 'forty unweighted points went unnoticed')


@case('fault: weights that do not add up to 1 are reported')
def _():
    o, rig = limb(); o.vertex_groups['upper'].add(range(0, 60), .3, 'REPLACE'); o.vertex_groups['lower'].add(range(0, 60), .3, 'REPLACE')
    expect(flagged(rc.check(rig, quiet=True), 'add up'), 'weights summing to 0.6 went unnoticed')


@case('fault: more than four bones on a point is reported for games')
def _():
    bones = {'b%d' % i: ((0, 0, i * .2), (0, 0, i * .2 + .2), 'b%d' % (i - 1) if i else None) for i in range(6)}
    o = pole(height=1.2); rig = m.rig('rig', bones); m.bind(o, rig, 'b0')
    for i in range(6): (o.vertex_groups.get('b%d' % i) or o.vertex_groups.new(name='b%d' % i)).add(range(len(o.data.vertices)), 1 / 6, 'REPLACE')
    expect(not flagged(rc.check(rig, quiet=True), 'four'), 'six influences were reported without game=True')
    expect(flagged(rc.check(rig, quiet=True, game=True), 'four'), 'six influences went unnoticed with game=True')


@case('fault: a mesh without an Armature modifier is reported')
def _():
    o, rig = limb(); o.modifiers.clear()
    expect(flagged(rc.check(rig, meshes=[o], quiet=True), 'no armature modifier'), 'a mesh that cannot deform went unnoticed')
    expect(flagged(rc.check(rig, quiet=True), 'no mesh is bound'), 'a rig that deforms nothing went unnoticed')


@case('fault: two Armature modifiers are reported')
def _():
    o, rig = limb(); a = o.modifiers.new('again', 'ARMATURE'); a.object = rig
    expect(flagged(rc.check(rig, quiet=True), 'twice'), 'a doubled Armature modifier went unnoticed')


@case('fault: an Armature modifier after Subdivision is reported')
def _():
    o = pole(); b.subdivide(o); rig = m.rig('rig', ARM); m.bind(o, rig, 'upper')
    o.modifiers.move(0, len(o.modifiers) - 1)
    expect([x.type for x in o.modifiers][0] == 'SUBSURF', 'the test did not reorder the modifiers')
    expect(flagged(rc.check(rig, quiet=True), 'put it first'), 'an Armature modifier below Subdivision went unnoticed')


@case('bind puts the Armature modifier above bevels and subdivision by itself')
def _():
    o = pole(); b.subdivide(o); rig = m.rig('rig', ARM); m.bind(o, rig, 'upper')
    expect(o.modifiers[0].type == 'ARMATURE', f'modifier order is {[x.type for x in o.modifiers]}')


@case('fault: a scaled mesh and a scaled armature are reported')
def _():
    o, rig = limb(); o.scale = (2, 2, 2); bpy.context.view_layer.update()
    expect(flagged(rc.check(rig, quiet=True), 'limb', 'scaled'), 'an unapplied scale on the skin went unnoticed')
    o.scale = (1, 1, 1); rig.scale = (.01, .01, .01); bpy.context.view_layer.update()
    expect(flagged(rc.check(rig, quiet=True), 'armature is scaled'), 'an armature scaled to a hundredth went unnoticed')


@case('fault: a side bone without its partner is reported')
def _():
    bones = dict(TWO_SIDES); del bones['arm.R']; rig = m.rig('rig', bones)
    expect(flagged(rc.check(rig, meshes=[], quiet=True), 'without a partner'), 'arm.L with no arm.R went unnoticed')


@case('fault: a mirrored pair with ordinary names is reported')
def _():
    rig = m.rig('rig', {'root': TWO_SIDES['root'], 'arm_a': TWO_SIDES['arm.L'], 'arm_b': TWO_SIDES['arm.R']})
    expect(flagged(rc.check(rig, meshes=[], quiet=True), 'not named as a pair'), 'a mirrored pair called arm_a and arm_b went unnoticed')
    expect(not rc.check(m.rig('good', TWO_SIDES), meshes=[], quiet=True), 'a correctly named pair was reported')


@case('fault: several roots are reported for games')
def _():
    rig = m.rig('rig', {'a': ((0, 0, 0), (0, 0, 1), None), 'c': ((1, 0, 0), (1, 0, 1), None)})
    expect(flagged(rc.check(rig, meshes=[], quiet=True, game=True), 'one root'), 'two roots went unnoticed')


@case('fault: bone rolls that differ between the sides are reported for hand animation')
def _():
    rig = m.rig('rig', TWO_SIDES); bpy.context.view_layer.objects.active = rig
    expect(not flagged(rc.check(rig, meshes=[], quiet=True, hand=True), 'roll'), 'matching rolls were reported')
    bpy.ops.object.mode_set(mode='EDIT'); rig.data.edit_bones['arm.L'].roll += math.radians(50); bpy.ops.object.mode_set(mode='OBJECT')
    expect(flagged(rc.check(rig, meshes=[], quiet=True, hand=True), 'roll'), 'a roll of 50 degrees on one side went unnoticed')


@case('fault: IK on a perfectly straight limb, with no chain length or no pole, is reported')
def _():
    rig = m.rig('rig', ARM); target = bpy.data.objects.new('target', None); bpy.context.scene.collection.objects.link(target)
    c = rig.pose.bones['lower'].constraints.new('IK'); c.target = target; c.chain_count = 2
    expect(flagged(rc.check(rig, meshes=[], quiet=True), 'straight'), 'IK on a straight limb went unnoticed')
    c.chain_count = 0
    expect(flagged(rc.check(rig, meshes=[], quiet=True), 'chain length 0'), 'IK with no chain length went unnoticed')
    bent = dict(ARM); bent['upper'] = ((0, 0, .2), (0, -.05, .6), 'root'); bent['lower'] = ((0, -.05, .6), (0, 0, 1.0), 'upper')
    rig2 = m.rig('rig2', bent); c2 = rig2.pose.bones['lower'].constraints.new('IK'); c2.target = target; c2.chain_count = 2
    expect(flagged(rc.check(rig2, meshes=[], quiet=True, hand=True), 'pole'), 'IK without a pole went unnoticed')
    expect(not flagged(rc.check(rig2, meshes=[], quiet=True), 'straight'), 'a bent limb was called straight')
    drawn = {'root': ((0, 0, 0), (0, .2, 0), None), 'thigh': ((.1, 0, 1), (.1, 0, .5), 'root'), 'shin': ((.1, 0, .5), (.1, 0, 0), 'thigh')}      # bones drawn downward
    rig3 = m.rig('rig3', drawn); c3 = rig3.pose.bones['shin'].constraints.new('IK'); c3.target = target; c3.chain_count = 2
    expect(flagged(rc.check(rig3, meshes=[], quiet=True), 'straight'), 'a straight leg drawn from the hip down went unnoticed')


@case('fault: weights leaked to the other side of the body are reported')
def _():
    o = b.box('chest', (1.2, .3, .3), at=(0, 0, .5), round=0); b.bake(o)
    bm_cuts = 8
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=bm_cuts, use_grid_fill=True); bm.to_mesh(o.data); bm.free()
    rig = m.rig('rig', TWO_SIDES); m.bind(o, rig, 'root')
    left = [v.index for v in o.data.vertices if v.co.x > .2]; right = [v.index for v in o.data.vertices if v.co.x < -.2]
    for name, ids in (('arm.L', left), ('arm.R', right)):
        g = o.vertex_groups.new(name=name); g.add(ids, 1, 'REPLACE'); o.vertex_groups['root'].remove(ids)
    expect(not rc.check(rig, quiet=True), f'a correct split was reported: {rc.check(rig, quiet=True)}')
    o.vertex_groups['arm.L'].remove(left[:30]); o.vertex_groups['arm.R'].add(left[:30], 1, 'REPLACE')
    expect(flagged(rc.check(rig, quiet=True), 'opposite side'), 'left points on the right arm bone went unnoticed')


@case('fault: a skin torn by wrong weights is caught by the bend test')
def _():
    o, rig = limb(); good = rc.stress(rig, o, quiet=True)
    expect(not good['notes'], f'a smooth joint was reported: {good}')
    for v in o.data.vertices:
        if v.index % 2: o.vertex_groups['lower'].add([v.index], 1, 'REPLACE'); o.vertex_groups['upper'].remove([v.index])
    bad = rc.stress(rig, o, quiet=True)
    expect(bad['notes'], f'every second point on the wrong bone went unnoticed: {bad}')
    metric('bend test: volume kept by a blended joint', good['volume'], better='higher')


@case('fault: a hard break at a joint loses more volume than a blended one')
def _():
    o, rig = limb(); soft = rc.stress(rig, o, bones=['lower'], degrees=90, quiet=True)
    o2 = pole('hard'); rig2 = m.rig('rig2', ARM); m.bind(o2, rig2, 'upper')
    top = [v.index for v in o2.data.vertices if v.co.z > .6]; o2.vertex_groups.new(name='lower').add(top, 1, 'REPLACE'); o2.vertex_groups['upper'].remove(top)
    hard = rc.stress(rig2, o2, bones=['lower'], degrees=90, quiet=True)
    expect(hard['stretch'] > soft['stretch'] or hard['volume'] < soft['volume'], f'a hard break ({hard}) measured no worse than a blend ({soft})')
    metric('bend test: edge growth at a blended joint, 90 degrees', soft['stretch'], better='lower')


@case('fault: keys that spin the long way, and keys that move nothing, are reported')
def _():
    rig = m.rig('rig', ARM); pb = rig.pose.bones['upper']
    for frame, q in ((1, Quaternion((1, 0, 0, 0))), (10, Quaternion((-.98, -.2, 0, 0)))):
        pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=frame)
    expect(flagged(rc.motion_notes(rig, quiet=True), 'long way'), 'a flipped quaternion key went unnoticed')
    rig2 = m.rig('rig2', ARM); m.pose(rig2, 'upper', {1: (0, 0, 0), 10: (0, 0, 0)})
    expect(flagged(rc.motion_notes(rig2, quiet=True), 'nothing moves'), 'an animation in which nothing moves went unnoticed')


@case('fault: an export that lost its skin or its animation is reported', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    o = pole(); path = out('no_skin.glb'); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB')
    expect(flagged(rc.gltf_report(path)['notes'], 'no skin'), 'a file with no skin went unnoticed')
    o2, rig = limb(); path2 = out('no_clip.glb'); bpy.ops.export_scene.gltf(filepath=path2, export_format='GLB')
    expect(flagged(rc.gltf_report(path2)['notes'], 'no animation'), 'a rigged file with no animation went unnoticed')


@case('fault: a file that needs an extension, a look that did not travel and a sun in lux are named by the read-back')
def _():
    import json
    mats = [{'name': 'skin', 'emissiveFactor': [1, 1, 1], 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}},
            {'name': 'lamp', 'emissiveFactor': [1, 1, 1], 'extensions': {'KHR_materials_emissive_strength': {'emissiveStrength': 8}}, 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}},
            {'name': 'oak', 'pbrMetallicRoughness': {'metallicFactor': 0}}, {'name': 'red', 'emissiveFactor': [.76, .1, .07], 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}},
            {'name': 'paper', 'extensions': {'KHR_materials_unlit': {}}, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1]}}, {'name': 'grey', 'pbrMetallicRoughness': {'baseColorFactor': [.5, .5, .5, 1]}},
            {'name': 'brick', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}}}, {'name': 'left over', 'emissiveFactor': [1, 1, 1], 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}}]
    doc = {'asset': {'version': '2.0'}, 'extensionsUsed': ['EXT_meshopt_compression', 'KHR_lights_punctual'], 'extensionsRequired': ['EXT_meshopt_compression'], 'materials': mats,
           'extensions': {'KHR_lights_punctual': {'lights': [{'type': 'directional', 'intensity': 68300}, {'type': 'point', 'intensity': 54}]}},
           'meshes': [{'name': 'm', 'primitives': [{'attributes': {'TEXCOORD_0': 0}, 'material': i} for i in range(7)]}]}
    path = out('look.gltf'); open(path, 'w').write(json.dumps(doc)); r = rc.gltf_report(path)
    expect(r['materials'] == {'skin': 'white glow', 'lamp': 'glow', 'oak': 'blank', 'red': 'glow', 'paper': 'unlit', 'grey': 'colour', 'brick': 'pictures'}, f'{r["materials"]}')
    expect(r['required'] == ['EXT_meshopt_compression'] and flagged(r['notes'], 'requires EXT_meshopt_compression', 'refuses the whole file'), f'{r["required"]}: {r["notes"]}')
    expect(flagged(r['notes'], 'skin arrives as a plain white glow', 'do not bake') and flagged(r['notes'], 'oak arrives plain white', 'bake_set'), f'{r["notes"]}')
    expect(not any(w in n for n in r['notes'] for w in ('lamp', 'left over', 'paper', 'grey', 'brick')), f'a lamp, an unused material and sound materials are not faults: {r["notes"]}')
    expect(r['lights'] == [{'type': 'directional', 'intensity': 68300, 'unit': 'lux', 'w_per_m2': 100.0, 'lm_per_w': 683}, {'type': 'point', 'intensity': 54, 'unit': 'candela'}] and flagged(r['notes'], 'a sun is in the file at 68,300 lux', '100 w/m2', '683 lm/w', 'no stronger'), f'{r["lights"]}: {r["notes"]}')
    for where in (-1, 1):                                   # as Blender 5.3 writes it, and a set the mesh part does not have (5.0 writes set 0 with no TEXCOORD_0)
        mats[6]['pbrMetallicRoughness']['baseColorTexture']['texCoord'] = where; open(path, 'w').write(json.dumps(doc))
        expect(flagged(rc.gltf_report(path)['notes'], 'brick has a picture and its mesh has no uv map', 'not valid gltf'), f'a picture pointed at UV map {where}, which is not there, went unnoticed')
    mats[6]['pbrMetallicRoughness']['baseColorTexture'].pop('texCoord'); open(path, 'w').write(json.dumps(doc))
    expect(not flagged(rc.gltf_report(path)['notes'], 'no uv map'), 'a picture on a part that has its UV map was reported')
    doc.pop('extensionsRequired'); doc.pop('extensions'); doc['materials'] = mats[5:6]; doc['meshes'][0]['primitives'] = doc['meshes'][0]['primitives'][:1]; open(path, 'w').write(json.dumps(doc))
    r = rc.gltf_report(path); expect(r['required'] == [] and r['lights'] == [] and not flagged(r['notes'], 'requires') and not flagged(r['notes'], 'arrives') and not flagged(r['notes'], 'sun'), f'a sound file: {r["notes"]}')


@case('fault: a file Blender compressed with Draco says so in its required list, and the read-back names it', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    import json, struct
    o, rig = limb(); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False)
    path = out('draco.glb'); bpy.ops.export_scene.gltf(filepath=path, export_draco_mesh_compression_enable=True)
    with open(path, 'rb') as fh: d = fh.read()
    doc = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]]); r = rc.gltf_report(path)          # the read-back must not stumble over a compressed file
    if 'KHR_draco_mesh_compression' in doc.get('extensionsRequired', []):
        expect(r['required'] == ['KHR_draco_mesh_compression'] and flagged(r['notes'], 'requires KHR_draco_mesh_compression', 'refuses the whole file'), f'{r["required"]}: {r["notes"]}')
        expect(r['skins'] == 1 and r['animations'], f'the rest of a compressed file must still be read: {r["skins"]} skins, clips {r["animations"]}')
        metric('a real Draco file from this Blender was read', 1)
    else:                                                   # this build of Blender has no Draco library: it writes the file uncompressed and says so in its log
        expect(r['required'] == [] and not flagged(r['notes'], 'requires'), f'no compression was written, yet: {r["required"]}, {r["notes"]}')
        metric('a real Draco file from this Blender was read', 0)


@case('export_gltf writes a sheen as faint as it is in Blender, and leaves the material as it was')
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    import json, struct
    o, rig = limb(); mat = bpy.data.materials.new('velvet'); n = mat.node_tree.nodes['Principled BSDF']; n.inputs['Sheen Weight'].default_value = .05; n.inputs['Sheen Tint'].default_value = (1, .5, .2, 1); o.data.materials.append(mat)
    m.export_gltf(out('velvet.glb'), rig, check=False)
    with open(out('velvet.glb'), 'rb') as h: d = h.read()
    got = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]])['materials'][0].get('extensions', {}).get('KHR_materials_sheen', {}).get('sheenColorFactor')
    expect(got and all(abs(a - b_) < 1e-4 for a, b_ in zip(got, (.05, .025, .01))), f'the file says {got}'); now = [*n.inputs['Sheen Tint'].default_value, n.inputs['Sheen Weight'].default_value]
    expect(all(abs(a - b_) < 1e-6 for a, b_ in zip(now, (1, .5, .2, 1, .05))), f'the material was left as {now}')
    m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False); expect(not flagged(m.export_gltf(out('velvet2.glb'), rig)['notes'], 'sheen'), 'a plain sheen is blamed')
    v = mat.node_tree.nodes.new('ShaderNodeValue'); v.outputs[0].default_value = .05; mat.node_tree.links.new(v.outputs[0], n.inputs['Sheen Weight']); expect(flagged(m.export_gltf(out('velvet3.glb'), rig)['notes'], 'sheen of velvet is wired'), 'a wired sheen goes out as a veil without a word')


@case('fault: an outline made by a modifier is not in the exported file, and the export says so', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    import json, struct
    use('blender-cel-shading'); import toon as t
    o, rig = limb(); o.data.materials.append(t.toon('skin', '#ffe0cc')); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False)
    r = m.export_gltf(out('plain_limb.glb'), rig); expect(not flagged(r['notes'], 'ink line'), f'no outline, yet: {r["notes"]}')
    expect(flagged(r['notes'], 'skin arrives as a plain white glow'), f'the cel material of an exported character went unnoticed: {r["notes"]}')
    t.ink(o, .01); r = m.export_gltf(out('ink_limb.glb'), rig)
    expect(flagged(r['notes'], 'ink line of limb is a modifier', 'ink_mesh') and not flagged(r['notes'], 'shape keys away'), f'{r["notes"]}')
    o.shape_key_add(name='Basis'); o.shape_key_add(name='fat'); r = m.export_gltf(out('ink_limb_keys.glb'), rig)
    expect(flagged(r['notes'], 'ink line of limb is a modifier', 'throw the shape keys away') and r['shape_keys'] == 1 and r['meshes'] == 1, f'{r["shape_keys"]} keys, {r["meshes"]} meshes: {r["notes"]}')
    t.ink_mesh(o, .01); path = out('ink_mesh_limb.glb'); r = m.export_gltf(path, rig)
    with open(path, 'rb') as fh: d = fh.read()
    doc = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]]); parts = doc['meshes'][0]['primitives']
    expect(not flagged(r['notes'], 'ink line') and r['meshes'] == 1 and r['shape_keys'] == 1 and r['skins'] == 1, f'{r["meshes"]} meshes, {r["shape_keys"]} keys, {r["skins"]} skins: {r["notes"]}')
    expect(len(parts) == 2 and all(len(p.get('targets', [])) == 1 and 'JOINTS_0' in p['attributes'] for p in parts) and len(doc['meshes'][0].get('weights', [])) == 1,
           f'skin and outline must be two parts of one mesh, each with the shape key and the bone weights, under one set of shape-key weights: {[(len(p.get("targets", [])), sorted(p["attributes"])) for p in parts]}')
    expect(len([n for n in doc['nodes'] if 'mesh' in n]) == 1, 'one node carries the mesh, so one skin moves skin and outline together')


@case('export_gltf writes the look file of toon meshes beside the .glb, none for others, and says when one is stale or could not be written', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-cel-shading'); import toon as t, look
    o, rig = limb(); o.data.materials.append(t.toon('skin', '#ffe0cc', shadow='#f0a9a3')); t.ink_mesh(o, .01)
    m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False)
    path, beside = out('looked.glb'), out('looked.look.json')
    if os.path.isdir(beside): os.rmdir(beside)
    if os.path.isfile(beside): os.remove(beside)
    r = m.export_gltf(path, rig); expect(r['look'] == beside and os.path.isfile(beside), f'no look file: {r["look"]}')
    d = look.load(beside); held = {x['name']: x for x in d['materials']}
    expect(held['skin']['kind'] == 'toon' and held['skin']['shadow'] == '#f0a9a3' and [x['in_mesh'] for x in d['outlines']] == [True], f'{held} {d["outlines"]}')
    expect(not [n for n in look.report(beside, path)['notes'] if n.severity == 'must fix'], f'{look.report(beside, path)["notes"]}')
    os.remove(beside); expect(m.export_gltf(path, rig, check=False) == path and os.path.isfile(beside), 'check=False must write the look file too')
    o.data.materials.clear(); o.data.materials.append(bpy.data.materials.new('plain')); o.modifiers.remove(o.modifiers['ink']) if 'ink' in o.modifiers else None
    bare, rig2 = pole('bare'), rig; m.bind_chain(bare, rig2, ['upper', 'lower'])
    r = m.export_gltf(out('no_toon.glb'), rig, [bare]); expect(r['look'] is None and not os.path.exists(out('no_toon.look.json')) and not flagged(r['notes'], 'look'), f'{r["look"]} {r["notes"]}')
    r = m.export_gltf(path, rig, [bare]); expect(r['look'] is None and flagged(r['notes'], 'looked.look.json', 'earlier export'), f'a look file left from before went unsaid: {r["notes"]}')
    bare.data.materials.append(t.toon('cel', '#ffe0cc')); os.remove(beside); os.makedirs(beside)
    r = m.export_gltf(path, rig, [bare]); expect(r['look'] is None and os.path.isfile(path) and flagged(r['notes'], 'look file was not written'), f'{r["look"]} {r["notes"]}')
    os.rmdir(beside)
    m.export_gltf(path, rig, [bare]); bare.data.materials[0].name = 'twin'
    with open(beside) as f: kept = f.read()
    with open(beside, 'w') as f: f.write('not ours')
    r = m.export_gltf(path, rig, [bare]); expect(r['look'] is None and flagged(r['notes'], 'look file was not written', 'from before', 'delete it'), f'the old file beside the new .glb went unsaid: {r["notes"]}')
    os.remove(beside)


@case('files that Blender 5.3 compressed itself (Draco, meshopt) are read back, say what they require, and are sound glTF')
def _():
    # The bpy module for Blender 5.3 has no compression library, so these four were written once by the full Blender 5.3.1 build
    # (blender.org, Linux, 29 December 2026) from the scenes of tests/test_viewers.py, and are kept as fixtures.
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'); files = {(s, k): os.path.join(here, f'blender531_{s}_{k}.glb') for s in ('ball', 'arm') for k in ('draco', 'meshopt')}
    for (scene, kind), path in files.items():
        r = rc.gltf_report(path); ext = {'draco': 'KHR_draco_mesh_compression', 'meshopt': 'EXT_meshopt_compression'}[kind]
        expect(r['required'] == [ext] and flagged(r['notes'], f'the file requires {ext.lower()}', 'refuses the whole file'), f'{scene}, {kind}: required {r["required"]}, notes {r["notes"]}')
        expect(r['meshes'] == (3 if scene == 'ball' else 1) and r['shape_keys'] == (1 if scene == 'ball' else 0) and r['skins'] == (0 if scene == 'ball' else 1), f'{scene}, {kind}: what the file holds is still read: {r}')
        expect(len(r['animations']) == 1 and .9 < list(r['animations'].values())[0] < 1.1, f'{scene}, {kind}: one clip of about a second: {r["animations"]}')
        closed = list(r['closed'].values())[0]
        if kind == 'meshopt': expect(closed is None and flagged(r['notes'], 'are compressed in this file', 'was not read'), f'{scene}: meshopt compresses the keys too, so the end pose cannot be read and the report must say so: {closed}, {r["notes"]}')
        else: expect(closed is False and not flagged(r['notes'], 'are compressed in this file'), f'{scene}: Draco leaves the keys as they are, and this clip ends away from its first pose: {closed}')
        expect(r['materials'].get('skin') == 'white glow' and r['materials'].get('ink #3a2a35') == 'glow', f'{scene}, {kind}: materials are read as from any file: {r["materials"]}')
    from harness import have
    if have('gltf-validator'): expect(gltf_problems(*files.values()) == [], f'the validator objects: {gltf_problems(*files.values())}')


@case('the files the export writes are sound glTF by the Khronos validator', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-cel-shading'); import toon as t
    o, rig = limb(); o.data.materials.append(t.toon('skin', '#ffe0cc')); o.shape_key_add(name='Basis'); o.shape_key_add(name='fat')
    m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)}); m.clip(rig, 'bend', new=False); t.ink_mesh(o, .01)
    paths = [out('valid_ink_mesh.glb'), out('valid_plain.gltf')]; m.export_gltf(paths[0], rig)
    t.ink_mesh(o, 0); m.export_gltf(paths[1], rig)
    bad = gltf_problems(*paths); expect(bad == [], f'the validator objects: {bad}')
    every = gltf_problems(*paths, allow=()); expect(every and all('NODE_SKINNED_MESH_NON_ROOT' in b for b in every), f'the one warning allowed is the skinned mesh under its armature; the validator says: {every}')
    from harness import gltf_json, gltf_allowed
    doc = gltf_json(paths[0]); skinned = [i for i, n in enumerate(doc['nodes']) if 'mesh' in n and 'skin' in n]; first = [b for b in every if b.startswith('valid_ink_mesh.glb')]
    expect(len(first) == len(skinned) == 1 and f'/nodes/{skinned[0]}:' in first[0], f'the warning is given once, at the one skinned mesh node ({skinned}): {first}')
    bone = next(i for i, n in enumerate(doc['nodes']) if 'mesh' not in n)
    expect(gltf_allowed(f'NODE_SKINNED_MESH_NON_ROOT at /nodes/{skinned[0]}: x', doc) and not gltf_allowed(f'NODE_SKINNED_MESH_NON_ROOT at /nodes/{bone}: x', doc) and not gltf_allowed('NODE_SKINNED_MESH_NON_ROOT at /meshes/0: x', doc)
           and not gltf_allowed('NODE_SKINNED_MESH_LOCAL_TRANSFORMS at /nodes/0: x', doc), 'the allowed warning must be allowed only at a skinned mesh node, and no other code with it')
    odd = out('odd.gltf'); open(odd, 'w').write('{"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "n", "bogus": 1}]}')
    expect(len(gltf_problems(odd)) == 1 and 'UNEXPECTED_PROPERTY' in gltf_problems(odd)[0], f'any other warning must be reported: {gltf_problems(odd)}')
    broken = out('broken.gltf'); open(broken, 'w').write('{"asset": {"version": "2.0"}, "meshes": [{"primitives": [{"attributes": {"POSITION": 7}}]}]}')
    expect(gltf_problems(broken), 'the validator passed a file that points at an accessor that is not there: the check proves nothing')


@case('fault: an export with Blender\'s defaults starts late and keeps the automatic clip name', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    o, rig = limb(); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (50, 0, 0), 25: (0, 0, 0)})
    path = out('defaults.glb'); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB'); notes = rc.gltf_report(path)['notes']
    expect(flagged(notes, 'do not start at time 0'), f'a clip starting at 1/24 s went unnoticed: {notes}')
    expect(flagged(notes, 'automatic names'), f'a clip called rigAction went unnoticed: {notes}')
    expect(flagged(rc.motion_notes(rig, quiet=True, game=True), 'still called'), 'the unnamed clip went unnoticed before the export')


@case('two named clips export as two animations, helper bones stay behind', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    o = pole(); rig = m.rig('rig', {**ARM, 'handle': ((.3, 0, 1), (.3, 0, 1.2), None)}, helpers=['handle'])
    m.bind_chain(o, rig, ['upper', 'lower'])
    for v in o.data.vertices:
        if not v.groups: o.vertex_groups['upper'].add([v.index], 1, 'REPLACE')
    m.clip(rig, 'idle'); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (10, 0, 0), 25: (0, 0, 0)})
    m.clip(rig, 'wave'); m.pose(rig, 'lower', {1: (0, 0, 0), 7: (60, 0, 0), 13: (0, 0, 0)})
    r = m.export_gltf(out('clips.glb'), rig)
    expect(sorted(r['animations']) == ['idle', 'wave'], f'clips in the file: {r["animations"]}')
    near(r['animations']['idle'], 1.0, 1e-3, 'length of idle'); near(r['animations']['wave'], 0.5, 1e-3, 'length of wave')
    expect(r['joints'] == 3, f'{r["joints"]} joints: the handle should stay behind and the three limb bones go')
    expect(not r['notes'], f'{r["notes"]}')


@case('the first example of the skill page, run as it is printed, exports one clip: idle, one second long', needs='pillow', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf') or not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the glTF and FBX exporters (io_scene_gltf2, io_scene_fbx)')
    import re
    with open(os.path.join(SKILLS, 'blender-character-animation', 'SKILL.md'), encoding='utf-8') as fh: page = fh.read()
    code = next(c for c in re.findall(r'```python\n(.*?)```', page, re.S) if 'import motion as m' in c)
    expect(code.index('m.clip(') < code.index('m.pose('), 'the page poses before it starts the clip')
    fig = f.body(1.6, 6); body, light = (f.retopo(fig, subdivide=k).mesh for k in (0, 1)); cage = body; bones = dict(fig.bones); parent = next(n for n in bones if n in ('hips', 'pelvis', 'spine'))
    for i in (1, 2, 3): bones[f'tail.{i}'] = ((0, .1 + .1 * i, .8), (0, .2 + .1 * i, .8), f'tail.{i - 1}' if i > 1 else parent)
    eye = b.lathe('eye', [(0, -.02), (.02, 0), (0, .02)], segments=8)
    tail = b.tube('tail', [(0, .2 + .03 * i, .8) for i in range(11)], [.03] * 11, segments=8); shirt = body.copy(); shirt.data = body.data.copy(); shirt.name = 'shirt'; bpy.context.scene.collection.objects.link(shirt)
    s.three_point([body]); s.camera([body], size=(32, 48)); s.settings('draft'); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1
    space = {'bones': bones, 'eye': eye, 'tail': tail, 'body': body, 'shirt': shirt, 'cage': cage, 'light': light}
    folder = out('page'); os.makedirs(folder, exist_ok=True)
    exec(compile(code.replace("'/tmp/", f"'{folder}/"), 'SKILL.md', 'exec'), space)
    r = rc.gltf_report(os.path.join(folder, 'fox.glb')); expect(list(r['animations']) == ['idle'], f'clips in the file: {r["animations"]}'); near(r['animations']['idle'], 1.0, 1e-3, 'length of idle')
    r = rc.fbx_report(os.path.join(folder, 'fox.fbx')); expect(r['lengths'] == {'fox|idle': 1.0}, f'takes in the FBX: {r["lengths"]}')
    expect(os.path.exists(os.path.join(folder, 'idle.webp')), 'the page writes no picture that plays')


@case('clip starts a clip and leaves the keys of every other clip alone; new=False names the poses it has; each character keeps its own')
def _():
    keys = {1: (0, 0, 0), 13: (30, 0, 0), 25: (0, 0, 0)}; span = lambda n: tuple(bpy.data.actions[n].frame_range)
    for late in (True, False):
        reset(); rig = m.rig('fox', ARM)
        if not late: m.clip(rig, 'idle')
        m.pose(rig, 'upper', keys)
        if late: m.clip(rig, 'idle', new=False)
        expect([a.name for a in bpy.data.actions] == ['idle'] and rig.animation_data.action.name == 'idle' and span('idle') == (1, 25), f'{"late" if late else "first"}: the clips are {[a.name for a in bpy.data.actions]}')
        m.clip(rig, 'wave'); expect(not m.of(rig) and rig.animation_data.action.name == 'wave', 'the second clip does not start empty')
        m.pose(rig, 'upper', {1: (0, 0, 0), 13: (9, 0, 0)}); expect(span('idle') == (1, 25) and span('wave') == (1, 13), 'the keys of the second clip went into the first')
        m.clip(rig, 'idle'); expect(rig.animation_data.action.name == 'idle' and len(bpy.data.actions) == 2, 'a clip of its own is not taken up again under its name')
    reset(); rig = m.rig('fox', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 13: (80, 0, 0), 40: (0, 0, 0)}); theirs = [tuple(k.co) for c in m.curves(bpy.data.actions['foxAction']) for k in c.keyframe_points]
    m.clip(rig, 'idle'); m.pose(rig, 'upper', keys)
    expect([tuple(k.co) for c in m.curves(bpy.data.actions['foxAction']) for k in c.keyframe_points] == theirs and span('idle') == (1, 25), 'keys that were there before the script were written over')
    reset(); made = []
    for who, far in (('fox', 25), ('owl', 49)): rig = m.rig(who, ARM); m.clip(rig, 'idle'); m.pose(rig, 'upper', {1: (0, 0, 0), 13: (30, 0, 0), far: (0, 0, 0)}); made.append(rig)
    acts = [r.animation_data.action for r in made]; expect(acts[0] != acts[1] and [tuple(a.frame_range) for a in acts] == [(1, 25), (1, 49)], f'two characters with a clip of one name share it: {[a.name for a in acts]}'); expect(acts[0].name == 'idle' and acts[1].name == 'idle.001', str(acts))
    m.clip(made[1], 'walk'); m.clip(made[1], 'idle'); expect(made[1].animation_data.action == acts[1] and len(bpy.data.actions) == 3, f'the second character cannot get back to its own idle: {[a.name for a in bpy.data.actions]}')


def heard(do):
    import contextlib, io
    said = io.StringIO()
    with contextlib.redirect_stdout(said): do()
    return said.getvalue()


@case('clip says what it did with a clip that was there, and following what it says leads to one good clip')
def _():
    keys = {1: (0, 0, 0), 13: (30, 0, 0), 25: (0, 0, 0)}; names = lambda: sorted(a.name for a in bpy.data.actions)
    rig = m.rig('fox', ARM); m.pose(rig, 'upper', keys); said = heard(lambda: m.clip(rig, 'idle')); expect('foxAction is put away' in said and 'clip(..., "idle", new=False) now' in said, f'a late clip says: {said!r}')
    m.clip(rig, 'idle', new=False); ad = rig.animation_data
    expect(names() == ['idle'] and ad.action.name == 'idle' and len(m.of(rig)) == 4 and not ad.nla_tracks, f'following the line leaves {names()}, {len(m.of(rig))} curves, {len(ad.nla_tracks)} tracks')
    m.clip(rig, 'walk'); m.clip(rig, 'jog', new=False); expect(names() == ['idle', 'jog'] and not m.of(rig), 'a clip with a name of its own was taken for an unnamed one')
    said = heard(lambda: m.clip(rig, 'idle')); expect('idle is taken up again' in said and '1 to 25' in said, f'taking up a clip with keys says: {said!r}')
    bpy.data.actions.remove(bpy.data.actions['idle']); said = heard(lambda: m.clip(rig, 'idle')); expect(not said and not m.of(rig), f'after the clip was removed: {said!r}')
    said = heard(lambda: m.clip(rig, 'jog', new=False)); expect('fox has another clip called jog' in said, f'a name the rig uses twice: {said!r}')
    owl = m.rig('owl', ARM); said = heard(lambda: m.clip(owl, 'jog')); expect('in use elsewhere' in said and 'owl_jog' in said and 'jog.' in said, f'a name another character uses: {said!r}')
    expect(not heard(lambda: m.clip(owl, 'hop')), 'a new clip with a free name is talked about')
    try: m.clip(owl, 'x' * 300); expect(False, 'a name that Blender cuts was taken')
    except ValueError as e: expect('255' in str(e), str(e))


@case('a character that is built again gets its clip under the plain name')
def _():
    for i in range(3):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        rig = m.rig('fox', ARM); said = heard(lambda: m.clip(rig, 'idle')); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (30, 0, 0)})
        expect(rig.animation_data.action.name == 'idle' and ('idle.old' in said) == (i > 0), f'build {i + 1}: {rig.animation_data.action.name}, {said!r}')


@case('a new clip starts from the rest pose on bones turned by angles too, and new=False gives a clip its slot')
def _():
    rig = m.rig('fox', ARM); pb = rig.pose.bones['upper']; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (1, 0, 0); pb.keyframe_insert('rotation_euler', frame=1); m.clip(rig, 'walk'); expect(tuple(pb.rotation_euler) == (0, 0, 0), f'left at {tuple(pb.rotation_euler)}')
    ad = rig.animation_data; ad.action = bpy.data.actions.new('bare'); expect(ad.action_slot is None, 'Blender gave the slot by itself'); m.clip(rig, 'idle', new=False); expect(ad.action.name == 'idle' and ad.action_slot is not None, 'the clip was named and has no slot')


@case('clip puts a clip that is linked from another file away, and says why it cannot be named')
def _():
    keys = {1: (0, 0, 0), 25: (30, 0, 0)}; rig = m.rig('fox', ARM); m.pose(rig, 'upper', keys); path = out('linked.blend'); bpy.data.libraries.write(path, {bpy.data.actions['foxAction']})
    reset(); rig = m.rig('fox', ARM)
    with bpy.data.libraries.load(path, link=True) as (there, here): here.actions = there.actions
    ad = rig.animation_data_create(); ad.action = bpy.data.actions['foxAction']; ad.action_slot = ad.action.slots[0]
    try: m.clip(rig, 'idle', new=False); expect(False, 'a linked clip was renamed')
    except ValueError as e: expect('linked' in str(e), str(e))
    m.clip(rig, 'idle'); expect(ad.action.name == 'idle' and ad.nla_tracks[0].strips[0].action.name == 'foxAction', 'the linked clip was not put away')
    reset(); rig = m.rig('fox', ARM); m.clip(rig, 'idle'); m.pose(rig, 'upper', keys); m.clip(rig, 'walk'); m.pose(rig, 'upper', keys); bpy.data.libraries.write(path, {bpy.data.actions['idle'], bpy.data.actions['walk']}); reset(); o, rig = limb()
    with bpy.data.libraries.load(path, link=True) as (there, here): here.actions = ['idle', 'walk']
    ad = rig.animation_data_create(); ad.action = bpy.data.actions['idle']; ad.action_slot = ad.action.slots[0]
    m.clip(rig, 'idle'); expect(ad.action.is_editable and not m.of(rig), 'a linked clip of that name was taken up, and it cannot be keyed'); m.pose(rig, 'upper', keys)
    tr = ad.nla_tracks.new(); tr.mute = True; st = tr.strips.new('walk', 1, bpy.data.actions['walk']); st.action_slot = st.action.slots[0]
    r = m.export_fbx(out('linked.fbx'), rig); expect(len(r['animations']) == 3 and not flagged(r['notes'], 'not in the file'), f'a linked clip that is in the file is missed: {r["animations"]} {r["notes"]}')


@case('names that Blender gives a clip by itself are known for what they are, and the note says how to name the clip it means')
def _():
    for n, own in (('foxAction', True), ('foxAction.001', True), ('fox.001Action', True), ('Action', True), ('idle', False), ('idle.001', False), ('Action man', False)): expect(rc._automatic(n) == own, f'{n}: {rc._automatic(n)}')
    rig = m.rig('fox.001', ARM); m.pose(rig, 'upper', {1: (0, 0, 0), 25: (30, 0, 0)}); expect(flagged(rc.motion_notes(rig, quiet=True, game=True), 'still called fox.001Action'), 'the automatic name of a numbered rig went unnoticed')


@case('fault: a clip with no length is reported by name in glTF and FBX, and a clip the FBX leaves out is missed, each with its own cause', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf') or not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the glTF and FBX exporters (io_scene_gltf2, io_scene_fbx)')
    said = lambda r, word: [n for n in r['notes'] if word in n]; bend = {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)}
    o, rig = limb(); m.clip(rig, 'bend'); m.pose(rig, 'lower', bend); m.clip(rig, 'aim'); m.pose(rig, 'lower', {7: (20, 0, 0)}); m.clip(rig, 'hold'); m.pose(rig, 'lower', {1: (20, 0, 0), 2: (20, 0, 0)}); m.clip(rig, 'hollow'); m.clip(rig, 'void')
    g = m.export_gltf(out('hollow.glb'), rig); x = m.export_fbx(out('hollow.fbx'), rig)
    bad = said(g, 'has no length: an engine'); expect(len(bad) == 1 and bad[0].severity == 'must fix' and 'hollow, void has' in bad[0], f'glTF: {g["notes"]}')
    bad = said(x, 'has no length: an engine'); expect(len(bad) == 1 and bad[0].severity == 'must fix' and 'rig|void has' in bad[0], f'FBX: {x["notes"]}')
    for r, who in ((g, 'aim'), (x, 'rig|aim')): bad = said(r, 'one pose on one key'); expect(len(bad) == 1 and bad[0].severity == 'note' and bad[0].startswith(who + ' holds'), f'a pose on one key: {r["notes"]}')
    bad = said(x, 'not in the file'); expect(len(bad) == 1 and bad[0].severity == 'must fix' and 'clip hollow is' in bad[0] and 'without keys' in bad[0], f'FBX: {x["notes"]}')
    near(x['lengths']['rig|bend'], 1.0, 1e-3, 'length of the take bend')
    reset(); o, rig = limb(); m.clip(rig, 'walk'); m.pose(rig, 'lower', bend); m.pose(rig, 'upper', bend); m.clip(rig, 'idle'); m.pose(rig, 'lower', bend)
    for c in m.curves(bpy.data.actions['walk']): c.data_path = c.data_path.replace('"upper"', '"gone"')
    bad = said(m.export_fbx(out('gone.fbx'), rig), 'not in the file'); expect(len(bad) == 1 and 'walk' in bad[0] and '"gone"' in bad[0] and 'delete' not in bad[0].lower() and 'without keys' not in bad[0], f'a clip full of keys was called empty: {bad}')
    reset(); o, rig = limb(); rig.name = 'a|b'; m.clip(rig, 'idle'); m.pose(rig, 'lower', bend); expect(not said(m.export_fbx(out('bar.fbx'), rig), 'not in the file'), 'an upright bar in the name of the rig hides its take')
    reset(); o, rig = limb(); m.clip(rig, 'late'); m.pose(rig, 'lower', {50: (20, 0, 0)}); bpy.ops.export_scene.gltf(filepath=out('late.glb'), export_format='GLB')
    expect(said(rc.gltf_report(out('late.glb')), 'late has no length'), 'one key at frame 50, written with the exporter\'s defaults, passes for a clip of two seconds')


def grin(o, act, end=25):
    if not o.data.shape_keys: o.shape_key_add(name='Basis'); o.shape_key_add(name='smile')
    k = o.data.shape_keys; k.animation_data_create().action = act
    for f, v in ((1, 0), (end, 1)): k.key_blocks['smile'].value = v; k.key_blocks['smile'].keyframe_insert('value', frame=f)
    return k


@case('fault: a clip that moves nothing or stays behind is named with its own cause: a bone that is gone, a strip without a slot, a face', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf') or not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the glTF and FBX exporters (io_scene_gltf2, io_scene_fbx)')
    bend = {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)}; said = lambda r, word: [n for n in r['notes'] if word in n]
    def two(): reset(); o, rig = limb(); m.clip(rig, 'walk'); m.pose(rig, 'upper', bend); m.pose(rig, 'lower', bend); return o, rig
    def lose(*bones):
        for c in m.curves(bpy.data.actions['walk']):
            if c.data_path.split('"')[1] in bones: c.data_path = c.data_path.replace('["', '["gone_')
    for bones, word, how in ((('upper', 'lower'), 'walk moves nothing', 'must fix'), (('upper',), 'they move nothing', 'should fix')):
        for write, name in ((m.export_gltf, 'gone.glb'), (m.export_fbx, 'gone.fbx')):
            o, rig = two(); lose(*bones); bad = said(write(out(name), rig), word); expect(len(bad) == 1 and bad[0].severity == how and 'gone_upper' in bad[0], f'{name}, {bones} gone: {bad}')
    # the face shares the clip of the rig: only the rig's own keys count for the rig
    o, rig = two(); grin(o, bpy.data.actions['walk']); lose('upper'); m.clip(rig, 'idle'); m.pose(rig, 'lower', bend)
    bad = said(m.export_fbx(out('shared.fbx'), rig), 'clip walk is not in the file'); expect(len(bad) == 1 and 'gone_upper' in bad[0] and 'key_blocks' not in bad[0], f'the keys of the face are blamed: {bad}')
    # a strip that has lost its slot: 5.0 stops, later versions leave the clip out
    o, rig = two(); m.clip(rig, 'idle'); m.pose(rig, 'lower', bend); rig.animation_data.nla_tracks[0].strips[0].action_slot = None
    try: bad = said(m.export_gltf(out('slot.glb'), rig), 'has no slot')
    except RuntimeError as e: bad = [str(e)]
    expect(len(bad) == 1 and 'walk' in bad[0] and 'action_suitable_slots' in bad[0], f'a strip without a slot: {bad}')
    # clips of the face
    o, rig = two(); grin(o, bpy.data.actions.new('smile')); k = grin(o, bpy.data.actions.new('laugh')); old = k.animation_data.action; tr = k.animation_data.nla_tracks.new(); tr.mute = True; st = tr.strips.new('smile', 1, bpy.data.actions['smile']); st.action_slot = st.action_suitable_slots[0]
    r = m.export_gltf(out('face.glb'), rig); expect(sorted(r['animations']) == ['laugh', 'smile', 'walk'] and not said(r, 'clip'), f'{r["animations"]} {r["notes"]}')
    r = m.export_fbx(out('face.fbx'), rig); bad = said(r, 'shape keys of limb'); expect(sorted((n.severity, n.split()[2]) for n in bad) == [('must fix', 'smile'), ('note', 'laugh')], f'the clips of the face in an FBX: {r["notes"]}')
    o, rig = two(); k = grin(o, bpy.data.actions.new('aim'), 1); r = m.export_gltf(out('aim.glb'), rig); bad = said(r, 'aim'); expect(len(bad) == 1 and bad[0].severity == 'note', f'one pose of the face on one key: {r["notes"]}')


@case('an FBX of one character holds its own clips and no others, and the export leaves every clip as it was', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'fbx'): raise Skip('needs the FBX exporter (the add-on io_scene_fbx)')
    bend = {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)}; made = []
    for who in ('fox', 'owl'):
        o, rig = limb(); rig.name = who; m.clip(rig, 'idle'); m.pose(rig, 'lower', bend); m.clip(rig, who + '_aim'); m.pose(rig, 'lower', {1: (20, 0, 0)}); made.append(rig)
    a = bpy.data.actions.new('spare'); a.use_fake_user = True; ad = made[0].animation_data; was, slot = ad.action, ad.action_slot; ad.action = a; m.pose(made[0], 'lower', bend); ad.action = was; ad.action_slot = slot
    state = lambda: {a.name: [(c.data_path, c.array_index, len(c.keyframe_points)) for c in m.curves(a)] for a in bpy.data.actions}; before = state()
    r = m.export_fbx(out('fox.fbx'), made[0]); expect(sorted(r['animations']) == ['fox|fox_aim', 'fox|idle'], f'takes in the file of the fox: {r["animations"]}')
    expect(not flagged(r['notes'], 'owl') and flagged(r['notes'], 'spare fits fox but belongs to nothing'), f'{r["notes"]}'); expect(state() == before, 'the export changed a clip')
    made[0].hide_set(True); r = m.export_fbx(out('hidden.fbx'), made[0]); expect(flagged(r['notes'], 'bones were to be written') and not flagged(r['notes'], 'the clip'), f'a hidden rig: {r["notes"]}')


@case('exporting one character leaves the other character\'s clips behind', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    made = []
    for who, x in (('alice', 0), ('bob', 2)):
        o = pole(who); o.location.x = x; rig = m.rig(who + ' rig', ARM); rig.location.x = x; m.bind_chain(o, rig, ['upper', 'lower'])
        for v in o.data.vertices:
            if not v.groups: o.vertex_groups['upper'].add([v.index], 1, 'REPLACE')
        m.clip(rig, who + '_wave'); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (40, 0, 0), 25: (0, 0, 0)}); made.append(rig)
    r = m.export_gltf(out('alice.glb'), made[0])
    expect(list(r['animations']) == ['alice_wave'], f'clips in alice.glb: {list(r["animations"])}')
    expect(r['meshes'] == 1 and r['skins'] == 1, f'{r["meshes"]} meshes and {r["skins"]} skins in a file meant for one character')
    expect(r['closed']['alice_wave'], 'a clip keyed back to its first pose reads as open')


@case('fault: a clip named as a loop that stops short of its first pose is reported', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    o, rig = limb(); m.clip(rig, 'walk-loop'); m.pose(rig, 'lower', {1: (0, 0, 0), 13: (40, 0, 0), 24: (8, 0, 0)})
    r = m.export_gltf(out('short_loop.glb'), rig)
    expect(flagged(r['notes'], 'does not end on the pose'), f'a loop cut short went unnoticed: {r["notes"]}')


@case('binding twice leaves one set of groups; a bone that does not exist is refused')
def _():
    o, rig = limb(); m.bind_chain(o, rig, ['upper', 'lower']); m.bind_chain(o, rig, ['upper', 'lower'])
    expect(sorted(g.name for g in o.vertex_groups) == ['lower', 'upper'], f'groups after binding three times: {[g.name for g in o.vertex_groups]}')
    expect(len([x for x in o.modifiers if x.type == 'ARMATURE']) == 1, 'more than one Armature modifier')
    m.bind(o, rig, 'lower'); expect([g.name for g in o.vertex_groups] == ['lower'], f'bound to one bone, but groups are {[g.name for g in o.vertex_groups]}')
    other = m.rig('other', ARM); m.bind(o, other, 'upper')
    expect(o.modifiers['Armature'].object == other and o.parent == other, 'bound to a second rig, the modifier still follows the first')
    try: m.bind(o, rig, 'elbow'); expect(False, 'a bone that does not exist was accepted, leaving the mesh unweighted')
    except KeyError as e: expect('elbow' in str(e) and 'upper' in str(e), f'the message should name the bone and list the real ones: {e}')


@case('fault: weights left in groups that no bone reads are reported')
def _():
    o, rig = limb(); g = o.vertex_groups.new(name='lower.001'); g.add([0, 1, 2], 1, 'REPLACE')
    expect(flagged(rc.check(rig, quiet=True), 'no bone reads'), 'lower.001 went unnoticed')


@case('a rig moved in the same script still binds in the right place')
def _():
    o = pole(); o.location.x = 3; rig = m.rig('rig', ARM); rig.location.x = 3            # nothing has updated the scene since
    m.bind_chain(o, rig, ['upper', 'lower']); bpy.context.view_layer.update()
    near(o.matrix_world.translation.x, 3, 1e-5, 'where the mesh stands after binding')
    top = max(o.data.vertices, key=lambda v: v.co.z); w = {o.vertex_groups[g.group].name: g.weight for g in top.groups}
    expect(w.get('lower', 0) > .99, f'the top of the limb should follow the lower bone, it has {w}')


@case('the Armature modifier goes after Mirror and before smoothing')
def _():
    o = pole(); o.modifiers.new('Mirror', 'MIRROR'); b.subdivide(o, 1, 1); rig = m.rig('rig', ARM); m.bind(o, rig, 'upper')
    kinds = [x.type for x in o.modifiers]
    expect(kinds.index('MIRROR') < kinds.index('ARMATURE') < kinds.index('SUBSURF'), f'modifier order is {kinds}')
    expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')


@case('a mirrored mesh bound on one side moves each half with its own bone')
def _():
    o = b.lathe('arm', [(0, 0)] + [(.05, .05 * k) for k in range(11)] + [(0, .5)], segments=12); o.rotation_euler = (0, math.radians(90), 0); o.location = (.1, 0, .5)
    bpy.context.view_layer.update(); o.data.transform(o.matrix_world); o.matrix_world = Matrix(); o.modifiers.new('Mirror', 'MIRROR'); rig = m.rig('rig', TWO_SIDES); m.bind(o, rig, 'arm.L')
    expect('arm.R' in o.vertex_groups, 'no group for the mirrored side: both halves would follow arm.L')
    expect(not rc.check(rig, quiet=True), f'{rc.check(rig, quiet=True)}')
    m.pose(rig, 'arm.L', {1: (0, 0, 0), 5: (0, -60, 0)}); bpy.context.scene.frame_set(5)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    left, right = max(v.co.z for v in me.vertices if v.co.x > .2), max(v.co.z for v in me.vertices if v.co.x < -.2); ev.to_mesh_clear()
    expect(left > right + .15, f'raising the left arm raised both halves (left top {left:.2f}, right top {right:.2f})')


@case('fault: a mirrored mesh without the partner group is reported')
def _():
    o = pole(); o.modifiers.new('Mirror', 'MIRROR'); rig = m.rig('rig', TWO_SIDES); m.bind(o, rig, 'arm.L'); o.vertex_groups.remove(o.vertex_groups['arm.R'])
    expect(flagged(rc.check(rig, quiet=True), 'no vertex group for the other side'), 'a one-sided mirrored binding went unnoticed')


@case('fault: Armature before Mirror is reported')
def _():
    o, rig = limb(); o.modifiers.new('Mirror', 'MIRROR')
    expect(flagged(rc.check(rig, quiet=True), 'before Mirror'), 'an Armature modifier above Mirror went unnoticed')


@case('key works on a pose bone and on an object, and sets the easing')
def _():
    rig = m.rig('rig', ARM); pb = rig.pose.bones['upper']; m.key(pb, 'location', {1: (0, 0, 0), 9: (0, .2, 0)}, ease='LINEAR')
    c = [c for c in m.of(rig) if c.data_path.endswith('location')]
    expect(len(c) == 3 and all(k.interpolation == 'LINEAR' for x in c for k in x.keyframe_points), 'the bone\'s keys were not found or not eased')
    cube = b.box('cube', (1, 1, 1)); m.key(cube, 'location', {1: (0, 0, 0), 9: (0, 0, 1)}, ease='CONSTANT')
    expect(all(k.interpolation == 'CONSTANT' for x in m.of(cube) for k in x.keyframe_points), 'the object\'s keys were not eased')


@case('two objects on one action keep their own curves')
def _():
    a, c = b.box('a', (1, 1, 1)), b.box('c', (1, 1, 1)); m.key(a, 'location', {1: (0, 0, 0), 9: (0, 0, 1)})
    c.animation_data_create().action = a.animation_data.action
    expect(flagged(rc.motion_notes(c, quiet=True), 'no slot') or c.animation_data.action_slot is not None, 'an action without a slot went unnoticed')
    c.animation_data.action_slot = a.animation_data.action.slots.new(id_type='OBJECT', name='c'); m.key(c, 'scale', {1: (1, 1, 1), 9: (2, 2, 2)})
    expect({x.data_path for x in m.of(a)} == {'location'} and {x.data_path for x in m.of(c)} == {'scale'}, f'a reads {sorted({x.data_path for x in m.of(a)})}, c reads {sorted({x.data_path for x in m.of(c)})}')
    m.ease(c, 'LINEAR'); expect(all(k.interpolation == 'BEZIER' for x in m.of(a) for k in x.keyframe_points), 'easing one object changed the other')


LEG = {'hips': ((0, 0, 1), (0, 0, 1.2), None), 'thigh': ((0, 0, 1), (0, -.02, .5), 'hips'), 'shin': ((0, -.02, .5), (0, 0, 0), 'thigh')}


@case('ik: a planted foot stays where its handle is while the hips move')
def _():
    rig = m.rig('rig', LEG); h = m.ik(rig, 'shin', chain=2)
    expect(not rig.data.bones['shin.ik'].use_deform, 'the handle should not deform')
    expect(not flagged(rc.check(rig, meshes=[], quiet=True), 'chain length 0') and not flagged(rc.check(rig, meshes=[], quiet=True), 'straight'), f'{rc.check(rig, meshes=[], quiet=True)}')
    m.pose(rig, 'hips', move={1: (0, 0, 0), 12: (0, .15, -.2)}); bpy.context.scene.frame_set(12); bpy.context.view_layer.update()
    foot = rig.matrix_world @ rig.pose.bones['shin'].tail
    expect(foot.length < 0.002, f'the foot left the ground by {foot.length * 1000:.1f} mm')
    r = rc.slide(rig, ['shin'], 1, 12, quiet=True); expect(not r['notes'], f'{r["notes"]}')
    body, full = figure(); m.ik(full, 'shin.L'); m.ik(full, 'shin.R')
    notes = rc.check(full, quiet=True, game=True)
    expect(not notes, f'the kit\'s own IK handles were reported as faults: {notes}')
    expect(full.data.bones['shin.L.ik'].parent and full.data.bones['shin.L.ik'].parent.name == 'root', 'on a figure with a root bone the handle should travel with the root')
    metric('ik: foot drift under moving hips', foot.length * 1000, better='lower', unit='mm')


@case('ik refuses a perfectly straight limb')
def _():
    rig = m.rig('rig', {'hips': ((0, 0, 1), (0, 0, 1.2), None), 'thigh': ((0, 0, 1), (0, 0, .5), 'hips'), 'shin': ((0, 0, .5), (0, 0, 0), 'thigh')})
    try: m.ik(rig, 'shin'); expect(False, 'a straight chain was accepted')
    except ValueError as e: expect('straight' in str(e), str(e))


@case('fault: a foot that skates is reported')
def _():
    rig = m.rig('rig', LEG); m.pose(rig, 'hips', move={1: (0, 0, 0), 12: (0, .4, 0)})
    r = rc.slide(rig, ['shin'], 1, 12, quiet=True)
    expect(r['notes'] and r['bone'] == 'shin' and r['worst'] > .01, f'a foot dragged 40 cm over the ground went unnoticed: {r}')


@case('bind_auto: no point takes weight from across the body, and sums are exact')
def _():
    body, rig = figure(); me = body.mesh; names = {g.index: g.name for g in me.vertex_groups}; wide = 0.05 * 1.6; leak = 0; off = 0
    for v in me.data.vertices:
        if abs(sum(g.weight for g in v.groups) - 1) > 1e-3: off += 1
        if abs(v.co.x) > wide and sum(g.weight for g in v.groups if names[g.group].endswith('.R' if v.co.x > 0 else '.L')) > .02: leak += 1
    expect(off == 0, f'{off} points whose weights do not add up to 1')
    expect(leak == 0, f'{leak} points away from the middle follow bones of the other side')


def runner(heads=6, height=1.6):
    return m.rig('hero', runs.with_sword(f.body(height, heads).bones))


def posed(rig, frame):
    """{bone: (head, tail)} in the world on one frame."""
    bpy.context.scene.frame_set(frame); return {p.name: (rig.matrix_world @ p.head, rig.matrix_world @ p.tail) for p in rig.pose.bones}


def apart(a, c):
    """The gap between two bones, each a (head, tail)."""
    k = [i / 24 for i in range(25)]; return min((a[0].lerp(a[1], i) - c[0].lerp(c[1], j)).length for i in k for j in k)


@case('runs: every carry closes, leaves the ground twice a cycle, and plants its feet at the speed it names')
def _():
    worst = 0
    for heads in (5, 6, 7.5):
        rig = runner(heads)
        for style in runs.STYLES:
            r = runs.run(rig, style, clip=f'{style}{heads}'); n = r['frames']; what = f'{style} at {heads} heads'
            expect(not m.loop_notes(rig, n), f'{what}: {m.loop_notes(rig, n)}'); expect(not rc.motion_notes(rig, quiet=True), f'{what}: {rc.motion_notes(rig, quiet=True)}')
            expect(r['reach'] < .01, f'{what}: a limb falls {r["reach"] * 1000:.0f} mm short ({r["short"]})')
            step = r['speed'] / bpy.context.scene.render.fps; ball = {s: [posed(rig, i)['toe.' + s][0] for i in range(1, n + 2)] for s in 'LR'}; floor = min(q.z for v in ball.values() for q in v)
            air = [i for i in range(n) if all(v[i].z > floor + .012 for v in ball.values())]; expect(len(air) >= 2, f'{what}: in the air on frames {air}, so it is a walk')
            for v in ball.values():
                for a, c in zip(v, v[1:]):
                    if a.z < floor + .006 and c.z < floor + .006: worst = max(worst, abs((c.y - a.y) - step))
    expect(worst < .008, f'a planted foot skates {worst * 1000:.1f} mm a frame when the body moves at the speed run() gives'); metric('runs: planted foot against the ground', worst * 1000, better='lower', unit='mm a frame')


@case('runs: a drawn sword stays low behind the hip, off the ground and clear of the legs')
def _():
    for hand, sign in (('R', -1), ('L', 1)):
        rig = m.rig('hero', runs.with_sword(f.body(1.6, 6).bones, side='L' if hand == 'R' else 'R')); r = runs.run(rig, 'trail', clip='trail' + hand, hand=hand); seat = []
        for i in range(1, r['frames'] + 1):
            q = posed(rig, i); grip, tip = q['sword']; hip = q['hips'][0]
            expect(tip.z > .04, f'{hand}: the point is {tip.z * 100:.0f} cm off the ground on frame {i}'); expect(tip.z < hip.z and tip.y > hip.y and grip.x * sign > 0, f'{hand}: the blade is not low, behind and on its own side on frame {i}')
            legs = min(apart(q['sword'], q[f'{b_}.{hand}']) for b_ in ('thigh', 'shin', 'foot')); expect(legs > .05, f'{hand}: the blade comes within {legs * 100:.0f} cm of the leg bones on frame {i}')
            seat.append(q['hand.' + hand][0] - hip)
        drift = max((a - c).length for a in seat for c in seat); expect(drift < .05, f'{hand}: the sword hand wanders {drift * 100:.0f} cm against the hips: it should be locked')


@case('runs: a sheathed sword never leaves its scabbard, and the hands that hold it stay on it')
def _():
    rig = runner()
    for style in ('ready', 'travel'):
        r = runs.run(rig, style, clip=style)
        for i in range(1, r['frames'] + 1):
            q = posed(rig, i); sw, sc_ = q['sword'], q['scabbard']; line = (sc_[1] - sc_[0]).normalized()
            expect(max((sw[0] - sc_[0]).length, (sw[1] - sc_[1]).length) < 1e-4, f'{style}: sword and scabbard part on frame {i}')
            for hand in ('LR' if style == 'ready' else 'L'):
                palm = q['hand.' + hand][0].lerp(q['hand.' + hand][1], .5) - sc_[0]; off = (palm - line * palm.dot(line)).length
                expect(off < .03 and abs(palm.dot(line)) < .2, f'{style}: the {hand} hand is {off * 100:.0f} cm off the scabbard on frame {i}')
            expect((line.z > .5) if style == 'ready' else (line.z < 0), f'{style}: the scabbard points the wrong way on frame {i}')


@case('runs: the free arm goes forward with the other side\'s foot')
def _():
    rig = runner(); r = runs.run(rig, 'travel', clip='travel'); half = r['frames'] // 2; a, c = posed(rig, 1), posed(rig, 1 + half)
    expect(a['toe.L'][0].y < a['toe.R'][0].y, 'the left foot should be in front on the first frame')
    expect(a['hand.R'][0].y < c['hand.R'][0].y - .2, 'the right hand should be well forward as the left foot lands and back half a cycle later')


_BODY = {}


def sword_bones(heads=6, side='L'):
    """The bones of a figure of 1.6 m with a sword, the body built once for each number of heads: it takes seconds."""
    if heads not in _BODY: _BODY[heads] = f.body(1.6, heads).bones
    return runs.with_sword(_BODY[heads], side=side)


def run_poses(heads=6, style='trail', hand='R', **change):
    """A new rig of 1.6 m with one run on it: (rig, what run() said, the posed bones of each frame of the cycle)."""
    rig = m.rig(f'hero{len(bpy.data.objects)}', sword_bones(heads, 'L' if hand == 'R' else 'R'))
    r = runs.run(rig, style, clip=f'{style}{len(bpy.data.actions)}', hand=hand, quiet=True, **change)
    return rig, r, [posed(rig, i) for i in range(1, r['frames'] + 1)]


def along(q, bone): return (q[bone][1] - q[bone][0]).normalized()


def refused(run, *words):
    """The call stops with one sentence that holds these words, and starts no clip."""
    was = len(bpy.data.actions)
    try: run(); expect(False, f'accepted: {words}')
    except (ValueError, TypeError, KeyError) as e: expect(all(w in str(e) for w in words), f'{e}'); expect(len(bpy.data.actions) == was, f'a clip was started before it was refused: {e}')


@case('runs: knees fold forward and elbows back, the head stays up, and the trunk rises and falls')
def _():
    for style in runs.STYLES:
        rig, r, P = run_poses(style=style); height = [q['hips'][0].z for q in P]
        for i, q in enumerate(P):
            for s in 'LR':
                thigh, shin, upper, fore = (along(q, f'{b_}.{s}') for b_ in ('thigh', 'shin', 'upper arm', 'forearm'))
                expect(thigh.cross(shin).x > 0, f'{style}: the {s} knee bends backwards on frame {i + 1}')
                expect(math.degrees(thigh.angle(shin)) <= 126, f'{style}: the {s} knee folds {math.degrees(thigh.angle(shin)):.0f} degrees on frame {i + 1}')
                middle = q[f'upper arm.{s}'][0].lerp(q[f'forearm.{s}'][1], .5); elbow = q[f'forearm.{s}'][0] - middle
                expect(elbow.y > -.005 or elbow.x * (1 if s == 'L' else -1) > .05, f'{style}: the {s} elbow bends the wrong way on frame {i + 1}')
            head, chest = along(q, 'head'), along(q, 'chest')
            expect(math.degrees(head.angle(Vector((0, 0, 1)))) < math.degrees(chest.angle(Vector((0, 0, 1)))) - 5, f'{style}: the head hangs with the trunk on frame {i + 1}')
        bob = (max(height) - min(height)) / 1.6; expect(.012 < bob < .05, f'{style}: the hips rise and fall {bob:.1%} of the height')
        n = r['frames']; low = min(range(n // 2), key=lambda i: height[i]) / n; top = max(range(n // 2), key=lambda i: height[i]) / n
        expect(.08 <= low <= .27 and .34 <= top <= .5, f'{style}: lowest at phase {low:.2f} and highest at {top:.2f}: they belong mid stance and mid flight')


@case('runs: the swinging thigh does not whip forward in one frame, and the travelling run lands on a leg that is nearly under it')
def _():
    for style, most in (('trail', 34), ('ready', 31), ('travel', 26)):           # degrees a frame at 24; before the foot path was lowered 39, 46 and 34
        rig, r, P = run_poses(style=style); swing = [math.degrees(math.atan2(-along(q, 'thigh.L').y, -along(q, 'thigh.L').z)) for q in P]
        step = max(abs(a - c) for a, c in zip(swing, swing[1:] + swing[:1])); expect(step < most, f'{style}: the thigh moves {step:.0f} degrees in one frame')
        if style == 'travel':
            knee = math.degrees(along(P[0], 'thigh.L').angle(along(P[0], 'shin.L'))); expect(knee < 50, f'travel crouches: the knee is bent {knee:.0f} degrees as the foot lands')


@case('runs: the weight goes over the planted foot, the other hip drops, and the chest turns against the hips by the angle named')
def _():
    for style in runs.STYLES:
        S = runs.STYLES[style]; rig, r, P = run_poses(style=style); n = r['frames']; mid = [round(.18 * n), round(.68 * n)]
        for i, side in zip(mid, (1, -1)):                           # the left foot is down first, and left is +x
            q = P[i]; expect(q['hips'][0].x * side > .008, f'{style}: the hips are {q["hips"][0].x * 100:.1f} cm to the side on frame {i + 1}, away from the planted foot')
            drop = (q['thigh.L'][0].z - q['thigh.R'][0].z) * side; expect(drop > .002, f'{style}: the hip of the swinging leg does not drop on frame {i + 1} ({drop * 1000:.1f} mm)')
        yaw = lambda v: math.degrees(math.atan2(v.y, v.x))
        turn = max(abs(yaw(q['upper arm.L'][0] - q['upper arm.R'][0]) - yaw(q['thigh.L'][0] - q['thigh.R'][0])) for q in P)
        expect(abs(turn - S['twist']) < 1.5, f'{style}: the chest turns {turn:.1f} degrees against the hips, not {S["twist"]}')


@case('runs: the hand is on the hilt, the drawn blade swings once a cycle, and the sheathed one stays by the hip')
def _():
    for style in ('trail', 'ready'):
        rig, r, P = run_poses(style=style)
        for i, q in enumerate(P):
            guard, point = q['sword']; hilt = guard - (point - guard).normalized() * .055 * 1.6; palm = q['hand.R'][0].lerp(q['hand.R'][1], .5)
            expect((palm - hilt).length < .025, f'{style}: the sword hand is {(palm - hilt).length * 100:.0f} cm from the middle of the hilt on frame {i + 1}')
    rig, r, P = run_poses(style='trail'); steep = [math.degrees(math.atan2(along(q, 'sword').y, -along(q, 'sword').z)) for q in P]
    rises = sum(1 for a, c, d in zip(steep, steep[1:] + steep[:1], steep[2:] + steep[:2]) if c > a and c >= d)
    expect(rises == 1 and 12 < max(steep) - min(steep) < 24, f'the blade swings {rises} times a cycle, {max(steep) - min(steep):.0f} degrees in all')


@case('runs: the heel lifts before it leaves and the toes stay on the ground')
def _():
    rig, r, P = run_poses(style='trail'); at = int(runs.STYLES['trail']['stance'] * r['frames'])                                  # the last frame with the left foot down
    foot, toe = along(P[at], 'foot.L'), along(P[at], 'toe.L'); first = along(P[1], 'foot.L')
    expect(foot.z < first.z - .25, f'the heel has not lifted as the foot leaves ({foot.z:.2f} against {first.z:.2f})')
    expect(toe.z - along(P[1], 'toe.L').z > -.2, f'the toes point into the ground as the heel lifts ({toe.z:.2f})')


@case('runs: every joint stays inside what people do, in every style, for either hand, at four frame rates and leaned far over: elbows on their hinge, and no arm that whips')
def _():
    sc = bpy.context.scene
    def held(style, heads, hand, **change):
        rig, r, _P = run_poses(heads, style, hand, **change); who = f'{style} {change or ""}, {heads} heads, hand {hand}, {sc.render.fps} a second'; B, N = rig.data.bones, r['frames']; was, most = {}, 0
        past = [x for x in joints.check(rig, quiet=True) if x.severity != 'note']; expect(not past, f'{who}: {past}')
        for i in range(1, N + 2):                           # N + 1 is the first pose again, so the join is in it
            sc.frame_set(i)
            for s in ('.L', '.R'):
                a, b = ((rig.pose.bones[n + s].matrix @ B[n + s].matrix_local.inverted()).to_quaternion() for n in ('upper arm', 'forearm'))
                rest = [(B[n + s].tail_local - B[n + s].head_local).normalized() for n in ('upper arm', 'forearm')]; hinge = (a @ rest[0].cross(Vector((0, -1, 0)))).normalized()
                off = math.degrees(math.asin(max(-1, min(1, hinge.dot(b @ rest[1]))))); expect(abs(off) < 1, f'{who}: the elbow{s} stands {off:.1f} degrees off its hinge at {i}')
                q = a.inverted() @ b; wring = (math.degrees(2 * math.atan2(Vector((q.x, q.y, q.z)).dot(rest[1]), q.w)) + 180) % 360 - 180; expect(abs(wring) < 90, f'{who}: the forearm{s} is turned {wring:.0f} degrees about itself against the upper arm at {i}')
                q = rig.pose.bones['upper arm' + s].rotation_quaternion.copy(); turn = math.degrees(was[s].rotation_difference(q).angle) % 360 if s in was else 0; was[s] = q; most = max(most, min(turn, 360 - turn) * N)
        expect(most < 430, f'{who}: an upper arm turns at {most:.0f} degrees a cycle'); return [x for x in r['notes'] if 'whips' in x]      # the pumping arm of travel does 378 at most, and 416 on a chibi
    for fps, heads in ((24, 7.5), (24, 5), (12, 6), (30, 6), (60, 6), (24, 3.5)):
        sc.render.fps = fps
        for hand in 'RL':
            for style in runs.STYLES: expect(not held(style, heads, hand), f'{style} is said to whip')
    sc.render.fps = 24
    for lean in (-10, 35, 40, 60): expect(not held('travel', 6, 'R', lean=lean) and not held('travel', 7.5, 'L', lean=lean), f'travel at lean {lean} is said to whip')
    whips = lambda r: [(x.severity, x) for x in r['notes'] if 'whips' in x]
    for twist, said in ((31, False), (32, True)):           # 469 and 483 degrees a cycle: each side of the line
        r = run_poses(6, 'travel', twist=twist)[1]; expect(bool(whips(r)) == said, f'travel at twist {twist}: {r["notes"]}')
    expect(whips(r)[0][0] == 'should fix' and 'upper arm.R whips: it turns 30 degrees from frame 6 ' in whips(r)[0][1], f'{whips(r)}')
    r = run_poses(6, 'ready', roll=45)[1]; expect(any('upper arm.L' in x for _, x in whips(r)), f'the hand on the scabbard throws its elbow about: {r["notes"]}')
    sc.render.fps = 12; r = run_poses(6, 'travel', twist=40)[1]; expect(whips(r), 'an arm that turns 51 degrees in one of nine frames is not named')      # 457 a cycle: so few frames smooth the peak away
    sc.render.fps = 24; still = Quaternion(); far = Quaternion((1, 0, 0), math.radians(60)); most, at = runs._fastest([far, far, far, still]); expect(at == 2 and near_to(most, 60), f'the step over the join: {most}, {at}')


def near_to(a, b): return abs(a - b) < .1


def reaching(ahead, over=0.0, heads=6, name='ahead'):
    """A rig with the sword bones, whose arms are drawn in one line: turned `ahead` degrees from the side to the front and lifted `over` degrees from the level."""
    bones = dict(sword_bones(heads, 'L')); a, o = math.radians(ahead), math.radians(over)
    for s, k in (('.L', 1), ('.R', -1)):
        d = Vector((k * math.cos(a) * math.cos(o), -math.sin(a) * math.cos(o), math.sin(o))); at = Vector(bones['upper arm' + s][0])
        for n in ('upper arm', 'forearm', 'hand'): h, t, up = bones[n + s]; to = at + d * (Vector(t) - Vector(h)).length; bones[n + s] = (at, to, up); at = to
    return m.rig(f'{name}{len(bpy.data.objects)}', bones)


def wrung(rig, s):
    """How far the forearm is turned about its own length against the upper arm, in degrees, as the pose stands."""
    q = rig.pose.bones['forearm' + s].rotation_quaternion; a = math.degrees(2 * math.atan2(q.y, q.w)) % 360; return min(a, 360 - a)


@case('runs: arms drawn to the front fold up, and for arms drawn any way at all nothing is wrung or off its hinge in silence')
def _():
    sc = bpy.context.scene
    def look(rig, style, who):
        r = runs.run(rig, style, clip=f'{style}{len(bpy.data.actions)}', quiet=True); most = {}; past = [x for x in joints.check(rig, quiet=True) if x.severity != 'note']
        for i in range(1, r['frames'] + 2):
            sc.frame_set(i)
            for s in ('.L', '.R'): most[s] = max(most.get(s, 0), wrung(rig, s))
        expect(not past, f'{who}: {past}')
        for s in most: expect((most[s] > 90) == any(f'forearm{s} is wrung' in x for x in r['notes']), f'{who}: the forearm{s} turns {most[s]:.0f} degrees about itself, and run() says {r["notes"]}')
        return r, most
    for ahead, over in ((90, 0), (90, .00006), (89.97, 0), (90, 2), (90, -2), (92, 0), (88, 0), (92, 2), (90, 20), (90, -20), (75, 10), (105, 0)):      # 92: inward
        who = f'arms {ahead} ahead and {over} over level'; rig = reaching(ahead, over); m.clip(rig, f'bend{len(bpy.data.actions)}'); joints.bend_elbow(rig, 'L', {1: 0, 9: 70}); sc.frame_set(9)
        b = rig.pose.bones['forearm.L']; rise = (b.tail - b.head).normalized().z; expect(rise > .6, f'{who}: bend_elbow takes the forearm to {rise:.2f} of its length, not up')
        for style in runs.STYLES:
            r, most = look(rig, style, f'{style}, {who}'); expect(abs(ahead - 90) + abs(over) > 5 or max(most.values()) < 90 and not [x for x in r['notes'] if x.severity != 'note'], f'{style}, {who}: {most}, {r["notes"]}')
    said = 0
    for over in range(-90, 91, 15):                         # the whole sphere, where the finding may speak but must not be silent
        for ahead in range(-90, 270, 15) if abs(over) < 90 else (0,):
            for o in list(bpy.data.objects): bpy.data.objects.remove(o)      # every frame moves all that is in the scene
            r, most = look(reaching(ahead, over), 'travel', f'travel, arms {ahead} ahead and {over} over level'); said += max(most.values()) > 90
    expect(said > 20, f'the sweep holds only {said} wrung forearms, so it shows nothing')


@case('runs: a left hander runs as the mirror of a right hander')
def _():
    for style in runs.STYLES:
        a, ra, R = run_poses(style=style); c, rc_, L = run_poses(style=style, hand='L'); half = ra['frames'] // 2; worst = (0, '')
        for i in range(ra['frames']):
            for name, (head, tail) in R[(i + half) % ra['frames']].items():
                other = name[:-1] + ('R' if name.endswith('.L') else 'L') if name[-2:] in ('.L', '.R') else name
                for p, q in zip((head, tail), L[i][other]): worst = max(worst, ((Vector((-p.x, p.y, p.z)) - q).length, f'{name} on frame {i + 1}'))
        expect(worst[0] < .002, f'{style}: the left hander is {worst[0] * 1000:.0f} mm from the mirror image at {worst[1]}')


@case('runs: no hand, forearm or scabbard goes into a thigh or shin, on five builds')
def _():
    from mathutils.bvhtree import BVHTree
    for heads, build in ((5, {}), (6, {}), (8, {}), (6, {'limbs': 1.4}), (6, {'hips': 1.3})):
        body = f.body(1.6, heads, **build); rig = m.rig('hero', runs.with_sword(body.bones)); m.bind_auto(body.mesh, rig, [k for k in body.bones if k != 'root'])
        names = {g.index: g.name for g in body.mesh.vertex_groups}; main = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else '' for v in body.mesh.data.vertices]
        legs = {s: [list(p.vertices) for p in body.mesh.data.polygons if all(main[i] in (f'thigh.{s}', f'shin.{s}') for i in p.vertices)] for s in 'LR'}
        for style in runs.STYLES:
            r = runs.run(rig, style, clip=f'{style}{len(bpy.data.actions)}', quiet=True)
            for i in range(1, r['frames'] + 1):
                bpy.context.scene.frame_set(i); ev = body.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); points = [v.co.copy() for v in me.vertices]; ev.to_mesh_clear()
                q = posed(rig, i)
                for s in 'LR':
                    tree = BVHTree.FromPolygons(points, legs[s])
                    for bone, thick, start in (('scabbard', .027, .12), ('forearm.L', .018, 0), ('forearm.R', .018, 0), ('hand.L', .012, 0), ('hand.R', .012, 0)):
                        for j in range(13):
                            p = q[bone][0].lerp(q[bone][1], start + (1 - start) * j / 12); near_, normal, _n, gap = tree.find_nearest(p)
                            deep = thick - (gap if (p - near_).dot(normal) > 0 else -gap)
                            expect(gap > .12 or deep < .006, f'{style}, {heads} heads {build}: {bone} is {deep * 1000:.0f} mm into the {s} leg on frame {i}')
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)


@case('runs: a cycle lasts as long at any frame rate, and a scaled rig is given the speed it really has')
def _():
    sc = bpy.context.scene; rig, r, _p = run_poses()
    for fps in (30, 60, 18):
        sc.render.fps = fps; again, q, _p = run_poses()
        expect(q['frames'] == max(9, round(12 * fps / 24)), f'{fps} frames a second: {q["frames"]} frames a cycle')
        near(q['speed'], r['speed'], .01 * r['speed'], f'speed at {fps} frames a second'); expect(not q['notes'], f'{q["notes"]}')
        near(q['speed'], q['stride'] * fps / q['frames'], 1e-6, 'speed against stride')
    sc.render.fps = 24; big = m.rig('big', runs.with_sword(f.body(1.6, 6).bones)); big.scale = (2, 2, 2); q = runs.run(big, quiet=True)
    near(q['speed'], 2 * r['speed'], .01, 'speed of a rig scaled by 2'); near(q['stride'], 2 * r['stride'], .01, 'stride of a rig scaled by 2'); expect(not q['notes'], f'{q["notes"]}')
    turned = m.rig('turned', runs.with_sword(f.body(1.6, 6).bones)); turned.rotation_euler = (0, 0, 2.0); turned.location = (3, 4, 1); q = runs.run(turned, quiet=True)
    near(q['speed'], r['speed'], .01, 'speed of a turned and moved rig'); expect(not q['notes'], f'{q["notes"]}')


@case('runs: a planted foot stays put between the frames too, and a shorter run in the same clip leaves no old keys behind')
def _():
    sc = bpy.context.scene
    for style in runs.STYLES:
        rig, r, _p = run_poses(style=style); step = r['speed'] / sc.render.fps; n = r['frames']; feet = []
        for k in range(4 * n + 1):
            sc.frame_set(1 + k // 4, subframe=k % 4 / 4); feet.append(rig.pose.bones['toe.L'].head.copy())
        floor = min(p.z for p in feet); down = [p.y - step * k / 4 for k, p in enumerate(feet[:int(runs.STYLES[style]['stance'] * n * 4)]) if p.z < floor + .006]
        expect(max(down) - min(down) < .009, f'{style}: the planted foot strays {(max(down) - min(down)) * 1000:.0f} mm between the frames')
    rig, r, _p = run_poses(style='travel'); name = rig.animation_data.action.name; head = rig.pose.bones['head']; head.scale = (1, 1, 1); head.keyframe_insert('scale', frame=30)
    runs.run(rig, 'travel', clip=name, frames=10, quiet=True)
    last = max(k.co[0] for c in m.of(rig) if c.data_path.endswith(('rotation_quaternion', 'location')) for k in c.keyframe_points)
    expect(last == 11, f'keys go to frame {last:g} after a run of 10 frames'); expect(any(k.co[0] == 30 for c in m.of(rig) if c.data_path.endswith('scale') for k in c.keyframe_points), 'a key that was not run() is gone')
    expect(not m.loop_notes(rig, 10, posed=True), f'{m.loop_notes(rig, 10, posed=True)}')


@case('fault: a run whose limbs fall short, whose legs are too short or whose point meets the ground says so, and a sound one does not')
def _():
    for frames in (9, 12, 13, 14, 16, 24, 48):
        for heads in (5, 6, 8):
            for change in ({}, {'lean': 25}):
                rig, r, _p = run_poses(heads, frames=frames, **change)
                expect(r['reach'] < .006 and not r['notes'], f'trail at {heads} heads, {frames} frames, {change}: {r["notes"]}')
    for style in runs.STYLES:
        for heads in (5, 6, 8):
            rig, r, _p = run_poses(heads, style); expect(not r['notes'] and r['reach'] < .006, f'{style} at {heads} heads: {r["notes"]}')
    rig, r, _p = run_poses(front=.9, back=.9)
    expect(r['reach'] > .1 and flagged(r['notes'], 'short of its place') and r['notes'][0].severity == 'should fix' and r['notes'][0].check == 'runs.run', f'{r["reach"]}: {r["notes"]}')
    rig, r, _p = run_poses(3, 'ready'); expect(flagged(r['notes'], 'hand.R', 'short') and flagged(r['notes'], 'legs are'), f'{r["notes"]}')
    rig, r, P = run_poses(3); expect(flagged(r['notes'], 'legs are'), f'{r["notes"]}'); expect(min(q['sword'][1].z for q in P) > .02, 'the point of the drawn sword meets the ground at 3 heads')
    long = m.rig('long', runs.with_sword(f.body(1.6, 6).bones, length=1.2)); r = runs.run(long, quiet=True); expect(flagged(r['notes'], 'point', 'ground'), f'{r["notes"]}')
    huge = m.rig('huge', runs.with_sword(f.body(1.6, 6).bones, length=3)); r = runs.run(huge, 'travel', quiet=True); expect(flagged(r['notes'], 'scabbard', 'ground'), f'{r["notes"]}')
    rig, r, _p = run_poses(front=.52, back=.64); worst = max(r['short'], key=r['short'].get)
    expect(.01 < r['reach'] < .05 and r['notes'] and r['notes'][0].startswith(f'{worst} falls'), f'short by {r["reach"] * 1000:.0f} mm on {worst}: {r["notes"]}')


@case('fault: a run that would key nothing or key it wrong is refused with one sentence, before a clip is started')
def _():
    rig = runner()
    for kw, word in (({'frames': 0}, 'frames=0'), ({'frames': -4}, 'frames=-4'), ({'frames': 2}, 'frames=2'), ({'frames': 8}, 'frames=8'), ({'frames': 12.5}, 'whole number'), ({'hand': 'left'}, "'left'")):
        refused(lambda: runs.run(rig, 'trail', clip='x', **kw), word)
    refused(lambda: runs.run(rig, 'trail', clip='x', hand='L'), 'scabbard', "side='R'")
    m.ik(rig, 'shin.L'); refused(lambda: runs.run(rig, clip='x'), 'shin.L', 'constraint')
    rig.pose.bones['shin.L'].constraints[0].mute = True; runs.run(rig, clip='y', quiet=True)
    rig.pose.bones['hand.R'].rotation_mode = 'XYZ'; refused(lambda: runs.run(rig, clip='x'), 'hand.R', 'QUATERNION')
    lying = m.rig('lying', {k: (Vector((v[0][0], v[0][2], -v[0][1])), Vector((v[1][0], v[1][2], -v[1][1])), v[2]) for k, v in runs.with_sword(f.body(1.6, 6).bones).items()})
    refused(lambda: runs.run(lying, clip='x'), 'upright')
    for kw in ({'lean': None}, {'front': -.5, 'back': .2}, {'front': 0, 'back': 0}, {'back': 0}, {'hips': 0}, {'bob': -.1}, {'stance': .4}, {'twist': float('nan')}, {'sway': '3'}, {'start': None}):
        other = runner(); refused(lambda: runs.run(other, clip='x', **kw), next(iter(kw)))
    other = runner(); m.rig('spare', ARM); c = other.pose.bones['hand.R'].constraints.new('COPY_ROTATION'); c.influence = 0; runs.run(other, clip='z', quiet=True); c.influence = 1; refused(lambda: runs.run(other, clip='x'), 'hand.R')
    bones = runs.with_sword(f.body(1.6, 6).bones); a_, c_ = (Vector(v) for v in bones['hand.R'][:2]); bones['finger.R'] = (c_, c_ + (c_ - a_) * .6 + Vector((0, -.01, 0)), 'hand.R')
    fingered = m.rig('fingered', bones); m.ik(fingered, 'finger.R', 3); refused(lambda: runs.run(fingered, clip='x'), 'hand.R', 'constraint')
    driven = runner(); driven.pose.bones['forearm.L'].driver_add('rotation_quaternion', 1).driver.expression = '0'; refused(lambda: runs.run(driven, clip='x'), 'forearm.L', 'driver')
    refused(lambda: runs.with_sword(f.body(1.6, 6).bones, length=0), 'length'); refused(lambda: runs.with_sword(f.body(1.6, 6).bones, length=-1), 'length'); refused(lambda: runs.with_sword(f.body(1.6, 6).bones, side='left'), "'left'")


@case('runs: the check for skating that the reference shows passes on a run in place, and leaves the scene as it was')
def _():
    text = open(os.path.join(SKILLS, 'blender-character-animation', 'references', 'sword-runs.md')).read(); code = text.split('## Checking the feet')[1].split('```python')[1].split('```')[0]
    rig, r, _p = run_poses(); was = (set(o.name for o in bpy.data.objects), set(a.name for a in bpy.data.actions), rig.parent, rig.matrix_world.copy())
    space = {'bpy': bpy, 'm': m, 'rig': rig, 'r': r}; import rig_check; space['rig_check'] = rig_check; exec(compile(code, 'sword-runs.md', 'exec'), space)
    expect(not space['found']['notes'], f'{space["found"]["notes"]}'); bpy.context.view_layer.update()
    expect((set(o.name for o in bpy.data.objects), set(a.name for a in bpy.data.actions), rig.parent) == was[:3] and (rig.matrix_world.translation - was[3].translation).length < 1e-6, 'the check left something behind')


def pitch(q, bone):
    """How far a bone leans forward of upright, degrees."""
    d = along(q, bone); return math.degrees(math.atan2(-d.y, d.z))


@case('runs: at 60 frames a cycle no joint jumps, and the ankles bend no further than ankles do')
def _():
    for style in runs.STYLES:
        rig, r, _p = run_poses(style=style, frames=60); was = {}; worst = (0, '')
        for i in range(1, 62):
            bpy.context.scene.frame_set(i)
            for p in rig.pose.bones:
                q = p.rotation_quaternion.copy()
                if p.name in was: turn = math.degrees(was[p.name].rotation_difference(q).angle) % 360; worst = max(worst, (min(turn, 360 - turn), f'{p.name} on frame {i}'))
                was[p.name] = q
        expect(worst[0] < 12, f'{style}: {worst[1]} turns {worst[0]:.0f} degrees in one frame of 60 a cycle')
        rig, r, P = run_poses(style=style, frames=120); bones = rig.data.bones
        rest = math.degrees((bones['shin.L'].tail_local - bones['shin.L'].head_local).angle(bones['foot.L'].tail_local - bones['foot.L'].head_local))
        bent = [math.degrees(along(q, 'shin.L').angle(along(q, 'foot.L'))) - rest for q in P]; down = int(runs.STYLES[style]['stance'] * 120) + 1
        expect(max(bent[:down]) < 30 and max(bent[down:]) < 20, f'{style}: the ankle bends {max(bent[:down]):.0f} degrees in stance and {max(bent[down:]):.0f} in the swing')
        knee = [math.degrees(along(q, 'thigh.L').angle(along(q, 'shin.L'))) for q in P]; expect(max(knee) < 126, f'{style}: the knee folds {max(knee):.0f} degrees'); stuck = sum(k > 124.9 for k in knee) / len(knee)
        expect(stuck < .11, f'{style}: the knee sits at its limit for {stuck:.0%} of the cycle')
        z = [q['toe.L'][0].z for q in P]; swing = z[down:] + z[:1]; turns = sum((b - a > 1e-5) != (c - b > 1e-5) for a, b, c in zip(swing, swing[1:], swing[2:]))
        expect(turns == 1 and max(z) - min(z) > .14, f'{style}: the swinging foot rises {(max(z) - min(z)) * 100:.0f} cm and turns back {turns} times: once up, once down, 14 cm or more')


@case('runs: at every number of frames it accepts the feet leave the ground twice, and a rate too low for the cycle says so')
def _():
    for style in runs.STYLES:
        for n in range(9, 49):
            rig, r, P = run_poses(style=style, frames=n); floor = min(q[f'toe.{s}'][0].z for q in P for s in 'LR')
            air = [i for i, q in enumerate(P) if all(q[f'toe.{s}'][0].z > floor + .012 for s in 'LR')]
            expect(any(i < n / 2 for i in air) and any(i >= n / 2 for i in air), f'{style} in {n} frames: in the air on {air}')
    sc = bpy.context.scene; sc.render.fps = 12; rig, r, _p = run_poses()
    expect(r['frames'] == 9 and flagged(r['notes'], '12 frames a second', '0.75 s instead of 0.50') and r['notes'][0].severity == 'note', f'{r["notes"]}')
    rig, r, _p = run_poses(frames=9); expect(not r['notes'], f'frames were asked for: {r["notes"]}')
    sc.render.fps = 60; sc.render.fps_base = 2; rig, r, _p = run_poses(); expect(r['frames'] == 15 and not r['notes'], f'60 over 2 is 30 a second: {r["frames"]} frames, {r["notes"]}')


@case('runs: trunk, arms and scabbard are held to their angles, and the hands to their places')
def _():
    for style, cycle in (('trail', 12), ('ready', 14), ('travel', 16)):
        S = runs.STYLES[style]; rig, r, P = run_poses(style=style); expect(r['frames'] == cycle, f'{style}: {r["frames"]} frames a cycle at 24 a second')
        for i, q in enumerate(P):
            for bone, share in (('spine', .75), ('chest', 1), ('neck', .55), ('head', .15)):
                b_ = rig.data.bones[bone]; drawn = math.degrees(math.atan2(-(b_.tail_local - b_.head_local).y, (b_.tail_local - b_.head_local).z))      # as the bone lies at rest
                near(pitch(q, bone) - drawn, S['lean'] * share, 3, f'{style}: {bone} forward on frame {i + 1}, degrees')
            tilt = math.degrees(math.asin((q['upper arm.L'][0] - q['upper arm.R'][0]).normalized().z)); expect(abs(tilt) < S['roll'] * .6 + .5, f'{style}: the shoulders tilt {tilt:.1f} degrees on frame {i + 1}')
        yaw = lambda q, bone: math.degrees(math.atan2((q[bone][1] - q[bone][0]).x, -(q[bone][1] - q[bone][0]).y))
        expect(max(yaw(q, 'spine') for q in P) - min(yaw(q, 'spine') for q in P) > 3, f'{style}: the spine does not turn')
        swing = [math.degrees(math.atan2(along(q, 'scabbard').z, along(q, 'scabbard').y)) for q in P]
        span = max(swing) - min(swing); expect(.5 * S['sway'] < span < 1.4 * S['sway'], f'{style}: the scabbard swings {span:.1f} degrees, made for {S["sway"]}')
        if style == 'trail':
            for i, q in enumerate(P):
                palm = q['hand.L'][0].lerp(q['hand.L'][1], .5); expect(palm.z > q['chest'][0].z - .05, f'trail: the free hand is at {palm.z * 100:.0f} cm on frame {i + 1}, below the chest at {q["chest"][0].z * 100:.0f}')
            continue
        for i, q in enumerate(P):
            mouth, end_ = q['scabbard']; line = (end_ - mouth).normalized(); palm = q['hand.L'][0].lerp(q['hand.L'][1], .5)
            expect(.02 < (palm - mouth).dot(line) < .08, f'{style}: the scabbard hand is {(palm - mouth).dot(line) * 100:.0f} cm down the scabbard from its mouth on frame {i + 1}')
            expect(along(q, 'hand.L').z < -.4, f'{style}: the scabbard hand is turned over on frame {i + 1}')
            if style == 'ready':
                middle = q['upper arm.R'][0].lerp(q['forearm.R'][1], .5); expect(q['forearm.R'][0].x - middle.x < -.02, f'ready: the elbow of the sword arm points inward on frame {i + 1}')
    rig, r, P = run_poses(style='travel'); y = [q['hand.R'][0].y for q in P]; expect(max(y) - min(y) > .3, f'travel: the free arm swings only {(max(y) - min(y)) * 100:.0f} cm')


@case('runs: the scabbard stays close to the body')
def _():
    from mathutils.bvhtree import BVHTree
    body = f.body(1.6, 6); rig = m.rig('hero', runs.with_sword(body.bones)); m.bind_auto(body.mesh, rig, [k for k in body.bones if k != 'root'])
    names = {g.index: g.name.split('.')[0] for g in body.mesh.vertex_groups}; main = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else '' for v in body.mesh.data.vertices]
    trunk = [list(p.vertices) for p in body.mesh.data.polygons if all(main[i] in ('thigh', 'shin', 'hips', 'spine') for i in p.vertices)]
    for style, most in (('trail', .078), ('ready', .135), ('travel', .114)):                 # to its middle line; it is about 3 cm thick
        r = runs.run(rig, style, clip=style, quiet=True); worst = 0
        for i in range(1, r['frames'] + 1):
            bpy.context.scene.frame_set(i); ev = body.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], trunk); ev.to_mesh_clear()      # not the hand that holds it
            q = posed(rig, i)['scabbard']; worst = max(worst, min(tree.find_nearest(q[0].lerp(q[1], j / 24))[3] for j in range(25)))
        expect(worst < most, f'{style}: the scabbard floats {worst * 100:.1f} cm from the body')


@case('runs: what is left on the rig does not get into the run, and keys that will are named')
def _():
    rig, r, clean = run_poses()
    other = runner(); other.pose.bones['chest'].scale = (1.1, 1.1, 1.1); other.pose.bones['root'].rotation_quaternion = Quaternion((0, 0, 1), .5); other.pose.bones['hand.L'].location = (.1, 0, 0)
    r = runs.run(other, clip='a', quiet=True); q = posed(other, 1); far_ = max((q[k][1] - clean[0][k][1]).length for k in q); expect(far_ < 1e-4 and not r['notes'], f'a pose left on the rig moves the run by {far_ * 100:.0f} cm: {r["notes"]}')
    m.pose(other, 'root', move={1: (0, 0, 0), 13: (0, -1, 0)}); r = runs.run(other, clip='a', quiet=True)
    expect(flagged(r['notes'], 'keys', 'root') and r['notes'][0].severity == 'note', f'{r["notes"]}')
    third = runner(); m.clip(third, 'b'); third.pose.bones['chest'].scale = (1.2, 1.2, 1.2); third.pose.bones['chest'].keyframe_insert('scale', frame=1); r = runs.run(third, quiet=True); expect(flagged(r['notes'], 'keys', 'chest'), f'{r["notes"]}')


@case('runs: a run replaces the run it overlaps, whatever the rig is called, and leaves one that only follows it')
def _():
    rig, r, _p = run_poses(style='travel', start=5); keys = lambda: sorted({round(k.co[0]) for c in m.of(rig) for k in c.keyframe_points})
    expect(keys() == list(range(5, 22)), f'start=5 keyed {keys()}'); name = rig.animation_data.action.name; expect(name.startswith('travel'), f'clip= gave {name}')
    rig.name = 'renamed'; runs.run(rig, 'travel', clip=name, start=5, frames=10, quiet=True); expect(keys() == list(range(5, 16)), f'after a rename and 10 frames: {keys()}')
    runs.run(rig, 'travel', clip=name, start=1, frames=9, quiet=True); expect(keys() == list(range(1, 11)), f'another start over the same frames: {keys()}')
    runs.run(rig, 'travel', clip=name, start=10, frames=9, quiet=True); expect(keys() == list(range(1, 20)), f'a run after a run: {keys()}')


@case('runs: the rate and the size are those the rig really has')
def _():
    rig, r, _p = run_poses(); now = bpy.context.scene; there = bpy.data.scenes.new('game'); there.render.fps = 60
    lone = runner(); now.collection.objects.unlink(lone) if lone.name in now.collection.objects else None
    for c in list(lone.users_collection): c.objects.unlink(lone)
    there.collection.objects.link(lone); q = runs.run(lone, quiet=True); expect(q['frames'] == 30, f'a rig in a scene at 60 a second got {q["frames"]} frames')
    third = bpy.data.scenes.new('film'); third.collection.objects.link(lone); refused(lambda: runs.run(lone, clip='x'), 'frame rates')
    for scale, speed in (((1, 2, 1), 2), ((1, 1, 2), 1), ((2, 1, 1), 1)):
        big = runner(); big.scale = scale; q = runs.run(big, quiet=True); near(q['speed'], speed * r['speed'], .01, f'speed of a rig scaled by {scale}')


@case('runs: a rig without the sword bones, or a setting that does not exist, is named')
def _():
    rig = m.rig('bare', f.body(1.6, 6).bones)
    try: runs.run(rig); expect(False, 'a rig without a sword was accepted')
    except KeyError as e: expect('scabbard' in str(e) and 'with_sword' in str(e), str(e))
    rig = runner()
    try: runs.run(rig, 'trail', leen=3); expect(False, 'an unknown setting was accepted')
    except TypeError as e: expect('leen' in str(e), str(e))


@case('runs: three clips reach a game file under their own names, each one closed')
def _():
    body = f.body(1.6, 6); rig = m.rig('hero', runs.with_sword(body.bones)); m.bind_auto(body.mesh, rig, [k for k in body.bones if k != 'root'])
    for name in ('sword', 'scabbard'):
        o = b.box(name + ' part', (.03, .03, .03), at=rig.data.bones[name].head_local); b.bake(o); m.bind(o, rig, name)
    for style in runs.STYLES: runs.run(rig, style, clip='run_' + style)
    r = m.export_gltf(out('runs.glb'), rig); print(r['animations'])
    expect({'run_' + k for k in runs.STYLES} <= set(r['animations']), f'clips in the file: {r["animations"]}'); expect(not flagged(r['notes'], 'loop'), f'{r["notes"]}')


@case('whole poses: the light body bound as the docs say holds in all eighteen but the turned wrist, which needs a twist bone')
def _():
    B = f.body(1.6, 6); L = f.retopo(B); rig = m.rig('rig', L.bones); m.bind_auto(B.mesh, rig); m.carry_weights(B.mesh, L.mesh, rig); r = rc.poses(rig, L.mesh, quiet=True)
    expect(len(r['poses']) == len(rc.RANGE) - 1 == 18 and not r['skipped'], f'{len(r["poses"])} poses, skipped {r["skipped"]}'); expect(len(r['notes']) == 1 and flagged(r['notes'], 'wrists turned', 'sweet wrapper'), f'{r["notes"]}')
    expect(all(tuple(round(x, 6) for x in pb.rotation_quaternion) == (1, 0, 0, 0) for pb in rig.pose.bones), 'the rig was left in a pose'); metric('poses.worst_volume', min(v['volume'] for v in r['poses'].values()), 'higher'); metric('poses.worst_stretch', max(v['stretch'] for v in r['poses'].values()), 'lower'); metric('poses.wrist_girth', r['poses']['wrists turned']['girth'], 'higher')


@case('fault: whole poses find weights that tear, joints that cave in and skin that passes through itself')
def _():
    B, rig = figure(); g = B.mesh.vertex_groups; far = [v.index for v in B.mesh.data.vertices if v.co.x > .1 and .9 < v.co.z < 1.1][:40]
    for x in g: x.remove(far)
    g['hand.L'].add(far, 1, 'REPLACE'); expect(flagged(rc.poses(rig, B.mesh, only=['arms overhead'], quiet=True)['notes'], 'drawn out'), 'points that follow the wrong bone went unnoticed')
    C = f.body(1.6, 3, name='chibi'); R = m.rig('rig3', C.bones); m.bind_auto(C.mesh, R); r = rc.poses(R, C.mesh, only=['deep squat', 'arms down'], quiet=True)
    expect(flagged(r['notes'], 'deep squat', 'of the volume is left') or r['poses']['deep squat']['volume'] < .9, f'a three-head body in a deep squat: {r}'); expect(r['poses']['arms down']['crossed'] > .02, f'arms pressed into a chibi body: {r["poses"]["arms down"]}')


@case('whole poses need the names of joints, and say when there are none')
def _():
    o, rig = limb(); r = rc.poses(rig, o, quiet=True); expect(not r['poses'] and len(r['skipped']) == 18 and flagged(r['notes'], 'no pose could be tested'), f'{r}')


def fingers(heads=6.5):
    """A light body with five fingers on each hand, bound the way the docs say."""
    B = f.body(1.6, heads); low = f.retopo(B, subdivide=0, fingers=True, name='low'); L = f.retopo(B, subdivide=1, fingers=True, name='light'); rig = m.rig('rig', L.bones)
    m.bind_auto(low.mesh, rig); m.carry_weights(low.mesh, L.mesh, rig); return L, rig


@case('hands with fingers close into a fist: the pose is tried, nothing tears, and each point follows its own finger')
def _():
    L, rig = fingers(); r = rc.poses(rig, L.mesh, only=['fists', 'arms overhead'], quiet=True); expect(set(r['poses']) == {'fists', 'arms overhead'} and not r['notes'], f'{r}')
    names = {g.index: g.name for g in L.mesh.vertex_groups}; stray = 0
    for v, own in zip(L.mesh.data.vertices, L.mesh.data.attributes['own weights'].data):
        got = {names[g.group].split()[0] for g in v.groups if g.weight > .4 and names[g.group][-3:-2] in '123'}; stray += len(got) > 1 and max(g.weight for g in v.groups) > .5 or bool(got) and not own.value
    expect(stray == 0, f'{stray} points follow two fingers at once, or a finger from outside the hand'); z = rc.stress(rig, L.mesh, ['thumb 1.L', 'index 1.L', 'middle 2.L', 'little 1.R'], quiet=True)
    expect(z['stretch'] < 3, f'a finger tears the skin: {z}'); metric('fingers.stretch', z['stretch'], 'lower')
    palm = rc._palm(rig, rig.data.bones['index 1.L']); expect(palm.z < .3 or abs(palm.y) > .3, f'the palm faces {tuple(palm)}')
    B = f.body(1.6, 6.5); made, bound = (f.retopo(B, subdivide=0, fingers=True, name=n).mesh for n in ('as built', 'bound')); m.bind_auto(bound, m.rig('again', f.retopo(B, fingers=True).bones))
    own = [i for i, x in enumerate(made.data.attributes['own weights'].data) if x.value]
    weights = lambda o, i: {o.vertex_groups[g.group].name: g.weight for g in o.data.vertices[i].groups if g.weight > .005 and o.vertex_groups[g.group].name in rig.data.bones}
    off = max(abs(a.get(n, 0) / sum(a.values()) - b.get(n, 0) / sum(b.values())) for a, b in ((weights(made, i), weights(bound, i)) for i in own) for n in {*a, *b})
    expect(own and off < .05, f'a point of a hand lost the weights it was built with: one is {off:.2f} off')


@case('twist bones keep a turned wrist round: 74% without, over 88% with two, and the elbow bends as before')
def _():
    B = f.body(1.6, 6.5); L = f.retopo(B, subdivide=1); rig = m.rig('rig', L.bones); m.bind_auto(B.mesh, rig); m.carry_weights(B.mesh, L.mesh, rig); turn = lambda: rc.poses(rig, L.mesh, only=['wrists turned'], quiet=True)
    a = turn(); expect(flagged(a['notes'], 'sweet wrapper', 'motion.twist'), f'{a}'); made = [n for s_ in 'LR' for n in m.twist(rig, 'forearm.' + s_)]; c = turn(); expect(len(made) == 4 and not c['notes'], f'{made}: {c}')
    girth = c['poses']['wrists turned']['girth']; expect(girth > .88, f'only {girth:.0%} of the wrist is left'); metric('twist.wrist_girth', girth, 'higher')
    sums = [sum(g.weight for g in v.groups) for v in L.mesh.data.vertices]; near(min(sums), 1, .002, 'smallest sum of weights'); near(max(sums), 1, .002, 'largest sum of weights'); expect(max(len(v.groups) for v in L.mesh.data.vertices) <= 4, 'a point follows more than four bones')
    expect(not rc.check(rig, quiet=True, game=True), f'{rc.check(rig, quiet=True, game=True)}'); expect(not any('twist' in n for n, _q in rc.bends(rig)), 'stress bends the twist bones, which nobody poses')


@case('fault: twist refuses a second set, a count of none and a limb whose turn it cannot guess')
def _():
    B, rig = figure(); m.twist(rig, 'forearm.L')
    for args, kw, word in ((('forearm.L',), {}, 'already'), (('forearm.R',), {'count': 0}, 'at least 1'), (('hand.L',), {}, 'of='), (('no such bone',), {}, 'no such bone')):
        try: m.twist(rig, *args, **kw)
        except (ValueError, KeyError) as e: expect(word in str(e), f"{args}: {e}")
        else: raise AssertionError(f'twist{args} {kw} went ahead')


# ------------------------------------------------------------------ first review of the hero upgrades
def _light(arms=38):
    import figure as f
    B = f.body(1.6, 6.5, arms=arms, name=f'arms{arms}'); L = f.retopo(B, subdivide=1, name=f'light{arms}'); rig = m.rig(f'rig{arms}', L.bones); m.bind_auto(B.mesh, rig); m.carry_weights(B.mesh, L.mesh, rig); return B, L, rig


def _sums(o, rig):
    own = {g.index for g in o.vertex_groups if g.name in rig.data.bones}; w = [[x.weight for x in v.groups if x.group in own and x.weight] for v in o.data.vertices]; return max(abs(sum(x) - 1) for x in w), max(map(len, w))


@case('twist bones: one and three hold the wrist as said, an upper arm shares its own turn, and binding or carrying again keeps them')
def _():
    turn = lambda rig, o: rc.poses(rig, o, only=['wrists turned'], quiet=True)['poses']['wrists turned']['girth']; got = {}
    for count in (0, 1, 3):
        B, L, rig = _light(); [m.twist(rig, 'forearm' + s, count=count) for s in ('.L', '.R') if count]; got[count] = turn(rig, L.mesh); metric(f'twist.girth_{count}', got[count], 'higher')
    expect(got[0] < got[1] - .02 and got[1] < got[3] and got[3] > .93, f'{got}'); off, most = _sums(L.mesh, rig); expect(off < .01 and most <= 4, f'weights sum off by {off:.3f}, {most} bones on a point')
    m.bind_auto(L.mesh, rig); g = turn(rig, L.mesh); expect(g > .9, f'bound again, {g:.0%} of the wrist is left'); off, most = _sums(L.mesh, rig); expect(off < .01 and most <= 4, f'bound again: off by {off:.3f}, {most} bones')
    C = L.mesh.copy(); C.data = L.mesh.data.copy(); C.modifiers.clear(); C.vertex_groups.clear(); bpy.context.scene.collection.objects.link(C); m.carry_weights(L.mesh, C, rig); g = turn(rig, C); expect(g > .9, f'carried on, {g:.0%} is left')
    B, L, rig = _light(); names = m.twist(rig, 'upper arm.L', of='upper arm.L'); pb = rig.pose.bones['upper arm.L']; pb.rotation_quaternion = Quaternion((0, 1, 0), math.radians(90)); bpy.context.view_layer.update()
    y = [math.degrees(2 * math.atan2((q := (pb.matrix.inverted() @ rig.pose.bones[n].matrix).to_quaternion()).y, q.w)) for n in names]; expect(abs(y[-1]) > 80 and y[-1] < 0, f'the skin at the shoulder should stay behind by the whole turn: {y}')


@case('arms overhead and arms forward are places in the room: arms at rest at 0, 38 and 55 degrees end up alike')
def _():
    where = {}
    for arms in (0, 38, 55):
        B, L, rig = _light(arms); b_ = rig.data.bones['upper arm.L']; seen = []
        import bmesh; real = bmesh.new
        def new(*a, **k): M = rig.pose.bones['upper arm.L']; d = (M.tail - M.head).normalized(); seen.append((d.x, d.y, d.z)); return real(*a, **k)
        bmesh.new = new
        try: rc.poses(rig, L.mesh, only=['arms overhead', 'arms forward'], quiet=True)
        finally: bmesh.new = real
        where[arms] = [Vector(x) for x in seen[1:]]
    for i, name in enumerate(('overhead', 'forward')):
        for arms in (0, 55): a = math.degrees(where[arms][i].angle(where[38][i])); expect(a < 3, f'{name}: arms built at {arms} end {a:.0f} degrees from those built at 38')
    expect(where[38][0].z > .9 and where[38][1].y < -.9, f'{where[38]}')



@case('motion.join is joining.join under its old name: the same bytes for a WebP and a GIF', needs='pillow')
def _():
    import joining
    from PIL import Image
    paths = []
    for i in range(5):
        p = out(f'same{i}.png'); Image.new('RGBA', (48, 32), (i * 50, 80, 120, 255)).save(p); paths.append(p)
    for ext in ('webp', 'gif'):
        a = m.join(paths, out(f'old.{ext}'), fps=12, times=2, stale=True); b = joining.join(paths * 2, out(f'new.{ext}'), 12)
        expect(open(a, 'rb').read() == open(b, 'rb').read() and Image.open(a).n_frames == 10, f'the {ext} differs')


# ------------------------------------------------------------------ joints, walk and jump (joints.py, gait.py)
def person(heads=6, height=1.6, bind=False, **build):
    body = f.body(height, heads, **build); rig = m.rig('rig', body.bones)
    if bind: m.bind_auto(body.mesh, rig)
    return body, rig


def said(call):
    try: call()
    except ValueError as e: return str(e)
    return ''


def hard(notes): return [str(n) for n in notes if n.severity != 'note']


@case('a pose past what any joint does is refused before a key is set, a far one is said, and a meant one goes through')
def _():
    _, rig = person(); m.clip(rig, 'a')
    for bone, turn, words in (('shin.L', (-90, 0, 0), 'bends backward'), ('shin.R', (0, 40, 0), 'sideways'), ('thigh.L', (-175, 0, 0), 'lifts the thigh forward'), ('head', (0, 0, 130), 'nearly nobody')):
        e = said(lambda: m.pose(rig, bone, {1: turn})); expect(words in e and 'Nothing was keyed' in e, f'{bone} {turn}: {e}')
    expect(not any(c.keyframe_points for c in m.of(rig)), 'a refused pose left keys behind')
    m.pose(rig, 'shin.L', {1: (0, 0, 0), 9: (120, 0, 0)}); m.pose(rig, 'thigh.L', {1: (0, 0, 0), 9: (-100, 0, 0)}); n = joints.check(rig, quiet=True); expect(not n, f'a deep step is a plain pose: {n}')
    m.pose(rig, 'thigh.L', {9: (-145, 0, 0)}); n = joints.check(rig, quiet=True); expect([x.severity for x in n] == ['note'] and '132' in n[0], f'over the mean, under the most: {n}')
    m.pose(rig, 'shin.R', {9: (-60, 0, 0)}, meant=True); n = joints.check(rig, quiet=True); expect(any('right bends backward' in x and 'meant' in x for x in n) and not hard(n), f'a pose that is meant is a note: {n}')


@case('an elbow bent off its hinge is said and not refused, and the whole neck is judged, not each bone of it')
def _():
    _, rig = person(); m.clip(rig, 'a'); m.pose(rig, 'forearm.L', {1: (0, 50, 0)}); n = joints.check(rig, quiet=True); expect([x.severity for x in n] == ['should fix'] and 'elbow on the left bends' in n[0], f'{n}')
    _, rig = person(); m.clip(rig, 'a'); [m.pose(rig, b_, {1: (0, 0, 0), 5: (0, 0, 65)}) for b_ in ('neck', 'head')]      # each alone is a plain turn
    n = joints.check(rig, quiet=True); expect([x.severity for x in n] == ['must fix'] and '130' in n[0] and 'frame 5' in n[0], f'{n}')
    now = bpy.context.scene.frame_current; joints.check(rig, 1, 5, quiet=True); expect(bpy.context.scene.frame_current == now, 'the check left the scene on another frame')


@case('joint limits ask nothing of an animal or a prop, and say so')
def _():
    rig = m.rig('rig', ARM); m.clip(rig, 'a'); m.pose(rig, 'lower', {1: (-170, 0, 0)}); n = joints.check(rig, quiet=True); expect([x.severity for x in n] == ['note'] and 'person' in n[0], f'{n}')


@case('joint angles are the same however the figure was built, stands, is turned or scaled')
def _():
    for arms, at in ((35, None), (70, None), (0, None), (35, Matrix.Translation((3, -2, 1)) @ Matrix.Rotation(2, 4, 'Z') @ Matrix.Rotation(.4, 4, 'X') @ Matrix.Scale(.3, 4))):
        reset(); _, rig = person(arms=arms); rig.matrix_world = at or Matrix(); m.clip(rig, 'a')
        joints.raise_arm(rig, 'L', {1: 0, 12: 90}, ahead=90, elbow={1: 0, 12: 70}); joints.bend_knee(rig, 'R', {1: 0, 12: 60}); joints.look(rig, {1: (0, 0, 0), 12: (20, 40, 0)}); bpy.context.scene.frame_set(12)
        A = joints.angles(rig); got = A['shoulder', '.L']['raise'], A['elbow', '.L']['bend'], A['knee', '.R']['bend'], A['neck', '']['bow'], A['neck', '']['turn']
        for x, y in zip(got, (90, 70, 60, 20, 40)): near(x, y, 1.5, f'arms {arms}, moved {at is not None}: {got}')


def legs_out(bones, deg):                                       # knees and feet turned out with the thigh, as many figures are drawn
    new = dict(bones)
    for s, w in (('.L', 1), ('.R', -1)):
        h = Vector(bones['thigh' + s][0]); q = Quaternion((0, 0, 1), math.radians(w * deg))
        for n in ('thigh', 'shin', 'foot', 'toe'): a, b_, up = bones[n + s]; new[n + s] = (tuple(h + q @ (Vector(a) - h)), tuple(h + q @ (Vector(b_) - h)), up)
    return new


@case('no pose that a person can do is refused and the impossible ones are, in every direction, on rests in A, in T, arms down, legs turned out, on both sides')
def _():
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)); base = f.body(1.7, 7.5).bones; about = lambda ax, d: Quaternion(ax, math.radians(d)); wrong = []; asked = [0]
    for name, bones in (('A', base), ('T', f.body(1.7, 7.5, arms=0).bones), ('arms down', f.body(1.7, 7.5, arms=70).bones), ('legs out 15', legs_out(base, 15)), ('legs out 30', legs_out(base, 30))):
        reset(); rig = m.rig('rig', bones); p = joints.person(rig); g = p.bone
        def ask(bone, turn, what, fine=True, bar=('must fix',)):
            asked[0] += 1; hard_ = [str(x) for x in joints.allow(rig, bone, {1: turn.to_matrix()}) if x.severity in bar]
            if bool(hard_) == fine: wrong.append(f'{name}, {bone} {what}: {hard_ or "passed"}')
        for s, w in (('.L', 1), ('.R', -1)):
            way = lambda a, h: -Z * math.cos(math.radians(a)) + (X * w * math.cos(math.radians(h)) - Y * math.sin(math.radians(h))) * math.sin(math.radians(a))      # a degrees from hanging, h ahead of the side
            u = p.rest('arm' + s); to = lambda d, turn=0: about(d, turn) @ u.rotation_difference(d)
            for a in range(0, 181, 15):
                for h in range(-45, 136, 15):
                    for turn in (-60, 0, 80): ask(g['arm' + s], to(way(a, h), turn), f'raised {a}, {h} ahead, turned {turn}')
            for a in (20, 40, 60): ask(g['arm' + s], to(way(a, -90)), f'{a} straight back')
            for a in (135, 155): ask(g['arm' + s], to(way(a, -90)), f'{a} up straight behind the head', False)
            u = p.rest('arm' + s); c = p.rest('low' + s); fold = p.folds('elbow', s)[0]
            for a in range(0, 146, 20):
                for az in range(-120, 121, 30): ask(g['low' + s], c.rotation_difference(about(u, az) @ (u * math.cos(math.radians(a)) + fold * math.sin(math.radians(a)))), f'elbow {a}, arm turned {az}')
            ask(g['low' + s], c.rotation_difference(u * math.cos(1) - fold * math.sin(1)), 'elbow 57 backward', False)
            u = p.rest('leg' + s)
            for a in range(0, 131, 15):
                for h in range(0, 106, 15):
                    for turn in (-35, 0, 40): ask(g['leg' + s], to(way(a, h), turn), f'thigh lifted {a}, {h} ahead, turned {turn}')
            for a in (10, 20, 30): ask(g['leg' + s], to(way(a, -90)), f'thigh {a} back')
            for a in range(0, 91, 15): ask(g['leg' + s], to(way(a, -20)), f'thigh spread {a}, a little back')
            for a in (60, 90, 120, 170): ask(g['leg' + s], to(way(a, -90)), f'thigh {a} back', False)
            ask(g['leg' + s], to(way(172, 90)), 'thigh 172 up', False); t_ = u; c = p.rest('shin' + s)
            own = Vector(bones['foot' + s][0]) - Vector(bones['toe' + s][1]); own.z = 0; level = lambda v: (v - t_ * v.dot(t_)).normalized()
            for k, fold in enumerate((level(Y), level(own))):      # square to the hips, and to its own foot
                axis = t_.cross(fold); zero = math.degrees(math.atan2(c.dot(fold), c.dot(t_)))
                for a in range(0, 151, 15): ask(g['shin' + s], about(axis, a - zero), f'knee {a} on axis {k}', bar=('must fix', 'should fix'))
                for a in (40, 90): ask(g['shin' + s], about(axis, -a), f'knee {a} backward on axis {k}', False); ask(g['shin' + s], about(fold, a), f'knee {a} across axis {k}', False); ask(g['shin' + s], about(fold, -a), f'knee {-a} across axis {k}', False)
            e = p.toward(s); side = Z.cross(e)
            for a in range(-20, 51, 10):
                for roll in (-20, 0, 20): ask(g['foot' + s], about(side, a) @ about(e, roll), f'foot pointed {a}, rolled {roll}')
            ask(g['foot' + s], about(side, -75), 'foot 75 up', False); ask(g['foot' + s], about(side, 120), 'foot 120 down', False)
            for a in range(-60, 61, 30): ask(g['hand' + s], about(p.rest('low' + s), a), f'palm {a}')
        for nod in range(-60, 41, 20):
            for tu in range(-80, 81, 40):
                for ti in (-40, 0, 40): ask('head', about(Z, tu) @ about(Y, ti) @ about(X, nod), f'{nod, tu, ti}')
        for h in ((110, 0, 0), (-110, 0, 0), (0, 0, 130), (0, 0, -130), (0, 100, 0)): ask('head', about(Z, h[2]) @ about(Y, h[1]) @ about(X, h[0]), f'{h}', False)
        for nod in range(-30, 91, 30):
            for tu in (-45, 0, 45):
                for ti in (-30, 0, 30): ask('spine', about(Z, tu) @ about(Y, ti) @ about(X, nod), f'{nod, tu, ti}')
    expect(not wrong, f'{len(wrong)} of {asked[0]} wrong: {wrong[:6]}')


@case('each limit stands where its table says, on both sides: just inside goes through, just outside is refused, by name')
def _():
    _, rig = person(); p = joints.person(rig); X, Z = Vector((1, 0, 0)), Vector((0, 0, 1)); about = lambda ax, d: Quaternion(ax, math.radians(d)); seen = set()
    for s, w in (('.L', 1), ('.R', -1)):
        out_ = X * w; u = {k: p.rest(k + s) for k in ('arm', 'low', 'leg', 'shin', 'foot')}; to = lambda k, a, e: u[k].rotation_difference(-Z * math.cos(math.radians(a)) + e * math.sin(math.radians(a)))
        knee, elbow = (joints._hinge(p, j, s) for j in ('knee', 'elbow')); palm = p.palm(s) or 0; side = Z.cross(p.toward(s)); foot = math.degrees(math.asin(u['foot'].z))
        rows = {('knee', 'bend'): ('shin', lambda a: about(knee[0], a - knee[1])), ('knee', 'bend backward'): ('shin', lambda a: about(knee[0], -a - knee[1])), ('elbow', 'bend'): ('low', lambda a: about(elbow[0], a - elbow[1])), ('elbow', 'bend backward'): ('low', lambda a: about(elbow[0], -a - elbow[1])),
                ('hip', 'lift forward'): ('leg', lambda a: to('leg', a, p.ahead)), ('hip', 'go back'): ('leg', lambda a: to('leg', a, -p.ahead)), ('ankle', 'bend up'): ('foot', lambda a: about(side, -a)), ('ankle', 'point'): ('foot', lambda a: about(side, a)),
                ('forearm', 'turn palm down'): ('hand', lambda a: about(u['low'], w * (a - palm))), ('forearm', 'turn palm up'): ('hand', lambda a: about(u['low'], -w * (a + palm)))}
        for (joint, move), (part, turn) in rows.items():
            mean, most = joints.LIMITS[joint][move]; loose = 6 if joint == 'ankle' else 1.5      # the ankle's zero is that of an upright shin
            say = lambda a: [x for x in joints.allow(rig, p.bone[part + s], {1: turn(a).to_matrix()}) if x.severity != 'note' or 'from the pose the rig was built in' in x]
            expect(not say(most - loose), f'{joint}{s} {move} {most - loose}: {say(most - loose)}'); n = say(most + loose + 1); expect(len(n) == 1 and joints.DOES[move] in n[0] and str(most) in n[0] and ('left' if w > 0 else 'right') in n[0], f'{joint}{s} {move} {most + loose + 1}: {n}'); seen.add((joint, move))
    for move, axis, sign in (('bow', 'left', 1), ('tip back', 'left', -1), ('turn', 'up', 1), ('turn', 'up', -1), ('tilt', 'ahead', 1), ('tilt', 'ahead', -1)):
        most = joints.LIMITS['neck'][move][1]; say = lambda a: [x for x in joints.allow(rig, 'head', {1: about(getattr(p, axis), sign * a).to_matrix()}) if x.severity != 'note']; expect(not say(most - 1), f'neck {move} {most - 1}: {say(most - 1)}'); n = say(most + 2); expect(len(n) == 1 and joints.DOES[move] in n[0] and str(most) in n[0], f'neck {move} {most + 2}: {n}'); seen.add(('neck', move))
    n = joints.allow(rig, 'spine', {1: about(Z, 60).to_matrix()}); expect([x.severity for x in n] == ['should fix'] and 'rib cage' in n[0], f'a back turned past the table is said and not refused: {n}'); expect(not joints.allow(rig, 'spine', {1: about(Z, 34).to_matrix()}), 'a back turned 34 degrees needs no word')
    gone = {(j, k) for j, v in joints.LIMITS.items() for k in v} - seen - {('trunk', 'turn'), ('shoulder', 'raise')}; expect(not gone, f'a limit without a test: {gone}')


@case('a pose that is meant is meant on its own frames and up to its own angle, and keyed again it is not')
def _():
    _, rig = person(); m.clip(rig, 'a'); [m.pose(rig, 'shin.L', {k: (0, 0, 0)}) for k in (1, 20, 40)]; m.pose(rig, 'shin.L', {10: (-40, 0, 0)}, meant=True); expect(not hard(joints.check(rig, quiet=True)), f'{joints.check(rig, quiet=True)}')
    m.pose(rig, 'head', {1: (0, 0, 5)}, meant=True); [joints._key(rig, n, {30: Quaternion((0, 0, 1), math.radians(65))}) for n in ('neck', 'head')]; n = hard(joints.check(rig, quiet=True)); expect(len(n) == 1 and '130' in n[0] and 'neck' in n[0], f'a small nod that was meant lets a broken neck pass: {n}')
    _, rig = person(); m.clip(rig, 'b'); m.pose(rig, 'shin.L', {1: (0, 0, 0), 10: (-40, 0, 0), 20: (0, 0, 0)}, meant=True); joints._key(rig, 'shin.L', {10: Quaternion((1, 0, 0), math.radians(-70))}); expect(hard(joints.check(rig, quiet=True)), 'more than was meant is let through')
    m.pose(rig, 'shin.L', {10: (-40, 0, 0)}, meant=True); joints._key(rig, 'shin.L', {30: Quaternion((1, 0, 0), math.radians(-40)), 40: Quaternion()}); expect(hard(joints.check(rig, quiet=True)), 'meant at frame 10 is not meant at frame 30'); m.pose(rig, 'shin.L', {10: (5, 0, 0), 30: (5, 0, 0)}); expect('meant' not in rig.animation_data.action, 'keyed again, and still remembered as meant')


@case('the check reads clips on a track too, and says what it has no number for')
def _():
    _, rig = person(); a = m.clip(rig, 'a'); m.pose(rig, 'shin.L', {1: (0, 0, 0), 10: (-60, 0, 0), 20: (0, 0, 0)}, meant=True); ad = rig.animation_data; del a['meant']; ad.action = None; track = ad.nla_tracks.new(); strip = track.strips.new('a', 31, a); strip.action_slot = a.slots[0]
    n = hard(joints.check(rig, quiet=True)); expect(len(n) == 1 and 'frame 40' in n[0], f'a clip on a track: {n}'); track.mute = True; bpy.context.scene.frame_set(1); expect(not joints.check(rig, quiet=True), 'a muted track does not play')
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()) as o: joints.check(rig)
    expect('Not judged' in o.getvalue() and 'wrist' in o.getvalue() and 'every joint' not in o.getvalue(), f'{o.getvalue()}')


@case('rigs with the names of Mixamo and of Rigify are read, a dinosaur is not taken for a person, and a rig that cannot be read is said')
def _():
    import io, contextlib
    bones = f.body(1.7, 7.5).bones; mix = {'hips': 'Hips', 'spine': 'Spine', 'chest': 'Spine1', 'neck': 'Neck', 'head': 'Head'}
    for s, q in (('.L', 'Left'), ('.R', 'Right')): mix.update({a + s: q + b_ for a, b_ in (('clavicle', 'Shoulder'), ('upper arm', 'Arm'), ('forearm', 'ForeArm'), ('hand', 'Hand'), ('thigh', 'UpLeg'), ('shin', 'Leg'), ('foot', 'Foot'), ('toe', 'ToeBase'))})
    rigify = {'hips': 'spine', 'spine': 'spine.001', 'chest': 'spine.003', 'neck': 'spine.004', 'head': 'spine.006', **{a + s: b_ + s for s in ('.L', '.R') for a, b_ in (('clavicle', 'shoulder'), ('upper arm', 'upper_arm'), ('forearm', 'forearm'), ('hand', 'hand'), ('thigh', 'thigh'), ('shin', 'shin'), ('foot', 'foot'), ('toe', 'toe'))}}
    def named(names, more=None, **kw): reset(); return m.rig('rig', {**{names[k]: (a, b_, names.get(up)) for k, (a, b_, up) in bones.items() if k in names}, **(more or {})}, **kw)
    top = bones['head'][1]; face = {f'{n}{s}': (tuple(Vector(bones[at][0]) + Vector((w * .05, 0, 0))), tuple(Vector(bones[at][0]) + Vector((w * .1, -.05, .05))), rigify[at]) for s, w in (('.L', 1), ('.R', -1)) for n, at in (('pelvis', 'hips'), ('forehead', 'head'), ('breast', 'chest'))}
    for names, more in (({k: 'mixamorig:' + v for k, v in mix.items()}, None), (mix, None), (rigify, face)):
        rig = named(names, more); p = joints.person(rig); expect(p and p.bone['hips'] == names['hips'] and p.bone['chest'] == names['chest'] and p.bone['head'] == names['head'] and p.bone['neck'] == names['neck'], f'{p and p.bone}'); e = said(lambda: m.pose(rig, names['shin.L'], {1: (-90, 0, 0)})); expect('bends backward' in e, f'{names["shin.L"]}: {e}')
        e = said(lambda: m.pose(rig, names['thigh.R'], {1: (-175, 0, 0)})); expect('lifts the thigh forward' in e, f'{names["thigh.R"]}: {e}'); w, r = walks(rig); expect(not r['notes'], f'{r["notes"]}')
    odd = {'armX.L': bones['upper arm.L'], 'armX.R': bones['upper arm.R'], 'legX.L': bones['thigh.L'], 'legX.R': bones['thigh.R'], 'knee.X': bones['shin.L']}; reset(); rig = m.rig('rig', {k: (a, b_, None) for k, (a, b_, _) in odd.items()})
    with contextlib.redirect_stdout(io.StringIO()) as o: m.pose(rig, 'legX.L', {1: (-10, 0, 0)}); m.pose(rig, 'legX.L', {1: (-12, 0, 0)})
    expect(o.getvalue().count('not held against') == 1, f'said once: {o.getvalue()}')
    reset(); rex = {'hips': ((0, 0, 1.5), (0, -.3, 1.55), None), 'spine': ((0, -.3, 1.55), (0, -.7, 1.65), 'hips'), 'chest': ((0, -.7, 1.65), (0, -1.1, 1.75), 'spine'), 'neck': ((0, -1.1, 1.75), (0, -1.3, 2), 'chest'), 'head': ((0, -1.3, 2), (0, -1.8, 2), 'neck')}
    for s, w in (('.L', 1), ('.R', -1)):
        P = [Vector((w * .25, 0, 1.5)), Vector((w * .28, -.45, .95)), Vector((w * .28, .25, .5)), Vector((w * .28, 0, .08)), Vector((w * .28, -.3, .03))]; rex.update({n + s: (tuple(a), tuple(b_), up + (s if up != 'hips' else '')) for n, up, a, b_ in zip(('thigh', 'shin', 'foot', 'toe'), ('hips', 'thigh', 'shin', 'foot'), P, P[1:])})
        A = [Vector((w * .2, -1, 1.5)), Vector((w * .25, -1.1, 1.3)), Vector((w * .25, -1.3, 1.25)), Vector((w * .25, -1.4, 1.2))]; rex.update({n + s: (tuple(a), tuple(b_), up + (s if up != 'chest' else '')) for n, up, a, b_ in zip(('upper arm', 'forearm', 'hand'), ('chest', 'upper arm', 'forearm'), A, A[1:])})
    rig = m.rig('rex', rex); n = joints.check(rig, quiet=True); expect(joints.person(rig) is None and [x.severity for x in n] == ['note'] and 'upright' in n[0], f'{n}'); expect(not said(lambda: m.pose(rig, 'foot.L', {1: (-50, 0, 0)})), 'a dinosaur is refused a pose by the limits of a person')


@case('a helper that refuses leaves no key at all, and asks the whole joint: one bone may not pass what two together cannot do')
def _():
    _, rig = person(); m.clip(rig, 'a'); keys = lambda: sum(len(c.keyframe_points) for c in m.of(rig))
    for name, call in (('look', lambda: joints.look(rig, {1: (0, 0, 0), 9: (0, 120, 0)})), ('raise_arm', lambda: joints.raise_arm(rig, 'L', {1: 0, 9: 150}, ahead=-90)), ('raise_arm with an elbow', lambda: joints.raise_arm(rig, 'L', {1: 0, 9: 90}, elbow={1: 0, 9: -60})), ('bend_knee', lambda: joints.bend_knee(rig, 'L', {1: 0, 9: -60}))):
        e = said(call); expect('Nothing was keyed' in e and name.split()[0] in e, f'{name}: {e}'); expect(not keys(), f'{name} left {keys()} keys')
    joints.look(rig, {1: (0, 0, 0), 9: (0, 120, 0)}, meant=True); expect(keys() and not hard(joints.check(rig, quiet=True)), 'a look that is meant')
    odd = {n: f'b{i}' for i, n in enumerate(f.body(1.6, 6).bones)}; reset(); rig = m.rig('rig', {odd[n]: (a, b_, odd.get(up)) for n, (a, b_, up) in f.body(1.6, 6).bones.items()}); m.clip(rig, 'a')      # names that say nothing
    N = {k + s: odd[n + s] for s in ('.L', '.R') for k, n in (('arm', 'upper arm'), ('low', 'forearm'), ('hand', 'hand'), ('leg', 'thigh'), ('shin', 'shin'), ('foot', 'foot'), ('toe', 'toe'))}; N.update(hips=odd['hips'], spine=odd['spine'], chest=odd['chest'], neck=odd['neck'], head=odd['head'])
    for name, call in (('bend_knee', lambda **kw: joints.bend_knee(rig, 'L', {1: 0, 9: -60}, names=N, **kw)), ('look', lambda **kw: joints.look(rig, {1: (0, 0, 0), 9: (0, 120, 0)}, names=N, **kw)), ('raise_arm', lambda **kw: joints.raise_arm(rig, 'L', {1: 0, 9: 90}, elbow={1: 0, 9: -60}, names=N, **kw))):
        e = said(call); expect('Nothing was keyed' in e and not keys(), f'{name} with names=: {e}')
    joints.look(rig, {1: (0, 0, 0), 9: (0, 120, 0)}, names=N, meant=True); expect(not hard(joints.check(rig, quiet=True, names=N)), 'a look that is meant, with names='); w = gait.walk(rig, names=N); r = gait.walk_notes(rig, quiet=True, names=N); expect(not r['notes'], f'{r["notes"]}')


@case('a raised arm with a bent elbow begins hanging straight, its turn is towards standing up, and ahead and turn may change on the way')
def _():
    for s, w, rest in (('L', 1, 35), ('R', -1, 35), ('L', 1, 0), ('R', -1, 70)):
        reset(); _, rig = person(arms=rest); m.clip(rig, 'a'); joints.raise_arm(rig, s, {1: 0, 12: 90}, elbow=90, turn=90); low = lambda k: (bpy.context.scene.frame_set(k), (rig.pose.bones['forearm.' + s].tail - rig.pose.bones['forearm.' + s].head).normalized())[1]
        expect(low(1).z < -.99, f'{s}: at the start the forearm points {low(1)[:]}'); expect(low(12).z > .99, f'{s}: a wave has its forearm up, not {low(12)[:]}'); expect(not hard(joints.check(rig, quiet=True)), f'{hard(joints.check(rig, quiet=True))}')
        reset(); _, rig = person(arms=rest); m.clip(rig, 'a'); joints.raise_arm(rig, s, {1: 90, 20: 90, 30: 90}, ahead={1: 0, 20: 0, 30: 90}, elbow={1: 90, 30: 90}, turn={1: 0, 20: 90, 30: 0}); arm = lambda k: (bpy.context.scene.frame_set(k), (rig.pose.bones['upper arm.' + s].tail - rig.pose.bones['upper arm.' + s].head).normalized())[1]
        near(arm(1).x * w, 1, .01, f'{s}: to the side'); near(-arm(30).y, 1, .01, f'{s}: to the front'); near(-low(1).y, 1, .02, f'{s}: forearm ahead'); near(low(20).z, 1, .02, f'{s}: forearm up'); near(low(30).z, 1, .02, f'{s}: a forearm bent up from an arm held out to the front')


@case('a head looks and tilts to the side it is asked, and the nod is shared as the joints of a neck share it')
def _():
    _, rig = person(); m.clip(rig, 'a'); joints.look(rig, {1: (30, 0, 0), 2: (-40, 0, 0), 3: (0, 0, 30), 4: (0, 30, 0)}); own = lambda n: math.degrees(rig.pose.bones[n].rotation_quaternion.angle); head = lambda k: (bpy.context.scene.frame_set(k), joints._turned(joints.person(rig), 'head'))[1]
    expect(head(1) @ Vector((0, 0, 1)) @ Vector((0, -1, 0)) > .45, 'a nod goes forward'); near(own('head') / 30, .22, .01, "the head's share of a nod"); near(own('neck') / 30, .78, .01, "the neck's share of a nod"); head(2); near(own('head') / 40, .41, .01, "the head's share of looking up")
    expect((head(3) @ Vector((0, 0, 1))).x > .45, 'a tilt to the left leans the head to the left'); near(own('head') / 30, .5, .01, "the head's half of a tilt"); near(own('neck') / 30, .5, .01, "the neck's half"); expect((head(4) @ Vector((0, -1, 0))).x > .45, 'a turn to the left looks to the left')


@case('a raised arm takes its collarbone with it, late, and ends where it was asked; a turned head shares the turn with the neck')
def _():
    _, rig = person(); m.clip(rig, 'a'); joints.raise_arm(rig, 'L', {1: 0, 10: 30, 30: 117, 40: 180}, ahead=0); joints.look(rig, {1: (0, 0, 0), 30: (0, 60, 0)}); own = lambda n: math.degrees(rig.pose.bones[n].rotation_quaternion.angle)
    bpy.context.scene.frame_set(10); expect(own('clavicle.L') < .5, f'the collarbone moved {own("clavicle.L"):.1f} degrees before the arm was at 30')
    bpy.context.scene.frame_set(30); near(own('clavicle.L'), 10, .5, 'collarbone with the arm at 117'); near(own('neck'), 30, 1, "the neck's half of the turn"); near(own('head'), 30, 1, "the head's half")
    bpy.context.scene.frame_set(40); pb = rig.pose.bones['upper arm.L']; expect((pb.tail - pb.head).normalized().z > .995, f'straight up: {(pb.tail - pb.head).normalized()}')


@case('a bow is shared between back and hips, back first, with the feet on the ground and the weight over them')
def _():
    _, rig = person(bind=True); m.clip(rig, 'a'); foot = rig.pose.bones['foot.L'].head.copy(); joints.bend(rig, {1: 0, 20: 90}); sc = bpy.context.scene; nod = lambda n: math.degrees(joints._turned(joints.person(rig), n).to_euler().x); first = None
    for k in range(1, 21):
        sc.frame_set(k); near((rig.pose.bones['foot.L'].head - foot).length, 0, .0005, f'the foot slid at frame {k}'); r = joints.balance(rig, quiet=True); expect(r['inside'] > .02, f'frame {k}: the weight stands {r["inside"]:.3f} inside the feet')
        if first is None and nod('chest') > 12: first = (nod('chest') - nod('hips')) / nod('chest')
    near(nod('chest'), 90, 1, 'the chest'); expect(first > .6, f'the back gives {first:.0%} of the start of the bow'); between((nod('chest') - nod('hips')) / 90, .47, .57, "the back's share of the whole bow")
    joints.bend(rig, {1: 0, 20: 90, 40: 0}); sc.frame_set(20); hips, back = nod('hips'), nod('chest') - nod('hips'); sc.frame_set(28); up_ = hips - nod('hips'), back - (nod('chest') - nod('hips')); expect(sum(up_) > 15 and up_[0] > 1.3 * up_[1], f'on the way up the hips go first: they give {up_[0]:.0f} degrees and the back {up_[1]:.0f}')
    expect('110' in said(lambda: joints.bend(rig, {1: 0, 20: 120})) and not said(lambda: joints.bend(rig, {1: 0, 20: 110})), 'a bow past the floor')


@case('a held pose that would fall over is found')
def _():
    _, rig = person(bind=True); expect(joints.balance(rig, quiet=True)['inside'] > .02, 'a figure that stands is in balance'); m.clip(rig, 'a')
    m.pose(rig, 'thigh.L', {1: (-90, 0, 0)}); m.pose(rig, 'shin.L', {1: (90, 0, 0)}); bpy.context.scene.frame_set(1); r = joints.balance(rig, quiet=True); expect(r['feet'] == ['.R'] and r['inside'] < 0 and 'falls over' in r['notes'][0], f'on one leg with the hips left in the middle: {r}')
    m.pose(rig, 'hips', {1: (0, 0, 0)}, move={1: (rig.pose.bones['foot.R'].head.x, 0, 0)}); bpy.context.scene.frame_set(1); leg = rig.pose.bones['thigh.R']; expect(leg.head.x < rig.data.bones['thigh.R'].head_local.x - .03, 'the hips were to move')


@case('what touches the ground carries the weight: a figure that lies, sits or stands on its hands is judged by its skin, and a bare skeleton is not judged')
def _():
    body, rig = person(bind=True); m.clip(rig, 'a')
    def rests(**turns):
        for n, t_ in turns.items(): m.pose(rig, n.replace('__', '.').replace('_', ' '), {1: t_})
        bpy.context.scene.frame_set(1); dg = bpy.context.evaluated_depsgraph_get(); e = body.mesh.evaluated_get(dg); me = e.to_mesh(); low = min((e.matrix_world @ v.co).z for v in me.vertices); e.to_mesh_clear(); rig.location.z -= low; bpy.context.view_layer.update(); return joints.balance(rig, quiet=True)
    r = rests(hips=(-90, 0, 0)); expect(r['inside'] > .02 and not r['notes'], f'on its back: {r}')
    r = rests(hips=(0, 0, 0), thigh__L=(-90, 0, 0), thigh__R=(-90, 0, 0)); expect(r['inside'] > 0 and not r['notes'], f'sitting with its legs ahead: {r}'); r = rests(hips=(-25, 0, 0), thigh__L=(-20, 0, 0), thigh__R=(-20, 0, 0)); expect('falls over' in r['notes'][0], f'leaning back on its heels: {r}')
    reset(); _, rig = person(); expect(joints.balance(rig, quiet=True)['inside'] > .02, 'a skeleton that stands'); m.clip(rig, 'a'); m.pose(rig, 'hips', {1: (-90, 0, 0)}); bpy.context.scene.frame_set(1); r = joints.balance(rig, quiet=True); expect(r['inside'] is None and [x.severity for x in r['notes']] == ['note'], f'a skeleton that lies: {r}')


@case('in a bow the arms hang straight down when asked, however they were drawn')
def _():
    for rest in (0, 38, 70):
        reset(); _, rig = person(7.5, 1.7, arms=rest); m.clip(rig, 'a'); joints.bend(rig, {1: 0, 20: 80}, hang=True)
        for k in (1, 9, 20):
            bpy.context.scene.frame_set(k)
            for s in ('.L', '.R'): pb = rig.pose.bones['upper arm' + s]; a = math.degrees((pb.tail - pb.head).angle(Vector((0, 0, -1)))); expect(a < 16, f'arms drawn at {rest}: {s} stands {a:.0f} degrees from hanging at frame {k}')


@case('hips and neck are bound over a wider band than elbows, and one bone can be given its own')
def _():
    got = {}
    for limbs in (1.0, 1.3):
        reset(); body, rig = person(bind=True, limbs=limbs); got[limbs] = {k: rc.stress(rig, body.mesh, bones=[k] if k == 'neck' else [k + '.L', k + '.R'], quiet=True)['pinch'] for k in ('thigh', 'neck')}
    metric('6 heads: smallest face kept at the hip', got[1.0]['thigh'], better='higher'); metric('6 heads: smallest face kept at the neck', got[1.0]['neck'], better='higher'); metric('limbs a third thicker: smallest face kept at the hip', got[1.3]['thigh'], better='higher')
    expect(got[1.0]['thigh'] > .37 and got[1.0]['neck'] > .4 and got[1.3]['thigh'] > .25, f'{got}')
    reset(); body, rig = person(); share = {}
    for blend in (1.3, {'shin.L': 3.5}):
        m.bind_auto(body.mesh, rig, blend=blend); share[str(blend)] = {s: sum(1 for v in body.mesh.data.vertices for g in v.groups if body.mesh.vertex_groups[g.group].name == 'shin' + s and .1 < g.weight < .9) for s in ('.L', '.R')}
    a, b_ = share.values(); expect(b_['.L'] > a['.L'] * 1.04 and abs(b_['.R'] - a['.R']) < a['.R'] * .02, f'a wider blend for the left shin alone: {share}')


def walks(rig, **kw):
    w = gait.walk(rig, **kw); return w, gait.walk_notes(rig, quiet=True)


@case('a walk goes as people walk, from chibi to adult, thin and heavy', slow=True)
def _():
    worst = 0
    for heads, build in ((2.5, {}), (3, {}), (3.5, {}), (4.5, {}), (6, {}), (7.5, {}), (7.5, dict(limbs=1.3)), (6, dict(limbs=.8)), (6, dict(arms=70))):
        reset(); body, rig = person(heads, .9 if heads < 4 else 1.7, True, **build); w, r = walks(rig); name = f'{heads} heads {build}'
        expect(not r['notes'], f'{name}: {r["notes"]}'); expect(m.check_loop(rig, w['frames'], posed=True), f'{name}: does not close'); n = hard(joints.check(rig, quiet=True)); expect(not n, f'{name}: {n}'); worst = max(worst, r['slide'])
        for x in r['stance'].values(): between(x, .56, .66, f'{name}: share of stance')
        if heads >= 6:
            for P in r['knees'].values(): expect(len(P) == 2, f'{name}: knee bends at {P}'); between(P[0], .1, .25, f'{name}: first bend'); between(P[1], .68, .85, f'{name}: second bend')
            between(r['rise'], .03, .06, f'{name}: rise of the hips'); between(r['highest'], .4, .7, f'{name}: hips highest')
    metric('walk: the furthest a standing foot creeps, share of the leg', worst, better='lower')


@case('a walk that travels keeps its feet where they stand, in the room, turned, scaled and on a second call')
def _():
    _, rig = person(bind=True); rig.matrix_world = Matrix.Translation((1, 2, 0)) @ Matrix.Rotation(.9, 4, 'Z') @ Matrix.Scale(2.5, 4); bpy.context.view_layer.update(); sc = bpy.context.scene; sc.frame_set(7); own = [o.name for o in bpy.data.objects]
    w, r = walks(rig, travel=True); expect(not r['notes'], f'{r["notes"]}'); first = [tuple(k.co) for c in m.of(rig) for k in c.keyframe_points]; w, r = walks(rig, travel=True)
    again = [tuple(k.co) for c in m.of(rig) for k in c.keyframe_points]; expect(len(again) == len(first) and max(abs(x - y) for p, q in zip(first, again) for x, y in zip(p, q)) < 1e-4, 'a second call gives another walk')
    expect('meant' not in w['action'], 'a walk that is keyed by a helper is still asked about its joints'); expect(sc.frame_current == 7 and [o.name for o in bpy.data.objects] == own, 'the scene was changed'); sc.frame_set(w['start']); a = rig.pose.bones['hips'].head.copy(); sc.frame_set(w['end']); near((rig.pose.bones['hips'].head - a).length, w['stride'], .001, 'how far a cycle goes')
    n = w['frames'] - 8; w = gait.walk(rig, frames=n); expect(tuple(w['action'].frame_range) == (1, 1 + n), f'a shorter walk of the same name keeps old keys: {tuple(w["action"].frame_range)}'); expect(not any(c.data_path == 'pose.bones["root"].location' and abs(k.co[1]) > 1e-6 for c in m.of(rig) for k in c.keyframe_points), 'a walk on the spot still travels'); expect(m.export_gltf(out('walk_again.glb'), rig)['closed'] == {'walk': True}, 'keyed again, the clip does not close in the file')


@case('a walk exports as a clip of one cycle that closes')
def _():
    body, rig = person(bind=True); w = gait.walk(rig); r = m.export_gltf(out('walk.glb'), rig); expect(r['closed'] == {'walk': True} and not r['notes'], f'{r}'); near(r['animations']['walk'], w['frames'] / 24, .01, 'seconds in the file')


@case('each fault of a walk is named: sliding, arms with the legs, hips out of step, stiff knees, feet that stay down')
def _():
    def shift(rig, bone, part, by, n):                         # the keys of one bone, moved round the cycle by this many frames
        for c in m.of(rig):
            if f'"{bone}"' in c.data_path and c.data_path.endswith(part): V = [k.co[1] for k in c.keyframe_points][:-1]; V = V[-by:] + V[:-by]; [setattr(k, 'co', (k.co[0], v)) for k, v in zip(c.keyframe_points, V + V[:1])]
    def fault(change, words, **kw):
        rig.animation_data_clear(); [bpy.data.actions.remove(a) for a in list(bpy.data.actions)]; w = gait.walk(rig); change(rig, w['frames']); r = gait.walk_notes(rig, quiet=True, **kw); expect(any(words in x for x in r['notes']), f'not said: {words}. {r}'); expect(all(x.fix for x in r['notes']), 'a note without its fix')
    speed = []; reset(); _, rig = person(bind=True); speed.append(gait.walk(rig)['speed'])
    fault(lambda r, n: None, 'foot slides', ground=speed[0] * .7)
    fault(lambda r, n: [shift(r, b_ + s_, 'rotation_quaternion', n // 2, n) for b_ in ('upper arm', 'forearm') for s_ in ('.L', '.R')], 'arm swings with')
    fault(lambda r, n: shift(r, 'hips', 'location', n // 4, n), 'hips are not highest')
    def plain(keys):
        rig.animation_data_clear(); m.clip(rig, 'plain'); [m.pose(rig, b_, k) for b_, k in keys.items()]; return gait.walk_notes(rig, quiet=True)['notes']
    swing = {1: (-25, 0, 0), 13: (18, 0, 0), 25: (-25, 0, 0)}; other = {1: (18, 0, 0), 13: (-25, 0, 0), 25: (18, 0, 0)}
    n = plain({'thigh.L': swing, 'thigh.R': other, 'shin.L': {1: (0, 0, 0), 19: (50, 0, 0), 25: (0, 0, 0)}, 'shin.R': {1: (0, 0, 0), 7: (50, 0, 0), 13: (0, 0, 0), 25: (0, 0, 0)}}); expect(any('knee bends once' in x for x in n), f'{n}')
    n = plain({'thigh.L': swing, 'thigh.R': other}); expect(any('never bends more' in x for x in n), f'{n}')
    n = plain({'upper arm.L': swing, 'upper arm.R': other, 'head': {1: (0, 0, 0), 25: (0, 0, 0)}}); expect(any('never leaves the ground' in x for x in n) and not any('stay at one height' in x for x in n), f'{n}')
    rig.animation_data_clear(); [bpy.data.actions.remove(a) for a in list(bpy.data.actions)]; w = gait.walk(rig); film, b_, _, _ = gait._film(rig, None, None, None, 4); film = film[:-1]; N = len(film)
    def stands(a, c):                                          # the same film with each foot on the ground from a to c of its cycle
        new = [{**x, 'low': {s: 0.0 if a <= (i / N + late) % 1 < c else 1.0 for s, late in (('.L', 0), ('.R', .5))}} for i, x in enumerate(film)]; return gait._cycle(rig, new, b_, w['speed'], 24)['notes']
    for share in (.5, .72, .8): n = [x for x in stands(0, share) if 'stands for' in x]; expect(len(n) == 2 and 'left' in n[0] and 'right' in n[1], f'a stance of {share:.0%}: {n}')
    expect(not any('stands for' in x or 'both feet' in x for x in stands(0, .61)), f'{stands(0, .61)}'); n = [x for x in stands(0, .53) if 'both feet are on the ground for only' in x]; expect(len(n) == 1, f'feet that are hardly down together: {stands(0, .53)}')
    for odd in (25, 27): F = gait._Figure(rig, None, 'walk'); W = gait._Walk(F, gait.STRIDE * F.k, odd); at = W.off['.L'] * odd, (W.off['.R'] + .5) * odd; expect(all(abs(x - round(x)) < 1e-6 for x in at), f'{odd} frames: the toes leave at {at}, between two frames')
    def flat(rig, n): [setattr(k, 'co', (k.co[0], 0)) for c in m.of(rig) if '"hips"' in c.data_path and c.data_path.endswith('location') for k in c.keyframe_points]
    fault(flat, 'stay at one height'); rig.animation_data_clear(); [bpy.data.actions.remove(a) for a in list(bpy.data.actions)]; _, r = walks(rig, stride=.6); expect(not r['notes'], f'short steps: {r["notes"]}')


@case('a jump hangs as long as its height asks and is taken up by the knees, from chibi to adult', slow=True)
def _():
    for heads, height, tall in ((2.5, None, .9), (4.5, None, 1.3), (7.5, None, 1.7)):      # the heights: 'while the feet are on the ground'
        reset(); body, rig = person(heads, tall, True); w = gait.jump(rig, height); r = gait.jump_notes(rig, quiet=True); name = f'{heads} heads, {height}'; n = hard(joints.check(rig, quiet=True)) + r['notes']
        expect(not n, f'{name}: {n}'); near(r['air'], r['due'], 1.25 / 24, f'{name}: air'); near(w['air'], math.sqrt(8 * w['height'] / 9.81), .06, f'{name}: gravity'); expect(r['give'] > 35, f'{name}: knees give {r["give"]:.0f}'); expect(m.check_loop(rig, w['end'] - w['start'], posed=True), f'{name}: does not come back')
    expect('athletes' in said(lambda: gait.jump(rig, 5)), 'five metres are no jump'); expect('stride' in said(lambda: gait.walk(rig, stride=9)), 'nine metres are no stride')


@case('a jump that floats, falls like a stone or lands on stiff legs is named')
def _():
    def jump(keys): reset(); _, rig = person(bind=True); m.clip(rig, 'plain'); m.pose(rig, 'hips', move=keys); return gait.jump_notes(rig, quiet=True)
    r = jump({1: (0, 0, 0), 16: (0, 0, .3), 31: (0, 0, 0), 40: (0, 0, 0)}); expect(any('floats' in x for x in r['notes']) and any('knees bend only' in x for x in r['notes']), f'{r}')
    r = jump({1: (0, 0, 0), 4: (0, 0, .5), 7: (0, 0, 0), 20: (0, 0, 0)}); expect(any('falls too fast' in x for x in r['notes']), f'{r}')
    r = jump({1: (0, 0, 0), 9: (0, 0, 0)}); expect(any('off the ground' in x for x in r['notes']), f'{r}')


def lean(rig, a, b_=None):
    """Degrees ahead of hanging at which a bone, or two places, stand now."""
    P = rig.pose.bones; d = (P[b_].head if b_ else P[a].tail) - P[a].head; return math.degrees(math.atan2(-d.y, -d.z))


@case('the walk keeps the measured curves: knee, thigh, ankle, pelvis, trunk, and no foot under the ground or leg in the other', slow=True)
def _():
    from mathutils.bvhtree import BVHTree
    body, rig = person(7.5, 1.7, True); sc = bpy.context.scene; w = gait.walk(rig); P = {k: [] for k in ('knee', 'thigh', 'ankle', 'foot')}; n = w['frames']
    for k in range(n):
        sc.frame_set(1 + k); A = joints.angles(rig); P['knee'].append(A['knee', '.L']['bend'] - A['knee', '.L']['bend backward']); P['thigh'].append(lean(rig, 'thigh.L', 'shin.L')); P['ankle'].append(A['ankle', '.L']['bend up'] - A['ankle', '.L']['point'])
        t_ = joints._turned(joints.person(rig), 'chest') @ Vector((0, 0, 1)); between(-t_.y, .03, .08, f'frame {1 + k}: the trunk leans ahead a little')
        L, R = (rig.pose.bones['thigh' + s].head.z for s in ('.L', '.R'))
        if k == round(.2 * n): expect(L > R + .003, f'the pelvis drops on the side of the swinging leg: left {L:.3f}, right {R:.3f} over the left leg')
    off = [abs(a - gait._at(gait.KNEE, k / n)) for k, a in enumerate(P['knee'])]; swing = off[round(.6 * n):]; stance = off[round(.3 * n):round(.6 * n)]; metric('walk: the knee against its measured curve in the swing, degrees at most', max(swing), better='lower')
    expect(max(swing) < 5 and max(stance) < 5 and max(off) < 11, f'knee against its table: {[round(x) for x in off]}'); top = max(P['thigh']); between(top, 20, 32, 'the thigh at its highest'); expect(top - P['thigh'][0] < 7, f'the thigh drops {top - P["thigh"][0]:.0f} degrees before the heel lands')
    half = P['thigh'][round(.6 * n):round(.88 * n)]; expect(all(b_ > a - .5 for a, b_ in zip(half, half[1:])), f'the thigh comes forward in one sweep: {[round(x) for x in half]}'); expect(max(P['ankle']) < 16.5, f'the ankle folds up {max(P["ankle"]):.0f} degrees'); expect(not [x for x in joints.check(rig, quiet=True)], f'{joints.check(rig, quiet=True)}')
    look = {}                                                  # arms, elbows, ribs and head on the two frames a foot lands
    for k in (1, 1 + n // 2):
        sc.frame_set(k); A = joints.angles(rig); p_ = joints.person(rig); across = lambda b_: math.degrees(math.atan2((v := joints._turned(p_, b_) @ Vector((0, -1, 0))).x, -v.y)); look[k] = [lean(rig, 'upper arm.L'), lean(rig, 'upper arm.R'), A['elbow', '.L']['bend'], A['elbow', '.R']['bend'], across('chest'), across('hips'), across('head')]
    a, b_ = look.values(); between((a[1] - b_[1]) / 2, 13, 18, 'an arm swings each way'); between((b_[0] - a[0]) / 2, 13, 18, 'and the other one'); between((a[0] + b_[0]) / 2, -8, -2, 'the middle of the swing lies a little behind hanging'); between(a[2], 8, 20, 'the elbow of the arm behind'); between(a[3], 36, 48, 'the elbow of the arm ahead')
    between(a[4] - b_[4], 3, 8, 'the ribs turn to the left as the left foot lands, against the pelvis'); between(b_[5] - a[5], 8, 12, 'the pelvis to the right'); expect(abs(a[6]) < .7 and abs(b_[6]) < .7, f'the head looks ahead: {a[6]:.1f}, {b_[6]:.1f}')
    for heads, tall in ((7.5, 1.7), (3.5, .9), (2.5, .9)):
        reset(); body, rig = person(heads, tall, True); sc = bpy.context.scene; w = gait.walk(rig); own = [max(v.groups, key=lambda g: g.weight, default=None) for v in body.mesh.data.vertices]; own = [body.mesh.vertex_groups[g.group].name if g else '' for g in own]
        side = {s: {i for i, x in enumerate(own) if x in ('shin' + s, 'foot' + s, 'toe' + s)} for s in ('.L', '.R')}; deep = 0.0; sink = 0.0; flat = min(v.co.z for v in body.mesh.data.vertices)
        for k in range(1, w['end']):
            sc.frame_set(k); e = body.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); V = [e.matrix_world @ v.co for v in me.vertices]; sink = max(sink, flat - min(v.z for v in V)); T = BVHTree.FromPolygons(V, [tuple(x.vertices) for x in me.polygons if all(i in side['.R'] for i in x.vertices)])
            for i in side['.L']:
                q, no, _, d = T.find_nearest(V[i], .05)
                if q and (V[i] - q).dot(no) < 0: deep = max(deep, d)
            e.to_mesh_clear()
        expect(deep < .001, f'{heads} heads: one leg stands {deep * 1000:.0f} mm in the other'); expect(sink < .0045 * tall, f'{heads} heads: a foot goes {sink * 1000:.1f} mm into the ground')


@case('a walk takes its time from its stride, and one that nobody can walk is refused or said')
def _():
    _, rig = person(7.5, 1.7); a, b_, c = (gait.walk(rig, stride=x) for x in (.9, None, 1.7)); expect(a['frames'] > b_['frames'] + 4 > c['frames'] + 4 and a['speed'] < b_['speed'] < c['speed'], f'{[x["frames"] for x in (a, b_, c)]} frames')
    e = said(lambda: gait.walk(rig, frames=8)); expect('Froude' in e and 'Nothing was keyed' in e, f'{e}'); w, r = walks(rig); expect(.2 < r['froude'] < .3 and abs(r['froude'] - w['froude']) < .01, f'an ordinary walk: {r["froude"]} and {w["froude"]}')
    fast = {}
    for n in (16, 10):                                        # the same walk played faster, as anyone may key it
        reset(); _, rig = person(7.5, 1.7); w = gait.walk(rig); act = rig.animation_data.action
        for c_ in m.of(rig):
            for k in c_.keyframe_points: k.co[0] = 1 + (k.co[0] - 1) * n / w['frames']
        act['to'] = 1 + n; del act['ground']; fast[n] = gait.walk_notes(rig, quiet=True)['notes']
    expect([x.severity for x in fast[16] if 'Froude' in x] == ['note'] and [x.severity for x in fast[10] if 'Froude' in x] == ['should fix'], f'{fast}')


@case('two cycles of a good walk are a good walk, and a fault in one of them is found')
def _():
    _, rig = person(7.5, 1.7, True); w = gait.walk(rig); n = w['frames']; act = rig.animation_data.action
    for c in m.of(rig):
        keys = [tuple(k.co) for k in c.keyframe_points]; c.keyframe_points.add(len(keys) - 1)
        for k, (x, y) in zip(list(c.keyframe_points)[len(keys):], keys[1:]): k.co = (x + n, y); k.interpolation = 'LINEAR'
        c.update()
    act['to'] = 1 + 2 * n; r = gait.walk_notes(rig, quiet=True); expect(r['cycles'] == 2 and not r['notes'], f'{r}')
    for c in m.of(rig):                                       # the arms of the second cycle half a cycle late
        if 'arm.' in c.data_path:
            V = [k.co[1] for k in c.keyframe_points][:n]
            for k in c.keyframe_points:
                if k.co[0] > n + 1: k.co[1] = V[(round(k.co[0]) - 1 + n // 2) % n]
            c.update()
    r = gait.walk_notes(rig, quiet=True); expect(any('begins at frame 25, one of 2' in x and 'arm swings with' in x for x in r['notes']), f'{r}')


@case('walk and jump stop before the first key at a rig they cannot move: Euler bones, feet on IK, controls, a clip made by hand')
def _():
    def fails(change, *words):
        reset(); _, rig = person(); change(rig)
        for call in (gait.walk, gait.jump): old = len(bpy.data.actions); e = said(lambda: call(rig)); expect(all(x in e for x in words), f'{call.__name__}, {words}: {e}'); expect(len(bpy.data.actions) == old and not any(c.keyframe_points for c in m.of(rig) if 'thigh' in c.data_path), 'a clip was begun')
    fails(lambda r: [setattr(b_, 'rotation_mode', 'XYZ') for b_ in r.pose.bones], 'rotation mode', 'Nothing was keyed'); fails(lambda r: m.ik(r, 'shin.L'), 'IK on shin.L', 'Nothing was keyed')
    def reach(r): c = r.pose.bones['hand.L'].constraints.new('IK'); c.target = bpy.data.objects.new('aim', None); c.chain_count = 3
    fails(reach, 'IK on hand.L', 'upper arm.L'); _, rig = person(); c = rig.pose.bones['foot.R'].constraints.new('COPY_ROTATION'); c.mute = True; w, r = walks(rig); expect(not r['notes'], f'a muted constraint moves nothing: {r["notes"]}')
    fails(lambda r: r.pose.bones['foot.R'].constraints.new('COPY_ROTATION'), 'COPY_ROTATION on foot.R'); fails(lambda r: r.pose.bones['thigh.L'].driver_add('rotation_quaternion', 1), 'a driver')
    def controls(r):
        bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='EDIT'); E = r.data.edit_bones
        for n in ('thigh.L', 'shin.L'): x = E.new('DEF-' + n); x.head, x.tail = E[n].head, E[n].tail; E[n].use_deform = False
        bpy.ops.object.mode_set(mode='OBJECT')
    fails(controls, 'only steer'); _, rig = person(); e = said(lambda: [setattr(rig.pose.bones['head'], 'rotation_mode', 'XYZ'), m.pose(rig, 'head', {1: (0, 0, 10)})]); expect('XYZ' in e or 'rotation mode' in e, f'pose on an Euler bone: {e}')
    reset(); _, rig = person(); m.clip(rig, 'walk'); m.pose(rig, 'head', {1: (0, 0, 0), 60: (0, 0, 20)}); e = said(lambda: gait.walk(rig)); expect('already has a clip called walk' in e, f'{e}'); expect(len(m.of(rig)[0].keyframe_points) == 2, 'the clip made by hand was changed'); gait.walk(rig, name='stroll'); gait.walk(rig, name='stroll')


@case('while the feet are on the ground nothing falls faster than it can, the heels push last, and a jump goes as high as it says: 24, 30 and 60 a second, small and large', slow=True)
def _():
    for fps in (24, 30, 60):
        for height in (.06, .2, .35, .6):
            reset(); sc = bpy.context.scene; sc.render.fps = fps; _, rig = person(7.5, 1.7); w = gait.jump(rig, height); b_ = joints.Body(joints.person(rig)); name = f'{height} m at {fps}'; Z = []; heel = {}
            for k in range(w['start'], w['end'] + 1): sc.frame_set(k); Z.append(b_.weight(joints._stands(b_.p)).z); heel[k] = math.degrees(math.asin((joints._turned(b_.p, 'foot.L') @ Vector((0, -1, 0))).z))
            acc = {w['start'] + i: (Z[i - 1] - 2 * Z[i] + Z[i + 1]) * fps * fps / 9.81 for i in range(1, len(Z) - 1)}
            down = {k: a for k, a in acc.items() if k < w['off'] or k > w['land']}; expect(min(down.values()) > -.7, f'{name}: falls at {-min(down.values()):.2f} g on its feet, frame {min(down, key=down.get)}'); air = [a for k, a in acc.items() if w['off'] < k < w['land']]; expect(all(abs(a + 1) < .03 for a in air), f'{name}: in the air {[round(a, 2) for a in air]}')
            z = lambda k: Z[k - w['start']]; near(max(Z) - z(w['off']), w['height'], .02 * w['height'] + .002 + 9.81 / 8 / fps ** 2, f'{name}: height measured against the one returned'); near(w['height'], height, .04 * height + .015 * 24 / fps, f'{name}: height against the one asked for'); r = gait.jump_notes(rig, quiet=True); expect(not r['notes'] and r['sink'] < .7, f'{name}: {r}'); near(r['height'], w['height'], .012, f'{name}: what the notes measure')
            step = {k: abs(heel[k] - heel[k - 1]) for k in heel if k - 1 in heel and (abs(k - w['off']) < 4 or -2 < k - w['land'] < 4)}; expect(max(step.values()) < 23 * 24 / min(fps, 30), f'{name}: the foot turns {max(step.values()):.0f} degrees in one frame, {max(step, key=step.get)}'); expect(heel[w['land']] < -18 and heel[w['land'] + 1] < -5, f'{name}: toes first, then the heels: {heel[w["land"]]:.0f}, {heel[w["land"] + 1]:.0f}')
            sc.frame_set(w['off']); arm = rig.pose.bones['upper arm.L']; expect((arm.tail - arm.head).normalized().z > .5, f'{name}: the arms are up as the feet leave'); between(joints.angles(rig)['knee', '.L']['bend'], 5, 18, f'{name}: the knee at take-off')
            expect(heel[w['off']] < -28 and heel[w['off'] - 1] < -3, f'{name}: heels {heel[w["off"]]:.0f} at take-off, {heel[w["off"] - 1]:.0f} the frame before'); deep = min(range(w['off'] - w['start']), key=lambda i: Z[i]) + w['start']; expect(heel[deep] > -20, f'{name}: heels up {heel[deep]:.0f} at the bottom')
            for k in range(w['start'], w['end'] + 1): sc.frame_set(k); a = joints.angles(rig)['ankle', '.L']['bend up']; expect(a < 27, f'{name}: the ankle folds {a:.0f} degrees at frame {k}')


@case('a dip that is pulled down faster than a fall is named, and so is a jump of too few frames')
def _():
    import io, contextlib
    _, rig = person(7.5, 1.7); w = gait.jump(rig); act = rig.animation_data.action
    for c in m.of(rig):                                       # the same jump with its dip and push played twice as fast
        for k in c.keyframe_points:
            if k.co[0] < w['off']: k.co[0] = w['off'] - (w['off'] - k.co[0]) / 2
        c.update()
    act['from'] = w['off'] - (w['off'] - w['start']) // 2
    r = gait.jump_notes(rig, quiet=True); expect(r['sink'] > 1.1 and any('as fast as it can fall' in x for x in r['notes']), f'{r}')
    reset(); bpy.context.scene.render.fps = 8; _, rig = person(7.5, 1.7)
    with contextlib.redirect_stdout(io.StringIO()) as o: gait.jump(rig)
    expect('too few to see' in o.getvalue(), f'{o.getvalue()}')
    for height, few in ((.03, True), (.35, False)):
        reset(); _, rig = person(7.5, 1.7)
        with contextlib.redirect_stdout(io.StringIO()) as o: w = gait.jump(rig, height)
        expect(('too few to see' in o.getvalue()) == few and (w['land'] - w['off'] in (3, 4, 5)) == few, f'{height} m, {w["land"] - w["off"]} frames in the air: {o.getvalue()!r}')


@case('up is where the trunk points, not an axis of the armature: the layout of an FBX import, a rig lying on its side and one hung head down move as the upright one does')
def _():
    import io, contextlib
    def moves(rig, names):                                     # every helper and both clips: where the bones then are in the room
        joints._TOLD.clear(); out_ = {}; sc = bpy.context.scene
        for what, call, at in (('arm', lambda: joints.raise_arm(rig, 'L', {1: 0, 12: 120}, ahead=40, elbow=60, turn=50), (1, 12)), ('look', lambda: joints.look(rig, {1: (0, 0, 0), 12: (20, 40, 10)}), (12,)), ('bow', lambda: joints.bend(rig, {1: 0, 12: 70}, hang=True), (6, 12)), ('walk', lambda: gait.walk(rig, travel=True), (1, 8, 20)), ('jump', lambda: gait.jump(rig), (14, 24, 40))):
            if what in ('arm', 'look', 'bow'): m.clip(rig, what)
            call(); expect(not hard(joints.check(rig, quiet=True)), f'{what}: {hard(joints.check(rig, quiet=True))}')
            for k in at: sc.frame_set(k); out_[what, k] = {n: rig.matrix_world @ rig.pose.bones[names.get(n, n)].tail for n in ('head', 'hand.L', 'hand.R', 'foot.L', 'foot.R')}
            if what in ('walk', 'jump'): r = getattr(gait, what + '_notes')(rig, quiet=True); expect(not r['notes'], f'{what}: {r["notes"]}')
        return out_
    def plain(rig, names, size):                               # motion.pose itself: each axis for head, arm and shin, and a move of the hips
        m.clip(rig, 'plain'); rows = [(n, {ax: a}) for n, a in (('head', 20), ('upper arm.L', 30), ('upper arm.R', -30), ('shin.L', 12)) for ax in range(3)] + [('hips', None)]; sc = bpy.context.scene; out_ = {}
        for i, (n, t_) in enumerate(rows):
            if t_: m.pose(rig, names.get(n, n), {10 * i: (0, 0, 0), 10 * i + 5: tuple(t_.get(ax, 0) for ax in range(3)), 10 * i + 9: (0, 0, 0)}, meant=True)
            else: m.pose(rig, names.get(n, n), move={10 * i: (0, 0, 0), 10 * i + 5: (.1 * size, -.2 * size, .05 * size)})
        for i, row in enumerate(rows): sc.frame_set(10 * i + 5); out_[str(row)] = {b_.name: [rig.matrix_world @ x for x in (b_.head, b_.tail)] for b_ in rig.pose.bones}
        return out_
    bones = f.body(1.7, 7.5).bones; rig = m.rig('rig', bones); good = moves(rig, {}); flat = plain(rig, {}, 1); mix = {'hips': 'Hips', 'spine': 'Spine', 'chest': 'Spine1', 'neck': 'Neck', 'head': 'Head'}
    for s, q in (('.L', 'Left'), ('.R', 'Right')): mix.update({a + s: q + b_ for a, b_ in (('clavicle', 'Shoulder'), ('upper arm', 'Arm'), ('forearm', 'ForeArm'), ('hand', 'Hand'), ('thigh', 'UpLeg'), ('shin', 'Leg'), ('foot', 'Foot'), ('toe', 'ToeBase'))})
    mix = {k: 'mixamorig:' + v for k, v in mix.items()}; turn = lambda a, ax: Matrix.Rotation(math.radians(a), 4, ax)
    for name, M, names in (("Mixamo's names, Y up, turned and at a hundredth", Matrix.Scale(100, 4) @ turn(-90, 'X'), mix), ("the kit's names, Y up", turn(-90, 'X'), {}), ('X up', turn(90, 'Y'), {}), ('head down', turn(180, 'Y'), {})):
        reset(); rig = m.rig('rig', {names.get(n, n): (tuple(M @ Vector(a)), tuple(M @ Vector(b_)), names.get(up, up)) for n, (a, b_, up) in bones.items()}); rig.matrix_world = M.inverted(); bpy.context.view_layer.update()
        knee = names.get('shin.L', 'shin.L'); m.clip(rig, 'a'); e = said(lambda: m.pose(rig, knee, {1: (-90, 0, 0)})); expect('bends backward' in e, f'{name}: a knee bent backward: {e}')
        new = plain(rig, names, M.median_scale); off = {k: max((x - y).length for n in flat[k] for x, y in zip(flat[k][n], new[k][names.get(n, n)])) for k in flat}; expect(max(off.values()) < .001, f'{name}: motion.pose goes elsewhere than on the upright rig, in mm: {[(k, round(v * 1000, 1)) for k, v in off.items() if v > .001]}')
        new = moves(rig, names); far = max((new[k][n] - good[k][n]).length for k in good for n in good[k]); expect(far < .004, f'{name}: {far * 1000:.0f} mm from where the upright rig goes, at {max((new[k][n] - good[k][n]).length for k in good for n in good[k])}'); metric(f'{name}: furthest from the upright rig, mm', far * 1000, better='lower')
    reset(); _, rig = person(7.5, 1.7); rig.matrix_world = turn(90, 'Y') @ turn(25, 'X'); bpy.context.view_layer.update(); w, r = walks(rig); expect(not r['notes'], f'a rig that lies on its side: {r["notes"]}'); expect(not hard(joints.check(rig, quiet=True)), 'on its side')
    reset(); rig = m.rig('rig', {n: (tuple(turn(50, 'X') @ Vector(a)), tuple(turn(50, 'X') @ Vector(b_)), up) for n, (a, b_, up) in bones.items()})
    with contextlib.redirect_stdout(io.StringIO()) as o: [m.pose(rig, 'head', {k: (0, 0, 5)}) for k in (1, 2)]
    expect(o.getvalue().count('not held against') == 1 and 'upright' in o.getvalue(), f'a rig drawn leaning is not judged, and that is said once: {o.getvalue()}')


@case("a figure that went through Blender's own FBX export and import walks, jumps and is judged")
def _():
    M = Matrix.Scale(100, 4) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
    for name, change, save, load in (("the kit's rig, as the exporter and importer come", Matrix(), {}, {}), ('bones drawn with Y up, in centimetres', M, dict(axis_forward='Y', axis_up='Z'), dict(use_manual_orientation=True, axis_forward='-Z', axis_up='Y', global_scale=.01))):
        reset(); body = f.body(1.7, 7.5); rig = m.rig('rig', {n: (tuple(change @ Vector(a)), tuple(change @ Vector(b_)), up) for n, (a, b_, up) in body.bones.items()}); body.mesh.data.transform(change); m.bind_auto(body.mesh, rig); path = out('own.fbx')
        bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in (rig, body.mesh)]; bpy.ops.export_scene.fbx(filepath=path, use_selection=True, add_leaf_bones=False, **save); reset(); bpy.ops.import_scene.fbx(filepath=path, **load)
        rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); top = rig.matrix_world @ rig.data.bones['head'].tail_local; expect(top.z > 1.5 * abs(top.y) and top.z > .5, f'{name}: the figure does not stand in the room: {top[:]}'); p = joints.person(rig); expect(p is not None, f'{name}: {joints._who(rig)[1]}')
        up = (rig.data.bones['head'].tail_local - rig.data.bones['hips'].head_local).normalized(); expect(abs(up.y) > .9 if change != Matrix() else True, f'{name}: the bones came out with {up[:]} up, which is not the layout to test')
        w, r = walks(rig); expect(not r['notes'] and not hard(joints.check(rig, quiet=True)), f'{name}: {r["notes"]}'); sc = bpy.context.scene; sc.frame_set(1); ahead = [(rig.matrix_world @ rig.pose.bones['foot' + s].head).y for s in ('.L', '.R')]; expect(ahead[0] < ahead[1] - .3 and min((rig.matrix_world @ rig.pose.bones['foot' + s].head).z for s in ('.L', '.R')) > 0, f'{name}: left foot ahead as the walk begins: {ahead}')
        gait.jump(rig); r = gait.jump_notes(rig, quiet=True); expect(not r['notes'], f'{name}: {r["notes"]}'); m.clip(rig, 'a'); joints._key(rig, 'shin.L', {1: Quaternion(p.left, math.radians(-60))}, p=p); n = hard(joints.check(rig, quiet=True)); expect(len(n) == 1 and 'bends backward' in n[0], f'{name}: {n}')


@case("no walk of the kit's own is called faulty: 2.5 to 8 heads, .9 to 1.9 m, 12 to 60 frames a second, on the spot and moved at the speed it says", slow=True)
def _():
    import io, contextlib
    seen = set(); wrong = []; sc = bpy.context.scene
    for heads in (2.5, 3, 3.5, 5, 7.5, 8):
        reset(); sc = bpy.context.scene; body, rig = person(heads, 1, heads in (2.5, 3.5, 8))      # with its skin, and bare bones
        for tall in (.9, 1.1, 1.4, 1.7, 1.9):
            rig.scale = (tall,) * 3; bpy.context.view_layer.update()
            for fps in (12, 24, 25, 30, 60):
                sc.render.fps = fps; rig.location = (0, 0, 0); rig.animation_data_clear(); [bpy.data.actions.remove(a) for a in list(bpy.data.actions)]
                with contextlib.redirect_stdout(io.StringIO()) as o: w = gait.walk(rig)
                expect(('too few' in o.getvalue()) == (w['frames'] < 12), f'{heads} heads, {tall} m, {fps}: {w["frames"]} frames, and it says {o.getvalue()!r}')
                if (heads, w['frames']) in seen: continue      # the same poses at another size
                seen.add((heads, w['frames'])); move = bool(len(seen) % 2)
                for moved in (False, True) if w['frames'] < 20 else (move,):
                    if moved: m.key(rig, 'location', {w['start']: (0, 0, 0), w['end']: (0, -w['speed'] * tall * w['frames'] / fps, 0)}, ease='LINEAR')
                    r = gait.walk_notes(rig, quiet=True)
                    if r['cycles'] != 1 or hard(r['notes']): wrong.append(f'{heads} heads, {tall} m, {fps} a second, {w["frames"]} frames, {"moved" if moved else "on the spot"}: {r["cycles"]} cycles, {hard(r["notes"])}')
                    near(r['speed'], w['speed'], .03 * w['speed'], f'{heads} heads, {fps}: the speed that is read')
    touch = lambda *runs: [x % 2 == 0 for x, k in enumerate(runs) for _ in range(k)]; expect(len(gait._landings(gait._steady(touch(40, 8, 5, 15), 3))) == 1, 'a foot that brushes the ground in its swing has not landed'); expect(len(gait._landings(gait._steady(touch(40, 28, 38, 26), 3))) == 2, 'two steps are two landings')
    expect(not wrong, f'{len(wrong)} of {len(seen)}: {wrong[:5]}'); metric('walks of its own that are judged', len(seen), better='higher')
    reset(); _, rig = person(7.5, 1.7); w = gait.walk(rig); m.key(rig, 'location', {1: (0, 0, 0), 25: (0, -w['speed'] / 2, 0)}, ease='LINEAR'); r = gait.walk_notes(rig, quiet=True); expect(any('foot slides' in x for x in r['notes']), f'moved at half of its speed the feet slide: {r}')
    reset(); bpy.context.scene.render.fps = 30; _, rig = person(2.5, 1.7); w = gait.walk(rig); film, b_, _, _ = gait._film(rig, None, None, None, 4); n = w['frames']
    for s, late in (('.L', 0), ('.R', .5)): low = min(x['low'][s] for i, x in enumerate(film[:-1]) if .68 < (i / 4 / n + late) % 1 < .92); expect(low > .003 * b_.tall, f'the swinging foot {s} comes {low / b_.tall:.2%} of the leg near the ground between two frames')


@case('a rig that shows its rest position or is in edit mode gets no all-clear: every reader says so')
def _():
    body, rig = person(bind=True); m.clip(rig, 'x'); joints._key(rig, 'shin.L', {1: Quaternion(), 9: Quaternion((1, 0, 0), math.radians(-80))}); expect(hard(joints.check(rig, quiet=True)), 'a knee bent backward')
    look = {'check': joints.check, 'angles': joints.angles, 'balance': joints.balance, 'walk_notes': gait.walk_notes, 'jump_notes': gait.jump_notes, 'stress': lambda r: rc.stress(r, body.mesh, quiet=True), 'poses': lambda r: rc.poses(r, body.mesh, quiet=True), 'slide': lambda r: rc.slide(r, ['foot.L'], 1, 9, quiet=True)}
    rig.data.pose_position = 'REST'
    for n, call in look.items(): e = said(lambda: call(rig)); expect('rest position' in e, f'{n} on a rig shown at rest: {e or "answers"}')
    rig.data.pose_position = 'POSE'; bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    try:
        for n, call in look.items(): e = said(lambda: call(rig)); expect('edit mode' in e, f'{n} in edit mode: {e or "answers"}')
    finally: bpy.ops.object.mode_set(mode='OBJECT')


@case('meant is kept for the whole joint: two bones together, a key in between, a nod of the neck beside it, a clip moved in time, a strip that begins late, repeats or runs slower')
def _():
    _, rig = person(); far = {1: (0, 0, 0), 10: (-40, 0, 0), 20: (0, 0, 0)}; n = lambda: hard(joints.check(rig, quiet=True))
    m.clip(rig, 'a'); m.pose(rig, 'neck', {1: (0, 0, 0), 10: (0, 0, 50)}); m.pose(rig, 'head', {1: (0, 0, 0), 10: (0, 0, 80)}); expect(len(n()) == 1 and '130' in n()[0], f'{n()}'); m.pose(rig, 'head', {10: (0, 0, 80)}, meant=True); expect(not n(), f'the head keyed again as meant: {n()}')
    m.pose(rig, 'neck', {10: (0, 0, 58)}); expect(n(), 'the neck turned further than was meant')
    m.clip(rig, 'b'); m.pose(rig, 'shin.L', far, meant=True); m.pose(rig, 'shin.L', {15: (-10, 0, 0)}); expect(not n(), f'a key in between: {n()}'); joints._key(rig, 'shin.L', {17: Quaternion((1, 0, 0), math.radians(-38))}); expect(n(), 'the same bend two keys later was not meant')
    m.clip(rig, 'c'); m.pose(rig, 'head', {1: (0, 0, 0), 10: (0, 0, 125), 20: (0, 0, 0)}, meant=True); m.pose(rig, 'neck', {1: (0, 0, 0), 12: (5, 0, 0)}); expect(not n(), f'a nod of the neck beside it: {n()}')
    act = m.clip(rig, 'd'); m.pose(rig, 'shin.L', far, meant=True)
    def by(d):
        for c in m.of(rig):
            for k in c.keyframe_points: k.co[0] += d; k.handle_left[0] += d; k.handle_right[0] += d
            c.update()
    by(100); expect(tuple(act.frame_range) == (101, 120) and not n(), f'the whole clip moved by 100 frames: {n()}'); by(-100)
    ad = rig.animation_data; slot = ad.action_slot; ad.action = None; strip = ad.nla_tracks.new().strips.new('d', 31, act); strip.action_slot = slot; expect(not n(), f'on a strip from 31: {n()}')
    strip.repeat = 3; expect(strip.frame_end > 80 and not n(), f'three times over: {n()}'); strip.repeat = 1; strip.scale = 3; expect(strip.frame_end > 80 and not n(), f'three times slower: {n()}')
    strip.scale = 1; del act['meant']; expect(len(n()) == 1 and 'frame 40' in n()[0], f'nothing meant: {n()}')


@case('no bone is taken for a toe or a collarbone by its name alone, and a name that is not known is said with those that are')
def _():
    bones = {k: v for k, v in f.body(1.7, 7.5).bones.items() if not k.startswith('toe')}; extra = {}
    for s, w in (('.L', 1), ('.R', -1)): extra['eyeball' + s] = ((w * .03, -.08, 1.6), (w * .03, -.12, 1.6), 'head'); extra['collar' + s] = ((w * .05, -.05, 1.4), (w * .1, -.05, 1.4), 'chest'); extra['ball' + s] = ((w * .03, -.5, 1), (w * .03, -.6, 1), 'hand' + s); extra['armor' + s] = ((w * .2, 0, 1.4), (w * .25, 0, 1.4), 'chest')
    rig = m.rig('rig', {**bones, **extra}); p = joints.person(rig); expect(p.bone.get('clavicle.L') == 'clavicle.L' and 'toe.L' not in p.bone and p.bone['arm.L'] == 'upper arm.L', f'{p.bone}'); w, r = walks(rig); expect(not r['notes'], f'{r["notes"]}')
    m.clip(rig, 'a'); joints.raise_arm(rig, 'L', {1: 0, 9: 150}); bpy.context.scene.frame_set(9); near(joints.angles(rig)['shoulder', '.L']['raise'], 150, 1, 'the arm goes where it was asked')
    for a, b_ in (('LeftToeBase', 'toe'), ('left_toe_base', 'toe'), ('ball_l', 'toe'), ('mixamorig:LeftForeArm', 'low'), ('upperarm_r', 'arm'), ('upper_arm.R', 'arm'), ('LeftShoulder', 'clavicle'), ('clavicle_l', 'clavicle'), ('L Clavicle', 'clavicle')): expect(joints._holds(a, joints.PARTS[b_]), f'{a} is not read as {b_}')
    for a, b_ in (('eyeball.L', 'toe'), ('tiptoeing.L', 'toe'), ('football_l', 'toe')): expect(not joints._holds(a, joints.PARTS[b_]), f'{a} is read as {b_}')
    e = said(lambda: joints.person(rig, {'thigh.L': 'thigh.L'})); expect("'thigh.L'" in e and 'leg.L/.R' in e, f'an unknown part: {e}'); e = said(lambda: joints.person(rig, {'leg.L': 'nope'})); expect('nope' in e, f'a bone that is not there: {e}')
    import io, contextlib
    biped = {n + s: bones[k + s][:2] + (None,) for s in ('.L', '.R') for n, k in (('Calf', 'shin'), ('Arm1', 'upper arm'), ('Wing', 'hand'))}; reset(); rig = m.rig('rig', biped)
    with contextlib.redirect_stdout(io.StringIO()) as o: m.pose(rig, 'Calf.L', {1: (5, 0, 0)}); m.pose(rig, 'Arm1.L', {1: (5, 0, 0)})
    expect(o.getvalue().count('not held against') == 1, f'whichever bone is posed first: {o.getvalue()}')


@case("a walk does not go over keys made by hand, nor onto a shin that was scaled, and says so")
def _():
    _, rig = person(); gait.walk(rig); count = lambda: sum(len(c.keyframe_points) for c in m.of(rig)); gait.walk(rig, frames=30); gait.walk(rig); m.pose(rig, 'head', {1: (0, 0, 9), 12: (20, 0, 0), 40: (20, 0, 0)}); n = count(); val = [tuple(k.co) for c in m.of(rig) for k in c.keyframe_points]
    e = said(lambda: gait.walk(rig)); expect('changed by hand' in e and 'name=' in e and count() == n and val == [tuple(k.co) for c in m.of(rig) for k in c.keyframe_points], f'{e}'); gait.walk(rig, name='stroll'); expect('walk' in [a.name for a in bpy.data.actions] and rig.animation_data.action.name == 'stroll', 'another name')
    gait.jump(rig); m.pose(rig, 'root', {1: (0, 0, 0)}, move={1: (0, 0, 0), 9: (.3, 0, 0)}); e = said(lambda: gait.jump(rig)); expect('changed by hand' in e, f'the way through the room: {e}')
    for bone, what, value in (('shin.L', 'scale', (1.3,) * 3), ('foot.R', 'location', (0, .1, 0)), ('hips', 'scale', (1, .8, 1))):
        reset(); _, rig = person(); setattr(rig.pose.bones[bone], what, value); acts = len(bpy.data.actions)
        for call in (gait.walk, gait.jump, lambda r: joints.bend(r, {1: 0, 9: 40})): e = said(lambda: call(rig)); expect(bone in e and what in e and 'Nothing was keyed' in e and len(bpy.data.actions) == acts, f'{bone} {what}: {e}')
    setattr(rig.pose.bones['hips'], 'scale', (1, 1, 1)); rig.pose.bones['head'].scale = (1.2,) * 3; w, r = walks(rig); expect(not r['notes'], f'a larger head is a style: {r["notes"]}')


@case('hands, knees and feet are measured from how they are drawn: a palm by its thumb on both sides, a knee by a foot turned out over 10 degrees, a steep foot from its own slope')
def _():
    bones = f.body(1.7, 7.5).bones; new = dict(bones)
    for s, w in (('.L', 1), ('.R', -1)): h = Vector(bones['hand' + s][0]); new['thumb' + s] = (tuple(h), tuple(h + Vector((0, -.04, -.03))), 'hand' + s)
    rig = m.rig('rig', new); p = joints.person(rig); a, b_ = p.palm('.L'), p.palm('.R'); expect(5 < abs(a) < 80, f'{a}'); near(a, b_, .5, 'the palms of a mirrored figure')
    for deg, turned in ((3, 0), (20, 20)): reset(); p = joints.person(m.rig('rig', legs_out(bones, deg))); near(math.degrees(p.fold('knee', '.L').angle(joints._flat(-p.ahead, p.rest('leg.L')))), turned, 6 if turned else .5, f'feet turned out by {deg}: the knee folds so far from straight back')
    for lift in (0, .06):                                      # the same foot drawn flat and on a heel
        reset(); new = {n: (tuple(Vector(x) + Vector((0, 0, 0 if n.startswith('toe') else lift))) for x in v[:2]) for n, v in bones.items()}; new = {n: (*v, bones[n][2]) for n, v in new.items()}
        for s in ('.L', '.R'): new['foot' + s] = (new['foot' + s][0], new['toe' + s][0], new['foot' + s][2])
        rig = m.rig('rig', new); A = joints.angles(rig)['ankle', '.L']; was = A['bend up'] - A['point']; near(was, 0, 6, f'a foot as it was drawn, {lift * 100:.0f} cm up, under a shin that leans a little'); m.pose(rig, 'foot.L', {1: (-20, 0, 0)}); bpy.context.scene.frame_set(1); near(joints.angles(rig)['ankle', '.L']['bend up'], was + 20, 1, 'folded up by 20')


main()
