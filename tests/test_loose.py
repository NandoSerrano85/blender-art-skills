"""blender-character-modeling, loose.py: cloth that hangs free follows the cuts it is given, clears what it hangs over at rest and in the
poses that pull, and a strap lies on what it crosses. Child bodies are only ever dressed here, plainly.
"""
SECONDS = 180
from harness import case, expect, near, between, metric, out, reset, main, use
use('blender-character-modeling', 'blender-character-animation')
import copy, math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import figure as f, garment as g, loose as l, motion as m, gait

BODIES = {'four': dict(height=1.2, heads=4), 'six': dict(height=1.6, heads=6), 'eight': dict(height=1.75, heads=8),
          'man': dict(height=1.8, heads=7.5, shoulders=1.08, hips=.88), 'woman': dict(height=1.65, heads=7.5, shoulders=.92, hips=1.1),
          'narrow': dict(height=1.62, heads=6.5, shoulders=.75), 'child': dict(age='child')}
_built = {}


def figure(which='six'):
    """The light skin of a body, bound, in an empty file. Built once for the whole file and fetched from then on."""
    if which not in _built:
        reset(); fine = f.body(name=which, **BODIES[which]); light = f.retopo(fine); bpy.data.objects.remove(fine.mesh)
        rig = m.rig('rig', light.bones); m.bind_auto(light.mesh, rig); path = out(f'loose-{which}.blend')
        bpy.data.libraries.write(path, {light.mesh, rig}); kept = copy.copy(light); kept.source = kept.mesh = None
        _built[which] = (kept, path, light.mesh.name, rig.name)
    kept, path, mesh, rig = _built[which]; reset()
    with bpy.data.libraries.load(path) as (_, into): into.objects = [mesh, rig]
    for o in into.objects: bpy.context.scene.collection.objects.link(o)
    light = copy.copy(kept); light.mesh = into.objects[0]; bpy.context.view_layer.update()
    return light, into.objects[1]


def worn(body, trousers=.34):
    H = g._height(body)
    return g.tshirt(body, offset=.008 * H * g._roomy(body), name='shirt'), g.trousers(body, length=trousers, name='shorts')


FOLDS = [((30, 0), 24, .075, .012), ((55, .1), 66, .055, -.013), ((140, 0), 148, .09, .016), ((215, 0), 208, .07, .013), ((305, .1), 296, .065, -.015)]


def skirt_on(body, over, **k):
    waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    a = dict(top=waist + .012, hem=knee + .055, over=over, panels=l.PANELS, swing=True, flare=.27, gap=.021, gap_top=.0055, folds=FOLDS, name='skirt')
    a.update(k); return l.sheet(body, **a)


