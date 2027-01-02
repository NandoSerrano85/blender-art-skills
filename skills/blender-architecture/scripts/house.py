"""A house from a plan: walls with thickness, openings with frames, sills, lintels and glass, floors, ceilings, roofs and what hangs on them.

    import house
    p = house.Plan([(0, 0), (8, 0), (8, 6), (0, 6)], storeys=2)       # the outer face of the walls, in metres
    p.door(0, at=4.0)                                                 # wall 0 runs from the first point to the second; `at` from its first point
    p.window(0, at=1.6); p.window(0, at=1.6, storey=1)
    p.partition((4.5, 0), (4.5, 6)); p.door('p0', at=2.0)              # an inner wall, from outline to outline
    p.roof('gable', pitch=40); p.chimney(); p.steps()
    house.build(p, name='cottage')                                    # -> {part: [objects]}, all under one empty of that name

The walls are built round their openings, never cut: every wall is a stack of six-sided cells on shared points, and a face that two cells
have is left out. So there are no boolean scraps, corners meet once, and no point sits in the middle of a neighbour's edge. The sizes that
are not given come from research_notes/Architecture/note.md in the repository, and are this repository's choice where it says so."""
import math, random
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'house.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import bmesh
import numpy as np
from mathutils import Matrix, Vector

EPS = 1e-5
SLAB, ROOF_THICK, FRAME, RECESS, FRAME_DEPTH, THRESHOLD = .3, .1, .06, .1, .07, .02
LINTEL, SILL, PROUD = .15, .06, .05
# The sizes a plan takes when it names none, by country style: a house of another country brings its own row. Metres and degrees.
SIZES = {'england': dict(storey=2.7, wall=.3, partition=.1, plinth=.3, door=(.96, 2.1), window=(1.1, 1.2), sill=.9, pitch=40, overhang=.3, verge=.15)}
# what a texture of a material covers, in metres, and the units in it across and up: (width, height, units across, units up)
TEXTURES = {'brick': (.9, .9, 4, 12), 'tile': (1.2, 1.035, 4, 3), 'boards': (.6, 2.4, 4, 1), 'render': (2.0, 2.0, 0, 0), 'plaster': (2.0, 2.0, 0, 0)}
COLOURS = {'brick': (.47, .16, .09), 'render': (.80, .74, .62), 'plaster': (.82, .79, .73), 'tile': (.16, .07, .06), 'ridge': (.22, .08, .055), 'lead': (.16, .18, .21), 'cloth': (.72, .62, .45), 'boards': (.36, .21, .10),
           'stone': (.52, .48, .40), 'wood': (.75, .72, .65), 'door': (.05, .16, .14), 'glass': (.45, .60, .68), 'metal': (.05, .055, .06), 'pot': (.42, .14, .08)}


def _down(v): return math.floor(v * 100 + 1e-6) / 100


def _v2(p): return Vector((float(p[0]), float(p[1])))


def _cross(a, b): return a.x * b.y - a.y * b.x


def _segments_cross(a, b, c, d):
    """True when the two segments meet anywhere but at a shared end."""
    r, s = b - a, d - c; den = _cross(r, s)
    if abs(den) < 1e-9:
        if abs(_cross(c - a, r)) > 1e-7: return False
        t = sorted(((c - a).dot(r) / r.length_squared, (d - a).dot(r) / r.length_squared)); return t[1] > EPS and t[0] < 1 - EPS
    t, u = _cross(c - a, s) / den, _cross(c - a, r) / den
    return -EPS < t < 1 + EPS and -EPS < u < 1 + EPS and not ((t < EPS or t > 1 - EPS) and (u < EPS or u > 1 - EPS))


class Wall:
    def __init__(s, name, a, b, t, n=None):
        s.name, s.a, s.b, s.t = name, a, b, t; s.L = (b - a).length; s.d = (b - a) / s.L
        s.n = n if n is not None else Vector((-s.d.y, s.d.x))       # the face side: outward for an outer wall
        s.inner = [0.0, s.L]                                        # where the inner face begins and ends (mitres move it)

    def at(s, x, depth=0.0):
        """The plan point x metres along the wall, `depth` metres behind its face."""
        return s.a + s.d * x - s.n * depth


def _square(pts, slack=.005):
    """A plan whose walls are square to each other within `slack` metres over each wall (a turned plan typed in whole millimetres) is made exactly
    square, so that walls and roof are built from the same straight lines. Any other plan comes back as it is."""
    if len(pts) < 4: return pts
    edges = [(q.x - p.x, q.y - p.y) for p, q in zip(pts, pts[1:] + pts[:1])]
    turn = [(math.hypot(x, y), 4 * math.atan2(y, x)) for x, y in edges]
    angle = math.atan2(sum(n * math.sin(a) for n, a in turn), sum(n * math.cos(a) for n, a in turn)) / 4
    c, sn = math.cos(angle), math.sin(angle); uv = [(p.x * c + p.y * sn, p.y * c - p.x * sn) for p in pts]
    n = len(pts); axis = []; off = 0.0
    for i in range(n):
        du, dv = uv[(i + 1) % n][0] - uv[i][0], uv[(i + 1) % n][1] - uv[i][1]
        if min(abs(du), abs(dv)) > slack: return pts
        axis.append(0 if abs(du) >= abs(dv) else 1); off = max(off, min(abs(du), abs(dv)))
    if off < 1e-5: return pts                                           # square already
    keep = [i for i in range(n) if axis[i] != axis[i - 1]]             # a point in the middle of a wall is no corner
    if len(keep) < 4: return pts
    line = []                                                          # for each wall the one coordinate it keeps
    for k, i in enumerate(keep):
        j = keep[(k + 1) % len(keep)]; other = 1 - axis[i]; line.append((other, (uv[i][other] + uv[j][other]) / 2))
    out = []
    for k in range(len(keep)):
        at = dict((line[k - 1], line[k])); out.append(Vector((at[0] * c - at[1] * sn, at[0] * sn + at[1] * c)))
    return out


