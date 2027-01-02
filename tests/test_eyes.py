"""blender-character-modeling: eyes set into a head (eye_set): the sockets and their rings, the white, the iris plate, lids, looking, the
expressions as shape keys and in a .glb, the jaw and neck in clay, and what figure_check.face says of such a head.
"""
SECONDS = 130
import contextlib, io, math, os
from harness import case, expect, near, flagged, reset, out, gltf_json, main, use
use('blender-character-modeling', 'blender-cel-shading', 'blender-character-animation', 'blender-export')
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import figure as f, figure_check as fc, eye_set as es, mesh_check


def build(cut=None, **head):
    """A head with its sockets' parts and keys, without from_cuts' search for folds (half a second a head)."""
    reset(); keep = mesh_check.self_hits; mesh_check.self_hits = lambda *a, **k: {'inside': 0}
    try: h = f.Head.from_cuts(**head)
    finally: mesh_check.self_hits = keep
    return h, es.expressions(h, eye={'cut': cut} if cut else {})


def faces_of(me): return [tuple(p.vertices) for p in me.polygons]


def points(h, o, key=None):
    """The points of an object in head units, at rest or under a key."""
    keys = o.data.shape_keys.key_blocks if o.data.shape_keys else {}
    data = keys[key].data if key and keys and key in keys.keys() else o.data.vertices
    return [(o.matrix_world @ v.co - h.at) / h.size for v in data]


def open_edges(me):
    uses = {}
    for p in me.polygons:
        for e in p.edge_keys: uses[e] = uses.get(e, 0) + 1
    return {e for e, n in uses.items() if n != 2}


def hidden(tree, p, turn):
    """Does the skin stand between p and an eye turned this many degrees round the head?"""
    a = math.radians(turn)
    return tree.ray_cast(p, Vector((math.sin(a), -math.cos(a), 0)))[0] is not None


def check(h, parts):
    return fc.face(h, parts, quiet=True)['notes']


def musts(notes): return [str(n) for n in notes if n.severity == 'must fix']


@case('eyes: each opening is a real hole with closed rings of quads, and no triangle or pole on the rim')
def _():
    h, parts = build(); me = h.mesh.data; S = h.socket; P = points(h, h.mesh); tree = BVHTree.FromPolygons(P, faces_of(me))
    sealed = {tuple(sorted((r[-1][i - 1], r[-1][i]))) for r in S['rings'].values() for i in range(len(r[-1]))}
    expect(open_edges(me) == sealed, f'{len(open_edges(me) ^ sealed)} edges are open besides the two rings behind the rims')
    edges = {tuple(sorted(e)) for e in me.edge_keys}
    for side, rings in S['rings'].items():
        n = len(rings[0]); expect(n >= 60, f'only {n} points round the rim')
        for k, r in enumerate(rings[1:], 1): expect(all(tuple(sorted((r[i - 1], r[i]))) in edges for i in range(n)), f'ring {k} of eye {side} is not closed')
        for r in rings[1:-1]:
            for v in r:
                own = [len(p.vertices) for p in me.polygons if v in p.vertices]
                expect(own == [4, 4, 4, 4], f'a point of a ring of eye {side} has faces of {own} sides')
        rim = [P[v] for v in rings[S['rim']]]; middle = sum(rim, Vector()) / len(rim)
        hit = tree.ray_cast(Vector((middle.x, -3, middle.z)), Vector((0, 1, 0)))[0]
        expect(hit is None or hit.y > 0, f'skin covers the opening of eye {side}: a ray through it stops at y {hit.y if hit else 0:.3f}')
    expect(not musts(check(h, parts)), f'the face check refuses a sound head: {musts(check(h, parts))}')
    rings = S['rings']['L']; bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    bmesh.ops.dissolve_edges(bm, edges=[bm.edges.get((bm.verts[rings[3][5]], bm.verts[rings[4][5]]))], use_verts=False)
    bm.verts.ensure_lookup_table(); bm.faces.new([bm.verts[v] for v in S['rings']['R'][S['rim']]]); bm.to_mesh(me); bm.free(); me.update()
    found = musts(check(h, parts))
    for words in ('eye .L is not ringed by closed rings', 'skin covers the opening of eye .R'):
        expect(any(words in n for n in found), f'the face check passes a damaged socket: {words!r} is not among {found}')


@case('eyes: outside the block round each eye no point of the skin moves, and both sides mirror')
def _():
    reset(); h = f.Head.from_cuts(); was = [p.copy() for p in h.shape]; es.eye_set(h)
    now = {tuple(round(c, 6) for c in p) for p in h.shape}; S = h.socket['shape']
    gone = [p for p in was if tuple(round(c, 6) for c in p) not in now]
    expect(gone and all(abs(abs(p.x) - S.cx) < S.a + .07 * S.k and abs(p.z - S.cz) < S.b + .07 * S.k and p.y < 0 for p in gone), 'points away from the eyes moved')
    expect(all((round(-x, 6), y, z) in now or (x == 0) for x, y, z in now), 'the two halves of the skin differ')
    h, parts = build(); by = {o.name: o for o in parts}
    for name, o in by.items():
        if not name.endswith('.L') or name.startswith(('brow', 'glint')): continue          # the lights stand on one side of both eyes
        other = by[name[:-1] + 'R']; L, R = points(h, o), points(h, other)
        expect(len(L) == len(R) and max((Vector((-a.x, a.y, a.z)) - b).length for a, b in zip(L, R)) < 1e-5, f'{name} and {other.name} do not mirror')
    for v in by['eye white.R'].data.vertices: v.co.z += .02 * h.size
    expect(any('do not mirror' in n for n in check(h, parts)), 'the face check passes eyes of which one was moved')