def outer(sheet_):
    """The points of the outer face."""
    return [sheet_.matrix_world @ v.co for v in list(sheet_.data.vertices)[:len(sheet_.data.vertices) // 2]]


def radius(sheet_, body, z, angle):
    """How far out the outer face stands at a height and an angle, read with a ray."""
    n = len(sheet_.data.vertices) // 2; F = [tuple(p.vertices) for p in sheet_.data.polygons if all(i < n for i in p.vertices)]
    tree = BVHTree.FromPolygons([v.co for v in sheet_.data.vertices], F); c = l._middle(body, z); d = l._dir(angle)
    hit = tree.ray_cast(c + d * 2, -d, 3)[0]
    return (hit - c).xy.length


def said(result): return [str(n) for n in result['notes']]


# ---------------------------------------------------------------- the shape
@case('cuts in, widths out within 2 mm')
def _():
    body, rig = figure(); H = g._height(body); waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    top = [(0, -.085), (.07, -.06), (.095, 0), (.07, .065), (0, .08)]; low = [(x * 1.5, y * 1.4) for x, y in top]
    cloth = l.sheet(body, top=waist, hem=knee, cuts=[(waist, top), (knee, low)], flare=0, name='skirt')
    mid = (waist + knee) / 2
    for z, half in ((waist - .002, None), (mid, .5), (knee + .002, None)):
        t = (waist - z) / (waist - knee)
        for angle, (a, b) in ((90, (top[2][0], low[2][0])), (0, (-top[0][1], -low[0][1])), (180, (top[4][1], low[4][1]))):
            near(radius(cloth, body, z * H, angle), (a + (b - a) * t) * H, .002, f'the width at {angle}° and {z:.3f} of the height')
    measured = l.cut(body, waist)
    expect(len(measured) == 13 and measured[0][0] == 0 and measured[0][1] < 0 and measured[-1][1] > 0 and max(x for x, _ in measured) > .05, f'cut() gives {measured}')


@case('one number for the hem moves the hem and the strap that reads it')
def _():
    body, rig = figure(); H = g._height(body); shirt, shorts = worn(body); waist = l.level(body, 'waist'); seen = []
    for hem in (l.level(body, 'knee', .05), l.level(body, 'knee', -.02)):
        cloth = l.sheet(body, top=waist, hem=hem, over=[shorts, shirt], name='skirt')
        low = min(p.z for p in outer(cloth)); near(low, hem * H, .004, 'the lowest point of the hem')
        trim = l.strap([body.mesh, shorts, shirt, cloth], path=[(a, hem + .02) for a in range(-60, 61, 30)], width=.01, name='trim')
        mid = sum(v.co.z for v in trim.data.vertices) / len(trim.data.vertices)
        near(mid - low, .02 * H, .006, 'the trim over the hem'); seen.append(low)
        bpy.data.objects.remove(cloth); bpy.data.objects.remove(trim)
    expect(seen[0] - seen[1] > .1, f'the hem did not move: {seen}')


@case('a sheet is closed, 3 mm thick, with an inner face of its own paint; panels overlap at the top and part below')
def _():
    body, rig = figure(); H = g._height(body); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt])
    edges = {}
    for p in cloth.data.polygons:
        for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
    expect(set(edges.values()) == {2}, f'the sheet is not closed: edges in {sorted(set(edges.values()))} faces')
    names = [x.name for x in cloth.data.materials]
    expect(names == ['skirt', 'skirt inside'], f'its paints are {names}')
    paint = [p.material_index for p in cloth.data.polygons]
    expect(paint.count(1) > .45 * len(paint), f'the inner face wears its own paint on {paint.count(1)} of {len(paint)} faces')
    n = len(cloth.data.vertices) // 2; v = cloth.data.vertices
    thick = [(v[i].co - v[i + n].co).length for i in range(n)]
    near(min(thick), .0018 * H, 1e-5, 'the thinnest place'); near(max(thick), .0018 * H, 1e-5, 'the thickest place')
    # from the front middle: two panels lie over the middle under the waist, and none near the hem
    waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    F = [tuple(p.vertices) for p in cloth.data.polygons if p.material_index == 0 and all(i < n for i in p.vertices)]
    tree = BVHTree.FromPolygons([q.co for q in v], F); c = l._middle(body, 0)

    def layers(z):
        start = Vector((c.x + .002, l._middle(body, z).y - 1, z)); k = 0
        while k < 6:
            hit = tree.ray_cast(start, Vector((0, 1, 0)), 1.0 - (start.y - l._middle(body, z).y + 1))[0]
            if hit is None: return k
            k += 1; start = hit + Vector((0, 1e-5, 0))
        return k
    expect(layers((waist - .03) * H) == 2, f'under the waist {layers((waist - .03) * H)} panels lie over the front middle: a slit shows')
    expect(layers((knee + .07) * H) == 0, f'near the hem {layers((knee + .07) * H)} panels lie over the front middle: they never part')
    hem = [p.z for p in outer(cloth) if p.z < (knee + .09) * H]
    expect(max(hem) - min(hem) > .008 * H, f'the hem is a straight line: it varies by {max(hem) - min(hem):.4f} m')


@case('each fold has one unbroken line in its hollow, thin above and full at the hem')
def _():
    use('blender-cel-shading')
    import toon
    body, rig = figure(); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt])
    marked = [e.index for e in cloth.data.edges if cloth.data.attributes['fold_line'].data[e.index].value]
    ends = {}
    for k in marked:
        for i in cloth.data.edges[k].vertices: ends[i] = ends.get(i, 0) + 1
    tips = sum(1 for n in ends.values() if n == 1)
    expect(max(ends.values()) == 2 and tips == 2 * len(FOLDS), f'{len(FOLDS)} folds should mark {len(FOLDS)} unbroken lines; {tips} ends and a fork of {max(ends.values())}')
    lines = l.lines(cloth, toon.creases, .004)
    expect(lines and any(x.type == 'ARMATURE' for x in lines.modifiers) and len(lines.data.polygons) > 100, 'no lines that move with the cloth')
    expect(not [o for o in bpy.data.objects if 'fold' in o.name and o != lines], 'a helper object was left behind')