class Plan:
    """The plan of a house. Nothing is built until house.build; every method refuses in words what cannot be built."""

    def __init__(self, points, storeys=1, storey=None, wall=None, partition_wall=None, plinth=None, walls='brick', upper=None, knee=0.0, curtains=True, style='england', seed=1):
        self.seed = seed
        if style not in SIZES: raise ValueError(f'there are no sizes for the style {style!r}: {", ".join(SIZES)}; add a row to house.SIZES')
        S = SIZES[style]; storey, wall = S['storey'] if storey is None else storey, S['wall'] if wall is None else wall
        partition_wall, plinth = S['partition'] if partition_wall is None else partition_wall, S['plinth'] if plinth is None else plinth
        if knee and not .4 <= knee <= 1.8: raise ValueError(f'a knee wall of {knee} m: 0.4 to 1.8 m, or none')
        pts = [_v2(p) for p in points]
        pts = [p for i, p in enumerate(pts) if (p - pts[i - 1]).length >= 1e-3] if len(pts) > 1 else pts
        pts = _square(pts)
        straight = lambda a, b, c: abs(_cross((b - a).normalized(), (c - b).normalized())) < 1e-6 and (b - a).dot(c - b) > 0
        pts = [p for i, p in enumerate(pts) if not straight(pts[i - 1], p, pts[(i + 1) % len(pts)])]      # a point in the middle of a wall is no corner
        if len(pts) < 3: raise ValueError('a plan needs three points or more')
        if storeys < 1 or int(storeys) != storeys: raise ValueError('storeys is a whole number from 1')
        if walls not in ('brick', 'render') or upper not in (None, 'brick', 'render'): raise ValueError('walls and upper are "brick" or "render"')
        if not .08 <= wall <= 1.0: raise ValueError(f'an outer wall of {wall} m: walls here are 0.08 to 1.0 m thick')
        if not .05 <= partition_wall <= .6: raise ValueError(f'a partition of {partition_wall} m: partitions are 0.05 to 0.6 m thick')
        if storey - SLAB < 2.2: raise ValueError(f'a storey of {storey} m leaves {storey - SLAB:.2f} m under the ceiling; give 2.55 or more')
        if not (plinth == 0 or .05 <= plinth <= 1.5): raise ValueError(f'a plinth of {plinth} m: 0, or 0.05 to 1.5 m')
        n = len(pts)
        for i in range(n):
            if (pts[(i + 1) % n] - pts[i]).length < 2 * wall: raise ValueError(f'wall {i} is shorter than twice the wall thickness')
            for j in range(i + 1, n):
                if _segments_cross(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]): raise ValueError(f'walls cross: wall {i} and wall {j}')
        area = sum(_cross(pts[i], pts[(i + 1) % n]) for i in range(n)) / 2
        self.points, self.storeys, self.storey, self.t, self.pt, self.plinth, self.finish = pts, int(storeys), float(storey), float(wall), float(partition_wall), float(plinth), walls
        self.upper = upper or walls; self.knee, self.curtains, self.sizes = float(knee), bool(curtains), S
        self.turn = 1 if area > 0 else -1; self.walls = []
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]; d = (b - a).normalized()
            self.walls.append(Wall(i, a, b, float(wall), Vector((d.y, -d.x)) * self.turn))
        self.corners = []                                           # the inner point at each corner
        for i in range(n):
            p, q = self.walls[i - 1], self.walls[i]; den = _cross(p.d, q.d); a = p.at(0, wall); b = q.at(0, wall)
            if abs(den) < 1e-6:
                if p.d.dot(q.d) < 0: raise ValueError(f'wall {i} turns straight back')
                c = b
            else: c = a + p.d * (_cross(b - a, q.d) / den)
            self.corners.append(c)
        for i, w in enumerate(self.walls):
            w.inner = [(self.corners[i] - w.a).dot(w.d), (self.corners[(i + 1) % n] - w.a).dot(w.d)]
            if w.inner[1] - w.inner[0] < .05: raise ValueError(f'wall {i} is too short for a wall this thick at its corners')
        for i in range(n):
            for j in range(i + 1, n):
                if _segments_cross(self.corners[i], self.corners[(i + 1) % n], self.corners[j], self.corners[(j + 1) % n]):
                    raise ValueError(f'walls cross inside: walls {i} and {j} are closer than their thickness')
        self.partitions, self.openings, self._roof, self._chimneys, self._steps, self._porch = [], [], None, [], [], []

    def height(self):
        """From the floor to the head of the outer walls. knee: how far they stand over the top storey, into a loft under the roof."""
        return self.storey * self.storeys + self.knee

    def wall(self, key):
        if isinstance(key, str):
            for p in self.partitions:
                if p['wall'].name == key: return p['wall']
        elif 0 <= key < len(self.walls): return self.walls[key]
        raise ValueError(f'there is no wall {key!r}: outer walls are 0 to {len(self.walls) - 1}, partitions "p0", "p1" in the order given')

    def partition(self, a, b, storey=0):
        """An inner wall whose centre line runs from a to b; both ends on the outline."""
        a, b = _v2(a), _v2(b); name = f'p{len(self.partitions)}'
        if not 0 <= storey < self.storeys: raise ValueError(f'{name}: there is no storey {storey}')
        if (b - a).length < .5: raise ValueError(f'{name} is shorter than half a metre')
        d = (b - a).normalized(); side = Vector((-d.y, d.x)) * self.pt / 2; ends = []
        for p, way in ((a, d), (b, -d)):
            hit = [w for w in self.walls if abs(_cross(p - w.a, w.d)) < .006 and -EPS < (p - w.a).dot(w.d) < w.L + EPS]
            if not hit: raise ValueError(f'{name}: the end ({p.x:g}, {p.y:g}) is not on the outline; a partition runs from one outer wall to another')
            w = hit[0]
            if len(hit) > 1 or abs(_cross(way, w.d)) < .5: raise ValueError(f'{name}: it meets wall {w.name} at a corner or too flat; move the end')
            xs = []
            for s in (side, -side):
                inner = w.at(0, w.t); k = _cross(inner - (a + s), w.d) / _cross(d, w.d); q = a + s + d * k; xs.append((q - w.a).dot(w.d))
            if min(xs) < w.inner[0] + .02 or max(xs) > w.inner[1] - .02: raise ValueError(f'{name}: it meets wall {w.name} in its corner; move the end away')
            ends.append((w.name, min(xs), max(xs), [w.at(x, w.t) for x in xs]))
        for q in self.partitions:
            if q['storey'] == storey and _segments_cross(a, b, q['wall'].a, q['wall'].b): raise ValueError(f'walls cross: {name} and {q["wall"].name}')
            if q['storey'] == storey and any(e[0] == f[0] and e[1] < f[2] + .02 and f[1] < e[2] + .02 for e in ends for f in q['ends']):
                raise ValueError(f'{name} and {q["wall"].name} meet the outer wall on top of each other')
        for o in self.openings:
            for e in ends:
                if o['wall'] == e[0] and o['storey'] == storey and o['x0'] < e[2] + .02 and e[1] < o['x1'] + .02: raise ValueError(f'{name} runs into the {o["kind"]} on wall {e[0]}')
        w = Wall(name, a, b, self.pt); w.a, w.b = a - w.n * -self.pt / 2, b - w.n * -self.pt / 2       # the face is half a wall from the centre line
        d2 = w.d
        w.inner = [max((p - w.a).dot(d2) for p in ends[0][3]), min((p - w.a).dot(d2) for p in ends[1][3])]
        self.partitions.append({'wall': w, 'ends': ends, 'storey': storey}); return name

    def _open(self, kind, wall, at, width, height, sill, storey):
        w = self.wall(wall); what = f'the {kind} at {at:g} on wall {w.name}'
        loft = bool(self.knee) and storey == self.storeys and not isinstance(wall, str)
        if not (0 <= storey < self.storeys or loft): raise ValueError(f'{what}: there is no storey {storey}')
        if isinstance(wall, str):
            if self.partitions[int(w.name[1:])]['storey'] != storey: storey = self.partitions[int(w.name[1:])]['storey']
        if width < .3 or height < .3: raise ValueError(f'{what}: {width:g} by {height:g} m is no {kind}; give 0.3 m or more each way')
        if kind == 'door' and storey and not isinstance(wall, str): raise ValueError(f'{what}: an outer door upstairs would open on nothing; there is no balcony in this kit')
        x0, x1 = at - width / 2, at + width / 2
        # at a corner that turns in, the inner face runs on past the end of the wall: the end of the wall is the limit, and the lintel needs room
        lo = w.inner[0] + .08 if w.inner[0] >= 0 else LINTEL + .01
        hi = w.inner[1] - .08 if w.inner[1] <= w.L else w.L - LINTEL - .01
        if width > hi - lo: raise ValueError(f'{what} is {width:g} m wide and the wall has {_down(hi - lo):.2f} m between its corners')
        if x0 < lo - EPS or x1 > hi + EPS: raise ValueError(f'{what} runs into a corner: its middle may be {-_down(-lo - width / 2):.2f} to {_down(hi - width / 2):.2f} m along the wall')
        top = (self.knee if loft else self.storey - SLAB) - LINTEL
        if sill < 0 or sill + height > top + EPS: raise ValueError(f'{what}: sill {sill:g} and height {height:g} reach {sill + height:.2f} m; the lintel needs the head at {_down(top):.2f} m or below')
        for o in self.openings:
            gap = .1 if isinstance(wall, str) else 2 * LINTEL          # outer walls: two lintels need their bearing side by side
            if o['wall'] == w.name and o['storey'] == storey and x0 < o['x1'] + gap - EPS and o['x0'] < x1 + gap - EPS and sill < o['z1'] + LINTEL - EPS and o['z0'] < sill + height + LINTEL - EPS:
                raise ValueError(f'{what} overlaps the {o["kind"]} at {(o["x0"] + o["x1"]) / 2:g}, or its lintel: leave {gap:g} m of wall beside and {LINTEL:g} m above')
        for p in self.partitions:
            for e in p['ends']:
                if e[0] == w.name and p['storey'] == storey and x0 < e[2] + .02 and e[1] < x1 + .02: raise ValueError(f'{what} runs into {p["wall"].name}')
        self.openings.append(dict(kind=kind, wall=w.name, x0=x0, x1=x1, z0=float(sill), z1=float(sill + height), storey=storey))

    def door(self, wall, at, width=None, height=None, storey=0):
        """A doorway from the floor. width and height are the hole in the wall: the frame takes 6 cm from each side and the top."""
        width, height = self.sizes['door'][0] if width is None else width, self.sizes['door'][1] if height is None else height
        if height < 1.3: raise ValueError(f'a door {height:g} m high is no door: 1.3 m at the least')
        self._open('door', wall, at, width, height, 0.0, storey)

    def window(self, wall, at, width=None, height=None, sill=None, storey=0):
        """storey=storeys with a knee wall: a low window of the loft, under the eaves."""
        width, height, sill = self.sizes['window'][0] if width is None else width, self.sizes['window'][1] if height is None else height, self.sizes['sill'] if sill is None else sill
        self._open('window', wall, at, width, height, sill, storey)

    def roof(self, kind='gable', pitch=None, overhang=None, verge=None, parapet=.4, low=None, along=None):
        """kind: gable, hip, shed or flat. gable over a rectangle or an L with square corners, hip and shed over a rectangle, flat over anything.
        low: the wall a shed runs down to. along: 'x' or 'y' to turn a gable's ridge (x is the direction of wall 0); the long side without it."""
        if verge is not None and kind != 'gable': raise ValueError(f'verge= is the edge over a gable: a {kind} roof has none')
        if along is not None and (kind != 'gable' or len(self.points) != 4 or along not in ('x', 'y')): raise ValueError('along="x" or "y" turns the ridge of a gable over a rectangle, and nothing else')
        if low is not None and kind != 'shed': raise ValueError(f'low= is the wall a shed runs down to: this roof is {kind}')
        if not (0 <= parapet <= 1.5 and (kind != 'flat' or parapet >= .1)): raise ValueError(f'a parapet of {parapet} m: 0.1 to 1.5 m, or the roof lies in its coping')
        low = 0 if low is None else low
        pitch, overhang, verge = (self.sizes[k] if v is None else v for k, v in (('pitch', pitch), ('overhang', overhang), ('verge', verge)))
        if kind not in ('gable', 'hip', 'shed', 'flat'): raise ValueError('a roof is gable, hip, shed or flat')
        if kind != 'flat' and not 5 <= pitch <= 60: raise ValueError(f'a pitch of {pitch} degrees: 5 to 60 here')
        if not 0 <= overhang <= 1 or not 0 <= verge <= 1: raise ValueError('overhang and verge are 0 to 1 m')
        self._roof = dict(kind=kind, pitch=float(pitch), over=float(overhang), verge=float(verge), parapet=float(parapet), low=low, along=along)
        _wings(self)                                                # refuses now, in words, a shape this roof cannot go over

    def chimney(self, at=None, size=.45):
        """A brick stack; call again for another. at: (x, y) in the plan; without it, on the ridge near one end."""
        if not .3 <= size <= 1.2: raise ValueError(f'a chimney of {size} m: 0.3 to 1.2 m square')
        if at is not None and not self._within(_v2(at), size / 2): raise ValueError(f'the chimney at ({at[0]:g}, {at[1]:g}) would hang in the air: keep all of it inside the outline')
        for c in self._chimneys:
            if at is not None and c['at'] is not None and max(abs(c['at'].x - at[0]), abs(c['at'].y - at[1])) < (c['size'] + size) / 2 + .1:
                raise ValueError(f'the chimney at ({at[0]:g}, {at[1]:g}) touches the one already there: stand them apart')
        self._chimneys.append(dict(at=None if at is None else _v2(at), size=float(size)))

    def _within(self, c, half):
        """Is the square of that half size round c inside the outline?"""
        P = self.points; n = len(P)
        def inside(q): return sum((P[i].y > q.y) != (P[(i + 1) % n].y > q.y) and q.x < P[i].x + (q.y - P[i].y) / (P[(i + 1) % n].y - P[i].y) * (P[(i + 1) % n].x - P[i].x) for i in range(n)) % 2 == 1
        return all(inside(c + Vector((i * half, j * half))) for i in (-1, 1) for j in (-1, 1))

    def porch(self, door=None, out=.7):
        """A small roof over an outer door on two brackets; call again for another door. door: the number of its wall, or (wall, at) where
        the wall has two; without it, the next door that has no porch."""
        if not .3 <= out <= 1.5: raise ValueError(f'a porch {out} m deep: 0.3 to 1.5 m')
        self._porch.append(dict(wall=door, out=float(out)))

    def steps(self, door=None, width=1.3, going=.3):
        """Steps up to an outer door; call again for another. door: as for porch()."""
        if not .6 <= width <= 6 or not .18 <= going <= .45: raise ValueError(f'steps {width} m wide with a going of {going} m: 0.6 to 6 m wide, going 0.18 to 0.45')
        self._steps.append(dict(wall=door, width=float(width), going=float(going)))


