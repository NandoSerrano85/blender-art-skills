"""blender-character-modeling: heads, faces, hair, bodies and clothes come out sound at every build from chibi to adult, and figure_check
catches each fault it claims to catch.
"""
SECONDS = 1150
import json, math, os
from collections import Counter
from harness import HERE, case, expect, near, between, metric, flagged, reset, out, gltf_problems, main, use
use('blender-character-modeling', 'blender-character-animation')
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import build as b, figure as f, figure_check as fc, mesh_check, motion as m, rig_check as rc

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
            if level == 0 and heads >= 6:                     # and the seat behind the hips: a row of its own runs over it (without it the skin cuts 0.08 head sizes inside)
                J = B.joints; tree = fc._tree(L.mesh); seat = max(tree.find_nearest(v.co)[3] for v in B.mesh.data.vertices if J['hip.L'].z - .5 * B.head_size < v.co.z < J['waist'].z and v.co.y > J['hips'].y) / B.head_size
                expect(seat < (.07 if heads == 6 else .087), f'{what}: the seat lies {seat:.3f} head sizes from the light skin')
                if heads == 6: metric('light skin 6 heads, subdivide=0: furthest from the seat', seat, better='lower', unit='head sizes')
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
    # Known limit, kept in sight: subdivided once, a shrug stretches one short edge under the arm 2.5 times at six heads and 2.9 at 7.5
    # (the line is 2.5). The lesson in the animation skill gives these numbers; this is where they are measured.
    r = rc.stress(rig, L.mesh, bones=['clavicle.L', 'clavicle.R'], quiet=True)
    expect(r['pinch'] > .3 and r['stretch'] < 2.8, f'the collarbone of the light skin: a face keeps {r["pinch"]:.0%}, an edge grows {r["stretch"]:.2f} times')
    metric('light skin 6 heads, subdivide=1: worst edge growth when the collarbone lifts', r['stretch'], better='lower')
    B = f.body(1.8, 7.5, name='bends75'); L = f.retopo(B, subdivide=1); rig = m.rig('light rig 75', L.bones); m.bind_auto(L.mesh, rig)
    r = rc.stress(rig, L.mesh, bones=['clavicle.L', 'clavicle.R'], quiet=True)
    expect(r['pinch'] > .3 and r['stretch'] < 3.1, f'the collarbone of the light skin at 7.5 heads: a face keeps {r["pinch"]:.0%}, an edge grows {r["stretch"]:.2f} times')
    metric('light skin 7.5 heads, subdivide=1: worst edge growth when the collarbone lifts', r['stretch'], better='lower')
    # The way round it: bind the lightest skin and carry its weights onto the subdivided one, blended across each face. Then every joint
    # holds, the collarbone included, from five heads up.
    for heads, height in ((5, 1.4), (6, 1.6), (7.5, 1.8)):
        B = f.body(height, heads, name=f'carry{heads}'); cage = f.retopo(B, subdivide=0); L = f.retopo(B, subdivide=1); rig = m.rig(f'carried rig {heads}', L.bones)
        m.bind_auto(cage.mesh, rig); m.carry_weights(cage.mesh, L.mesh, rig); r = rc.stress(rig, L.mesh, quiet=True)
        expect(not r['notes'], f'{heads} heads, weights carried from the lightest skin: {r["notes"]}')
        c = rc.stress(rig, L.mesh, bones=['clavicle.L', 'clavicle.R'], quiet=True); expect(c['stretch'] < 1.8, f'{heads} heads, carried: the collarbone stretches an edge {c["stretch"]:.2f} times')
        total, most, loose = rc.weights(L.mesh, rig); expect(int(most.max()) <= 4 and float(total.min()) > .99, f'{heads} heads, carried: {int(most.max())} bones on a point, smallest sum {float(total.min()):.3f}')
        if heads == 6:
            metric('light skin 6 heads, subdivide=1, weights carried: worst edge growth when the collarbone lifts', c['stretch'], better='lower')
            metric('light skin 6 heads, subdivide=1, weights carried: smallest face kept at any joint', r['pinch'], better='higher')
            metric('light skin 6 heads, subdivide=1, weights carried: worst edge growth at any joint', r['stretch'], better='lower')
    try: m.carry_weights(L.mesh, cage.mesh, m.rig('no weights', {'a': ((0, 0, 0), (0, 0, 1), None)})); expect(False, 'carrying from a skin with no weights for the rig did not stop')
    except ValueError as e: expect('Bind it first' in str(e), str(e))
    # A first part far shorter than it is thick (an elbow right under the shoulder) still gets a ring: a skin comes out, with a note, not a crash
    B = f.body(1.6, 6, name='stub')
    for side in 'LR': B.joints['elbow.' + side] = B.joints['shoulder.' + side].lerp(B.joints['elbow.' + side], .12)
    L = f.retopo(B, subdivide=0); expect(len(L.mesh.data.polygons) > 400 and all(len(p.vertices) == 4 for p in L.mesh.data.polygons), f'an upper arm an eighth as long: {len(L.mesh.data.polygons)} faces')


@case('bodies are laid out on measured people: joints, lengths and thickness of an adult from 6.5 heads; smaller builds keep what every body has')
def _():
    for heads in (6.5, 7, 7.5, 8):                            # 6.5 is where the adult ranges begin: the kit's own body there is held to them, and passes
        B = f.body(1.75, heads, name=f'adult{heads}'); r = fc.anatomy(B, quiet=True); m_ = r['measures']
        expect(not r['notes'] and r['adult'] and r['build'], f'{heads} heads: {r["notes"]}, adult ranges applied: {r["adult"]}'); near(r['heads'], heads, .05, 'heads'); near(r['height'], 1.75, .01, 'height')
        for k, (a, c) in fc.ADULT.items(): between(m_[k], a, c, f'{heads} heads: {k}')
        for k, g in fc.GIRTH.items(): between(m_[k], .8 * g, 1.3 * g, f'{heads} heads: {k}')
        expect(m_['seat behind the waist'] > .015 and m_['calf over ankle'] > 1.4 and m_['ribs breadth over depth'] > 1.25, f'{heads} heads: the back is straight, the lower leg a tube or the trunk round: {m_}')
        expect(1.05 < m_['upper arm'] / m_['forearm'] < 1.25, f'{heads} heads: upper arm {m_["upper arm"]:.3f}, forearm {m_["forearm"]:.3f}')
        if heads == 7.5:
            for k in ('shoulder height', 'hip height', 'knee height', 'upper arm', 'forearm', 'foot', 'shoulders apart', 'hips apart', 'waist breadth', 'thigh thickness'): metric(f'body 7.5 heads: {k}, share of the height', m_[k])
            L = f.retopo(B, subdivide=0); light = fc.anatomy(L, quiet=True)        # the same measures come off a skin of 700 faces
            expect(not light['notes'], f'the light skin of the same body: {light["notes"]}')
            for k in ('waist breadth', 'chest depth', 'thigh thickness', 'foot'): near(light['measures'][k], m_[k], .012, f'{k} measured on the light skin')
            B.bones = None; r = fc.anatomy(B, quiet=True)                            # without bones the crown comes from the neck and the head size
            expect(not r['notes'], f'the same body without its bones: {r["notes"]}'); near(r['height'], 1.75, .01, 'height without bones')
    for heads in (2.5, 3, 4, 5, 6):                           # what holds for any build: knee mid-leg, forearm no longer than the upper arm, a foot to stand on, a heel,
        B = f.body(1.4, heads, name=f'styled{heads}'); r = fc.anatomy(B, quiet=True)      # a calf, ribs wider than deep; and from five heads a person's thickness and a seat
        expect(not r['notes'], f'{heads} heads: {r["notes"]}')
        expect(not r['adult'] and r['build'] == (heads >= 5), f'{heads} heads: held to the adult ranges: {r["adult"]}, to a person\'s build: {r["build"]}')
        expect(r['off'], f'{heads} heads: nothing to read a stylised figure against a person with')
    notes = fc.anatomy(B, adult=True, quiet=True)['notes']    # six heads is not an adult: asked, the check says where it differs (a larger head lowers shoulders and hips)
    expect(flagged(notes, 'hip height') and flagged(notes, 'under'), f'a six-head figure held to the adult ranges: {notes}')
    expect('clavicle.L' in B.bones and 'toe.R' in B.bones and B.bones['toe.L'][2] == 'foot.L' and B.bones['upper arm.L'][2] == 'clavicle.L', f'no collarbone or toe bone: {sorted(B.bones)}')
    expect(B.bones['thigh.L'][0].y < B.bones['hips'][0].y + 1e-6 and abs(B.bones['hips'][0].z - B.joints['hip.L'].z) < .02 * 1.4, 'the pelvis does not turn between the hip joints')
    for limbs in (.8, 1.3):                                   # the ankle stays in the foot when the limbs are thinner or thicker: its height follows the thickness
        B = f.body(1.75, 7.5, limbs=limbs, name=f'limbs{limbs}'); m_ = fc.anatomy(B, quiet=True)['measures']
        between(m_['ankle height'], .033, .052, f'limbs={limbs}: ankle height'); expect(m_['heel behind the ankle'] > .012, f'limbs={limbs}: no heel')
        sole = min(v.co.z for v in B.mesh.data.vertices); expect(abs(sole) < .004 * 1.75, f'limbs={limbs}: the sole is {sole * 1000:.0f} mm off the ground')
        for heads in (7.5, 3):                                # and the heel under the joint rests on the ground: with one ankle height for every thickness it sank 16 mm into it on a thick chibi and hung 15 mm over it on a thin adult
            B = f.body(1.75, heads, limbs=limbs, name=f'heel{heads}{limbs}'); A = B.joints['ankle.L']; r = .015 * 1.75
            under = min(v.co.z for v in B.mesh.data.vertices if abs(v.co.x - A.x) < r and abs(v.co.y - A.y) < r and v.co.z < A.z) / 1.75
            expect(0 <= under <= .0075, f'{heads} heads, limbs={limbs}: the skin under the ankle joint is {under * 1750:.0f} mm from the ground')
    notes = fc.anatomy(f.body(1.75, 9, name='tall'), quiet=True)['notes']      # above 8.5 heads the arms come out long, as body() says: reported, not hidden
    expect(flagged(notes, 'upper arm', 'over'), f'nine heads: {notes}')


def tubes(heads, even=False, H=1.75):
    """One round tube for each limb, for a foot and for the trunk, with every joint where the kit puts it: what the old body nearly was."""
    k = f.body(H, heads, name='kit'); J = k.joints; bpy.data.objects.remove(k.mesh); balls = []
    def tube(a, c, r0, r1=None, n=14): balls.extend((Vector(a).lerp(Vector(c), i / n), (r0 + ((r1 or r0) - r0) * i / n) * H) for i in range(n + 1))
    for s in 'LR':
        for a, c, r in (('shoulder', 'elbow', .028), ('elbow', 'wrist', .028), ('wrist', 'hand', .028), ('hip', 'knee', .046), ('knee', 'ankle', .046)): tube(J[f'{a}.{s}'], J[f'{c}.{s}'], r)
        tube(J['ankle.' + s] + Vector((0, .03 * H, -.01 * H)), J['toe.' + s] + Vector((0, -.02 * H, .01 * H)), .028); tube(J['shoulder.' + s], J['chest'] + Vector((0, 0, .1 * H)), .03)
    tube(J['hips'] - Vector((0, 0, .02 * H)), J['neck'] - Vector((0, 0, .03 * H)), .085, .085 if even else .090, n=24); tube(J['neck'] - Vector((0, 0, .03 * H)), J['neck'] + Vector((0, 0, .02 * H)), .032)
    k.mesh = b.blob('tubes', balls, H / heads * .035, 14); return k


@case('fault: tubes joined at the ends are told from a body, and each wrong measure is named')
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
    notes = fc.anatomy(B, quiet=True)['notes']; expect(flagged(notes, 'Arms hung from the ribs') and flagged(notes, 'shoulders apart', 'under'), f'shoulder joints no wider than the hips passed: {notes}')
    B = made(); A = B.joints['ankle.L']                       # feet half as long: stubs
    for v in B.mesh.data.vertices:
        if v.co.z < A.z + .01 * 1.75: v.co.y = A.y + (v.co.y - A.y) * .5
    notes = fc.anatomy(B, quiet=True)['notes']; expect(flagged(notes, 'A figure on stubs') and flagged(notes, 'foot of t', 'under'), f'feet half as long passed: {notes}')
    notes = fc.anatomy(made(limbs=.75, hips=.8), quiet=True)['notes']      # thin: every joint in place, too little flesh
    expect(flagged(notes, 'thigh thickness', 'thin for a person') and flagged(notes, 'waist breadth', 'thin for a person'), f'a figure a quarter thinner passed: {notes}')
    # Round tubes with every joint in the right place: joints and lengths pass, and the three things a tube lacks are named. At five and
    # six heads too, where the adult ranges are not applied, and at three, where only calf and ribs are asked for.
    for heads, want in ((7.5, 3), (6, 3), (5, 3), (3, 2)):
        notes = fc.anatomy(tubes(heads), quiet=True)['notes']; found = [w for w in ('as thick at the ankle as at the calf', 'as deep as it is wide', 'runs straight down from the waist') if flagged(notes, w)]
        expect(len(found) == want, f'tubes of {heads} heads: only {found} was named: {notes}')
    expect(flagged(fc.anatomy(tubes(7.5, even=True), quiet=True)['notes'], 'no deeper than its waist'), 'a trunk as deep at the waist as at the chest passed')
    B = made(); B.mesh.rotation_euler.z = math.pi           # back to front: the belly where the seat should be
    for k in B.joints: B.joints[k] = Vector((-B.joints[k].x, -B.joints[k].y, B.joints[k].z))
    for a, c in (('hip.L', 'hip.R'), ('shoulder.L', 'shoulder.R')): B.joints[a], B.joints[c] = B.joints[c], B.joints[a]
    expect(flagged(fc.anatomy(B, quiet=True)['notes'], 'not the same front and back'), 'a body with its seat in front passed')
    # a stylised hero is told how it differs from a person, in check() too, unless it is said to be stylised
    B = made(shoulders=1.25); notes = fc.check(B, quiet=True)
    expect(flagged(notes, 'shoulders apart', 'over') and len(notes) == 1, f'{notes}'); expect(not fc.check(B, quiet=True, adult=False), f'{fc.check(B, quiet=True, adult=False)}')
    expect(fc.anatomy(B, adult=False, quiet=True)['off']['shoulders apart'] > .1, 'a stylised figure can no longer be read against a person')
    notes = fc.anatomy(made(limbs=1.3), quiet=True)['notes']  # the advice fits the direction: thick legs push the hip joints apart, they are not "close together"
    expect(flagged(notes, 'hips apart', 'over', 'limbs='), f'thick limbs: {notes}')
    B = made()                                                # the survey's own figure for men, 0.099 of the height between the hip joints, is inside the range
    for k, s in (('hip.L', 1), ('hip.R', -1)): B.joints[k].x = s * .0495 * 1.75
    expect(not flagged(fc.anatomy(B, quiet=True)['notes'], 'hips apart'), 'hip joints as far apart as on the men measured were faulted')