@case('narrow() draws the sleeves in toward the wrist and leaves the trunk')
def _():
    body, rig = figure(); H = g._height(body); J = body.joints; coat = g.tshirt(body, sleeve=1.0, offset=.015 * H, name='coat')
    was = [v.co.copy() for v in coat.data.vertices]; moved = l.narrow(coat, body, folds=0)
    went = [(v.co - p).length for v, p in zip(coat.data.vertices, was)]
    trunk = max(d for d, p in zip(went, was) if abs(p.x) < .6 * J['shoulder.L'].x)
    near_elbow = max(d for d, p in zip(went, was) if p.x > 0 and (p - J['elbow.L']).length < .05 * H)
    expect(moved > 20 and near_elbow > .003 and trunk == 0, f'{moved} points moved; by {near_elbow * 1000:.1f} mm at the elbow, {trunk * 1000:.1f} mm on the trunk')


# ---------------------------------------------------------------- the checks, and the faults they must catch
@case('the sheet clears the figure on 4, 6 and 8 heads, man, woman, narrow shoulders and child, and the straps lie on it')
def _():
    worst_off = 0.0; worst_through = 0.0
    for which in BODIES:
        body, rig = figure(which); shirt, shorts = worn(body, .5 if which == 'child' else .34); waist = l.level(body, 'waist')
        cloth = skirt_on(body, [shorts, shirt], **({'gap': .026, 'gap_top': .009} if which == 'child' else {}))
        belt = l.strap([body.mesh, shorts, shirt, cloth], plane=((0, 0, waist - .006), (0, 0, 1)), name='belt')
        sash = l.strap([body.mesh, shirt], plane=l.sash(body, 'L', waist + .04), name='sash')
        r = l.clearance(body, [cloth], over=[shorts, shirt], quiet=True)
        expect(r['clean'], f'{which}: {said(r)}')
        worst_through = max(worst_through, *(p['skirt']['area'] for p in r['poses'].values()))
        for s, under in ((belt, [body.mesh, shorts, shirt, cloth]), (sash, [body.mesh, shirt])):
            got = l.strapped(s, under, quiet=True); expect(got['clean'], f'{which}: {said(got)}'); worst_off = max(worst_off, got['off'], got['under'])
    metric('loose: furthest a strap is off or under its layers (mm)', worst_off * 1000, better='lower', unit='mm')
    metric('loose: most that stands out through a skirt (cm²)', worst_through * 1e4, better='lower', unit='cm²')


@case('coat tails and a cape hang on the bones of the skirt and stay behind it; without them they are reported')
def _():
    body, rig = figure(); shirt, shorts = worn(body); skirt = skirt_on(body, [shorts, shirt])
    waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    def tails(swing, name): return l.sheet(body, top=waist - .012, hem=knee - .05, over=[shorts, shirt, skirt], panels=[(102, 180), (180, 258)], flare=.25, gap=.012, gap_top=.004, swing=swing, overlap=.035, part_from=.45, name=name)
    good = tails(skirt, 'tails'); r = l.clearance(body, [skirt, good], over=[shorts, shirt], quiet=True)
    expect(r['clean'], f'tails on the skirt\'s bones: {said(r)}')
    thigh = [x.index for x in good.vertex_groups if x.name.startswith('thigh')]
    expect(not any(w.group in thigh and w.weight > .01 for v in good.data.vertices for w in v.groups), 'the tails go with the thigh, which takes them in under the skirt')
    bpy.data.objects.remove(good); bad = tails(False, 'loose tails'); r = l.clearance(body, [skirt, bad], over=[shorts, shirt], quiet=True)
    expect(not r['clean'] and any('loose tails' in n and 'stride' in n for n in said(r)), f'the skirt through tails that do not follow it went unreported: {said(r)}')


@case('fault: a skirt held by the hips alone, with the knee up')
def _():
    body, rig = figure(); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt])
    cloth.vertex_groups.clear(); cloth.vertex_groups.new(name='hips').add(range(len(cloth.data.vertices)), 1.0, 'REPLACE')
    r = l.clearance(body, [cloth], over=[shorts, shirt], quiet=True)
    expect(not r['clean'] and r['poses']['knee up']['skirt']['area'] > 5e-3 and any('stands out' in n for n in said(r)), f'a thigh through the skirt went unreported: {said(r)}')


