"""blender-character-modeling, garment.py: clothes grown from a rigged body keep their edges, move with the rig and do not let the skin
through, and clip_test catches the ones that do. Child bodies are only ever dressed here.
"""
SECONDS = 410
from harness import case, expect, near, between, metric, out, reset, main, use
use('blender-character-modeling', 'blender-character-animation', 'blender-cel-shading')
import copy, math
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import figure as f, garment as g, motion as m, gait

BUILDS = {'adult': (1.7, 7.5), 'chibi': (1.0, 2.5), 'child': (None, None)}      # the child is figure.body(age='child')


_built = {}


def built(height, heads, age=None, name='b'):
    """A body's light skin, bound, in an empty file. Each figure is made once for the whole file and fetched from then on."""
    key = (height, heads, age, name)
    if key not in _built:
        reset(); fine = f.body(height, heads, name=name, age=age); light = f.retopo(fine); bpy.data.objects.remove(fine.mesh)
        rig = m.rig('rig', light.bones); m.bind_auto(light.mesh, rig); path = out(f'figure-{len(_built)}.blend')
        bpy.data.libraries.write(path, {light.mesh, rig}); kept = copy.copy(light); kept.source = kept.mesh = None
        _built[key] = (kept, path, light.mesh.name, rig.name)
    kept, path, mesh, rig = _built[key]; reset()
    with bpy.data.libraries.load(path) as (_, into): into.objects = [mesh, rig]
    for o in into.objects: bpy.context.scene.collection.objects.link(o)
    light = copy.copy(kept); light.mesh = into.objects[0]; bpy.context.view_layer.update()
    return light, into.objects[1]


def figure(which):
    """The light skin of a body, bound: what is seen, and what the clothes are grown from."""
    return built(*BUILDS[which], age='child' if which == 'child' else None, name=which)


def dressed(which, **k):
    light, rig = figure(which)
    return light, rig, g.tshirt(light, **k), g.trousers(light, **k)


def shown(result): return {n: round(p['area'] * 1e4, 1) for n, p in result['poses'].items() if p['area']}       # cm²


def pull_in(cloth, by):
    normals = [v.normal.copy() for v in cloth.data.vertices]
    for v, n in zip(cloth.data.vertices, normals): v.co -= n * by
    cloth.data.update()


def evaluated(obj):
    bpy.context.view_layer.update(); return g._evaluated(obj, bpy.context.evaluated_depsgraph_get())[0]


def proof(which):
    body, rig, shirt, legs = dressed(which); walk = gait.walk(rig)
    poses = {**g.poses_of(body), **{f'walk {k}': k for k in range(walk['start'], walk['end'])}}
    first = g.clip_test(body, [legs, shirt], poses, quiet=True)
    last = g.let_out(body, [legs, shirt], poses, quiet=True)
    expect(len(last['poses']) == 1 + len(g.POSES) + walk['frames'], f'{which}: {len(last["poses"])} poses were looked at')
    bare = g._Cloth([shirt], bpy.context.evaluated_depsgraph_get()); top = max((body.mesh.matrix_world @ v.co).z for v in body.mesh.data.vertices)
    crown = [body.mesh.matrix_world @ v.co for v in body.mesh.data.vertices if (body.mesh.matrix_world @ v.co).z > top - .035 * g._height(body)]
    expect(crown and not any(bare.over(p, Vector((p.x, p.y - body.joints['neck'].y, 0)).normalized(), .06 * g._height(body)) for p in crown), f'{which}: the collar is closed round the top of the neck')
    left = {n: round(p['area'] * 1e4, 2) for n, p in last['poses'].items() if p['area'] > 1e-5}        # under a tenth of a cm² is one sample of a sliver
    expect(last['clean'] and not left, f'{which}: skin shows through a T-shirt and trousers: {left} cm²')
    found = [str(n)[:90] for n in last['notes'] if n.severity != 'note']
    expect(not found, f'{which}: sound clothes get findings: {found[:3]}')
    turned = g.clip_test(body, [shirt, legs], poses, quiet=True)
    expect(turned['clean'] and [n.severity for n in turned['notes']] == [n.severity for n in last['notes']] and not [o for o in bpy.data.objects if o.name.startswith(('t-shirt.', 'trousers.'))], f'{which}: named the other way round: {[str(n)[:70] for n in turned["notes"]][:3]}')
    if which != 'chibi': expect(first['clean'], f'{which}: as grown, before anything is let out, skin shows: {shown(first)} cm²')
    metric(f'{which}: skin shown as grown, worst pose (cm²)', max((p['area'] for p in first['poses'].values()), default=0) * 1e4, better='lower', unit='cm²')


# ---------------------------------------------------------------- the eye: an independent truth, made of rays only (no helper of garment.py but the posing)
def cone(n, count=60, half=60.0):
    out = []; a = n.orthogonal().normalized(); b = n.cross(a)
    for k in range(count):
        z = 1 - (1 - math.cos(math.radians(half))) * (k + .5) / count; r = math.sqrt(1 - z * z); t = k * 2.39996323
        out.append(n * z + a * (r * math.cos(t)) + b * (r * math.sin(t)))
    return out


def mesh_now(o):
    """(points in the world, triangles) of an object as it stands."""
    bpy.context.view_layer.update(); ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); me.calc_loop_triangles(); M = o.matrix_world
    P = [M @ v.co for v in me.vertices]; T = [tuple(t.vertices) for t in me.loop_triangles]; ev.to_mesh_clear(); return P, T


def openings(P, T, cloth, what, body, sleeve):
    """A lid over each opening the garment is meant to have, as triangles, so that looking in at a cuff or a collar is explained and looking in
    at a hole is not. The openings are told by where they are: the loop of open edge nearest each place the joints give."""
    J = body.joints; used = {}
    for t in T:
        for a, b in zip(t, t[1:] + t[:1]): used[(a, b)] = True
    ahead = {a: b for a, b in used if (b, a) not in used}; loops = []
    while ahead:
        a, b = ahead.popitem(); loop = [a, b]
        while loop[-1] in ahead: loop.append(ahead.pop(loop[-1]))
        loops.append(loop)
    mids = [sum((P[i] for i in x), Vector()) / len(x) for x in loops]
    up = [J['shoulder.' + s].lerp(J['elbow.' + s], sleeve) for s in 'LR']
    want = [J['neck'], Vector((0, 0, J['hips'].z - .03 * body_height(body))), *up] if what == 'shirt' else [Vector((0, 0, J['hips'].z)), J['ankle.L'], J['ankle.R']]
    V, F = [], []
    for c in want:
        k = min(range(len(loops)), key=lambda i: (mids[i] - c).length); n = len(V); V += [P[i] for i in loops[k]] + [mids[k]]
        F += [(n + i, n + (i + 1) % len(loops[k]), n + len(loops[k])) for i in range(len(loops[k]))]
    return V, F


def body_height(body): return max(max(h.z, t.z) for h, t, _ in body.bones.values())


def place(body, what, sleeve=.5, hide=()):
    """Skin that the garment is meant to cover, said by the joints of the body at rest, well inside every opening: [(triangle, weights, area)]."""
    J = body.joints; H = max(max(h.z, t.z) for h, t, _ in body.bones.values())
    with g._Posed(body.mesh.parent) as posed:
        posed.set({}); P, T = mesh_now(body.mesh)
    R = body.mesh.parent.matrix_world.inverted() if body.mesh.parent else Matrix(); P = [R @ p for p in P]

    def seg(p, a, c):
        t = max(0.0, min(1.0, (p - a).dot(c - a) / (c - a).length_squared)); return (p - a.lerp(c, t)).length, t
    S, E, W, Hand = (J[k + '.L'] for k in ('shoulder', 'elbow', 'wrist', 'hand'))
    mid = [p for p in P if abs((p - S).dot((E - S).normalized()) - (E - S).length / 2) < .02 * H and p.x > S.x]
    radius = sorted(seg(p, S, E)[0] for p in mid if seg(p, S, E)[0] < .12 * H); radius = radius[int(.8 * len(radius))] if radius else .04 * H

    def arm(p):
        q = Vector((abs(p.x), p.y, p.z)); d, t = seg(q, S, E)
        if d < 1.15 * radius and q.x > .95 * S.x and t > .05: return 'upper', t
        if min(seg(q, E, W)[0], seg(q, W, Hand)[0]) < 1.15 * radius: return 'lower', 1.0
        return None, 0.0

    def inside(p):
        part, t = arm(p)
        if what == 'shirt':
            if part == 'upper': return t < sleeve - .2
            if part: return False
            neck = Vector((p.x, p.y - J['neck'].y)).length
            return J['hips'].z + .03 * H < p.z < J['shoulder.L'].z - .04 * H and abs(p.x) < .8 * S.x and neck > .06 * H
        return not part and J['ankle.L'].z + .08 * H < p.z < J['hips'].z - .03 * H and abs(p.x) < 2.6 * J['hip.L'].x + .02 * H
    out = []; step = .02 * H / 1.7
    for k, (a, b, c) in enumerate(T):
        pa, pb, pc = P[a], P[b], P[c]; n = max(1, math.ceil(max((pa - pb).length, (pb - pc).length, (pc - pa).length) / step)); area = (pb - pa).cross(pc - pa).length / 2 / n ** 2
        for i in range(n):
            for j in range(n - i):
                for u, v in [((i + 1 / 3) / n, (j + 1 / 3) / n)] + ([((i + 2 / 3) / n, (j + 2 / 3) / n)] if j < n - i - 1 else []):
                    w = (1 - u - v, u, v)
                    if inside(pa * w[0] + pb * w[1] + pc * w[2]): out.append((k, w, area))
    return out