@case('fault: a figure the anatomy check cannot measure is refused, not measured wrongly')
def _():
    def made(): return f.body(1.75, 7.5, name='g')
    def refused(r, *words): return flagged(r['notes'], 'no anatomy check', *words) and not r['measures'] and r['height'] is None
    for label, at in (('a metre up', (0, 0, 1)), ('two metres aside', (2, 0, 0)), ('five centimetres up', (0, 0, .05))):      # the skin moved, its joints left behind
        B = made(); B.mesh.location = at; r = fc.anatomy(B, quiet=True)
        expect(refused(r, 'was moved', 'since it was built'), f'moved {label}: measured as {r["height"]} m, {r["notes"]}')
        B.placed = None; r = fc.anatomy(B, quiet=True)        # a figure that does not say where it was built (not from this kit): found by where its joints lie
        expect(refused(r, 'do not sit in its skin'), f'moved {label}, no record of where it was built: measured as {r["height"]} m, {r["notes"]}')
    B = made(); B.mesh.scale = (.6, .6, 1); expect(refused(fc.anatomy(B, quiet=True), 'was moved'), 'a skin scaled away from its joints was measured')
    B.placed = None; expect(refused(fc.anatomy(B, quiet=True), 'do not sit in its skin'), 'a skin scaled away from its joints was measured (no record)')
    # A kit body knows where it was built, so a small move is found too: 2 cm and 2 mm on an adult, 3 mm on a chibi of 30 cm. Without that
    # record a move this small cannot be told from joints placed a little off, and the figure is measured.
    for H, heads, z in ((1.75, 7.5, .02), (1.75, 7.5, .002), (.3, 2.5, .003)):
        B = f.body(H, heads, name='near'); B.mesh.location.z = z; r = fc.anatomy(B, quiet=True)
        expect(refused(r, 'was moved', f'{z * 100:.1f} cm'), f'a body of {H} m moved {z * 1000:g} mm without its joints: measured as {r["height"]} m, {r["notes"]}')
        if z == .02:
            for k in B.joints: B.joints[k] = B.joints[k] + Vector((0, 0, z))      # the joints follow: measured again
            B.bones = {k: (h + Vector((0, 0, z)), t + Vector((0, 0, z)), p) for k, (h, t, p) in B.bones.items()}; B.neck_top += z
            r = fc.anatomy(B, quiet=True); expect(r['height'] is not None and not r['notes'], f'a body moved 2 cm with its joints: {r["notes"]}')
    L = f.retopo(made(), subdivide=0); L.mesh.location.x = .01; expect(refused(fc.anatomy(L, quiet=True), 'was moved'), 'a light skin moved 1 cm without its joints was measured')
    expect(flagged(fc.check(B, quiet=True), 'no anatomy check'), 'check() passed a body it could not measure')
    B = made(); B.mesh.location = (.3, .2, 0); bpy.context.view_layer.update()        # moved properly: the transform applied and the joints and bones moved with it
    B.mesh.data.transform(B.mesh.matrix_world); B.mesh.matrix_world.identity(); B.mesh.location = (0, 0, 0); shift = Vector((.3, .2, 0))
    B.joints = {k: v + shift for k, v in B.joints.items()}; B.bones = {k: (h + shift, t + shift, p) for k, (h, t, p) in B.bones.items()}
    r = fc.anatomy(B, quiet=True); expect(not r['notes'], f'a body moved with its joints: {r["notes"]}'); near(r['height'], 1.75, .01, 'height of the moved body')
    B = made(); B.bones = None; B.head_size = None; expect(refused(fc.anatomy(B, quiet=True), 'ends at the neck'), 'a body without a head or a head size was given a height')
    B = made(); B.bones = {k: v for k, v in B.bones.items() if k not in ('neck', 'head')}; B.head_size = B.neck_top = None
    expect(refused(fc.anatomy(B, quiet=True), 'ends at the neck'), 'a rig that stops at the neck was taken for the whole height')
    B = made(); B.head_size = None; r = fc.anatomy(B, quiet=True)        # the crown is known from the bones, the head size is not: say that the adult ranges were left out
    expect(flagged(r['notes'], 'adult ranges were not checked') and not r['adult'], f'{r["notes"]}'); near(r['height'], 1.75, .01, 'height from the bones')
    expect(fc.anatomy(B, adult=True, quiet=True)['adult'] and not fc.anatomy(B, adult=True, quiet=True)['notes'], 'adult=True did not apply the adult ranges')
    B = made(); del B.joints['knee.L']; expect(refused(fc.anatomy(B, quiet=True), 'knee.L'), 'a figure without a knee joint was measured')
    B = made(); B.joints = None; expect(refused(fc.anatomy(B, quiet=True), 'missing'), 'a figure without joints was measured')
    B = made(); B.mesh = bpy.data.objects.new('none', bpy.data.meshes.new('none')); expect(refused(fc.anatomy(B, quiet=True), 'no skin'), 'a figure without a skin was measured')


@case('the body this kit built before it was laid out on measured people is still told from the new one, and the reference is one table')
def _():
    import sys, os, io, contextlib
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'))
    import body_before                                        # figure.body as it was on main before the rebuild: the subject of issue 6
    B = body_before.body(1.6, 6, name='before6'); r = fc.anatomy(B, quiet=True)        # the old default: thin for a person, and the build rules say so
    expect(len(r['notes']) >= 3 and flagged(r['notes'], 'waist breadth') and flagged(r['notes'], 'thigh thickness'), f'the old six-head body: {r["notes"]}')
    expect(len(fc.check(B, quiet=True)) >= 3, 'check() did not pass on what anatomy found in the old body')
    for heads in (6.5, 7.5):                                  # as an adult it misses nearly every range: joints, lengths, foot
        r = fc.anatomy(body_before.body(1.6, heads, name=f'before{heads}'), quiet=True)
        expect(r['adult'] and len(r['notes']) >= 12 and all(flagged(r['notes'], w) for w in ('shoulder height', 'hip height', 'knee height', 'upper arm', 'foot')), f'the old body at {heads} heads: {len(r["notes"])} notes, {r["notes"]}')
        if heads == 7.5: metric('the old body at 7.5 heads: notes from the anatomy check', len(r['notes']), better='higher', unit='notes')
    for heads in (6, 6.5, 7.5): expect(not fc.anatomy(f.body(1.6, heads, name=f'now{heads}'), quiet=True)['notes'], f'the new body at {heads} heads has notes')
    # One table of reference numbers: every range holds the men's and the women's mean, the floors on thickness are computed from it
    for k, (low, high) in fc.ADULT.items(): expect(low <= min(fc.SURVEY[k]) and max(fc.SURVEY[k]) <= high, f'the range of {k}, {low} to {high}, leaves out a survey mean {fc.SURVEY[k]}')
    for k, g in fc.GIRTH.items(): near(g, sum(fc.SURVEY[k]) / 2, 1e-9, f'floor on {k}')
    expect(set(fc.DERIVED) <= set(fc.ADULT) and len(fc.SURVEY) == 23, 'the derived rows are not rows of the table')
    said = io.StringIO()                                      # past the 8.5 heads the layout is made for, the builder says so itself
    with contextlib.redirect_stdout(said): f.body(1.6, 9, name='nine'); f.body(1.6, 8.5, name='eight and a half')
    expect(said.getvalue().count('over the 8.5') == 1 and 'heads=9' in said.getvalue(), f'what body() said at 9 and 8.5 heads: {said.getvalue()!r}')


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


@case('fault: legs in front of the trunk are said, and the kit stands the chest before the thigh at every head count and age')
def _():
    for kw in (*({'heads': h} for h in (5, 6, 7.5)), *({'age': a} for a in ('infant', 'adult', 'elder'))):
        r = fc.anatomy(f.body(**kw), quiet=True); lead = r['measures']['chest before the thigh']
        between(lead, *fc.CHEST_BEFORE_THIGH, f'{kw}: chest before the thigh'); expect(not flagged(r['notes'], 'middle of the thigh'), f'{kw}: {r["notes"]}')
        if kw == {'heads': 7.5}: metric('body 7.5 heads: chest before the thigh', lead, unit='of the height')
    B = f.body(1.6, 7.5); top = B.joints['hip.L'].z; H = 1.6
    forward = lambda p: .028 * H * min(1.0, max(0.0, (top + .04 * H - p.z) / (.10 * H)))      # the old stance: legs 1.5 % ahead and the chest 1.3 % back
    for v in B.mesh.data.vertices:
        if abs(v.co.x) < .14: v.co.y -= forward(v.co)
    for k, p in B.joints.items():
        if k.split('.')[0] in ('hip', 'knee', 'ankle', 'ball', 'toe'): p.y -= forward(p)
    B.mesh.data.update(); r = fc.anatomy(B, quiet=True)
    expect(flagged(r['notes'], 'behind the middle of the thigh', 'legs stand in front'), f'{r["measures"]["chest before the thigh"]:.3f}: {r["notes"]}')
    for by in (.02, -.03):                                  # a little ahead is already too little, and far behind is too much
        B = f.body(1.6, 7.5); top = B.joints['hip.L'].z
        move = lambda p: by * H * min(1.0, max(0.0, (top + .04 * H - p.z) / (.10 * H)))
        for v in B.mesh.data.vertices:
            if abs(v.co.x) < .14: v.co.y -= move(v.co)
        for k, p in B.joints.items():
            if k.split('.')[0] in ('hip', 'knee', 'ankle', 'ball', 'toe'): p.y -= move(p)
        B.mesh.data.update(); r = fc.anatomy(B, quiet=True)
        expect(flagged(r['notes'], 'middle of the thigh'), f'legs moved by {by}: lead {r["measures"]["chest before the thigh"]:.3f} is not said')


@case('stance: seen from the side the front comes forward in one line from mid thigh to the navel, with no shelf and no ledge')
def _():
    shaded = []
    for kw in ({'heads': 7.5}, {'heads': 6}, {'heads': 4}, {'age': 'young child'}, {'age': 'elder'}):
        reset(); B = f.body(1.6, **kw); H = 1.6; me = B.mesh.data; hip = B.joints['hip.L'].z
        E = [(me.vertices[a].co, me.vertices[c].co) for a, c in (e.vertices for e in me.edges)]
        def ahead(z):
            y = [a.y + (c.y - a.y) * (z - a.z) / (c.z - a.z) for a, c in E if (a.z - z) * (c.z - z) < 0 and abs(a.x) < .075 * H]
            return -min(y) / H
        line = [ahead(hip + (i - 12) / 100 * H) for i in range(27)]
        back = max(max(line[:i + 1]) - v for i, v in enumerate(line)); step = max(abs(line[i + 5] - v) for i, v in enumerate(line[:-5]))
        expect(back < .0015, f'{kw}: the front falls back {back * 100:.2f} % of the height on the way up')
        expect(step < .0135, f'{kw}: a step of {step * 100:.2f} % of the height within a twentieth of it')
        if kw == {'heads': 7.5}: metric('body 7.5 heads: largest step of the front, thigh to navel', step, unit='of the height')
        def outline(z):                     # the whole black side shape, thighs beside the middle too
            return max(-(a.y + (c.y - a.y) * (z - a.z) / (c.z - a.z)) for a, c in E if (a.z - z) * (c.z - z) < 0 and abs(a.x) < .16 * H) / H
        rows = [math.degrees(math.atan((outline(hip + (i + 1) / 100 * H) - outline(hip + i / 100 * H)) / .01)) for i in range(-8, 10)]
        notch = max(abs(b - a) for a, b in zip(rows, rows[2:]))
        expect(notch < 14, f'{kw}: a notch at the hip, where the side shape turns by {notch:.0f} degrees')
        if kw.get('heads') in (4, 6):       # the ledge at the crotch: how much of the groin turns away from a light above and in front
            light = Vector((-.55, -.70, .62)).normalized()
            n = [v.normal.dot(light) < .4 for v in me.vertices if v.normal.y < -.2 and abs(v.co.x) < .05 * H and hip - .02 * H < v.co.z < hip + .02 * H]
            shaded.append(sum(n) / len(n))
    expect(sum(shaded) / len(shaded) < .49, f'a ledge at the crotch: {shaded} of the groin lies in shade')