@case('fault: a sleeve wider than the cloak over it')
def _():
    body, rig = figure(); H = g._height(body); sh, neck, knee = l.level(body, 'shoulder'), l.level(body, 'neck'), l.level(body, 'knee')
    wide = g.tshirt(body, sleeve=.8, offset=.03 * H, name='shirt')
    def cloak(over, name): return l.sheet(body, top=neck - .01, hem=knee, over=over, panels=[(70, 290)], flare=.22, gap=.012, gap_top=.005, name=name)
    r = l.clearance(body, [cloak([], 'cloak')], over=[wide], poses={}, quiet=True)
    expect(not r['clean'] and any('cloak' in n for n in said(r)), f'a shirt through the cloak went unreported: {said(r)}')


@case('fault: a sheet tighter than what it hangs over')
def _():
    body, rig = figure(); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts], gap=.002, gap_top=.0, flare=0.0, folds=[])
    r = l.clearance(body, [cloth], over=[shorts, shirt], poses={}, quiet=True)
    expect(not r['clean'], f'a skirt inside the shirt went unreported: {said(r)}')


@case('fault: a strap on a bare body under a vest is sunk, and one held off it stands off')
def _():
    body, rig = figure(); H = g._height(body); vest = g.tshirt(body, offset=.012 * H, name='vest'); waist = l.level(body, 'waist')
    sunk = l.strap([body.mesh], plane=l.sash(body, 'L', waist + .04), name='sunk')
    r = l.strapped(sunk, [body.mesh, vest], quiet=True)
    expect(not r['clean'] and r['under'] > .005 and any('lies under' in n for n in said(r)), f'a strap under the vest went unreported: {said(r)}')
    off = l.strap([body.mesh, vest], plane=l.sash(body, 'L', waist + .04), lift=.004, name='off'); r = l.strapped(off, [body.mesh, vest], quiet=True)
    expect(not r['clean'] and any('stands off' in n for n in said(r)) and r['under'] == 0, f'a strap held 6 mm off went unreported: {said(r)}')
    good = l.strap([body.mesh, vest], plane=l.sash(body, 'L', waist + .04), name='good'); r = l.strapped(good, [body.mesh, vest], quiet=True)
    expect(r['clean'], f'a sound strap: {said(r)}')
    tris = sum(len(p.vertices) - 2 for p in good.data.polygons)
    expect(good['closed'] and tris < 3000, f'the sash is not one closed band of few faces: {tris} triangles')


@case('fault: folds of one size read as a pattern; too many are refused')
def _():
    body, rig = figure(); shirt, shorts = worn(body)
    same = skirt_on(body, [shorts, shirt], folds=[((a, 0), a, .07, .012) for a in (45, 135, 225, 315)])
    r = l.unequal(same, quiet=True); expect(not r['clean'] and 'one size' in said(r)[0], f'four equal folds went unreported: {said(r)}')
    bpy.data.objects.remove(same); varied = skirt_on(body, [shorts, shirt]); r = l.unequal(varied, quiet=True); expect(r['clean'], f'varied folds: {said(r)}')
    for bad, word in ((dict(folds=[((a, 0), a, .05, .01) for a in range(0, 360, 20)]), 'at most'), (dict(folds=[((0, 1.2), 0, .05, .01)]), 'point of hold'),
                      (dict(hem=l.level(body, 'waist', .012)), 'under the top'), (dict(panels=[(90, 40)]), 'smaller angle')):
        try: skirt_on(body, [shorts], name='no', **bad)
        except ValueError as e: expect(word in str(e), f'{bad}: said {e}')
        else: expect(False, f'{list(bad)} was taken')


