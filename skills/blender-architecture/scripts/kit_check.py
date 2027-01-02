"""Do the pieces of a kit fit? Measured on the finished meshes, where they stand.

    import kit_check as kc
    made = kit.place(plan); kc.check(made)             # every check below; findings with a severity (finding.py)
    kc.fit(a, b)                                       # two pieces side by side or one on the other: gap, overlap, T join, normals, dirt
    kc.grid(objs); kc.duties(objs); kc.open_seams(objs); kc.inside_out(objs); kc.texture(objs); kc.instances(objs)

A piece is a mesh with obj['kit seams'], the sides of its cell that have open edges (kit.piece writes it, for a model of your own too).
A seam is the open edges that lie on one of those sides. Lengths are world metres. No check changes the scene. Run as a program:
blender -b town.blend -P kit_check.py -- --json out.json"""
import math, os, re, sys
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'kit_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import finding
from finding import must, should, note
import kit

SAME = 1e-4            # two points are one within a tenth of a millimetre
NEAR = .05             # seams closer than this were meant to meet
AXES = {'-x': (0, -1), '+x': (0, 1), '-y': (1, -1), '+y': (1, 1), '-z': (2, -1), '+z': (2, 1)}


def _pieces(objs=None):
    if objs is None: objs = bpy.context.scene.objects
    elif isinstance(objs, dict): objs = list(objs.values())
    bpy.context.view_layer.update()
    return [o for o in objs if o.type == 'MESH' and 'kit seams' in o]


def _local(o):
    """{side: [(p, q, normal, colour p, colour q)]} in the piece's own coordinates. The same for every instance, so worked out once a mesh."""
    me = o.data; cell = tuple(o['kit cell']); planes = kit._seam_planes(cell, o.get('kit base', 0.0))
    uses = {}
    for f in me.polygons:
        for k, li in enumerate(f.loop_indices):
            i, j = me.loops[li].vertex_index, me.loops[f.loop_indices[(k + 1) % f.loop_total]].vertex_index
            uses.setdefault(frozenset((i, j)), []).append((i, j, f.index, li, f.loop_indices[(k + 1) % f.loop_total]))
    colour = me.color_attributes.get('dirt'); normals = me.corner_normals
    out = {s: [] for s in o['kit seams']}
    for e in uses.values():
        if len(e) != 1: continue
        i, j, _, li, lj = e[0]
        p, q = me.vertices[i].co, me.vertices[j].co
        for side in out:
            axis, at = planes[side]
            if abs(p[axis] - at) < SAME and abs(q[axis] - at) < SAME:
                c = (tuple(colour.data[li].color), tuple(colour.data[lj].color)) if colour and colour.domain == 'CORNER' else ((1, 1, 1, 1),) * 2
                out[side].append((p.copy(), q.copy(), Vector(normals[li].vector), Vector(normals[lj].vector), c[0], c[1]))
                break
    return out


def seams(o, cache=None):
    """{side: edges} of one piece where it stands: [(p, q, normal at p, normal at q, dirt at p, dirt at q)] in world metres."""
    cache = {} if cache is None else cache
    key = (o.data.name, tuple(o['kit seams']), tuple(o['kit cell']), o.get('kit base', 0.0))
    if key not in cache: cache[key] = _local(o)
    M = o.matrix_world; R = M.to_3x3().inverted_safe().transposed()
    return {s: [(M @ p, M @ q, (R @ n).normalized(), (R @ m).normalized(), c, d) for p, q, n, m, c, d in edges] for s, edges in cache[key].items()}


def _outward(o, side):
    axis, way = AXES[side]; v = Vector((0, 0, 0)); v[axis] = way
    return (o.matrix_world.to_3x3() @ v).normalized()


def _to_segment(p, a, b):
    d = b - a; t = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared)) if d.length_squared > 1e-12 else 0.0
    return (p - a - d * t).length


def _passed_on(o, p):
    """Is p on the upright edge where two open sides of this piece's cell meet? What the piece does not touch there it leaves to its other
    neighbour: at an inner corner the plinths of two walls meet in such a line, and the post behind them has no face on it."""
    planes = kit._seam_planes(tuple(o['kit cell']), o.get('kit base', 0.0)); q = o.matrix_world.inverted_safe() @ p
    return sum(abs(q[planes[s][0]] - planes[s][1]) < SAME for s in o['kit seams'] if s[1] != 'z') >= 2


