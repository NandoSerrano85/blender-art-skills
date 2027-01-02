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
BLADE = .36         # length of the shoulder blade against upper arm and forearm together (about a quarter of the whole leg). House
BLADE_LEAN, BLADE_SHARE, BLADE_MOST = 27, .5, 25      # degrees its top lies back (Rigify's horse), the share of the leg's swing it takes (house), degrees each way at most
SLIDE = .10      # hip heights the blade can slide down the ribs as the front leg nears the end of its reach. House
STRAIGHT, EASE = 14, 26      # degrees of bend: no elbow or knee is opened further than STRAIGHT. The chest sits so low that the elbow is bent EASE or
                             # more as the foot passes under the shoulder; where the foot is further out the blade gives way, softly. House
# footfall order as the share of the cycle at which each foot lands; share of the cycle it stands; speed as v*v/(g*hip height); stride in hip
# heights (left None, the walk takes it from the body, so that the hind foot lands where the fore foot stood); lift of the foot in hip heights;
# folding of the wrist or hock in the swing, degrees (front, hind); rise and fall of shoulders and hips in hip heights, and the phase at which
# they are highest; nod of the neck and swing of the tail, degrees; and what the trunk does to the sides: sway toward the standing side in hip
# heights, drop of the hip on the free side and bend of the back between hips and chest in degrees (gait(..., sway=0, drop=0, flex=0) turns them off).
# [R] read in the source (research_notes/Four legs/note.md); [H] a house value, chosen here: tune it for the animal
GAITS = {
    'walk': {'phase': {'hind.L': 0, 'front.L': .25, 'hind.R': .5, 'front.R': .75},     # [R]
             'duty': .60,                    # [H] from measured dogs, .58 to .60
             'froude': .15,                  # speed [H]
             'stride': None,                 # [H] taken from the body, .9 to LONGEST hip heights
             'lift': .09, 'sharp': 1.3, 'fold': (45, 30), 'bob': (.025, .035), 'high': (.05, .18), 'nod': 4.5, 'tail': 5,   # all [H], bob near a horse's
             'sway': .018, 'drop': 3.0, 'flex': 2.0},                                  # [H] no source gave a size
    'trot': {'phase': {'hind.L': 0, 'front.R': 0, 'hind.R': .5, 'front.L': .5},        # [R]
             'duty': .44,                    # [H] published: under half
             'froude': .70,                  # speed [H]
             'stride': 1.7,                  # [H]
             'lift': .13, 'sharp': 1,        # how the foot leaves and meets the floor: 1 at once, so that the air shows on whole frames [H]
             'air': True,                    # [R] a moment with every foot up in each half of the cycle
             'fold': (55, 40), 'bob': (.030, .030), 'high': (.47, .47), 'nod': 2.0, 'tail': 3,                             # all [H]
             'sway': .006, 'drop': 1.0, 'flex': 1.0},                                  # [H]
}
HOOFED = {'walk': {'froude': .136, 'near': (.98, 1.2, 1.11)}}      # a walk on four hoofs; where the body's own stride is near a horse's (between the first two),
#                the horse's 1.11 hip heights: 1.57 m at 1.37 m/s of a horse 1.41 m at the hips (Clayton 1995, seen in a search only)
FOLLOW = {'front': 1.0, 'hind': .9}      # how much of the leg's swing the long foot bone takes. House
SHOULDER, WRIST, HOCK = 154, 40, 48      # degrees: the shoulder opens and the wrist and hock fold no further than this, short of joints.LIMITS_FOUR
WRONG = {'elbow': 5, 'knee': 5, 'wrist': 28, 'hock': 10}      # degrees past straight that no leg goes. House; wrist and hock allow what a dog's do
TABLES = {'paw': 'dog'}      # the measured joint ranges that a stance has (joints.LIMITS_FOUR). A hoof and a whole foot have none
SHORT, LEAD = .6, .15   # a trunk (shoulder to hip) under SHORT of the hip height, as a giraffe's: at a walk the front foot lands LEAD of
#                a cycle after the hind foot of its side, not .25 (nearer the pace; House, no source read)
LONGEST = 1.7  # hip heights: no default stride of a walk is longer, however long the body. House
ROCK = 4.5     # degrees the back rocks to either side of level at most as shoulders and hips rise apart. House
SOFT = .2      # how far the swing is smoothed, as a share of its frames. House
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
    if hasattr(given, 'keys'): given = [given[k] for k in sorted(given)]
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
            if not hasattr(other, 'keys'): raise ValueError(f'fourlegs.fit: the other {end} leg is not a dictionary of named points')
            got = {k: (-float(v[0]), v[1], v[2]) for k, v in other.items()}; data.setdefault('mirrored', []).append(pair)
        if not hasattr(got, 'keys'): raise ValueError(f'fourlegs.fit: {pair} is {type(got).__name__}: a leg is a dictionary of named points, such as {{"shoulder": (x, y, z), "elbow": ..., "wrist": ..., "paw": ..., "sole": ...}}')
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


def _joined(mesh):
    out = [[] for _ in mesh.data.vertices]
    for e in mesh.data.edges:
        a, b = e.vertices; out[a].append(b); out[b].append(a)
    return out