@case('a cloak lies on the shoulders from a collar ring, falls nearly straight and follows a raised arm')
def _():
    body, rig = figure(); H = g._height(body); tunic = g.tshirt(body, sleeve=1.0, offset=.008 * H, name='tunic'); J = body.joints
    neck, sh, knee = l.level(body, 'neck'), l.level(body, 'shoulder'), l.level(body, 'knee')
    cloak = l.sheet(body, top=sh - .035, collar=([(40, neck + .022), (180, neck + .05), (320, neck + .022)], (40, 320)), hem=knee - .05, over=[tunic],
                    panels=[(104, 256)], flare=.035, gap=.022, gap_top=.018, name='cloak')
    P = outer(cloak); S = J['shoulder.L']
    expect(max(p.z for p in P) > J['neck'].z + .02 * H, f'the collar is not at the neck: it ends at {max(p.z for p in P):.3f}')
    for side in (1, -1):
        over_ = [p for p in P if abs(p.x - side * .8 * S.x) < .03 * H and p.z > S.z and abs(p.y - S.y) < .05 * H]
        expect(len(over_) > 3, f'the top of the shoulder at x {side * .8 * S.x:+.2f} is bare: {len(over_)} points over it')
    low = [p.y for p in P if p.z < (knee + .01) * H and abs(p.x) < .02 * H]; mid = [p.y for p in P if abs(p.z - J['hips'].z) < .02 * H and abs(p.x) < .02 * H]
    expect(max(low) - max(mid) < .03 * H, f'the back stands out like a wedge: {max(low) - max(mid):.3f} m further back at the hem than over the seat')
    names = {x.index: x.name for x in cloak.vertex_groups}
    arm = sum(x.weight for v in cloak.data.vertices for x in v.groups if names[x.group].startswith('upper arm'))
    expect(arm > 5, f'the part on the shoulders takes nothing from the arms ({arm:.1f}): it will not follow a raised one')
    r = l.clearance(body, [cloak], over=[tunic], quiet=True)
    for pose, limit in (('rest', 0), ('knee up', 0), ('squat', 0), ('arm raised', 30)):
        got = r['poses'][pose]['cloak']['area'] * 1e4; expect(got <= max(limit, 3), f'{pose}: {got:.0f} cm² stands out through the cloak')


@case('each panel has a bone named by its piece and marked to swing; three poses of a spring are run')
def _():
    body, rig = figure(); shirt, shorts = worn(body); skirt = skirt_on(body, [shorts, shirt]); waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    l.sheet(body, top=waist - .012, hem=knee - .05, over=[shorts, shirt, skirt], panels=[(102, 180), (180, 258)], bones=['tail L', 'tail R'], flare=.05, swing=skirt, name='tails')
    got = {b.name: b.get('swings') for b in rig.data.bones if 'swing' in b}
    expect(sorted(got) == ['skirt back L', 'skirt back R', 'skirt front L', 'skirt front R', 'tail L', 'tail R'] and set(got.values()) == {'yes'}, f'the chains: {got}')
    P = l.trials(body, rig)
    expect(sorted(P) == ['fall', 'landing', 'spin'] and P['fall']['tail L'][0] > 60 and abs(P['spin']['skirt front L'][0]) > 30, f'trials() gives {P}')
    for b in rig.data.bones:
        if 'swing' in b: expect(l.swung(rig, P['spin'])[b.name] == P['spin'][b.name], f'swung() wrote over the hand pose of {b.name}')
    try: l.sheet(body, top=waist, hem=knee, over=[shorts, shirt], panels=l.PANELS, swing=True, name='skirt')
    except ValueError as e: expect('already has a bone' in str(e), f'said {e}')
    else: expect(False, 'a second skirt of the same name took the bones of the first')


@case('a long back panel goes back with the rear shin, and one that stays is reported')
def _():
    body, rig = figure(); H = g._height(body); shirt, shorts = worn(body); waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    skirt = skirt_on(body, [shorts, shirt])
    back = l.sheet(body, top=waist - .018, hem=knee - .19, over=[shorts, shirt, skirt], panels=[(152, 208)], flare=.03, gap=.012, gap_top=.005, swing=skirt, name='back panel')
    stride = {'stride': l.poses(body)['stride']}; turn = l.swung(rig, stride['stride'])
    expect(turn['back panel'][0] > turn['skirt back L'][0] + 8, f'the long panel turns {turn["back panel"][0]:.0f}°, the short one {turn["skirt back L"][0]:.0f}°')
    r = l.clearance(body, [skirt, back], over=[shorts, shirt], poses=stride, quiet=True); good = r['poses']['stride']['back panel']['area'] * 1e4
    expect(good < 5, f'stride: {good:.0f} cm² stands out through a panel that follows the shin')
    del rig.data.bones['back panel']['reach']; r = l.clearance(body, [skirt, back], over=[shorts, shirt], poses=stride, quiet=True)
    bad = r['poses']['stride']['back panel']['area'] * 1e4
    expect(bad > 20 and any('back panel' in n and 'stride' in n for n in said(r)), f'a shin through the panel went unreported: {bad:.0f} cm², {said(r)}')


