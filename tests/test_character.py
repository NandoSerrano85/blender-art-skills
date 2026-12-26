"""blender-character-modeling: heads, faces, hair, bodies and clothes come out sound at every build from chibi to adult, and figure_check
catches each fault it claims to catch.
"""
import math
from collections import Counter
from harness import case, expect, near, between, metric, flagged, main, use
use('blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector
import build as b, figure as f, figure_check as fc, mesh_check, motion as m

BUILDS = (2.5, 4, 6, 7.5)


def closed(obj):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(obj.data); n = sum(not e.is_manifold for e in bm.edges); v = bm.calc_volume(signed=True); bm.free()
    return n, v


# ------------------------------------------------------------------ the kit
@case('bodies from chibi to adult: one closed skin, on the ground, symmetric, joints inside, sound skeleton')
def _():
    for heads in BUILDS:
        B = f.body(1.6, heads, name=f'body{heads}')
        holes, volume = closed(B.mesh)
        expect(holes == 0 and volume > 0, f'{heads} heads: {holes} open edges, volume {volume:.3f}')
        notes = fc.check(B, quiet=True)
        expect(not notes, f'{heads} heads: {notes}')
        between(max(v.co.z for v in B.mesh.data.vertices) - B.neck_top, -.25 * B.head_size, .4 * B.head_size, f'{heads} heads: top of the body above the neck joint')
        expect(set(B.bones) >= {'root', 'hips', 'spine', 'chest', 'neck', 'head', 'thigh.L', 'shin.R', 'foot.L', 'upper arm.L', 'forearm.R', 'hand.L'}, f'bones are {sorted(B.bones)}')
        p = fc.proportions(B.bones, B.head_size, quiet=True)
        near(p['heads'], heads, 0.05, 'height in heads')
        if heads == 6:
            metric('body 6 heads: faces', len(B.mesh.data.polygons), unit='faces')
            rows, _ = mesh_check.check([B.mesh], quiet=True)
            hard = next((int(n.split()[4]) for n in rows[0][2] if n.startswith('smooth shading runs across')), 0)
            metric('body 6 heads: creased edges in the fused skin', hard, better='lower', unit='edges')
            expect(not flagged(rows[0][2], 'open') and not flagged(rows[0][2], 'inside out') and not flagged(rows[0][2], 'same place'), f'{rows[0][2]}')
        if heads in (2.5, 7.5): metric(f'body {heads} heads: leg share of the height', p['legs'])
        legs = fc.parted(B.mesh, B.joints, quiet=True)      # short, thick builds used to fuse their legs from hip to ankle (3.3 hip widths on the chibi)
        expect(legs['joined'] < .4, f'{heads} heads: the legs are one skin for {legs["joined"]:.2f} hip widths below the hip joints')
        if heads == 2.5: metric('body 2.5 heads: legs joined below the hip joints', legs['joined'], better='lower', unit='hip widths')


@case('a light skin laid over the body: all quads, closed, three rings or more round every shoulder, elbow, hip and knee')
def _():
    for heads, height in ((4, 1.2), (6, 1.6), (7.5, 1.8)):
        B = f.body(height, heads, name=f'base{heads}')
        for level in (0, 1):
            L = f.retopo(B, subdivide=level); me = L.mesh.data; holes, volume = closed(L.mesh); what = f'{heads} heads, subdivide={level}'
            expect(holes == 0 and volume > 0, f'{what}: {holes} open edges, volume {volume:.4f}')
            expect(all(len(p.vertices) == 4 for p in me.polygons), f'{what}: {sum(len(p.vertices) != 4 for p in me.polygons)} faces are not quads')
            most = max(Counter(i for e in me.edges for i in e.vertices).values())
            expect(most <= 5, f'{what}: a point with {most} edges, which pinches')
            r = fc.loops(L.mesh, L.bones, quiet=True)
            expect(not r['notes'] and len(r['rings']) == 8 and min(r['rings'].values()) >= 3, f'{what}: rings {r["rings"]}')
            fit = fc.fit(L.mesh, B.mesh, B.head_size, quiet=True)
            expect(not fit['notes'], f'{what}: {fit["notes"]}')
            notes = fc.check(L, quiet=True)
            expect(not notes, f'{what}: {notes}')
            if level == 1 and heads >= 6:                     # the heel behind the ankle is followed too: its rings fan round the turn of the ankle
                A = B.joints['ankle.L']; tree = fc._tree(L.mesh); heel = max(tree.find_nearest(v.co)[3] for v in B.mesh.data.vertices if v.co.z < A.z and v.co.y > A.y and v.co.x > 0) / B.head_size
                expect(heel < (.065 if heads == 6 else .085), f'{what}: the heel lies {heel:.3f} head sizes from the light skin')
                if heads == 6: metric('light skin 6 heads, subdivide=1: furthest from the heel', heel, better='lower', unit='head sizes')
            expect(len(me.polygons) < (900 if level == 0 else 3600), f'{what}: {len(me.polygons)} faces is not light')
            if heads == 6:
                metric(f'light skin 6 heads, subdivide={level}: faces', len(me.polygons), better='lower', unit='faces')
                metric(f'light skin 6 heads, subdivide={level}: furthest from the body', fit['gap'], better='lower', unit='head sizes')
                metric(f'light skin 6 heads, subdivide={level}: fewest rings at a joint', min(r['rings'].values()), better='higher')
    # and it bends: the same rig, the same weights, nothing to report at any joint of the lightest skin
    import rig_check as rc
    joints = ('upper arm', 'forearm', 'thigh', 'shin', 'hand', 'foot', 'toe', 'spine', 'chest', 'neck', 'head')
    B = f.body(1.6, 6, name='bends0'); L = f.retopo(B, subdivide=0); rig = m.rig('light rig 0', L.bones); m.bind_auto(L.mesh, rig)
    r = rc.stress(rig, L.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] in joints + ('clavicle',)], quiet=True)
    expect(not r['notes'], f'the lightest skin folds when bound: {r["notes"]}')
    B = f.body(1.6, 6, name='bends'); L = f.retopo(B, subdivide=1); rig = m.rig('light rig', L.bones); m.bind_auto(L.mesh, rig)
    r = rc.stress(rig, L.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] in joints], quiet=True)
    expect(not r['notes'], f'the light skin folds when bound: {r["notes"]}')
    metric('light skin 6 heads: smallest face kept at every joint but the collarbone', r['pinch'], better='higher')
    # Known limit, kept in sight: subdivided once, a shrug stretches one short edge under the arm about 2.9 times (the line is 2.5).
    r = rc.stress(rig, L.mesh, bones=['clavicle.L', 'clavicle.R'], quiet=True)
    expect(r['pinch'] > .3 and r['stretch'] < 3.4, f'the collarbone of the light skin: a face keeps {r["pinch"]:.0%}, an edge grows {r["stretch"]:.2f} times')
    metric('light skin 6 heads, subdivide=1: worst edge growth when the collarbone lifts', r['stretch'], better='lower')


