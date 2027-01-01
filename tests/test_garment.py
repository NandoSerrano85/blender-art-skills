"""blender-character-modeling, garment.py: clothes grown from a rigged body keep their edges, move with the rig and do not let the skin
through, and clip_test catches the ones that do. Child bodies are only ever dressed here.
"""
from harness import case, expect, near, between, metric, out, reset, main, use
use('blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector
import figure as f, garment as g, motion as m, gait

BUILDS = {'adult': (1.7, 7.5), 'chibi': (1.0, 2.5), 'child': (None, None)}      # the child is figure.body(age='child')


def figure(which):
    """The light skin of a body, bound: what is seen, and what the clothes are grown from."""
    reset(); height, heads = BUILDS[which]; fine = f.body(height, heads, name=which, age='child' if which == 'child' else None)
    light = f.retopo(fine); bpy.data.objects.remove(fine.mesh); rig = m.rig('rig', light.bones); m.bind_auto(light.mesh, rig)
    return light, rig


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
    expect(last['clean'] and not shown(last), f'{which}: skin shows through a T-shirt and trousers: {shown(last)} cm²')
    if which != 'chibi': expect(first['clean'], f'{which}: as grown, before anything is let out, skin shows: {shown(first)} cm²')
    metric(f'{which}: skin shown as grown, worst pose (cm²)', max((p['area'] for p in first['poses'].values()), default=0) * 1e4, better='lower', unit='cm²')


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
    expect(climb < .01, f'the collar ends {climb * 1000:.0f} mm above the shoulders beside it: two points')
    metric('chibi: how far the collar climbs above the shoulders (mm)', climb * 1000, better='lower', unit='mm')
    coat = g.tshirt(body, offset=.05, name='coat'); H = g._height(body)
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
    expect(follow > .85, f'a point of the cuff takes only {follow:.2f} of the upper arm: with the arms up the sleeve ends in a spike')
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
        expect(got['clean'], f'{[o.name for o in wear]}: skin past an edge or under a sunk belt counts as shown: {shown(got)}')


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
    expect(g.wear_over(shirt, legs) > 0, 'nothing was moved')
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


@case('clothes refuse a body that is not bound, and a place that is nowhere')
def _():
    reset(); fine = f.body(1.6, 6)
    for what, call in (('not bound', lambda: g.tshirt(fine)), ('nowhere', None)):
        if call is None:
            body, rig = figure('adult'); call = lambda: g.from_body(body, lambda p, s: -1.0, .01)
        try: call(); said = ''
        except ValueError as e: said = str(e)
        expect(said, f'{what}: no refusal')


if __name__ == '__main__': main()
