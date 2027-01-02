"""A skeleton for a four-legged animal, its walk and its trot, and the checks that say whether a clip moves so.

    import motion as m, fourlegs as four
    rig = four.fit(body)                          # body: lowpoly.from_side_outline, whose obj['joints'] holds the rig points; else points={...}
    four.bind(body, rig)                          # motion.bind_auto, with each foot rigid on its last bone
    four.gait(rig, 'walk')                        # a clip 'walk', one cycle on the spot; travel=True walks off; 'trot' likewise
    notes = four.notes(rig, mesh=body)            # footfall order, ground share, sliding feet, a joint bent the wrong way, the elbow against the chest
    joints.check(rig, 1, 24)                      # every joint against joints.LIMITS_FOUR

The animal faces -Y, Z is up, and its left is +X, as everywhere in the kit. The rig takes the mesh's own place, turn and (even) scale, so it
may stand anywhere. Everything is worked out in the rig's own side plane. Sources and house values: research_notes/Four legs/note.md in the
repository; references/four-legs.md says what is measured and what is chosen.

points= (or over what the mesh brings): {'front.L': {'shoulder', 'elbow', 'wrist', 'paw', 'sole'}, 'hind.L': {'hip', 'knee', 'hock', 'paw',
'sole'}, 'spine': [...], 'neck': [...up to the nose], 'tail': [...from the tip]} in the mesh's own units. A hoof has cannon, fetlock, coronet
for paw; a whole foot has front {'shoulder', 'knee', 'ankle', 'sole'}. A right leg left out is the left one mirrored.
"""
import json, math, zlib
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'fourlegs.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Quaternion
import finding, motion
from finding import must, note, should

G = 9.81
PAIRS = ('front.L', 'front.R', 'hind.L', 'hind.R')
# stance of the foot: {end: (the rig points down the leg, the bones between them)}. The last bones, from `end unit`, stay as drawn while the foot stands.
CHAINS = {
    ('paw', 'front'): (('shoulder', 'elbow', 'wrist', 'paw', 'sole'), ('upper_arm', 'forearm', 'forefoot', 'front_toe')),
    ('paw', 'hind'): (('hip', 'knee', 'hock', 'paw', 'sole'), ('thigh', 'shin', 'hindfoot', 'hind_toe')),
    ('hoof', 'front'): (('shoulder', 'elbow', 'wrist', 'fetlock', 'coronet', 'sole'), ('upper_arm', 'forearm', 'forefoot', 'front_pastern', 'front_hoof')),
    ('hoof', 'hind'): (('hip', 'knee', 'hock', 'fetlock', 'coronet', 'sole'), ('thigh', 'shin', 'hindfoot', 'hind_pastern', 'hind_hoof')),
    ('flat', 'front'): (('shoulder', 'knee', 'ankle', 'sole'), ('upper_arm', 'forearm', 'front_foot')),
    ('flat', 'hind'): (('hip', 'knee', 'ankle', 'sole'), ('thigh', 'shin', 'hind_foot')),
}
# which way each joint folds, as the sign of the turn from the bone above to the bone below, seen with the head to the left (see _angle)
FOLDS = {'front': (-1, 1), 'hind': (1, -1)}      # (elbow, wrist), (knee, hock)
BEND = {'elbow': 25, 'knee': 12, 'hock': 12}      # degrees each is folded at least, as drawn: a straight leg cannot reach ahead and behind, nor say which way it folds. House
BLADE = .36         # length of the shoulder blade against upper arm and forearm together (about a quarter of the whole leg). BLADE_LEAN: its top lies back
BLADE_LEAN, BLADE_SHARE, BLADE_MOST = 27, .5, 25
SLIDE = .08      # hip heights the blade can slide down the ribs where the front leg is at the end of its reach. House      # degrees (Rigify's horse), the share of the leg's swing it takes (house), degrees each way at most
# footfall order as the share of the cycle at which each foot lands; share of the cycle it stands; speed as v*v/(g*hip height); stride in hip
# heights (the walk takes it from the body, so that the hind foot lands where the fore foot stood); lift of the foot in hip heights;
# folding of the wrist or hock in the swing, degrees (front, hind); rise and fall of shoulders and hips in hip heights, and the phase at which
# they are highest; nod of the neck and swing of the tail, degrees.
# [R] read in the source (research_notes/Four legs/note.md); [H] a house value, chosen here: tune it for the animal
GAITS = {
    'walk': {'phase': {'hind.L': 0, 'front.L': .25, 'hind.R': .5, 'front.R': .75},     # [R]
             'duty': .60,                    # [H] from measured dogs, .58 to .60
             'froude': .15,                  # speed [H]
             'stride': None,                 # [H] taken from the body, .9 to 1.2 hip heights
             'lift': .09, 'sharp': 2, 'fold': (45, 30), 'bob': (.018, .022), 'high': (.05, .30), 'nod': 4.5, 'tail': 5},       # all [H]
    'trot': {'phase': {'hind.L': 0, 'front.R': 0, 'hind.R': .5, 'front.L': .5},        # [R]
             'duty': .44,                    # [H] published: under half
             'froude': .70,                  # speed [H]
             'stride': 1.7,                  # [H]
             'lift': .13, 'sharp': 1,        # how the foot leaves and meets the floor: 1 at once, so that the air shows on whole frames [H]
             'air': True,                    # [R] a moment with every foot up in each half of the cycle
             'fold': (55, 40), 'bob': (.025, .025), 'high': (.47, .47), 'nod': 2.0, 'tail': 3},       # all [H]
}
FOLLOW = {'front': 1.0, 'hind': .9}      # how much of the leg's swing the long foot bone takes. House
SHOULDER, WRIST, HOCK = 154, 40, 48      # degrees: the shoulder opens and the wrist and hock fold no further than this, short of joints.LIMITS_FOUR
WRONG = {'elbow': 5, 'knee': 5, 'wrist': 28, 'hock': 10}      # degrees past straight that no leg goes. House; wrist and hock allow what a dog's do
TABLES = {'paw': 'dog'}      # the measured joint ranges that a stance has (joints.LIMITS_FOUR). A hoof and a whole foot have none
ROLL, ROLLS_FROM = 35, .55      # degrees the heel is up about the toe as a foot leaves the ground, and from which share of its stance on. House