def _joint(a, b, cache):
    """The sides of a and of b that face each other and come within 5 cm: (side of a, side of b, edges of a, edges of b), or None."""
    sa, sb = seams(a, cache), seams(b, cache); best = None
    for i, ea in sa.items():
        for j, eb in sb.items():
            if not ea or not eb or _outward(a, i).dot(_outward(b, j)) > -.99: continue
            d = min(_to_segment(p, q, r) for p, *_ in ea for q, r, *_ in eb)
            if d < NEAR and (best is None or d < best[0]): best = (d, i, j, ea, eb)
    return best and best[1:]


def fit(a, b, quiet=True, cache=None, angle=1.0):
    """Two pieces that meet: every point of the one seam is a point of the other (else a gap, a step or a T join), neither reaches into the
    other's cell, and what runs on across the seam has one normal and one shade of dirt. -> findings."""
    out = []; cache = {} if cache is None else cache; who = f'{a.name} and {b.name}'
    say = lambda found: out.append(finding.Finding(found.severity, f'{who}: {found.seen}', found.fix, a.name, 'kit_check.fit'))
    got = _joint(a, b, cache)
    if not got:
        say(should('they do not meet: no two open sides face each other within 5 cm', 'stand them a whole cell apart, on the grid'))
        return out
    sa, sb, ea, eb = got
    points = lambda edges: [p for e in edges for p in e[:2]]
    pa, pb = points(ea), points(eb)
    t_joins, off = [], []
    for mine, theirs, edges, other in ((pa, pb, eb, b), (pb, pa, ea, a)):
        for p in mine:
            if min((p - q).length for q in theirs) <= SAME or _passed_on(other, p): continue
            on = min(_to_segment(p, e[0], e[1]) for e in edges)
            (t_joins if on <= SAME else off).append(min((p - q).length for q in theirs) if on <= SAME else on)
    if off:
        worst = max(off)
        say(must(f'{len(off)} points of the seam meet nothing, up to {worst * 1000:.1f} mm from it: a gap or a step', 'cut both pieces at the same places and stand them on the grid'))
    if t_joins: say(must(f'{len(t_joins)} points lie on an edge of the other piece and it has no point there: a T join', 'cut both pieces at the same places'))
    # neither may reach past the plane they share
    way = _outward(a, sa); plane = sum(way.dot(p) for p in pa) / len(pa)
    for o, sign in ((a, 1), (b, -1)):
        side = sa if sign > 0 else sb
        if side in o.get('kit over', {}): continue
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co); M = np.array(o.matrix_world)
        world = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        deep = float((sign * (world @ np.array(way) - plane)).max())
        if deep > SAME: say(must(f'{o.name} reaches {deep * 1000:.1f} mm into the other\'s cell: they overlap', 'end the piece at the side of its cell'))
    # edges that are one edge
    bent, shade, lone = [], [], 0
    key = lambda p: tuple(round(c / (2 * SAME)) for c in p)
    for e in ea:
        twin = next((f for f in eb if (min((e[0] - f[0]).length, (e[0] - f[1]).length) <= SAME) and (min((e[1] - f[0]).length, (e[1] - f[1]).length) <= SAME) and (e[0] - e[1]).length > SAME), None)
        if twin is None: lone += 0 if _passed_on(b, e[0]) and _passed_on(b, e[1]) else 1; continue
        for i in (0, 1):
            j = 0 if (e[i] - twin[0]).length <= SAME else 1
            turn = math.degrees(e[2 + i].angle(twin[2 + j], 0))
            if turn > angle: bent.append(turn)
            step = max(abs(x - y) for x, y in zip(e[4 + i], twin[4 + j]))
            if step > .02: shade.append(step)
    if lone and not off and not t_joins: say(must(f'{lone} edges of the one seam are not edges of the other: a slit between them', 'give both seams the same outline'))
    if bent: say(must(f'the normals turn by up to {max(bent):.0f} degrees across the seam: it shows as a line in the light', 'let the two faces lie in one plane and shade both the same way'))
    if shade: say(should(f'the dirt steps by {max(shade):.2f} across the seam', 'colour both from the same rule, by the height alone'))
    if not quiet: finding.show(out)
    return out


def _from_root(o):
    """Where a piece stands in its town: the town's root may be moved or turned as a whole."""
    p = o.parent
    return p.matrix_world.inverted_safe() @ o.matrix_world if p and p.get('kit root') else o.matrix_world.copy()