# ---------------------------------------------------------------- the roof as planes

def _local(plan):
    """The frame of the plan: x along wall 0. -> (to local, to world) for 2-D points."""
    ex = plan.walls[0].d; ey = Vector((-ex.y, ex.x)); o = plan.points[0]
    return (lambda p: Vector(((p - o).dot(ex), (p - o).dot(ey)))), (lambda q: o + ex * q[0] + ey * q[1])


def _wings(plan):
    """The roof as [(rectangle (x0, x1, y0, y1) in the plan's frame with its overhangs, [planes (a, b, c): z = ax + by + c of the underside])].
    The underside passes through the head of the wall at its outer face."""
    r = plan._roof
    if r is None or r['kind'] == 'flat': return []
    loc, _ = _local(plan); P = [loc(p) for p in plan.points]; H = plan.height(); t = math.tan(math.radians(r['pitch'])); e, v = r['over'], r['verge']
    square = all(min(abs((P[(i + 1) % len(P)] - P[i]).x), abs((P[(i + 1) % len(P)] - P[i]).y)) < 1e-4 for i in range(len(P)))
    one = lambda vs: [v for i, v in enumerate(sorted(vs)) if not i or v - sorted(vs)[i - 1] > 1e-3]
    xs = one([p.x for p in P]); ys = one([p.y for p in P])
    rect = square and len(P) == 4 and len(xs) == 2 and len(ys) == 2
    ell = square and len(P) == 6 and len(xs) == 3 and len(ys) == 3
    if not (rect or (ell and r['kind'] == 'gable')):
        raise ValueError(f'a {r["kind"]} roof goes over a rectangle' + (' or an L with square corners' if r['kind'] == 'gable' else '') +
                         f'; this plan has {len(P)} corners. Not possible here yet: give it a flat roof, or make the plan a rectangle or an L')
    side = lambda axis, at, sign: ((sign * t, 0, H - sign * t * at) if axis == 0 else (0, sign * t, H - sign * t * at))     # rises inward from the wall at `at`
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    if r['kind'] == 'hip':
        return [((x0 - e, x1 + e, y0 - e, y1 + e), [side(0, x0, 1), side(0, x1, -1), side(1, y0, 1), side(1, y1, -1)])]
    if r['kind'] == 'shed':
        w = plan.wall(r['low'])
        a, b = loc(w.a), loc(w.b)
        if abs(a.y - b.y) < 1e-4: plane = side(1, a.y, 1 if a.y < (y0 + y1) / 2 else -1)
        else: plane = side(0, a.x, 1 if a.x < (x0 + x1) / 2 else -1)
        return [((x0 - e, x1 + e, y0 - e, y1 + e), [plane])]
    if rect:
        along = r['along'] or ('x' if x1 - x0 >= y1 - y0 else 'y')
        if along == 'x': return [((x0 - v, x1 + v, y0 - e, y1 + e), [side(1, y0, 1), side(1, y1, -1)])]
        return [((x0 - e, x1 + e, y0 - v, y1 + v), [side(0, x0, 1), side(0, x1, -1)])]
    # an L: two wings that both run to the outer corner, each hipped there, with a gable at the end of each arm
    turn = [_cross(P[i] - P[i - 1], P[(i + 1) % 6] - P[i]) * plan.turn for i in range(6)]
    notch_r = P[min(range(6), key=lambda i: turn[i])]
    inside = lambda p: any(abs(p.x - q.x) < 1e-4 and abs(p.y - q.y) < 1e-4 for q in P)
    cx, cy = next((x, y) for x in (x0, x1) for y in (y0, y1) if not inside(Vector((x, y))))
    fx, fy, rx, ry = x0 + x1 - cx, y0 + y1 - cy, notch_r.x, notch_r.y
    sx, sy = (1 if fx < cx else -1), (1 if fy < cy else -1)          # from the outer corner into the house
    span = lambda a, b: (min(a, b), max(a, b))
    A = (*span(fx - sx * e, cx + sx * v), *span(fy - sy * e, ry + sy * e))
    B = (*span(fx - sx * e, rx + sx * e), *span(fy - sy * e, cy + sy * v))
    return [(A, [side(1, fy, sy), side(1, ry, -sy), side(0, fx, sx)]), (B, [side(0, fx, sx), side(0, rx, -sx), side(1, fy, sy)])]


def _under(wings, q):
    """The height of the roof's underside over a point in the plan's frame."""
    best = None
    for (x0, x1, y0, y1), planes in wings:
        if x0 - 1e-4 <= q[0] <= x1 + 1e-4 and y0 - 1e-4 <= q[1] <= y1 + 1e-4:
            z = min(a * q[0] + b * q[1] + c for a, b, c in planes); best = z if best is None else max(best, z)
    return best


def _clip(poly, a, b, c):
    """The part of a convex polygon where a x + b y + c <= 0."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]; u, w = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if u <= 1e-9: out.append(p)
        if (u < -1e-9 and w > 1e-9) or (u > 1e-9 and w < -1e-9): k = u / (u - w); out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
    return out


def _area(poly): return sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(poly, poly[1:] + poly[:1])) / 2


def _roof_pieces(wings):
    """Convex polygons of the roof seen from above, each with its plane: where a wing's plane is the roof."""
    out = []
    for w, ((x0, x1, y0, y1), planes) in enumerate(wings):
        for i, (a, b, c) in enumerate(planes):
            poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for j, (d, e, f) in enumerate(planes):
                if j != i: poly = _clip(poly, a - d, b - e, c - f)
            pieces = [poly]
            for v, ((u0, u1, v0, v1), others) in enumerate(wings):
                if v == w: continue
                eps = 1e-6 if v < w else -1e-6                       # where two wings are equal, the first one has the roof
                hidden = [(-1, 0, u0), (1, 0, -u1), (0, -1, v0), (0, 1, -v1)] + [(a - d, b - e, c - f - eps) for d, e, f in others]
                rest = []
                for piece in pieces:
                    for k, h in enumerate(hidden):
                        part = _clip(piece, -h[0], -h[1], -h[2])
                        for g in hidden[:k]: part = _clip(part, *g) if len(part) > 2 else part
                        if len(part) > 2 and abs(_area(part)) > 2e-4: rest.append(part)
                pieces = rest
            out += [(p, (a, b, c)) for p in pieces if len(p) > 2 and abs(_area(p)) > 2e-4]
    return out


# ---------------------------------------------------------------- meshes

class _Mesh:
    """Points shared by place, faces with a material name; what two cells share is dropped by `cells`."""

    def __init__(self): self.co, self.index, self.faces = [], {}, {}

    def point(self, p):
        key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        for dz in (0, -1e-4, 1e-4):                                 # two ways of reaching one place can round apart
            k = (key[0], key[1], round(key[2] + dz, 4))
            if k in self.index: return self.index[k]
        self.index[key] = len(self.co); self.co.append(tuple(float(x) for x in p)); return self.index[key]

    def face(self, pts, mat, inner=True):
        ids = []
        for p in pts:
            i = self.point(p)
            if i not in ids: ids.append(i)
        if len(ids) < 3: return
        key = frozenset(ids)
        if inner and key in self.faces: del self.faces[key]
        else: self.faces[key] = (ids, mat)

    def cell(self, foot, z0, z1, mats):
        """A six-sided cell. foot: four plan points a, b, c, d going round (a-b the face, c-d the back); z0, z1: one height, or four.
        mats: the material of the (face, end b, back, end a, top, bottom)."""
        z0 = z0 if isinstance(z0, (list, tuple)) else [z0] * 4; z1 = z1 if isinstance(z1, (list, tuple)) else [z1] * 4
        if all(h - l < 1e-4 for l, h in zip(z0, z1)): return
        z1 = [l if h - l < 1e-4 else h for l, h in zip(z0, z1)]
        lo = [(p[0], p[1], z) for p, z in zip(foot, z0)]; hi = [(p[0], p[1], z) for p, z in zip(foot, z1)]
        for k, (i, j) in enumerate(((0, 1), (1, 2), (2, 3), (3, 0))): self.face([lo[i], lo[j], hi[j], hi[i]], mats[k])
        self.face(hi, mats[4]); self.face(lo[::-1], mats[5])


def _object(name, mesh, coll, root, part, mats, origin=None, bevel=0.0):
    """mesh: _Mesh, or (points, [(ids, material)])."""
    co, faces = (mesh.co, list(mesh.faces.values())) if isinstance(mesh, _Mesh) else mesh
    if not faces: return None
    used = sorted({i for ids, _ in faces for i in ids}); back = {i: k for k, i in enumerate(used)}
    origin = Vector(origin) if origin is not None else Vector((0, 0, 0))
    names = sorted({m for _, m in faces})
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(Vector(co[i]) - origin) for i in used], [], [[back[i] for i in ids] for ids, _ in faces])
    for m in names: me.materials.append(mats[m])
    me.polygons.foreach_set('material_index', [names.index(m) for _, m in faces])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    if bevel:
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .6 and (part != 'sill' or e.is_convex)]      # a sill's inner corners stay sharp: rounded, they let the wall in
        bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.location = origin; o.parent = root; o['house'] = part
    return o


def uv_true(obj, axis=(1, 0, 0)):
    """UVs in the true size of each material's texture: u across the face, v up it, both measured in metres on the face itself.
    axis: which way u runs on a flat face (the direction of wall 0)."""
    me = obj.data; layer = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap'); axis = Vector(axis).normalized(); up = Vector((0, 0, 1))
    uv = np.zeros((len(me.loops), 2))
    eave = min((me.vertices[i].co.z + obj.location.z for f in me.polygons if .05 < f.normal.z < .999 for i in f.vertices), default=0.0)   # courses start here
    for f in me.polygons:
        n = f.normal; t = up.cross(n)
        t = axis if t.length < 1e-3 else t.normalized(); b = n.cross(t)
        m = me.materials[f.material_index] if me.materials else None; w, h = m.get('metres', (1.0, 1.0)) if m else (1.0, 1.0)
        for i in f.loop_indices:
            p = me.vertices[me.loops[i].vertex_index].co + obj.location
            v = (p.z - eave) / b.z if .05 < b.z < .999 else p.dot(b)          # on a slope courses count by height: they meet at hips and valleys
            uv[i] = (p.dot(t) / w, v / h)
    layer.data.foreach_set('uv', uv.ravel())


# ---------------------------------------------------------------- materials