@case('a skirt that opens less turns further with the thigh, and clears the knee up and the squat')
def _():
    body, rig = figure('man'); shirt, shorts = worn(body); waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    cloth = l.sheet(body, top=waist + .014, hem=knee + .09, over=[shorts, shirt], panels=l.PANELS, swing=True, flare=[(0, .16), (80, .15), (135, .04), (225, .04), (280, .15)], gap=.02, gap_top=.006, name='tunic')
    r = l.clearance(body, [cloth], over=[shorts, shirt], quiet=True)
    for pose in ('knee up', 'squat'):
        got = r['poses'][pose]['tunic']['area'] * 1e4; expect(got < 4, f'{pose}: {got:.0f} cm² stands out through it')


@case('strips hung from one collar ring each take their own part of it')
def _():
    body, rig = figure(); H = g._height(body); shirt, shorts = worn(body); sh, neck, knee = l.level(body, 'shoulder'), l.level(body, 'neck'), l.level(body, 'knee')
    strips = l.sheet(body, top=sh - .035, collar=([(80, neck + .04), (180, neck + .05)], (75, 175)), hem=knee, over=[shirt], panels=[(100, 122), (128, 150), (156, 178)], flare=.04, gap=.03, gap_top=.026, name='cape')
    P = outer(strips); top = [p for p in P if p.z > (neck + .02) * H]
    angles = [l.angle_of(body, p) % 360 for p in top]
    expect(top and max(angles) - min(angles) > 60, f'the strips do not hang from a ring round the neck: {len(top)} points up there')
    twice = sum(1 for i, p in enumerate(top) if any((p - q).length < .001 * H for q in top[i + 1:]))
    expect(twice < 4, f'{twice} of {len(top)} points at the neck lie on another: each strip took the whole ring')


@case('a cloak hangs from the shoulders in a stride and a walk: no row folds against the next at the belt')
def _():
    body, rig = figure(); H = g._height(body); tunic = g.tshirt(body, sleeve=1.0, offset=.008 * H, name='tunic'); shorts = g.trousers(body, length=.34, name='shorts')
    neck, sh, knee = l.level(body, 'neck'), l.level(body, 'shoulder'), l.level(body, 'knee')
    skirt = skirt_on(body, [shorts, tunic])
    cloak = l.sheet(body, top=sh - .035, collar=([(40, neck + .022), (180, neck + .05), (320, neck + .022)], (40, 320)), hem=knee - .05, over=[tunic, shorts, skirt],
                    panels=[(104, 256)], flare=.035, gap=.022, gap_top=.018, swing=skirt, name='cloak')
    n = len(cloak.data.vertices) // 2; down = {p.vertices[0]: p.vertices[1] for p in cloak.data.polygons if len(p.vertices) == 4 and all(i < n for i in p.vertices)}
    rows = [(a, down[a], down[down[a]]) for a in down if down[a] in down and cloak.data.vertices[down[a]].co.z < (sh - .1) * H]

    def bends():
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P, _, _ = g._evaluated(cloak, dg, rig)
        return [(P[b] - P[a]).angle(P[c] - P[b], 0) for a, b, c in rows]
    rest = bends()

    def worst(): return max(math.degrees(now - was) for now, was in zip(bends(), rest))
    got = {}
    with g._Posed(rig) as posed:
        posed.set(l.swung(rig, l.poses(body)['stride'])); got['stride'] = worst()
    walk = gait.walk(rig); frames = list(range(walk['start'], walk['end'] + 1)); l.bake_swing(rig, frames)
    for fr in frames[::max(1, len(frames) // 4)]:
        bpy.context.scene.frame_set(fr); got[f'walk {fr}'] = worst()
    expect(max(got.values()) < 12, f'degrees one row turns against the next: {({k: round(v) for k, v in got.items()})}')
    metric('loose: sharpest bend a stride or walk puts into a cloak (degrees a row)', max(got.values()), better='lower', unit='°')


def turned_right(o):
    """Do the faces of a closed mesh all look out? -> (edges two faces run along the same way, its volume)"""
    seen, twice, volume = set(), 0, 0.0; P = [v.co for v in o.data.vertices]
    for f in o.data.polygons:
        v = list(f.vertices)
        for e in zip(v, v[1:] + v[:1]):
            twice += e in seen; seen.add(e)
        for i in range(1, len(v) - 1): volume += P[v[0]].dot(P[v[i]].cross(P[v[i + 1]])) / 6
    return twice, volume


@case('every face of a sheet and of a strap looks out, on a figure that was moved and turned too')
def _():
    body, rig = figure(); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt]); waist = l.level(body, 'waist')
    belt = l.strap([body.mesh, shorts, shirt, cloth], plane=((0, 0, waist - .006), (0, 0, 1)), name='belt')
    for o in (cloth, belt):
        twice, volume = turned_right(o); expect(twice == 0 and volume > 0, f'{o.name}: {twice} edges between faces that look opposite ways, volume {volume * 1e6:.0f} cm³')
    here = [v.co.copy() for v in cloth.data.vertices]
    body, rig = figure(); rig.location = (2, 1, .5); rig.rotation_euler = (0, 0, 1.2); bpy.context.view_layer.update(); body.mesh.parent = rig
    shirt, shorts = worn(body); moved = skirt_on(body, [shorts, shirt])
    off = max((v.co - p).length for v, p in zip(moved.data.vertices, here))
    expect(off < .002 and (moved.matrix_world.translation - rig.matrix_world.translation).length < 1e-5, f'on a moved figure the sheet differs by {off * 1000:.1f} mm, or stands where the figure is not')