@case('eyes: the white and what lies on it stay behind the skin, at rest and in every key')
def _():
    h, parts = build(); surface = h.socket['surface']
    for o in parts:
        if not o.name.startswith(('eye white', 'eye shade', 'iris', 'pupil')): continue
        for key in [None] + [k.name for k in o.data.shape_keys.key_blocks][1:]:
            front = [surface.y(p.x, p.z) - p.y for p in points(h, o, key)]
            expect(max(front) < .0005, f'{o.name} stands {max(front):.4f} in front of the skin' + (f' under {key}' if key else ''))
    o = next(o for o in parts if o.name == 'eye white.L')
    for v in o.data.vertices: v.co.y -= .06 * h.size
    expect(any('stands in front of the skin' in n for n in musts(check(h, parts))), 'the face check passes a white moved out through the skin')


@case('eyes: the iris stays inside the opening seen from 0, 40 and 80 degrees, for every look, and shows')
def _():
    h, parts = build(); S = h.socket; tree = BVHTree.FromPolygons(points(h, h.mesh), faces_of(h.mesh.data))
    iris = [o for o in parts if o.name.startswith('iris ring')]
    for key in (None, 'look left', 'look right', 'look up', 'look down', 'surprise.L'):
        rim = [points(h, h.mesh, key if key == 'surprise.L' else None)[v] for v in S['rings']['L'][S['rim']]]      # only the lids' keys are on the head's mesh
        for o in iris:
            sign = 1 if o.name.endswith('.L') else -1; V = points(h, o, key)
            opening = [(sign * p.x, p.z) for p in rim]                     # seen from the front: the piece of the old skin that was taken away
            for turn in (0, 40, 80):
                a = math.radians(turn); way = Vector((math.sin(a), -math.cos(a), 0))
                seen = [p for p in V if not hidden(tree, p, turn)]
                stray = 0
                for p in seen:                                             # where the line to the viewer leaves the head as it was
                    q = S['surface'].tree.ray_cast(p, way)[0]
                    stray += q is None or not (_inside(opening, (q.x, q.z)) or _inside([(-x, z) for x, z in opening], (q.x, q.z)))     # the other eye's opening: its white stands in the way
                expect(stray <= .01 * len(V), f'{stray} points of {o.name} show outside the opening from {turn} degrees' + (f' under {key}' if key else ''))
                if turn == 0: expect(len(seen) > .5 * len(V), f'only {len(seen)} of {len(V)} points of {o.name} show' + (f' under {key}' if key else ''))
    rest = points(h, iris[0]); left = points(h, iris[0], 'look left'); up = points(h, iris[0], 'look up')
    middle = lambda V: sum(V, Vector()) / len(V)
    expect(middle(left).x - middle(rest).x > .008 and middle(up).z - middle(rest).z > .004, 'the iris does not move when the eyes look')


def _inside(poly, q):
    x, z = q; odd = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > z) != (d > z) and x < a + (c - a) * (z - b) / (d - b): odd = not odd
    return odd or min(_to(q, a, b) for a, b in zip(poly, poly[1:] + poly[:1])) < .006       # or on the margin of the lid


def _to(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (dx * dx + dz * dz or 1)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)


@case('eyes: shut, the lids meet and nothing of the eye pokes through')
def _():
    h, parts = build()
    for key in ('blink', 'happy'):
        for side, sign in (('L', 1), ('R', -1)):
            name = f'{key}.{side}'; P = points(h, h.mesh, name); tree = BVHTree.FromPolygons(P, faces_of(h.mesh.data))
            S = h.socket; rim = [P[v] for v in S['rings'][side][S['rim']]]
            upper = [(p.x * sign, p.z) for t, p in zip(S['ts'], rim) if 0 <= t <= .5]; lower = [(p.x * sign, p.z) for t, p in zip(S['ts'], rim) if t >= .5 or t == 0]
            gap = max(min(_to(p, a, b) for a, b in zip(sorted(lower), sorted(lower)[1:])) for p in upper)
            expect(gap < .004, f'the lids of {name} stand {gap:.4f} apart')
            for o in parts:
                if not (o.name.startswith(('eye white', 'eye shade', 'iris', 'pupil')) and o.name.endswith('.' + side)): continue
                showing = sum(not hidden(tree, p, turn) for p in points(h, o, name) for turn in (0, 40))
                expect(showing == 0, f'{showing} points of {o.name} show through the shut lids of {name}')
    mesh = h.mesh; block = mesh.data.shape_keys.key_blocks['blink.L']; S = h.socket
    for t, v in zip(S['ts'], S['rings']['L'][S['rim']]):
        if 0 < t < .5: block.data[v].co.z += .03 * h.size
    expect(any('do not meet when shut' in n for n in musts(check(h, parts))), 'the face check passes lids that stay apart')


def mixed(h, o, weights):
    """The points of an object with several keys on at once, as Blender adds them."""
    rest = points(h, o); out = list(rest)
    for key, w in weights.items():
        keys = o.data.shape_keys.key_blocks if o.data.shape_keys else {}
        if keys and key in keys.keys(): out = [p + (q - r) * w for p, q, r in zip(out, points(h, o, key), rest)]
    return out