@case('bodies are laid out on measured people: joint heights, limb lengths, breadths and side profile of an adult; stylised builds keep what every body has')
def _():
    for heads in (7, 7.5, 8):
        B = f.body(1.75, heads, name=f'adult{heads}'); r = fc.anatomy(B, quiet=True); m_ = r['measures']
        expect(not r['notes'], f'{heads} heads: {r["notes"]}'); near(r['heads'], heads, .05, 'heads'); near(r['height'], 1.75, .01, 'height')
        for k, (a, c) in fc.ADULT.items(): between(m_[k], a, c, f'{heads} heads: {k}')
        for k, g in fc.GIRTH.items(): between(m_[k], .8 * g, 1.3 * g, f'{heads} heads: {k}')
        expect(m_['seat behind the hip joint'] > 1.3 * m_['belly in front of the hip joint'], f'{heads} heads: the side view is the same front and back: {m_}')
        expect(1.05 < m_['upper arm'] / m_['forearm'] < 1.25, f'{heads} heads: upper arm {m_["upper arm"]:.3f}, forearm {m_["forearm"]:.3f}')
        if heads == 7.5:
            for k in ('shoulder height', 'hip height', 'knee height', 'upper arm', 'forearm', 'foot', 'shoulders apart', 'hips apart', 'waist breadth', 'thigh thickness'): metric(f'body 7.5 heads: {k}, share of the height', m_[k])
            L = f.retopo(B, subdivide=0); light = fc.anatomy(L, quiet=True)        # the same measures come off a skin of 700 faces
            expect(not light['notes'], f'the light skin of the same body: {light["notes"]}')
            for k in ('waist breadth', 'chest depth', 'thigh thickness', 'foot'): near(light['measures'][k], m_[k], .012, f'{k} measured on the light skin')
    for heads in (2.5, 3, 4, 5, 6):                           # what holds for any build: knee mid-leg, forearm no longer than the upper arm, a foot to stand on, a heel
        B = f.body(1.4, heads, name=f'styled{heads}'); r = fc.anatomy(B, quiet=True)
        expect(not r['notes'], f'{heads} heads: {r["notes"]}')
        expect(r['off'], f'{heads} heads: nothing to read a stylised figure against a person with')
    expect('clavicle.L' in B.bones and 'toe.R' in B.bones and B.bones['toe.L'][2] == 'foot.L' and B.bones['upper arm.L'][2] == 'clavicle.L', f'no collarbone or toe bone: {sorted(B.bones)}')
    expect(B.bones['thigh.L'][0].y < B.bones['hips'][0].y + 1e-6 and abs(B.bones['hips'][0].z - B.joints['hip.L'].z) < .02 * 1.4, 'the pelvis does not turn between the hip joints')


