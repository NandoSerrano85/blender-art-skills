"""Low-poly characters, animals and props, built to a triangle budget. Quads, closed, mirrored about X = 0, flat shaded. Units are metres,
the subject faces -Y, Z is up and the floor is Z = 0. Read references/low-poly.md for the method.

    import lowpoly as lp
    body = lp.from_side_outline('fox', stations, widths, legs=[lp.leg(-.17, .09), lp.leg(.22, .11, end='hind')], budget=900)
    ears = lp.limb('ears', [(.05, -.33, .47, .035), (.065, -.33, .56, .002)], sides=4, mirror=True, budget=40)
    lp.colour(body, '#c8641e'); lp.colour(body, '#f2ead8', where=lambda c, n, part: c.z < .22)

Every builder takes `budget=` in triangles, never exceeds it (it takes fewer sides, or stops with an error that says what to do) and says
what it spent and where.
"""
import math, os
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'lowpoly.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
import finding

# Where the joints of a leg stand: (name, y shift forward(-) or back(+), z, half width, half depth). Shift and z are shares of the height of
# the belly over the floor, the two widths shares of the leg's width at the top. A front elbow sits at the bottom of the chest, a hind knee
# forward and high, the hock backward: the chain a four-legged rig wants.
STANCES = {
    ('paw', 'front'): [('elbow', .00, .70, .36, .38), ('wrist', -.01, .28, .24, .26), ('paw', -.05, .09, .28, .30), ('sole', -.10, .0, .36, .52)],
    ('paw', 'hind'): [('knee', -.10, .74, .42, .50), ('hock', .16, .40, .22, .30), ('paw', .06, .09, .26, .30), ('sole', -.03, .0, .34, .50)],
    ('hoof', 'front'): [('elbow', .00, .86, .34, .40), ('wrist', -.01, .50, .24, .27), ('cannon', .00, .42, .15, .18), ('fetlock', .00, .17, .17, .20), ('coronet', -.04, .07, .22, .24), ('sole', -.06, .0, .30, .34)],
    ('hoof', 'hind'): [('knee', -.07, .87, .45, .52), ('hock', .13, .60, .21, .30), ('fetlock', .09, .18, .18, .21), ('coronet', .05, .07, .21, .23), ('sole', .03, .0, .29, .33)],
    ('flat', 'front'): [('knee', .00, .55, .42, .44), ('ankle', .00, .22, .38, .38), ('sole', -.20, .0, .50, .90)],
    ('flat', 'hind'): [('knee', .00, .55, .42, .44), ('ankle', .00, .22, .38, .38), ('sole', -.20, .0, .50, .90)],
    ('bird', 'hind'): [('feathers', .02, .72, .30, .34), ('hock', .09, .50, .13, .13), ('ankle', -.01, .09, .11, .11), ('sole', -.12, .0, .34, .80)],
}
STANCES[('bird', 'front')] = STANCES[('bird', 'hind')]


def leg(y, width, end='front', stance='paw', x=None, joints=None, mass=1.0):
    """A leg that grows out of the belly at y. width: its thickness at the top, metres. end: 'front' or 'hind' (the joints bend differently).
    stance: 'paw' (dog, fox, cat), 'hoof' (horse, cow, deer), 'flat' (bear, mascot) or 'bird'. x: how far from the middle the foot stands
    (else under its root). mass: over 1 swells the body's side over the leg, a shoulder or a haunch (1.1 is much). joints: your own chain instead of the stance's, [(name, y, z, half_width, half_depth), ...] in metres, from the
    top down; the last one is the sole and stands on the floor."""
    if end not in ('front', 'hind'): raise ValueError(f"end={end!r}: a leg is 'front' or 'hind'")
    if joints is None and (stance, end) not in STANCES: raise ValueError(f'stance={stance!r}: use one of {", ".join(sorted({s for s, _ in STANCES}))}, or give joints=')
    if not width > 0: raise ValueError(f'width={width}: a leg needs a thickness above 0, in metres')
    if not .5 <= mass <= 1.5: raise ValueError(f'mass={mass}: 1 leaves the side as it is; take 0.5 to 1.5')
    return {'y': y, 'width': width, 'end': end, 'stance': stance, 'x': x, 'joints': joints, 'mass': mass}


# ------------------------------------------------------------------ stations: one loop across the trunk each
def _station(p, w):
    """(back point, belly point, width), points as (y, z). p: (y, z_low, z_high), or ((y, z) back, (y, z) belly) for a loop that leans."""
    if len(p) == 3: top, low = (p[0], p[2]), (p[0], p[1])
    elif len(p) == 2: top, low = p
    else: raise ValueError(f'station {p!r}: give (y, z_low, z_high), or ((y, z) on the back line, (y, z) on the belly line)')
    return (float(top[0]), float(top[1])), (float(low[0]), float(low[1])), float(w)