# ------------------------------------------------------------------ the side plane: (y, z), head to the left
def _yz(v): return (v[1], v[2])
def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _add(a, b): return (a[0] + b[0], a[1] + b[1])
def _len(a): return math.hypot(*a)
def _dir(a): return math.atan2(a[1], a[0])
def _wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi
def _angle(a, b): return _wrap(_dir(b) - _dir(a))
def _turn(a, t): return (a[0] * math.cos(t) - a[1] * math.sin(t), a[0] * math.sin(t) + a[1] * math.cos(t))


# ------------------------------------------------------------------ the skeleton
def _point(p, what):
    try: v = Vector([float(c) for c in p])
    except (TypeError, ValueError): v = None
    if v is None or len(v) != 3 or not all(math.isfinite(c) for c in v): raise ValueError(f'fourlegs.fit: {what} is {p!r}: a point is (x, y, z), three numbers in the units of the mesh')
    return v


def _row(given, what):
    """A list of points, or lowpoly's {'00': point, '01': point}."""
    if given is None: return []
    if isinstance(given, dict): given = [given[k] for k in sorted(given)]
    return [_point(p, f'{what} {i}') for i, p in enumerate(given)]


def _legs(data):
    """{pair: (stance, [points])} for the four legs."""
    extra = [k for k in data if k.startswith(('front', 'hind')) and k not in PAIRS]
    if extra: raise ValueError(f'fourlegs.fit: {", ".join(extra)}: this fits two pairs of legs, front and hind. More pairs, and birds, are not fitted')
    out = {}
    for pair in PAIRS:
        end, side = pair.split('.'); got = data.get(pair); sign = 1 if side == 'L' else -1
        if got is None:
            other = data.get(f'{end}.{"R" if side == "L" else "L"}')
            if other is None: raise ValueError(f'fourlegs.fit: no rig points for the {end} legs. Give points={{"{end}.L": {{...}}, ...}}, or build the body with legs=[lp.leg(..), lp.leg(.., end="hind")]')
            got = {k: (-float(v[0]), v[1], v[2]) for k, v in other.items()}
        stance = 'hoof' if 'fetlock' in got else 'paw' if 'paw' in got else 'flat' if 'ankle' in got else None
        if stance is None: raise ValueError(f'fourlegs.fit: {pair} has the points {", ".join(got)}: this reads toes (paw), a hoof (fetlock, coronet) or a whole foot (ankle)')
        names = CHAINS[stance, end][0]; gone = [n for n in names if n not in got]
        if gone: raise ValueError(f'fourlegs.fit: {pair} lacks {", ".join(gone)}. A {stance} {end} leg needs {", ".join(names)}')
        pts = [_point(got[n], f'{pair} {n}') for n in names]
        for a, b, na, nb in zip(pts, pts[1:], names, names[1:]):
            if b.z >= a.z - 1e-9: raise ValueError(f'fourlegs.fit: {pair}: {nb} is not below {na}. The points go down the leg from the top to the sole')
        if sign * pts[-1].x <= 0: raise ValueError(f'fourlegs.fit: {pair} stands at x={pts[-1].x:.3g}. The head is at -Y, so the left legs (.L) are at +X and the right at -X')
        out[pair] = (stance, pts)
    return out


def _fold(pts, names, pair, said):
    """Make sure that knee, elbow and hock are folded the right way, by moving the joint a little in the side plane; refuse one that is folded the wrong way."""
    end = pair.split('.')[0]; leg = sum((b - a).length for a, b in zip(pts, pts[1:]))
    for k, i in enumerate((1, 2)):
        if i >= len(pts) - 1 or (names[i] in ('wrist', 'ankle', 'paw', 'fetlock')): continue
        way = FOLDS[end][k]; bent = lambda p: way * math.degrees(_angle(_sub(_yz(p), _yz(pts[i - 1])), _sub(_yz(pts[i + 1]), _yz(p))))
        now = bent(pts[i]); where = {'elbow': 'an elbow points back', 'knee': 'a knee points forward' if end == 'hind' else 'an elbow points back', 'hock': 'a hock points back'}[names[i]]
        if now < -15: raise ValueError(f'fourlegs.fit: {pair}: the {names[i]} is bent {-now:.0f} degrees the wrong way: {where}. On toes and hoof the joint that looks like a backward knee is the hock (the ankle); the knee sits high, by the flank')
        least = BEND[names[i] if names[i] != 'knee' or end == 'hind' else 'elbow']
        if now >= least: continue
        step = leg * .002; toward = 1.0 if bent(pts[i] + Vector((0, leg * .002, 0))) > now else -1.0
        p = pts[i].copy(); moved = 0.0
        while bent(p) < least and moved < .2 * leg: p.y += toward * step; moved += step
        said.append(f'{pair} {names[i]} was {now:.0f} degrees folded and is drawn {moved:.3g} further {"back" if toward > 0 else "forward"}')
        pts[i] = p


def _along(path, share):
    """The point this share of the way along a path of points."""
    L = [(b - a).length for a, b in zip(path, path[1:])]; want = share * sum(L)
    for a, b, l in zip(path, path[1:], L):
        if want <= l: return a.lerp(b, want / l if l else 0)
        want -= l
    return path[-1].copy()