@case('eyes: every way of shutting with every look keeps the iris behind the lids, for each cut; pairs that cannot be are refused')
def _():
    for cut in es.CUTS:
        h, parts = build(cut); surface = h.socket['surface']
        inner = [o for o in parts if o.name.startswith(('iris', 'pupil', 'glint')) and o.name.endswith('.L')]
        for lid in ('blink.L', 'happy.L'):
            for much in (.5, 1.0):
                P = mixed(h, h.mesh, {lid: much}); tree = BVHTree.FromPolygons(P, faces_of(h.mesh.data))
                for look in (None, 'look left', 'look right', 'look up', 'look down'):
                    weights = {lid: much, **({look: 1} if look else {})}
                    for o in inner:
                        V = mixed(h, o, weights)
                        front = max(surface.y(p.x, p.z) - p.y for p in V)
                        expect(front < .0005, f'{cut}: {o.name} stands in front of the skin under {weights}')
                        if much == 1:
                            showing = sum(not hidden(tree, p, turn) for p in V for turn in (0, 40, 80))
                            expect(showing == 0, f'{cut}: {showing} points of {o.name} show through the lids under {weights}')
    for pair in (('blink.L', 'happy.L'), ('blink.R', 'happy.R')):
        try: f.express(parts, {pair[0]: .5, pair[1]: 1})
        except ValueError as e: expect('do not go together' in str(e), str(e)); continue
        raise AssertionError(f'{pair} is not refused')
    f.express(parts, {'happy.L': 1, 'blink.R': 1, 'smile': 1})


@case('eyes: on every age, cut and mesh size figure.expressions gives eyes that the face check passes')
def _():
    for given, cut in (({'age': 'teenager'}, None), ({'age': 'adult'}, None), ({'age': 'elder'}, None), ({'segments': 48, 'levels': 40}, None), ({'segments': 32, 'levels': 24}, None), ({'segments': 64, 'levels': 48}, 'almond')):
        reset(); h = f.Head.from_cuts(**given) if 'segments' in given else f.Head(**given)
        es.socket(h, cut or 'soft'); parts = f.expressions(h, {})
        expect(parts[0] is h.mesh, 'with sockets the head\'s mesh does not come first')
        expect(not musts(check(h, parts)), f'{given} {cut}: {musts(check(h, parts))}')


@case('eyes: what would be lost, misplaced or not understood is refused with a sentence')
def _():
    def refused(words, call):
        try: call()
        except ValueError as e: expect(words in str(e), f'{words!r} is not in: {e}'); return
        raise AssertionError(f'not refused: {words}')
    for words, change in (('moved', lambda o: setattr(o.location, 'x', .1)), ('edited', lambda o: setattr(o.data.vertices[5].co, 'z', o.data.vertices[5].co.z + .01)),
                          ('would lose', lambda o: o.vertex_groups.new(name='mine')), ('would lose', lambda o: o.data.uv_layers.new(name='mine'))):
        reset(); h = f.Head.from_cuts(); change(h.mesh); bpy.context.view_layer.update()
        refused(words, lambda: es.socket(h))
    reset(); h = f.Head.from_cuts()
    refused('needs every number', lambda: es.socket(h, {'high': .1}))
    refused('across, up', lambda: es.eye_set(h, look=(3, 0)))
    refused('eye= takes', lambda: es.expressions(h, eye={'open': 1}))
    mine = bpy.data.materials.new('eye iris'); es.eye_set(h)
    expect(not mine.use_nodes or mine.node_tree.nodes.get('Background') is None, 'a material of the user\'s that has the name was taken over')
    refused('has its eyes already', lambda: es.eye_set(h))
    refused('has its eyes already', lambda: es.expressions(h))
    reset(); h = f.Head.from_cuts(); brown = es.materials({'iris': es._flat('brown', '#7a4a1e')})
    for name in ('iris_ring', 'iris_low', 'iris_glow', 'shade_iris', 'pupil'):
        r, g, b = brown[name].diffuse_color[:3]; expect(r > g > b, f'with a brown iris {name} is not brown')


@case('eyes: the nose, mouth and eye line of the clay move with the controls, the jaw turns over many rows, and a saved head keeps its face')
def _():
    def tip(h): return min((p for p in h.shape if abs(p.x) < .003 and .2 < p.z < .42 and p.y < 0), key=lambda p: p.y).z
    for z in (.24, .34):
        reset(); h = f.Head.from_cuts(face={'nose_z': z})
        expect(abs(tip(h) - z) < .012, f'with nose_z={z} the tip of the clay nose is at {tip(h):.3f}')
    reset(); h = f.Head.from_cuts()
    bm = bmesh.new(); bm.from_mesh(h.mesh.data); bm.normal_update(); steep = 0
    for e in bm.edges:
        c = ((e.verts[0].co + e.verts[1].co) / 2 - h.at) / h.size
        if len(e.link_faces) == 2 and .10 < c.z < .40 and -.08 < c.y < .20 and abs(c.x) > .1: steep = max(steep, math.degrees(e.calc_face_angle(0)))
    bm.free()
    expect(steep < 15, f'the skin at the corner of the jaw folds by {steep:.0f} degrees from one row to the next')
    off = max((h.point(a, z, 0, True) - (h.at + p * h.size)).length for (a, z), p in zip(h._grid, h.shape))
    expect(off < 1e-5, f'head.point() leaves the clay by {off / h.size * 240:.1f} mm on a head of 240')
    path = out('jaw.json')
    for make, amount in (({'plain': True}, .5), (f.CUTS['young'], 1.0)):
        reset(); h = f.Head.from_cuts(**make); es.jaw_line(h, amount); was = [p.copy() for p in h.shape]; f.save_face(h.face, path)
        reset(); again = f.Head.from_cuts(face=f.load_face(path))
        off = max((a - b).length for a, b in zip(was, again.shape))
        expect(off < 1e-5, f'a saved head with jaw_line({amount}) comes back {off * 240:.1f} mm off')