def _picture(kind):
    """A small tileable picture of the material at its true size."""
    w, h, nx, ny = TEXTURES[kind]; N = 512; rng = np.random.default_rng(3)
    base = np.array(COLOURS[kind]) ** (1 / 2.2)
    v, u = np.mgrid[0:N, 0:N] / N; px = np.ones((N, N, 3)) * base
    coarse = rng.random((128, 128)); grain = coarse[(v * 128).astype(int), (u * 128).astype(int)] - .5
    if kind == 'brick':
        course = np.floor(v * ny).astype(int); x = u * nx + (course % 2) * .5; col = np.floor(x).astype(int) % nx
        px *= 1 + (rng.random((ny, nx))[course, col] - .5)[..., None] * .35
        joint = ((v * ny % 1) * h / ny < .01) | ((x % 1) * w / nx < .01)
        px[joint] = (.74, .70, .62)
    elif kind == 'tile':
        course = np.floor(v * ny).astype(int); x = u * nx + (course % 2) * .5; col = np.floor(x).astype(int) % nx; up = v * ny % 1
        px *= 1 + (rng.random((ny, nx))[course, col] - .5)[..., None] * .3
        px *= np.where(up < .12, .45, .85 + .3 * up)[..., None]                     # the shadow under the course above, and a lit lip
        px[(x % 1) * w / nx < .012] *= .6
    elif kind == 'boards':
        col = np.floor(u * nx).astype(int); px *= 1 + (rng.random(nx)[col] - .5)[..., None] * .3
        px[(u * nx % 1) * w / nx < .004] *= .45; px *= 1 + grain[..., None] * .06
    else: px *= 1 + grain[..., None] * (.05 if kind == 'render' else .015)
    return np.clip(px, 0, 1)


def material(name):
    """The house's material of that name, made once: 'house brick' and so on. Edit or replace them afterwards; the UVs stay true."""
    full = f'house {name}'; m = bpy.data.materials.get(full)
    if m: return m
    m = bpy.data.materials.new(full); m.use_nodes = True; m.diffuse_color = (*COLOURS[name], 1)
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*COLOURS[name], 1); bsdf.inputs['Roughness'].default_value = {'glass': .03, 'metal': .45, 'door': .4, 'wood': .5}.get(name, .85)
    if name == 'metal': bsdf.inputs['Metallic'].default_value = .8
    if name == 'glass': bsdf.inputs['Transmission Weight'].default_value = 1.0; bsdf.inputs['IOR'].default_value = 1.45
    if name in TEXTURES:
        w, h, nx, ny = TEXTURES[name]; m['metres'] = (w, h); m['units'] = (nx, ny)
        px = _picture(name); img = bpy.data.images.new(full, px.shape[1], px.shape[0], alpha=True)
        img.pixels.foreach_set(np.dstack([px, np.ones(px.shape[:2])]).astype(np.float32).ravel()); img.pack()
        tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img
        m.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return m


DRAWN = {'brick': (2.7, 2.4, 12, 32), 'tile': (2.4, 2.07, 8, 6)}


def _drawn_picture(kind, colour, share, seed):
    """Brick or tile as a draughtsman hints at it: one colour, a few groups of units with their joints drawn, and the rest left out."""
    w, h, nx, ny = DRAWN[kind]; N = 1024; rng = np.random.default_rng(seed)
    base = np.array([int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]); px = np.ones((N, N, 3)) * base
    v, u = np.mgrid[0:N, 0:N] / N; course = np.floor(v * ny).astype(int); x = u * nx + (course % 2) * .5; col = np.floor(x).astype(int) % nx
    mine = np.zeros((ny, nx), bool); tone = np.zeros((ny, nx))
    while mine.sum() < share * nx * ny:                                # a group: one to three units side by side, now and then two courses
        j, i, n, t = rng.integers(ny), rng.integers(nx), rng.integers(2, 5) if kind == 'tile' else rng.integers(1, 4), rng.choice((-.14, -.07, .08))   # tiles: upright joints show only in a row of them
        for c in range(2 if kind == 'brick' and rng.random() < .35 else 1):
            for k in range(n - c): mine[(j + c) % ny, (i + k) % nx] = True; tone[(j + c) % ny, (i + k) % nx] = t
    drawn = mine[course, col]; px[drawn] *= (1 + tone[course, col])[drawn][:, None]
    up, across = v * ny % 1, x % 1
    if kind == 'brick':
        joint = drawn & ((up * h / ny < .012) | ((1 - up) * h / ny < .006) | (across * w / nx < .014))
        px[joint] = base * .68
    else:
        px[up * h / ny < .035] = base * .62                            # the courses carry the roof; single tiles are only hinted
        px[drawn & (across * w / nx < .03)] = base * .6
    return np.clip(px, 0, 1)


def _set_picture(m, px):
    img = bpy.data.images.new(m.name + ' picture', px.shape[1], px.shape[0], alpha=True)
    img.pixels.foreach_set(np.dstack([px, np.ones(px.shape[:2])]).astype(np.float32).ravel()); img.pack()
    next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE').image = img
    return img


def drawn(share=.15, brick='#c8694a', tile='#8a4a4c', seed=5):
    """Give 'house brick' and 'house tile' the drawn pictures and lay the UVs again. share: the part of the units that is drawn.
    -> {'brick': image, 'tile': image}: a two-tone material reads them, and a .glb of the plain materials carries them."""
    if not 0 <= share <= .6: raise ValueError(f'a share of {share}: 0 to 0.6 of the units are drawn; more is the full picture again')
    out = {}
    for old in [i for i in bpy.data.images if i.name.startswith(('house brick picture', 'house tile picture'))]:
        old.name = 'old ' + old.name
    for kind, colour in (('brick', brick), ('tile', tile)):
        m = material(kind); w, h, nx, ny = DRAWN[kind]; m['metres'] = (w, h); m['units'] = (nx, ny)
        out[kind] = _set_picture(m, _drawn_picture(kind, colour, share, seed))
    for old in [i for i in bpy.data.images if i.name.startswith('old house ') and not i.users]: bpy.data.images.remove(old)
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.get('house') and any(s.material and s.material.name in ('house brick', 'house tile') for s in o.material_slots):
            wall = o.parent.get('house axis') if o.parent else None
            uv_true(o, tuple(wall) if wall else (1, 0, 0))
    return out


def fade(m, near=14.0, far=40.0):
    """In a render, let the picture of a material go over to its mean colour between `near` and `far` metres from the camera: no joints that
    flicker far off. A file for a game does not carry this; the engine's mipmaps do the same there."""
    nt = m.node_tree; tex = next(n for n in nt.nodes if n.type == 'TEX_IMAGE'); img = tex.image
    px = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(px); mean = px.reshape(-1, 4)[:, :3].mean(0)
    mean = [float(c / 12.92 if c < .04045 else ((c + .055) / 1.055) ** 2.4) for c in mean]
    takers = [l.to_socket for l in tex.outputs['Color'].links]
    cam = nt.nodes.new('ShaderNodeCameraData'); span = nt.nodes.new('ShaderNodeMapRange'); mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    span.inputs['From Min'].default_value, span.inputs['From Max'].default_value = near, far
    nt.links.new(cam.outputs['View Distance'], span.inputs['Value']); nt.links.new(span.outputs['Result'], mix.inputs[0])
    nt.links.new(tex.outputs['Color'], mix.inputs[6]); mix.inputs[7].default_value = (*mean, 1)
    for s in takers: nt.links.new(mix.outputs[2], s)


# ---------------------------------------------------------------- the build

def _columns(plan, w, extra, depth):
    """The positions along a wall where its face is cut: ends, openings, partitions, and what is given."""
    xs = [x for o in plan.openings if o['wall'] == w.name for x in (o['x0'], o['x1'])]
    xs += [x for p in plan.partitions for e in p['ends'] if e[0] == w.name for x in (e[1], e[2])]
    lo, hi = w.inner
    keep = []
    for x in sorted(xs + [x for x in extra if lo + .01 < x < hi - .01]):
        if not keep or x - keep[-1] > 2e-3: keep.append(x)
    return keep


def _kinks(plan, wings, w, depth):
    """Where a ridge, hip or valley crosses the face or the back of a wall."""
    loc, world = _local(plan); out = []
    for poly, _ in _roof_pieces(wings):
        for p, q in zip(poly, poly[1:] + poly[:1]):
            a, b = world(p), world(q)
            for k in (0, depth):
                s = w.at(0, k); den = _cross(b - a, w.d)
                if abs(den) < 1e-7: continue
                u = _cross(s - a, w.d) / den
                if -1e-6 <= u <= 1 + 1e-6: out.append((a + (b - a) * u - w.a).dot(w.d))
    return out


def _walls(plan, wings, mats):
    """One mesh: every outer wall, every storey, the gables and the partitions."""
    m = _Mesh(); z0 = plan.plinth; H = z0 + plan.height(); r = plan._roof
    top_of_walls = H + (r['parapet'] if r and r['kind'] == 'flat' else 0)
    levels = {z0, H, top_of_walls}
    for o in plan.openings: base = z0 + o['storey'] * plan.storey; levels |= {base + o['z0'], base + o['z1']}
    for p in plan.partitions: base = z0 + p['storey'] * plan.storey; levels |= {base, base + plan.storey - SLAB}
    Z = []
    for z in sorted(levels):
        if not Z or z - Z[-1] > 2e-3: Z.append(z)
    loc, _ = _local(plan)
    def under(p): return z0 + _under(wings, loc(p))
    def hole(w, x, z):
        return any(o['wall'] == w.name and o['x0'] - 1e-4 < x < o['x1'] + 1e-4 and z0 + o['storey'] * plan.storey + o['z0'] < z < z0 + o['storey'] * plan.storey + o['z1'] for o in plan.openings)
    split = z0 + plan.storey
    if plan.upper != plan.finish: Z = sorted(set(Z) | {split}) if all(abs(split - z) > 2e-3 for z in Z) else Z
    finish = lambda z: plan.finish if z < split - 1e-3 else plan.upper
    for i, w in enumerate(plan.walls):
        xs = _columns(plan, w, _kinks(plan, wings, w, w.t) if wings else [], w.t)
        cols = [(w.a, plan.corners[i])] + [(w.at(x), w.at(x, w.t)) for x in xs] + [(w.b, plan.corners[(i + 1) % len(plan.walls)])]
        mids = [0] + xs + [w.L]
        for k in range(len(cols) - 1):
            foot = [cols[k][0], cols[k + 1][0], cols[k + 1][1], cols[k][1]]; x = (mids[k] + mids[k + 1]) / 2
            jamb = 'plaster'
            mats_ = lambda z: (finish(z), jamb, 'plaster', jamb, 'plaster', 'plaster')       # a top or a foot that shows is a reveal
            for a, b in zip(Z, Z[1:]):
                if not hole(w, x, (a + b) / 2): m.cell(foot, a, b, mats_((a + b) / 2))
            if wings: m.cell(foot, Z[-1], [under(p) for p in foot], mats_(Z[-1]))
    for p in plan.partitions:
        w = p['wall']; base = z0 + p['storey'] * plan.storey; head = base + plan.storey - SLAB
        xs = [x for o in plan.openings if o['wall'] == w.name for x in (o['x0'], o['x1'])]
        cols = [tuple(sorted(p['ends'][0][3], key=lambda q: (q - w.a).dot(-w.n)))] + [(w.at(x), w.at(x, w.t)) for x in sorted(xs)] + [tuple(sorted(p['ends'][1][3], key=lambda q: (q - w.a).dot(-w.n)))]
        mids = [w.inner[0]] + sorted(xs) + [w.inner[1]]
        for k in range(len(cols) - 1):
            foot = [cols[k][0], cols[k + 1][0], cols[k + 1][1], cols[k][1]]; x = (mids[k] + mids[k + 1]) / 2
            for a, b in zip(Z, Z[1:]):
                if base - 1e-4 < a and b < head + 1e-4 and not hole(w, x, (a + b) / 2): m.cell(foot, a, b, ('plaster',) * 6)
    return m