@case('stance: the weight stands between the heels and the balls of the feet, the knee before the line from hip to ankle, the head over the trunk')
def _():
    for kw in (*({'heads': h} for h in (2.5, 4, 7.5)), *({'age': a} for a in ('infant', 'young child', 'elder'))):
        reset(); B = f.body(1.6, **kw); H = 1.6; J = B.joints; me = B.mesh.data; me.calc_loop_triangles()
        mass, moment = 4.19 * (B.head_size * .42) ** 3, Vector()          # the head as a ball, then the body's own volume
        head = B.head_at + Vector((0, 0, B.head_size * .5)); moment += head * mass
        for t in me.loop_triangles:
            a, c, d = (me.vertices[i].co for i in t.vertices); vol = a.dot(c.cross(d)) / 6; mass += vol; moment += (a + c + d) / 4 * vol
        weight = (moment / mass).y; heel = max(v.co.y for v in me.vertices if v.co.z < .025 * H); ball = J['ball.L'].y
        expect(ball + .02 * H < weight < heel - .03 * H, f'{kw}: the weight at {weight / H * 100:.1f}, the ball of the foot at {ball / H * 100:.1f}, the heel at {heel / H * 100:.1f}')
        hip, knee, ankle = J['hip.L'], J['knee.L'], J['ankle.L']; line = hip.y + (ankle.y - hip.y) * (hip.z - knee.z) / (hip.z - ankle.z)
        expect(line - knee.y > .004 * H, f'{kw}: the knee {(line - knee.y) / H * 100:.2f} % of the height before the line from hip to ankle')
        z = hip.z + .65 * (J['shoulder.L'].z - hip.z); ys = [v.co.y for v in me.vertices if abs(v.co.z - z) < .012 * H and abs(v.co.x) < .075 * H]
        behind = (head.y - (min(ys) + max(ys)) / 2) / H
        expect(abs(behind) < .025, f'{kw}: the head {behind * 100:.1f} % of the height behind the middle of the chest')


@case('fault: hair that ends in a flat box is said, and the kit hair is a round dome')
def _():
    def made(**kw):
        reset(); h = f.Head(.24, (0, 0, 1.4)); return h, f.hair(h, None, **kw)
    for kw in ({}, {'wild': 0.0}, {'wild': 1.0}, {'length': -.3}):
        h, locks = made(**kw); r = fc.hair_outline(h, locks, quiet=True)
        expect(not r['notes'] and r['rise'] is not None, f'{kw}: {r}')
        if not kw: metric('hair: half width at .9 of the head over that at .7', r['narrows']); metric('hair: rise over the crown', r['rise'], unit='head heights')
    for age in ('infant', 'elder'):
        reset(); h = f.Head(.24, age=age); r = fc.hair_outline(h.mesh, f.hair(h, None), quiet=True); expect(not r['notes'], f'{age}: {r}')
    h, locks = made()                                           # the box back: wide to the top, and cut off flat just over the crown
    crown = h.at.z + h.size
    for o in locks:
        for v in o.data.vertices:
            up = (v.co.z - h.at.z) / h.size - .72
            if up > 0: v.co.x *= 1 + 1.6 * up
            v.co.z = min(v.co.z, crown + .04 * h.size)
        o.data.update()
    r = fc.hair_outline(h, locks, quiet=True)
    expect(flagged(r['notes'], 'corners', 'box') and flagged(r['notes'], 'flat lid'), f'{r}')
    B = f.body(1.6, 7.5); H = f.Head(B.head_size, B.head_at); locks = f.hair(H, None)
    for o in locks:
        for v in o.data.vertices: v.co.z = min(v.co.z, H.at.z + 1.04 * H.size)
        o.data.update()
    expect(flagged(fc.check(B, parts=[H.mesh, *locks], quiet=True), 'flat lid'), 'check() did not look at the outline of the hair')


SEEDS = (2, 1, 3, 7, 11, 13, 17, 23)        # the default and seven others: a promise about the hair holds whatever the jitter


@case('hair: the points of the fringe come down to the brows, longer at the sides, and leave the eyes free')
def _():
    for seed, age in ((seed, age) for seed in SEEDS for age in (None, 'infant', 'young child', 'adult', 'elder')):
        reset(); h = f.Head(1.0, age=age) if age else f.Head(1.0); f.eyes(h, {k: None for k in 'white iris iris_low pupil glint lash brow'.split()}); hair = f.hair(h, None, seed=seed)
        def points(word): return [v.co for o in bpy.context.scene.objects if o.name.startswith(word) for v in o.data.vertices]
        brow, lid = min(p.z for p in points('brow')), max(p.z for p in points('lash')); wide = max(abs(p.x) for p in points('lash'))
        tips = [min((v.co for v in o.data.vertices), key=lambda p: p.z) for o in hair if o.name.startswith('fringe')]
        middle = [p for p in tips if abs(p.x) < .31]; over = [p.z - brow for p in middle]
        expect(len(over) >= 3 and max(over) < .03 and min(p.z for p in middle) > lid - .02, f'seed {seed}, {age}: the points over the eyes against the brow {[round(float(d), 3) for d in over]}, the lid {lid - brow:.3f}')
        ends = [tips[0], tips[-1]]
        expect(all(p.z < brow - .05 and abs(p.x) > wide for p in ends), f'seed {seed}, {age}: the outer points {[(round(p.x, 2), round(p.z, 2)) for p in ends]} should hang beside the eyes, under the brow')
        lashed = [p for p in points('hair') + points('fringe') if p.y < h.front(p.z) + .05 and abs(p.x) < wide and p.z < lid - .02]
        expect(not lashed, f'seed {seed}, {age}: {len(lashed)} points of hair lie over the eyes')


def _locks(**kw):
    """A head of the kit's hair on a head of size 1, every lock's points and the lowest point of each."""
    reset(); h = f.Head(1.0); hair = f.hair(h, None, **kw)
    return h, hair, {o.name: min((v.co for v in o.data.vertices), key=lambda p: p.z).copy() for o in hair}


def _half(hair, z):
    xs = [v.co.x for o in hair for v in o.data.vertices if abs(v.co.z - z) < .04]
    return (max(xs) - min(xs)) / 2 if xs else 0.0


@case('hair: any number of fringe points covers the forehead and leaves the eyes free, longest in the middle')
def _():
    from mathutils.bvhtree import BVHTree
    for n in (3, 5, 7, 9, 12):
        h, hair, tip = _locks(fringe=n); V, F = [], []
        for o in hair:
            k = len(V); V += [v.co.copy() for v in o.data.vertices]; F += [[k + i for i in p.vertices] for p in o.data.polygons]
        tree = BVHTree.FromPolygons(V, F)
        seen = [tree.ray_cast(Vector((-.22 + .02 * i, -2, .62 + .02 * j)), Vector((0, 1, 0)), 2.0)[0] is not None for i in range(23) for j in range(9)]
        expect(sum(name.startswith('fringe') for name in tip) == n and sum(seen) / len(seen) > .55, f'{n} points: {sum(seen) / len(seen):.2f} of the forehead covered')
        f.eyes(h, {k: None for k in 'white iris iris_low pupil glint lash brow'.split()})
        lid = max(v.co.z for o in bpy.context.scene.objects if o.name.startswith('lash') for v in o.data.vertices)
        over = [p for name, p in tip.items() if name.startswith('fringe') and abs(p.x) < .31]
        expect(over and min(p.z for p in over) > lid - .02, f'{n} points: one reaches {lid - min(p.z for p in over):.3f} below the lid')
        if n == 7:
            mid = min(over, key=lambda p: abs(p.x)); others = min(p.z for p in over if p != mid)
            expect(mid.z < others - .012, f'the middle point ends at {mid.z:.3f}, the others over the face at {others:.3f}')