@case('eyes: the face check says what one would see is wrong with finished eyes, and says nothing of sound ones')
def _():
    def data(o): return [o.data.vertices] + ([k.data for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else [])
    def move(parts, starts, by):
        for o in parts:
            if o.name.startswith(starts):
                for block in data(o):
                    for v in block: v.co += Vector(by) * h.size
    def shrink(parts, name):
        for o in parts:
            if o.name.startswith(name):
                for block in data(o):
                    middle = sum((v.co for v in block), Vector()) / len(block)
                    for v in block: v.co = middle + (v.co - middle) * .5
    def still(o, key):
        for k, rest in zip(o.data.shape_keys.key_blocks[key].data, o.data.vertices): k.co = rest.co
    def without(parts, *starts): parts[:] = [o for o in parts if not o.name.startswith(starts)]
    by = lambda parts, name: next(o for o in parts if o.name == name)
    wrong = {
        'missing': [lambda p: without(p, 'iris'), lambda p: without(p, 'eye white.L'), lambda p: without(p, 'lash.L')],
        'not in its opening': [lambda p: move(p, ('iris', 'pupil', 'glint'), (0, 0, -.12))],
        'smaller than its cut': [lambda p: shrink(p, 'iris ring')],
        'in front of the iris': [lambda p: move(p, ('iris', 'pupil', 'glint'), (0, .2, 0))],
        'no white close behind': [lambda p: move(p, ('eye white', 'eye shade'), (0, .2, 0))],
        'is sunk into the head': [lambda p: move(p, ('lash',), (0, .02, 0))],
        'floats off the skin': [lambda p: move(p, ('lash',), (0, -.06, 0))],
        'lies on the eye': [lambda p: move(p, ('brow',), (0, 0, -.1))],
        'look different ways': [lambda p: move(p, ('iris ring.L',), (-.02, 0, 0))],
        'keys are missing': [lambda p: h.mesh.shape_key_remove(h.mesh.data.shape_keys.key_blocks['blink.L'])],
        "'blink.L' does not do": [lambda p: still(by(p, 'lash.L'), 'blink.L')],
        "'angry.L' does not do": [lambda p: still(h.mesh, 'angry.L')],
        "'surprise.R' does not do": [lambda p: still(h.mesh, 'surprise.R')],
        'is covered by what': [lambda p: move(p, ('lash.L',), (0, -.012, -.055))],
        'parts of the eyes are missing': [lambda p: without(p, 'glint.'), lambda p: without(p, 'lash tufts.R')],
        'pupil of eye .L is not in the middle': [lambda p: move(p, ('pupil.L',), (.03, 0, 0))],
        'pupil of eye .L is hidden': [lambda p: move(p, ('pupil.L',), (0, .03, 0))],
        'eye white.L is turned inside out': [lambda p: by(p, 'eye white.L').data.flip_normals()],
        'the skin of head is turned inside out': [lambda p: h.mesh.data.flip_normals()],
        'stand away from it': [lambda p: move(p, ('lash tufts.L',), (0, 0, .12))],
        "'blink.L' does not do what": [lambda p: still(by(p, 'lash tufts.L'), 'blink.L')],
        'parts of the mouth are missing': [lambda p: without(p, 'mouth tongue')],
        'inside of the mouth stands before': [lambda p: move(p, ('mouth inside',), (0, -.05, 0))],
        'comes through the skin': [lambda p: [setattr(k.co, 'y', k.co.y - .02 * h.size) for name in ('look left', 'look up') for k in by(p, 'iris.L').data.shape_keys.key_blocks[name].data]],
        "'look left' does not do": [lambda p: still(by(p, 'iris ring.L'), 'look left')],
        "'open' does not do": [lambda p: still(by(p, 'mouth inside'), 'open')],
        "'brows up' does not do": [lambda p: [still(o, 'brows up') for o in p if o.name.startswith('brow')]],
    }
    for words, faults in wrong.items():
        for fault in faults:
            h, parts = build(); fault(parts); bpy.context.view_layer.update()
            found = musts(check(h, parts))
            expect(any(words in n for n in found), f'the face check says nothing of {words!r}: {found[:3]}')
    h, parts = build(); expect(not musts(check(h, parts)), f'a sound head is refused: {musts(check(h, parts))[:3]}')
    reset(); h = f.Head.from_cuts(); parts = es.expressions(h, eye={'look': (1, -1)})
    expect(not musts(check(h, parts)), f'eyes built looking aside are refused: {musts(check(h, parts))[:3]}')


@case('eyes: after round_normals the shading does not turn over with the lids, and past the eye it is that of the head without sockets')
def _():
    import toon
    h, parts = build(); toon.round_normals(h.mesh, box=True, mask=h.face_mask, amount=.6, smooth=40)
    def normals():
        seen = h.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        return [Vector(n.vector) for n in seen.corner_normals]
    rest = normals(); f.express(parts, {'happy.L': 1, 'happy.R': 1}); bpy.context.view_layer.update(); moved = normals()
    turned = max(math.degrees(a.angle(b, 0)) for a, b in zip(rest, moved))
    expect(turned < 2, f'the shading of the lids turns by {turned:.0f} degrees when they shut')


@case('eyes: the lids\' shadow lies over both the white and the iris')
def _():
    h, parts = build(); by = {o.name: o for o in parts}
    expect(len(by['eye shade.L'].data.polygons) > 100, 'there is no shadow on the white')
    shade = points(h, by['iris shade.L']); plate = h.socket['surface']
    top = max(p.z for p in points(h, by['iris ring.L']))
    expect(shade and max(p.z for p in shade) > top - .01, 'the shadow does not reach the top of the iris')
    for name in ('iris ring.L', 'iris.L', 'pupil.L'):
        tree = BVHTree.FromPolygons(points(h, by[name]), faces_of(by[name].data))
        under = [(p, tree.ray_cast(Vector((p.x, -3, p.z)), Vector((0, 1, 0)))[0]) for p in shade]
        under = [(p, q) for p, q in under if q is not None]
        expect(all(p.y < q.y for p, q in under), f'{name} is drawn over the lid\'s shadow')


@case('eyes: the expressions are shape keys that leave in a .glb as morph targets')
def _():
    h, parts = build()
    names = lambda o: [k.name for k in o.data.shape_keys.key_blocks][1:] if o.data.shape_keys else []
    have = {k for o in parts for k in names(o)}
    want = set(es.EYE_KEYS) | {'brows up', 'brows angry', 'brows sad', 'smile', 'sad', 'open', 'wide', 'round'}
    expect(want == have, f'keys missing or too many: {want ^ have}')
    expect({'blink.L', 'happy.R', 'surprise.L', 'angry.R'} <= set(names(h.mesh)), 'the lids on the head\'s own mesh have no keys')
    path = out('eyes.glb'); f.express(parts, {})
    with contextlib.redirect_stdout(io.StringIO()): bpy.ops.export_scene.gltf(filepath=path, export_morph=True)
    doc = gltf_json(path)
    got = {n for m in doc['meshes'] for n in (m.get('extras') or {}).get('targetNames', [])}
    expect(want <= got, f'not in the .glb: {want - got}')


@case('eyes: every age of Head() and the light mesh take them or refuse with a sentence, and an eye that does not fit is refused')
def _():
    for given in ({}, {'age': 'toddler'}, {'age': 'child'}, {'age': 'teenager'}, {'age': 'adult'}, {'age': 'elder'}, {'segments': 48, 'levels': 40}):
        reset(); h = f.Head.from_cuts(**given) if 'segments' in given else f.Head(**given)
        try: es.eye_set(h)
        except ValueError as e: expect(str(e).startswith('socket: '), f'{given}: {e}'); continue
        sealed = {tuple(sorted((r[-1][i - 1], r[-1][i]))) for r in h.socket['rings'].values() for i in range(len(r[-1]))}
        expect(open_edges(h.mesh.data) == sealed, f'{given}: the head is torn')
    for change in ({'eye_x': .04}, {'eye_width': .6}):
        reset(); h = f.Head(); h.face.update(change)
        try: es.eye_set(h)
        except ValueError as e: expect('does not fit' in str(e), f'{change}: {e}'); continue
        raise AssertionError(f'{change}: an eye that does not fit was cut')
    reset(); h = f.Head.from_cuts(); es.socket(h)
    for what, call in (('a second time', lambda: es.socket(h)), ('a side line after', lambda: h.profile([(0, 0, 0)])), ('a jaw after', lambda: es.jaw_line(h))):
        try: call()
        except ValueError: continue
        raise AssertionError(f'not refused: {what}')


@case('eyes: soft is the cut of eye unless another is asked for, and every cut passes the face check')
def _():
    for cut in (None, *es.CUTS):
        h, parts = build(cut)
        if cut is None: expect(h.socket['cut'] == es.CUTS['soft'], 'eyes without a cut are not the soft ones')
        expect(not musts(check(h, parts)), f'{cut}: {musts(check(h, parts))}')


@case('eyes: the jaw in clay leaves the front outline alone, folds nothing, and the neck is a tube of quads')
def _():
    def outline(h):
        tree = BVHTree.FromPolygons(h.shape, faces_of(h.mesh.data)); wide = []
        for i in range(1, 100, 2):
            lo, hi = 0.0, .6
            for _ in range(22):
                m = (lo + hi) / 2
                if tree.ray_cast(Vector((m, -3, i / 100)), Vector((0, 1, 0)))[0] is not None: lo = m
                else: hi = m
            wide.append(lo)
        return wide
    reset(); h = f.Head.from_cuts(plain=True); before = outline(h); was = [p.copy() for p in h.shape]
    es.jaw_line(h, 1.5); after = outline(h)
    worst = max(abs(a - b) for a, b in zip(before, after)) * 240
    expect(worst < .5, f'the outline seen from the front moved by {worst:.2f} mm of a 240 mm head')
    expect(max((a - b).length for a, b in zip(was, h.shape)) > .02, 'the jaw was not made')
    expect(not mesh_check.self_hits(h.mesh, quiet=True)['inside'], 'the jaw folds the skin into itself')
    reset(); h = f.Head.from_cuts(plain=True); es.jaw_line(h)
    tree = BVHTree.FromPolygons(h.shape, faces_of(h.mesh.data))
    deep = lambda x, z: tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))[0].y
    for i in range(9, 34):                                  # under the eyes the face only falls away from the middle line outward
        row = [deep(x / 100, i / 100) for x in range(0, 25) if tree.ray_cast(Vector((x / 100, -3, i / 100)), Vector((0, 1, 0)))[0] is not None]
        worst = max(a - b for a, b in zip(row, row[1:]))
        expect(worst < .0006, f'a hollow beside the middle line at height {i / 100}: {worst:.4f} deeper than further out')
    nose = 100 * (deep(0, .55) - deep(0, .25))
    expect(2.0 < nose < 3.6, f'the tip of the nose stands {nose:.1f} % of the head in front of the brow line')
    neck = es.neck(h)
    expect(not [e for e in open_edges(neck.data) if neck.data.vertices[e[0]].co.z < neck.data.vertices[e[1]].co.z - 1e-6], 'the neck has a slit down its side')