@case('fault: tubes joined at the ends are told from a body: each wrong measure is named')
def _():
    def made(**kw): return f.body(1.75, 7.5, name='t', **kw)
    B = made(); B.joints['elbow.L'] = B.joints['shoulder.L'].lerp(B.joints['wrist.L'], .4)
    expect(flagged(fc.anatomy(B, quiet=True)['notes'], 'forearm of t is longer'), 'a forearm longer than the upper arm passed')
    B = made(); B.joints['knee.L'].z = B.joints['hip.L'].z - .12 * 1.75
    notes = fc.anatomy(B, quiet=True)['notes']; expect(flagged(notes, 'knee sits near the middle') and flagged(notes, 'knee height'), f'a knee a third of the way down the leg passed: {notes}')
    B = made(); B.joints['ankle.L'].y = max(v.co.y for v in B.mesh.data.vertices if v.co.z < .05 and v.co.x > 0)
    expect(flagged(fc.anatomy(B, quiet=True)['notes'], 'no heel behind the ankle'), 'a shin standing on the back end of its foot passed')
    B = made()
    for k in ('shoulder.L', 'shoulder.R'): B.joints[k].x *= .6
    notes = fc.anatomy(B, quiet=True)['notes']; expect(flagged(notes, 'Arms hung from the ribs') and flagged(notes, 'shoulders apart'), f'shoulder joints no wider than the hips passed: {notes}')
    B = made(); B.mesh.scale = (.6, .6, 1)                    # a stick: every joint in place, no flesh
    notes = fc.anatomy(B, quiet=True)['notes']; expect(sum('reads as a stick' in n for n in notes) >= 4, f'a figure 40 % thinner passed: {notes}')
    B = made(); B.mesh.rotation_euler.z = math.pi           # back to front: the seat in front of the hip joint
    for k in B.joints: B.joints[k] = Vector((-B.joints[k].x, -B.joints[k].y, B.joints[k].z))
    for a, c in (('hip.L', 'hip.R'), ('shoulder.L', 'shoulder.R')): B.joints[a], B.joints[c] = B.joints[c], B.joints[a]
    expect(flagged(fc.anatomy(B, quiet=True)['notes'], 'not the same front and back'), 'a body with its seat in front passed')
    # a stylised hero is told how it differs from a person, in check() too, unless it is said to be stylised
    B = made(shoulders=1.25); notes = fc.check(B, quiet=True)
    expect(flagged(notes, 'shoulders apart') and len(notes) == 1, f'{notes}'); expect(not fc.check(B, quiet=True, adult=False), f'{fc.check(B, quiet=True, adult=False)}')
    expect(fc.anatomy(B, adult=False, quiet=True)['off']['shoulders apart'] > .1, 'a stylised figure can no longer be read against a person')
    B = made(); del B.joints['knee.L']; r = fc.anatomy(B, quiet=True)
    expect(flagged(r['notes'], 'no anatomy check') and not r['measures'], f'a figure without a knee joint was measured: {r}')