def _mix(a, b, f):
    lerp = lambda p, q: tuple(x + (y - x) * f for x, y in zip(p, q))
    return lerp(a[0], b[0]), lerp(a[1], b[1]), a[2] + (b[2] - a[2]) * f


def _at_belly(stations, y):
    """(index of the segment, share along it) where the belly line passes y, among the segments that run along the body."""
    for i in range(len(stations) - 1):
        a, b = stations[i][1][0], stations[i + 1][1][0]
        if a != b and min(a, b) - 1e-9 <= y <= max(a, b) + 1e-9: return i, (y - a) / (b - a)
    low = [s[1][0] for s in stations]
    raise ValueError(f'a leg at y={y:.3g} is off the body, whose belly line runs from {min(low):.3g} to {max(low):.3g}: move the leg under it')


def _insert(stations, y):
    """The station at belly position y: its index, after putting a new loop there (on the outline, so the shape does not change)."""
    i, f = _at_belly(stations, y)
    if f < .12: return i
    if f > .88: return i + 1
    stations.insert(i + 1, _mix(stations[i], stations[i + 1], f)); return i + 1


def _cut_for_legs(stations, legs):
    """Add the loops the legs leave from. -> [(first station, last station)] of the patch of each leg, two spans of belly or more."""
    spans = []
    order = sorted(range(len(legs)), key=lambda k: legs[k]['y'])
    for k in order:
        g = legs[k]; half = g['width'] / 2
        for y in (g['y'] - half, g['y'] + half): _insert(stations, y)
    for g in legs:
        half = g['width'] / 2
        a, b = sorted((_nearest(stations, g['y'] - half), _nearest(stations, g['y'] + half)))
        if a == b: raise ValueError(f'the leg at y={g["y"]:.3g} is thinner than the loops are apart: make width= larger than {g["width"]:.3g}')
        if b - a == 1:
            stations.insert(a + 1, _mix(stations[a], stations[b], .5)); b += 1
            spans = [(p + (p > a), q + (q > a)) for p, q in spans]
        spans.append((a, b))
    for i, (a, b) in enumerate(spans):
        for j, (c, d) in enumerate(spans):
            if i < j and max(a, c) < min(b, d): raise ValueError(f'the legs at y={legs[i]["y"]:.3g} and y={legs[j]["y"]:.3g} grow out of the same faces: move them apart, or make width= smaller')
    return spans


def _nearest(stations, y):
    return min(range(len(stations)), key=lambda i: abs(stations[i][1][0] - y))


# ------------------------------------------------------------------ rings and faces
def _half_ring(station, m, round_):
    """m + 1 points from the back line (x = 0) round the right side to the belly line (x = 0). The two ends lie on the outline exactly."""
    top, low, w = station; out = []
    for k in range(m + 1):
        t = math.pi * k / m; c, s = math.cos(t), math.sin(t)
        f = (1 - math.copysign(abs(c) ** round_, c)) / 2
        x = 0.0 if k in (0, m) else w / 2 * abs(s) ** round_
        out.append(Vector((x, top[0] + (low[0] - top[0]) * f, top[1] + (low[1] - top[1]) * f)))
    return out