@case('eyes: the lower face of the standard head is one soft mound, and the skin runs under the chin without a ledge or a corner')
def _():
    for light in ({}, dict(segments=64, levels=48)):
        reset(); h = f.Head.from_cuts(**light)
        tree = BVHTree.FromPolygons(h.shape, faces_of(h.mesh.data))
        for x, low in ((.06, 4), (.10, 6)):                  # from the chin up to the mouth the skin comes forward at every step: no shelf
            depth = [100 * tree.ray_cast(Vector((x, -3, z / 100)), Vector((0, 1, 0)))[0].y for z in range(low, 19, 2)]
            rise = min(a - b for a, b in zip(depth, depth[1:]))
            expect(rise > .36, f'a shelf beside the mouth at x {x}: the skin comes forward only {rise:.2f} % of the head over one step of .02')
        lips = 100 * tree.ray_cast(Vector((0, -3, .14)), Vector((0, 1, 0)))[0].y
        expect(lips < -40.8, f'the lips lie back: {-lips:.1f} % of the head in front of the axis')
        under = [min(p.z for i in range(-20, 21) if (p := tree.ray_cast(Vector((i / 100, y / 100, -1)), Vector((0, 0, 1)))[0]) is not None) for y in range(-32, -5, 2)]
        angles = [math.degrees(math.atan2(b - a, .02)) for a, b in zip(under, under[1:])]
        expect(min(angles) > 6, f'a flat ledge under the chin: the side line rises at only {min(angles):.0f} degrees')
        turn = max(abs(b - a) for a, b in zip(angles, angles[1:]))
        expect(turn < 30, f'a corner of {turn:.0f} degrees in the side line under the chin')