def fit(mesh=None, points=None, name=None, quiet=False):
    """One skeleton for a four-legged mesh: root, hips, spine, chest, neck, head, tail, and per side a shoulder blade with the front leg and
    the hind leg, each with the bones of its stance (toes, hoof or whole foot). From mesh['joints'] (lowpoly.from_side_outline) or points=;
    points= also goes over single entries of the mesh's, such as 'tail'. The rig is placed as the mesh is. Bind with fourlegs.bind."""
    data = {}
    if mesh is not None and 'joints' in mesh: data = {k: (dict(v) if hasattr(v, 'keys') else list(v)) for k, v in mesh['joints'].items()}
    data.update(points or {})
    if not data: raise ValueError('fourlegs.fit: no rig points. Give a mesh that has obj["joints"] (lowpoly.from_side_outline), or points={...}')
    if mesh is not None:
        bpy.context.view_layer.update(); s = mesh.matrix_world.to_scale()
        if min(s) <= 0 or max(s) - min(s) > 1e-4 * max(s): raise ValueError(f'fourlegs.fit: {mesh.name} is scaled unevenly or mirrored ({s.x:.3g}, {s.y:.3g}, {s.z:.3g}). Apply the scale first (object.transform_apply), then fit')
    legs = _legs(data); floors = [p[-1].z for _, p in legs.values()]; floor = sum(floors) / 4
    tall = sum(legs[p][1][0].z for p in ('hind.L', 'hind.R')) / 2 - floor
    if tall <= 0: raise ValueError('fourlegs.fit: the hips are not above the soles')
    if max(floors) - min(floors) > .05 * tall: raise ValueError(f'fourlegs.fit: the soles are not level: they stand between z={min(floors):.3g} and {max(floors):.3g}. Stand the animal on all four feet')
    if sum(p[-1].y for k, (_, p) in legs.items() if k[0] == 'h') <= sum(p[-1].y for k, (_, p) in legs.items() if k[0] == 'f'): raise ValueError('fourlegs.fit: the hind feet stand ahead of the front feet, so the animal faces +Y. The head is at -Y: turn it round and apply the rotation')
    if mesh is not None and len(mesh.data.vertices):
        lo = [min(v.co[i] for v in mesh.data.vertices) for i in range(3)]; hi = [max(v.co[i] for v in mesh.data.vertices) for i in range(3)]
        for k, (_, pts) in legs.items():
            if any(not lo[i] - .15 * tall <= p[i] <= hi[i] + .15 * tall for p in pts for i in range(3)): raise ValueError(f'fourlegs.fit: the rig points of {k} lie outside {mesh.name}. They are in the mesh\'s own space: were the points moved or the mesh edited since it was built? Give points= anew')
    said = []
    for pair, (stance, pts) in legs.items(): _fold(pts, CHAINS[stance, pair.split('.')[0]][0], pair, said)
    centre = {k: _row(data.get(k), k) for k in ('spine', 'neck', 'tail')}
    for k, row in centre.items():
        for p in row:
            if abs(p.x) > .08 * tall: raise ValueError(f'fourlegs.fit: a point of the {k} stands at x={p.x:.3g}: the middle of the animal is x = 0')
            p.x = 0.0
    if not centre['neck']: raise ValueError('fourlegs.fit: no neck points. Give points={"neck": [..., the nose]}: the middle line from the shoulders to the tip of the nose')
    line = sorted(centre['tail'] + centre['spine'] + centre['neck'], key=lambda p: p.y)
    def middle(y, top):
        if not line: return Vector((0, y, top))
        if y <= line[0].y: return Vector((0, y, line[0].z))
        for a, b in zip(line, line[1:]):
            if y <= b.y: return a.lerp(b, (y - a.y) / (b.y - a.y or 1))
        return Vector((0, y, line[-1].z))
    mean = lambda end: (legs[f'{end}.L'][1][0] + legs[f'{end}.R'][1][0]) / 2
    H, S = (middle(mean(e).y, mean(e).z) for e in ('hind', 'front'))
    if H.y - S.y < .2 * tall: raise ValueError('fourlegs.fit: the shoulders and hips are at nearly the same place along the body: the front legs stand at -Y of the hind ones')
    bones = {'root': ((0, (H.y + S.y) / 2, floor), (0, (H.y + S.y) / 2 + .25 * tall, floor), None),
             'hips': (H, H.lerp(S, 1 / 3), 'root'), 'spine': (H.lerp(S, 1 / 3), H.lerp(S, 2 / 3), 'hips'), 'chest': (H.lerp(S, 2 / 3), S, 'spine')}
    head_way = [S] + [p for p in centre['neck'] if p.y < S.y - 1e-6 or p.z > S.z]
    if len(head_way) < 2: raise ValueError('fourlegs.fit: the neck points do not lead forward or up from the shoulders. The head is at -Y')
    J = _point(data['head'], 'head') if 'head' in data else _along(head_way, .55); J.x = 0
    bones['neck'] = (S, J, 'chest'); bones['head'] = (J, head_way[-1], 'neck')
    tail = centre['tail'][::-1]                                  # given from the tip to the hips
    if len(tail) == 1: tail = [H] + tail
    if len(tail) > 1 and sum((b - a).length for a, b in zip(tail, tail[1:])) > .1 * tall:
        cut = [_along(tail, i / 3) for i in range(4)]
        for i in range(3): bones[f'tail.{i + 1}'] = (cut[i], cut[i + 1], f'tail.{i}' if i else 'hips')
    chains = {}
    for pair, (stance, pts) in legs.items():
        end, side = pair.split('.'); names = [f'{n}.{side}' for n in CHAINS[stance, end][1]]; above = 'hips'
        if end == 'front':
            long = BLADE * ((pts[1] - pts[0]).length + (pts[2] - pts[1]).length); a = math.radians(BLADE_LEAN)
            top = pts[0] + Vector((-.3 * pts[0].x, long * math.sin(a), long * math.cos(a))); back = middle(top.y, S.z)
            if mesh is not None:                                  # the blade stays under the skin of the back
                over = [v.co.z for v in mesh.data.vertices if abs(v.co.y - top.y) < .12 * tall]
                if over and top.z > (back.z + max(over)) / 2: top.z = max((back.z + max(over)) / 2, pts[0].z + .5 * long)
            bones[f'shoulder.{side}'] = (top, pts[0], 'chest'); above = f'shoulder.{side}'
        for i, n in enumerate(names): bones[n] = (pts[i], pts[i + 1], above if not i else names[i - 1])
        sole = pts[-1]; toe = Vector((sole.x, sole.y, floor))       # the front edge of the foot: it stays planted as the heel comes up
        if mesh is not None:
            front = [v.co.y for v in mesh.data.vertices if v.co.z < floor + .04 * tall and abs(v.co.x - sole.x) < .15 * tall and abs(v.co.y - sole.y) < .25 * tall]
            if front: toe.y = min(sole.y, min(front))
        chains[pair] = {'stance': stance, 'table': TABLES.get(stance), 'bones': names, 'blade': f'shoulder.{side}' if end == 'front' else None, 'toe': list(toe)}
    rig = motion.rig(name or (f'{mesh.name}_rig' if mesh is not None else 'quadruped'), {k: (Vector(h), Vector(t), p) for k, (h, t, p) in bones.items()}, helpers=('root',))
    if mesh is not None: rig.matrix_world = mesh.matrix_world.copy(); bpy.context.view_layer.update()
    rig['fourlegs'] = json.dumps({'legs': chains, 'tall': tall, 'floor': floor})
    if not quiet: print(f'{rig.name}: {len(bones)} bones on {", ".join(sorted({c["stance"] for c in chains.values()}))} feet, hips {tall:.3g} high' + (': ' + '; '.join(said) if said else ''))
    return rig