@case('fault: a fused skin has no rings round its arms, and a light skin that strays from the body is reported')
def _():
    B = f.body(1.6, 6, name='fused')
    r = fc.loops(B.mesh, B.bones, quiet=True)
    expect(r['rings']['forearm.L'] == 0 and r['rings']['upper arm.R'] == 0, f'rings found round the arms of a voxel skin: {r["rings"]}')
    expect(sum('forearm' in n or 'upper arm' in n for n in r['notes']) == 4 and flagged(r['notes'], 'nothing to fold along'), f'{r["notes"]}')
    L = f.retopo(B, subdivide=0); expect(not fc.check(L, quiet=True), 'the light skin is not sound to begin with')
    tip = max(L.mesh.data.vertices, key=lambda v: v.co.x); was = tip.co.copy(); tip.co.x += B.head_size      # one fingertip pulled out by a head
    fit = fc.fit(L.mesh, B.mesh, B.head_size, quiet=True)
    expect(fit['gap'] > .8 and flagged(fit['notes'], 'off fused'), f'one point of the light skin a head away from the body passed: {fit}')
    expect(flagged(fc.check(L, quiet=True), 'off fused'), 'check() on a light skin does not look at how it fits its body')
    tip.co = was; L.mesh.location.x += .25 * B.head_size      # and the whole skin a quarter of a head to the side
    fit = fc.fit(L.mesh, B.mesh, B.head_size, quiet=True)
    expect(fit['gap'] > .2 and flagged(fit['notes'], 'cuts a corner'), f'a light skin a quarter of a head off its body passed: {fit}')
    r = fc.loops(L.mesh, L.bones, quiet=True)                # counted away from its bones it would read 0 rings everywhere
    expect(flagged(r['notes'], 'does not lie inside') and not r['rings'], f'rings were counted on a skin moved away from its bones: {r}')


@case('fault: a light skin laid outside what the layout can do says so, and a moved body is refused in words')
def _():
    B = f.body(1.6, 6, arms=80, name='arms down'); L = f.retopo(B)       # arms almost against the body: the shoulder rings cross
    notes = fc.check(L, quiet=True)
    expect(flagged(notes, 'face into the body'), f'a light skin with crossed rings passed its check: {notes}')
    B = f.body(1.6, 6, name='moved'); B.mesh.location.x = 2
    try: f.retopo(B); expect(False, 'a body moved away from its joints was accepted')
    except ValueError as e: expect('do not lie inside' in str(e), f'the refusal does not say what is wrong: {e}')


@case('the legs are measured across the hips, whichever way the figure faces')
def _():
    B = f.body(1.6, 6, name='turned'); straight = fc.parted(B.mesh, B.joints, quiet=True)['joined']
    B.mesh.rotation_euler.z = math.radians(90); bpy.context.view_layer.update(); J = {k: B.mesh.matrix_world @ v for k, v in B.joints.items()}
    r = fc.parted(B.mesh, J, quiet=True)
    expect(not r['notes'] and abs(r['joined'] - straight) < .02, f'facing forward {straight:.2f} hip widths, turned a quarter {r}')
    same = dict(B.joints); same['hip.R'] = same['hip.L']
    expect(fc.parted(B.mesh, same, quiet=True) == {'joined': 0.0, 'notes': []}, 'hip joints in one place gave a verdict')


@case('fault: legs fused into one skin are reported')
def _():
    def figure(apart):                                      # a trunk on two legs, the legs `apart` from each other at their middles
        balls = [((0, 0, .5 + .04 * i), .16) for i in range(8)] + [((s * apart / 2, 0, .04 * i), .09) for s in (1, -1) for i in range(1, 13)]
        return b.blob('trunk', balls, .012), {'hip.L': (apart / 2, 0, .40), 'hip.R': (-apart / 2, 0, .40), 'ankle.L': (apart / 2, 0, .04), 'ankle.R': (-apart / 2, 0, .04)}
    mesh, joints = figure(.12); r = fc.parted(mesh, joints, quiet=True)          # 18 cm legs 12 cm apart: they overlap all the way down
    expect(r['joined'] > 2 and flagged(r['notes'], 'one skin'), f'fused legs passed: {r}')
    mesh, joints = figure(.24); r = fc.parted(mesh, joints, quiet=True)
    expect(not r['notes'] and r['joined'] < .5, f'legs with 6 cm between them were called fused: {r}')