def _cap(loop):
    """Quads over an even loop of points."""
    n = len(loop)
    return [(loop[k], loop[k + 1], loop[n - 2 - k], loop[n - 1 - k]) for k in range(n // 2 - 1)]


def _bands(a, b):
    n = len(a)
    return [(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]) for k in range(n)]


class _Mesh:
    """Points and faces being collected, each face with the name of its part."""
    def __init__(self): self.v, self.f, self.part = [], [], []

    def point(self, co): self.v.append(Vector(co)); return len(self.v) - 1

    def faces(self, quads, part):
        for q in quads: self.f.append(tuple(q)); self.part.append(part)

    def triangles(self): return sum(len(f) - 2 for f in self.f)


def _trunk(m_, stations, spans, legs, m, across, round_):
    """The strip with its legs, as one welded skin."""
    shapes = [_half_ring(s, m, round_) for s in stations]
    n = 2 * m; lo, hi = m - 1 - across, m - 1
    for g, (a, b) in zip(legs, spans):                       # a shoulder, a haunch: the side over the leg swells, the outline from the side stays
        for ring in shapes[a:b + 1]:
            for k in range(1, lo + 1): ring[k].x *= 1 + (g['mass'] - 1) * math.sin(math.pi * k / (lo + 1))
    half = [[m_.point(p) for p in s] for s in shapes]
    rings = []
    for h in half:
        mirrored = [m_.point((-m_.v[i].x, m_.v[i].y, m_.v[i].z)) for i in h[1:-1]]
        rings.append(h + mirrored[::-1])                    # 2m points: back, right side, belly, left side
    gone = {(i, k) for a, b in spans for i in range(a, b) for k in [*range(lo, hi), *(n - 1 - x for x in range(lo, hi))]}
    for i in range(len(rings) - 1):
        for k in range(n):
            if (i, k) not in gone: m_.faces([(rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k])], 'body')
    # the two ends: a fan of quads round a point on the middle line (m is even, so no triangle is left over)
    for ring, part in ((rings[0], 'first end'), (rings[-1], 'last end')):
        c = m_.point((m_.v[ring[0]] + m_.v[ring[m]]) / 2)
        m_.faces([(c, ring[k], ring[(k + 1) % n], ring[(k + 2) % n]) for k in range(0, n, 2)], part)
    joints, outlines = {}, []
    for g, (a, b) in zip(legs, spans):
        loop = [rings[i][lo] for i in range(a, b + 1)] + [rings[b][k] for k in range(lo + 1, hi + 1)] + \
               [rings[i][hi] for i in range(b - 1, a - 1, -1)] + [rings[a][k] for k in range(hi - 1, lo, -1)]
        # where each point of the hole's rim sits on it, (outward, along Y) from -1 to 1, read from the strip and not from where it happens to be
        far, near = stations[a][1][0], stations[b][1][0]; along = lambda i: (2 * stations[i][1][0] - far - near) / (abs(far - near) or 1)
        out = lambda k: (lo + hi - 2 * k) / (hi - lo)
        rim = [(1, along(i)) for i in range(a, b + 1)] + [(out(k), along(b)) for k in range(lo + 1, hi + 1)] + \
              [(-1, along(i)) for i in range(b - 1, a - 1, -1)] + [(out(k), along(a)) for k in range(hi - 1, lo, -1)]
        belly = sorted([stations[a][1], stations[b][1]])      # the front one first, whichever way the strip runs
        for side in (1, -1):
            ids = loop if side == 1 else [_twin(rings, i, n) for i in loop]
            name = f'{g["end"]} leg'
            chain = _joints(g, stations, [m_.v[i] for i in ids], side)
            _grow(m_, ids, chain, [math.atan2(v, side * u) for u, v in rim], name)
            joints[f'{g["end"]}.{"L" if side == 1 else "R"}'] = {j[0]: [round(j[1][0], 4), round(j[1][1], 4), round(j[1][2], 4)] for j in chain}
        flat = [(j[1][1], j[1][2], j[3]) for j in _joints(g, stations, [m_.v[i] for i in loop], 1)]
        outlines.append([belly[0], *[(y - d, z) for y, z, d in flat], *[(y + d, z) for y, z, d in flat[::-1]], belly[1]])
    return joints, outlines


def _twin(rings, i, n):
    """The mirror of a point of the trunk."""
    for r in rings:
        if i in r: return r[(n - r.index(i)) % n]
    raise AssertionError('a point that is on no ring')


def _joints(g, stations, loop, side):
    """[(name, (x, y, z), half width, half depth)] of a leg, from the top down."""
    xs = [abs(p.x) for p in loop]; cx = (min(xs) + max(xs)) / 2
    i, f = _at_belly(stations, g['y']); z = _mix(stations[i], stations[i + 1], f)[1][1]
    if z <= 0: raise ValueError(f'the belly at y={g["y"]:.3g} is at z={z:.3g}: the body needs room over the floor for a leg')
    x = cx if g['x'] is None else g['x']
    if g['joints'] is not None:
        chain = [(name, (side * x, y, zz), w, d) for name, y, zz, w, d in g['joints']]
        if abs(chain[-1][1][2]) > 1e-6: raise ValueError(f'the last joint of a leg is its sole: put it on the floor (z=0), not at z={chain[-1][1][2]:.3g}')
    else:
        chain = []
        for name, dy, zz, w, d in STANCES[(g['stance'], g['end'])]:
            hz = g['width']; share = 1 if name == 'sole' else min(1.0, max(0.0, 1 - zz))
            at = cx + (x - cx) * max(share, .35 if name == 'elbow' else 0); wide = w * hz
            if not chain: wide = min(wide, max(max(xs) - at, 0) * 1.15 or wide)      # the top ring stays inside the body, or it stands out as a ledge
            chain.append((name, (side * at, g['y'] + dy * z, zz * z), wide, d * hz))
    low = min(p.z for p in loop)
    if chain[0][1][2] >= low: chain[0] = (chain[0][0], (chain[0][1][0], chain[0][1][1], low * .9), *chain[0][2:])
    widest = min(w for _, _, w, _ in chain)
    if widest > abs(x) * 1.6 and x: raise ValueError(f'the leg at y={g["y"]:.3g} is so wide that the left and right feet run into each other: make width= smaller or x= larger')
    return chain