def bind(mesh, rig, **auto):
    """motion.bind_auto(mesh, rig, **auto), and then each foot rigid on its last bone: smoothed weights reach down from the long bone above into a
    paw or hoof this short, and the standing sole then creeps over the ground."""
    info = _info(rig, 'bind'); motion.bind_auto(mesh, rig, **auto); M = rig.matrix_world.inverted() @ mesh.matrix_world; t, floor = info['tall'], info['floor']
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}; P = [M @ v.co for v in mesh.data.vertices]
    for c in info['legs'].values():
        last = rig.data.bones[c['bones'][-1]]; top = last.head_local.z - floor; sole = last.tail_local; toe = c['toe'][1]
        if c['stance'] == 'flat': top *= .6
        group = mesh.vertex_groups.get(last.name) or mesh.vertex_groups.new(name=last.name)
        for i, p in enumerate(P):
            if p.z - floor > 1.6 * top or abs(p.x - sole.x) > .16 * t or not toe - .04 * t <= p.y <= sole.y + .16 * t: continue
            share = 1 - _ease((p.z - floor - top) / (.6 * top))        # all of it up to the joint, fading out a little above
            old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names}
            for n, w in old.items():
                if n != last.name: mesh.vertex_groups[n].add([i], w * (1 - share), 'REPLACE') if w * (1 - share) > .0005 else mesh.vertex_groups[n].remove([i])
            group.add([i], old.get(last.name, 0) * (1 - share) + share, 'REPLACE')
    _trunk_keeps_its_skin(mesh, rig, info, P)
    return mesh


def _off_leg(rig, info, pair, p):
    """0 where a point of the skin (in the rig's space) may follow this leg, up to 1 where it is trunk: behind the line from the elbow up to the
    top of the shoulder blade, and ahead of the shoulder, for a front leg; ahead of the line from the knee up to the hip for a hind leg. House."""
    c = info['legs'][pair]; B = rig.data.bones; t = info['tall']; low = B[c['bones'][1]].head_local
    high = B[c['blade']].head_local if c['blade'] else B[c['bones'][0]].head_local
    if p.z < low.z - .05 * t: return 0.0                                 # below the elbow or knee there is only leg
    line = low.y + (high.y - low.y) * max(0.0, min(1.0, (p.z - low.z) / ((high.z - low.z) or 1)))
    if pair.startswith('hind'): return _ease((line - p.y - .12 * t) / (.14 * t))          # the front of the thigh stays with the leg
    ahead = B[c['bones'][0]].head_local.y - .14 * t
    return max(_ease((p.y - line - .02 * t) / (.12 * t)), _ease((ahead - p.y) / (.12 * t)))


def _trunk_keeps_its_skin(mesh, rig, info, P):
    """Smoothed weights of the long leg bones run along the belly and up the neck, and the leg then pulls them. Give that share to the trunk."""
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}; trunk = ('hips', 'spine', 'chest', 'neck')
    of = {n: pair for pair, c in info['legs'].items() for n in c['bones'] + ([c['blade']] if c['blade'] else [])}
    mid = {n: (rig.data.bones[n].head_local.y + rig.data.bones[n].tail_local.y) / 2 for n in trunk}
    for i, p in enumerate(P):
        old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names and g.weight > 0}; freed = 0.0
        for n, w in old.items():
            if n not in of: continue
            share = _off_leg(rig, info, of[n], p)
            if share <= 0: continue
            freed += w * share
            if w * (1 - share) > .0005: mesh.vertex_groups[n].add([i], w * (1 - share), 'REPLACE')
            else: mesh.vertex_groups[n].remove([i])
        if freed <= 0: continue
        got = {n: old[n] for n in trunk if n in old} or {min(trunk, key=lambda n: abs(mid[n] - p.y)): 1.0}; all_ = sum(got.values())
        for n, w in got.items():
            group = mesh.vertex_groups.get(n) or mesh.vertex_groups.new(name=n)
            group.add([i], old.get(n, 0) + freed * w / all_, 'REPLACE')


def _pulled(rig, info, mesh):
    """Trunk skin that a leg moves."""
    M = rig.matrix_world.inverted() @ mesh.matrix_world; names = {g.index: g.name for g in mesh.vertex_groups}; notes = []
    for end in ('front', 'hind'):
        pairs = [p for p in PAIRS if p.startswith(end)]
        own = {n: p for p in pairs for n in info['legs'][p]['bones'] + ([info['legs'][p]['blade']] if info['legs'][p]['blade'] else [])}; bad = 0
        for v in mesh.data.vertices:
            p = M @ v.co
            if sum(g.weight for g in v.groups if names[g.group] in own and _off_leg(rig, info, own[names[g.group]], p) >= 1) > .1: bad += 1
        if bad: notes.append(should(f'the {end} legs move {bad} points of the {"belly or neck" if end == "front" else "belly and flank"} of {mesh.name}', 'Bind with fourlegs.bind, or take the leg groups off those points and give them to the trunk', check='fourlegs.notes'))
    return notes


def _info(rig, what):
    if rig is None or getattr(rig, 'type', None) != 'ARMATURE' or 'fourlegs' not in rig: raise ValueError(f'{what}: {getattr(rig, "name", rig)} is not a skeleton made by fourlegs.fit')
    info = json.loads(rig['fourlegs']); need = ['root', 'hips', 'spine', 'chest', 'neck', 'head'] + [n for c in info['legs'].values() for n in c['bones'] + ([c['blade']] if c['blade'] else [])]
    gone = [n for n in need if n not in rig.data.bones]
    if gone: raise ValueError(f'{what}: {rig.name} no longer has the bones {", ".join(gone[:4])}. Renamed or removed bones cannot be moved: fit the skeleton again')
    return info


# ------------------------------------------------------------------ the gaits
def _ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _bump(u): return math.sin(math.pi * max(0.0, min(1.0, u))) ** 2


def _whole(spec, n):
    """For a gait with a moment in the air: the table's shares on whole frames of a cycle of n. Each foot lands on a frame, stands on its share
    of the frames rounded down, and never on so many that a half of the cycle has no frame with every foot up. The trunk is highest there."""
    if not spec.get('air'): return spec
    at = {p: int(v * n + .5) % n for p, v in spec['phase'].items()}; half = n // 2
    k = max(2, min(int(spec['duty'] * n + 1e-9), half - 1)); top = (k - 1 + max(at.values())) / 2 / n
    return dict(spec, phase={p: i / n for p, i in at.items()}, duty=(k - 1) / n, share=k / n, high=(top, top))