def _per_town(check_):
    """Two towns in one file stand in the same cells: each is held against itself (the pieces under one root)."""
    def each(objs=None):
        towns = {}
        for o in _pieces(objs): towns.setdefault(o.parent.name if o.parent and o.parent.get('kit root') else '', []).append(o)
        return [f for parts in towns.values() for f in check_(parts)]
    each.__name__, each.__doc__ = check_.__name__, check_.__doc__
    return each


def grid(objs=None, cell=kit.CELL, storey=kit.STOREY, base=kit.BASE):
    """Every piece on its grid point, turned by whole quarters, upright and at scale one: what GridMap or a script can place again."""
    out = []
    for o in _pieces(objs):
        loc, rot, scale = _from_root(o).decompose(); e = rot.to_euler()
        if 'kit offset' in o:                       # a door turns on its hinge, which is not in the middle of the cell: stand it back
            loc = loc - Matrix.Rotation(math.radians(o.get('kit turn', round(math.degrees(e.z) / 90) * 90)), 3, 'Z') @ Vector(o['kit offset'])
        off = [loc.x - (round((loc.x - cell / 2) / cell) * cell + cell / 2), loc.y - (round((loc.y - cell / 2) / cell) * cell + cell / 2), loc.z - (round((loc.z - base) / storey) * storey + base)]
        far = max(abs(v) for v in off)
        say = lambda text, fix: out.append(must(f'{o.name} {text}', fix, object=o.name, check='kit_check.grid'))
        if far > SAME: say(f'is off the grid by {far * 1000:.1f} mm', 'place it with kit.position, or snap it to its cell')
        quarter = math.degrees(e.z) / 90
        if abs(e.x) > 1e-3 or abs(e.y) > 1e-3 or (abs(quarter - round(quarter)) > 1e-3 and 'kit offset' not in o):   # a door may stand open
            say('is not turned by a whole quarter about the upright', 'turn it by 0, 90, 180 or 270 degrees')
        if max(abs(s - 1) for s in scale) > 1e-4: say(f'is scaled by {tuple(round(s, 3) for s in scale)}', 'a piece is placed at scale one; mirror the mesh, not the object')
    return out


def _cover(o):
    """The cells a roof covers, and what kind of thing stands where: (x, y, level)."""
    m = _from_root(o); loc = m.translation.copy()
    if 'kit offset' in o: loc -= Matrix.Rotation(math.radians(o.get('kit turn', 0)), 3, 'Z') @ Vector(o['kit offset'])
    return (round((loc.x - kit.HALF) / kit.CELL), round((loc.y - kit.HALF) / kit.CELL), round((loc.z - kit.BASE) / kit.STOREY))


@_per_town
def open_seams(objs=None):
    """A hole in the town: a seam edge of a wall or a roof that no other piece has too. Left open on purpose, and passed: the foot of a
    ground piece or of a wall that stands on the house below, a wall top with a storey or a roof over it, and a floor's edges, which lie in
    the walls."""
    parts = _pieces(objs); cache = {}; seen = {}
    key = lambda p, q: frozenset((tuple(round(float(c), 3) for c in p), tuple(round(float(c), 3) for c in q)))
    filled = {_cover(o) for o in parts}
    mine = []
    for o in parts:
        if o.get('kit layer') == 'floors': continue
        x, y, level = _cover(o)
        for side, edges in seams(o, cache).items():
            if side == '-z' and (level == 0 or (x, y, level - 1) in filled): continue      # the street, or the house below
            if side == '+z' and (x, y, level + 1) in filled: continue                    # under a roof or a storey
            for p, q, *_ in edges:
                if (p - q).length < 2e-3: continue
                k = key(p, q); seen[k] = seen.get(k, 0) + 1; mine.append((o, side, k))
    lone = {}
    for o, side, k in mine:
        if seen[k] < 2: lone.setdefault((o.name, side), []).append(k)
    return [must(f'{name}: {len(edges)} edges of its side {side} meet nothing: a hole that shows', 'stand the piece it is cut for against that side, or close the town with another', object=name, check='kit_check.open_seams')
            for (name, side), edges in sorted(lone.items())]