def _prism(m, poly, z0, z1, side, top=None, bottom=None):
    """A prism over a simple polygon."""
    m.face([(p[0], p[1], z1) for p in poly], top or side, False); m.face([(p[0], p[1], z0) for p in poly][::-1], bottom or side, False)
    for p, q in zip(poly, list(poly[1:]) + list(poly[:1])): m.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)], side, False)


def _offset(poly, by):
    """A polygon grown outward by `by` metres (inward when negative), by mitres."""
    n = len(poly); sign = 1 if sum(_cross(poly[i], poly[(i + 1) % n]) for i in range(n)) > 0 else -1; out = []
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]; d, e = (b - a).normalized(), (c - b).normalized()
        u, v = Vector((d.y, -d.x)) * sign, Vector((e.y, -e.x)) * sign
        out.append(b + (u + v) * (by / max(1 + u.dot(v), .2)))
    return out


def _sweep(m, path, profile, mat, closed=False):
    """A closed profile [(out, up)] carried along a path of 3-D points, mitred at the bends. out is to the right of the way, level."""
    path = [Vector(p) for p in path]; rings = []
    ways = [(b - a).normalized() for a, b in zip(path, path[1:])]
    for i, p in enumerate(path):
        d0, d1 = ways[max(i - 1, 0)], ways[min(i, len(ways) - 1)]
        if closed and i in (0, len(path) - 1): d0, d1 = ways[-1], ways[0]
        d = (d0 + d1).normalized()
        flat = Vector((d.x, d.y, 0))
        if flat.length < 1e-4: flat = Vector((1, 0, 0))                # straight down: any level direction
        right = Vector((flat.y, -flat.x, 0)).normalized(); up = right.cross(d).normalized()
        if up.z < 0: up.negate()
        stretch = 1 / max(d.dot(d0), .5)
        rings.append([p + right * (x * stretch) + up * y for x, y in profile])
    n = len(profile)
    for a, b in zip(rings, rings[1:]):
        for i in range(n): m.face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], mat, False)
    if not closed: m.face(rings[0][::-1], mat, False); m.face(rings[-1], mat, False)


def _roof(plan, wings, part):
    """The slab of a pitched roof, and what hangs on its edges."""
    loc, world = _local(plan); r = plan._roof; thick = ROOF_THICK / math.cos(math.radians(r['pitch'])); z0 = plan.plinth
    pieces = _roof_pieces(wings)
    pts = []
    def key(p):
        for i, q in enumerate(pts):
            if abs(p[0] - q[0]) < 2e-4 and abs(p[1] - q[1]) < 2e-4: return i
        pts.append(p); return len(pts) - 1
    polys = [([key(p) for p in poly], plane) for poly, plane in pieces]
    z = {}
    for ids, (a, b, c) in polys:
        for i in ids: z[i] = z0 + a * pts[i][0] + b * pts[i][1] + c + thick
    full = []
    for ids, plane in polys:                                          # a point on another polygon's edge joins that edge: no T joins
        ring = []
        for i, j in zip(ids, ids[1:] + ids[:1]):
            if i == j: continue
            a, b = Vector(pts[i]), Vector(pts[j]); d = b - a; ring.append(i)
            on = [(Vector(q) - a).dot(d) / d.length_squared for q in pts]
            ring += [k for t, k in sorted((t, k) for k, t in enumerate(on) if 1e-3 < t < 1 - 1e-3 and k not in (i, j) and (a + d * t - Vector(pts[k])).length < 3e-4)]
        full.append(ring)
    top = lambda i: (*world(pts[i]), z[i]); bot = lambda i: (*world(pts[i]), z[i] - thick)
    slab = _Mesh(); edges = {}
    for ring in full:
        slab.face([top(i) for i in ring], 'tile', False); slab.face([bot(i) for i in ring][::-1], 'wood', False)
        for i, j in zip(ring, ring[1:] + ring[:1]): edges.setdefault(frozenset((i, j)), []).append((i, j))
    border = dict(e[0] for e in edges.values() if len(e) == 1)
    for i, j in border.items(): slab.face([bot(i), bot(j), top(j), top(i)], 'tile', False)
    loop = [next(iter(border))]
    while border[loop[-1]] != loop[0]: loop.append(border[loop[-1]])
    flat = [world(pts[i]) for i in loop]; n = len(flat)
    corners = [k for k in range(n) if abs(_cross((flat[k] - flat[k - 1]).normalized(), (flat[(k + 1) % n] - flat[k]).normalized())) > 1e-3
               or abs((z[loop[k]] - z[loop[k - 1]]) / (flat[k] - flat[k - 1]).length - (z[loop[(k + 1) % n]] - z[loop[k]]) / (flat[(k + 1) % n] - flat[k]).length) > 1e-3]
    ring = [flat[k] for k in corners]; zs = [z[loop[k]] for k in corners]; out = _offset(ring, .02)
    board = _Mesh(); m = len(ring)
    for k in range(m):
        j = (k + 1) % m
        a = [(*ring[k], zs[k]), (*out[k], zs[k]), (*out[k], zs[k] - .2), (*ring[k], zs[k] - .2)]
        b = [(*ring[j], zs[j]), (*out[j], zs[j]), (*out[j], zs[j] - .2), (*ring[j], zs[j] - .2)]
        for i in range(4): board.face([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]], 'wood', False)
    part('fascia', 'fascia', board)
    eave = min(zs)                                                    # gutters hang along the level edges at the lowest height
    level = [abs(zs[k] - eave) < 1e-3 and abs(zs[(k + 1) % m] - eave) < 1e-3 for k in range(m)]
    t = math.tan(math.radians(r['pitch'])); lip = _offset(ring, .07)  # tiles hang over the fascia: a thin edge that casts a line
    section = [(0, .001), (.02, .001), (.07, -.05 * t), (.07, -.05 * t + .035), (0, .036)]      # 1 mm over the slab's own edge: its own solid
    for k in range(m):
        if not level[k]: continue
        j = (k + 1) % m; along = (ring[j] - ring[k]).normalized(); n = Vector((along.y, -along.x))
        end = lambda i, mitred, d, h: (*(ring[i] + ((lip[i] - ring[i]) * (d / .07) if mitred else n * d)), zs[i] + h)
        a = [end(k, level[k - 1], d, h) for d, h in section]; b = [end(j, level[j], d, h) for d, h in section]
        for i in range(5): slab.face([a[i], a[(i + 1) % 5], b[(i + 1) % 5], b[i]], 'tile')
        slab.face(a[::-1], 'tile'); slab.face(b, 'tile')
    part('roof', 'roof', slab)
    gz = max(.06, .05 * t + .012)                                     # the gutter under that edge
    runs = []
    for k in range(m):
        if level[k] and not level[k - 1]:
            run = [k]
            while level[run[-1] % m]: run.append(run[-1] + 1)
            runs.append([i % m for i in run])
    if all(level): runs = [list(range(m)) + [0]]
    profile = [(0, 0), (.015, -.045), (.056, -.062), (.097, -.045), (.112, 0), (.097, 0), (.085, -.035), (.056, -.048), (.027, -.035), (.015, 0)]
    for i, run in enumerate(runs):                                    # the roof's border runs counterclockwise: right of the way is away from the house
        way = [Vector((*out[k], zs[k] - gz)) for k in run]
        g = _Mesh(); _sweep(g, way, profile, 'metal', closed=all(level)); part(f'gutter {i + 1}', 'gutter', g)
    _downpipes(plan, runs, out, zs, eave - (gz - .06), part)
    return pieces, thick


def _downpipes(plan, runs, out, zs, eave, part):
    """A pipe at one end of the first gutters: back under the eaves to the wall, then to the ground."""
    for i, run in enumerate(runs[:2]):
        end = out[run[0]]
        w, x = min(((w, min(max((end - w.a).dot(w.d), .12), w.L - .12)) for w in plan.walls), key=lambda c: ((end - c[0].at(c[1])).length + (0 if abs(c[0].d.dot((out[run[1]] - end).normalized())) > .9 else 10)))
        foot = w.at(x, -.075); head = w.at(x, -(end - w.at(x)).dot(w.n) - .056)
        if (end - w.at(x)).dot(w.n) < .1: continue
        z = eave - .205                                             # straight out of the gutter until it is under the fascia, then back to the wall
        pts = [(head.x, head.y, eave - .121), (head.x, head.y, z), (foot.x, foot.y, z - (head - foot).length * 1.3), (foot.x, foot.y, .02)]
        pipe = _Mesh(); ring = [(.034 * math.cos(a * math.pi / 4), .034 * math.sin(a * math.pi / 4)) for a in range(8)]
        _tube(pipe, pts, ring, 'metal'); part(f'downpipe {i + 1}', 'downpipe', pipe)