def _footskin(P, near, pair, sole, floor, ankle, t, legs):
    """The points of one foot: those by its sole point, and all that the skin joins to them below the ankle. A trunk or a muzzle that reaches the
    floor is joined to the foot only higher up."""
    top = max(ankle, floor + .06 * t)
    todo = [i for i, p in enumerate(P) if p[2] < floor + .06 * t and math.hypot(p[0] - sole[0], p[1] - sole[1]) < .22 * t and _whose(p, legs) == pair]
    got = set(todo)
    while todo:
        for j in near[todo.pop()]:
            if j not in got and P[j][2] < top and P[j][0] * sole[0] > 0: got.add(j); todo.append(j)
    return got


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
    neck = centre['neck']
    if len(neck) > 1 and (neck[-1] - S).length < (neck[0] - S).length: neck = centre['neck'] = neck[::-1]
    head_way = [S] + [p for p in centre['neck'] if p.y < S.y - 1e-6 or p.z > S.z]
    if len(head_way) < 2: raise ValueError('fourlegs.fit: the neck points do not lead forward or up from the shoulders. The head is at -Y')
    J = _point(data['head'], 'head') if 'head' in data else _along(head_way, .55); J.x = 0
    bones['neck'] = (S, J, 'chest'); bones['head'] = (J, head_way[-1], 'neck')
    tail = centre['tail']                                        # either way round: it starts at the end nearest the hips
    turned = doubt = False
    if len(tail) > 1:        # the order given stays, unless the other end is clearly nearer the hips. A tail that hangs ends about as near: only the user knows
        a, b = (tail[0] - H).length, (tail[-1] - H).length
        turned = b < .6 * a; doubt = not turned and a >= .6 * b
    if turned: tail = tail[::-1]
    if len(tail) == 1: tail = [H] + tail
    if len(tail) > 1 and sum((b - a).length for a, b in zip(tail, tail[1:])) > .1 * tall:
        cut = [_along(tail, i / 3) for i in range(4)]
        for i in range(3): bones[f'tail.{i + 1}'] = (cut[i], cut[i + 1], f'tail.{i}' if i else 'hips')
    chains = {}; near = _joined(mesh) if mesh is not None else None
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
            own = _footskin([v.co for v in mesh.data.vertices], near, pair, sole, floor, pts[-2].z, tall, legs)      # however long the foot
            low = [mesh.data.vertices[i].co.y for i in own if mesh.data.vertices[i].co.z < floor + .04 * tall]
            if low: toe.y = min(sole.y, min(low))
        chains[pair] = {'stance': stance, 'table': TABLES.get(stance), 'bones': names, 'blade': f'shoulder.{side}' if end == 'front' else None, 'toe': list(toe)}
    rig = motion.rig(name or (f'{mesh.name}_rig' if mesh is not None else 'quadruped'), {k: (Vector(h), Vector(t), p) for k, (h, t, p) in bones.items()}, helpers=('root',))
    if mesh is not None: rig.matrix_world = mesh.matrix_world.copy(); bpy.context.view_layer.update()
    rig['fourlegs'] = json.dumps({'legs': chains, 'tall': tall, 'floor': floor})
    if not quiet and doubt: print('fourlegs.fit: both ends of the tail are about as near the hips: the first point is taken as its root. If the tail swings from its tip, list it the other way round')
    if not quiet and turned: print('fourlegs.fit: the tail points ran from the tip to the hips and are taken the other way round')
    if not quiet and data.get('mirrored'): print(f'fourlegs.fit: no points for {", ".join(data["mirrored"])}: taken as the other leg mirrored. Every rig has four legs')
    if not quiet and tall * _real(rig) > 6: print(f'fourlegs.fit: the hips stand {tall * _real(rig):.0f} m high. Points are metres (times the scale of the mesh): millimetres make a giant that walks at {math.sqrt(.15 * G * tall * _real(rig)):.0f} m/s')
    if not quiet: print(f'{rig.name}: {len(bones)} bones on {", ".join(sorted({c["stance"] for c in chains.values()}))} feet, hips {tall:.3g} high' + (': ' + '; '.join(said) if said else ''))
    return rig


def bind(mesh, rig, **auto):
    """motion.bind_auto(mesh, rig, **auto), and then each foot rigid on its last bone: smoothed weights reach down from the long bone above into a
    paw or hoof this short, and the standing sole then creeps over the ground."""
    info = _info(rig, 'bind'); motion.bind_auto(mesh, rig, **auto); M = rig.matrix_world.inverted() @ mesh.matrix_world; t, floor = info['tall'], info['floor']
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}; P = [M @ v.co for v in mesh.data.vertices]
    soles = _soles(rig, info); near = _joined(mesh)
    for pair, c in info['legs'].items():
        last = rig.data.bones[c['bones'][-1]]; top = last.head_local.z - floor; sole = last.tail_local; toe = c['toe'][1]
        if c['stance'] == 'flat': top *= .6
        group = mesh.vertex_groups.get(last.name) or mesh.vertex_groups.new(name=last.name)
        own = _footskin(P, near, pair, sole, floor, floor + 1.6 * top, t, soles)
        for i, p in enumerate(P):
            if i not in own or p.z - floor > 1.6 * top: continue
            share = 1 - _ease((p.z - floor - top) / (.6 * top))        # all of it up to the joint, fading out a little above
            old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names}
            for n, w in old.items():
                if n != last.name: mesh.vertex_groups[n].add([i], w * (1 - share), 'REPLACE') if w * (1 - share) > .0005 else mesh.vertex_groups[n].remove([i])
            group.add([i], old.get(last.name, 0) * (1 - share) + share, 'REPLACE')
    _down_the_leg(mesh, rig, info, P)
    _trunk_keeps_its_skin(mesh, rig, info, P)
    _own_side(mesh, rig, info, P)
    _stiff_below(mesh, rig, info, P, near, soles)
    _four_at_most(mesh, rig)
    return mesh


def _soles(rig, info):
    """{pair: (stance, [the sole point, the front edge])} of a fitted rig, as _whose reads the legs."""
    return {pair: (c['stance'], [Vector(c['toe']), rig.data.bones[c['bones'][-1]].tail_local.copy()]) for pair, c in info['legs'].items()}


def _whose(p, legs):
    """Which foot a low point belongs to: on its own side of the middle, and the nearest along the body."""
    near = {pair: min(abs(p[1] - q[1]) for q in pts[-2:]) + .25 * abs(p[0] - pts[-1][0]) for pair, (_, pts) in legs.items() if p[0] * pts[-1][0] > 0}
    return min(near, key=near.get) if near else None


def _across(rig, info, p):
    """The side a point of the skin is clearly on: '.L', '.R' or none by the middle."""
    return None if abs(p.x) < .02 * info['tall'] else '.L' if p.x > 0 else '.R'


def _own_side(mesh, rig, info, P):
    """No point follows a leg of the other side: its share goes to the same bone on its own side."""
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}
    own = {n for c in info['legs'].values() for n in c['bones'] + ([c['blade']] if c['blade'] else [])}
    for i, p in enumerate(P):
        side = _across(rig, info, p)
        if not side: continue
        old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names}
        for n, w in list(old.items()):
            if n in own and not n.endswith(side) and w > 0:
                twin = n[:-2] + side; mesh.vertex_groups[n].remove([i])
                (mesh.vertex_groups.get(twin) or mesh.vertex_groups.new(name=twin)).add([i], old.get(twin, 0) + w, 'REPLACE')
                old[twin] = old.get(twin, 0) + w


def _four_at_most(mesh, rig):
    """Four bones a point and no more, summing to 1: engines keep four and drop the rest."""
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}
    for v in mesh.data.vertices:
        got = sorted(((g.weight, names[g.group]) for g in v.groups if g.group in names), reverse=True)
        if not got: continue
        keep = got[:4]; total = sum(w for w, _ in keep) or 1.0
        for _, n in got[4:]: mesh.vertex_groups[n].remove([v.index])
        for w, n in keep: mesh.vertex_groups[n].add([v.index], w / total, 'REPLACE')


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