@case('the panels turn the way the legs go, baked too, and a strap bends with the chest and the hips')
def _():
    body, rig = figure(); H = g._height(body); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt]); waist = l.level(body, 'waist')
    turn = l.swung(rig, {'thigh.L': (-40, 0, 0), 'thigh.R': (25, 0, 0)})
    got = {n[6:]: turn[n][0] for n in turn if n.startswith('skirt ')}
    expect(got['front L'] < -15 and abs(got['front R']) < 10 and got['back L'] > 10 and got['back R'] > 10, f'left thigh forward, right back: the panels turn {({k: round(v) for k, v in got.items()})}')
    walk = gait.walk(rig); frames = list(range(walk['start'], walk['end'] + 1)); bpy.context.scene.frame_set(frames[3]); l.bake_swing(rig, frames)
    expect(bpy.context.scene.frame_current == frames[3], f'bake_swing left the scene on frame {bpy.context.scene.frame_current}')
    wrong = 0
    for fr in frames:
        bpy.context.scene.frame_set(fr)
        t = rig.pose.bones['thigh.L']; leg = (t.tail - t.head).y; b = rig.pose.bones['skirt front L']; panel = (b.tail - b.head).y
        if leg < -.08 * (t.tail - t.head).length * 3: wrong += not panel < -.005
    expect(wrong == 0, f'on {wrong} frames the left thigh is far forward and the front panel is not')
    sash = l.strap([body.mesh, shirt], plane=l.sash(body, 'L', waist + .04), name='sash')
    names = {x.index: x.name for x in sash.vertex_groups}; most = {}
    for v in sash.data.vertices:
        b = max(v.groups, key=lambda x: x.weight); most[names[b.group]] = most.get(names[b.group], 0) + 1
    expect(len(most) > 2 and max(most.values()) < .8 * len(sash.data.vertices), f'the sash hangs on {most}')


@case('long cloth round a ring is torn by the legs and said; a flipped panel is said; frames of a clip are tried')
def _():
    body, rig = figure(); shirt, shorts = worn(body); waist, knee = l.level(body, 'waist'), l.level(body, 'knee')
    ring = l.sheet(body, top=waist, hem=knee - .05, over=[shorts, shirt], swing=True, flare=.15, name='ring')
    r = l.clearance(body, [ring], over=[shorts, shirt], quiet=True)
    expect(any('reaches round the side' in n for n in said(r)), f'a ring on one bone torn by the legs: {said(r)}')
    bpy.data.objects.remove(ring); flat = skirt_on(body, [shorts, shirt], swing=False); r = l.clearance(body, [flat], over=[shorts, shirt], quiet=True)
    expect(any('drawn out' in n for n in said(r)), f'a panel that flips with the knee up went unsaid: {said(r)}')
    bpy.data.objects.remove(flat); good = skirt_on(body, [shorts, shirt]); walk = gait.walk(rig); l.bake_swing(rig, range(walk['start'], walk['end'] + 1))
    r = l.clearance(body, [good], over=[shorts, shirt], poses=[walk['start'], walk['start'] + 6], quiet=True)
    expect(r['clean'] and list(r['poses']) == ['rest', f'frame {walk["start"]}', f'frame {walk["start"] + 6}'], f'the frames of a walk: {list(r["poses"])} {said(r)}')