def seen(o):
    """The points of an object as it is drawn now, keys and bones and all."""
    return [o.matrix_world @ v.co for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]


@case('eyes: looking to a corner, two keys at once, keeps the iris behind the lids and before the white, for each cut, and the face check says when not')
def _():
    for cut in es.CUTS:
        h, parts = build(cut); surface = h.socket['surface']
        inner = [o for o in parts if o.name.startswith(('iris', 'pupil', 'glint')) and o.name.endswith('.L')]
        for corner in (('left', 'up'), ('left', 'down'), ('right', 'up'), ('right', 'down')):
            weights = {'look ' + corner[0]: 1, 'look ' + corner[1]: 1}
            for extra in ({}, {'surprise.L': 1}, {'blink.L': 1}):
                P = mixed(h, h.mesh, {**weights, **extra}); tree = BVHTree.FromPolygons(P, faces_of(h.mesh.data))
                for o in inner:
                    V = mixed(h, o, {**weights, **extra})
                    front = max(surface.y(p.x, p.z) - p.y for p in V)
                    expect(front < .001, f'{cut}: {o.name} stands {front * 240:.1f} mm in front of the skin, {corner} {extra}')
                    if 'blink.L' in extra:
                        showing = sum(not hidden(tree, p, turn) for p in V for turn in (0, 40, 80))
                        expect(showing == 0, f'{cut}: {showing} points of {o.name} show through the shut lid, {corner}')
            whites = [(mixed(h, o, weights), faces_of(o.data)) for o in parts if o.name in ('eye white.L', 'eye shade.L')]
            behind = [BVHTree.FromPolygons(V, F) for V, F in whites]
            ring = mixed(h, next(o for o in inner if o.name == 'iris ring.L'), weights)
            under = sum(any(t.ray_cast(p - Vector((0, 1e-5, 0)), Vector((0, -1, 0)))[0] is not None for t in behind) for p in ring)
            expect(under == 0, f'{cut}: {under} points of the iris are behind the white, looking {corner}')


@case('eyes: anger and surprise give way as an eye shuts, one name sets both eyes, and the shut lids stay whole')
def _():
    h, parts = build(); S = h.socket
    value = lambda name: h.mesh.data.shape_keys.key_blocks[name].value
    brow = next(o for o in parts if o.name == 'brow.L')
    f.express(parts, {'angry': 1, 'brows angry': 0}); expect(brow.data.shape_keys.key_blocks['brows angry'].value == 0, 'a brow given by hand is overruled')
    f.express(parts, {'angry': 1, 'surprise': .5})
    expect(brow.data.shape_keys.key_blocks['brows angry'].value == 1, 'angry leaves the brows calm')
    expect(value('angry.L') == value('angry.R') == 1 and value('surprise.L') == value('surprise.R') == .5, 'the bare name does not set both eyes')
    f.express(parts, {'angry': 1, 'surprise': 1, 'blink.L': 1, 'happy.R': .5})
    expect(value('angry.L') == value('surprise.L') == 0, 'anger or surprise stays on a shut eye')
    near(value('angry.R'), .5, 1e-6, 'anger on an eye half shut')
    for face in ({'angry': 1, 'blink.L': 1, 'blink.R': 1}, {'angry': 1, 'happy.L': 1, 'happy.R': 1}, {'surprise': 1, 'blink.L': 1, 'blink.R': 1}, {'angry': 1, 'blink.L': .5, 'blink.R': .5}):
        f.express(parts, face); bpy.context.view_layer.update(); P = [(q - h.at) / h.size for q in seen(h.mesh)]
        for side, sign in (('L', 1), ('R', -1)):
            rim = [P[v] for v in S['rings'][side][S['rim']]]
            upper = sorted((p.x * sign, p.z) for t, p in zip(S['ts'], rim) if 0 <= t <= .5); lower = [(p.x * sign, p.z) for t, p in zip(S['ts'], rim) if t > .5]
            for x, z in lower:
                above = [a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0] or 1) for a, b in zip(upper, upper[1:]) if a[0] <= x <= b[0]]
                expect(not above or above[0] > z - .002, f'the upper lid of eye .{side} goes past the lower one under {face}')