@case('hair: cropped, it ends blunt on one line with no tail; long, it draws in to the neck and then falls; back= and part= are heeded')
def _():
    def blunt(o):
        v = [x.co for x in o.data.vertices]; ring = lambda i: (v[i * 10] - v[i * 10 + 6]).length
        return ring(len(v) // 10 - 1) / max(ring(i) for i in range(len(v) // 10))
    h, hair, tip = _locks(length=-.3)
    expect(min(p.z for p in tip.values()) > .18, f'cropped hair leaves a tail down to {min(p.z for p in tip.values()):.2f}')
    ends = [blunt(o) for o in hair if o.name.startswith(('hair back', 'hair under'))]
    expect(min(ends) > .08, f'cropped hair ends in points: {min(ends):.3f} of the width at the end')
    h, hair, tip = _locks()
    ends = [blunt(o) for o in hair if o.name.startswith('hair back')]
    expect(max(ends) < .05, f'hair to the jaw ends blunt: {max(ends):.3f}')
    upper = [max((o.data.vertices[i * 10].co - o.data.vertices[i * 10 + 6].co).length for i in range(len(o.data.vertices) // 10)) for o in hair if o.name.startswith('hair back.') and int(o.name.split('.')[1]) >= 7]
    expect(max(upper) / min(upper) > 1.25, f'the upper locks behind are all of one width: {[round(w, 2) for w in upper]}')
    for side, s_ in (('L', 1), ('R', -1)):
        p = tip[f'hair side.2{side}']
        expect(0 < p.z < .3 and p.y < -.1 and p.x * s_ > .25, f'no clear lock before the ear on side {side}: it ends at {tuple(round(c, 2) for c in p)}')
    for length in (.5, 1.0):
        h, hair, tip = _locks(length=length); low = min(p.z for name, p in tip.items() if name.startswith('hair back'))
        expect(low < .1 - length, f'length={length}: behind it ends at {low:.2f}')
        ear, below = _half(hair, .4), _half(hair, -.3)
        expect(.72 * ear < below < .87 * ear, f'length={length}: {below:.2f} wide under the chin, {ear:.2f} at the ears')
    h, hair, tip = _locks(back=0)
    expect(not [n for n in tip if n.startswith(('hair back', 'hair under'))] and len(tip) > 5, f'back=0 still made {[n for n in tip if "back" in n or "under" in n]}')
    h, hair, tip = _locks(back=4)
    expect(3 <= sum(n.startswith('hair back') for n in tip) <= 6, f'back=4 made {sum(n.startswith("hair back") for n in tip)} locks behind')
    at = []
    for part in (-.6, .6):
        h, hair, tip = _locks(part=part); xs = [v.co.x for o in hair if o.name.startswith('fringe') for v in o.data.vertices if v.co.z > .8]
        at.append(sum(xs) / len(xs))
    expect(at[1] - at[0] > .05, f'the parting does not move: {at}')
    _locks(width=0)                                          # no hair to speak of, and no error


@case('hair: the crown rises on every head, more when wild, and the outline check says a box and leaves buns, tails and a turned head be')
def _():
    def outline(h, hair): return fc.hair_outline(h, hair, quiet=True)
    heads = [(n, dict(size=.24, **f.CUTS[n])) for n in f.CUTS] + [('drawn', dict(size=.24))]
    for name, kw in heads:
        reset(); h = f.Head.from_cuts(**kw); r = outline(h, f.hair(h, None, wild=0))
        expect(not r['notes'], f'from_cuts {name}: {r["notes"]}')
    for age in f.AGES:
        reset(); h = f.Head(.24, age=age); r = outline(h, f.hair(h, None, wild=0))
        expect(not r['notes'], f'{age}: {r["notes"]}')
    for kw in ({'fringe': 0}, {'lift': .03}):
        h, hair, _t = _locks(wild=0, **kw); r = outline(h, hair); expect(not r['notes'], f'{kw}: {r["notes"]}')
    smooth, ruffled = (outline(*_locks(wild=w)[:2])['rise'] for w in (0, 1))
    metric('hair: rise over the crown, wild=1', ruffled, unit='head heights'); expect(ruffled > smooth + .04, f'wild=1 stands {ruffled:.3f}, wild=0 {smooth:.3f}')
    h, hair, _t = _locks(); before = outline(h, hair)
    for o in (h.mesh, *hair):                                # turned and moved with its hair: measured in the head's own space
        o.location = (1.0, 2.0, 3.0); o.rotation_euler = (math.radians(70), 0, math.radians(40))
    got = outline(h, hair)
    expect(not got['notes'] and abs(got['rise'] - before['rise']) < .005 and abs(got['narrows'] - before['narrows']) < .01, f'a turned head: {got}, upright {before}')
    for o in (h.mesh, *hair): o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0)
    def ball(name, at, r, group=None):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at
        if group: o['hair group'] = group
        return o
    buns = [ball('hair bun.L', (.45, .05, 1.0), .2), ball('puff', (-.45, .05, 1.0), .2, 'bun'), ball('hair ponytail', (0, .6, 1.1), .25)]
    got = outline(h, [*hair, *buns])
    expect(not got['notes'], f'buns and a tail: {got["notes"]}')
    for o in buns: bpy.data.objects.remove(o)
    h, hair, _t = _locks()                                   # a wide flat top, with one tuft standing out of it
    for o in hair:
        for v in o.data.vertices:
            up = v.co.z - .72
            if up > 0: v.co.x *= 1 + 1.6 * up
            v.co.z = min(v.co.z, 1.03 if abs(v.co.x - .1) > .02 else 1.3)
        o.data.update()
    got = outline(h, hair)
    expect(flagged(got['notes'], 'flat lid'), f'one tuft hides a flat top: {got}')
    h, hair, _t = _locks(lift=.08)                           # boxed, but not flat: the corners alone must say it
    for o in hair:
        for v in o.data.vertices:
            if v.co.z > .72: v.co.x *= 1 + 1.1 * min(v.co.z - .72, .25); v.co.z = min(v.co.z, 1.09)
        o.data.update()
    got = outline(h, hair)
    expect(flagged(got['notes'], 'corners') and not flagged(got['notes'], 'flat lid'), f'a box with a raised top: {got}')
    h, hair, _t = _locks(wild=1, lift=.1)                    # cut off level high up: neither flat nor wide at .9, only its outline turns
    for o in hair:
        for v in o.data.vertices: v.co.z = min(v.co.z, 1.1)
        o.data.update()
    got = outline(h, hair)
    expect(got['narrows'] <= fc.HAIR_NARROWS and got['rise'] >= fc.HAIR_RISE and flagged(got['notes'], 'corners'), f'high corners: {got}')
    h, hair, _t = _locks()                                   # cropped to the sides: nothing over the crown to judge
    for o in hair:
        for v in o.data.vertices: v.co.z = min(v.co.z, .85)
        o.data.update()
    got = outline(h, hair); expect(got['narrows'] is None and not got['notes'], f'a ring round a bald head is judged: {got}')


@case('hair: a project\'s own toon.py is not taken for the cel kit\'s, and hair is made without the cel skill')
def _():
    import sys as sys_, types
    had = {k: sys_.modules.pop(k) for k in ('toon', '_kit_cel_toon') if k in sys_.modules}; isfile = f.os.path.isfile
    try:
        sys_.modules['toon'] = types.ModuleType('toon')      # theirs: it has no round_normals
        h, hair, _t = _locks()
        expect(all(o.data.has_custom_normals for o in hair), 'a toon.py of the project\'s own stopped the shading from a shell')
        sys_.modules.pop('_kit_cel_toon', None)
        f.os.path.isfile = lambda p: False if str(p).endswith('toon.py') else isfile(p)
        h, hair, _t = _locks()
        expect(len(hair) > 20 and not any(o.data.has_custom_normals for o in hair), 'without the cel skill the hair was not made bare')
    finally:
        f.os.path.isfile = isfile; sys_.modules.pop('toon', None); sys_.modules.update(had)


@case('hair: the upper layer behind lies clear of the lower, so that no edge is torn')
def _():
    from mathutils.bvhtree import BVHTree
    for kw in ({}, {'wild': 0.0}, {'wild': 1.0}):
        reset(); h = f.Head(1.0); back = {int(o.name.split('.')[1]): o for o in f.hair(h, None, **kw) if o.name.startswith('hair back.')}
        V, F = [], []
        for o in (back[i] for i in range(7)):
            k = len(V); V += [v.co.copy() for v in o.data.vertices]; F += [[k + i for i in p.vertices] for p in o.data.polygons]
        under = BVHTree.FromPolygons(V, F); middle = Vector((0, .02 * h.face['depth'], .5))
        for i in range(7, len(back)):
            ring = len(back[i].data.vertices) // 10; gaps, through, seen = [], 0, 0
            for n in range(int(ring * .3), int(ring * .92)):
                for j in (1, 2, 3, 4, 5):                       # the outer face of the blade
                    p = back[i].data.vertices[n * 10 + j].co; out_ = (p - Vector((0, middle.y, min(p.z, middle.z)))).normalized()
                    seen += 1; through += under.ray_cast(p + out_ * .0005, out_, .15)[0] is not None
                    near = under.find_nearest(p, .05); gaps.append(near[3] if near[0] is not None else .05)
            gaps.sort(); low = gaps[len(gaps) // 20]
            expect(not through and low > .007, f'{kw}: hair back.{i}: the under layer comes through at {through} of {seen} points, and lies {low:.4f} of the head beneath')


@case('hair: the outline turns no corner where the locks begin, from the front round to the back')
def _():
    from mathutils.bvhtree import BVHTree
    for seed in SEEDS:
        reset(); h = f.Head(1.0); V, F = [], []
        for o in f.hair(h, None, seed=seed):
            k = len(V); V += [v.co.copy() for v in o.data.vertices]; F += [[k + i for i in p.vertices] for p in o.data.polygons]
        tree = BVHTree.FromPolygons(V, F); middle = Vector((0, .02 * h.face['depth'], .5)); worst = []
        for turned in (0, 20, 40, 60, 90, 120, 140, 160, 180):
            a = math.radians(turned); right = Vector((math.cos(a), math.sin(a), 0)); into = Vector((-math.sin(a), math.cos(a), 0)); P = []
            for i in range(61):                                      # the upper half of the outline, every 3 degrees
                th = math.radians(i * 3); d = right * math.cos(th) + Vector((0, 0, math.sin(th))); far = 1.2
                while far > .2 and tree.ray_cast(middle + d * far - into * 3, into, 6)[0] is None: far -= .002
                P.append(Vector((math.cos(th), math.sin(th))) * far)
            worst.append((max(abs(math.degrees((P[i] - P[i - 2]).angle_signed(P[i + 2] - P[i]))) for i in range(4, 57)), turned))
        expect(max(worst)[0] < 21, f'seed {seed}: the outline turns by {max(worst)[0]:.0f} degrees at once, seen {max(worst)[1]} degrees round')


@case('hair: its light comes from a shell round the whole of it, and calm=0 leaves the bare surface')
def _():
    reset(); h = f.Head(1.0); D = f._Dome(h, .055, .066); middle = D.world(D.c)
    def lit(**kw):                                               # every corner's normal and point, lock by lock, and whether the lock has its own
        hair = f.hair(h, None, **kw)
        got = [(o.data.has_custom_normals, [(o.data.vertices[l.vertex_index].co - middle, n.vector.copy()) for l, n in zip(o.data.loops, o.data.corner_normals)]) for o in hair]
        for o in hair: bpy.data.objects.remove(o)
        return got
    bare, calm = lit(calm=0), lit()
    far = {'bare': [], 'calm': []}
    for (_, a), (_, c) in zip(bare, calm):
        for (d, n), (_, m) in zip(a, c):
            way = Vector((d.x / D.a, d.y / D.b, d.z / D.top / 1.5)).normalized()
            if n.dot(way) > .5: far['bare'].append(math.degrees(n.angle(way))); far['calm'].append(math.degrees(m.angle(way)))      # the outer side, as the bare surface has it
    bare_, calm_ = (sum(v) / len(v) for v in (far['bare'], far['calm']))
    expect(all(x for x, _ in calm) and not any(x for x, _ in bare) and calm_ < bare_ * .8, f'normals stand {calm_:.1f} degrees from the shell, {bare_:.1f} on the bare surface; custom on every lock {all(x for x, _ in calm)}')


@case('hair: the cap ends behind the locks and does not hang down past the ears')
def _():
    reset(); h = f.Head(1.0); cap = next(o for o in f.hair(h, None) if o.name.startswith('hair cap'))
    low = min((v.co.z - h.at.z) / h.size for v in cap.data.vertices)
    expect(low > .24, f'the cap comes down to {low:.2f} of the head: its rim shows as a block under the ear')


@case('hair: every lock says its group and whether it swings, and a .glb keeps both')
def _():
    reset(); h = f.Head(1.0); hair = f.hair(h, None)
    said = {o.name: (o['hair group'], bool(o['hair swings'])) for o in hair}
    for name, want in {'hair cap': ('main', False), 'fringe.0': ('front', False), 'hair side.0L': ('main', False), 'hair side.1R': ('main', False),
                       'hair side.2L': ('ears', True), 'hair back.0': ('back', True), 'hair under.1': ('back', True)}.items():
        expect(said[name] == want, f'{name}: says {said[name]}, not {want}')
    short = f.hair(f.Head(1.0, (3, 0, 0)), None, length=-.3)
    expect(not any(o['hair swings'] for o in short), f'short hair swings: {[o.name for o in short if o["hair swings"]]}')
    path = out('hair_groups.glb'); bpy.ops.object.select_all(action='DESELECT')
    for o in hair: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_extras=True)
    reset(); bpy.ops.import_scene.gltf(filepath=path)
    back = {o.name: (o.get('hair group'), bool(o.get('hair swings'))) for o in bpy.data.objects if o.type == 'MESH' and o.name in said}
    expect(back == said, f'after the .glb: {sorted((n, v) for n, v in said.items() if back.get(n) != v)[:4]}')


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


# ------------------------------------------------------------------ a hero character: built of parts, standing as a rig needs it
def dressed():
    skin, hair, cloth = (bpy.data.materials.new(n) for n in ('skin', 'hair', 'cloth'))
    B = f.body(1.6, 6, material=skin); shirt = b.blob('shirt', [((0, 0, 1.1), .1)]); shirt.data.materials.append(cloth); kit = []
    for name, m in [('iris.L', skin), ('iris.R', skin), ('brow.L', hair), ('brow.R', hair)] + [(f'lock.{i}', hair) for i in range(6)]:
        o = b.box(name, (.02, .02, .02), at=(.03 * len(kit), 0, 1.5)); o.data.materials.append(m); kit.append(o)
    return B, [shirt], kit


@case('a character built of parts passes the segment check, and each missing part is named')
def _():
    B, clothes, kit = dressed(); expect(not fc.segments(B, clothes, kit, quiet=True)['notes'], f'{fc.segments(B, clothes, kit, quiet=True)}')
    bare = fc.segments(B, quiet=True)['notes']; expect(flagged(bare, 'no part of its own', 'eyes, brows, hair, clothes'), f'one extruded body passed: {bare}')
    expect(not fc.segments(B, quiet=True, needs=())['notes'], 'a design that has none of them (needs=()) was refused')
    expect(flagged(fc.segments(B, clothes, [o for o in kit if 'brow' not in o.name], quiet=True)['notes'], 'for brows:'), 'missing brows went unnoticed')
    expect(flagged(fc.check(B, quiet=True, hero=True), 'no part of its own') and not flagged(fc.check(B, quiet=True), 'no part of its own'), 'check(hero=True) does not ask for parts, or asks without it')


@case('fault: hair in one piece and clothes in the material of the skin are reported')
def _():
    B, clothes, kit = dressed(); helmet = [o for o in kit if 'lock' not in o.name] + [kit[-1]]
    expect(flagged(fc.segments(B, clothes, helmet, quiet=True)['notes'], 'helmet'), 'hair of one piece went unnoticed')
    clothes[0].data.materials.clear(); clothes[0].data.materials.append(B.mesh.data.materials[0]); expect(flagged(fc.segments(B, clothes, kit, quiet=True)['notes'], 'shirt', 'material of the skin'), 'a shirt with the material of the skin went unnoticed')


@case('the rest pose is measured: A pose and T pose pass, hanging and raised arms, bent elbows and uneven sides do not')
def _():
    for arms, want in ((0, 'T'), (38, 'A'), (55, 'A')):
        r = fc.pose(f.body(1.6, 6, arms=arms, name=f'b{arms}').joints, quiet=True); expect(r['pose'] == want and not r['notes'], f'arms={arms}: {r}'); near(r['arms'], arms, 1.5, f'arms={arms}')
    r = fc.pose(f.body(1.6, 6, arms=75).joints, quiet=True); expect(r['pose'] is None and flagged(r['notes'], 'against the body'), f'hanging arms: {r}')
    J = {k: Vector(v) for k, v in f.body(1.6, 6).joints.items()}
    up = dict(J); up['wrist.L'] = J['shoulder.L'] + Vector((.3, 0, .2)); up['wrist.R'] = J['shoulder.R'] + Vector((-.3, 0, .2)); expect(flagged(fc.pose(up, quiet=True)['notes'], 'over level'), 'raised arms went unnoticed')
    bent = dict(J); bent['wrist.L'] = J['elbow.L'] + Vector((0, -.2, 0)); n = fc.pose(bent, quiet=True)['notes']; expect(flagged(n, 'elbow.L') and flagged(n, 'hang differently'), f'a bent elbow on one side: {n}')
    knee = dict(J); knee['ankle.L'] = J['knee.L'] + Vector((0, .3, -.2)); expect(flagged(fc.pose(knee, quiet=True)['notes'], 'knee.L'), 'a bent knee went unnoticed')
    wide = dict(J); wide['knee.L'] = J['hip.L'] + Vector((.2, 0, -.3)); wide['ankle.L'] = J['hip.L'] + Vector((.4, 0, -.6)); expect(flagged(fc.pose(wide, quiet=True)['notes'], 'from upright'), 'a leg stuck out went unnoticed')
    ahead = dict(J)
    for s_ in ('.L', '.R'): d = 1 if s_ == '.L' else -1; ahead['elbow' + s_] = J['shoulder' + s_] + Vector((.15 * d, -.15, 0)); ahead['wrist' + s_] = J['shoulder' + s_] + Vector((.3 * d, -.3, 0))
    expect(flagged(fc.pose(ahead, quiet=True)['notes'], 'forward or back'), 'arms held forward went unnoticed'); expect(flagged(fc.pose({'hip.L': (0, 0, 1)}, quiet=True)['notes'], 'missing'), 'missing joints went unnoticed')


@case('a light body for a hero is all quads and inside the budget')
def _():
    L = f.retopo(f.body(1.6, 6)); n = len(L.mesh.data.polygons); expect(all(q.loop_total == 4 for q in L.mesh.data.polygons) and n < mesh_check.HERO_FACES[1] / 4, f'{n} faces: too many to leave room for head, hair and clothes')


@case('fault: a garment stays near the body whatever the gap: no point shoots off where the cloth folds')
def _():
    body = f.body(height=1.6, heads=6)
    for gap in (.008, .012, .016):
        g = f.garment(body.mesh, lambda p: .74 < p.z < 1.33 and abs(p.x) < .36, gap, name='shirt'); bpy.context.view_layer.update(); expect(max(g.dimensions) < .8, f'a shirt with a gap of {gap} is {max(g.dimensions):.2f} m wide'); expect(not flagged(mesh_check.check([g], quiet=True)[0][0][2], 'a spike'), 'a spike')

@case('a drawn outline does not fool the figure check: joints stay inside the skin and clothes stay above it')
def _():
    body = f.body(height=1.6, heads=6); light = f.retopo(body); shirt = f.garment(light.mesh, lambda p: .74 < p.z < 1.33 and abs(p.x) < .36, .012, name='shirt')
    seen = lambda: [str(n) for n in fc.check(light, clothes=[shirt], quiet=True)]
    before = seen()
    for o in (light.mesh, shirt): m = o.modifiers.new('ink', 'SOLIDIFY'); m.thickness, m.offset, m.use_flip_normals = .008, 1, True
    after = seen(); expect(before == after, f'with an outline: {[n for n in after if n not in before]}')


@case('hands with fingers: all quads, closed, no point of six edges, three bones a finger with weights of their own, and no finding')
def _():
    for heads in (4, 7):
        B = f.body(1.6, heads, name=f'hands{heads}'); plain = f.retopo(B, subdivide=0); L = f.retopo(B, subdivide=1, fingers=True, name='with fingers'); me = L.mesh.data; holes, volume = closed(L.mesh)
        expect(holes == 0 and volume > 0 and all(len(p.vertices) == 4 for p in me.polygons), f'{heads} heads: {holes} open edges, {sum(len(p.vertices) != 4 for p in me.polygons)} faces are not quads')
        most = max(Counter(i for e in me.edges for i in e.vertices).values()); expect(most <= 5, f'{heads} heads: a point with {most} edges, which pinches')
        new = set(L.bones) - set(plain.bones); expect(new == {f'{n} {k}.{s}' for n in ('thumb', 'index', 'middle', 'ring', 'little') for k in (1, 2, 3) for s in 'LR'}, f'{heads} heads: the bones added are {sorted(new)}')
        notes = fc.check(L, quiet=True) + fc.fit(L.mesh, B.mesh, B.head_size, quiet=True)['notes']; expect(not notes, f'{heads} heads: {notes}')
        own = [v for v in me.vertices if me.attributes['own weights'].data[v.index].value]; expect(len(own) > 200 and all(abs(sum(g.weight for g in v.groups) - 1) < .01 for v in own), f'{heads} heads: {len(own)} points with weights of their own')
        tip = lambda n, s='L': Vector(L.bones[f'{n} 3.{s}'][1]); expect(tip('index').x > 0 and (tip('thumb') - tip('index')).length > .3 * (tip('index') - Vector(L.bones['hand.L'][0])).length, f'{heads} heads: the thumb does not stand off the fingers')
        expect((tip('index') - Vector((-tip('index', 'R').x, *tip('index', 'R')[1:]))).length < 1e-4, f'{heads} heads: the hands do not mirror')
    expect(not plain.mesh.data.attributes.get('own weights'), 'a mitten was given weights of its own')


def stand_and_cloth():
    """A closed post and a wide tube of cloth round it, open above and below: 26 cm of it hang free."""
    post = b.lathe('post', [(0, 0), (.10, 0), (.10, .5), (.13, .55), (.13, .6), (0, .62)], segments=40); n, k = 64, 26
    V = [(.16 * math.cos(6.28318 * i / n), .16 * math.sin(6.28318 * i / n), .64 - .02 * j) for j in range(k) for i in range(n)]
    return post, b.add('cloth', V, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(k - 1) for i in range(n)])


@case('drape: cloth hangs in folds of its own, stays off the body and fast where it is held, and leaves the scene as it was')
def _():
    post, cloth = stand_and_cloth(); before = [v.co.copy() for v in cloth.data.vertices]; cloth.modifiers.new('sub', 'SUBSURF'); sc = bpy.context.scene; sc.frame_set(7); was = (sc.frame_current, sc.frame_start, sc.frame_end)
    f.drape(cloth, post, frames=24, loose=.15); now = [v.co for v in cloth.data.vertices]; low = [math.hypot(p.x, p.y) for p in now if p.z < .4]
    expect(len(now) == len(before) and max((a - c).length for a, c in zip(before[:64], now[:64])) < 1e-4, 'the edge it hangs from moved'); spread = max(low) - min(low); expect(spread > .02, f'the hem is still a circle: it varies by {spread * 1000:.0f} mm')
    expect(min(low) > .099, f'the cloth lies {(.1 - min(low)) * 1000:.0f} mm inside the post'); expect([x.type for x in cloth.modifiers] == ['SUBSURF'] and not post.modifiers and not cloth.vertex_groups and (sc.frame_current, sc.frame_start, sc.frame_end) == was, 'drape left something behind')
    metric('drape: how far the folds stand out', spread * 1000, better='higher', unit='mm')


@case('drape: cloth pinched between two bodies stays on the outside of both')
def _():
    from mathutils.bvhtree import BVHTree
    pair = [b.lathe('post', [(0, 0), (.1, 0), (.1, .6), (0, .62)], at=(x, 0, 0), segments=40) for x in (0, .206)]; n, k = 64, 26
    V = [(.112 * math.cos(math.tau * i / n), .112 * math.sin(math.tau * i / n), .64 - .02 * j) for j in range(k) for i in range(n)]; cloth = b.add('cloth', V, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(k - 1) for i in range(n)])
    f.drape(cloth, pair, frames=24, loose=.15); bpy.context.view_layer.update()
    for p in pair:
        tree = BVHTree.FromPolygons([p.matrix_world @ v.co for v in p.data.vertices], [tuple(q.vertices) for q in p.data.polygons]); near_ = [(v.co, tree.find_nearest(v.co)) for v in cloth.data.vertices]
        low = min((c - h[0]).dot(h[1]) for c, h in near_); expect(low > .001, f'the cloth lies {-low * 1000:.1f} mm under the skin')


@case('fault: drape without gravity, with nothing held, or with no open edge says so')
def _():
    post, cloth = stand_and_cloth(); sc = bpy.context.scene
    def refused(word, **kw):
        try: f.drape(kw.pop('cloth', cloth), post, frames=2, **kw)
        except ValueError as e: expect(word in str(e), f'{e}'); return
        raise AssertionError(f'drape went ahead ({word})')
    sc.use_gravity = False; refused('gravity'); sc.use_gravity = True; refused('no point', hold=lambda p: False); refused('no open edge', cloth=b.lathe('ball', [(0, 0), (.2, .1), (0, .2)]))


@case('expressions: the drawn face moves by shape keys, a closed eye meets its lower line, and a wrong name is refused')
def _():
    flat = lambda name: bpy.data.materials.new(name); h = f.Head(.24, (0, 0, 1.4)); mats = {k: flat(k) for k in ('white', 'iris', 'iris_low', 'pupil', 'glint', 'lash', 'brow', 'line', 'inside', 'tongue', 'fold')}
    P = f.expressions(h, mats); keys = {k.name for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]}; expect(keys == set(f.EXPRESSIONS), f'the keys are {sorted(keys)}')
    expect(all(k.value == 0 for o in P if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]), 'the face does not start at rest')
    def at(part, side): dg = bpy.context.evaluated_depsgraph_get(); return [o.matrix_world @ v.co for o in P if o.name.split('.')[0] == part and (o.matrix_world @ o.data.vertices[0].co).x * side > 0 for v in o.evaluated_get(dg).data.vertices]
    tall = lambda c: max(p.z for p in c) - min(p.z for p in c); eye = [(tall(at('eye white', s)) if at('eye white', s) else 0) for s in (1, -1)]; expect(min(eye) > .02, f'no eye white was found: {[o.name for o in P]}')
    f.express(P, {'blink.L': 1}); expect(tall(at('eye white', 1)) < .35 * eye[0], 'the left eye did not close'); near(tall(at('eye white', -1)), eye[1], 1e-5, 'the right eye while the left one closes')
    f.express(P, {'open': 1}, frame=5); expect(any(o.data.shape_keys and o.data.shape_keys.animation_data for o in P), 'frame= set no key'); near(tall(at('eye white', 1)), eye[0], 1e-5, 'the left eye afterwards')
    try: f.express(P, {'grin': 1})
    except ValueError as e: expect('grin' in str(e) and 'smile' in str(e), f'{e}')
    else: raise AssertionError('a key that does not exist was accepted')