def _grow(m_, ids, chain, angles, part):
    """Rings from the hole in the belly down through the joints, the sole capped flat. angles: round the leg, one for each point of the hole."""
    mc = max(abs(math.cos(a)) for a in angles); ms = max(abs(math.sin(a)) for a in angles)
    above = ids
    for _, (x, y, z), w, d in chain:
        ring = [m_.point((x + w * math.cos(a) / mc, y + d * math.sin(a) / ms, z)) for a in angles]
        m_.faces(_bands(above, ring), part); above = ring
    m_.faces(_cap(above), part)


# ------------------------------------------------------------------ the object, and what it cost
def _object(name, m_, material=None, origin=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name); origin = Vector(origin)
    mesh.from_pydata([tuple(v - origin) for v in m_.v], [], m_.f); mesh.update()
    bm = bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')     # what lay inside a hole a leg grew from
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(mesh); bm.free()
    names = list(dict.fromkeys(m_.part))
    mesh.attributes.new('part', 'INT', 'FACE').data.foreach_set('value', [names.index(p) for p in m_.part])
    mesh.polygons.foreach_set('use_smooth', [False] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh); bpy.context.scene.collection.objects.link(obj); obj.matrix_world = Matrix.Translation(origin)
    if material: mesh.materials.append(material)
    obj['lowpoly'] = True; obj['parts'] = names
    return obj


def _done(obj, budget, quiet, said=''):
    got = spent(obj); obj['budget'] = budget or 0
    if not quiet:
        print(f'{obj.name}: {got["triangles"]:,} triangles' + (f' of {budget:,}' if budget else '') + said + ': ' + ', '.join(f'{k} {v:,}' for k, v in got['where'].items()))
    return obj


def spent(objects):
    """{'triangles': all, 'where': {part: triangles}} of one object or several, counted from the faces as they are (modifiers not applied:
    mesh_check.check(budget=) counts those)."""
    objects = [objects] if isinstance(objects, bpy.types.Object) else list(objects)
    where = {}
    for o in objects:
        names = list(o.get('parts', [])); a = o.data.attributes.get('part'); many = len(objects) > 1
        for i, p in enumerate(o.data.polygons):
            part = names[a.data[i].value] if a and a.data[i].value < len(names) else o.name
            key = f'{o.name} {part}' if many and part != o.name else part
            where[key] = where.get(key, 0) + p.loop_total - 2
    return {'triangles': sum(where.values()), 'where': where}


def _fit(name, budget, choices, build):
    """The richest choice whose mesh stays inside the budget."""
    if budget is not None and not budget > 0: raise ValueError(f'budget={budget}: give a number of triangles above 0, or None for no limit')
    last = None
    for c in choices:
        m_, extra = build(c); last = m_.triangles()
        if budget is None or last <= budget: return m_, extra, c
    raise ValueError(f'{name} needs at least {last:,} triangles at its coarsest, over the budget of {budget:,}: raise budget= to {last:,}, or give it fewer stations, joints or legs')