class _Body:
    """The rest pose in the side plane, and the pose at any share of the cycle."""
    def __init__(self, rig, info, spec, stride):
        B = rig.data.bones; self.rig, self.info, self.spec, self.stride = rig, info, spec, stride; self.tall = info['tall']
        self.H = _yz(B['hips'].head_local); self.legs = {}
        for pair, c in info['legs'].items():
            end = pair.split('.')[0]; names = c['bones']; P = [_yz(B[n].head_local) for n in names] + [_yz(B[names[-1]].tail_local)]
            unit = 3 if c['stance'] != 'flat' else 2                   # the joint from which the foot stays as drawn while it stands
            self.legs[pair] = {'end': end, 'P': P, 'unit': unit, 'B': _yz(B[c['blade']].head_local) if c['blade'] else None,
                               'toe': _yz(c['toe']), 'L1': _len(_sub(P[1], P[0])), 'L2': _len(_sub(P[2], P[1])), 'knee': FOLDS[end][0]}
        self.drop = {'front': 0.0, 'hind': 0.0}
        self.S = sum(self.legs[p]['P'][0][0] for p in ('front.L', 'front.R')) / 2; self.long = self.H[0] - self.S

    def body(self, f):
        """(the pitch of the trunk, how the hips move) at share f of the cycle."""
        s, t = self.spec, self.tall
        rise = [s['bob'][i] * t * math.cos(4 * math.pi * (f - s['high'][i])) - self.drop[e] for i, e in enumerate(('front', 'hind'))]
        pitch = -math.asin(max(-.5, min(.5, (rise[0] - rise[1]) / self.long)))
        return pitch, (0.0, rise[1])

    def carried(self, p, pitch, move):
        """Where a point of the trunk at rest is now."""
        return _add(_add(self.H, move), _turn(_sub(p, self.H), pitch))

    def foot(self, pair, f):
        """(where the toe of the foot is, how far the heel is up about it in radians, how far through the swing it folds), against the body that
        stays in place."""
        s, g = self.spec, self.legs[pair]; duty, D = s['duty'], self.stride * s['duty']
        u = (f - s['phase'][pair]) % 1.0; rest = g['toe']; up = math.radians(ROLL)
        if u <= duty + 1e-9: return (rest[0] + D * (u / duty - .5), rest[1]), up * _ease((u / duty - ROLLS_FROM) / (1 - ROLLS_FROM)), 0.0      # stands: the toe goes back at exactly the ground's speed
        w = (u - duty) / (1 - duty); v = self.stride * (1 - duty); a, b = rest[0] + D / 2, rest[0] - D / 2
        y = a * (1 + 2 * w) * (1 - w) ** 2 + b * w * w * (3 - 2 * w) + v * w * (1 - w) ** 2 + v * w * w * (w - 1)      # leaves and lands with the ground's speed
        return (y, rest[1] + s['lift'] * self.tall * math.sin(math.pi * max(0.0, min(1.0, w ** .85))) ** s['sharp']), up * (1 - _ease(w / .7)), _bump(w ** .75)

    def leg(self, pair, f):
        """The turns of one leg about the side axis: (blade, [bone turns], how far the wanted place lies beyond the leg, (top, wrist, reach, how far the blade slid))."""
        g = self.legs[pair]; P, k = g['P'], g['unit']; end = g['end']; pitch, move = self.body(f); tip, roll, folding = self.foot(pair, f)
        top = self.carried(P[0], pitch, move); E_rest, T_rest = P[k], g['toe']
        E0 = _add(tip, _sub(E_rest, T_rest)); swing = _angle(_sub(E_rest, P[0]), _sub(E0, top)); blade = 0.0
        if g['B'] is not None:
            blade = max(-math.radians(BLADE_MOST), min(math.radians(BLADE_MOST), BLADE_SHARE * swing))
            pivot = self.carried(g['B'], pitch, move); top = _add(pivot, _turn(_sub(top, pivot), blade))
        bend = math.radians(self.spec['fold'][0 if end == 'front' else 1]) * folding
        away = FOLDS[end][1]                                          # the wrist and the hock fold their own way
        turn_end = roll + bend * (.6 if k == 3 else .3)              # the toe points down and back as the foot leaves
        E = _add(tip, _turn(_sub(E_rest, T_rest), turn_end))
        L1, L2 = g['L1'], g['L2']
        most = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(8))); least = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(120)))
        third = _dir(_sub(P[3], P[2])) + FOLLOW[end] * swing + away * bend if k == 3 else None; slid = 0.0
        for _ in range(8):                                           # the blade and the long foot bone give way before a joint leaves its range
            if g['B'] is not None: pivot = self.carried(g['B'], pitch, move); top = _add(pivot, _turn(_sub(self.carried(P[0], pitch, move), pivot), blade))
            W = _sub(E, _turn((_len(_sub(P[3], P[2])), 0), third)) if k == 3 else E
            if g['B'] is not None:                                   # the blade slides down the ribs before the leg is asked too much
                over = most * most - (top[0] - W[0]) ** 2; slid = max(0.0, min(SLIDE * self.tall, top[1] - W[1] - math.sqrt(over) if over > 0 else SLIDE * self.tall)); top = (top[0], top[1] - slid)
            d = _sub(W, top); short = _len(d) - most; far = max(least, min(most, _len(d)))
            a1 = _dir(d) - g['knee'] * math.acos(max(-1, min(1, (L1 * L1 + far * far - L2 * L2) / (2 * L1 * far))))
            joint = _add(top, _turn((L1, 0), a1)); a2 = _dir(_sub(_add(top, _turn((far, 0), _dir(d))), joint))
            wrong = 0.0
            if g['B'] is not None:                                   # the shoulder never opens past SHOULDER: the blade turns with the arm instead
                wrong = math.radians(180 - SHOULDER) - _wrap(a1 - _dir(_sub(P[0], g['B'])) - blade - pitch)
                if wrong > 1e-4: blade = max(-math.radians(BLADE_MOST + 15), blade - wrong)
            fold = away * _wrap(third - a2) - math.radians(180 - (WRIST if end == 'front' else HOCK)) if k == 3 else -1.0
            if fold > 1e-4: third -= away * fold
            if wrong <= 1e-4 and fold <= 1e-4: break
        turns = [_wrap(a1 - _dir(_sub(P[1], P[0]))), _wrap(a2 - _dir(_sub(P[2], P[1])))]
        if k == 3: turns.append(_wrap(third - _dir(_sub(P[3], P[2]))))
        turns += [turn_end] * (len(P) - 1 - k)
        return blade + pitch, turns, short, (top, W, most, slid)

    def settle(self, steps):
        """Lower the trunk as far as the legs need, front and hind, so that none is asked to reach further than it can without its knee locking."""
        for _ in range(6):
            need = {'front': 0.0, 'hind': 0.0}
            for i in range(steps):
                for pair, g in self.legs.items():
                    _, _, short, (top, W, most, _) = self.leg(pair, i / steps)
                    if short > 1e-7:
                        over = most * most - (top[0] - W[0]) ** 2
                        need[g['end']] = max(need[g['end']], top[1] - W[1] - math.sqrt(over) if over > 0 else math.inf)
            if max(need.values()) <= 1e-6 * self.tall: return True
            if not all(math.isfinite(x) for x in need.values()) or max(self.drop[e] + need[e] for e in need) > .25 * self.tall: return False
            for e in need: self.drop[e] += need[e] * 1.02
        return False