@case('a cloak with a collar swings of itself, and an arm at its edge is a should fix')
def _():
    body, rig = figure(); H = g._height(body); shirt = g.tshirt(body, offset=.01 * H, name='shirt'); shorts = g.trousers(body, length=.5, name='shorts')
    neck, sh, knee = l.level(body, 'neck'), l.level(body, 'shoulder'), l.level(body, 'knee')
    cloak = l.sheet(body, top=sh - .035, collar=([(40, neck + .022), (180, neck + .05), (320, neck + .022)], (40, 320)), hem=knee - .05, over=[shirt, shorts],
                    panels=[(112, 248)], flare=.035, gap=.028, gap_top=.026, name='cloak')
    expect('cloak' in rig.data.bones, 'a cloak got no bone')
    r = l.clearance(body, [cloak], over=[shirt, shorts], quiet=True)
    expect(not [n for n in said(r) if 'MUST' in n] and any('crosses the arm' in n for n in said(r)), f'{said(r)}')
    bpy.data.objects.remove(cloak)
    l.sheet(body, top=sh - .1, hem=knee, over=[shirt], panels=[(120, 240)], swing=True, name='other')
    expect('cloak' not in rig.data.bones and 'other' in rig.data.bones, f'the bones of a sheet that is gone stayed: {[b.name for b in rig.data.bones if "swing" in b]}')


@case('wrong words and wrong things are refused before anything is made')
def _():
    body, rig = figure(); shirt, shorts = worn(body); waist, knee = l.level(body, 'waist'), l.level(body, 'knee'); had = len(bpy.data.objects)
    for word, call in (('swing=', lambda: skirt_on(body, [shorts], swing='yes')), ('swings=', lambda: skirt_on(body, [shorts], swings='maybe')),
                       ('shares of the figure', lambda: skirt_on(body, [shorts], hem=-.1)), ('shares of the figure', lambda: skirt_on(body, [shorts], top=1.3)),
                       ('four things', lambda: skirt_on(body, [shorts], folds=[(0, 0, .05)])), ('figure.retopo', lambda: l.sheet(body.mesh, top=.6, hem=.3)),
                       ('as meshes', lambda: l.strap([body, shorts], plane=((0, 0, waist), (0, 0, 1)))), ("'L' or 'R'", lambda: l.sash(body, 'left'))):
        try: call()
        except ValueError as e: expect(word in str(e), f'{word}: said {e}')
        else: expect(False, f'nothing said of {word}')
    expect(len(bpy.data.objects) == had, 'a refused call left something behind')


@case('a flat part laid on the vest lies on it and moves with it')
def _():
    body, rig = figure(); H = g._height(body); vest = g.tshirt(body, offset=.012 * H, name='vest')
    me = bpy.data.meshes.new('badge'); n = 6; s = .06
    me.from_pydata([(s * (i / n - .5), 0, s * (j / n - .5)) for j in range(n + 1) for i in range(n + 1)], [], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)])
    badge = bpy.data.objects.new('badge', me); bpy.context.scene.collection.objects.link(badge)
    l.laid_on(badge, [body.mesh, vest], (20, l.level(body, 'chest')))
    L = l._Layers([body.mesh, vest], rig); worst = max(L.tree.find_nearest(v.co)[3] for v in badge.data.vertices)
    expect(worst < .002, f'the badge stands {worst * 1000:.1f} mm off')
    expect(any(x.type == 'ARMATURE' for x in badge.modifiers) and badge.vertex_groups, 'the badge does not move with the figure')


@case('the panels\' bones are keyed on a walk, and the figure exports')
def _():
    body, rig = figure(); shirt, shorts = worn(body); cloth = skirt_on(body, [shorts, shirt])
    walk = gait.walk(rig); frames = range(walk['start'], walk['end'] + 1); l.bake_swing(rig, frames)
    turned = []
    for fr in frames:
        bpy.context.scene.frame_set(fr); bpy.context.view_layer.update()
        turned.append(math.degrees(rig.pose.bones['skirt front L'].matrix_basis.to_quaternion().angle))
    expect(max(turned) - min(turned) > 5, f'the front panel moved only {max(turned) - min(turned):.1f}° in a walk')
    path = out('loose.glb'); m.export_gltf(path, rig)
    import rig_check
    got = rig_check.gltf_report(path); bad = [str(n) for n in got.get('notes', []) if n.severity == 'must fix']
    expect(not bad, f'the file: {bad}')
    from harness import gltf_json
    doc = gltf_json(path); names = [x.get('name', '') for x in doc['materials']]; bones = [x.get('name', '') for x in doc['nodes']]
    expect('skirt' in names and 'skirt inside' in names and 'skirt front L' in bones, f'in the file: {names}, {[b for b in bones if "skirt" in b]}')


main()
