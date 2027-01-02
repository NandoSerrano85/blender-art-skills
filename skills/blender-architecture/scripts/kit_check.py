"""Do the pieces of a kit fit? Measured on the finished meshes, where they stand.

    import kit_check as kc
    made = kit.place(plan); kc.check(made)             # every check below; findings with a severity (finding.py)
    kc.fit(a, b)                                       # two pieces side by side or one on the other: gap, overlap, T join, normals, dirt
    kc.grid(objs); kc.open_seams(objs); kc.texture(objs); kc.instances(objs)

A piece is a mesh with obj['kit seams'], the sides of its cell that have open edges (kit.piece writes it, for a model of your own too).
A seam is the open edges that lie on one of those sides. Lengths are world metres. No check changes the scene. Run as a program:
blender -b town.blend -P kit_check.py -- --json out.json"""
import math, os, re, sys
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'kit_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix, Vector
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


def grid(objs=None, cell=kit.CELL, storey=kit.STOREY, base=kit.BASE):
    """Every piece on its grid point, turned by whole quarters, upright and at scale one: what GridMap or a script can place again."""
    out = []
    for o in _pieces(objs):
        loc, rot, scale = o.matrix_world.decompose(); e = rot.to_euler()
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
    loc = o.matrix_world.translation
    return (round((loc.x - kit.HALF) / kit.CELL), round((loc.y - kit.HALF) / kit.CELL), round((loc.z - kit.BASE) / kit.STOREY))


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
    found = [f for fn in (grid, joints, open_seams, texture, instances) for f in fn(objs)]
    found = finding.first(found) if found else []
    if not quiet:
        print('kit_check:', 'nothing found' if not found else f'{len(found)} findings')
        for f in found: print(f'  {f.severity:10} {f}')
    return found


if __name__ == '__main__': finding.command(check)