def _number(value, what, low=0.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= low: raise ValueError(f'gait: {what}={value!r}: a number above {low:g}')
    return float(value)


def _real(rig): return rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1)


def _stride(body_rig, info, spec):
    """Metres of the rig a cycle: the table's, or for the walk the one at which the hind foot lands where the fore foot of its side stood."""
    t = info['tall']
    if spec['stride'] is not None: return spec['stride'] * t
    B = body_rig.data.bones; y = lambda end: sum(B[c['bones'][-1]].tail_local.y for p, c in info['legs'].items() if p.startswith(end)) / 2
    return max(.9 * t, min(1.2 * t, (y('hind') - y('front')) / .75))


def _curves(rig, act):
    ad = rig.animation_data
    return [(bag, c) for layer in act.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves if c.data_path.startswith('pose.bones')]


def _print(rig, act):
    return zlib.crc32(json.dumps(sorted((c.data_path, c.array_index, [round(float(v), 3) for k in c.keyframe_points for v in k.co]) for _, c in _curves(rig, act))).encode()) & 0x7fffffff


def gait(rig, kind='walk', start=1, travel=False, speed=None, stride=None, name=None):
    """Key one cycle of a walk or a trot as the clip `name` (the gait's own name). speed in metres a second and stride in metres (left out: from
    the height of the hips, so a small animal steps faster). travel=False keeps it on the spot, for an engine that moves it at
    act['speed']; travel=True moves the bone `root`. Every frame is keyed without IK. Returns {'clip', 'frames', 'speed', 'stride'}."""
    info = _info(rig, 'gait')
    if kind not in GAITS: raise ValueError(f'gait: {kind!r} is not known. There are {", ".join(GAITS)}; canter, gallop and bound are not built yet')
    spec = GAITS[kind]; name = name or kind
    if isinstance(start, bool) or not isinstance(start, int): raise ValueError(f'gait: start={start!r}: a whole frame')
    if rig.mode != 'OBJECT': raise ValueError(f'gait: {rig.name} is in {rig.mode.lower()} mode. Leave it first')
    held = [f'{p.name} ({c.type})' for p in rig.pose.bones for c in p.constraints if not c.mute and c.influence > 0]
    if held or rig.data.pose_position != 'POSE': raise ValueError(f'gait: {", ".join(held[:3]) or "the rig shows its rest position"}: the keys would not be what shows. Remove the constraints or set pose position first')
    real = _real(rig); sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; tall = info['tall']
    long = _number(stride, 'stride') / real if stride is not None else _stride(rig, info, spec)
    fast = _number(speed, 'speed') if speed is not None else math.sqrt(spec['froude'] * G * tall * real)
    frames = max(1, round(long * real / fast * fps))
    if frames < 8: raise ValueError(f'gait: a {kind} at {fast:.2f} m/s is {frames} frames a cycle at {fps:g} frames a second, too few to show the legs. Animate at {math.ceil(8 * fast / (long * real))} frames a second or more, or give a lower speed=')
    old = next((a for a in motion._clips(rig) if a.name == name), None)
    if old:
        keys = _curves(rig, old)
        if keys and 'fourlegs' not in old: raise ValueError(f'gait: {rig.name} already has a clip called {name} that was not made by fourlegs.gait. Nothing was keyed. Give this one a name: gait(..., name="...")')
        if keys and old.get('keyed') != _print(rig, old): raise ValueError(f'gait: the clip {name} was changed by hand after it was made here. Nothing was keyed. Give the new one a name, or remove the old one: bpy.data.actions.remove(bpy.data.actions["{name}"])')
    spec = _whole(spec, frames); body = _Body(rig, info, spec, long)
    if not body.settle(max(frames, 48)): raise ValueError(f'gait: the legs cannot reach a stride of {long * real:.2f} m without sinking a quarter of the height of the hips. Give a shorter stride=')
    rows, hips, slides = {}, {}, {}
    for i in range(frames + 1):
        f = (i % frames) / frames; pitch, move = body.body(f); Q = lambda a: Quaternion((1, 0, 0), a); turns = {n: Q(pitch) for n in ('hips', 'spine', 'chest')}
        for pair, c in info['legs'].items():
            blade, chain, _, (_, _, _, slid) = body.leg(pair, f)
            if c['blade']: turns[c['blade']] = Q(blade); slides.setdefault(c['blade'], {})[start + i] = Q(-pitch) @ Vector((0, 0, -slid))
            turns.update({n: Q(a) for n, a in zip(c['bones'], chain)})
        nod = math.radians(spec['nod']) * math.cos(4 * math.pi * (f - spec['high'][0] - .05))
        turns['neck'] = Q(pitch * .5 - nod); turns['head'] = Q(pitch * .5 - nod * .7)        # up with the shoulders, a little late
        tails = sorted(n for n in rig.data.bones.keys() if n.startswith('tail.'))
        for k, n in enumerate(tails):
            late = f - .08 * (k + 1)
            turns[n] = Quaternion((0, 0, 1), math.radians(spec['tail'] * (k + 1) / 2) * math.sin(2 * math.pi * (late - .3))) @ Q(pitch - math.radians(spec['tail'] * .6) * math.cos(4 * math.pi * (late - spec['high'][1])))
        rows[start + i] = turns; hips[start + i] = Vector((0, move[0], move[1]))
    if old:
        for bag, c in _curves(rig, old): bag.fcurves.remove(c)
        if 'fourlegs' in old: del old['fourlegs']
    act = motion.clip(rig, name); motion._rest(rig)
    rest = {b.name: b.matrix_local.to_quaternion() for b in rig.data.bones}
    for n in rows[start]:
        parent = rig.data.bones[n].parent; pb = rig.pose.bones[n]; pb.rotation_mode = 'QUATERNION'; before = None
        for frame, turns in rows.items():
            above = turns.get(parent.name, Quaternion()) if parent else Quaternion()
            q = rest[n].inverted() @ above.inverted() @ turns[n] @ rest[n]
            if before is not None and q.dot(before) < 0: q.negate()
            before = q; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=frame)
    for frame, move in hips.items():
        rig.pose.bones['hips'].location = rest['hips'].inverted() @ move; rig.pose.bones['hips'].keyframe_insert('location', frame=frame)
    for n, row in slides.items():
        for frame, move in row.items():
            rig.pose.bones[n].location = rest[n].inverted() @ move; rig.pose.bones[n].keyframe_insert('location', frame=frame)
    if travel:
        for i, frame in enumerate(rows):
            rig.pose.bones['root'].location = rest['root'].inverted() @ Vector((0, -long * i / frames, 0)); rig.pose.bones['root'].keyframe_insert('location', frame=frame)
    else: rig.pose.bones['root'].location = (0, 0, 0)
    for _, c in _curves(rig, act):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'          # every frame has its key: nothing is left to guess between two
        c.update()
    got = {'clip': act.name, 'gait': kind, 'start': start, 'frames': frames, 'stride': long * real, 'speed': long * real * fps / frames, 'travel': bool(travel), 'duty': spec.get('share', spec['duty'])}
    act['fourlegs'] = json.dumps(got); act['speed'] = got['speed']; act['stride'] = got['stride']; act['keyed'] = _print(rig, act)
    sc.frame_set(sc.frame_current)
    return got