def _middle(rig, info, pair, p):
    """How much of this leg's share a point above the elbow or knee hands to the trunk for being near the middle: all of it under the middle of the
    chest, none over the leg itself. The two legs would pull such a point two ways. House."""
    c = info['legs'][pair]; low = rig.data.bones[c['bones'][1]].head_local; t = info['tall']; out = abs(low.x) or .1 * t
    return _ease((1.1 * out - abs(p.x)) / (.75 * out)) * _ease((p.z - low.z + .06 * t) / (.16 * t))


def _down_the_leg(mesh, rig, info, P):
    """No bone below the wrist or hock carries skin up at the elbow or knee: on a dense mesh automatic weights do that to single points, which
    then stand out of the leg. Their share goes to the bone below the elbow or knee."""
    B = rig.data.bones
    for c in info['legs'].values():
        if len(c['bones']) < 3: continue
        low = B[c['bones'][2]].head_local.z; high = B[c['bones'][1]].head_local.z
        for n in c['bones'][2:]:
            g = mesh.vertex_groups.get(n)
            if g is None: continue
            to = mesh.vertex_groups.get(c['bones'][1]) or mesh.vertex_groups.new(name=c['bones'][1])
            for v in mesh.data.vertices:
                w = next((x.weight for x in v.groups if x.group == g.index), 0)
                share = _ease((P[v.index].z - low - .25 * (high - low)) / (.45 * (high - low)))
                if w <= 0 or share <= 0: continue
                to.add([v.index], w * share, 'ADD'); g.add([v.index], w * (1 - share), 'REPLACE')