@case('eyes: on a head bone the shading turns with the head when parented to it, and a weighted head with fixed normals is a must fix')
def _():
    import toon, rig_check
    h, parts = build(); toon.round_normals(h.mesh, box=True, mask=h.face_mask, amount=.6, smooth=40)
    normals = lambda: [Vector(n.vector) for n in h.mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.corner_normals]
    bpy.context.view_layer.update(); rest = normals()
    data = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', data); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    bone = data.edit_bones.new('head'); bone.head, bone.tail = (0, 0, 0), (0, 0, .2); bpy.ops.object.mode_set(mode='OBJECT'); bpy.context.view_layer.update()
    was = h.mesh.matrix_world.copy(); h.mesh.parent, h.mesh.parent_type, h.mesh.parent_bone = rig, 'BONE', 'head'
    bpy.context.view_layer.update(); h.mesh.matrix_world = was
    pose = rig.pose.bones['head']; pose.rotation_mode = 'XYZ'; pose.rotation_euler.y = math.radians(60); bpy.context.view_layer.update()
    turn = (pose.matrix @ data.bones['head'].matrix_local.inverted()).to_3x3()
    world = h.mesh.matrix_world.to_3x3()
    off = max(math.degrees((turn @ a).angle(world @ b, 0)) for a, b in zip(rest, normals()))
    expect(off < 1, f'parented to the bone, the shading is off by {off:.1f} degrees with the head turned 60')
    h.mesh.parent = None; g = h.mesh.vertex_groups.new(name='head'); g.add(range(len(h.mesh.data.vertices)), 1, 'REPLACE')
    h.mesh.modifiers.new('rig', 'ARMATURE').object = rig; bpy.context.view_layer.update()
    expect(any('its normals are fixed in the object' in str(n) for n in rig_check.check(rig, quiet=True)), 'a weighted head with fixed normals passes rig_check')


@case('eyes: a .glb of a head with fixed normals carries no normals for its morph targets, through the kit\'s exporters')
def _():
    import toon, export
    h, parts = build(); toon.round_normals(h.mesh, box=True, mask=h.face_mask, amount=.6, smooth=40)
    path = out('eyes_held.glb')
    with contextlib.redirect_stdout(io.StringIO()): export.scene(path, check=False)
    targets = [t for m in gltf_json(path)['meshes'] for p in m['primitives'] for t in p.get('targets', [])]
    expect(targets and not any('NORMAL' in t for t in targets), 'the morph targets carry normals of the folded lids')