# ------------------------------------------------------------------ angles and checks, all from the skeleton as it stands
def angles(rig):
    """{(joint, '.L'): degrees between the two bones, 180 straight, over 180 bent past straight} of the pose that stands now; the hip against a
    pelvis line that falls 30 degrees to the rear of the hips bone (house, the goniometry measures it against the pelvis)."""
    info = _info(rig, 'angles'); motion._posed(rig); B = rig.pose.bones; way = lambda n: _sub(_yz(B[n].tail), _yz(B[n].head)); out = {}
    for pair, c in info['legs'].items():
        end, side = pair.split('.'); side = '.' + side; n = c['bones']; folds = FOLDS[end]
        pairs = [('elbow' if end == 'front' else 'knee', n[0], n[1], folds[0])]
        if c['stance'] != 'flat': pairs.append(('wrist' if end == 'front' else 'hock', n[1], n[2], folds[1]))
        if c['blade']: pairs.append(('shoulder', c['blade'], n[0], -folds[0]))
        for joint, a, b, sign in pairs: out[joint, side] = 180 - sign * math.degrees(_angle(way(a), way(b)))
        if end == 'hind':
            hips = rig.data.bones['hips']; turned = _angle(_yz(hips.tail_local - hips.head_local), way('hips'))
            cranial = math.radians(150) + turned
            out['hip', side] = math.degrees((_dir(way(n[0])) - cranial) % (2 * math.pi))
    return out


def off_plane(rig):
    """{bone: degrees} by which each leg bone has left the side plane it was drawn in (seen against the trunk)."""
    info = _info(rig, 'off_plane'); B = rig.pose.bones; out = {}
    trunk = B['hips'].matrix.to_quaternion() @ rig.data.bones['hips'].matrix_local.to_quaternion().inverted()
    for c in info['legs'].values():
        for n in c['bones']:
            now = trunk.inverted() @ (B[n].tail - B[n].head).normalized(); rest = (rig.data.bones[n].tail_local - rig.data.bones[n].head_local).normalized()
            out[n] = abs(math.degrees(math.asin(max(-1, min(1, now.x))) - math.asin(max(-1, min(1, rest.x)))))
    return out


def _film(rig, info, start, end):
    """Per frame: where the toe of each foot is (rig space), the angles, what left the side plane."""
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; out = []
    try:
        for f in [None] if start is None else range(start, end + 1):
            if f is None: bpy.context.view_layer.update()
            else: sc.frame_set(f)
            feet = {}
            for pair, c in info['legs'].items():
                n = c['bones'][-1]; feet[pair] = rig.pose.bones[n].matrix @ rig.data.bones[n].matrix_local.inverted() @ Vector(c['toe'])
            out.append((feet, angles(rig), off_plane(rig)))
    finally:
        if start is not None: sc.frame_set(now[0], subframe=now[1])
    return out


def _mark(rig):
    ad = rig.animation_data; act = ad.action if ad else None
    return act, (json.loads(act['fourlegs']) if act and 'fourlegs' in act else None)


def _leg(info, joint, side):
    """The leg a joint belongs to, as fit wrote it down."""
    return info['legs'][('front' if joint in ('shoulder', 'elbow', 'wrist') else 'hind') + side]


def _wrong_way(frames, film, info):
    notes = []
    for joint, side in [(j, s) for j in ('elbow', 'knee', 'wrist', 'hock') for s in ('.L', '.R')]:
        worst = max(((a[joint, side] - 180, f) for f, (_, a, _) in zip(frames, film) if (joint, side) in a), default=(0, None))
        if worst[0] > WRONG[joint]:
            at = '' if worst[1] is None else f' at frame {worst[1]}'; who = f'the {joint} on the {"left" if side == ".L" else "right"}'
            sure = _leg(info, joint, side).get('table'); notes.append((must if sure else should)(f'{who} bends {worst[0]:.0f} degrees the wrong way{at}', {'elbow': 'An elbow points back', 'knee': 'A knee points forward; the backward joint lower down is the hock', 'wrist': 'A wrist folds the paw back', 'hock': 'A hock points back'}[joint], object=side, check='fourlegs.notes'))
    return notes


def _elbows(rig, info, mesh):
    """The elbow against the underside of the chest, as drawn: it belongs at the bottom of it or a little under."""
    if mesh is None: return []
    M = rig.matrix_world.inverted() @ mesh.matrix_world; P = [M @ v.co for v in mesh.data.vertices]; t = info['tall']; notes = []
    for pair, c in info['legs'].items():
        if not pair.startswith('front'): continue
        e = rig.data.bones[c['bones'][1]].head_local
        under = [p.z for p in P if abs(p.y - e.y) < .15 * t and abs(p.x) < .4 * abs(e.x)]
        if not under: continue
        gap = (e.z - min(under)) / t; side = 'left' if pair.endswith('L') else 'right'
        if gap > .10: notes.append(should(f'the {side} elbow sits {gap * t * _real(rig) * 100:.1f} cm up inside the chest', 'Draw the elbow at the bottom of the chest: higher, the upper arm is lost in the body and the leg swings from nowhere', check='fourlegs.notes'))
        if gap < -.35: notes.append(should(f'the {side} elbow hangs {-gap * t * _real(rig) * 100:.1f} cm under the chest', 'Draw the elbow at the bottom of the chest: lower, the front leg reads as a stilt with its knee in the middle', check='fourlegs.notes'))
    return notes