def _stiff_below(mesh, rig, info, P, near, soles):
    """Below the elbow and the stifle a leg is bone with skin on it: each point follows the bone it lies along, and shares with the next one only
    within about the thickness of the leg at their joint (never over a quarter of the shorter bone, so the middle half of a bone is its own)."""
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}; t, floor = info['tall'], info['floor']
    group = lambda n: mesh.vertex_groups.get(n) or mesh.vertex_groups.new(name=n)
    for pair, c in info['legs'].items():
        bones = [rig.data.bones[n] for n in c['bones']]; J = [b.head_local.copy() for b in bones] + [bones[-1].tail_local.copy()]
        L = [(b - a).length for a, b in zip(J, J[1:])]; D = [(b - a).normalized() for a, b in zip(J, J[1:])]; elbow = J[1].z
        skin = _footskin(P, near, pair, J[-1], floor, elbow + .4 * L[0], t, soles)      # what is joined to the foot below the elbow or stifle
        half, normal = {}, {}
        for k in range(1, len(bones)):
            normal[k] = (D[k - 1] + D[k]).normalized()
            ring = sorted((P[i] - J[k] - normal[k] * (P[i] - J[k]).dot(normal[k])).length for i in skin if _whose(P[i], soles) == pair and abs((P[i] - J[k]).dot(normal[k])) < .15 * min(L[k - 1], L[k]))
            most = .25 * min(L[k - 1], L[k]); half[k] = max(1e-6, min(most, ring[len(ring) // 2]) if ring else most)
        for i in skin:
            p = P[i]
            if _whose(p, soles) != pair: continue                                   # the fill can cross the belly to the other leg
            def far(k): u = max(0.0, min(1.0, (p - J[k]).dot(D[k]) / L[k])); return (p - J[k] - D[k] * L[k] * u).length
            k = min(range(len(bones)), key=far)
            if k >= len(bones) - 1 and p.z - floor <= J[-2].z - floor: continue          # the foot is rigid already
            if k and (p - J[k]).dot(normal[k]) < half[k]: a, b = k - 1, k
            elif k + 1 < len(bones) and (p - J[k + 1]).dot(normal[k + 1]) > -half[k + 1]: a, b = k, k + 1
            elif k: a = b = k
            else: continue                                                                 # the upper arm and the thigh stay as they were
            u = 1.0 if a == b else _ease(((p - J[b]).dot(normal[b]) + half[b]) / (2 * half[b]))
            old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names and g.weight > 0}
            if a:                                                                          # below the elbow: nothing but the two bones of the joint
                new = {c['bones'][b]: u}
                if a != b: new[c['bones'][a]] = 1 - u
            else:                                                                          # the elbow itself: from what the point had to the bone below
                new = {n: w * (1 - u) for n, w in old.items()}; new[c['bones'][b]] = new.get(c['bones'][b], 0) + u
            for n in old:
                if new.get(n, 0) <= .0005: mesh.vertex_groups[n].remove([i])
            for n, w in new.items():
                if w > .0005: group(n).add([i], w, 'REPLACE')


def _trunk_keeps_its_skin(mesh, rig, info, P):
    """Smoothed weights of the long leg bones run along the belly and up the neck, and the leg then pulls them. Give that share to the trunk."""
    names = {g.index: g.name for g in mesh.vertex_groups if g.name in rig.data.bones}; trunk = ('hips', 'spine', 'chest', 'neck')
    of = {n: pair for pair, c in info['legs'].items() for n in c['bones'] + ([c['blade']] if c['blade'] else [])}
    mid = {n: (rig.data.bones[n].head_local.y + rig.data.bones[n].tail_local.y) / 2 for n in trunk}
    for i, p in enumerate(P):
        old = {names[g.group]: g.weight for g in mesh.data.vertices[i].groups if g.group in names and g.weight > 0}; freed = 0.0
        for n, w in old.items():
            if n not in of: continue
            share = max(_off_leg(rig, info, of[n], p), _middle(rig, info, of[n], p))
            if share <= 0: continue
            freed += w * share
            if w * (1 - share) > .0005: mesh.vertex_groups[n].add([i], w * (1 - share), 'REPLACE')
            else: mesh.vertex_groups[n].remove([i])
        if freed <= 0: continue
        got = {n: old[n] for n in trunk if n in old} or {min(trunk, key=lambda n: abs(mid[n] - p.y)): 1.0}; all_ = sum(got.values())
        for n, w in got.items():
            group = mesh.vertex_groups.get(n) or mesh.vertex_groups.new(name=n)
            group.add([i], old.get(n, 0) + freed * w / all_, 'REPLACE')


def _wrong_leg(rig, info, mesh):
    """Skin that follows a leg of the other side."""
    M = rig.matrix_world.inverted() @ mesh.matrix_world; names = {g.index: g.name for g in mesh.vertex_groups}; bad = 0
    own = {n for c in info['legs'].values() for n in c['bones'] + ([c['blade']] if c['blade'] else [])}
    for v in mesh.data.vertices:
        side = _across(rig, info, M @ v.co)
        bad += bool(side) and sum(g.weight for g in v.groups if names[g.group] in own and not names[g.group].endswith(side)) > .1
    return [must(f'{bad} points of {mesh.name} follow a leg of the other side: the skin is torn apart as the legs pass', 'Bind with fourlegs.bind, or give those points to the leg on their own side', check='fourlegs.notes')] if bad else []


def _pulled(rig, info, mesh):
    """Trunk skin that a leg moves."""
    M = rig.matrix_world.inverted() @ mesh.matrix_world; names = {g.index: g.name for g in mesh.vertex_groups}; notes = []
    for end in ('front', 'hind'):
        pairs = [p for p in PAIRS if p.startswith(end)]
        own = {n: p for p in pairs for n in info['legs'][p]['bones'] + ([info['legs'][p]['blade']] if info['legs'][p]['blade'] else [])}; bad = 0
        for v in mesh.data.vertices:
            p = M @ v.co
            if sum(g.weight for g in v.groups if names[g.group] in own and _off_leg(rig, info, own[names[g.group]], p) >= 1) > .1: bad += 1
        torn = sum(1 for v in mesh.data.vertices if any(sum(g.weight for g in v.groups if names[g.group] in own and own[names[g.group]] == q and _middle(rig, info, q, M @ v.co) >= .99) > .3 for q in pairs))
        if torn: notes.append(should(f'{torn} points of {mesh.name} in the middle of the {"chest" if end == "front" else "belly"} follow a {end} leg: the two legs pull the skin two ways and it stands out', 'Bind with fourlegs.bind, or give those points to the trunk', check='fourlegs.notes'))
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
    """The table's shares on whole frames of a cycle of n. Each foot lands on a frame and stands on its share of the frames rounded down. In a
    gait with a moment in the air never on so many that a half of the cycle has no frame with every foot up, and the trunk is highest there."""
    at = {p: int(v * n + .5) % n for p, v in spec['phase'].items()}; k = max(2, int(spec['duty'] * n + 1e-9)); more = {}
    if spec.get('air'):
        k = max(2, min(k, n // 2 - 1)); top = (k - 1 + max(at.values())) / 2 / n
        more['high'] = (top + .02, top - .02)                      # the shoulders a little after the hips: the back rocks
    return dict(spec, phase={p: i / n for p, i in at.items()}, duty=(k - 1) / n, share=k / n, **more)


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
        self.at = {n: B[n].head_local.copy() for n in ('hips', 'spine', 'chest')}; self.x = {}
        for pair, c in info['legs'].items():
            self.x[pair] = (B[c['blade'] or c['bones'][0]].head_local.copy(), B[c['bones'][0]].head_local.copy())

    def trunk(self, f):
        """At share f of the cycle: ({bone: its turn from rest}, {bone: where its head is}, the pitch of hips and of chest)."""
        s, t = self.spec, self.tall
        bob = [s['bob'][i] * t * math.cos(4 * math.pi * (f - s['high'][i])) for i in range(2)]
        most = math.sin(math.radians(ROCK)) * self.long; apart = most * math.tanh((bob[0] - bob[1]) / most)        # a short back on long legs would see-saw
        mean = (bob[0] + bob[1]) / 2; rise = [mean + apart / 2 - self.drop['front'], mean - apart / 2 - self.drop['hind']]
        pitch = -math.asin(max(-.5, min(.5, (rise[0] - rise[1]) / self.long)))
        # to the sides: toward the leg that stands alone while its partner swings, and the hip of the swinging side hangs
        mid = lambda end: s['phase'][f'{end}.R'] - (1 - s.get('share', s['duty'])) / 2
        hind, front = (math.cos(2 * math.pi * (f - mid(e))) for e in ('hind', 'front'))
        bend = math.radians(s['flex']) * math.sin(2 * math.pi * (f - mid('hind')))
        X = lambda a: Quaternion((1, 0, 0), a); sway = s['sway'] * t
        yaw = math.asin(max(-.5, min(.5, sway * (front - hind) / self.long))); Z = Quaternion((0, 0, 1), yaw)
        R = {'hips': Quaternion((0, 1, 0), -math.radians(s['drop']) * hind) @ X(pitch + bend), 'spine': Z @ X(pitch), 'chest': Z @ X(pitch - bend)}
        head = {'hips': self.at['hips'] + Vector((sway * hind, 0, rise[1]))}
        for below, above in (('spine', 'hips'), ('chest', 'spine')): head[below] = head[above] + R[above] @ (self.at[below] - self.at[above])
        return R, head, pitch + bend, pitch - bend

    def carried(self, bone, point, R, head):
        """Where a point of the trunk at rest is now, as the bone `bone` carries it."""
        return head[bone] + R[bone] @ (point - self.at[bone])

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
        """One leg: (the blade's turn about the side axis, [the turns of its bones], how much lower the trunk must be, how far the blade slid, how
        much lower still for a bent elbow at mid-stance, how far the whole leg tilts to the side so that the foot stays under the trunk)."""
        g = self.legs[pair]; P, k = g['P'], g['unit']; end = g['end']; R, head, p_hips, p_chest = self.trunk(f); tip, roll, folding = self.foot(pair, f)
        bone = 'chest' if end == 'front' else 'hips'; pitch = p_chest if end == 'front' else p_hips; rest_pivot, rest_top = self.x[pair]
        base3 = self.carried(bone, rest_top, R, head); pivot3 = self.carried(bone, rest_pivot, R, head)
        base = (base3.y, base3.z); top = base; pivot = (pivot3.y, pivot3.z); side = pivot3.x - rest_pivot.x
        E_rest, T_rest = P[k], g['toe']
        E0 = _add(tip, _sub(E_rest, T_rest)); swing = _angle(_sub(E_rest, P[0]), _sub(E0, top)); blade = 0.0
        if g['B'] is not None:
            blade = max(-math.radians(BLADE_MOST), min(math.radians(BLADE_MOST), BLADE_SHARE * swing))
            top = _add(pivot, _turn(_sub(base, pivot), blade))
        bend = math.radians(self.spec['fold'][0 if end == 'front' else 1]) * folding
        away = FOLDS[end][1]                                          # the wrist and the hock fold their own way
        turn_end = roll + bend * (.6 if k == 3 else .3)              # the toe points down and back as the foot leaves
        E = _add(tip, _turn(_sub(E_rest, T_rest), turn_end))
        L1, L2 = g['L1'], g['L2']; reach = lambda bend: math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(bend)))
        most = reach(STRAIGHT); ease = reach(EASE); least = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(120)))
        third = _dir(_sub(P[3], P[2])) + FOLLOW[end] * swing + away * bend if k == 3 else None; slid = high = 0.0
        for _ in range(8):                                           # the blade and the long foot bone give way before a joint leaves its range
            if g['B'] is not None: top = _add(pivot, _turn(_sub(base, pivot), blade))
            W = _sub(E, _turn((_len(_sub(P[3], P[2])), 0), third)) if k == 3 else E
            if g['B'] is not None:                                   # the blade slides down the ribs, more and more, long before the leg is straight
                d0 = _len(_sub(W, top)); over = ease * ease - (top[0] - W[0]) ** 2
                high = top[1] - W[1] - math.sqrt(over) if over > 0 else 0.0
                want = d0 if d0 <= ease else ease + (most - ease) * math.tanh((d0 - ease) / (most - ease))
                over = want * want - (top[0] - W[0]) ** 2; down = max(0.0, top[1] - W[1] - math.sqrt(over)) if over > 0 else math.inf
                slid = min(SLIDE * self.tall, down); short = down - slid; top = (top[0], top[1] - slid)
            d = _sub(W, top); far = max(least, min(most, _len(d)))
            if g['B'] is None:
                over = most * most - d[0] ** 2; short = -d[1] - math.sqrt(over) if over > 0 else math.inf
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
        tilt = math.asin(max(-.5, min(.5, side / max(1e-9, (pivot if g['B'] is not None else top)[1] - g['toe'][1]))))
        return blade + pitch, turns, max(0.0, short), slid, high, tilt, top

    def joints(self, pair, f):
        """The (y, z) of one leg's joints, top to toe, as solved."""
        g = self.legs[pair]; P = g['P']; _, turns, *_, top = self.leg(pair, f); out = [top]
        for k, a in enumerate(turns): out.append(_add(out[-1], _turn(_sub(P[k + 1], P[k]), a)))
        return out

    def cut(self, steps):
        """In how many of these steps do the two legs of a side cross, from the elbow and knee down."""
        return sum(_crossed(self.joints('front.' + s, i / steps)[1:], self.joints('hind.' + s, i / steps)[1:]) for i in range(steps) for s in 'LR')

    def sunk(self, steps):
        """{pair: how far under the floor its toe goes}: a leg too short to fold far enough."""
        return {pair: g['toe'][1] - min(self.joints(pair, i / steps)[-1][1] for i in range(steps)) for pair, g in self.legs.items()}

    def settle(self, steps):
        """Lower the trunk as far as the legs need, front and hind, so that none is asked to reach further than it can without its knee locking."""
        for _ in range(6):
            need = {'front': 0.0, 'hind': 0.0}
            for i in range(steps):
                for pair, g in self.legs.items():
                    need[g['end']] = max(need[g['end']], self.leg(pair, i / steps)[2])      # how much lower the trunk must be
            for pair, g in self.legs.items():                        # and so low that the elbow is bent as the front foot passes under the shoulder
                need[g['end']] = max(need[g['end']], self.leg(pair, self.spec['phase'][pair] + self.spec['duty'] / 2)[4])
            if max(need.values()) <= 1e-6 * self.tall: return True
            if not all(math.isfinite(x) for x in need.values()) or max(self.drop[e] + need[e] for e in need) > .25 * self.tall: return False
            for e in need: self.drop[e] += need[e] * 1.02
        return False