def from_side_outline(name, points, widths, legs=(), budget=None, sides=12, round=.85, material=None, quiet=False):
    """The strip method: one strip of quads along the trunk, drawn from its side.

    points: the loops across the body in order from one end to the other (tail to nose, say), one where the outline bends. Each is
    (y, z_low, z_high), or for a neck or a head that leans ((y, z) on the back line, (y, z) on the belly line). Seen from the side the
    mesh has exactly this outline. widths: how wide the body is at each loop, one for each; widest at the ribs. legs: lp.leg(...) each;
    every one is a pair, left and right, out of the belly faces. sides: round the body at most, 8, 12 or 16. round: 1 is an ellipse,
    less is boxier. The result is one closed mesh of quads; obj['joints'] holds where the leg joints are."""
    points, widths = list(points), list(widths)
    if len(points) < 2: raise ValueError('a strip needs two loops or more: give points=[(y, z_low, z_high), ...]')
    if len(widths) != len(points): raise ValueError(f'{len(points)} points and {len(widths)} widths: give one width for each loop')
    if min(widths) <= 0: raise ValueError('every width is above 0 metres: a loop of no width pinches the body to a sheet')
    if sides not in (8, 12, 16): raise ValueError(f'sides={sides}: take 8, 12 or 16 (a multiple of four, so the ends close with quads)')
    given = [_station(p, w) for p, w in zip(points, widths)]
    if any(math.dist(s[0], s[1]) <= 0 for s in given): raise ValueError('a loop whose back and belly point are the same has no height: move one')
    legs = list(legs)

    def build(choice):
        m, across = choice; stations = list(given); spans = _cut_for_legs(stations, legs); m_ = _Mesh()
        return m_, _trunk(m_, stations, spans, legs, m, across, round)

    choices = [c for c in ((8, 2), (6, 1), (4, 1)) if c[0] <= sides // 2]      # (half the sides, how many of them a leg leaves from: low ones, by the belly)
    m_, (joints, legs_out), (m, across) = _fit(name, budget, choices, build)
    obj = _object(name, m_, material)
    obj['joints'] = joints
    outline = [s[0] for s in given] + [s[1] for s in given[::-1]]
    obj['outline'] = [[list(map(float, p)) for p in poly] for poly in [outline, *legs_out]]
    return _done(obj, budget, quiet, f', {2 * m} sides round')


def ring_body(name, profile_side, profile_top, rings=8, legs=(), upright=False, budget=None, sides=12, round=.85, material=None, quiet=False):
    """A body from two profiles that need not share their points. profile_side: [(t, low, high), ...]; profile_top: [(t, width), ...]; t runs
    along Y, and low and high are heights, or with upright=True t is the height and low and high are the front and back in Y (a mascot, an
    egg, a sack). rings loops are spread along t, on top of the points of both profiles. Then from_side_outline."""
    side = sorted((tuple(map(float, p)) for p in profile_side)); top = sorted((tuple(map(float, p)) for p in profile_top))
    if len(side) < 2 or len(top) < 2: raise ValueError('each profile needs two points or more')
    if upright and legs: raise ValueError('legs grow out of the belly of a body that lies along Y: for an upright one build them with lp.limb')
    first, last = side[0][0], side[-1][0]

    def at(profile, t):
        for a, b in zip(profile, profile[1:]):
            if t <= b[0]: f = max(0, (t - a[0]) / (b[0] - a[0] or 1)); return [x + (y - x) * f for x, y in zip(a, b)]
        return list(profile[-1])

    own = sorted({*(p[0] for p in side), *(p[0] for p in top if first < p[0] < last)}); room = (last - first) / (rings + 1)
    even = [first + room * k for k in range(1, rings + 1)]    # the profiles' own points all stay; an even loop too close to one is left out
    keep = sorted(own + [t for t in even if min(abs(t - p) for p in own) > room * .35])
    points = [((at(side, t)[2], t), (at(side, t)[1], t)) if upright else (t, at(side, t)[1], at(side, t)[2]) for t in keep]
    return from_side_outline(name, points, [at(top, t)[1] for t in keep], legs, budget, sides, round, material, quiet)


def _frames(points):
    """(u, v) across the path at each point, mitred at the bends; u stays as near X as it can."""
    out = []
    for i, p in enumerate(points):
        into = (p - points[i - 1]).normalized() if i else None
        on = (points[i + 1] - p).normalized() if i + 1 < len(points) else None
        t = ((into or on) + (on or into)).normalized()
        u = Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0))
        u = (u - t * u.dot(t)).normalized()
        out.append((u, t.cross(u)))
    return out


def limb(name, points, sides=12, mirror=False, budget=None, material=None, quiet=False):
    """A tube of quads through the joints, closed at both ends: a tail, an ear, a horn, an eye, an arm. points: [(x, y, z, r), ...] or
    (x, y, z, r_wide, r_deep), one loop at each. mirror=True adds the twin on the other side of X = 0. sides: at most, an even number of
    4 or more; fewer are taken when the budget asks. An end at z = 0 is a flat sole."""
    pts = [tuple(map(float, p)) for p in points]
    if len(pts) < 2: raise ValueError('a limb needs two points or more, each (x, y, z, radius)')
    if any(len(p) not in (4, 5) or min(p[3:]) <= 0 for p in pts): raise ValueError('each point of a limb is (x, y, z, radius) or (x, y, z, wide, deep), radii above 0')
    if sides < 4 or sides % 2: raise ValueError(f'sides={sides}: an even number of 4 or more, so the ends close with quads')
    path = [Vector(p[:3]) for p in pts]
    if any((b - a).length < 1e-6 for a, b in zip(path, path[1:])): raise ValueError('two points of a limb are in one place: take one out')
    if mirror and all(abs(p[0]) < 1e-6 for p in pts): raise ValueError('a limb on the middle line needs no mirror: leave mirror=False')

    def build(n):
        m_ = _Mesh(); frames = _frames(path)
        for sign in (1, -1) if mirror else (1,):
            prev = None
            for p, (u, v), raw in zip(path, frames, pts):
                wide, deep = raw[3], raw[-1]
                angles = [2 * math.pi * (k + .5) / n for k in range(n)]
                mc = max(abs(math.cos(a)) for a in angles); ms = max(abs(math.sin(a)) for a in angles)
                cos_sin = [(math.cos(a) / mc, math.sin(a) / ms) for a in angles]
                ring = [p + u * (c * wide) + v * (s * deep) for c, s in cos_sin]
                if abs(p.z) < 1e-9 and (p is path[0] or p is path[-1]): ring = [Vector((q.x, q.y, 0)) for q in ring]
                ids = [m_.point((sign * q.x, q.y, q.z)) for q in ring]
                if prev is None: m_.faces(_cap(ids), name)
                else: m_.faces(_bands(prev, ids), name)
                prev = ids
            m_.faces(_cap(prev), name)
        return m_, None

    m_, _, n = _fit(name, budget, [s for s in (16, 12, 10, 8, 6, 4) if s <= sides], build)
    return _done(_object(name, m_, material, (0 if mirror else pts[0][0], *pts[0][1:3])), budget, quiet, f', {n} sides round')      # turns about its first joint