def _contacts(Y, Z, floor, tall, ground):
    """Which frames of a foot stand: low, and moving with the ground (the speed it has under the body, or none)."""
    n = len(Y); low = [z < floor + .008 * tall for z in Z]; out = []
    for i in range(n):
        v = [Y[j + 1] - Y[j] for j in (i - 1, i) if 0 <= j < n - 1 and low[j] and low[j + 1]]
        out.append(low[i] and bool(v) and min(abs(x - ground) for x in v) < max(.5 * abs(ground), .02 * tall))
    return out


def _gait_notes(rig, info, film, frames, kind, travels):
    t = info['tall']; floor = info['floor']; notes = []; real = _real(rig)
    Y = {p: [f[0][p].y for f in film] for p in PAIRS}; Z = {p: [f[0][p].z for f in film] for p in PAIRS}
    n = len(film) - 1                                                # the last frame is the first again
    steps = sorted(Y[p][i + 1] - Y[p][i] for p in PAIRS for i in range(n) if Z[p][i] < floor + .008 * t and Z[p][i + 1] < floor + .008 * t)
    if not steps: return [must(f'no foot stays on the ground for two frames together in the {kind}', 'The feet must touch the floor: stand the soles on it', check='fourlegs.notes')]
    ground = 0.0 if travels else steps[len(steps) // 2]
    stand = {p: _contacts(Y[p], Z[p], floor, t, ground)[:n] for p in PAIRS}
    under = min(min(Z[p]) for p in PAIRS) - floor
    if under < -.02 * t: notes.append(must(f'a foot goes {-under * real * 100:.1f} cm under the floor', 'Lift it, or lower the floor to the soles', check='fourlegs.notes'))
    lands, share = {}, {}
    for p in PAIRS:
        S = stand[p]; share[p] = sum(S) / n; starts = [i for i in range(n) if S[i] and not S[i - 1]]
        if len(starts) != 1: notes.append(must(f'the {p} foot lands {len(starts)} times in one cycle of the {kind}', 'Each foot lands once, stands, and swings once', check='fourlegs.notes'))
        else:
            i = starts[0]; lands[p] = i / n
        worst, i = 0.0, 0
        while i < n:                                                 # each contact: how far the foot strays from going with the ground
            if S[i]:
                j = i
                while j + 1 < n and S[j + 1]: j += 1
                k = max(1, (j - i + 1) // 6)                         # a foot that is just landing or leaving is low but has not stood yet, or no more;
                a, b = (i + k, j - k) if j - i >= 2 * k + 1 else (i, j)          # the share holds at any frame rate
                off = [Y[p][k] - ground * (k - i) for k in range(a, b + 1)]
                worst = max(worst, max(off) - min(off)); i = j + 1
            else: i += 1
        if worst > .03 * t: notes.append(should(f'the standing {p} foot slides {worst * real * 100:.1f} cm against the ground in one contact of the {kind}', 'A standing foot goes back at the speed of the ground, or stays put where the body travels', check='fourlegs.notes'))
    want = GAITS[kind]
    if len(lands) == 4:
        off = {p: ((lands[p] - lands['hind.L']) - (want['phase'][p] - want['phase']['hind.L']) + .5) % 1 - .5 for p in PAIRS}
        if max(map(abs, off.values())) > max(.09, 1.6 / n):
            order = ', '.join(f'{p} {(lands[p] - lands["hind.L"]) % 1:.2f}' for p in PAIRS if p != 'hind.L')
            notes.append(must(f'the feet do not land as in a {kind}: after the left hind foot they come at {order} of the cycle', 'A walk is left hind, left front, right hind, right front, a quarter apart; a trot moves the diagonal pairs together', check='fourlegs.notes'))
    mean = sum(share.values()) / 4
    if kind == 'trot' and all(any(stand[p][i] for p in PAIRS) for i in range(n)): notes.append(should('no frame of the trot has every foot off the ground', 'In a trot there is a short moment in the air after each diagonal pair: let each foot stand under half the cycle', check='fourlegs.notes'))
    if kind == 'walk' and mean < .5: notes.append(should(f'each foot stands {mean:.0%} of the walk', 'In a walk a foot stands more than half the cycle; under that it reads as running', check='fourlegs.notes'))
    if kind == 'trot' and mean > .55: notes.append(should(f'each foot stands {mean:.0%} of the trot', 'In a trot a foot stands under half the cycle; over that it reads as a walk', check='fourlegs.notes'))
    return notes


def notes(rig, kind=None, start=None, end=None, mesh=None, quiet=False):
    """What is wrong with the skeleton and with its clip, measured as it stands on every frame: joints bent the wrong way, the elbow against the
    chest (with mesh=), and for a gait the footfall order, ground share, sliding and sunk feet. kind: 'walk' or 'trot'; left out, the clip's
    own mark. A clip without one is judged for its gait only when kind= is given. start and end: one whole cycle, the first frame again at the end."""
    info = _info(rig, 'notes'); act, mark = _mark(rig)
    kind = kind or (mark or {}).get('gait')
    if kind is not None and kind not in GAITS: raise ValueError(f'notes: kind={kind!r}: one of {", ".join(GAITS)}')
    if start is None and mark: start, end = mark['start'], mark['start'] + mark['frames']
    elif start is None and act and len(act.layers): start, end = (round(x) for x in act.frame_range)
    frames = [None] if start is None else list(range(start, end + 1)); film = _film(rig, info, start, end)
    found = _wrong_way(frames, film, info) + _elbows(rig, info, mesh) + (_pulled(rig, info, mesh) if mesh is not None else [])
    if kind and len(film) > 2:
        root = rig.animation_data and act and any(c.data_path == 'pose.bones["root"].location' and max(k.co[1] for k in c.keyframe_points) - min(k.co[1] for k in c.keyframe_points) > 1e-6 for _, c in _curves(rig, act))
        found += _gait_notes(rig, info, film, frames, kind, bool(root))
    said = f'{rig.name}: joints fold the right way' + (f', and the {kind} lands its feet in order, on the ground, without sliding' if kind else '; no gait was looked at')
    return finding.done(found, rig.name, 'fourlegs.notes', quiet, said)