def texture(objs=None, off=.02):
    """The sheet at one scale on every face of every piece (256 pixels a metre), and no face that reaches over a strip into the next."""
    out = []; done = set()
    for o in _pieces(objs):
        me = o.data
        if me.name in done: continue
        done.add(me.name)
        layer = me.uv_layers.get('UVMap'); m = next((s for s in me.materials if s and 'strips' in s), None)
        if layer is None or m is None:
            out.append(should(f'{o.name} is not laid on the sheet', 'lay it with kit.on_trim', object=o.name, check='kit_check.texture')); continue
        high = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE').image.size[1]
        scale = np.array((kit.CELL, high / kit.PIXELS)); bands = [(v0, v0 + metres * kit.PIXELS / high) for v0, metres in m['strips'].to_dict().values()]
        wrong, over = [], 0
        k = max(o.matrix_world.to_scale())
        for f in me.polygons:
            uv = [Vector(layer.data[i].uv) for i in f.loop_indices]; co = [me.vertices[i].co * k for i in f.vertices]
            for i in range(len(co)):
                true = (co[i] - co[i - 1]).length
                if true < .02: continue
                d = uv[i] - uv[i - 1]; shown = math.hypot(d.x * scale[0], d.y * scale[1])
                if abs(shown / true - 1) > off: wrong.append(shown / true)
            lo, hi = min(u.y for u in uv), max(u.y for u in uv)
            if not any(a - 2e-3 <= lo and hi <= b + 2e-3 for a, b in bands): over += 1
        if wrong:
            worst = max(wrong, key=lambda r: abs(math.log(max(r, 1e-6))))
            out.append(must(f'{o.name}: the sheet lies at {kit.PIXELS * worst:.0f} pixels a metre on {len(wrong)} edges, {kit.PIXELS} on the set', 'lay the faces again with kit.on_trim; do not scale the object', object=o.name, check='kit_check.texture'))
        if over: out.append(should(f'{o.name}: {over} faces reach over a strip of the sheet into the next', 'cut the face, or give it the strip it fits', object=o.name, check='kit_check.texture'))
    return out


def instances(objs=None):
    """Two pieces of one name share one mesh, in Blender and then in the file."""
    seen = {}
    for o in _pieces(objs):
        if o.get('kit piece'): seen.setdefault(o['kit piece'], set()).add(o.data.name)
    return [should(f'the piece {name} is in {len(meshes)} copies of its mesh', 'place instances of one mesh (kit.place does)', object=name, check='kit_check.instances') for name, meshes in seen.items() if len(meshes) > 1]


def _same_plan(a, b):
    """Do two walls, one over the other, stand on the same sides of their cell? (The same family of piece, turned alike.)"""
    family = lambda o: re.match(r'(wall|corner_out|corner_in|[a-z]+)', o.get('kit piece', o.name)).group(1)
    return family(a) == family(b) and abs(math.remainder(a.matrix_world.to_euler().z - b.matrix_world.to_euler().z, math.tau)) < 1e-3


def _turn_of(o):
    if 'kit offset' in o and 'kit turn' in o: return int(o['kit turn']) % 360           # a door may stand open
    return int(round(math.degrees(_from_root(o).to_euler().z) / 90) * 90) % 360


def _way(x, y, turn):
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    return c * x - s * y, s * x + c * y


def _gable(o, end, high):
    """The area of the outer face of the gable wall on the side `end` of a roof end, against what closes the triangle over the wall."""
    at = end * (kit.HALF - kit.PROUD)
    area = sum(f.area for f in o.data.polygons if f.normal.x * end > .99 and abs(f.center.x - at) < 1e-3)
    return area / (5.85 if high else 1.85)