def shell(name, obj, where, thickness, lift=0.0, move=None, budget=None, material=None, quiet=False):
    """A thing grown from the body's own faces, so that it follows the surface exactly: a wing, a hood, a collar, a mane, a saddle.
    where(centre, normal, part) picks the faces; they are copied, lifted `lift` off the body, made `thickness` thick and closed at the rim.
    move(co, outer) -> co may then pull points about (the tip of a wing, the peak of a hood)."""
    picked = [p for p in obj.data.polygons if where(obj.matrix_world @ p.center, (obj.matrix_world.to_3x3() @ p.normal).normalized(), _part_of(obj, p))]
    if not picked: raise ValueError(f'{name}: where picked no face of {obj.name}. It gets (centre, normal, part); parts: {", ".join(obj.get("parts", [obj.name]))}')
    if not thickness > 0: raise ValueError(f'thickness={thickness}: a shell is closed, so it needs a thickness above 0 metres')
    if lift < 0: raise ValueError(f'lift={lift}: the inner side would lie inside the body, which then shows through in stripes. Take 0 or more')
    normals = {}
    for p in picked:
        for v in p.vertices: normals[v] = normals.get(v, Vector()) + p.normal * p.area
    m_ = _Mesh(); ids = {}
    for v, n in normals.items():
        n = n.normalized(); base = obj.matrix_world @ (obj.data.vertices[v].co + n * lift); out = obj.matrix_world @ (obj.data.vertices[v].co + n * (lift + thickness))
        if move: base, out = Vector(move(base, False)), Vector(move(out, True))
        ids[v] = (m_.point(base), m_.point(out))
    edges = {}
    for p in picked:
        v = list(p.vertices)
        m_.faces([tuple(ids[i][1] for i in v), tuple(ids[i][0] for i in v[::-1])], name)
        for a, b in zip(v, v[1:] + v[:1]): edges[(a, b)] = edges.get((a, b), 0) + 1
    m_.faces([(ids[b][1], ids[a][1], ids[a][0], ids[b][0]) for a, b in edges if (b, a) not in edges], name)
    if budget is not None and m_.triangles() > budget: raise ValueError(f'{name} would take {m_.triangles():,} triangles, over the budget of {budget:,}: raise budget=, or pick fewer faces with where=')
    lo, hi = [min(v[k] for v in m_.v) for k in range(3)], [max(v[k] for v in m_.v) for k in range(3)]
    return _done(_object(name, m_, material, [(a + b) / 2 for a, b in zip(lo, hi)]), budget, quiet)


def _part_of(obj, p):
    names = list(obj.get('parts', [])); a = obj.data.attributes.get('part')
    return names[a.data[p.index].value] if a and a.data[p.index].value < len(names) else obj.name


# ------------------------------------------------------------------ colour without textures
def _linear(hexed):
    h = hexed.lstrip('#')
    if len(h) != 6 or any(c not in '0123456789abcdefABCDEF' for c in h): raise ValueError(f'colour {hexed!r}: give it as #rrggbb')
    return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))]