@case('legs shorten and thicken toward chibi, as the skill says')
def _():
    legs = [fc.proportions(f.body(1.6, h, name=f'b{h}').bones, quiet=True)['legs'] for h in BUILDS]
    expect(all(a < c for a, c in zip(legs, legs[1:])), f'leg share by build {BUILDS}: {[round(x, 3) for x in legs]}')
    between(legs[-1], 0.45, 0.52, 'leg share of an adult')
    between(legs[0], 0.25, 0.38, 'leg share of a chibi')


@case('body options change what they name')
def _():
    wide = lambda o: max(v.co.x for v in o.data.vertices if v.co.z > 1.15)
    a, c = f.body(1.6, 6, name='a'), f.body(1.6, 6, shoulders=1.3, name='c')
    expect(wide(c.mesh) > wide(a.mesh) * 1.1, 'shoulders=1.3 did not widen the shoulders')
    d = f.body(1.6, 6, arms=10, name='d'); e = f.body(1.6, 6, arms=70, name='e')
    expect(d.joints['hand.L'].z > e.joints['hand.L'].z + .2, 'arms= did not lower the arms')
    g = f.body(0.9, 4, name='g'); near(max(max(h.z, t.z) for h, t, _ in g.bones.values()), 0.9, 1e-4, 'height of the skeleton')


@case('a head is one closed surface with the face in front, and its features sit on the skin')
def _():
    h = f.Head(.24, (0, 0, 1.4)); holes, volume = closed(h.mesh)
    expect(holes == 0 and volume > 0, f'{holes} open edges, volume {volume:.4f}')
    P = [v.co for v in h.mesh.data.vertices]
    between(max(p.z for p in P) - min(p.z for p in P), .2, .28, 'height of a head of size 0.24')
    expect(abs(sum(p.x for p in P) / len(P)) < .002, 'the head is not centred on x = 0')
    flat = lambda name: bpy.data.materials.new(name)
    mats = dict(white=flat('w'), iris=flat('i'), iris_low=flat('il'), pupil=flat('p'), glint=flat('g'), lash=flat('l'), brow=flat('b'), line=flat('ml'), inside=flat('in'), tongue=flat('t'), lid=flat('lid'), shade=flat('sh'))
    try: parts = f.eyes(h, mats) + f.mouth(h, mats) + f.nose(h, flat('n'))
    except KeyError as e: raise AssertionError(f'eyes or mouth asked for a material the skill does not document: {e}')
    expect(len(parts) >= 6, f'only {len(parts)} face parts')
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([v.co for v in h.mesh.data.vertices], [tuple(p.vertices) for p in h.mesh.data.polygons]); far = 0
    for o in parts:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co; expect(w.y < h.at.y + .02, f'{o.name} is on the back of the head'); far = max(far, (tree.find_nearest(w)[0] - w).length)
    expect(far < .08 * .24 * 4, f'a face part floats {far * 1000:.0f} mm off the skin')
    xs = sorted(round((o.matrix_world @ v.co).x, 3) for o in parts for v in o.data.vertices)
    near(xs[0], -xs[-1], .012, 'the face parts reach as far left as right')
    metric('head: farthest a face part sits from the skin', far * 1000, better='lower', unit='mm')


@case('hair covers the head and every lock touches it')
def _():
    h = f.Head(.24, (0, 0, 1.4)); locks = f.hair(h, bpy.data.materials.new('hair'))
    expect(len(locks) >= 10, f'only {len(locks)} locks')
    floating = [n for n, notes in mesh_check.contact([h.mesh] + locks, quiet=True) if n != h.mesh.name]
    expect(not floating, f'locks that do not touch the head: {floating}')
    top = max((o.matrix_world @ v.co).z for o in locks for v in o.data.vertices)
    expect(top >= max(v.co.z for v in h.mesh.data.vertices) - .01, 'the hair leaves the top of the head bare')
    a = [tuple(round(c, 5) for c in v.co) for o in f.hair(h, None, seed=5) for v in o.data.vertices]; c = [tuple(round(c, 5) for c in v.co) for o in f.hair(h, None, seed=5) for v in o.data.vertices]
    expect(a == c, 'the same seed gave different hair')