@_per_town
def duties(objs=None):
    """What a house owes itself: a floor under every wall and every roof, a door and a step to every doorway, something to hang each add-on
    on, a taller wall where a roof runs into one, and a wall in every gable. Pieces of your own are not asked."""
    parts = [(o, _cover(o), _turn_of(o), kit.NAME.match(o.get('kit piece', ''))) for o in _pieces(objs)]
    parts = [(o, c, t, m) for o, c, t, m in parts if m]
    floors = {c for o, c, t, m in parts if m.group(1) == 'floor'}
    walls = {}; doors = set(); steps = set(); signs = set(); roofs = {}; shops = set()
    for o, c, t, m in parts:
        kind = m.group(1)
        if kind.startswith('wall'): walls[(c, t)] = {'wall': '', 'wall_window': 'w', 'wall_arch': 'w', 'wall_door': 'd'}[kind]
        elif kind == 'corner_out':
            for code, off in zip(m.group(2) or 'nn', (0, 270)): walls[(c, (t + off) % 360)] = {'n': '', 'w': 'w', 'a': 'w', 'd': 'd'}[code]
        elif kind == 'door': doors.add((c, t))
        elif kind == 'step': steps.add((c, t))
        elif kind == 'shopfront': shops.add((c, t))
        elif kind.startswith('roof'): roofs.setdefault((c, t), []).append(kind)
    out = []
    def say(o, text, fix): out.append(must(f'{o.name} {text}', fix, object=o.name, check='kit_check.duties'))
    for o, c, t, m in parts:
        if not o.get('kit party'): continue
        front, side = (t, (t + 270) % 360) if o['kit party'] == 'w' else ((t + 270) % 360, t)
        dx, dy = _way(0, -1, side)
        if (((c[0] + dx, c[1] + dy, c[2]), front) not in walls): say(o, 'is closed toward a neighbour that is not there: a stump of wall and half a column of stones', 'use the plain corner, or stand the next house against it')
    for o, c, t, m in parts:
        kind = m.group(1); x, y, lv = c; here = (c, t)
        if kind == 'floor': continue
        if kind.startswith('roof'):
            if (x, y, lv - 1) not in floors: say(o, 'is a roof with no house under it', 'end the roof where its walls end, or build the storey below')
            end = re.match(r'roof(_low|_high)?_end(_m)?', kind)
            if end:
                share = _gable(o, -1 if end.group(2) else 1, end.group(1) == '_high')
                if share < .95: say(o, f'has {share:.0%} of its gable wall, facing out: one can see into the roof', 'make the piece again with kit.make')
            if o.get('kit abut'):
                dx, dy = _way(o['kit abut'], 0, t)
                if (x + dx, y + dy, lv) not in floors: say(o, 'runs into a wall that is not there', 'take the abut away, or stand the taller house beside it')
            continue
        if c not in floors and kind not in ('chimney', 'chimney_high', 'vent', 'vent_high'): say(o, 'stands in a cell with no floor', 'place the floor of that cell')      # those stand on the roof
        doorway = walls.get(here) == 'd'
        if kind == 'door' and not doorway: say(o, 'has no doorway to fill', 'turn it to its wall_door, or take it away')
        elif kind == 'step' and not doorway: say(o, 'leads to no door', 'turn it to its wall_door, or take it away')
        elif kind == 'lamp' and not doorway: say(o, 'hangs over no door', 'turn it to its door, or take it away')
        elif kind in ('shutters', 'windowbox') and walls.get(here) != 'w': say(o, 'hangs on no window', 'turn it to its window, or take it away')
        elif kind in ('pipe', 'shopfront') and walls.get(here) is None: say(o, 'hangs on no wall', 'turn it to its wall, or take it away')
        elif kind == 'sign' and here not in shops: say(o, 'hangs by no shop front', 'take it away')
        elif kind in ('chimney', 'chimney_high') and not roofs.get(here): say(o, 'stands on no roof', 'stand it in the cell of a roof, turned as the roof is')
        elif kind in ('vent', 'vent_high') and not any('_end' in r for r in roofs.get(here, [])): say(o, 'is in no gable', 'stand it in the cell of a roof end')
    for (c, t), letter in walls.items():
        if letter != 'd': continue
        name = next(o for o, cell, turn, m in parts if cell == c and m.group(1) in ('wall_door', 'corner_out'))
        if (c, t) not in doors: say(name, 'has a doorway with no door', 'place the door piece of that cell')
        if not c[2] and (c, t) not in steps: say(name, 'has a door with no step: it hangs over the street', 'place the step of that cell')
    return out


def inside_out(objs=None):
    """A face that is the outermost of its piece in some direction must look that way."""
    out = []; done = set()
    for o in _pieces(objs):
        me = o.data
        if me.name in done or not me.polygons: continue
        done.add(me.name)
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        n = np.empty(len(me.polygons) * 3); me.polygons.foreach_get('normal', n); n = n.reshape(-1, 3)
        c = np.empty(len(me.polygons) * 3); me.polygons.foreach_get('center', c); c = c.reshape(-1, 3)
        wrong = 0
        for axis in range(3):
            for way, at in ((1, co[:, axis].max()), (-1, co[:, axis].min())):
                flat = (np.abs(c[:, axis] - at) < 1e-4) & (np.abs(n[:, axis]) > .9)
                wrong += int((n[flat, axis] * way < 0).sum())
        if wrong: out.append(must(f'{o.name}: {wrong} faces on the outside of it look inward: it is inside out, and a game does not draw it', 'recalculate the normals outward', object=o.name, check='kit_check.inside_out'))
    return out