def _eased(body, pair, n):
    """Per frame of one cycle: [blade, slide, tilt, bone turns...] of a leg. While the foot stands they are the solved ones, to the last digit. In the
    swing nothing has to be exact but the two ends, so each value is smoothed towards its neighbours: no joint opens or shuts in one frame."""
    rows = []
    for i in range(n):
        blade, turns, _, slid, _, tilt, _ = body.leg(pair, i / n); rows.append([blade, slid, tilt, *turns])
    duty = body.spec['duty']; swing = [i for i in range(n) if (i / n - body.spec['phase'][pair]) % 1.0 > duty + 1e-9]
    for _ in range(int((SOFT * len(swing)) ** 2 + .5)):
        old = [r[:] for r in rows]
        for i in swing: rows[i] = [(a + 2 * b + c) / 4 for a, b, c in zip(old[i - 1], old[i], old[(i + 1) % n])]
    return rows


def _number(value, what, low=0.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= low: raise ValueError(f'gait: {what}={value!r}: a number above {low:g}')
    return float(value)


def _real(rig): return rig.matrix_world.median_scale * (bpy.context.scene.unit_settings.scale_length or 1)


def _between_feet(rig, info):
    """How far the hind feet stand behind the front feet as drawn, in the rig's units."""
    B = rig.data.bones; y = lambda end: sum(B[c['bones'][-1]].tail_local.y for p, c in info['legs'].items() if p.startswith(end)) / 2
    return y('hind') - y('front')


def _stride(rig, info, spec, lead):
    """The stride the body asks for, in the rig's units a cycle: the table's, or for the walk the one at which the hind foot lands where the fore
    foot of its side stood."""
    t = info['tall']
    if spec['stride'] is not None: return spec['stride'] * t
    own = _between_feet(rig, info) / (1 - lead) / t; low, high, horse = spec.get('near', (0, 0, 0))
    return t * (horse if low <= own <= high else max(.9, min(LONGEST, own)))


def _curves(rig, act):
    ad = rig.animation_data
    return [(bag, c) for layer in act.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves if c.data_path.startswith('pose.bones')]


def _print(rig, act):
    return zlib.crc32(json.dumps(sorted((c.data_path.rsplit(']', 1)[-1], c.array_index, [round(float(v), 3) for k in c.keyframe_points for v in k.co]) for _, c in _curves(rig, act))).encode()) & 0x7fffffff


def _phases(rig, info, kind):
    """(the footfalls of this gait on this body, its trunk from shoulder to hip)."""
    B = rig.data.bones; trunk = B[info['legs']['hind.L']['bones'][0]].head_local.y - B[info['legs']['front.L']['bones'][0]].head_local.y
    phase = GAITS[kind]['phase']
    if kind == 'walk' and trunk < SHORT * info['tall']: phase = {'hind.L': 0, 'front.L': LEAD, 'hind.R': .5, 'front.R': .5 + LEAD}
    return phase, trunk


def gait(rig, kind='walk', start=1, travel=False, speed=None, stride=None, name=None, sway=None, drop=None, flex=None):
    """Key one cycle of a walk or a trot as the clip `name` (the gait's own name). speed in metres a second and stride in metres (left out: from
    the height of the hips, so a small animal steps faster). travel=False keeps it on the spot, for an engine that moves it at
    act['speed']; travel=True moves the bone `root`. Every frame is keyed without IK. Returns {'clip', 'frames', 'speed', 'stride'}."""
    info = _info(rig, 'gait')
    if kind not in GAITS: raise ValueError(f'gait: {kind!r} is not known. There are {", ".join(GAITS)}; canter, gallop and bound are not built yet')
    spec = dict(GAITS[kind]); name = name or kind
    if all(c['stance'] == 'hoof' for c in info['legs'].values()): spec.update(HOOFED.get(kind, {}))
    for key, value in (('sway', sway), ('drop', drop), ('flex', flex)):
        if value is None: continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0: raise ValueError(f'gait: {key}={value!r}: 0 or more')
        spec[key] = float(value)
    if isinstance(start, bool) or not isinstance(start, int): raise ValueError(f'gait: start={start!r}: a whole frame')
    if rig.mode != 'OBJECT': raise ValueError(f'gait: {rig.name} is in {rig.mode.lower()} mode. Leave it first')
    held = [f'{p.name} ({c.type})' for p in rig.pose.bones for c in p.constraints if not c.mute and c.influence > 0]
    if held or rig.data.pose_position != 'POSE': raise ValueError(f'gait: {", ".join(held[:3]) or "the rig shows its rest position"}: the keys would not be what shows. Remove the constraints or set pose position first')
    real = _real(rig); sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; tall = info['tall']
    spec['phase'], trunk = _phases(rig, info, kind)
    lead = spec['phase']['front.L']
    long = _number(stride, 'stride') / real if stride is not None else _stride(rig, info, spec, lead)
    fast = _number(speed, 'speed') if speed is not None else math.sqrt(spec['froude'] * G * tall * real)
    frames = max(1, round(long * real / fast * fps))
    if frames < 8 and speed is None:                              # a small animal: its own pace is under eight frames a cycle, so it goes slower
        print(f'gait: {rig.name} would take its {kind} in {frames} frames a cycle at {fps:g} frames a second. Keyed in 8, at {long * real * fps / 8:.2f} m/s in place of {fast:.2f}')
        frames = 8; fast = long * real * fps / 8
    if frames < 8: raise ValueError(f'gait: a {kind} at {fast:.2f} m/s is {frames} frames a cycle at {fps:g} frames a second, too few to show the legs. Animate at {math.ceil(8 * fast / (long * real))} frames a second or more, or give a lower speed=')
    old = next((a for a in motion._clips(rig) if a.name == name), None)
    if old:
        keys = _curves(rig, old)
        if keys and 'fourlegs' not in old: raise ValueError(f'gait: {rig.name} already has a clip called {name} that was not made by fourlegs.gait. Nothing was keyed. Give this one a name: gait(..., name="...")')
        if keys and old.get('keyed') != _print(rig, old): raise ValueError(f'gait: the clip {name} was changed by hand after it was made here. Nothing was keyed. Give the new one a name, or remove the old one: bpy.data.actions.remove(bpy.data.actions["{name}"])')
    asked = long
    for _ in range(16):                                           # a default stride gets shorter until the legs reach it and miss each other
        whole = _whole(spec, frames); body = _Body(rig, info, whole, long); ok = body.settle(max(frames, 48))
        if stride is not None or (ok and not body.cut(120)): break
        long *= .94; frames = max(8, round(long * real / fast * fps)) if speed is None else max(1, round(long * real / fast * fps))
        if speed is None and frames == 8: fast = long * real * fps / 8
    spec = whole
    if not ok:
        worst = max(('front', 'hind'), key=lambda e: body.drop[e])
        raise ValueError(f'gait: the {worst} legs cannot reach the ground through a stride of {long * real:.2f} m without the trunk sinking a quarter of the height of the hips. Give a shorter stride=, or look whether the {worst} legs are drawn shorter than the trunk stands')
    if frames < 8: raise ValueError(f'gait: a {kind} at {fast:.2f} m/s is {frames} frames a cycle at {fps:g} frames a second, too few to show the legs. Give a lower speed=')
    for pair, deep in body.sunk(120).items():
        if deep > .02 * tall: print(f'gait: the {pair} leg cannot fold so far: its toes go {deep * real * 100:.1f} cm under the floor in the swing or stance. Draw its thigh and shin (arm and forearm) nearer one length, or give a shorter stride=')
    off = _between_feet(rig, info) - (1 - lead) * long
    if kind == 'walk' and stride is None and abs(off) > .1 * tall: print(f'gait: at a stride of {long * real:.2f} m the hind foot lands {abs(off) * real * 100:.0f} cm {"short of" if off > 0 else "past"} the print of the front foot' + (f' (shortened from {asked * real:.2f} m)' if long < asked else ''))
    rows, hips, slides = {}, {}, {}
    legs = {pair: _eased(body, pair, frames) for pair in info['legs']}
    for i in range(frames + 1):
        f = (i % frames) / frames; R, head, p_hips, p_chest = body.trunk(f); Q = lambda a: Quaternion((1, 0, 0), a); turns = dict(R); pitch = (p_hips + p_chest) / 2
        for pair, c in info['legs'].items():
            blade, slid, tilt, *chain = legs[pair][i % frames]; aside = Quaternion((0, 1, 0), tilt)
            if c['blade']: turns[c['blade']] = aside @ Q(blade); slides.setdefault(c['blade'], {})[start + i] = R['chest'].inverted() @ Vector((0, 0, -slid))
            turns.update({n: aside @ Q(a) for n, a in zip(c['bones'], chain)})
        nod = math.radians(spec['nod']) * math.cos(4 * math.pi * (f - spec['high'][0] - .05))
        turns['neck'] = Q(pitch * .5 - nod); turns['head'] = Q(pitch * .5 - nod * .7)        # up with the shoulders, a little late
        tails = sorted(n for n in rig.data.bones.keys() if n.startswith('tail.'))
        for k, n in enumerate(tails):
            late = f - .08 * (k + 1)
            turns[n] = Quaternion((0, 0, 1), math.radians(spec['tail'] * (k + 1) / 2) * math.sin(2 * math.pi * (late - .3))) @ Q(pitch - math.radians(spec['tail'] * .6) * math.cos(4 * math.pi * (late - spec['high'][1])))
        rows[start + i] = turns; hips[start + i] = head['hips'] - body.at['hips']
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
    sc.frame_set(sc.frame_current, subframe=sc.frame_subframe)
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


def _feet(rig, info, mesh):
    """{pair: (the skin point at the front edge of the foot, every point of the foot)}, by index, from the weights and the rest shape."""
    M = rig.matrix_world.inverted() @ mesh.matrix_world; groups = {g.name: g.index for g in mesh.vertex_groups}; out = {}; soles = _soles(rig, info)
    P = [M @ v.co for v in mesh.data.vertices]; near = _joined(mesh)
    for pair, c in info['legs'].items():
        last = rig.data.bones[c['bones'][-1]]; foot = _footskin(P, near, pair, last.tail_local, info['floor'], last.head_local.z, info['tall'], soles)
        g = groups.get(c['bones'][-1]); toe = Vector(c['toe'])
        own = [v.index for v in mesh.data.vertices if any(x.group == g and x.weight > .5 for x in v.groups)]
        low = [i for i in foot if P[i].z < info['floor'] + .04 * info['tall']]
        every = sorted(set(own) | set(low))
        if not every: continue
        bottom = min(P[i].z for i in every); flat = [i for i in every if P[i].z < bottom + .01 * info['tall']]
        out[pair] = (min(flat, key=lambda i: (round(P[i].y, 5), abs(P[i].x - toe.x))), every)
    return out


def _crossed(a, b):
    """Do two legs, each the (y, z) of its joints from the elbow or knee down, cross in the side view? Both legs of a side lie in about one plane."""
    turn = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return any(turn(p, q, r) * turn(p, q, s) < 0 and turn(r, s, p) * turn(r, s, q) < 0 for p, q in zip(a, a[1:]) for r, s in zip(b, b[1:]))


def _film(rig, info, start, end, mesh=None):
    """Per frame: where the front edge of each foot is (rig space), the angles, what left the side plane, how low each foot's skin goes (with a
    mesh: both read from the skin as it is posed)."""
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; out = []; skin = _feet(rig, info, mesh) if mesh is not None else {}; off = []
    try:
        if skin:                                                  # a subdivision or the like adds points: off while the skin is read
            def count():
                dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = mesh.evaluated_get(dg); n = len(ev.to_mesh().vertices); ev.to_mesh_clear(); return n
            if count() != len(mesh.data.vertices):
                for mod in mesh.modifiers:
                    if mod.type != 'ARMATURE' and mod.show_viewport: off.append(mod); mod.show_viewport = False
            if count() != len(mesh.data.vertices): skin = {}
        for f in [None] if start is None else range(start, end + 1):
            if f is None: bpy.context.view_layer.update()
            else: sc.frame_set(f)
            feet, under = {}, {}
            if skin:
                dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = mesh.evaluated_get(dg); me = ev.to_mesh(); M = rig.matrix_world.inverted() @ ev.matrix_world
            for pair, c in info['legs'].items():
                if pair in skin:
                    toe, every = skin[pair]; feet[pair] = M @ me.vertices[toe].co; under[pair] = min((M @ me.vertices[i].co).z for i in every)
                else:
                    n = c['bones'][-1]; feet[pair] = rig.pose.bones[n].matrix @ rig.data.bones[n].matrix_local.inverted() @ Vector(c['toe']); under[pair] = feet[pair].z
            if skin: ev.to_mesh_clear()
            pose = {pb.name: pb.matrix.copy() for pb in rig.pose.bones if pb.name != 'root'}
            legs = {pair: [(p.y, p.z) for p in [rig.pose.bones[n].head.copy() for n in c['bones'][1:]] + [rig.pose.bones[c['bones'][-1]].tail.copy()]] for pair, c in info['legs'].items()}
            out.append((feet, angles(rig), off_plane(rig), under, pose, legs))
    finally:
        for mod in off: mod.show_viewport = True
        if start is not None: sc.frame_set(now[0], subframe=now[1])
    return out, mesh is None or bool(skin)


def _mark(rig):
    ad = rig.animation_data; act = ad.action if ad else None
    return act, (json.loads(act['fourlegs']) if act and 'fourlegs' in act else None)


def _leg(info, joint, side):
    """The leg a joint belongs to, as fit wrote it down."""
    return info['legs'][('front' if joint in ('shoulder', 'elbow', 'wrist') else 'hind') + side]


def _wrong_way(frames, film, info):
    notes = []
    for joint, side in [(j, s) for j in ('elbow', 'knee', 'wrist', 'hock') for s in ('.L', '.R')]:
        worst = max(((a[joint, side] - 180, f) for f, (_, a, *_) in zip(frames, film) if (joint, side) in a), default=(0, None))
        if worst[0] > WRONG[joint]:
            at = '' if worst[1] is None else f' at frame {worst[1]}'; who = f'the {joint} on the {"left" if side == ".L" else "right"}'
            sure = _leg(info, joint, side).get('table'); notes.append((must if sure else should)(f'{who} bends {worst[0]:.0f} degrees the wrong way{at}', {'elbow': 'An elbow points back', 'knee': 'A knee points forward; the backward joint lower down is the hock', 'wrist': 'A wrist folds the paw back', 'hock': 'A hock points back'}[joint], object=side, check='fourlegs.notes'))
    return notes


def _elbows(rig, info, mesh):
    """The elbow against the underside of the chest, as drawn: it belongs at the bottom of it or a little under."""
    if mesh is None: return []
    M = rig.matrix_world.inverted() @ mesh.matrix_world; P = [M @ v.co for v in mesh.data.vertices]; t = info['tall']; notes = []
    low = {n for c in info['legs'].values() for n in c['bones'][1:]}; names = {g.index: g.name for g in mesh.vertex_groups}      # forearm and foot: a leg is not the chest
    legged = {v.index for v in mesh.data.vertices if sum(g.weight for g in v.groups if names[g.group] in low) > .5 or P[v.index].z < info['floor'] + .1 * t}
    for pair, c in info['legs'].items():
        if not pair.startswith('front'): continue
        e = rig.data.bones[c['bones'][1]].head_local
        under = [p.z for i, p in enumerate(P) if abs(p.y - e.y) < .15 * t and abs(p.x) < .4 * abs(e.x) and i not in legged]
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
    under = min(f[3][p] for f in film for p in PAIRS) - floor
    if under < -.02 * t: notes.append(must(f'a foot goes {-under * real * 100:.1f} cm under the floor', 'Lift it, or lower the floor to the soles', check='fourlegs.notes'))
    lands, share = {}, {}
    for p in PAIRS:
        S = stand[p]; share[p] = sum(S) / n; starts = [i for i in range(n) if S[i] and not S[i - 1]]
        if len(starts) != 1: notes.append(must(f'the {p} foot lands {len(starts)} times in one cycle of the {kind}', 'Each foot lands once, stands, and swings once', check='fourlegs.notes'))
        else:
            i = starts[0]; lands[p] = i / n
        worst, i = 0.0, next((k for k in range(n) if not S[k]), 0); end = i + n
        on = lambda k: Y[p][k % n] + (Y[p][n] - Y[p][0]) * (k // n)      # a cycle has no first frame: a contact may run over the join
        while i < end:                                              # each contact: how far the foot strays from going with the ground
            if S[i % n]:
                j = i
                while j + 1 < end and S[(j + 1) % n]: j += 1
                k = max(1, (j - i + 1) // 6)                         # a foot that is just landing or leaving is low but has not stood yet, or no more;
                a, b = (i + k, j - k) if j - i >= 2 * k + 1 else (i, j)          # with more frames a cycle, more of them show that
                off = [on(q) - ground * (q - i) for q in range(a, b + 1)]
                worst = max(worst, max(off) - min(off)); i = j + 1
            else: i += 1
        if worst * real > max(min(.01 * t * real, .015), .004 * t * real):      # 1 % of the hip height, 1.5 cm at most (a giant: 0.4 %)
            notes.append(should(f'the standing {p} foot slides {f"{worst * real * 100:.1f} cm" if worst * real >= .01 else f"{worst * real * 1000:.1f} mm"} against the ground in one contact of the {kind}', 'A standing foot goes back at the speed of the ground, or stays put where the body travels', check='fourlegs.notes'))
    # the loop: the pose of the last frame is the first again (the body may have gone ahead)
    ahead = film[-1][4]['hips'].translation - film[0][4]['hips'].translation if travels else Vector((0, 0, 0))
    def apart(a, b): return (b.translation - a.translation - ahead).length > .01 * t or abs(_wrap(a.to_quaternion().rotation_difference(b.to_quaternion()).angle)) > math.radians(3)
    open_ = [b for b in film[0][4] if apart(film[0][4][b], film[-1][4][b])]
    if open_: notes.append(must(f'the {kind} does not close: {", ".join(open_[:4])} at the last frame is not where it is at the first', 'Give start= and end= of one whole cycle, and key the last frame as the first', check='fourlegs.notes'))
    still = all(max(f[4][b].translation.z for f in film) - min(f[4][b].translation.z for f in film) < .004 * t for b in ('hips', 'chest', 'head'))
    if still: notes.append(note(f'the trunk and head do not rise and fall in the {kind}', 'A body that walks or trots moves up and down twice a cycle', check='fourlegs.notes'))
    want = {'phase': _phases(rig, info, kind)[0]}
    if len(lands) == 4:
        off = {p: ((lands[p] - lands['hind.L']) - (want['phase'][p] - want['phase']['hind.L']) + .5) % 1 - .5 for p in PAIRS}
        if max(map(abs, off.values())) > max(.09, 1.6 / n):
            order = ', '.join(f'{p} {(lands[p] - lands["hind.L"]) % 1:.2f}' for p in PAIRS if p != 'hind.L')
            notes.append(must(f'the feet do not land as in a {kind}: after the left hind foot they come at {order} of the cycle', 'A walk is left hind, left front, right hind, right front, a quarter apart; a trot moves the diagonal pairs together', check='fourlegs.notes'))
    mean = sum(share.values()) / 4
    for s, side in (('.L', 'left'), ('.R', 'right')):
        met = sum(_crossed(f[5]['front' + s], f[5]['hind' + s]) for f in film)
        if met: notes.append(should(f'the two {side} legs cross in {met} frames of the {kind}: one passes through the other', 'Give a shorter stride=, or for long legs on a short body a walk whose front foot follows the hind foot sooner (fourlegs.gait does this when not told otherwise)', check='fourlegs.notes'))
    if kind == 'trot' and all(any(stand[p][i] for p in PAIRS) for i in range(n)): notes.append(should('no frame of the trot has every foot off the ground', 'In a trot there is a short moment in the air after each diagonal pair: let each foot stand under half the cycle', check='fourlegs.notes'))
    if kind == 'walk' and mean < .5: notes.append(should(f'each foot stands {mean:.0%} of the walk', 'In a walk a foot stands more than half the cycle; under that it reads as running', check='fourlegs.notes'))
    if kind == 'trot' and mean > .55: notes.append(should(f'each foot stands {mean:.0%} of the trot', 'In a trot a foot stands under half the cycle; over that it reads as a walk', check='fourlegs.notes'))
    return notes


def notes(rig, kind=None, start=None, end=None, mesh=None, quiet=False):
    """What is wrong with the skeleton and with its clip, measured as it stands on every frame: joints bent the wrong way, the elbow against the
    chest (with mesh=), and for a gait the footfall order, ground share, sliding and sunk feet. kind: 'walk' or 'trot'; left out, the clip's
    own mark. A clip without one is judged for its gait only when kind= is given. start and end: one whole cycle, the first frame again at the end."""
    info = _info(rig, 'notes'); act, mark = _mark(rig)
    if mesh is not None and mesh.mode != 'OBJECT': raise ValueError(f'notes: {mesh.name} is in {mesh.mode.lower()} mode, where its points and weights are not up to date. Leave it first')
    kind = kind or (mark or {}).get('gait')
    if kind is not None and kind not in GAITS: raise ValueError(f'notes: kind={kind!r}: one of {", ".join(GAITS)}')
    if start is None and mark: start, end = mark['start'], mark['start'] + mark['frames']
    elif start is None and act and len(act.layers): start, end = (round(x) for x in act.frame_range)
    frames = [None] if start is None else list(range(start, end + 1)); film, seen = _film(rig, info, start, end, mesh)
    unseen = [] if seen else [should(f'the skin of {mesh.name} was not read: a modifier changes its number of points. Feet under the floor or sliding skin would not show here', 'Apply or remove that modifier, or turn it off and run notes again', check='fourlegs.notes')]
    found = unseen + _wrong_way(frames, film, info) + _elbows(rig, info, mesh) + (_wrong_leg(rig, info, mesh) + _pulled(rig, info, mesh) if mesh is not None else [])
    if kind and len(film) > 2:
        root = rig.animation_data and act and any(c.data_path == 'pose.bones["root"].location' and max(k.co[1] for k in c.keyframe_points) - min(k.co[1] for k in c.keyframe_points) > 1e-6 for _, c in _curves(rig, act))
        found += _gait_notes(rig, info, film, frames, kind, bool(root))
    said = f'{rig.name}: joints fold the right way' + (f', and the {kind} lands its feet in order, on the ground, without sliding' if kind else '; no gait was looked at')
    return finding.done(found, rig.name, 'fourlegs.notes', quiet, said)