@case('a garment grown from the body stays outside the skin and follows the rig')
def _():
    for heads, gap in ((2.5, .012), (6, .012)):               # the same small gap on a chibi, whose skin is made of larger steps
        B = f.body(1.6, heads, name=f'body{heads}'); z0, z1 = B.joints['hips'].z, B.joints['neck'].z
        shirt = f.garment(B.mesh, lambda q: z0 < q.z < z1 and abs(q.x) < B.joints['shoulder.L'].x, gap, name='shirt')
        r = fc.through(shirt, B.mesh, quiet=True)
        expect(not r['notes'] and r['share'] < .005, f'{heads} heads, gap {gap}: {r}')
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); done = shirt.evaluated_get(dg).to_mesh(); tree = fc._tree(B.mesh)
        far = max(tree.find_nearest(shirt.matrix_world @ v.co)[3] for v in done.vertices)
        expect(far < .05, f'{heads} heads: a point of the shirt lies {far:.2f} m off the skin')
        near = sum(tree.find_nearest(shirt.matrix_world @ v.co)[3] < .8 * gap for v in shirt.data.vertices) / len(shirt.data.vertices)
        expect(near < .01, f'{heads} heads: {near:.0%} of the shirt is nearer the skin than eight tenths of its gap')     # smoothing alone left 26 % of a chibi shirt there
        metric(f'garment on {heads} heads: share under the skin', r['share'], better='lower')
    for level in (0, 1):                                    # and on the light skin, where smoothing used to draw 73 % of a shirt under it
        L = f.retopo(B, subdivide=level); top = f.garment(L.mesh, lambda q: z0 < q.z < z1 and abs(q.x) < B.joints['shoulder.L'].x, .012, name='light shirt')
        r = fc.through(top, L.mesh, quiet=True)
        expect(not r['notes'] and r['share'] < .02, f'light skin, subdivide={level}: {r}')
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); done = top.evaluated_get(dg).to_mesh(); tree = fc._tree(L.mesh)     # with its thickness on: lifting a point must not fold the cloth into a spike
        far = max(tree.find_nearest(top.matrix_world @ v.co)[3] for v in done.vertices)
        expect(far < .05, f'light skin, subdivide={level}: a point of the shirt lies {far:.2f} m off the skin')
        if level == 1: metric('garment on the light skin: share under the skin', r['share'], better='lower')
    rig = m.rig('rig', B.bones); m.bind_auto(B.mesh, rig); m.copy_weights(B.mesh, shirt, rig)
    m.pose(rig, 'spine', {1: (0, 0, 0), 5: (35, 0, 0)}); bpy.context.scene.frame_set(5)
    r = fc.through(shirt, B.mesh, quiet=True)
    expect(r['share'] < .08, f'bending forward pushes {r["share"]:.0%} of the shirt under the skin')
    metric('garment in a bend: share under the skin', r['share'], better='lower')


# ------------------------------------------------------------------ fault injection: the checker must name each of these
GOOD = {'root': ((0, 0, 0), (0, .1, 0), None), 'hips': ((0, 0, 1), (0, 0, 1.2), 'root'), 'thigh.L': ((.1, 0, 1), (.1, -.02, .5), 'hips'), 'shin.L': ((.1, -.02, .5), (.1, 0, .05), 'thigh.L'),
        'thigh.R': ((-.1, 0, 1), (-.1, -.02, .5), 'hips'), 'shin.R': ((-.1, -.02, .5), (-.1, 0, .05), 'thigh.R')}


def broken(**change):
    d = dict(GOOD)
    for k, v in change.items():
        k = k.replace('_', '.')
        if v is None: d.pop(k)
        else: d[k] = v
    return fc.skeleton(d, quiet=True)


@case('a sound bone list passes')
def _():
    expect(not fc.skeleton(GOOD, quiet=True), f'{fc.skeleton(GOOD, quiet=True)}')


@case('fault: perfectly straight legs are reported before the rig is built')
def _():
    notes = broken(thigh_L=((.1, 0, 1), (.1, 0, .5), 'hips'), shin_L=((.1, 0, .5), (.1, 0, .05), 'thigh.L'), thigh_R=((-.1, 0, 1), (-.1, 0, .5), 'hips'), shin_R=((-.1, 0, .5), (-.1, 0, .05), 'thigh.R'))
    expect(flagged(notes, 'straight'), f'straight legs went unnoticed: {notes}')