@_per_town
def party_joints(objs=None):
    """Where two walls side by side face one way, no ray may pass between them from the street: 6 cm of daylight between two houses is a
    slit one sees through, and sun comes through it."""
    fronts = {}
    for o in _pieces(objs):
        m = kit.NAME.match(o.get('kit piece', ''))
        if not m or not m.group(1).startswith(('wall', 'corner_out')): continue
        t = _turn_of(o)
        for turn in ((t,) if m.group(1).startswith('wall') else (t, (t + 270) % 360)): fronts[(_cover(o), turn)] = o
    out = []; trees = {}
    inside = {_cover(o) for o in _pieces(objs) if o.get('kit layer') == 'floors'}
    walls = {}                                              # what may close a joint: walls, corners and the posts of inner corners
    for o in _pieces(objs):
        if o.get('kit layer') in ('walls', 'posts'): walls.setdefault(_cover(o), []).append(o)
    def tree(o):
        if o not in trees:
            M = _from_root(o); trees[o] = BVHTree.FromPolygons([M @ v.co for v in o.data.vertices], [list(f.vertices) for f in o.data.polygons])
        return trees[o]
    for (c, turn), a in fronts.items():
        fx, fy = _way(0, -1, turn)
        if (c[0] + fx, c[1] + fy, c[2]) in inside: continue                          # no street before it
        for hand in (1, -1):
            ax, ay = _way(hand, 0, turn); n = (c[0] + int(round(ax)), c[1] + int(round(ay)), c[2]); ahead = (n[0] + fx, n[1] + fy, n[2])
            b = fronts.get((n, turn))
            if b:
                if hand < 0 or ahead in inside: continue                             # each joint once
                others = [b]
            elif n in inside and ahead in inside: others = walls.get(n, []) + walls.get(ahead, [])     # the row ends against another house's side
            else: continue
            along, facing = Vector((*_way(1, 0, turn), 0)), Vector((*_way(0, -1, turn), 0))
            middle = Vector((c[0] * kit.CELL + kit.HALF, c[1] * kit.CELL + kit.HALF, kit.BASE + c[2] * kit.STOREY)) + along * (hand * kit.HALF) + facing * (kit.HALF + .5)
            through = 0; offs = (-.055, -.03, -.002, .002, .03, .055)
            heights = range(30) if b else range(2, 28)      # against a side, plinth and bands reach the line: a ray there starts inside them
            for off in offs:
                for k in heights:
                    start = middle + along * off + Vector((0, 0, .05 + k * .1))
                    if not any(tree(o).ray_cast(start, -facing, .5 + kit.IN + .05)[0] for o in [a] + others): through += 1
            if through: out.append(must(f'{a.name} and {(others or [a])[0].name}: {through} of {len(offs) * len(heights)} rays from the street pass through the joint: a slit one sees through', 'where two houses touch, use the party wall corners (kit.place does)', object=a.name, check='kit_check.party_joints'))
    return out


def units():
    size = bpy.context.scene.unit_settings.scale_length
    return [] if abs(size - 1) < 1e-6 else [must(f'a unit of this scene is {size} m and the kit counts in metres: the town comes out {size:g} times its size', "set the scene's unit scale to 1", check='kit_check.units')]


@_per_town
def joints(objs=None):
    """Every pair of pieces that meet, side by side or one on the other."""
    parts = _pieces(objs); cache = {}; out = []
    at = {}
    for o in parts:
        at.setdefault(_cover(o), []).append(o)
    kind = lambda o: {'walls': 'walls', 'posts': 'walls', 'roofs': 'roofs', 'floors': 'floors'}.get(o.get('kit layer'), 'other')
    done = set()
    for (x, y, level), here in at.items():
        for dx, dy, dz in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)):
            for a in here:
                for b in at.get((x + dx, y + dy, level + dz), []):
                    if a is b or kind(a) != kind(b) or kind(a) == 'other' or frozenset((a.name, b.name)) in done: continue
                    if dz and not _same_plan(a, b): continue                  # where the storeys step back there is no seam to share
                    done.add(frozenset((a.name, b.name)))
                    if _joint(a, b, cache): out += fit(a, b, cache=cache)
    return out


def check(objs=None, quiet=False):
    """Every check above. -> the findings, the worst first."""
    if not _pieces(objs): raise ValueError('no piece of a kit here: make them with kit.py, or mark a mesh with kit.piece')
    found = units() + [f for fn in (grid, duties, joints, party_joints, open_seams, inside_out, texture, instances) for f in fn(objs)]
    found = finding.first(found) if found else []
    if not quiet:
        print('kit_check:', 'nothing found' if not found else f'{len(found)} findings')
        for f in found: print(f'  {f.severity:10} {f}')
    return found


if __name__ == '__main__': finding.command(check)