def seen(body, garments, where, pose=None, sleeve=.5):
    """Square metres of the skin of `where` that an eye can see in this pose: from it, some ray of sixty within 60° of straight out gets away."""
    rig = body.mesh.parent
    with g._Posed(rig) as posed:
        posed.set(pose or {})
        P, T = mesh_now(body.mesh); V, F = list(P), list(T)
        for o in garments:
            q, f = mesh_now(o); n = len(V); V += q; F += [tuple(i + n for i in t) for t in f]
            what = 'shirt' if o.data.attributes.get('garment_edge') and 'trousers' not in o.name else 'trousers'
            q, f = openings(q, f, o, what, body, sleeve); n = len(V); V += q; F += [tuple(i + n for i in t) for t in f]
    everything = BVHTree.FromPolygons(V, F); total = 0.0; H = max(max(h.z, t.z) for h, t, _ in body.bones.values()); lift = 1e-4 * H
    for k, w, area in where:
        a, b, c = (P[i] for i in T[k]); p = a * w[0] + b * w[1] + c * w[2]; n = (b - a).cross(c - a).normalized()
        if any(everything.ray_cast(p + n * lift, d)[0] is None for d in cone(n)): total += area
    return total


@case('adult: a T-shirt and trousers let no skin through in any pose or any frame of a walk')
def _(): proof('adult')


@case('chibi: a T-shirt and trousers let no skin through in any pose or any frame of a walk')
def _(): proof('chibi')


@case('child: a T-shirt and trousers let no skin through in any pose or any frame of a walk')
def _(): proof('child')


@case('chibi: no points beside the neck, and the deep sit is as deep as its thighs allow')
def _():
    body, rig, shirt, legs = dressed('chibi')
    def top(low, high): return max(v.co.z for v in shirt.data.vertices if low < abs(v.co.x) < high)
    climb = top(.06, .13) - top(.13, .19)                   # the collar against the shoulder beside it (a figure 1 m high)
    expect(climb < .006, f'the collar ends {climb * 1000:.0f} mm above the shoulders beside it: two points')
    metric('chibi: how far the collar climbs above the shoulders (mm)', climb * 1000, better='lower', unit='mm')
    coat = g.tshirt(body, offset=.04, name='coat'); H = g._height(body)
    high = max(v.co.z for v in coat.data.vertices if Vector((v.co.x, v.co.y - body.joints['neck'].y)).length < .16)
    expect(high < max(v.co.z for v in body.mesh.data.vertices) - .015 * H, f'the collar of a thick shirt climbs the neck to {high:.3f} m')
    hip = g.poses_of(body)['deep sit']['thigh.L'][0]
    expect(-70 < hip < -55, f'a chibi sits with {-hip:.0f}° at the hip')
    body, rig = figure('adult'); expect(g.poses_of(body)['deep sit']['thigh.L'][0] == -95, 'a grown person no longer sits as deep')


@case('chibi: the sleeve goes with the arm as one ring, closes no edge on itself and does not stand off on top')
def _():
    body, rig, shirt, legs = dressed('chibi'); J = body.joints; tree = g._Skin(body).tree
    import bmesh
    bm = bmesh.new(); bm.from_mesh(shirt.data); bad = sum(1 for e in bm.edges if len(e.link_faces) > 2); bm.free()
    expect(bad == 0, f'{bad} edges of the shirt have three faces: the cuff is pinched under the arm')
    marks = [d.value for d in shirt.data.attributes['garment_edge'].data]; arm = shirt.vertex_groups['upper arm.L'].index
    a = J['shoulder.L']; d = (J['elbow.L'] - a).normalized()
    cuff = [v for v in shirt.data.vertices if marks[v.index] > .99 and v.co.x > .15 and v.co.z > .35]
    S = g._Skin(body); cuff = [v for v in cuff if S.share(v.co, g.ARM) > .5]      # the one point in the armpit stays with the trunk
    follow = min(sum(x.weight for x in v.groups if x.group == arm) for v in cuff)
    expect(follow > .55, f'a point of the cuff takes only {follow:.2f} of the upper arm: with the arms up the sleeve ends in a spike')
    with g._Posed(rig) as posed:
        posed.set(g.POSES['arms up']); P = evaluated(shirt); bone = rig.pose.bones['upper arm.L']; a_, d_ = bone.head.copy(), (bone.tail - bone.head).normalized()
        far = max((P[v.index] - a_ - d_ * (P[v.index] - a_).dot(d_)).length for v in cuff)
    expect(far < .112, f'with the arms up a point of the cuff stands {far * 100:.1f} cm from the arm of a 1 m figure: a spike or a flap')
    metric('chibi: the furthest point of the cuff from the arm, arms up (mm)', far * 1000, better='lower', unit='mm')
    top = [v.co for v in cuff if (v.co - a - d * (v.co - a).dot(d)).normalized().z > .6]
    gap = max((p - tree.find_nearest(p)[0]).length for p in top)
    expect(gap < .016, f'the top of the sleeve stands {gap * 1000:.0f} mm off a 1 m figure')
    metric('chibi: the top of the sleeve opening off the skin (mm)', gap * 1000, better='lower', unit='mm')


@case('fault: clothes made too tight are reported, by area and place, as a must fix')
def _():
    body, rig, shirt, legs = dressed('adult')
    sound = g.clip_test(body, [legs, shirt], quiet=True)
    expect(sound['clean'] and not sound['notes'], f'sound clothes are faulted: {shown(sound)}')
    pull_in(shirt, .03)
    got = g.clip_test(body, [legs, shirt], quiet=True)
    expect(not got['clean'], 'a shirt pulled 30 mm into the body passes')
    note = got['notes'][0]
    expect(note.severity == 'must fix' and note.check == 'garment.clip_test' and 'cm²' in note, f'the finding: {note.severity} {note.check} {note}')
    places = got['poses']['rest']['places']
    expect(got['poses']['rest']['area'] > .1 and any(n in places for n in ('chest', 'spine')), f'where: {places}')
    metric('shirt pulled 30 mm in: skin shown at rest (cm²)', got['poses']['rest']['area'] * 1e4, unit='cm²')
    snug = g.tshirt(body, offset=.002, name='snug')
    expect(not g.clip_test(body, [snug, legs], quiet=True)['clean'], 'a shirt grown 2 mm off the skin passes')


@case('fault: a collar, a cuff that ends and a belt that sinks in on purpose are not reported')
def _():
    body, rig, shirt, legs = dressed('adult')
    waist = body.joints['hips'].z + .04
    belt = g.from_body(body, lambda p, s: -1 if s.share(p, g.ARM) > .5 else min(p.z - waist + .025, waist + .025 - p.z), .036, hem=None, name='belt')
    s = belt.modifiers.new('Solidify', 'SOLIDIFY'); s.thickness = .046; s.offset = -1        # outside the shirt and the trousers, its inner side 10 mm inside the body
    inside = evaluated(belt); tree = g._Skin(body).tree
    sunk = sum(1 for p in inside if (p - tree.find_nearest(p)[0]).dot(tree.find_nearest(p)[1]) < -.005)
    expect(sunk > len(inside) * .2, f'the belt of this case does not sink into the skin: {sunk} of {len(inside)} points')
    for wear in ([belt], [legs, shirt, belt], [shirt], [legs]):
        got = g.clip_test(body, wear, quiet=True)
        # a belt sunk this far really does let the fold under the buttock through in a deep sit (2 mm): that, and nothing else, may be said of it
        sit = got['poses']['deep sit']; fold = belt in wear and sit['area'] < 5e-4 and all(n.split('.')[0] in ('thigh', 'hips') for n in sit['places'])
        bad = {n: round(x['area'] * 1e4, 1) for n, x in got['poses'].items() if x['area'] > .6e-4 and not (n == 'deep sit' and fold)}
        expect(not bad, f'{[o.name for o in wear]}: skin past an edge or under a sunk belt counts as shown: {bad}')


@case('cuffs and a waist sunk into the skin are not a fault of the pose, and are not passed over in silence')
def _():
    body, rig, shirt, legs = dressed('adult'); tree = g._Skin(body).tree
    rims = [legs.data.vertices[i].co.copy() for l in loops(legs) for i in l]
    for v in legs.data.vertices:
        if min((v.co - p).length for p in rims) < .012:
            q, n, _, _ = tree.find_nearest(v.co); v.co = q - n * .006
    legs.data.update()
    got = g.clip_test(body, [legs], {'rest': {}}, quiet=True); a = got['poses']['rest']['edge'] * 1e4
    expect(a > 12 and any(n.severity == 'should fix' and 'edge' in str(n) for n in got['notes']), f'hems 6 mm under the skin: {a:.0f} cm² let off, {[str(n)[:50] for n in got["notes"]]}')