def _tube(m, path, ring, mat):
    """A round pipe along a path of points; each ring keeps the same side forward, so that it does not twist."""
    path = [Vector(p) for p in path]; ways = [(b - a).normalized() for a, b in zip(path, path[1:])]; rings = []
    side = ways[0].orthogonal().normalized()
    for i, p in enumerate(path):
        d = (ways[max(i - 1, 0)] + ways[min(i, len(ways) - 1)]).normalized(); side = (side - d * side.dot(d)).normalized(); up = d.cross(side)
        stretch = 1 / max(d.dot(ways[max(i - 1, 0)]), .5)
        rings.append([p + side * (x * stretch) + up * (y * stretch) for x, y in ring])
    n = len(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(n): m.face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], mat, False)
    m.face(rings[0][::-1], mat, False); m.face(rings[-1], mat, False)


def _ridges(plan, wings, pieces, thick, part, stacks):
    """Ridge and hip tiles: a half-round cap on both slopes along every edge where two of them fall away from each other. Where two rise from
    an edge it is a valley, and a strip of lead lies in it."""
    loc, world = _local(plan); z0 = plan.plinth; edges = []
    for i, (poly, pl) in enumerate(pieces):
        for p, q in zip(poly, poly[1:] + poly[:1]):
            for j, (other, ol) in enumerate(pieces):
                if j <= i or np.allclose(pl, ol): continue
                for u, v in zip(other, other[1:] + other[:1]):
                    a, b, u, v = Vector(p), Vector(q), Vector(u), Vector(v); d = b - a
                    if d.length < .05 or abs(_cross(d.normalized(), u - a)) > 1e-3 or abs(_cross(d.normalized(), v - a)) > 1e-3: continue
                    t0, t1 = sorted(((u - a).dot(d) / d.length_squared, (v - a).dot(d) / d.length_squared)); t0, t1 = max(t0, 0), min(t1, 1)
                    if t1 - t0 < .02: continue
                    mid = a + d * ((t0 + t1) / 2); n = Vector((-d.y, d.x)).normalized()
                    inside = sum(poly, Vector((0, 0))) / len(poly) if isinstance(poly[0], Vector) else Vector((sum(x for x, _ in poly) / len(poly), sum(y for _, y in poly) / len(poly)))
                    if (inside - mid).dot(n) < 0: n = -n
                    fall = -(pl[0] * n.x + pl[1] * n.y)
                    other_way = ol[0] * n.x + ol[1] * n.y
                    if fall > .05 and other_way > .05: edges.append((a + d * t0, a + d * t1, pl, ol, n, False))
                    elif fall < -.05 and other_way < -.05: edges.append((a + d * t0, a + d * t1, pl, ol, n, True))
    meet = []                                                       # where caps of unlike directions meet, each stops short and one piece lies over the joint
    caps = [(a, b, pl) for a, b, pl, _, _, valley in edges if not valley]
    for i, (a, b, pl) in enumerate(caps):
        for c, d, _ in caps[i + 1:]:
            if abs(_cross((b - a).normalized(), (d - c).normalized())) < .05: continue
            for p in (a, b):
                if min((p - c).length, (p - d).length) < .03 and not any((p - q).length < .03 for q, _ in meet): meet.append((p, pl))
    count = {False: 0, True: 0}
    for a, b, pl, ol, n, valley in edges:
        k = count[valley]; count[valley] += 1
        spans = [(0.0, 1.0)]
        for (cx, cy), half in stacks:                                 # the cap stops at each chimney it passes, and at no other
            d = b - a; across = half + (.1 if min(abs(d.x), abs(d.y)) < 1e-4 else .0)
            hx, hy = (half, across) if abs(d.x) > abs(d.y) else (across, half)
            lo, hi = 0.0, 1.0
            for start, way, mid, reach in ((a.x, d.x, cx, hx), (a.y, d.y, cy, hy)):
                if abs(way) < 1e-6:
                    if abs(start - mid) >= reach: lo = 2.0
                    continue
                t0, t1 = sorted(((mid - reach - start) / way, (mid + reach - start) / way)); lo, hi = max(lo, t0), min(hi, t1)
            if lo >= hi: continue
            spans = [q for t0, t1 in spans for q in ((t0, min(lo, t1)), (max(hi, t0), t1)) if q[1] - q[0] > .02]
        wide = .1 if valley else .15
        def clear(t):                                                 # both wings of the cap lie on the roof here, not past an edge or into a slope
            p = a + (b - a) * t
            for q, plane in ((p + n * wide, pl), (p - n * wide, ol)):
                u = _under(wings, q)
                if u is None or u > plane[0] * q.x + plane[1] * q.y + plane[2] + .012: return False
            return True
        step = .04 / (b - a).length
        cut = (.17 if valley else .11) / (b - a).length
        near = lambda p: any((p - q).length < .03 for q, _ in meet)
        spans = [(max(t0, cut) if near(a) else t0, min(t1, 1 - cut) if near(b) else t1) for t0, t1 in spans]
        for s, (t0, t1) in enumerate(spans):
            while t1 - t0 > step and not clear(t0): t0 += step
            while t1 - t0 > step and not clear(t1): t1 -= step
            if t1 - t0 <= step: continue
            ring = []
            for t in (t0, t1):
                p = a + (b - a) * t
                def on(plane, q): return z0 + plane[0] * q.x + plane[1] * q.y + plane[2] + thick
                half = .1 if valley else .12
                left, right = p + n * half, p - n * half; mz = on(pl, p)
                sec = [(left, on(pl, left)), (p, mz), (right, on(ol, right))]
                if valley: sec += [(right, on(ol, right) + .005), (p, mz + .005), (left, on(pl, left) + .005)]
                else: sec += [(right, on(ol, right) + .025), (p - n * .065, mz + .055), (p, mz + .07), (p + n * .065, mz + .055), (left, on(pl, left) + .025)]
                ring.append([(*world(q), h) for q, h in sec])
            m = _Mesh(); mat = 'lead' if valley else 'ridge'; size = len(ring[0]); kind = 'valley' if valley else 'ridge'
            for i in range(size): m.face([ring[0][i], ring[0][(i + 1) % size], ring[1][(i + 1) % size], ring[1][i]], mat, False)
            m.face(ring[0][::-1], mat, False); m.face(ring[1], mat, False)
            part(f'{kind} {k + 1}' + (f'.{s}' if len(spans) > 1 else ''), kind, m)
    for k, (p, pl) in enumerate(meet):
        top = z0 + max(pl[0] * p.x + pl[1] * p.y + pl[2], _under(wings, p)) + thick
        ways = [i * math.pi / 4 + .2 for i in range(8)]                   # and every crease of the roof through this point: a face of the foot then lies on one slope
        for poly, _ in pieces:
            for u, v in zip(poly, poly[1:] + poly[:1]):
                u, v = Vector(u), Vector(v); d = v - u
                if d.length < .02 or abs(_cross(d.normalized(), p - u)) > .02 or not -.02 < (p - u).dot(d) / d.length_squared < 1.02: continue
                ways += [math.atan2(q.y - p.y, q.x - p.x) for q in (u, v) if (q - p).length > .03]
        turns = []
        for a in sorted(w % math.tau for w in ways):
            if not turns or a - turns[-1] > .05: turns.append(a)
        rim = [p + Vector((math.cos(a), math.sin(a))) * .16 for a in turns]
        if any(_under(wings, q) is None for q in rim): continue
        low = [(*world(q), z0 + _under(wings, q) + thick + .004) for q in rim]; up = [(x, y, z + .055) for x, y, z in low]
        m = _Mesh(); mid, apex = (*world(p), top + .004), (*world(p), top + .11)
        for i in range(len(rim)):
            j = (i + 1) % len(rim)
            m.face([low[i], low[j], up[j], up[i]], 'ridge', False); m.face([up[i], up[j], apex], 'ridge', False); m.face([low[j], low[i], mid], 'ridge', False)
        part(f'ridge joint {k + 1}', 'ridge', m)


def _chimney(plan, wings, pieces, thick, part, c, k, others):
    loc, world = _local(plan); z0 = plan.plinth; half = c['size'] / 2
    if not wings: raise ValueError('a chimney here stands on a pitched roof: give p.roof("gable") or "hip" or "shed" before build')
    tops = [z0 + a * x + b * y + cc + thick for poly, (a, b, cc) in pieces for x, y in poly]; ridge = max(tops)
    if c['at'] is None:
        high = sorted({(round(x, 3), round(y, 3)) for poly, (a, b, cc) in pieces for x, y in poly if z0 + a * x + b * y + cc + thick > ridge - 1e-3})
        if len(high) < 2: x, y = high[0][0] + half + .75, high[0][1]          # a hip to one point: down one slope
        else:
            a, b = Vector(high[0]), Vector(high[-1]); d = b - a; x, y = a + d * min(1.0 / d.length, .5) if k % 2 == 0 else b - d * min(1.0 / d.length, .5)
            if d.length < 2 * half + .6:                              # too short a ridge to hold a stack between its joints: down one slope
                n = Vector((-d.y, d.x)).normalized(); x, y = (a + b) / 2 + n * (half + .75) * (1 if k % 2 == 0 else -1)
    else: x, y = loc(c['at'])
    if c['at'] is None:                                               # never out on an overhang
        P = [loc(p) for p in plan.points]
        x = min(max(x, min(p.x for p in P) + half + .35), max(p.x for p in P) - half - .35)
        y = min(max(y, min(p.y for p in P) + half + .35), max(p.y for p in P) - half - .35)
    for (ox, oy), reach in others:
        if max(abs(ox - x), abs(oy - y)) < half + reach + .05: raise ValueError(f'chimney {k + 1} would stand in another one: give at=(x, y) for it, apart from the rest')
    def roof(q): return z0 + _under(wings, q) + thick
    if any(_under(wings, (x + i * half, y + j * half)) is None for i in (-1, 1) for j in (-1, 1)): raise ValueError('the chimney is not on the roof')
    cuts = lambda axis, lo, hi: sorted({lo, hi} | {p[axis] for poly, _ in pieces for p in poly if lo + .01 < p[axis] < hi - .01})
    xs, ys = cuts(0, x - half, x + half), cuts(1, y - half, y + half)
    for a, b in zip(xs, xs[1:]):                                   # the foot of the stack is flat between these lines: a hip or a valley would cut into it
        for d, e in zip(ys, ys[1:]):
            mean = (roof((a, d)) + roof((b, d)) + roof((b, e)) + roof((a, e))) / 4
            if abs(roof(((a + b) / 2, (d + e) / 2)) - mean) > .008 or abs(roof((a, d)) + roof((b, e)) - roof((b, d)) - roof((a, e))) > .016:
                raise ValueError('the chimney stands on a hip or a valley; move it along the ridge or down one slope')
    crest = max(roof((i, j)) for i in xs for j in ys)
    top = (ridge + .6) if crest > ridge - .6 * math.tan(math.radians(plan._roof['pitch'])) - .05 else crest + 1.0
    m = _Mesh()
    for a, b in zip(xs, xs[1:]):
        for d, e in zip(ys, ys[1:]):
            foot = [world((a, d)), world((b, d)), world((b, e)), world((a, e))]
            m.cell(foot, [roof(q) for q in ((a, d), (b, d), (b, e), (a, e))], top, ('brick',) * 6)
    part(f'chimney {k + 1}', 'chimney', m)
    g = .022
    fx = sorted(set(cuts(0, x - half - g, x + half + g)) | {x - half, x + half}); fy = sorted(set(cuts(1, y - half - g, y + half + g)) | {y - half, y + half})
    if all(_under(wings, (i, j)) is not None for i in fx for j in fy):     # a lead apron stands round the foot of the stack
        lead = _Mesh()
        for a, b in zip(fx, fx[1:]):
            for d, e in zip(fy, fy[1:]):
                if x - half - 1e-6 < a and b < x + half + 1e-6 and y - half - 1e-6 < d and e < y + half + 1e-6: continue
                at = ((a, d), (b, d), (b, e), (a, e))
                lead.cell([world(q) for q in at], [roof(q) for q in at], [roof(q) + .14 for q in at], ('lead',) * 6)
        part(f'chimney {k + 1} flashing', 'flashing', lead)
    cap = _Mesh(); wide = half + .05
    _prism(cap, [world((x - wide, y - wide)), world((x + wide, y - wide)), world((x + wide, y + wide)), world((x - wide, y + wide))], top, top + .08, 'stone')
    part(f'chimney {k + 1} cap', 'chimney', cap, bevel=.01)
    pot = _Mesh(); _prism(pot, [world((x + .11 * math.cos(k * math.pi / 5), y + .11 * math.sin(k * math.pi / 5))) for k in range(10)], top + .08, top + .36, 'pot')
    part(f'chimney {k + 1} pot', 'chimney', pot)
    return (x, y), half + g + .004                                  # the ridge stops at the lead, not at the brick