@case('eyes: an iris of one\'s own material gives its shades its colour, and one that cannot be read is named')
def _():
    reset(); h = f.Head.from_cuts()
    mine = bpy.data.materials.new('brown'); mine.use_nodes = True
    mine.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.20, .07, .014, 1)
    m = es.materials({'iris': mine})
    for name in ('iris_ring', 'iris_low', 'iris_glow', 'shade_iris', 'pupil'):
        r, g, b = m[name].diffuse_color[:3]; expect(r > g > b, f'with a brown Principled iris {name} is not brown')
    picture = bpy.data.materials.new('painted'); picture.use_nodes = True; nt = picture.node_tree
    nt.links.new(nt.nodes.new('ShaderNodeTexImage').outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    said = io.StringIO()
    with contextlib.redirect_stdout(said): es.materials({'iris': picture})
    expect('cannot be read' in said.getvalue() and 'iris_ring' in said.getvalue(), f'nothing is said of a painted iris: {said.getvalue()!r}')


@case('eyes: the lights stand on one side of both eyes, the lash and the white have their size, and the parts take the materials given')
def _():
    for light, sign in ((None, -1), ('right', 1)):
        reset(); h = f.Head.from_cuts(); lash = es._flat('mine', '#102030')
        parts = es.expressions(h, {'lash': lash}, eye={'light': light} if light else {}); by = {o.name: o for o in parts}
        middle = lambda o: sum(points(h, o), Vector()) / len(o.data.vertices)
        for side in 'LR':
            lit = (middle(by['glint.' + side]).x - middle(by['iris ring.' + side]).x) * sign
            expect(lit > .012, f'the light of eye .{side} is not on the {light or "left"} side of its iris')
            gl = points(h, by['glint.' + side]); expect(max(p.x for p in gl) - min(p.x for p in gl) > .025, 'the big light is gone or a speck')
            V = points(h, by['lash.' + side]); thick = max(V[i + 3].z - V[i].z for i in range(0, 26 * 4, 4))          # along the lid; the point past the corner has its own
            expect(thick > .8 * es.CUTS['soft']['heavy'], f'the lash is {thick:.3f} thick at its heaviest')
            W = points(h, by['eye white.' + side]); eye = es.Eye(h.socket['shape'], h.socket['surface'], h.socket['ts'])
            expect(max(p.y - eye.plate(abs(p.x), p.z) for p in W) > .012, 'the white is a flat sheet behind the iris, no bowl')
            expect(by['lash.' + side].data.materials[0] == lash, 'the lash did not take the material given')
            for name in ('eye white.', 'iris ring.', 'pupil.'):
                o = by[name + side]
                expect(sum(p.normal.y * p.area for p in o.data.polygons) < 0, f'{o.name} faces into the head')
    V = points(h, by['mouth']); ends = [p.z for p in V if abs(p.x) > .8 * max(q.x for q in V)]; mid = [p.z for p in V if abs(p.x) < .004]
    S = points(h, by['mouth'], 'smile'); bend = lambda W: sum(W[i].z for i, p in enumerate(V) if abs(p.x) > .8 * max(q.x for q in V)) / len(ends) - sum(W[i].z for i, p in enumerate(V) if abs(p.x) < .004) / len(mid)
    expect(bend(S) - bend(V) > .005, f'a smile bends the mouth by only {bend(S) - bend(V):.4f}')
    shown = [mixed(h, by[name], {'open': 1, 'wide': 1}) for name in ('mouth tongue', 'mouth inside')]
    trees = [BVHTree.FromPolygons(V, faces_of(by[name].data)) for V, name in zip(shown, ('mouth tongue', 'mouth inside'))]
    at = sum(shown[0], Vector()) / len(shown[0])
    hits = [t.ray_cast(Vector((0, -3, at.z)), Vector((0, 1, 0)))[0] for t in trees]
    expect(hits[0] is not None and (hits[1] is None or hits[0].y < hits[1].y), 'with open and wide the tongue is behind the inside of the mouth')


@case('eyes: past the eye round_normals shades a head with sockets as the head without them, drawings lie on the skin over an opening, and UV and neck stay')
def _():
    import toon
    def shaded(h):
        toon.round_normals(h.mesh, box=True, squash=(1, 1, 1.7), mask=h.face_mask, amount=.6, smooth=40)
        me = h.mesh.data; got = {}
        for loop, n in zip(me.loops, me.corner_normals): got.setdefault(tuple(round(c, 5) for c in h.shape[loop.vertex_index]), Vector(n.vector))
        return got
    reset(); plain = f.Head.from_cuts(); plain.uv_mm(); whole = shaded(plain); old = plain.on_face(plain.face['eye_x'], plain.face['eye_z'])
    reset(); h = f.Head.from_cuts(); h.uv_mm(); es.socket(h); cut = shaded(h)
    both = whole.keys() & cut.keys()
    off = max(math.degrees(whole[k].angle(cut[k], 0)) for k in both)
    expect(len(both) > 1000 and off < 8, f'away from the eyes the shading differs by {off:.0f} degrees from the head without sockets')
    rings = [h.socket['rings']['L'][i] for i in (1, 2, 3)]
    for ring in rings:
        for v in ring:
            n = Vector(h.mesh.data.attributes['skin normal'].data[v].vector)
            expect(n.y < -.2, f'the held normal of a lid points {tuple(round(c, 2) for c in n)}, not out of the face')
            loop = next(i for i, l in enumerate(h.mesh.data.loops) if l.vertex_index == v)
            expect(Vector(h.mesh.data.corner_normals[loop].vector).y < -.3, 'round_normals turned the shading of a lid round')
    p = h.on_face(h.face['eye_x'], h.face['eye_z'])
    expect((p - old).length < .01 * h.size, f'a drawing over an opening lies {(p - old).length / h.size:.3f} from where the skin was')
    expect('face mm' in h.mesh.data.uv_layers, 'the face mm map was lost with the sockets')
    V = [(q - h.at) / h.size for q in (o.co for o in es.neck(h).data.vertices)]
    expect(abs(sum(q.x for q in V) / len(V)) < .002, 'the neck stands to one side')


@case('eyes: a face saved before the clay comes back as it was, the cut of eye is saved, and what does not fit is said, not raised')
def _():
    import json
    path = out('old.json')
    reset(); bare = f.Head.from_cuts(plain=True); was = [p.copy() for p in bare.shape]; f.save_face(bare.face, path)
    d = json.load(open(path)); d['cuts'].pop('plain', None); d['plain'] = False; json.dump(d, open(path, 'w'))
    reset(); said = io.StringIO()
    with contextlib.redirect_stdout(said): again = f.Head.from_cuts(face=f.load_face(path))
    expect(max((a - b).length for a, b in zip(was, again.shape)) < 1e-5 and 'saved without a face in clay' in said.getvalue(), f'an old file comes back changed, or nothing is said: {said.getvalue()!r}')
    reset(); h = f.Head.from_cuts(); es.eye_set(h, cut='narrow'); f.save_face(h, path)
    reset(); h = f.Head.from_cuts(face=f.load_face(path)); es.eye_set(h)
    expect(h.socket['cut'] == es.CUTS['narrow'], 'the cut of eye was not saved')
    reset(); said = io.StringIO()
    with contextlib.redirect_stdout(said): h = f.Head.from_cuts(face={'eye_z': .34, 'nose_z': .34})
    expect('bare cuts' in said.getvalue(), f'places the clay cannot take: {said.getvalue()!r}')
    reset(); h = f.Head.from_cuts(); parts = es.expressions(h, eye={'brow': False})
    expect(not any(o.name.startswith('brow') for o in parts), 'brows without being asked')
    reset(); h = f.Head.from_cuts()
    import toon
    toon.round_normals(h.mesh)
    try: es.socket(h)
    except ValueError as e: expect('normals of its own' in str(e), str(e))
    else: raise AssertionError('normals put on before the eyes are lost without a word')


@case('eyes: the face check judges the face at rest, whatever keys are set, and puts them back')
def _():
    h, parts = build(); keep = mesh_check.self_hits
    for face in ({'blink.L': 1, 'blink.R': 1}, {'happy.L': 1, 'happy.R': 1}, {'angry': 1}):
        f.express(parts, face); bpy.context.view_layer.update()
        expect(not musts(check(h, parts)), f'{face} is called a fault: {musts(check(h, parts))[:2]}')
        expect(all(h.mesh.data.shape_keys.key_blocks[k if '.' in k else k + '.L'].value == 1 for k in face), 'the keys were not put back')


main()