# ------------------------------------------------------------------ first review of the hero upgrades
@case('hands and bodies never pass through themselves: chibi to adult, every level, thick and thin limbs', slow=True)
def _():
    for heads, limbs, levels in ((3, 1, (1, 2)), (3.5, 1, (2,)), (6, 1, (0, 1, 2)), (6, .75, (2,)), (6, 1.4, (1,)), (8, 1, (1, 2))):
        B = f.body(1.6, heads, limbs=limbs, name=f'whole{heads}{limbs}')
        for level in levels:
            for hand in (True, False) if level == 2 else (True,):
                L = f.retopo(B, subdivide=level, fingers=hand); h = mesh_check.self_hits(L.mesh, quiet=True); n = h['inside'], h['other']; expect(n == (0, 0), f'{heads} heads, limbs {limbs}, level {level}, fingers {hand}: {n} faces pass through the skin, as drawn and along other diagonals'); expect(not flagged(fc.check(L, quiet=True), 'face into the body'), f'{heads} heads, level {level}: rings crossed'); bpy.data.objects.remove(L.mesh)


@case('the grid of the hands is sound as it is laid, before the last crossed faces are pulled apart')
def _():
    keep, seen = mesh_check.untangle, []; mesh_check.untangle = lambda me: seen.append((b.add('laid', [v.co[:] for v in me.vertices], [tuple(p.vertices) for p in me.polygons]), len(mesh_check.crossing(me))))
    try:
        for heads in (6, 8): f.retopo(f.body(1.6, heads, name=f'raw{heads}'), subdivide=1, fingers=True)
    finally: mesh_check.untangle = keep
    drawn = [mesh_check.self_hits(o, quiet=True)['inside'] for o, _ in seen]; expect(seen and max(drawn) == 0 and max(n for _, n in seen) <= 4, f'faces that cross before the repair: {drawn} as drawn, {[n for _, n in seen]} along either diagonal')


def _tube(name, r=.13, z0=.45, z1=.75, group=None):
    k, rows = 24, 12; o = b.add(name, [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), z0 + (z1 - z0) * j / rows) for j in range(rows + 1) for i in range(k)], [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(rows) for i in range(k)])
    if group: o.vertex_groups.new(name=group).add([0, 1, 2], .7, 'REPLACE')
    return o


@case('fault: drape leaves the garment its own groups, the body its collision settings, a twin its shape, and moves every shape key')
def _():
    post = b.box('post', (.2, .2, 1), round=.02, at=(0, 0, .5)); c = post.modifiers.new('mine', 'COLLISION'); post.collision.thickness_outer, post.collision.cloth_friction = .03, 5
    s = _tube('skirt', group='held'); s.modifiers.new('drape', 'SUBSURF'); twin = bpy.data.objects.new('twin', s.data); bpy.context.scene.collection.objects.link(twin); twin.location.x = 3; was = [v.co.copy() for v in twin.data.vertices]
    f.drape(s, [post], frames=6, hold=lambda p: p.z > .74); expect(max((v.co - w).length for v, w in zip(s.data.vertices, was) if w.z > .74) < .002, 'what was held fell: the garment\'s own group "held" was used'); expect([g.name for g in s.vertex_groups] == ['held'] and [round(x.weight, 2) for x in s.data.vertices[0].groups] == [.7], f'its own group: {[g.name for g in s.vertex_groups]}')
    near(post.collision.thickness_outer, .03, 1e-6, 'thickness'); near(post.collision.cloth_friction, 5, 1e-6, 'friction'); expect(c.name in post.modifiers and [m.type for m in s.modifiers] == ['SUBSURF'], 'modifiers')
    expect(all((v.co - w).length < 1e-9 for v, w in zip(twin.data.vertices, was)) and s.data != twin.data, 'the twin fell along'); expect(max((v.co - w).length for v, w in zip(s.data.vertices, was)) > .005, 'nothing moved')
    k = _tube('keyed'); k.shape_key_add(name='Basis'); wide = k.shape_key_add(name='wide')
    for x in wide.data: x.co.x *= 1.2
    wide.value = .5; gap = [(a.co - q.co).copy() for a, q in zip(wide.data, k.data.shape_keys.key_blocks[0].data)]; shown = lambda: [v.co.copy() for v in k.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]
    a = shown(); f.drape(k, [post], frames=6); bpy.context.view_layer.update(); d = max((p - q).length for p, q in zip(a, shown())); expect(d > .005, f'a garment with shape keys shows no change ({d:.4f} m)'); expect(all(((x.co - y.co) - g).length < 1e-5 for x, y, g in zip(wide.data, k.data.shape_keys.key_blocks[0].data, gap)), 'the keys changed against each other')


@case('drape: what hold= names stays where it is, and stiff leather folds less than silk')
def _():
    post = b.box('post', (.2, .2, 1), round=.02, at=(0, 0, .5)); o = _tube('low'); was = [v.co.copy() for v in o.data.vertices]; f.drape(o, [post], hold=lambda p: p.z < .46, frames=8)
    expect(max((v.co - w).length for v, w in zip(o.data.vertices, was) if w.z < .46) < .004, 'what was held moved'); expect(max((v.co - w).length for v, w in zip(o.data.vertices, was)) > .01, 'nothing moved')
    def folds(stiff): o = _tube('cloth'); f.drape(o, [post], frames=14, loose=.2, stiff=stiff); r = [math.hypot(v.co.x, v.co.y) for v in o.data.vertices if v.co.z < .5]; m = sum(r) / len(r); return math.sqrt(sum((x - m) ** 2 for x in r) / len(r))
    silk, leather = folds(.02), folds(60); expect(silk > 1.3 * leather, f'folds of silk {silk * 1000:.2f} mm, of leather {leather * 1000:.2f} mm')