def _fittings(plan, part):
    """Frame, glass, leaf, sill and lintel of every opening."""
    rng = random.Random(plan.seed); hung = 0; windows = [o for o in plan.openings if o['kind'] == 'window' and not isinstance(o['wall'], str)]
    for k, o in enumerate(plan.openings):
        w = plan.wall(o['wall']); inner = isinstance(o['wall'], str); base = plan.plinth + o['storey'] * plan.storey
        x0, x1, za, zb = o['x0'], o['x1'], base + o['z0'], base + o['z1']; door = o['kind'] == 'door'
        depth = w.t if inner else FRAME_DEPTH; back = 0.0 if inner else min(RECESS, max(w.t - FRAME_DEPTH, 0))
        label = f'{o["kind"]} {k + 1}'
        def box(m, a, b, c, d, z, h, mat): m.cell([w.at(a, c), w.at(b, c), w.at(b, d), w.at(a, d)], z, h, (mat,) * 6)
        foot = za if door or inner else za + SILL                    # an outer window stands on its sill, inside the opening
        xs = [x0, x0 + FRAME, x1 - FRAME, x1]; zs = [foot, foot + (THRESHOLD if door else FRAME), zb - FRAME, zb]
        panes_across = 1 if door or x1 - x0 < .8 else 2 if x1 - x0 < 1.7 else 3
        for i in range(1, panes_across):
            mid = x0 + (x1 - x0) * i / panes_across; xs += [mid - .02, mid + .02]
        if not door and zb - za > 1.0: t = za + (zb - za) * .68; zs += [t - .02, t + .02]
        xs, zs = sorted(xs), sorted(zs)
        frame = _Mesh(); panes = []
        for i, (a, b) in enumerate(zip(xs, xs[1:])):
            for j, (c, d) in enumerate(zip(zs, zs[1:])):
                solid = i in (0, len(xs) - 2) or j in (0, len(zs) - 2) or (b - a < .05) or (d - c < .05 and not door)
                if solid: box(frame, a, b, back, back + depth, c, d, 'wood')
                else: panes.append((a, b, c, d))
        f = part(f'{label} frame', 'frame', frame)
        f['house wall'] = str(o['wall']); f['house opening'] = o['kind']; f['house storey'] = o['storey']; f['house sill'] = o['z0']
        if door:
            a, b, c, d = x0 + FRAME + .003, x1 - FRAME - .003, za + THRESHOLD + .005, zb - FRAME - .003
            leaf = _Mesh(); thick = .035 if inner else .044; c0 = back + .005
            lx = [a, a + .11, a + (b - a) / 2 - .05, a + (b - a) / 2 + .05, b - .11, b]; lz = [c, c + .22, c + .82, c + 1.0, d - .12, d]
            for i, (p, q) in enumerate(zip(lx, lx[1:])):
                for j, (u, v) in enumerate(zip(lz, lz[1:])):
                    box(leaf, p, q, c0 + .012, c0 + thick, u, v, 'door')
                    if not (i in (1, 3) and j in (1, 3)): box(leaf, p, q, c0, c0 + .012, u, v, 'door')     # four sunk panels
            hinge = w.at(a, c0 + thick)                                # on the side it opens to, so that it swings clear of the frame
            lf = part(f'{label} leaf', 'leaf', leaf, origin=(hinge.x, hinge.y, c))
            lf['house wall'] = str(o['wall']); lf['house opens'] = -1 if inner else plan.turn      # rotation_euler.z = this x an angle opens the door inward
            knob = _Mesh(); kx = b - .09
            for d0, d1 in ((c0 - .045, c0), (c0 + thick, c0 + thick + .045)): box(knob, kx - .025, kx + .025, d0, d1, za + 1.0, za + 1.05, 'metal')      # outside and in
            h = part(f'{label} handle', 'handle', knob)
            bpy.context.view_layer.update(); h.parent = lf; h.matrix_parent_inverse = Matrix.Translation(-lf.location)
        else:
            glass = _Mesh(); mid = back + depth / 2
            for a, b, c, d in panes: box(glass, a, b, mid - .003, mid + .003, c, d, 'glass')
            part(f'{label} glass', 'glass', glass)
            d0 = back + depth + .004
            drawn_ = not inner and (rng.random() < .65 or (not hung and o is windows[-1]))
            if plan.curtains and drawn_ and d0 + .02 <= w.t:          # two drawn curtains behind some of the glass: a house that is lived in
                hung += 1
                cloth = _Mesh(); wide = (x1 - x0) * .24
                for a, b in ((x0 + .008, x0 + wide), (x1 - wide, x1 - .008)): box(cloth, a, b, d0, d0 + .015, foot + .008, zb - .008, 'cloth')
                part(f'{label} curtains', 'curtain', cloth)
        if inner: continue
        if not door:
            sill = _Mesh()                                          # in the reveal under the frame, then out past the wall with an ear each side
            shape = [w.at(x0, back + depth), w.at(x0, 0), w.at(x0 - .06, 0), w.at(x0 - .06, -PROUD), w.at(x1 + .06, -PROUD), w.at(x1 + .06, 0), w.at(x1, 0), w.at(x1, back + depth)]
            _prism(sill, shape, za, za + SILL, 'stone')
            part(f'{label} sill', 'sill', sill, bevel=.008)
        lin = _Mesh(); box(lin, x0 - LINTEL, x1 + LINTEL, -.02, 0, zb, zb + LINTEL, 'stone')
        part(f'{label} lintel', 'lintel', lin, bevel=.006)


def _steps(plan, part):
    feet = [_flight(plan, part, o, s, f'steps {k + 1}' if k else 'steps') for k, (o, s) in enumerate(zip(_doors(plan, plan._steps, 'steps'), plan._steps))]
    _apart(feet, 'flights of steps')


def _doors(plan, asked, what):
    """The outer door of each call of steps() or porch(): one door takes one of each."""
    doors = [o for o in plan.openings if o['kind'] == 'door' and o['storey'] == 0 and not isinstance(o['wall'], str)]; taken = []
    for s in asked:
        d = s['wall']; wall, at = (d if isinstance(d, (tuple, list)) else (d, None))
        here = [o for o in doors if (wall is None or o['wall'] == wall) and (at is None or o['x0'] <= at <= o['x1'])]
        if not here: raise ValueError(f'there is no outer door on the ground floor for the {what}' + ('' if d is None else f' at {d}'))
        free = [o for o in here if not any(o is t for t in taken)]
        if not free: raise ValueError(f'the door on wall {here[0]["wall"]} has its {what} already: name another door, as (wall, at)')
        taken.append(free[0])
    return taken


def _front(plan, w, a, b, deep, what):
    """The ground plan of a thing before a wall, from a to b along it: refused if it stands in another wall."""
    foot = [w.at(a, 0), w.at(b, 0), w.at(b, -deep), w.at(a, -deep)]
    P = plan.points; n = len(P)
    def within(q): return sum((P[i].y > q.y) != (P[(i + 1) % n].y > q.y) and q.x < P[i].x + (q.y - P[i].y) / (P[(i + 1) % n].y - P[i].y) * (P[(i + 1) % n].x - P[i].x) for i in range(n)) % 2 == 1
    if any(within(w.at(a + (b - a) * (i + .5) / 12, -.06 - (deep - .06) * j / 6)) for i in range(12) for j in range(7)):
        raise ValueError(f'the {what} on wall {w.name} would stand in the wall beside or opposite it: make it smaller, or move the door')
    return foot


def _apart(feet, what):
    """Two porches, or two flights, may not run into each other."""
    for i, p in enumerate(feet):
        for q in feet[i + 1:]:
            axes = [Vector((-(f[(k + 1) % 4] - f[k]).y, (f[(k + 1) % 4] - f[k]).x)).normalized() for f in (p, q) for k in range(2)]
            if all(max(c.dot(x) for c in p) > min(c.dot(x) for c in q) + .01 and max(c.dot(x) for c in q) > min(c.dot(x) for c in p) + .01 for x in axes):
                raise ValueError(f'two {what} would run into each other: move a door from the corner, or make them smaller')