@case('fault: a side bone without its partner, and left and right that do not mirror')
def _():
    expect(flagged(broken(shin_R=None), 'without a partner'), 'a missing shin.R went unnoticed')
    expect(flagged(broken(shin_R=((-.1, -.02, .5), (-.16, 0, .05), 'thigh.R')), 'do not mirror'), 'a crooked right shin went unnoticed')


@case('fault: left named on the wrong side')
def _():
    d = {'root': GOOD['root'], 'hips': GOOD['hips'], 'thigh.L': GOOD['thigh.R'], 'thigh.R': GOOD['thigh.L']}
    expect(flagged(fc.skeleton(d, quiet=True), 'own left is +X'), f'{fc.skeleton(d, quiet=True)}')


@case('fault: two roots, a bone with no length, a parent listed late')
def _():
    expect(flagged(broken(hips=((0, 0, 1), (0, 0, 1.2), None)), 'no parent'), 'two roots went unnoticed')
    expect(flagged(broken(hips=((0, 0, 1), (0, 0, 1), 'root')), 'no length'), 'a bone with no length went unnoticed')
    late = {'hips': GOOD['hips'], 'root': GOOD['root']}
    expect(flagged(fc.skeleton(late, quiet=True), 'parents first'), 'a parent listed after its child went unnoticed')


@case('fault: a figure that floats, is sunk, or stands off centre')
def _():
    B = f.body(1.6, 6); B.mesh.location.z = .08
    expect(flagged(fc.stance([B.mesh], quiet=True), 'floats'), 'a floating figure went unnoticed')
    B.mesh.location.z = -.08; expect(flagged(fc.stance([B.mesh], quiet=True), 'sunk'), 'a sunk figure went unnoticed')
    B.mesh.location = (.2, 0, 0); expect(flagged(fc.stance([B.mesh], quiet=True), 'off the centre'), 'a figure off the centre line went unnoticed')


@case('fault: a lopsided mesh is reported')
def _():
    B = f.body(1.6, 6)
    for v in B.mesh.data.vertices:
        if v.co.x > .05: v.co.x *= 1.15
    r = fc.sides(B.mesh, quiet=True)
    expect(r['notes'] and r['share'] < .9, f'one side 15 % wider went unnoticed: {r}')


@case('fault: a garment under the skin is reported')
def _():
    B = f.body(1.6, 6); z0, z1 = B.joints['hips'].z, B.joints['neck'].z
    shirt = f.garment(B.mesh, lambda q: z0 < q.z < z1 and abs(q.x) < .15, -.01, name='shirt')
    r = fc.through(shirt, B.mesh, quiet=True)
    expect(r['notes'] and r['share'] > .5, f'a shirt 1 cm under the skin went unnoticed: {r}')


@case('fault: joints outside the skin are reported')
def _():
    B = f.body(1.6, 6); J = dict(B.joints); J['knee.L'] = J['knee.L'] + Vector((0, -.3, 0))
    expect(flagged(fc.inside(B.mesh, J, quiet=True), 'knee.L'), 'a knee joint 30 cm in front of the leg went unnoticed')
    expect(not fc.inside(B.mesh, B.joints, quiet=True), 'the body\'s own joints were reported')


@case('fault: adult head count on short legs, and arms that end at the waist')
def _():
    B = f.body(1.6, 7.5); d = dict(B.bones)
    for k in ('thigh.L', 'thigh.R', 'shin.L', 'shin.R', 'foot.L', 'foot.R'):
        h, t, p = d[k]; d[k] = (Vector((h.x, h.y, h.z * .7)), Vector((t.x, t.y, t.z * .7)), p)
    expect(flagged(fc.proportions(d, B.head_size, quiet=True)['notes'], 'legs are'), 'short legs on an adult went unnoticed')
    d = dict(B.bones)
    for s in 'LR':
        sh = d[f'upper arm.{s}'][0]
        for k in (f'upper arm.{s}', f'forearm.{s}', f'hand.{s}'):
            h, t, p = d[k]; d[k] = (sh + (h - sh) * .5, sh + (t - sh) * .5, p)
    expect(flagged(fc.proportions(d, B.head_size, quiet=True)['notes'], 'above the hip'), 'arms half as long as they should be went unnoticed')


main()