@case('fault: parts are told by whole words, or by kinds=; a clock and an eyebrow are neither hair nor eyes')
def _():
    B = f.body(1.6, 6); B.mesh.data.materials.append(bpy.data.materials.new('skin')); wrong = [b.box(n, (.1, .1, .1)) for n in ('clock', 'eyebrow.L', 'laptop', 'furniture')]; r = fc.segments(B, parts=wrong, quiet=True)
    expect(not r['found']['hair'] and not r['found']['eyes'] and not r['found']['clothes'] and len(r['found']['brows']) == 1, f'{r["found"]}'); expect(flagged(r['notes'], 'no part of its own for eyes, hair, clothes'), f'{r["notes"]}')
    r = fc.segments(B, parts=wrong, quiet=True, kinds={'hair': [wrong[0]], 'eyes': [wrong[2]]}); expect(r['found']['hair'] == ['clock'] and r['found']['eyes'] == ['laptop'], f'{r["found"]}')


@case('fault: arms that cross the body and arms between a T and an A pose are reported')
def _():
    J = dict(f.body(1.6, 6).joints); expect(fc.pose(J, quiet=True)['pose'] == 'A', 'the default body'); crossed = dict(J)
    for s, x in (('.L', -.3), ('.R', .3)): crossed['wrist' + s] = Vector((x, J['wrist' + s].y, J['shoulder' + s].z - .25)); crossed['elbow' + s] = (crossed['wrist' + s] + J['shoulder' + s]) / 2
    r = fc.pose(crossed, quiet=True); expect(flagged(r['notes'], 'crosses the body') and r['pose'] is None, f'{r}')
    r = fc.pose(f.body(1.6, 6, arms=15).joints, quiet=True); expect(flagged(r['notes'], 'neither a T pose') and r['pose'] is None, f'{r}')
@case('names written in one word count as well: lefteye, undershirt, necktie, kimono; an eyebrow is not an eye')
def _():
    import finding
    for name, kind in (('lefteye', 'eyes'), ('RightEye', 'eyes'), ('righteyebrow', 'brows'), ('undershirt', 'clothes'), ('necktie', 'clothes'), ('stockings', 'clothes'), ('kimono', 'clothes'), ('leftboot', 'clothes')): expect(finding.named(name, *fc.KINDS[kind]), f'{name} is not {kind}')
    for name in ('eyebrow', 'righteyebrow', 'leftover', 'eyelid'): expect(not finding.named(name, *fc.KINDS['eyes']), f'{name} was taken for an eye')


def in_layers(heads, height, light, applied):
    """A body of the kit in trousers, shirt and coat grown from it, as somebody would dress it; applied: the thickness made into mesh."""
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    body = f.body(height=height, heads=heads); J = body.joints; s = height / 1.6; hip = J['hip.L'].z; shoulder = J['shoulder.L']
    skin = f.retopo(body).mesh if light else body.mesh
    worn = [f.garment(skin, lambda p: .08 * height < p.z < hip + .06 * s and abs(p.x) < .25 * s, .006 * s, name='trousers'),
            f.garment(skin, lambda p: hip < p.z < shoulder.z + .04 * s and abs(p.x) < abs(shoulder.x) + .08 * s, .012 * s, name='shirt'),
            f.garment(skin, lambda p: hip - .1 * s < p.z < shoulder.z + .03 * s and abs(p.x) < abs(shoulder.x) + .1 * s, .022 * s, name='coat')]
    if applied:
        for o in worn: bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='Solidify')
    bpy.context.view_layer.update(); return skin, worn


def holed(skin, coat, front, s):
    """Pull a patch of the coat in under the skin, on the chest (front -1) or the back, where a camera sees it. Returns its height and how to undo it."""
    zs = [v.co.z for v in coat.data.vertices]; z = (min(zs) + max(zs)) / 2; tree = lambda o: BVHTree.FromBMesh(mesh_check._layer([o])[0])
    at = tree(coat).ray_cast(Vector((.03 * s, front * 2, z)), Vector((0, -front, 0)))[0]; normals = [v.normal.copy() for v in coat.data.vertices]
    near = min((v for v in coat.data.vertices if v.normal.y * front > .5), key=lambda v: (v.co - at).length); middle, out = near.co.copy(), near.normal.copy()
    deep = tree(skin).ray_cast(middle, -out)[3] + .008; was = [v.co.copy() for v in coat.data.vertices]; wide = 1.6 * (.03 * s + .01)
    for v, n in zip(coat.data.vertices, normals):
        d = (v.co - middle).length
        if d < wide and n.dot(out) > .5: v.co -= n * deep * max(0, 1 - (d / wide) ** 4)
    coat.data.update()
    def undo():
        for v, c in zip(coat.data.vertices, was): v.co = c
        coat.data.update()
    return z, undo


def dress_up(heads, height, light, applied):
    skin, worn = in_layers(heads, height, light, applied); what = f'{heads} heads, {"light" if light else "fine"} skin, thickness {"applied" if applied else "as a modifier"}'
    r = mesh_check.layers([skin, *worn], quiet=True); bad = [n for n in r['notes'] if n.severity != 'note']
    expect(not bad, f'{what}: sound clothes get {bad}')
    for two in ((worn[0], worn[2]), (worn[1], worn[2])):
        r = mesh_check.layers(two, quiet=True); expect(not any(n.severity == 'must fix' for n in r['notes']), f'{what}: {[str(n)[:80] for n in r["notes"]]}')
    r = mesh_check.layers(worn[:2], quiet=True); expect(not r['pairs'] and all(n.severity == 'note' for n in r['notes']), f'{what}, trousers and shirt alone: {[str(n) for n in r["notes"]]}')
    for front in (-1, 1):
        z, undo = holed(skin, worn[-1], front, height / 1.6); r = mesh_check.layers([skin, *worn], quiet=True)
        expect(any(p['outer'] == 'coat' and abs(p['at'][2] - z) < .1 * height / 1.6 + .05 for p in r['pairs']), f'{what}: a hole in the {"chest" if front < 0 else "back"} of the coat is not found: {r["pairs"]}')
        undo()


@case('fault: on a dressed body of 6 heads no sound cloth is a fault, and a hole that is seen is one')
def _():
    for applied in (False, True): dress_up(6, 1.6, False, applied)


@case('fault: dressed bodies of 3 to 7.5 heads, fine and light skin: no false alarm, every seen hole found', slow=True)
def _():
    for heads, height in ((3, 1.0), (5, 1.4), (6, 1.6), (7.5, 1.75)):
        for light in (False, True):
            for applied in (False, True):
                if not (heads == 6 and not light): dress_up(heads, height, light, applied)


# ------------------------------------------------------------------ people by age (issue 21)
# The preset table of research_notes/People of every age/proportions_by_age.md, section 4, written out again here: heads, the crotch
# over the height, the height against the adult, the hips over the height (None where the table has no target). Where it gives men
# and women, the mean.
TABLE = {'infant': (4.65, .37, .44, None), 'toddler': (5.05, .42, .51, None), 'young child': (6.0, .46, .64, None), 'older child': (6.7, .475, .755, .1785),
         'preteen': (7.45, .48, .895, .195), 'teenager': (7.85, .4775, .96, .20), 'adult': (8.0, .48, 1.0, .207), 'middle age': (8.0, .48, .99, .207), 'elder': (7.8, .495, .97, .207)}


def crown(B): return max(max(h.z, t.z) for h, t, _ in B.bones.values()) + getattr(B, 'stooped', 0)      # the height upright: a stooped back takes some


def crotch(B):
    """The crotch over the height: the first skin met going straight up between the legs, as the note's measure_body.py does it."""
    return B.mesh.ray_cast(Vector((0, B.joints['hips'].y, -.01)), Vector((0, 0, 1)))[1].z / crown(B)


def hip_breadth(B):
    """The widest part round the hip joints, over the height, walking out from the middle until there is a gap (the arm)."""
    H = crown(B); me = B.mesh.data; z0 = B.joints['hip.L'].z; best = 0
    for z in (z0 - .02 * H + i * .0125 * H for i in range(9)):
        if z / H < crotch(B) + .01: continue
        xs = []
        for e in me.edges:
            a, c = (me.vertices[i].co for i in e.vertices)
            if (a.z - z) * (c.z - z) < 0: xs.append(abs(a.x + (c.x - a.x) * (z - a.z) / (c.z - a.z)))
        edge = 0
        for x in sorted(xs):
            if x - edge > .015 * H: break
            edge = x
        best = max(best, 2 * edge / H)
    return best


@case('without age= the body is the one it was before the ages came', slow=True)
def _():
    # fixtures/body_without_age.json: first measured before age= came, and written anew for issue 181 (the stance), on that branch's
    # figure.py on Blender 5.0.1; the mesh is allowed a little for the voxel remesh of other versions. A change to the default body
    # that is meant must write this file anew, in the same commit, and say so.
    with open(os.path.join(HERE, 'fixtures', 'body_without_age.json')) as fh: was = json.load(fh)
    for r in was:
        reset(); B = f.body(**r['build']); me = B.mesh.data; what = r['build'] or 'the default'; bm = bmesh.new(); bm.from_mesh(me)
        near(len(me.vertices), r['points'], .005 * r['points'], f'{what}: points'); near(bm.calc_volume(), r['volume'], .002 * r['volume'], f'{what}: volume')
        near(sum(x.calc_area() for x in bm.faces), r['area'], .002 * r['area'], f'{what}: area'); bm.free()
        for i in range(3):
            near(min(v.co[i] for v in me.vertices), r['box'][i], .001, f'{what}: lowest {"xyz"[i]}'); near(max(v.co[i] for v in me.vertices), r['box'][i + 3], .001, f'{what}: highest {"xyz"[i]}')
            near(sum(v.co[i] for v in me.vertices) / len(me.vertices), r['middle'][i], .001, f'{what}: the middle of the points in {"xyz"[i]}')
        expect(set(B.joints) == set(r['joints']) and set(B.bones) == set(r['tails']), f'{what}: joints or bones came or went')
        for k, p in r['joints'].items(): near((B.joints[k] - Vector(p)).length, 0, 2e-5, f'{what}: joint {k}')
        for k, p in r['tails'].items(): near((B.bones[k][1] - Vector(p)).length, 0, 2e-5, f'{what}: the tail of {k}')
        near(B.head_size, r['head'], 1e-5, f'{what}: head_size'); near(B.neck_top, r['neck'], 1e-5, f'{what}: neck_top')


@case('each age preset builds its own table values, measured on the mesh', slow=True)
def _():
    adult = crown(f.body(age='adult'))
    for age, (heads, legs, grown, hips) in TABLE.items():
        reset(); B = f.body(age=age)
        near(crown(B) / B.head_size, heads, .06, f'{age}: heads'); near(crotch(B), legs, .003, f'{age}: the crotch over the height')
        near(crown(B) / adult, grown, .004, f'{age}: height against the adult'); near(min(v.co.z for v in B.mesh.data.vertices), 0, .006 * crown(B), f'{age}: the soles')
        if hips: between(hip_breadth(B), hips - .012, hips + .012, f'{age}: hips over the height')
        metric(f'{age}: crotch over the height', crotch(B))
    reset(); child = f.body(age='child'); near(crown(child), crown(f.body(age='older child')), 1e-6, "'child' is the older child")


@case('age: a young child is not a scaled adult: a straighter trunk, smaller shoulders, a shorter neck', slow=True)
def _():
    def wide(B, z):
        xs = [abs(v.co.x) for v in B.mesh.data.vertices if abs(v.co.z - z) < .012 * crown(B) and abs(v.co.x) < B.joints['shoulder.L'].x]
        return 2 * max(xs) / crown(B)
    def shape(**kw):
        reset(); B = f.body(**kw); J = B.joints; H = crown(B)
        return (wide(B, J['waist'].z), 2 * J['shoulder.L'].x / H, (B.neck_top - J['shoulder.L'].z) / H,
                (max(v.co.x for v in B.mesh.data.vertices if abs(v.co.z - J['shoulder.L'].z - .03 * H) < .004 * H) - J['shoulder.L'].x) / H)       # how far the cap reaches over the joint
    young = shape(age='young child'); plain = shape(heads=6, height=1.6 * .64)       # the kit's own figure of the same head count and height
    expect(young[0] > 1.07 * plain[0], f'the waist of a young child is filled: {young[0]:.3f} of the height against {plain[0]:.3f}')
    expect(young[1] < .97 * plain[1], f'narrower shoulders: {young[1]:.3f} against {plain[1]:.3f}')
    expect(young[2] < .90 * plain[2], f'a shorter neck: {young[2]:.3f} against {plain[2]:.3f}')
    expect(young[3] < .75 * plain[3], f'a smaller cap over the shoulder: {young[3]:.4f} against {plain[3]:.4f}')


@case('age: a cut at the shoulder joints takes far more off the hips of an infant than of an adult')
def _():
    share, cut, whole = {}, {}, {}
    for age in ('infant', 'adult'):
        reset(); B = f.body(age=age); J = B.joints; H = crown(B); wide = hip_breadth(B); share[age] = 2 * .95 * J['shoulder.L'].x / H / wide
        arm = [(J[a + '.' + n], J[c + '.' + n]) for n in 'LR' for a, c in (('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand'))]
        def from_arm(p): return min((p - (a + (c - a) * min(1, max(0, (p - a).dot(c - a) / (c - a).length_squared)))).length for a, c in arm)
        shorts = lambda p: J['knee.L'].z < p.z < J['waist'].z
        for into, where in ((cut, lambda p: shorts(p) and abs(p.x) < .95 * J['shoulder.L'].x), (whole, lambda p: shorts(p) and from_arm(p) > .055 * H)):
            g = f.garment(B.mesh, where, .004 * H, name='shorts'); into[age] = 2 * max(abs(v.co.x) for v in g.data.vertices if abs(v.co.z - J['hip.L'].z) < .03 * H) / H / wide
    between(share['infant'], .75, .87, 'infant: a cut at .95 of the shoulder joints, over the width of the hips')
    between(share['adult'], .89, 1.0, 'adult: the same')
    expect(cut['infant'] < .9 and whole['infant'] > .97 and whole['adult'] > .97, f'shorts over the hips they cover: cut by the shoulder joints {cut}, by the distance to the arm {whole}')