def colour(obj, hexed, where=None):
    """Give faces a flat colour: a material of that colour, shared by every object that asks for the same one. where(centre, normal, part)
    picks the faces; without it all of them."""
    name = 'flat ' + hexed.lower(); m = bpy.data.materials.get(name)
    if not m:
        linear = _linear(hexed); m = bpy.data.materials.new(name); m.use_nodes = True
        bsdf = m.node_tree.nodes['Principled BSDF']; bsdf.inputs['Base Color'].default_value = (*linear, 1); bsdf.inputs['Roughness'].default_value = .85
        m.diffuse_color = (*linear, 1); m['hex'] = hexed.lower()
    slots = obj.data.materials
    picked = [p for p in obj.data.polygons if where is None or where(obj.matrix_world @ p.center, (obj.matrix_world.to_3x3() @ p.normal).normalized(), _part_of(obj, p))]
    if where is not None and not picked: raise ValueError(f'colour {hexed} on {obj.name}: where picked no face. It gets (centre, normal, part); parts: {", ".join(obj.get("parts", [obj.name]))}')
    if not len(slots) and where is not None and hexed.lower() != '#b0b0b0': colour(obj, '#b0b0b0')      # what is not picked stays grey, not this colour
    if m.name not in [x.name for x in slots if x]: slots.append(m)
    k = [x.name if x else '' for x in slots].index(m.name)
    for p in picked: p.material_index = k
    return obj


def palette(objects, path, cell=16):
    """One picture of colour swatches for all these objects in place of their flat materials: each face's UVs are shrunk onto the swatch of
    its colour, and the objects share one material. -> the material. path: where the PNG goes (one draw call in an engine)."""
    objects = [objects] if isinstance(objects, bpy.types.Object) else list(objects)
    colours = []
    for o in objects:
        mats = list(o.data.materials)
        if not mats or any(not x or 'hex' not in x for x in mats): raise ValueError(f'{o.name}: palette() takes the flat colours that colour() gave; colour every face of it first')
        colours += [mats[p.material_index]['hex'] for p in o.data.polygons]
    used = list(dict.fromkeys(colours)); cols = math.ceil(math.sqrt(len(used))); rows = math.ceil(len(used) / cols)
    w, h = cols * cell, rows * cell
    img = bpy.data.images.new(os.path.splitext(os.path.basename(path))[0], w, h, alpha=True)
    px = [0.0, 0.0, 0.0, 1.0] * (w * h)
    for i, hexed in enumerate(used):
        rgb = [int(hexed[k:k + 2], 16) / 255 for k in (1, 3, 5)]
        for y in range(i // cols * cell, (i // cols + 1) * cell):
            for x in range(i % cols * cell, (i % cols + 1) * cell): px[4 * (y * w + x):4 * (y * w + x) + 3] = rgb
    img.pixels.foreach_set(px); img.filepath_raw = os.path.abspath(path); img.file_format = 'PNG'; img.save()
    m = bpy.data.materials.new('palette'); m.use_nodes = True
    nodes = m.node_tree.nodes; tex = nodes.new('ShaderNodeTexImage'); tex.image = img; tex.interpolation = 'Closest'
    bsdf = nodes['Principled BSDF']; bsdf.inputs['Roughness'].default_value = .85; m.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    for o in objects:
        mats = [x['hex'] for x in o.data.materials]
        uv = o.data.uv_layers.get('palette') or o.data.uv_layers.new(name='palette')
        for p in o.data.polygons:
            i = used.index(mats[p.material_index]); u = (i % cols + .5) * cell / w; v = (i // cols + .5) * cell / h
            n = p.loop_total
            for k, loop in enumerate(p.loop_indices):         # a little island inside the swatch, not a point: tools take a face without area in the picture for a fault
                a = 2 * math.pi * k / n; uv.data[loop].uv = (u + math.cos(a) * cell * .2 / w, v + math.sin(a) * cell * .2 / h)
        o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.material_index = 0
    return m


# ------------------------------------------------------------------ reference pictures
def reference(picture, view, height, top=None, sole=None, middle=None, fade=.25, away=None):
    """A front or side drawing or photograph as a faded, locked plane that renders never show, at the right size. view: 'front' (seen from
    -Y) or 'side' (seen from +X, the subject's nose to the left). height: of the subject, metres. top, sole: the picture rows of its highest
    and lowest point, counted from the top (else the picture is taken as cropped to the subject). middle: the picture column of the middle
    line (front) or of Y = 0 (side), else the picture's centre. Measuring the drawing and laying renders over it is drawing.py's work
    (blender-art-director), not this."""
    if view not in ('front', 'side'): raise ValueError(f"view={view!r}: 'front' or 'side'")
    if not height > 0: raise ValueError(f'height={height}: the height of the subject in metres')
    if not os.path.isfile(picture): raise ValueError(f'no picture at {picture}: give the path of the front or side image')
    img = bpy.data.images.load(os.path.abspath(picture)); w, h = img.size
    if not w or not h: raise ValueError(f'{picture} did not load as a picture: save it as PNG or JPEG')
    top = 0 if top is None else top; sole = h if sole is None else sole; middle = w / 2 if middle is None else middle
    if not 0 <= top < sole <= h: raise ValueError(f'top={top} and sole={sole}: rows counted from the top of a picture {h} high, top above sole')
    mm = height / (sole - top); away = height * 1.5 if away is None else away
    e = bpy.data.objects.new(f'reference {view}', None); bpy.context.scene.collection.objects.link(e)
    e.empty_display_type = 'IMAGE'; e.data = img; e.empty_display_size = max(w, h) * mm
    e.empty_image_offset = (-middle / w, -(h - sole) / h)    # so that the object's origin is the sole of the middle line
    e.use_empty_image_alpha = True; e.color[3] = fade; e.empty_image_depth = 'BACK'
    e.rotation_euler = (math.pi / 2, 0, 0) if view == 'front' else (math.pi / 2, 0, math.pi / 2)
    e.location = (0, away, 0) if view == 'front' else (-away, 0, 0)
    e.hide_render = True; e.hide_select = True
    e.lock_location = e.lock_rotation = e.lock_scale = (True, True, True)
    return e


# ------------------------------------------------------------------ did it keep the outline?
def silhouette(objects, size=400, box=None):
    """The side view (looking along X) of the objects as a picture of booleans, rows from the top, and its box (y0, z0, y1, z1)."""
    import numpy as np
    objects = [objects] if isinstance(objects, bpy.types.Object) else list(objects)
    dg = bpy.context.evaluated_depsgraph_get(); polys = []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); M = o.matrix_world; co = [M @ v.co for v in me.vertices]
        polys += [[(co[i].y, co[i].z) for i in p.vertices] for p in me.polygons]; ev.to_mesh_clear()
    return _draw(polys, size, box or _box(polys))


def _box(polys):
    ys = [p[0] for q in polys for p in q]; zs = [p[1] for q in polys for p in q]; m = .03 * max(max(ys) - min(ys), max(zs) - min(zs))
    return (min(ys) - m, min(zs) - m, max(ys) + m, max(zs) + m)


def _draw(polys, size, box):
    import numpy as np
    y0, z0, y1, z1 = box; step = max(y1 - y0, z1 - z0) / size
    w, h = max(1, math.ceil((y1 - y0) / step)), max(1, math.ceil((z1 - z0) / step))
    out = np.zeros((h, w), bool); ys = y0 + (np.arange(w) + .5) * step; zs = z1 - (np.arange(h) + .5) * step
    for q in polys:                                           # even-odd crossing, one polygon at a time: any shape, any winding
        lo = np.searchsorted(-zs, -max(p[1] for p in q)); hi = np.searchsorted(-zs, -min(p[1] for p in q), 'right')
        for r in range(lo, hi):
            cross = sorted(a[0] + (zs[r] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]) for a, b in zip(q, q[1:] + q[:1]) if (a[1] > zs[r]) != (b[1] > zs[r]))
            for a, b in zip(cross[::2], cross[1::2]): out[r, (ys >= a) & (ys <= b)] = True
    return out, box