@case('fault: a snug cuff whose very edge bites into the skin is not reported')
def _():
    body, rig, shirt, legs = dressed('adult'); tree = g._Skin(body).tree
    marks = [d.value for d in legs.data.attributes['garment_edge'].data]
    for i, v in enumerate(legs.data.vertices):
        if marks[i] > .99: q, n, _, _ = tree.find_nearest(v.co); v.co = q - n * .0008
    got = g.clip_test(body, [legs], quiet=True)
    expect(got['clean'], f'skin within a width of the edge counts as shown: {shown(got)}')


@case('skin pressed against other skin, or inside it, is not held to the cloth')
def _():
    from mathutils.bvhtree import BVHTree
    def box(low, high):                                     # a closed slab, since being inside is counted by the surfaces a ray crosses
        v = [Vector((x, y, z)) for z in (low, high) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    (a, F), (c, G) = box(-.5, 0), box(.01, .5)
    tree = BVHTree.FromPolygons(a + c, F + [tuple(i + 8 for i in x) for x in G]); p, up = Vector((0, 0, 0)), Vector((0, 0, 1))
    expect(g._buried(tree, p, up, .02), 'a fold 1 cm wide is not room for two layers of 1 cm')
    expect(not g._buried(tree, p, up, .005) and not g._buried(tree, p, up), 'with room to spare it is still skin that shows')
    reset(); bpy.ops.mesh.primitive_cube_add(size=1); me = bpy.context.object.data
    inside = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(q.vertices) for q in me.polygons])
    expect(g._buried(inside, Vector((0, 0, .2)), up), 'skin inside other flesh')
    expect(not g._buried(inside, Vector((0, 0, .5)), up), 'the outside of it')


@case('skin that an inner layer lets through is covered by the layer over it')
def _():
    body, rig, shirt, legs = dressed('adult')
    under = g.tshirt(body, offset=.002, name='vest')
    poses = {'up': g.POSES['arms up'], 'twist': g.POSES['twist']}
    expect(not g.clip_test(body, [under], poses, quiet=True)['clean'], 'the vest of this case does not show skin by itself')
    got = g.clip_test(body, [under, shirt], poses, quiet=True)
    expect(not [n for n in got['notes'] if 'skin shows' in n], f'skin under a sound shirt counts as shown: {shown(got)}')


def below(outer, inner):
    """How many points of the inner garment stand out of the outer one where it covers them."""
    tree = g.BVHTree.FromPolygons(evaluated(outer), [tuple(p.vertices) for p in outer.data.polygons]); n = 0
    for v in inner.data.vertices:
        p = inner.matrix_world @ v.co; d = (inner.matrix_world.to_3x3() @ v.normal).normalized()
        hit, normal, _, _ = tree.ray_cast(p - d * .03, d, .06)
        if hit is not None and normal.dot(d) > .3 and (hit - p).dot(d) < 0: n += 1
    return n