@case('age: a number of years lies between the presets, and what is outside the table is refused or held')
def _():
    five, eight = f.age_of(5), f.age_of(8); mid = f.age_of(6.5)
    for k in ('heads', 'crotch', 'grown'): near(mid[k], (five[k] + eight[k]) / 2, 1e-9, f'6.5 years: {k}')
    for years in (18, 25, 40): near(f.age_of(years)['heads'], 8, 1e-9, f'{years} years: heads'); near(f.age_of(years)['grown'], 1, 1e-9, f'{years} years: height')
    for k in ('heads', 'crotch', 'grown', 'stoop'): near(f.age_of(90)[k], f.age_of('elder')[k], 1e-9, f'past 75 the elder: {k}')
    for bad in (0, .5, -3, float('nan'), 'baby'):
        try: f.age_of(bad); expect(False, f'age={bad!r} was accepted')
        except ValueError: pass
    for bad in (20, 46):
        try: f.body(stoop=bad); expect(False, f'stoop={bad} was accepted')
        except ValueError: pass


@case('age: an argument given beside it wins, and the ages keep their own legs with a smaller head', slow=True)
def _():
    B = f.body(age='toddler', height=1.2); near(crown(B), 1.2, .01, 'height= beside age')
    B = f.body(age='toddler', heads=7.5); near(crown(B) / B.head_size, 7.5, .05, 'heads= beside age'); near(crotch(B), .42, .007, 'a toddler with a smaller head keeps the legs of a toddler')
    chibi = f.body(age='toddler', heads=2.5); between(crotch(chibi), .22, .26, 'a chibi toddler: the crotch comes down as the kit\'s does')
    elder = f.body(age='elder', heads=8); near(crotch(elder), .495, .003, 'an elder of eight heads keeps the elder\'s legs')
    for key, value in (('hips', 1.25), ('shoulders', 1.25), ('limbs', 1.25)):
        a, c = f.body(age='older child'), f.body(age='older child', **{key: value})
        bone = {'hips': 'hip.L', 'shoulders': 'shoulder.L'}.get(key)
        if bone: expect(c.joints[bone].x > 1.1 * a.joints[bone].x, f'{key}={value} beside age did not widen')
        else: thigh = [fc.anatomy(B, quiet=True)['measures']['thigh thickness'] for B in (a, c)]; between(thigh[1] / thigh[0], 1.15, 1.35, 'limbs=1.25 beside age: the thickness of the thigh')
    same = f.body(age='older child', hips=1.0); between(hip_breadth(same) / hip_breadth(f.body(age='older child')), 1.06, 1.5, 'hips=1 beside age is the kit\'s own pelvis, not the preset\'s narrower one: the ratio of the hips')


@case('age: the elder leans in the upper back, head upright and arms as before; stoop= leans further', slow=True)
def _():
    straight, elder, bent = f.body(age='elder', stoop=30), f.body(age='elder'), f.body(age='elder', stoop=45)
    lean = [(B.joints['neck'] - straight.joints['neck']) for B in (elder, bent)]
    def curve(B):
        """How far the skin of the back turns, in degrees: the slope of its outline, steepest against flattest, from the waist to the neck."""
        H = crown(B); zs = [B.joints['waist'].z - .03 * H + i * .0025 * H for i in range(200)]; at = []
        for z in (z for z in zs if z < B.joints['neck'].z + .02 * H):
            hit = B.mesh.ray_cast(Vector((0, 2, z)), Vector((0, -1, 0)))
            if hit[0]: at.append((z, hit[1].y))
        slopes = []
        for z0, _ in at[12:-12]:
            part = [(z, y) for z, y in at if abs(z - z0) < .03 * H]; mz = sum(z for z, _ in part) / len(part); my = sum(y for _, y in part) / len(part)
            slopes.append(math.degrees(math.atan(sum((z - mz) * (y - my) for z, y in part) / sum((z - mz) ** 2 for z, _ in part))))
        return max(slopes) - min(slopes)
    built = curve(straight); between(built, 18, 25, 'the back as the kit builds it, stoop 30: degrees on the mesh')
    for stoop, B in ((35, elder), (40, f.body(age='elder', stoop=40)), (45, bent)):
        near(curve(B), stoop, 1.5, f'stoop={stoop}: degrees that the outline of the back turns'); metric(f'degrees of the back at stoop={stoop}', curve(B))
    lean = [(B.joints['neck'] - straight.joints['neck']) for B in (elder, bent)]
    expect(lean[0].y < -.02 and lean[1].y < 1.5 * lean[0].y and lean[1].z < -.004, f'the neck goes forward and down: {[tuple(round(x, 4) for x in v) for v in lean]}')
    low = (bent.joints['chest'] - straight.joints['chest']).length / lean[1].length
    expect(low < .06, f'it is the upper back that curves: the chest joint moves {low:.2f} as far as the neck joint')
    back = lambda B: max(v.co.y for v in B.mesh.data.vertices if abs(v.co.x) < .03 and B.joints['chest'].z < v.co.z < B.joints['neck'].z)
    front = lambda B: min(v.co.y for v in B.mesh.data.vertices if abs(v.co.x) < .03 and B.joints['chest'].z < v.co.z < B.joints['neck'].z)
    expect(front(bent) < front(straight) - .004, f'the skin leans with the joints: {front(bent):.3f} against {front(straight):.3f}')
    def flesh(B, k):
        p = B.joints[k]; return min((v.co - p).length for v in B.mesh.data.vertices)
    for k in ('elbow.L', 'wrist.L'): near(flesh(bent, k), flesh(straight, k), .004, f'the skin of the arm stays round {k}')
    for B in (elder, bent): expect(not fc.check(B, quiet=True, age='elder'), f'a stooped elder is held to its height upright: {fc.check(B, quiet=True, age="elder")}')


# Small forms that the age table sizes (AGES: cap, pelvis, the foot kept from 40), each over the height, measured on the builds: the outer
# width over the top of the shoulder, the radius of the upper arm near the shoulder, the breadth of the buttocks, the breadth of the trunk
# a little over the hips, the length of the foot.
FORMS = {'infant': (.2796, .0368, .1430, .1921, .1636), 'toddler': (.2570, .0310, .1255, .1799, .1519), 'young child': (.2355, .0246, .1328, .1711, .1402),
         'older child': (.2419, .0256, .1264, .1692, .1418), 'elder': (.2531, .0248, .1771, .1817, .1439)}


def forms(B):
    J = B.joints; V = [v.co for v in B.mesh.data.vertices]; S, E = J['shoulder.L'], J['elbow.L']; H = crown(B)
    cap = 2 * max(v.x for v in V if abs(v.z - S.z - .016 * H) < .005 * H)
    ax = (E - S).normalized(); L = (E - S).length
    r = [d for d in ((v - S - ax * (v - S).dot(ax)).length for v in V if v.x > S.x and .22 * L < (v - S).dot(ax) < .32 * L) if d < .06 * H]
    def wide(z, behind): return 2 * max(abs(v.x) for v in V if abs(v.z - z) < .006 * H and v.y > J['hips'].y + behind * H and abs(v.x) < .95 * S.x)
    feet = [v.y for v in V if v.z < J['ankle.L'].z]
    return tuple(x / H for x in (cap, sum(r) / len(r), wide(J['hip.L'].z + .03 * H, .05), wide(J['hip.L'].z + .075 * H, -1), max(feet) - min(feet)))


@case('age: the shoulder cap, upper arm, buttocks, lower trunk and foot of the small and the old are the ones drawn for them', slow=True)
def _():
    for age, want in FORMS.items():
        reset(); got = forms(f.body(age=age))
        for name, x, y, tol in zip(('shoulder cap', 'upper arm', 'buttocks', 'lower trunk', 'foot'), got, want, (.002, .0008, .002, .002, .0015)): near(x, y, tol, f'{age}: {name} over the height')


def sound(first):
    """Every tenth of a year from 1 to 18 in steps of four, with the plain age: nothing is said, but that no leg limit holds."""
    for i in range(first, 181, 4):
        reset(); B = f.body(age=i / 10)
        notes = [n for n in fc.check(B, quiet=True, age=i / 10) if 'no limit on the legs' not in n]
        expect(not notes, f'age={i / 10}: {notes}')


for part in range(4):
    case(f'age: a sound child at every tenth of a year from 1 to 18 gets no note, part {part + 1} of 4', slow=True)(lambda part=part: sound(10 + part))


def planted(age, crotch=0.0, arm=1.0, **kw):
    """figure.body(age) with a fault in its table row, checked as that age."""
    keep = {k: dict(v) for k, v in f.AGES.items()}
    try:
        for v in f.AGES.values(): v['crotch'] += crotch; v['arm'] *= arm
        reset(); B = f.body(age=age, **kw)
    finally:
        for k, v in f.AGES.items(): v.update(keep[k])
    return B, fc.check(B, quiet=True, age=age)


@case('fault: a child with short legs, short or long arms, broad shoulders or hips, or thin legs is named against its age', slow=True)
def _():
    for age in (1, 3, 5):
        A = f.age_of(age)
        for fault, word in ((dict(crotch=-.08), 'the length of the legs'), (dict(arm=.75), 'the arm from shoulder joint'), (dict(arm=1.3), 'the arm from shoulder joint'),
                            (dict(shoulders=1.5 * A['shoulders']), 'width between the shoulder joints'), (dict(hips=1.5 * A['pelvis']), 'breadth of the hips'),
                            (dict(limbs=.7 * A['limbs']), 'thickness of the thigh')):
            B, notes = planted(age, **fault)
            expect(flagged(notes, word, f'age={age}'), f'{fault} at {age} years went unnoticed: {notes}')


@case('age: a child drawn with another head is a style of its own: one note, not ten', slow=True)
def _():
    for heads in (3, 7.5):
        reset(); B = f.body(age=5, heads=heads); notes = fc.check(B, quiet=True, age=5)
        expect(len(notes) == 1 and 'style of its own' in notes[0], f'age=5, heads={heads}: {notes}')
        expect(not flagged(fc.anatomy(B, adult=False, quiet=True)['notes'], 'style of its own'), 'adult=False asks for no comparison')


@case('fault: each floor that is lower for a child still finds what lies just under it', slow=True)
def _():
    for age, fault, word in ((5, dict(limbs=.89), 'thin for a person'), (8, dict(shoulders=.90), 'shoulders apart of'), (8, dict(crotch=-.008), 'hip height of')):
        B, notes = planted(age, **fault); expect(flagged(notes, word), f'{fault} at {age} years went unnoticed: {notes}')
    keep = f.AGES['toddler']['waist']
    try: f.AGES['toddler']['waist'] = 1.09 * keep; reset(); B = f.body(age=2)
    finally: f.AGES['toddler']['waist'] = keep
    notes = fc.check(B, quiet=True, age=2); expect(flagged(notes, 'no deeper than its waist'), f'a belly deeper than a toddler\'s went unnoticed: {notes}')


@case('age: heads= beside an age leaves the arms their length, and a chibi\'s arms are shorter', slow=True)
def _():
    def arm(**kw):
        reset(); B = f.body(**kw); J = B.joints
        return sum((J[c + '.L'] - J[a + '.L']).length for a, c in (('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand'))) / crown(B)
    for age, heads in ((5, 7), (5, 7.5), (8, 7.5), (12, 8)): near(arm(age=age, heads=heads), arm(age=age), .003, f'age={age}, heads={heads}: the arm over the height')
    expect(arm(age=5, heads=3) < .95 * arm(age=5), 'a chibi of five has the short arms of a chibi')


@case('age: head_at sits on the top of a stooped neck', slow=True)
def _():
    def gap(stoop):
        reset(); B = f.body(age='elder', stoop=stoop); H = crown(B); at = B.head_at
        ys = [v.co.y for v in B.mesh.data.vertices if abs(v.co.z - at.z) < .012 * H and abs(v.co.x) < .06 * H]
        return (at.y - (min(ys) + max(ys)) / 2) / H
    straight = gap(30)
    for stoop in (35, 45):
        g = gap(stoop); near(g, straight, .012, f'stoop={stoop}: head_at against the straight figure, over the height')
        expect(abs(g) < .012, f'stoop={stoop}: head_at is {g:.4f} of the height off the middle of the neck')


@case('age: what is asked of figure_check at the edges of the table gets an answer', slow=True)
def _():
    B = f.body(age=2, stoop=45); r = fc.by_age(B, 2, quiet=True); near(r['crotch'], .42, .01, 'a stooped toddler: the crotch over the height upright'); near(r['heads'], 5.05, .1, 'and the heads')
    for age in (-1, float('nan'), 0, .5): expect(flagged(fc.check(B, quiet=True, age=age), 'under 1 year'), f'age={age}')
    for age in ('toddler', 'Toddler'): expect(fc.anatomy(B, quiet=True, age=age)['measures'] and f.age_of(age)['years'] == 2, f'anatomy(age={age!r})')
    expect(f.age_of(90)['years'] == 90, 'past 75 the years are kept')
    bare = f.Body(); bare.mesh, bare.bones = B.mesh, B.bones
    expect(flagged(fc.by_age(bare, 2, quiet=True)['notes'], 'not checked against its age', 'joint called hips'), 'by_age must say that it could not measure')
    bpy.ops.mesh.primitive_cylinder_add(radius=.15, depth=.8, location=(0, 0, .4)); bare.mesh = bpy.context.object; bare.joints = B.joints
    expect(flagged(fc.by_age(bare, 2, quiet=True)['notes'], 'no crotch was found'), 'by_age must say that there is no crotch')
    reset(); B = f.body(age='teenager', shoulders=1.0); expect(not fc.check(B, quiet=True, age='teenager'), f'a broad teenager: {fc.check(B, quiet=True, age="teenager")}')
    height = eval(f.body.__doc__.split('pass height=')[1].split('. Without')[0], {'f': f}); expect(1.3 < height < 1.4, f'the recipe of the docstring: {height}')