def _flight(plan, part, o, s, label):
    w = plan.wall(o['wall']); mid = (o['x0'] + o['x1']) / 2
    n = max(1, round(plan.plinth / .15)); rise = plan.plinth / n; going = s['going']; half = max(s['width'], o['x1'] - o['x0']) / 2
    if (w.inner[0] < 0 and mid - half < PLINTH_OUT) or (w.inner[1] > w.L and mid + half > w.L - PLINTH_OUT):
        raise ValueError(f'the steps would run into the wall beside them at the inner corner of wall {w.name}; move the door from the corner or narrow the steps')
    if mid - half < 0 or mid + half > w.L: raise ValueError(f'the steps are wider than wall {w.name} beside its door: narrow them to {_down(2 * min(mid, w.L - mid))} m, or move the door')
    foot = _front(plan, w, mid - half, mid + half, PLINTH_OUT + going * n, 'steps')
    m = _Mesh()
    for i in range(n):                                               # i counts from the door down
        d0, d1 = PLINTH_OUT + going * i, PLINTH_OUT + going * (i + 1)
        for j in range(n - i):
            m.cell([w.at(mid - half, -d1), w.at(mid + half, -d1), w.at(mid + half, -d0), w.at(mid - half, -d0)], rise * j, rise * (j + 1), ('stone',) * 6)
    part(label, 'stair', m); return foot


PLINTH_OUT = .04


def _porch(plan, part):
    feet = [_canopy(plan, part, o, s, f' {k + 1}' if k else '') for k, (o, s) in enumerate(zip(_doors(plan, plan._porch, 'porch'), plan._porch))]
    _apart(feet, 'porches')


def _canopy(plan, part, o, s, nth):
    w = plan.wall(o['wall']); a, b = o['x0'] - .3, o['x1'] + .3; z = plan.plinth + o['z1'] + LINTEL + .02; out = s['out']
    if a < .02 or b > w.L - .02: raise ValueError('the porch is wider than the wall beside its door; move the door from the corner')
    drop = out * math.tan(math.radians(28)); head = z + drop + .06; back = 0.0
    r = plan._roof
    if r and r['kind'] != 'flat' and plan.storeys == 1:
        top = plan.plinth + plan.height(); wings = _wings(plan); loc, _ = _local(plan)
        u = _under(wings, loc(w.at((a + b) / 2, -min(r['over'], out))))
        if u is not None and plan.plinth + u < top - .02:             # an eave above this door, not a gable
            over = min(r['over'], out); foot = plan.plinth + u + ROOF_THICK / math.cos(math.radians(r['pitch'])) - .2      # the foot of the fascia
            limit = lambda fall: foot - .09 + fall * over / out      # the highest the porch can meet the wall and pass under that foot
            low = plan.plinth + o['z1'] + .05                        # the lowest its front may hang over the door
            if head > limit(drop):
                drop = min(drop, (foot - .09 - low) / max(1 - over / out, 1e-6)); head = limit(drop); back = .025   # in front of the lintel
            if drop < .08: raise ValueError(f'there is no room for a porch under the eaves over the door on wall {w.name}; put the door in a gable wall, or give the house taller storeys')
    if r and r['kind'] == 'flat' and plan.storeys == 1 and head > plan.plinth + plan.height() + r['parapet'] - .09:       # under the coping
        head = plan.plinth + plan.height() + r['parapet'] - .09; drop = head - z - .06
        if drop < .08: raise ValueError(f'there is no room for a porch under the coping over the door on wall {w.name}; raise the parapet')
    for q in plan.openings:                                          # nothing of the porch may hang before another window or door
        if q is o or q['wall'] != w.name: continue
        base = plan.plinth + q['storey'] * plan.storey; z0q, z1q = base + q['z0'], base + q['z1']
        x0q, x1q, z1q = q['x0'] - LINTEL, q['x1'] + LINTEL, z1q + LINTEL                          # its lintel too
        slab_hit = q['x0'] < b and a < q['x1'] and z0q < head + .07 and head - drop < z1q - LINTEL
        post_hit = any(x0q < x + .06 and x < x1q for x in (a + .06, b - .12)) and z0q < head and head - drop - .45 < z1q
        if slab_hit or post_hit: raise ValueError(f'the porch would hang before the {q["kind"]} at {(q["x0"] + q["x1"]) / 2:g} on wall {w.name}; move it 0.4 m from the door, or make the porch less deep')
    slab = _Mesh(); foot = [w.at(a, -out), w.at(b, -out), w.at(b, -back), w.at(a, -back)]
    slab.cell(foot, [head - drop, head - drop, head, head], [head - drop + .07, head - drop + .07, head + .07, head + .07], ('wood', 'wood', 'wood', 'wood', 'tile', 'wood'))
    part(f'porch roof{nth}', 'porch', slab)
    for k, x in enumerate((a + .06, b - .12)):                          # a bracket: a post on the wall, an arm under the roof, a brace
        m = _Mesh()
        def piece(y0, y1, z0, z1): m.cell([w.at(x, -y0), w.at(x + .06, -y0), w.at(x + .06, -y1), w.at(x, -y1)], z0, z1, ('wood',) * 6)
        fall = lambda y: head - drop * y / out                       # the underside of the porch roof, y metres out from the wall
        piece(0, .06, head - drop - .45, fall(.06) - .07)
        piece(0, .06, fall(.06) - .07, [fall(0), fall(0), fall(.06), fall(.06)])
        piece(.06, out - .1, [fall(.06) - .07, fall(.06) - .07, fall(out - .1) - .07, fall(out - .1) - .07], [fall(.06), fall(.06), fall(out - .1), fall(out - .1)])
        part(f'porch bracket {k + 1}{nth}', 'porch', m)
    return _front(plan, w, a, b, out, 'porch')


def _clear_eaves(plan, wings):
    """Refuse, before anything is made, eaves that hang before a window or a door."""
    r = plan._roof
    if not wings: return
    loc, _ = _local(plan); thick = ROOF_THICK / math.cos(math.radians(r['pitch'])); t = math.tan(math.radians(r['pitch']))
    for o in plan.openings:
        if isinstance(o['wall'], str): continue
        w = plan.wall(o['wall']); head = plan.plinth + o['storey'] * plan.storey + o['z1']
        for x in (o['x0'], o['x1']):
            u = _under(wings, loc(w.at(x, -r['over'])))
            if u is None: continue
            edge = plan.plinth + u + thick - .2                      # the foot of the fascia
            if edge < head - EPS:
                fits = max(r['over'] - (head - edge) / t, 0)
                raise ValueError(f'the eaves reach down to {edge - plan.plinth:.2f} m, before the {o["kind"]} at {(o["x0"] + o["x1"]) / 2:g} on wall {w.name} (head {head - plan.plinth:.2f}): '
                                 f'an overhang of {_down(fits):.2f} m or less fits, or lower the head')


def build(plan, name='house', collection=None, bevel=True):
    """Build the plan. -> {'walls': [...], 'leaf': [...], ...}: the objects by part, and 'root': [the empty they hang from].
    A plan without roof() gets a gable where it can and a flat roof where it cannot."""
    if plan._roof is None:
        try: plan.roof('gable')
        except ValueError: plan.roof('flat')
    _clear_eaves(plan, _wings(plan))
    before = set(bpy.data.objects), set(bpy.data.meshes)
    try: return _build(plan, name, collection or bpy.context.collection, bevel)
    except Exception:                                                # a house that is refused leaves nothing behind
        for o in set(bpy.data.objects) - before[0]: bpy.data.objects.remove(o)
        for me in set(bpy.data.meshes) - before[1]: bpy.data.meshes.remove(me)
        raise


def _build(plan, name, coll, bevel_on):
    root = bpy.data.objects.new(name, None); coll.objects.link(root); root['house'] = 'root'
    mats = {k: material(k) for k in COLOURS}
    made = {'root': [root]}; ex = plan.walls[0].d
    def part(label, kind, mesh, origin=None, bevel=0.0):
        o = _object(f'{name} {label}', mesh, coll, root, kind, mats, origin, bevel if bevel_on else 0.0)
        if o is None: return None
        uv_true(o, (ex.x, ex.y, 0)); made.setdefault(kind, []).append(o); return o
    wings = _wings(plan); r = plan._roof; z0 = plan.plinth; H = z0 + plan.height(); root['house pitch'] = 0.0 if r['kind'] == 'flat' else r['pitch']; root['house axis'] = (ex.x, ex.y, 0.0)
    part('walls', 'walls', _walls(plan, wings, mats))
    inner = plan.corners
    if plan.plinth > .01:
        m = _Mesh(); _prism(m, _offset(plan.points, PLINTH_OUT), 0, z0 - .02, 'stone'); part('plinth', 'plinth', m, bevel=.01)
    m = _Mesh(); _prism(m, plan.points, z0 - .02, z0, 'stone', top='boards'); part('floor 0', 'floor', m)        # the walls stand on it
    for i in range(1, plan.storeys + 1):
        z = z0 + i * plan.storey; m = _Mesh()
        if i < plan.storeys:
            _prism(m, inner, z - SLAB, z, 'plaster', top='boards'); part(f'floor {i}', 'floor', m)
        elif plan.knee: _prism(m, inner, z - SLAB, z, 'plaster', top='boards'); part(f'floor {i}', 'floor', m)      # a loft: the roof is its ceiling
        else: _prism(m, inner, z - SLAB, z - SLAB + .05, 'plaster'); part('ceiling', 'ceiling', m)
    part_fn = part
    _fittings(plan, part_fn)
    if r['kind'] == 'flat':
        top = H + r['parapet']
        m = _Mesh(); _prism(m, inner, H - .05, H + .1, 'metal'); part('roof', 'roof', m)
        coping = _Mesh(); out, back = _offset(plan.points, .05), _offset(inner, -.03)
        for i in range(len(out)):
            j = (i + 1) % len(out); coping.cell([out[i], out[j], back[j], back[i]], top, top + .07, ('stone',) * 6)
        part('coping', 'coping', coping, bevel=.008)
        if plan._chimneys: raise ValueError('a chimney here stands on a pitched roof: give p.roof("gable") or "hip" or "shed"')
    else:
        pieces, thick = _roof(plan, wings, part)
        stacks = []
        for k, c in enumerate(plan._chimneys): stacks.append(_chimney(plan, wings, pieces, thick, part, c, k, stacks))
        _ridges(plan, wings, pieces, thick, part, stacks)
    if plan._steps: _steps(plan, part)
    if plan._porch: _porch(plan, part)
    bpy.context.view_layer.update()
    return made


def triangles(made):
    """Triangles of everything build returned."""
    return sum(len(f.vertices) - 2 for objs in made.values() for o in objs if o.type == 'MESH' for f in o.data.polygons)