@case('a garment worn over another is kept outside it')
def _():
    body, rig, shirt, legs = dressed('child', offset=.01)      # the same distance off the skin for both: they run through each other at the waist
    before = below(shirt, legs); expect(before > 10, f'only {before} points of the trousers stand through the shirt to begin with')
    rest = [v.co.copy() for v in legs.data.vertices]
    hems = lambda: [(shirt.data.vertices[a].co - shirt.data.vertices[b].co).length for a, b in profile(shirt, 4)]; thick = hems()
    expect(g.wear_over(shirt, legs) > 0, 'nothing was moved')
    off = max(abs(a - b) for a, b in zip(hems(), thick)); expect(off < 1e-6, f'the hem did not move as one band: its thickness changed by {off * 1000:.1f} mm')
    after = below(shirt, legs); expect(after <= before // 10, f'{after} points of the trousers still stand through, of {before}')
    expect(all((v.co - p).length < 1e-9 for v, p in zip(legs.data.vertices, rest)), 'the inner garment was moved')


@case('let_out keeps each garment over the ones before it')
def _():
    body, rig, shirt, legs = dressed('child', offset=.01); before = below(shirt, legs)
    g.let_out(body, [legs, shirt], quiet=True)
    after = below(shirt, legs); expect(after <= before // 10, f'{after} points of the trousers stand through the shirt after let_out, {before} before')


@case('the clip test puts the rig, its clip and the frame back as they were')
def _():
    body, rig, shirt, legs = dressed('adult'); walk = gait.walk(rig); bpy.context.scene.frame_set(5)
    rig.pose.bones['head'].rotation_mode = 'XYZ'
    before = {b.name: b.matrix.copy() for b in rig.pose.bones}; action = rig.animation_data.action
    g.clip_test(body, [legs, shirt], {'up': g.POSES['arms up'], 'frame': 9}, quiet=True)
    bpy.context.view_layer.update()
    expect(bpy.context.scene.frame_current == 5 and rig.animation_data.action == action and rig.pose.bones['head'].rotation_mode == 'XYZ', 'the frame, the clip or a rotation mode was left changed')
    far = max((b.matrix.translation - before[b.name].translation).length for b in rig.pose.bones)
    expect(far < 1e-5, f'the pose was left {far:.4f} m off')


@case('the cloth edge runs straight along the cut, and a place of your own can be grown')
def _():
    body, rig = figure('adult'); low, high = 1.0, 1.25
    band = g.from_body(body, lambda p, s: -1 if s.share(p, g.ARM) > .5 else min(p.z - low, high - p.z), .012, hem=None, name='band')
    marks = [d.value for d in band.data.attributes['garment_edge'].data]
    edge = [band.matrix_world @ v.co for v, x in zip(band.data.vertices, marks) if x > .99]
    off = max(min(abs(p.z - low), abs(p.z - high)) for p in edge)
    expect(len(edge) > 20 and off < 1e-5, f'{len(edge)} edge points, the worst {off * 1000:.2f} mm off the two cuts')


def profile(cloth, steps):
    """[(point of the edge, the point across the hem's thickness from it)], read off the walls of the hem, which are the last faces."""
    crease = cloth.data.attributes['crease_edge']; rings = 2 if steps == 2 else 1
    count = sum(1 for d in crease.data if d.value > 0) // rings
    walls = [tuple(p.vertices) for p in cloth.data.polygons][-count * steps:]; down = [{} for _ in range(steps)]
    for j, face in enumerate(walls): down[j % steps][face[1]] = face[2]; down[j % steps][face[0]] = face[3]
    pairs = []
    for a in down[0]:
        b = a
        for step in down[:-1]: b = step[b]                  # the last step is the facing, which goes back under the cloth
        pairs.append((a, b))
    return pairs


@case('hems keep their thickness when the cloth is subdivided, soft and hard')
def _():
    body, rig = figure('adult')
    for hem, steps in (('soft', 4), ('hard', 2)):
        for make in (g.tshirt, g.trousers):
            cloth = make(body, hem=hem, name=f'{hem} {make.__name__}', subdivide=0); pairs = profile(cloth, steps)
            co = [v.co.copy() for v in cloth.data.vertices]
            wide = [(co[a] - co[b]).length for a, b in pairs]
            near(sum(wide) / len(wide), cloth['thickness'], cloth['thickness'] * .05, f'{cloth.name}: the thickness at the edge')
            sub = cloth.modifiers.new('Subdivision', 'SUBSURF'); sub.levels = sub.render_levels = 2
            P = evaluated(cloth); worst = min((P[a] - P[b]).length / w for (a, b), w in zip(pairs, wide))
            expect(worst > .9, f'{cloth.name}: subdivided, the hem keeps {worst:.0%} of its thickness at its thinnest')
            metric(f'{hem} hem, {make.__name__}: thickness kept under subdivision', worst, better='higher')
            cloth.modifiers.remove(sub)


@case('every thickness and width of a hem follows from one number')
def _():
    body, rig = figure('adult')
    for t in (.004, .008):
        cloth = g.trousers(body, thickness=t, name=f't{t}'); co = [v.co for v in cloth.data.vertices]
        pairs = profile(cloth, 4); near(sum((co[a] - co[b]).length for a, b in pairs) / len(pairs), t, t * .05, f'thickness={t}: across the hem')
        walls = [tuple(p.vertices) for p in cloth.data.polygons][-len(pairs) * 4:][3::4]      # the last of the four faces beside each edge
        facing = sum((co[w[1]] - co[w[2]]).length for w in walls) / len(walls)
        near(facing, 3 * t, .2 * t, f'thickness={t}: the facing under the edge')


@case('the cloth takes its weights from the skin under it: four bones at most, and it goes where the skin goes')
def _():
    body, rig, shirt, legs = dressed('adult')
    for cloth in (shirt, legs):
        totals = [(sum(x.weight for x in v.groups), len(v.groups)) for v in cloth.data.vertices]
        expect(max(n for _, n in totals) <= 4 and min(s for s, _ in totals) > .98 and max(s for s, _ in totals) < 1.02, f'{cloth.name}: up to {max(n for _, n in totals)} bones, sums {min(s for s, _ in totals):.3f} to {max(s for s, _ in totals):.3f}')
        expect([x.type for x in cloth.modifiers] == ['ARMATURE'] and cloth.parent == rig, f'{cloth.name}: {[x.type for x in cloth.modifiers]}')
    raw = g.tshirt(body, soften=0, name='raw'); S = g._Skin(body); off = []
    from mathutils.interpolate import poly_3d_calc
    for v in raw.data.vertices:                              # before softening, a cloth point has the weights of the skin straight under it
        hit, _, face, _ = S.tree.ray_cast(v.co, -v.normal, .08)
        if hit is None: continue
        want = {}
        for k, i in zip(poly_3d_calc([S.co[i] for i in S.faces[face]], hit), S.faces[face]):
            for name, w in S.w[i].items(): want[name] = want.get(name, 0) + k * w
        have = {raw.vertex_groups[x.group].name: x.weight for x in v.groups}; total = sum(want.values())
        off.append(sum(abs(have.get(n, 0) - want.get(n, 0) / total) for n in set(have) | set(want)))
    expect(sum(off) / len(off) < .029, f'the weights differ from the skin under the cloth by {sum(off) / len(off):.3f} a point')
    sub = g.trousers(body, subdivide=1, name='smooth')
    expect([x.type for x in sub.modifiers] == ['ARMATURE', 'SUBSURF'], f'the order of the stack: {[x.type for x in sub.modifiers]}')
    skin = g._Skin(body).tree; rest = [skin.find_nearest(p)[3] for p in evaluated(legs)]
    with g._Posed(rig) as posed:
        posed.set(g.POSES['stride']); P = evaluated(legs)
        from mathutils.bvhtree import BVHTree
        now = BVHTree.FromPolygons(evaluated(body.mesh), [tuple(p.vertices) for p in body.mesh.data.polygons])
        moved = sorted(abs(now.find_nearest(p)[3] - d) for p, d in zip(P, rest))
    expect(moved[int(.95 * len(moved))] < .01, f'in a stride 5 % of the trousers drift more than {moved[int(.95 * len(moved))] * 1000:.0f} mm from the distance they had to the skin')


@case('a buckle is pinned to one bone and moves as one piece')
def _():
    body, rig, shirt, legs = dressed('adult'); J = body.joints
    mesh = bpy.data.meshes.new('buckle'); q = [Vector((x, y, z)) for x in (-.03, .03) for y in (-.005, .005) for z in (-.02, .02)]
    mesh.from_pydata([tuple(v + Vector((0, J['hips'].y - .12, J['hips'].z))) for v in q], [], []); buckle = bpy.data.objects.new('buckle', mesh); bpy.context.scene.collection.objects.link(buckle)
    g.pin(buckle, legs)
    mid = sum((v.co for v in buckle.data.vertices), Vector()) / len(buckle.data.vertices)
    at = min(legs.data.vertices, key=lambda v: (v.co - mid).length); most = max(at.groups, key=lambda x: x.weight)
    expect(buckle['rigid'] == legs.vertex_groups[most.group].name, f'the buckle goes with {buckle["rigid"]}, the cloth there mostly with {legs.vertex_groups[most.group].name}')
    expect(len(buckle.vertex_groups) == 1 and buckle['rigid'] == buckle.vertex_groups[0].name and buckle['rigid'] in ('hips', 'spine'), f'groups {[x.name for x in buckle.vertex_groups]}')
    before = evaluated(buckle)
    with g._Posed(rig) as posed:
        posed.set(g.POSES['twist']); after = evaluated(buckle)
    bend = max(abs((after[i] - after[0]).length - (before[i] - before[0]).length) for i in range(len(before)))
    expect(bend < 1e-5, f'the buckle bends by {bend * 1000:.3f} mm')
    g.pin(buckle, rig, 'head'); expect([x.name for x in buckle.vertex_groups] == ['head'] and len([x for x in buckle.modifiers if x.type == 'ARMATURE']) == 1, 'pinned again, the first pin is still there')


def triangles(objs): return sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)


@case('hide_under takes away covered skin only, ends the poke-through it covers, and the .glb and .fbx hold the same')
def _():
    body, rig, shirt, legs = dressed('adult'); H = g._height(body)
    pull_in(shirt, .0105); pull_in(legs, .0105)                  # a fit that shows skin in deep sit and stride
    before = g.clip_test(body, [legs, shirt], quiet=True); worst = max(p['area'] for p in before['poses'].values())
    skin = body.mesh; all_faces = len(skin.data.polygons)
    hands = [v.co.copy() for v in skin.data.vertices if abs(v.co.x) > abs(body.joints['wrist.L'].x)]
    feet = [v.co.copy() for v in skin.data.vertices if v.co.z < .05 * H]
    got = g.hide_under(body, [legs, shirt])
    expect(got['faces'] > all_faces * .25 and len(skin.data.polygons) == all_faces - got['faces'], f'{got}, of {all_faces} faces')
    left = {tuple(round(x, 5) for x in v.co) for v in skin.data.vertices}
    expect(all(tuple(round(x, 5) for x in p) in left for p in hands + feet), 'bare hands or feet were taken away')
    after = g.clip_test(body, [legs, shirt], quiet=True); now = max(p['area'] for p in after['poses'].values())
    expect(now < worst * .5, f'skin shown, worst pose: {worst * 1e4:.0f} cm² before, {now * 1e4:.0f} after')
    metric('hide_under: share of the skin faces taken away', got['faces'] / all_faces, better='higher')
    want = triangles([skin])
    for kind in ('glb', 'fbx'):
        path = out(f'hidden.{kind}'); (m.export_gltf if kind == 'glb' else m.export_fbx)(path, rig, [skin, shirt, legs], check=False)
        had = set(bpy.data.objects); (bpy.ops.import_scene.gltf if kind == 'glb' else bpy.ops.import_scene.fbx)(filepath=path)
        new = set(bpy.data.objects) - had; back = [o for o in new if o.type == 'MESH' and o.name.startswith(skin.name)]
        expect(len(back) == 1 and triangles(back) == want, f'.{kind}: the skin has {triangles(back)} triangles, in Blender {want}')
        for o in new: bpy.data.objects.remove(o)


@case('hide_under can push the covered skin 3 mm under the cloth instead, and refuses a way it does not know')
def _():
    body, rig, shirt, legs = dressed('adult'); skin = body.mesh; H = g._height(body)
    was = [v.co.copy() for v in skin.data.vertices]
    got = g.hide_under(body, [legs, shirt], how='push')
    moved = [(v.co - p).length for v, p in zip(skin.data.vertices, was)]; pushed = [d for d in moved if d > 1e-6]
    expect(len(skin.data.vertices) == len(was) and len(pushed) == got['points'] > 100, f'{got}: {len(pushed)} points moved')
    near(max(pushed), .003 * H / 1.7, 2e-5, 'how far'); near(min(pushed), .003 * H / 1.7, 2e-5, 'how far at least')
    try: g.hide_under(body, [shirt], how='mask'); refused = False
    except ValueError: refused = True
    expect(refused, "how='mask' was taken: a Mask modifier is left out of a .glb")


def page_code():
    import os, re
    page = open(os.path.join(os.path.dirname(__file__), '..', 'skills/blender-character-modeling/references/clothes.md'), encoding='utf-8').read()
    return re.findall(r'```python\n(.*?)```', page, re.S)


@case('the tank top of clothes.md is a tank top: four openings, cloth over the flank, none over the throat')
def _():
    code = next(c for c in page_code() if 'def tank' in c)
    for which, args in (('adult', (1.7, 7.5, None)), ('six heads', (1.7, 6, None)), ('elder', (None, None, 'elder')), ('child', (None, None, 'child')), ('toddler', (None, None, 'toddler'))):
        body, rig = built(*args); made = {'g': g, 'body': body}; exec(code, made); top = made['top']
        J = body.joints; H = g._height(body); S = g._Skin(body); cloth = g._Cloth([top], bpy.context.evaluated_depsgraph_get())
        expect(len(loops(top)) == 4, f'{which}: the tank top has {len(loops(top))} openings')
        expect(max(abs(v.co.x) for v in top.data.vertices) < abs(J['shoulder.L'].x) + .04 * H, f'{which}: the tank top has sleeves')
        half = (J['shoulder.L'].z - .08 * H + J['hips'].z) / 2
        flank = max((p for p in S.co if abs(p.z - half) < .02 * H and S.share(p, g.ARM) < .1), key=lambda p: p.x)
        expect(cloth.over(flank, Vector((1, 0, 0)), .05 * H) is not None, f'{which}: the flank is bare half way down')
        mid, radius, foot = g.neck_opening(S, J, H)
        throat = [p for p in S.co if abs(p.x) < .012 * H and p.y < mid.y and foot + .02 * H < p.z < foot + .06 * H]
        bare = [p for p in throat if cloth.over(p, Vector((0, -1, 0)), .04 * H) is None]
        expect(throat and len(bare) == len(throat), f'{which}: cloth over the throat at {len(throat) - len(bare)} of {len(throat)} places')
    body, rig = figure('adult'); made = {'g': g, 'body': body}
    for block in (c for c in page_code() if 'l.sheet(' not in c): exec(block, made)      # the page runs from top to bottom
    expect(len(body.mesh.data.polygons) < 2000 and made['top'].name.startswith('tank'), 'the page did not run to its last step')
    files = [c for c in page_code() if 'l.sheet(' in c]                                  # and the two examples of loose cloth are files of their own
    for block in files:
        alone = {}; exec(block, alone)
    expect(len(files) == 2 and alone['cloak'].name == 'cloak', f'{len(files)} examples of loose cloth on the page')


@case('one reading of poses, a linked copy keeps its skin, Rest Position and IK do not hide a pose')
def _():
    body, rig, shirt, legs = dressed('adult'); walk = gait.walk(rig)
    got = g.let_out(body, [legs, shirt], [1, 5], quiet=True); expect(list(got['poses']) == ['frame 1', 'frame 5'], f'let_out on frames: {list(got["poses"])}')
    sit = {'deep sit': g.POSES['deep sit']}; snug = g.tshirt(body, name='snug'); pull_in(snug, .04)
    want = g.clip_test(body, [legs, snug], sit, quiet=True)['poses']['deep sit']['area']
    rig.data.pose_position = 'REST'; got = g.clip_test(body, [legs, snug], sit, quiet=True)['poses']['deep sit']['area']
    expect(want > 1e-3 and abs(got - want) < .05 * want and rig.data.pose_position == 'REST', f'in Rest Position the sit reads {got * 1e4:.0f} cm² for {want * 1e4:.0f}')
    rig.data.pose_position = 'POSE'; foot = bpy.data.objects.new('foot', None); bpy.context.scene.collection.objects.link(foot); foot.location = body.joints['ankle.L']
    ik = rig.pose.bones['shin.L'].constraints.new('IK'); ik.target = foot; ik.chain_count = 2
    def ankle():
        with g._Posed(rig) as posed:
            posed.set(sit['deep sit']); return rig.pose.bones['shin.L'].tail.copy()
    held = ankle(); rig.pose.bones['shin.L'].constraints.remove(ik); free = ankle(); ik = rig.pose.bones['shin.L'].constraints.new('IK'); ik.target = foot; ik.chain_count = 2
    expect((held - free).length < 1e-4, f'IK holds the ankle {(held - free).length:.2f} m from where the pose puts it')
    got = g.clip_test(body, [legs, snug], sit, quiet=True)['poses']['deep sit']['area']
    expect(abs(got - want) < .05 * want and not ik.mute, f'with IK on a leg the sit reads {got * 1e4:.0f} cm² for {want * 1e4:.0f}')
    rig.pose.bones['shin.L'].constraints.remove(ik)
    twin = bpy.data.objects.new('twin', body.mesh.data); bpy.context.scene.collection.objects.link(twin); faces = len(twin.data.polygons)
    g.hide_under(body, [legs, shirt], [1, 5])
    expect(len(twin.data.polygons) == faces and len(body.mesh.data.polygons) < faces, f'the linked copy has {len(twin.data.polygons)} faces of {faces}')


@case('the two garments refuse what they cannot make, and go where the body is')
def _():
    body, rig = figure('adult'); H = g._height(body)
    own = bpy.data.collections.new('hero'); bpy.context.scene.collection.children.link(own)
    for c in list(body.mesh.users_collection): c.objects.unlink(body.mesh)
    own.objects.link(body.mesh)
    for what, call, word in (('a shirt to the knees', lambda: g.tshirt(body, length=.3), 'not a T-shirt'), ('no sleeve at all', lambda: g.tshirt(body, sleeve=0), 'not a sleeve'),
                             ('trousers past the feet', lambda: g.trousers(body, length=1.2), 'short shorts'), ('the mesh for the body', lambda: g.tshirt(body.mesh), 'figure.retopo'),
                             ('a hem thicker than the gap', lambda: g.from_body(body, lambda p, s: p.z - 1, .005, thickness=.03), 'thickness')):
        try: call(); said = ''
        except Exception as e: said = f'{type(e).__name__}: {e}'
        expect('ValueError' in said and word in said, f'{what}: {said or "made without a word"}')
    cloth = g.trousers(body); expect([c.name for c in cloth.users_collection] == ['hero'], f'the trousers are in {[c.name for c in cloth.users_collection]}')


@case('cloth at a slant still counts, and the edge of a garment is a line from point to point')
def _():
    reset(); me = bpy.data.meshes.new('sheet')                  # a square of cloth tilted 45°, 2 cm under the skin point asked about
    me.from_pydata([(-.1, -.1, -.1), (.1, -.1, .1), (.1, .1, .1), (-.1, .1, -.1)], [], [(0, 1, 2, 3)]); sheet = bpy.data.objects.new('sheet', me); bpy.context.scene.collection.objects.link(sheet)
    me.attributes.new('garment_edge', 'FLOAT', 'POINT').data.foreach_set('value', [1.0] * 4); bpy.context.view_layer.update()
    cloth = g._Cloth([sheet], bpy.context.evaluated_depsgraph_get())
    got = cloth.under(Vector((0, 0, .02)), Vector((0, 0, 1)), .05)
    expect(got and abs(got[0] - .02) < 1e-4, f'skin 2 cm out of tilted cloth: {got and got[0]}')
    two = g._loops([(0, 1, 2), (2, 3, 4)])                     # two openings that touch in one point
    expect(sorted(sorted(l) for l in two) == [[0, 1, 2], [2, 3, 4]], f'two triangles with one point in common have the openings {two}')
    far = cloth.edge.find(Vector((0, .1, 0)))[2]               # the middle of a side 20 cm long
    expect(far < .002, f'the middle of an edge is {far * 100:.1f} cm from it')


@case('the clip test asks mesh_check.layers whether one garment stands through another')
def _():
    body, rig, shirt, legs = dressed('adult'); top = max(v.co.z for v in legs.data.vertices)
    normals = [v.normal.copy() for v in shirt.data.vertices]
    for v, n in zip(shirt.data.vertices, normals):             # the shirt's hem goes in under the waist of the trousers
        if v.co.z < top: v.co -= n * .022
    shirt.data.update()
    said = [str(n) for n in g.clip_test(body, [legs, shirt], {'rest': {}}, quiet=True)['notes']]
    expect(any('stand through' in x or 'gone under' in x for x in said), f'trousers through the shirt: {[x[:70] for x in said]}')


@case('what lies below a hem does not count as standing through it')
def _():
    body, rig, shirt, legs = dressed('chibi')                  # as grown: the strip turned under the hem of the shirt faces the trousers
    said = [str(n) for n in g.clip_test(body, [legs, shirt], {'rest': {}}, quiet=True)['notes'] if 'stand through' in n or 'gone under' in n]
    expect(not said, f'sound clothes: {[x[:90] for x in said]}')


@case('clothes refuse a body that is not bound, and a place that is nowhere')
def _():
    body, rig = figure('chibi')
    try: g.tshirt(body, offset=.05); said = ''
    except ValueError as e: said = str(e)
    expect('openings' in said, f'a shirt that tears is handed over: {said!r}')
    reset(); fine = f.body(1.6, 6)
    for what, call in (('not bound', lambda: g.tshirt(fine)), ('nowhere', None)):
        if call is None:
            body, rig = figure('adult'); call = lambda: g.from_body(body, lambda p, s: -1.0, .01)
        try: call(); said = ''
        except ValueError as e: said = str(e)
        expect(said, f'{what}: no refusal')

def shapes(*cloths): return [[tuple(v.co) for v in c.data.vertices] for c in cloths]


@case('let_out moves nothing on sound clothes, however the shirt is made and however the figure stands')
def _():
    body, rig = figure('adult'); one = {'arms up': g.POSES['arms up']}
    pairs = [({}, {}), ({'length': -.08}, {}), ({'length': .01}, {}), ({'sleeve': .95, 'collar': 1.5, 'offset': .0408, 'length': .01}, {}), ({'sleeve': .25}, {}), ({'sleeve': .7}, {}), ({'collar': 1.6}, {}),
             ({'offset': .035}, {}), ({}, {'length': .4}), ({}, {'rise': .06}), ({}, {'rise': -.04}), ({}, {'offset': .02}), ({'hem': 'hard'}, {'hem': 'hard'}), ({'hem': None}, {}), ({}, {'hem': None})]
    stands = [(s_, dict(scale=s_)) for s_ in ((.1, .1, .1), (1, 1, 1), (10, 10, 10), (-1, 1, 1))] + [('turned', dict(rotation_euler=(0, 0, 2.0), location=(3, 1, 0)))]
    for k, (a, b) in enumerate(pairs + [({}, {})] * len(stands)):
        if k >= len(pairs):
            body, rig = figure('adult')
            for name, v in stands[k - len(pairs)][1].items(): setattr(rig, name, v)
            bpy.context.view_layer.update()
        shirt = g.tshirt(body, **a); legs = g.trousers(body, **b); was = shapes(shirt, legs)
        if not g.clip_test(body, [legs, shirt], one, quiet=True)['clean']: continue
        got = g.let_out(body, [legs, shirt], one, quiet=True)
        who = stands[k - len(pairs)][0] if k >= len(pairs) else (a, b)
        expect(got['moved'] == 0.0 and got['clean'] and shapes(shirt, legs) == was, f'{who}: sound clothes were moved {got["moved"] * 1000:.0f} mm, clean {got["clean"]}')
        bpy.data.objects.remove(shirt); bpy.data.objects.remove(legs)


@case('let_out refuses clothes far too tight, and gives back what it cannot mend without ruin')
def _():
    for trousers in (False, True):
        body, rig, shirt, legs = dressed('adult'); wear = [legs, shirt] if trousers else [shirt]; pull_in(shirt, .03); was = shapes(*wear)
        got = g.let_out(body, wear, quiet=True)
        expect(not got['clean'] and got['moved'] == 0.0 and shapes(*wear) == was, f'a shirt 30 mm inside the skin: clean {got["clean"]}, moved {got["moved"] * 1000:.0f} mm')
        expect(any(n.severity == 'must fix' and 'too tight' in n and n.check == 'garment.let_out' for n in got['notes']), 'nothing says it is too tight')
    limit, crossed = g.STRETCH, g.CROSSED
    try:
        for name, value, word in (('STRETCH', 1.0001, 'drawn out'), ('CROSSED', -10 ** 6, 'crossing')):
            body, rig, shirt, legs = dressed('adult'); pull_in(shirt, .0105); pull_in(legs, .0105); was = shapes(legs, shirt); setattr(g, name, value)
            got = g.let_out(body, [legs, shirt], quiet=True); setattr(g, 'STRETCH', limit); setattr(g, 'CROSSED', crossed)
            expect(not got['clean'] and shapes(legs, shirt) == was and any(word in n for n in got['notes'] if 'too tight' in n), f'with no room under {name} the try was kept: {[str(n)[-90:] for n in got["notes"] if "tight" in n]}')
    finally: g.STRETCH, g.CROSSED = limit, crossed
    body, rig, shirt, legs = dressed('adult'); pull_in(shirt, .0105); pull_in(legs, .0105)
    def hems(c): return [(c.data.vertices[a].co - c.data.vertices[b].co).length for a, b in profile(c, 4)]
    before = {c.name: hems(c) for c in (shirt, legs)}
    got = g.let_out(body, [legs, shirt], quiet=True)
    stretch = max((c.data.vertices[a].co - c.data.vertices[b].co).length for c in (shirt, legs) for a, b in (e.vertices for e in c.data.edges))
    expect(got['clean'] and got['moved'] > .005, f'clothes a little tight are mended: clean {got["clean"]}, moved {got["moved"] * 1000:.0f} mm')
    for c in (shirt, legs):                                     # a hem moves as one band: it keeps its thickness
        off = max(abs(a - b) for a, b in zip(hems(c), before[c.name]))
        expect(off < .1 * c['thickness'], f'{c.name}: let_out changed the thickness of the hem by {off * 1000:.1f} mm')


@case('wear_over ignores cloth further off than the two offsets explain')
def _():
    def sheet(name, z):
        me = bpy.data.meshes.new(name); me.from_pydata([(-.1, -.1, z), (.1, -.1, z), (.1, .1, z), (-.1, .1, z)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o); o['offset'] = .01; o['thickness'] = .005; return o
    outer, far, near_ = sheet('outer', 0), sheet('far', .03), sheet('near', .008)
    expect(g.wear_over(outer, far) == 0, 'cloth 3 cm off, between garments 1 cm off the skin, was followed')
    expect(g.wear_over(outer, near_) == 4 and abs(outer.data.vertices[0].co.z - .014) < 1e-5, f'cloth 8 mm under was not followed: {outer.data.vertices[0].co.z}')


@case('the ranges that refusals name are the ranges that work, and a refusal leaves nothing in the file')
def _():
    for which in ('adult', 'child', 'chibi'):
        body, rig = figure(which); H = g._height(body); few = g._few_heads(body); low, high = g.shirt_lengths(body)
        for length in (low, high): g.tshirt(body, length=length)
        for kw in ({'length': .25 + .15 * few}, {'rise': -.04 * H}, {'rise': (.18 - .12 * few) * H}): g.trousers(body, **kw)
        count = (len(bpy.data.objects), len(bpy.data.meshes))
        for what, call, word in (('long', lambda: g.tshirt(body, length=high + .002), f'to {high:.3f}'), ('short', lambda: g.tshirt(body, length=low - .002), f'from {low:.3f}'),
                                 ('legs', lambda: g.trousers(body, length=.2 + .15 * few), 'from'), ('waist', lambda: g.trousers(body, rise=(.2 - .12 * few) * H), 'smaller')):
            try: call(); said = ''
            except ValueError as e: said = str(e)
            expect(word in said, f'{which}, too {what}: {said or "made"}')
        expect((len(bpy.data.objects), len(bpy.data.meshes)) == count, f'{which}: refusals left objects behind')
    body, rig = figure('chibi'); count = (len(bpy.data.objects), len(bpy.data.meshes))
    try: g.tshirt(body, offset=.05); said = ''
    except ValueError as e: said = str(e)
    expect('openings' in said and (len(bpy.data.objects), len(bpy.data.meshes)) == count, f'a refusal for openings left something behind ({said[:60]})')
    body, rig = figure('adult'); count = (len(bpy.data.objects), len(bpy.data.meshes))
    def broken(p, s):
        if p.z > 1: raise KeyError('a slip in where()')
        return 1.0
    for call in (lambda: g.from_body(body, broken, .02, margin=.1), lambda: g.from_body(body, lambda p, s: p.z - 1, .02, margin=.0), lambda: g._whole(g.from_body(body, lambda p, s: min(p.z - 1, 1.2 - p.z), .02), 7, 'x')):
        try: call()
        except (ValueError, KeyError): pass
        expect((len(bpy.data.objects), len(bpy.data.meshes)) == count, f'left behind: {[o.name for o in bpy.data.objects]}')


@case('a hole is seen in cloth of from_body with a Mask too, and other cloth is said not to be checked')
def _():
    body, rig, shirt, legs = dressed('adult'); keep = shirt.vertex_groups.new(name='keep')
    keep.add([v.index for v in shirt.data.vertices if not (v.co.y < -.05 and abs(v.co.x) < .08 and abs(v.co.z - 1.2) < .08)], 1.0, 'REPLACE')
    mask = shirt.modifiers.new('Mask', 'MASK'); mask.vertex_group = 'keep'
    got = g.clip_test(body, [legs, shirt], {'rest': {}}, quiet=True)
    expect(not got['clean'] and any(n.severity == 'must fix' and 'not whole' in n for n in got['notes']), 'a hole made by a Mask passes')
    own = f.garment(body.mesh, lambda p: 1.0 < p.z < 1.25 and abs(p.x) < .2, .02, name='own'); _ = own
    got = g.clip_test(body, [own], {'rest': {}}, quiet=True)
    expect(any('could not be checked for holes' in n for n in got['notes']), 'cloth that cannot be checked is passed in silence')


@case('poses that try nothing are refused, and the frame comes back with its subframe')
def _():
    body, rig, shirt, legs = dressed('adult')
    for what, poses in (('empty', []), ('backwards', range(9, 1)), ('no clip', [1, 5])):
        try: g.clip_test(body, [shirt], poses, quiet=True); said = ''
        except ValueError as e: said = str(e)
        expect(('no clip' if what == 'no clip' else 'names no frame') in said, f'{what}: {said or "taken"}')
    gait.walk(rig); bpy.context.scene.frame_set(7, subframe=.5)
    g.clip_test(body, [legs, shirt], [1, 5], quiet=True)
    near(bpy.context.scene.frame_float, 7.5, 1e-4, 'the frame after the test')
    rig.animation_data.action = None; rig.animation_data_clear()
    rig.pose.bones['hips'].location = (0, .2, 0); a = g.clip_test(body, [legs, shirt], {'up': g.POSES['arms up']}, quiet=True)
    expect(a['clean'] and abs(rig.pose.bones['hips'].location.y - .2) < 1e-6, 'a bone left moved by hand changes the test, or is not put back')


@case('every argument of the two garments does what it says')
def _():
    body, rig = figure('adult'); H = g._height(body); J = body.joints
    plain = g.tshirt(body); legs = g.trousers(body)
    low = lambda c: min(v.co.z for v in c.data.vertices); high = lambda c: max(v.co.z for v in c.data.vertices); wide = lambda c: max(abs(v.co.x) for v in c.data.vertices)
    neck = lambda c: max(abs(v.co.x) for l in loops(c) for v in (c.data.vertices[i] for i in l) if abs(v.co.x) < .1 * H and v.co.z > J['chest'].z)
    expect(low(g.tshirt(body, length=-.05)) > low(plain) + .03, 'length does nothing')
    expect(wide(g.tshirt(body, sleeve=.9)) > wide(plain) + .05, 'sleeve does nothing')
    expect(neck(g.tshirt(body, collar=1.6)) > neck(plain) * 1.15, 'collar does nothing')
    expect(high(g.trousers(body, rise=.1)) > high(legs) + .07, 'rise does nothing')
    sub_ = g.tshirt(body, subdivide=2); expect([x.levels for x in sub_.modifiers if x.type == 'SUBSURF'] == [2], 'subdivide does nothing')
    red = bpy.data.materials.new('red'); got = g.tshirt(body, material=red); expect(list(got.data.materials) == [red], 'material does nothing')
    expect(all(p.use_smooth for p in plain.data.polygons), 'the cloth is shaded flat')


@case('hide_under pushes skin inward, and the garments are worn in the order of their offsets however they are named')
def _():
    body, rig, shirt, legs = dressed('adult'); skin = body.mesh; was = [v.co.copy() for v in skin.data.vertices]; normals = [v.normal.copy() for v in skin.data.vertices]
    g.hide_under(body, [legs, shirt], how='push')
    ways = [(v.co - p).dot(n) for v, p, n in zip(skin.data.vertices, was, normals) if (v.co - p).length > 1e-6]
    expect(ways and max(ways) < 0, 'covered skin was pushed outward')
    body, rig, shirt, legs = dressed('adult'); pull_in(shirt, .02); one = {'rest': {}}
    a = [str(n) for n in g.clip_test(body, [legs, shirt], one, quiet=True)['notes']]; b = [str(n) for n in g.clip_test(body, [shirt, legs], one, quiet=True)['notes']]
    expect(a == b and any('trousers stand through' in x or 'gone under' in x for x in a), f'named the other way round: {[x[:60] for x in b]}')



# ---------------------------------------------------------------- held against the eye, and against the shapes themselves
def loops(cloth):
    """The open edges of a garment's mesh as loops of point numbers, counted here and not by garment.py."""
    used = {(a, b) for p in cloth.data.polygons for a, b in zip(p.vertices, list(p.vertices[1:]) + [p.vertices[0]])}
    ahead = {a: b for a, b in used if (b, a) not in used}; out = []
    while ahead:
        a, b = ahead.popitem(); loop = [a, b]
        while loop[-1] in ahead: loop.append(ahead.pop(loop[-1]))
        out.append(loop[:-1] if loop[-1] == loop[0] else loop)
    return out


def looks(body, shirt, legs, pose=None, sleeve=.5):
    """(shirt's, trousers') square centimetres of skin the eye finds in this pose."""
    return tuple(seen(body, [shirt, legs], place(body, what, sleeve), pose, sleeve) * 1e4 for what in ('shirt', 'trousers'))


@case('the eye and the clip test agree: sound clothes show nothing, tight clothes and a hole show')
def _():
    body, rig, shirt, legs = dressed('adult')
    for name, pose in [('rest', {}), *g.poses_of(body).items()]:
        got = looks(body, shirt, legs, pose)
        expect(max(got) < 1, f'{name}: the eye finds {got[0]:.1f} cm² of skin under the shirt and {got[1]:.1f} under the trousers')
    expect(g.clip_test(body, [legs, shirt], quiet=True)['clean'], 'the clip test faults what the eye passes')
    snug = g.tshirt(body, name='tight'); pull_in(snug, .03)
    rest = g.clip_test(body, [legs, snug], {'rest': {}}, quiet=True)['poses']['rest']['area'] * 1e4; by_eye = looks(body, snug, legs)[0]
    expect(rest > .6 * by_eye, f'a shirt 30 mm inside the body: the clip test finds {rest:.0f} cm² where the eye finds {by_eye:.0f}')
    deep = g.tshirt(body, name='deep'); pull_in(deep, .055)
    got = g.clip_test(body, [legs, deep], {'rest': {}}, quiet=True)['poses']['rest']['area'] * 1e4; by_eye = looks(body, deep, legs)[0]
    expect(got > .6 * by_eye, f'a shirt 55 mm inside the body: the clip test finds {got:.0f} cm² where the eye finds {by_eye:.0f}')
    patch = g.tshirt(body, name='patch'); J = body.joints; spot = Vector((.05, -.1, J['hips'].z + .06))       # a few cm² near the hem: small, but skin
    normals = [v.normal.copy() for v in patch.data.vertices]
    for v, n in zip(patch.data.vertices, normals):
        if n.y < -.5 and Vector((v.co.x - spot.x, v.co.z - spot.z)).length < .04: v.co -= n * .04
    patch.data.update(); small = g.clip_test(body, [legs, patch], {'rest': {}}, quiet=True); a = small['poses']['rest']['area'] * 1e4
    expect(.6 < a < 60 and not small['clean'], f'a patch of {a:.1f} cm² by the hem is not a fault')
    expect(looks(body, snug, legs)[0] > 100 and not g.clip_test(body, [legs, snug], quiet=True)['clean'], 'a shirt 30 mm inside the body: eye or clip test passes it')
    import bmesh
    holed = g.tshirt(body, name='holed'); bm = bmesh.new(); bm.from_mesh(holed.data); bm.faces.ensure_lookup_table()
    J = body.joints; spot = Vector((0, -1, (J['hips'].z + J['shoulder.L'].z) / 2))
    front = [f for f in bm.faces if f.normal.y < -.5 and Vector((f.calc_center_median().x, f.calc_center_median().z - spot.z)).length < .06]
    bmesh.ops.delete(bm, geom=front, context='FACES'); bm.to_mesh(holed.data); bm.free()
    expect(front and looks(body, holed, legs)[0] > 20, f'the eye does not see through a hole of {len(front)} faces')
    balloon = g.tshirt(body, name='balloon'); J = body.joints       # its trunk stands 18 cm off, its collar and shoulders stay where they were
    normals = [v.normal.copy() for v in balloon.data.vertices]
    for v, n in zip(balloon.data.vertices, normals):
        if v.co.z < J['shoulder.L'].z - .12 and abs(v.co.x) < .8 * J['shoulder.L'].x: v.co += n * .18
    balloon.data.update()
    far = g.clip_test(body, [legs, balloon], floor=10.0, quiet=True)          # no poke counts here: only the share judged
    expect(not [n for n in far['notes'] if n.severity == 'must fix'], f'{[str(n)[:60] for n in far["notes"]]}')
    expect(not far['clean'] and far['judged']['balloon'] < .9, f'a shirt 15 cm off the body is called clean, {far["judged"]["balloon"]:.0%} judged')
    said = g.clip_test(body, [legs, holed], quiet=True)
    expect(not said['clean'] and any(n.severity == 'must fix' and 'not whole' in n for n in said['notes']), f'the hole is not reported: {[str(n)[:60] for n in said["notes"]]}')


@case('a T-shirt is a T-shirt and trousers are trousers: openings, sleeves, hem, neck, legs')
def _():
    body, rig, shirt, legs = dressed('adult'); J = body.joints; H = g._height(body)
    expect(len(loops(shirt)) == 4 and len(loops(legs)) == 3, f'openings: shirt {len(loops(shirt))}, trousers {len(loops(legs))}')
    mid = lambda c, l: sum((c.data.vertices[i].co for i in l), Vector()) / len(l)
    cuffs = sorted(loops(shirt), key=lambda l: abs(mid(shirt, l).x))[2:]
    for l in cuffs:
        side = 'L' if mid(shirt, l).x > 0 else 'R'; a, b = J['shoulder.' + side], J['elbow.' + side]
        along = (mid(shirt, l) - a).dot(b - a) / (b - a).length_squared
        expect(.38 < along < .62, f'the sleeve {side} ends {along:.2f} of the way to the elbow, asked for .5')
    low = min(v.co.z for v in shirt.data.vertices); between(low, J['hips'].z - .1 * H, J['hips'].z + .02 * H, 'the hem of the shirt (m)')
    neck = min(loops(shirt), key=lambda l: abs(mid(shirt, l).x) + abs(mid(shirt, l).z - J['neck'].z))
    wide = max(abs(shirt.data.vertices[i].co.x) for i in neck); expect(wide < .07 * H, f'the neck of the shirt is {2 * wide:.3f} m wide')
    ankle = min(v.co.z for v in legs.data.vertices); between(ankle, J['ankle.L'].z - .02 * H, J['ankle.L'].z + .06 * H, 'where the trousers end (m)')
    for cloth in (shirt, legs):
        if cloth is legs:                                  # at the ankles the trousers run down: what is turned back under the edge lies above it
            walls = [tuple(q.vertices) for q in cloth.data.polygons][-len(profile(cloth, 4)) * 4:]
            low = [(w0[1], w3[2]) for w0, w3 in zip(walls[0::4], walls[3::4]) if cloth.data.vertices[w0[1]].co.z < J['ankle.L'].z + .08 * H]
            rise = [cloth.data.vertices[b].co.z - cloth.data.vertices[a].co.z for a, b in low]
            expect(low and sum(rise) / len(rise) > cloth['thickness'], f'the facing at the ankle goes {1000 * sum(rise) / max(len(rise), 1):.1f} mm back under the cloth')
        short = min((cloth.data.vertices[e.vertices[0]].co - cloth.data.vertices[e.vertices[1]].co).length for e in cloth.data.edges)
        expect(short > 5e-4, f'{cloth.name}: an edge of {short * 1000:.2f} mm: the cut was not snapped to the points near it')
        pairs = profile(cloth, 4); co = [v.co for v in cloth.data.vertices]; normal = [v.normal for v in cloth.data.vertices]
        tree = g._Skin(body).tree
        inward = sum(1 for a, b in pairs if (tree.find_nearest(co[b])[3] < tree.find_nearest(co[a])[3]))
        expect(inward > .9 * len(pairs), f'{cloth.name}: the facing of the hem turns outward at {len(pairs) - inward} of {len(pairs)} places')
        walls = [tuple(q.vertices) for q in cloth.data.polygons][-len(pairs) * 4:]
        bulge = []
        for k in range(len(pairs)):
            a, step, b = co[walls[4 * k][1]], co[walls[4 * k][2]], co[walls[4 * k + 2][2]]     # the edge, the first step of the roll, its end
            line = (b - a).normalized(); bulge.append(((step - a) - line * (step - a).dot(line)).length)
        expect(sum(bulge) / len(bulge) > .25 * cloth['thickness'], f'{cloth.name}: the soft hem is flat, it stands {sum(bulge) / len(bulge) * 1000:.2f} mm out of the straight')
    hard = g.trousers(body, hem='hard', name='hard'); co = [v.co for v in hard.data.vertices]; tree = g._Skin(body).tree
    inward = [tree.find_nearest(co[b])[3] < tree.find_nearest(co[a])[3] for a, b in profile(hard, 2)]
    expect(sum(inward) > .9 * len(inward), f'the hard hem turns outward at {len(inward) - sum(inward)} of {len(inward)} places')


@case('the poses of the test raise both hands over both shoulders')
def _():
    body, rig = figure('adult')
    with g._Posed(rig) as posed:
        posed.set(g.POSES['arms up']); bpy.context.view_layer.update()
        for s in 'LR':
            up = rig.pose.bones['hand.' + s].head.z - rig.pose.bones['upper arm.' + s].head.z
            expect(up > .42, f'arms up: the {s} hand is {up:.2f} m above its shoulder')


@case('a body moved, turned or scaled gets the same clothes; a sheared one is refused')
def _():
    body, rig, shirt, legs = dressed('adult'); ref = [v.co.copy() for v in shirt.data.vertices]
    sit = {'deep sit': g.poses_of(body)['deep sit']}
    for name, move in (('moved', dict(location=(3, -2, 1))), ('turned a quarter', dict(rotation_euler=(0, 0, math.pi / 2))), ('scale 2', dict(scale=(2, 2, 2))), ('scale .1', dict(scale=(.1, .1, .1)))):
        rig.location, rig.rotation_euler, rig.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
        for k, v in move.items(): setattr(rig, k, v)
        bpy.context.view_layer.update()
        again = g.tshirt(body, name=name); far = max(((v.co - p).length for v, p in zip(again.data.vertices, ref)), default=1) if len(again.data.vertices) == len(ref) else 1
        expect(far < 2e-4, f'{name}: the shirt differs by {far * 1000:.2f} mm in its own space')
        expect((again.matrix_world.translation - rig.matrix_world.translation).length < 1e-5 and max(abs(a - b) for a, b in zip(again.matrix_world.to_scale(), rig.scale)) < 1e-5, f'{name}: the shirt is not where the body is')
        pants = g.trousers(body, name=name + ' legs'); got = g.clip_test(body, [pants, again], sit, quiet=True)
        expect(got['clean'], f'{name}: {shown(got)}')
        bpy.data.objects.remove(again); bpy.data.objects.remove(pants)
    rig.location, rig.rotation_euler, rig.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    hull = bpy.data.objects.new('hull', None); bpy.context.scene.collection.objects.link(hull); hull.scale = (2, 1, 1); rig.parent = hull; rig.rotation_euler = (0, 0, .7); bpy.context.view_layer.update()
    try: g.tshirt(body, name='sheared'); said = ''
    except ValueError as e: said = str(e)
    expect('sheared' in said, f'a sheared figure is dressed: {said}')


@case('the proof clothes are clean at 3, 3.5, 4 and 5 heads and at other ages')
def _():
    for height, heads, age in ((1.1, 3, None), (1.2, 3.5, None), (1.3, 4, None), (1.45, 5, None), (None, None, 'infant'), (None, None, 'elder')):
        body, rig = built(height, heads, age)
        shirt = g.tshirt(body); legs = g.trousers(body); walk = gait.walk(rig)
        poses = {**g.poses_of(body), **{f'walk {k}': k for k in range(walk['start'], walk['end'], 4)}}
        got = g.let_out(body, [legs, shirt], poses, quiet=True)
        expect(got['clean'], f'{heads or age}: {shown(got)}')
        sleeve = .5 + .3 * g._few_heads(body)
        for name in ('rest', 'arms up', 'deep sit', 'stride'):
            found = looks(body, shirt, legs, poses.get(name, {}), sleeve)
            expect(max(found) < 1.5, f'{heads or age}, {name}: the eye finds {found[0]:.1f} and {found[1]:.1f} cm²')


@case('let_out keeps to its limit, and lets out what is a little tight')
def _():
    body, rig, shirt, legs = dressed('adult'); pull_in(shirt, .0105); pull_in(legs, .0105)
    before = g.clip_test(body, [legs, shirt], quiet=True); expect(not before['clean'], 'this case is not tight to begin with')
    was = [v.co.copy() for v in shirt.data.vertices]
    got = g.let_out(body, [legs, shirt], quiet=True)
    expect(got['clean'], f'10 mm too tight is not let out: {shown(got)}')
    body, rig, shirt, legs = dressed('adult'); pull_in(shirt, .0105); pull_in(legs, .0105); was = shapes(legs, shirt)
    got = g.let_out(body, [legs, shirt], most=.001, quiet=True)  # no room to mend in: what was tried is not kept
    expect(not got['clean'] and got['moved'] == 0 and shapes(legs, shirt) == was, f'most=.001: clean {got["clean"]}, moved {got["moved"] * 1000:.1f} mm')
    pull_in(shirt, .03); was = [v.co.copy() for v in shirt.data.vertices]
    got = g.let_out(body, [legs, shirt], most=.003, quiet=True)
    expect(not got['clean'] and got['moved'] == 0 and all((v.co - p).length < 1e-6 for v, p in zip(shirt.data.vertices, was)), f'clothes 30 mm too tight: moved {got["moved"] * 1000:.0f} mm, clean {got["clean"]}')


@case('the clip test puts NLA back, and hide_under refuses shape keys and spares the skin by the edges')
def _():
    body, rig, shirt, legs = dressed('adult'); gait.walk(rig); rig.animation_data.use_nla = True
    g.clip_test(body, [legs, shirt], {'up': g.POSES['arms up']}, quiet=True)
    expect(rig.animation_data.use_nla, 'use_nla was left off')
    rims = [v.co.copy() for c in (shirt, legs) for l in loops(c) for v in (c.data.vertices[i] for i in l)]
    old = {tuple(round(x, 5) for x in v.co) for v in body.mesh.data.vertices}
    g.hide_under(body, [legs, shirt])
    left = {tuple(round(x, 5) for x in v.co) for v in body.mesh.data.vertices}
    near_rim = min(min((Vector(p) - q).length for q in rims) for p in old - left)
    expect(near_rim > .008, f'skin {near_rim * 1000:.0f} mm from an opening was taken away: a look into the cuff finds nothing')
    body, rig, shirt, legs = dressed('adult'); still = g.hide_under(body, [legs, shirt], poses={})['faces']
    body, rig, shirt, legs = dressed('adult'); bent = g.hide_under(body, [legs, shirt], poses={'fold': {'thigh.L': (-95, 0, 0), 'upper arm.L': (0, -120, 0)}})['faces']
    expect(bent < still, f'a pose uncovers no skin: {bent} faces hidden with it, {still} at rest')
    body, rig, shirt, legs = dressed('adult'); body.mesh.shape_key_add(name='Basis'); body.mesh.shape_key_add(name='smile')
    try: g.hide_under(body, [shirt]); refused = False
    except ValueError: refused = True
    expect(refused, 'a skin with shape keys was cut')

if __name__ == '__main__': main()