@case('age: the lines the skill gives cut a shirt and shorts for a child', slow=True)
def _():
    text = open(os.path.join(os.path.dirname(f.__file__), '..', 'references', 'dressing-children.md')).read()
    code = text[text.index('J = b.joints; H = max('):]; code = code[:code.index('```')]
    b = f.body(age=5); g = {'f': f, 'b': b, 'Vector': Vector}; exec(code, g); J = b.joints
    zs = [v.co.z for v in g['shirt'].data.vertices]; expect(max(zs) - min(zs) > .8 * (J['neck'].z - J['hips'].z), f'the shirt is a band: {min(zs):.2f} to {max(zs):.2f}')
    over = [v.co.z for v in g['shirt'].data.vertices if .5 * J['shoulder.L'].x < abs(v.co.x) < .8 * J['shoulder.L'].x]
    expect(max(over) > J['neck'].z, f'the shirt leaves the shoulders bare: over them it ends at {max(over):.3f}, under the base of the neck at {J["neck"].z:.3f}')
    expect(max(abs(v.co.x) for v in g['shirt'].data.vertices) < J['elbow.L'].x and len(g['shorts'].data.vertices) > 100, 'short sleeves end above the elbow, and there are shorts')


@case('fault: a 2-year-old with adult legs or an adult head count is reported by figure_check')
def _():
    small = f.body(age='toddler'); expect(not fc.by_age(small, 2, quiet=True)['notes'], 'the toddler preset')
    legs = f.body(heads=7.5, height=.82)                       # the kit's adult, as small as a toddler
    r = fc.by_age(legs, 2, quiet=True); expect(flagged(r['notes'], 'crotch', 'adult'), f'adult legs at 2 went unnoticed: {r}'); between(r['crotch'], .476, .485, 'the crotch it measured')
    expect(all(n.severity == 'note' for n in r['notes']), f'both limits are a mild note: {[n.severity for n in r["notes"]]}')
    expect(flagged(fc.check(legs, quiet=True, age='toddler'), 'crotch'), 'check(age=) does not pass it on')
    for years in (1, 1.5, 2): expect(flagged(fc.by_age(legs, years, quiet=True)['notes'], 'heads tall'), f'7.5 heads at {years} went unnoticed')
    for years in (1, 1.5): expect(not flagged(fc.by_age(legs, years, quiet=True)['notes'], 'crotch'), f'no leg limit holds at {years}')
    for years in (1.75, 2.5):
        got = fc.by_age(legs, years, quiet=True)['notes']; expect(flagged(got, 'no limit on the legs') and not flagged(got, 'crotch'), f'at {years} years the check must say that the legs were not looked at: {got}')
    big = f.body(heads=6.2, height=.82); expect(not flagged(fc.by_age(big, 2, quiet=True)['notes'], 'heads tall'), '6.2 heads is under the limit')
    expect(flagged(fc.by_age(f.body(heads=6.8, height=.82), 2, quiet=True)['notes'], 'heads tall'), '6.8 heads is over it')


@case('figure_check says nothing by age on the presets, on adults, or at an age that has no limit', slow=True)
def _():
    for age in (*TABLE, 3, 4, 7, 10, 17, 60):
        reset(); B = f.body(age=age)
        notes = fc.check(B, quiet=True, age=age); expect(not notes, f'age={age}: {notes}')
        expect(not fc.check(B, quiet=True), f'age={age}, no age given to the check: {fc.check(B, quiet=True)}')
    reset(); B = f.body(heads=7.5, height=1.75)
    for age in (3, 5, 8, 15, 30, 'elder'): expect(not fc.by_age(B, age, quiet=True)['notes'], f'an adult build checked as {age}: no limit holds there')
    expect(not [n for n in fc.check(B, quiet=True) if n.check.endswith('by_age')], 'no age named, nothing by age')


@case('age: a head that is not known is not guessed, and clothes are not measured')
def _():
    B = f.body(heads=7.5, height=.82); hd = B.head_size
    bare = f.Body(); bare.mesh, bare.joints, bare.bones = B.mesh, B.joints, B.bones
    r = fc.by_age(bare, 1, quiet=True); expect(r['heads'] is None and not r['notes'], f'no head size: {r}')
    expect(flagged(fc.check(bare, quiet=True, age=1, head=hd), 'heads tall') and not flagged(fc.check(bare, quiet=True, age=1), 'heads tall'), 'check(head=) is not passed on')
    expect(flagged(fc.by_age(bare, 1, head=hd, quiet=True)['notes'], 'heads tall'), 'head= given by hand')
    J = B.joints; skirt = f.garment(B.mesh, lambda p: .2 * .82 < p.z < J['waist'].z and abs(p.x) < 2.2 * J['hip.L'].x, .03, name='skirt')
    expect(flagged(fc.check(B, clothes=[skirt], quiet=True, age=2), 'crotch'), 'a long skirt hid the legs from the check')


@case('age: the age given to the check decides whose floors hold, over what the body says')
def _():
    B = f.body(age='older child'); expect(not fc.check(B, quiet=True, age=8) and not fc.check(B, quiet=True), f'{fc.check(B, quiet=True, age=8)}')
    expect(flagged(fc.check(B, quiet=True, age=30), 'shoulder joints'), 'a child checked as 30 is held to the floors of a grown person')
    del B.age
    expect(flagged(fc.check(B, quiet=True), 'measured adult'), 'without an age on the body or in the call, the adult floors hold')
    expect(not fc.check(B, quiet=True, age=8), f'{fc.check(B, quiet=True, age=8)}')
    reset(); B = f.body(age='older child', limbs=.6); notes = fc.check(B, quiet=True, age=.5)
    expect(flagged(notes, 'under 1 year') and flagged(notes, 'thigh thickness'), f'under 1 year the check must still report the rest: {notes}')


@case('fault: a thin, wide or thick-hipped build is still reported when the figure is a child', slow=True)
def _():
    for age, kw, word in ((25, dict(limbs=.6), 'thigh thickness'), (12, dict(limbs=.6), 'thigh thickness'), (10, dict(limbs=.6), 'thigh thickness'), (5, dict(limbs=.6), 'thigh thickness'),
                          (8, dict(shoulders=.8), 'shoulders apart'), (12, dict(shoulders=1.6), 'shoulders apart'), (17, dict(hips=1.5), 'hips apart')):
        reset(); B = f.body(age=age, **kw); notes = fc.check(B, quiet=True, age=age)
        expect(flagged(notes, word), f'{kw} at {age} years went unnoticed: {notes}')
    # A floor is lower only over its own ages: the same child's skin, said to be older, is held to the grown floors again.
    reset(); B = f.body(age=8)
    for years, word, held in ((8, 'shoulder joints', False), (18, 'shoulder joints', True), (8, 'thigh thickness', False), (18, 'thigh thickness', True)):
        expect(flagged(fc.check(B, quiet=True, age=years), word) == held, f'an 8 year old checked as {years}: {word}: {fc.check(B, quiet=True, age=years)}')
    reset(); B = f.body(age='toddler'); expect(flagged(fc.check(B, quiet=True, age=6), 'no deeper than its waist') and not flagged(fc.check(B, quiet=True, age=2), 'no deeper'), 'a round belly passes at 2, not at 6')


@case('age: the share of the arm never falls from one year to the adult, on the ages between the presets too', slow=True)
def _():
    share = {}
    for age in (1, 2, 3.5, 5, 6.5, 8, 10, 12, 13.5, 15, 25):
        reset(); B = f.body(age=age); J = B.joints
        share[age] = sum((J[c + '.L'] - J[a + '.L']).length for a, c in (('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand'))) / crown(B)
    got = list(share.values()); expect(all(c > a - .0005 for a, c in zip(got, got[1:])), f'shoulder joint to fingertip over the height, by years: { {k: round(v, 4) for k, v in share.items()} }')
    between(share[1] / share[25], .93, .97, 'the arm of 1 year against the adult\'s')


# The builder's own figures for what no table gives (drawn values, and what follows from them), measured on the mesh: as a share of the
# height the arm from shoulder joint to fingertip, the shoulder joints apart, the hip joints apart, the waist's breadth and its depth.
DRAWN = {'infant': (.418, .2025, .125, .189, .168), 'toddler': (.420, .1905, .1144, .181, .154), 'young child': (.4355, .180, .0985, .167, .130),
         'older child': (.4375, .1885, .097, .164, .121), 'preteen': (.440, .1936, .101, .160, .117), 'teenager': (.440, .1936, .102, .153, .112),
         'adult': (.440, .206, .111, .156, .119), 'middle age': (.4445, .206, .111, .170, .126), 'elder': (.4495, .198, .108, .167, .126)}


@case('each age preset keeps what was drawn for it: arms, shoulders, hips and waist; the young have a belly, the old long arms', slow=True)
def _():
    arm = {}
    for age, want in DRAWN.items():
        reset(); B = f.body(age=age); J = B.joints; H = crown(B); m_ = fc.anatomy(B, quiet=True)['measures']
        arm[age] = sum((J[c + '.L'] - J[a + '.L']).length for a, c in (('shoulder', 'elbow'), ('elbow', 'wrist'), ('wrist', 'hand')))
        got = (arm[age] / H, 2 * J['shoulder.L'].x / H, 2 * J['hip.L'].x / H, m_['waist breadth'], m_['waist depth'])
        for name, x, y, tol in zip(('arm', 'shoulder joints apart', 'hip joints apart', 'waist breadth', 'waist depth'), got, want, (.003, .002, .002, .003, .003)): near(x, y, tol, f'{age}: {name} over the height')
        ahead = lambda z: -min(v.co.y for v in B.mesh.data.vertices if abs(v.co.x) < .02 * H and abs(v.co.z - z) < .015 * H)
        belly = (max(ahead(J['waist'].z + d * H) for d in (-.04, -.02, 0, .02)) - ahead(J['chest'].z)) / H
        if age in ('infant', 'toddler'): expect(belly > .012, f'{age}: the belly stands ahead of the chest: {belly:.4f} of the height')
        if age in ('teenager', 'adult'): expect(belly < .002, f'{age}: the chest is the foremost: {belly:.4f}')
    chest = {}
    for age in ('teenager', 'adult'): reset(); chest[age] = fc.anatomy(f.body(age=age), quiet=True)['measures']['chest depth']
    between(chest['teenager'] / chest['adult'], .90, .96, 'the chest of a teenager is shallower than an adult\'s, over the height')
    expect(all(arm[a] / (1.6 * f.AGES[a]['grown']) < arm['adult'] / 1.6 for a in ('infant', 'toddler', 'young child', 'older child', 'preteen', 'teenager')), f'a child\'s arm is no longer for its height than an adult\'s: {arm}')
    near(arm['elder'], arm['adult'], .012 * arm['adult'], 'old age takes height off the trunk, not off the arm')


@case('age: the rig bends the small and the old ages as it bends an adult, and clothes and the light skin follow', slow=True)
def _():
    for kw in (dict(age='infant'), dict(age='toddler'), dict(age='young child'), dict(age='older child'), dict(age='elder')):
        reset(); B = f.body(**kw); rig = m.rig('rig', B.bones); m.bind_auto(B.mesh, rig)
        r = rc.stress(rig, B.mesh, bones=[n for n in rig.data.bones.keys() if n.split('.')[0] in ('upper arm', 'thigh', 'forearm', 'shin', 'clavicle', 'hand', 'foot', 'toe', 'spine', 'chest', 'neck', 'head')], quiet=True)
        expect(not r['notes'], f'{kw}: {r["notes"]}'); metric(f'{kw["age"]}: smallest face kept at any joint', r['pinch'], better='higher'); metric(f'{kw["age"]}: worst edge growth at any joint', r['stretch'], better='lower')
        J = B.joints; light = f.retopo(B); shirt = f.garment(light.mesh, lambda p: J['hips'].z < p.z < J['neck'].z - .01 and abs(p.x) < J['shoulder.L'].x, .006, name='shirt')
        dense = f.garment(B.mesh, lambda p: J['hips'].z < p.z < J['neck'].z - .01 and abs(p.x) < J['shoulder.L'].x, .006, name='shirt on the body'); expect(not fc.through(dense, B.mesh, quiet=True)['notes'], f'{kw}: a shirt grown from the body')
        notes = fc.check(light, clothes=[shirt], quiet=True, age=kw['age']); expect(not notes, f'{kw}, light skin and shirt: {notes}')
        expect((light.head_at - B.head_at).length < 1e-9 and light.age == B.age and getattr(light, 'stooped', 0) == getattr(B, 'stooped', 0), 'the light skin keeps head_at, the age and what the stoop took')


@case('age: a rigged toddler survives export to glTF', needs='gltf-validator', slow=True)
def _():
    B = f.body(age='toddler'); rig = m.rig('rig', B.bones); m.bind_auto(B.mesh, rig); m.pose(rig, 'upper arm.L', {1: (0, 0, 0), 12: (0, -60, 0), 25: (0, 0, 0)})
    m.export_gltf(out('toddler.glb'), rig); problems = gltf_problems(out('toddler.glb')); expect(not problems, f'{problems}')


main()