def compare(objects, outline=None, size=600, most=.03, quiet=False):
    """How far the side view of the mesh agrees with the outline it was built from (or the one given: polygons of (y, z), or one polygon).
    -> {'agree': share of the union covered by both, 'missing', 'extra': shares of the outline's area, 'notes': []}. A should fix when more
    than `most` of the outline is missing or extra."""
    objects = [objects] if isinstance(objects, bpy.types.Object) else list(objects)
    if outline is None:
        outline = [list(map(tuple, q)) for o in objects for q in o.get('outline', [])]
        if not outline: raise ValueError('none of these objects remembers an outline: give outline=[(y, z), ...], the shape it should have')
    elif outline and not isinstance(outline[0][0], (list, tuple)): outline = [list(outline)]
    mine, box = silhouette(objects, size)
    box = _box([*outline, [(box[0], box[1]), (box[2], box[3])]])
    mine = silhouette(objects, size, box)[0]; want = _draw([list(map(tuple, q)) for q in outline], size, box)[0]
    area = max(1, want.sum()); missing = float((want & ~mine).sum() / area); extra = float((mine & ~want).sum() / area)
    notes = []
    if missing > most: notes.append(finding.should(f'{missing:.1%} of the outline is not covered by the mesh', 'Move the loops onto the outline, one where it bends'))
    if extra > most: notes.append(finding.should(f'{extra:.1%} more than the outline sticks out of it', 'Pull the parts in, or put them into the outline'))
    finding.done(notes, ', '.join(o.name for o in objects), 'lowpoly.compare', quiet, f'outline: {missing:.1%} missing, {extra:.1%} extra')
    return {'agree': float((want & mine).sum() / max(1, (want | mine).sum())), 'missing': missing, 'extra': extra, 'notes': notes}
