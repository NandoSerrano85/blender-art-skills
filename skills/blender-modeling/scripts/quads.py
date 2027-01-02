"""A light mesh of clean quads from a detailed one, within a budget of faces, and a measure of what was lost on the way.

    import quads as q
    low = q.remesh(sculpt, 12000)                 # a new object in the same place; the sculpt is left as it is
    q.fit(low, sculpt)                            # how far it strays, and what of the sculpt it does not reach
    for part, n in q.share(parts, 12000).items(): q.remesh(part, n)      # one budget over a model made of parts
    r = q.skin(sculpt, 6000, symmetric=True)      # a sculpt, scan or generated model: rough skin, quads, back onto it, and what was lost
    q.compare(low, sculpt)                        # distance both ways in mm and % of the size, and the parts the light mesh lost

Two ways, the better one first. A model that was subdivided from a clean cage already has its light mesh: the same cage at a lower level, with
the loops where its maker put them. Anything else goes through QuadriFlow, which lays an even grid of quads that knows nothing of joints or
faces: right for props, rocks and hair, a start and no more for a body that bends (figure.retopo of blender-character-modeling has rings at the joints).
"""
import math, time
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'quads.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import finding, mesh_check
from finding import must, note, should


def _only(obj, *more):
    """Select these and no others, the first one active."""
    bpy.context.view_layer.update()                         # until then the list still holds an empty place for what was just removed
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in (obj, *more): o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _evaluated(obj, level=None, cage=False):
    """The mesh of obj as it is rendered, in its own space at real size (scale applied). level: subdivide to this level instead of the render
    one. cage=True: also without the modifiers that only add detail (displacement and what follows a subdivision)."""
    c = obj.copy(); bpy.context.scene.collection.objects.link(c)
    for m in list(c.modifiers):
        if not m.show_render: c.modifiers.remove(m)
        elif m.type in ('SUBSURF', 'MULTIRES'): m.levels = m.render_levels if level is None else min(level, m.render_levels)
        elif cage and m.type in ('DISPLACE', 'REMESH'): c.modifiers.remove(m)
    bpy.context.view_layer.update()
    ev = c.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    rest = obj.matrix_world.to_quaternion().to_matrix().inverted() @ obj.matrix_world.to_3x3()      # scale, and the slant that a turned part has under a stretched parent
    me.transform(rest.to_4x4())
    if rest.determinant() < 0: me.flip_normals()
    bpy.data.objects.remove(c); return me


def _placed(name, me, obj):
    """A new object with this mesh where obj stands. Scale and slant are already in the mesh."""
    o = bpy.data.objects.new(name, me); (obj.users_collection or [bpy.context.scene.collection])[0].objects.link(o)
    loc, rot = obj.matrix_world.translation, obj.matrix_world.to_quaternion(); o.matrix_world = Matrix.Translation(loc) @ rot.to_matrix().to_4x4(); bpy.context.view_layer.update(); return o


def count(obj):
    """The faces of obj as it is rendered, modifiers and all."""
    me = _evaluated(obj); n = len(me.polygons); bpy.data.meshes.remove(me); return n


def quad_share(me): return sum(p.loop_total == 4 for p in me.polygons) / max(1, len(me.polygons))


def _tree(me):
    bm = bmesh.new(); bm.from_mesh(me); t = BVHTree.FromBMesh(bm); bm.free(); return t


def _size(me): return max((max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)), default=0) or 1


def _levels(obj, faces):
    """The highest level of its own subdivision that fits the budget, or None: only when that mesh is quads and not too coarse to use."""
    top = max((m.render_levels for m in obj.modifiers if m.type in ('SUBSURF', 'MULTIRES') and m.show_render), default=0)
    for level in range(top, -1, -1):
        me = _evaluated(obj, level, cage=True)
        if quad_share(me) >= .95 and len(me.polygons) <= faces and (level == top or len(me.polygons) >= faces / 5): return me
        bpy.data.meshes.remove(me)
    return None


def _strips(bm):
    """Every line of edges that runs straight on through points with four edges, until it closes, meets a border or meets a point with more."""
    left, out = set(bm.edges), []
    for e in bm.edges:
        if e not in left: continue
        left.discard(e); line, whole = [e], len(e.link_faces) == 2
        for v in e.verts:
            now = e
            while len(v.link_edges) == 4 and not v.is_boundary:
                on = [x for x in v.link_edges if x is not now and not set(x.link_faces) & set(now.link_faces)]
                if len(on) != 1 or on[0] not in left: break
                now = on[0]; left.discard(now); line.append(now); v = now.other_vert(v); whole &= len(now.link_faces) == 2
        if whole: out.append(line)
    return out


def _thinned(src, faces):
    """`src` with whole lines of edges taken out, those first that the shape misses least, until it has at most `faces` faces. None when it was not
    built of such lines, or too few can go. What a person or a kit laid along a lock of hair or round an arm keeps its direction that way."""
    start = quad_share(src); least = .3 if len(src.polygons) <= 100 else .95 if faces > 300 else start - (.06 if start >= .95 else .2)      # a pupil is a fan of triangles inside rings of quads, and may stay one
    if len(src.polygons) <= min(faces, 100): return src.copy()
    if len(src.polygons) > 8 * faces or start < (.95 if faces > 300 else .6): return None
    bm = bmesh.new(); bm.from_mesh(src); size = _size(src)
    while len(bm.faces) > faces:
        def cost(line):                                     # how far the points of this line stand off the straight way between their neighbours on either side
            on, worst = {v for e in line for v in e.verts}, 0
            for v in on:
                side = [e.other_vert(v).co for e in v.link_edges if e not in inline and e.other_vert(v) not in on]
                if len(side) == 2: d = side[1] - side[0]; worst = max(worst, (v.co - side[0]).cross(d).length / max(d.length, 1e-12) + .02 * d.length)
            return worst
        lines = []
        for line in _strips(bm):
            inline = set(line); lines.append((cost(line), len(lines), line))
        used, gone, spare = set(), [], len(bm.faces) - faces
        for c, _, line in sorted(lines, key=lambda x: x[:2]):   # at most a third of the lines in one go, and never two side by side, so that the loss is spread
            if spare <= 0 or len(gone) > len(lines) / 3 or c > .1 * size: break
            near_ = {f for e in line for v in e.verts for f in v.link_faces}
            if near_ & used: continue
            used |= near_; gone.append(line); spare -= len(line)
        before = len(bm.faces)
        if gone: bmesh.ops.dissolve_edges(bm, edges=[e for line in gone for e in line], use_verts=True, use_face_split=False)
        if len(bm.faces) >= before: break
    me = src.copy(); bm.to_mesh(me); bm.free(); got = len(me.polygons)
    if got <= faces and got >= .4 * faces and quad_share(me) >= least: return me
    bpy.data.meshes.remove(me); return None


def _loose(me):
    """The faces of `me` by loose piece: a list of lists."""
    up = list(range(len(me.vertices)))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for a, b in me.edge_keys: up[top(a)] = top(b)
    of = {}
    for p in me.polygons: of.setdefault(top(p.vertices[0]), []).append(p)
    return list(of.values())


def _pieces(me):
    """The loose pieces of `me` as meshes of their own."""
    out = []
    for ps in _loose(me):
        to = {}; faces = [[to.setdefault(i, len(to)) for i in p.vertices] for p in ps]
        m = bpy.data.meshes.new('quads piece'); m.from_pydata([me.vertices[i].co[:] for i in to], [], faces); out.append(m)
    return out


def _apart(src, faces, sharp):
    """A part made of loose pieces (rivets, plates, the beads of a frame): each piece gets its own share and its own quads. One grid laid over all of
    them at once melts neighbours together. None when the budget is too small for that many pieces."""
    pieces = _pieces(src)
    if not 1 < len(pieces) <= faces // 12: [bpy.data.meshes.remove(m) for m in pieces]; return None
    obs = []; bm = bmesh.new()
    for m in pieces: o = bpy.data.objects.new('quads piece', m); bpy.context.scene.collection.objects.link(o); obs.append(o)
    try:
        for o, n in share(obs, faces, least=12).items():
            try: l = o if len(o.data.polygons) <= min(n, 100) else remesh(o, n, sharp=sharp, quiet=True)
            except RuntimeError:
                if len(o.data.polygons) > 1.5 * n: return None
                l = o
            bm.from_mesh(l.data)
            if l is not o: m = l.data; bpy.data.objects.remove(l); bpy.data.meshes.remove(m)
        if len(bm.faces) > faces: return None
        me = bpy.data.meshes.new('quads'); bm.to_mesh(me); return me
    finally:
        bm.free(); [bpy.data.objects.remove(o) for o in obs]; [bpy.data.meshes.remove(m) for m in pieces]


def _agree(bm):
    """Turn faces that disagree with their neighbours, each closed piece the way most of it already faced: Blender's own recalculation turns
    the inner wall of a hollow thing outward. Returns True if any had to be turned."""
    if not any(len(e.link_faces) == 2 and not e.is_contiguous for e in bm.edges): return False
    bm.normal_update(); was = {f: f.normal.copy() for f in bm.faces}; bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
    for piece in mesh_check.face_islands(bm):
        if sum(g.calc_area() * was[g].dot(g.normal) for g in piece) < 0: bmesh.ops.reverse_faces(bm, faces=piece)
    return True


def _sound(me, name, faces, close=False):
    """What QuadriFlow needs and refuses without: no edge with three faces, faces that agree, and no edge shorter than a third of a millimetre
    in Blender's units whatever the model's size (so remesh() works on it ten units large). It says so only in a warning and hands the mesh back
    as it was. close=True: lay a skin of small cubes over it whatever its state. Returns a list of what was done."""
    bm = bmesh.new(); bm.from_mesh(me); done = []; size = _size(me); fins = 0
    def weld(b):
        bmesh.ops.remove_doubles(b, verts=b.verts[:], dist=size * 5e-5); bmesh.ops.dissolve_degenerate(b, edges=b.edges[:], dist=size * 5e-5)
        bmesh.ops.delete(b, geom=[e for e in b.edges if not e.link_faces], context='EDGES'); bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    def tangled(b): return [e for e in b.edges if len(e.link_faces) > 2]
    weld(bm)
    while True:                                             # a fin: a face on an edge that already has two, ending in the open
        loose = list(dict.fromkeys(f for e in tangled(bm) for f in e.link_faces if any(x.is_boundary for x in f.edges)))      # in their order: a set of faces goes by memory, and no two builds are alike
        if not loose: break
        fins += len(loose); bmesh.ops.delete(bm, geom=loose, context='FACES')
    if fins: done.append(f'{fins} faces standing on an edge that already had two were left out')
    if _agree(bm): done.append('faces that pointed both ways were turned')
    bad, area = len(tangled(bm)), sum(f.calc_area() for f in bm.faces)
    while not bad and len(bm.faces) < faces: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)      # on a source coarser than what is asked it rounds the corners off
    bm.to_mesh(me); bm.free()
    if bad or close:                                        # inner walls: a skin of small cubes is closed whatever it was made from
        tmp = bpy.data.objects.new('quads tmp', me); bpy.context.scene.collection.objects.link(tmp)
        m = tmp.modifiers.new('v', 'REMESH'); m.mode, m.voxel_size = 'VOXEL', max(math.sqrt(area / max(faces, 1)) / 2.5, size / 400); bpy.context.view_layer.update()
        new = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(tmp)
        bm = bmesh.new(); bm.from_mesh(new); weld(bm); left = len(tangled(bm)); empty = not bm.faces; bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); bpy.data.meshes.remove(new)
        if empty or left: raise ValueError(f'{name}: {bad} edges are shared by more than two faces and the model is not closed, so no quad mesh can be laid over it. Delete the inner faces (mesh_check.check names them)')
        done.append(f'{bad} edges were shared by more than two faces: the skin was closed over them with voxels first' if bad else 'QuadriFlow refused it as it was, so its skin was closed with voxels first')
    return done


def _surface(tree, p, normal, size):
    """The nearest point of the source whose surface faces the same way: on a thin wall the nearest point of all may be on its other side."""
    co, n, _, d = tree.find_nearest(p)
    if co is None or normal.length == 0 or n.dot(normal) > 0: return co
    same = [(h[3], h[0]) for h in tree.find_nearest_range(p, max(d * 4, size * .03)) if h[1].dot(normal) > .2]
    return min(same, key=lambda h: h[0])[1] if same else co


def _calmed(me, faces):
    """Ribs of a knit, strands of a pompom, fur: detail finer than the quads to come. Quads laid over it land on crests and
    valleys by chance, while the normal map carries that detail anyway. So it is smoothed away first, over the width of one quad,
    and only where there is much of it: when that takes more than a sixteenth of the surface away. Returns whether it did."""
    import numpy as np
    n = len(me.vertices); E = np.empty(2 * len(me.edges), np.int64); me.edges.foreach_get('vertices', E); a, b = E.reshape(-1, 2).T; times = round(len(me.polygons) / max(faces, 1))
    if times < 8: return False
    P = np.empty(3 * n); me.vertices.foreach_get('co', P); old = P.copy(); P = P.reshape(-1, 3); many = np.maximum(np.bincount(np.r_[a, b], minlength=n), 1)[:, None]; before = sum(p.area for p in me.polygons)
    size = before
    for turn in range(8):
        for k in range(times):
            for pull in (.6, -.61):                         # a push back after every pull, or it shrinks
                to = np.stack([np.bincount(np.r_[a, b], np.r_[P[b, i], P[a, i]], n) for i in range(3)], 1) / many; P = P + pull * (to - P)
        me.vertices.foreach_set('co', P.ravel()); me.update(); last, size = size, sum(p.area for p in me.polygons)
        if turn == 0 and size > .94 * before: me.vertices.foreach_set('co', old); me.update(); return False
        if size > .97 * last: break                         # long strands take several rounds to go down
    return True


def _hard_lines(me, faces):
    """Length of the hard edges of a mesh, in sides of the quads to come, for each of those quads. Over a half there are more lines than quads
    could follow (every rib of a knit is one), and QuadriFlow, told to keep them, runs for minutes without an end."""
    bm = bmesh.new(); bm.from_mesh(me); side = math.sqrt(sum(f.calc_area() for f in bm.faces) / max(faces, 1)); n = sum(e.calc_length() for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)); bm.free()
    return n / max(side, 1e-12) / max(faces, 1)


def remesh(high, faces=12000, method='auto', sharp=True, name=None, quiet=False):
    """A new object of quads that follows `high`, with at most `faces` faces and as near to that as the shape allows. It takes the modifiers of
    `high` as rendered. method: 'auto' (its own cage at a lower level; else its own lines of edges thinned out; else its loose pieces one at a time; else QuadriFlow), 'levels' or 'quadriflow'. sharp: keep hard edges; a
    grown or worn thing is better off without. A model that is light already and all quads is copied as it is. Its materials are left behind.
    Two runs give the same mesh, except for a part whose walls cross: Blender's voxel remesh and QuadriFlow then differ by a few faces."""
    return _remesh(high, faces, method, sharp, name, quiet)


def _remesh(high, faces, method, sharp, name, quiet, mirror=False, calm=True):
    """remesh, with what skin asks of it besides. mirror: QuadriFlow lays one half and mirrors it, and leaves the two unsewn (_sew). calm:
    smooth away detail finer than the quads first."""
    if high.type != 'MESH': raise ValueError(f'{high.name} is a {high.type.lower()}: turn it into a mesh first')
    me = None if method == 'quadriflow' else _levels(high, faces); how = 'its own cage at a lower level'; done = []; calm_asked, calm = calm, False
    if me is None:
        if method == 'levels': raise ValueError(f'{high.name} has no level of its own with quads and at most {faces} faces')
        src = _evaluated(high); how = 'QuadriFlow'
        if len(src.polygons) < 1: raise ValueError(f'{high.name} has no faces')
        me = None if method == 'quadriflow' else _thinned(src, faces)
        if me: how = 'its own lines of edges, the least needed left out'; bpy.data.meshes.remove(src)
        elif method == 'auto':
            me = _apart(src, faces, sharp)
            if me: how = 'its loose pieces, one at a time'; bpy.data.meshes.remove(src)
    if me is None:
        k = 10 / _size(src); src.transform(Matrix.Scale(k, 4)); calm = calm_asked and _calmed(src, faces); was_open = any(n == 1 for n in _edge_faces(src).values()); done = _sound(src, high.name, faces); tree, size = _tree(src), _size(src); done += ['detail finer than its quads was smoothed away first: bake it'] * calm; keep = sharp and (len(src.polygons) < 8 * faces or _hard_lines(src, faces) < .5); ask, best = faces, None
        open_ = any(n == 1 for n in _edge_faces(src).values())
        for close in (False, True):
            if best: break
            if close:                                       # walls that touch or cross are more than it can take on some counts
                if was_open: break
                ask = faces; done += _sound(src, high.name, faces, close=True); open_ = False
            for turn in range(6):                               # it lands anywhere from a quarter under the number asked to a tenth over, and now and then fails on one number and not on the next
                if best and turn > 2 and len(best.polygons) >= .8 * faces: break
                tmp = bpy.data.objects.new('quads tmp', src.copy()); bpy.context.scene.collection.objects.link(tmp); _only(tmp)
                edge = open_; tmp.data.use_mirror_x = mirror           # without the mesh's own flag QuadriFlow's symmetry does nothing
                try: state = bpy.ops.object.quadriflow_remesh(mode='FACES', target_faces=max(8, int(ask)), use_preserve_sharp=keep, use_preserve_boundary=edge, use_mesh_symmetry=mirror, seed=0)
                except RuntimeError: state = None
                new = tmp.data; bpy.data.objects.remove(tmp); got = len(new.polygons)
                if state is None: bpy.data.meshes.remove(new); ask *= .97; continue
                if 'FINISHED' not in state or not got: bpy.data.meshes.remove(new); break
                if got <= faces and (best is None or got > len(best.polygons)):
                    if best: bpy.data.meshes.remove(best)
                    best = new
                else: bpy.data.meshes.remove(new)
                if best and len(best.polygons) >= .9 * faces: break
                ask *= min(2.0, faces * .97 / got)
        if best is None: raise RuntimeError(f'{high.name}: QuadriFlow gave no mesh within {faces} faces. Close it (mesh_check.check names what is open), or give more faces')
        me = best
        for v in me.vertices:                               # QuadriFlow cuts corners across thin floors and rims: put every point back on the surface
            co = _surface(tree, v.co, v.normal, size)
            if co is not None: v.co = co
        me.transform(Matrix.Scale(1 / k, 4))
        bpy.data.meshes.remove(src)
    welded = _welded(me)
    if welded: done.append(f'{welded} points that lay on others in {high.name} are merged')
    _capped(me)
    crossed = mesh_check.untangle(me) if how != 'its own cage at a lower level' else len(mesh_check.crossing(me))      # a cage is somebody's own work: say it, leave it
    me.materials.clear(); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.update(); me.name = name or high.name + ' low'
    low = _placed(me.name, me, high); low['quads'] = how
    if calm: low['smoothed'] = True
    if crossed: low['crossed'] = crossed; done.append(f'{crossed} faces pass through each other (mesh_check.self_hits says where)')
    if not quiet: print(f'{low.name}: {len(me.polygons):,} faces, {quad_share(me):.0%} quads, from {how}' + ''.join(f'. {d[0].upper()}{d[1:]}' for d in done))
    return low


def _welded(me):
    """Merge the points that lie on each other inside one loose piece, which a bevel that ran out of room leaves behind, and take out the faces without
    area. Pieces that only touch stay apart. Returns how many points went; a mesh that would lose its soundness by it is left alone."""
    size = _size(me); bm = bmesh.new(); bm.from_mesh(me); n = len(bm.verts); before = _knots(bm)
    for piece in mesh_check.face_islands(bm): bmesh.ops.remove_doubles(bm, verts=list(dict.fromkeys(v for f in piece if f.is_valid for v in f.verts)), dist=size * 1e-5)
    if len(bm.verts) < n: bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=size * 1e-6)
    gone = n - len(bm.verts)
    if gone and _knots(bm) <= before and bm.faces: bm.to_mesh(me); me.update()
    else: gone = 0
    bm.free(); return gone


def _capped(me):
    """A large crooked face that closes an end (the inside of a hat) cuts through the faces beside it: turn such a one into a fan round its middle."""
    bad = [i for i in mesh_check.crossing(me) if me.polygons[i].loop_total > 6]
    if not bad: return
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.poke(bm, faces=[bm.faces[i] for i in bad]); bm.to_mesh(me); bm.free(); me.update()


def _knots(bm): return sum(len(e.link_faces) > 2 for e in bm.edges)


def _edge_faces(me):
    n = {}
    for p in me.polygons:
        for k in p.edge_keys: n[k] = n.get(k, 0) + 1
    return n


def fit(low, high, quiet=False):
    """How well the light mesh stands for the detailed one: {'stray', 'lost', 'wrong', 'reach', 'notes'}. stray: how far its surface leaves the other,
    lost: how far the farthest hundredth of the detailed surface is from it (a part it does not reach), both as a share of the size. wrong: the
    share of its faces that lie on the far side of a thin wall. reach: the farthest point of all, in metres (a bake must look that far). A normal map can stand in for lost shape of about one hundredth, not for more."""
    a, b = _evaluated(low), _evaluated(high); to = high.matrix_world.to_quaternion().inverted() @ low.matrix_world.to_quaternion(); move = high.matrix_world.to_quaternion().inverted() @ (low.matrix_world.translation - high.matrix_world.translation)
    a.transform(Matrix.Translation(move) @ to.to_matrix().to_4x4()); size = _size(b); bm = bmesh.new(); bm.from_mesh(b); _agree(bm); bm.to_mesh(b); bm.free(); ta = _tree(a); wrong = 0; stray = []; far = 0
    if low.get('smoothed') and len(a.polygons):             # it was laid on the form under the strands, so that is what it is held to; only the bake has to reach their tips
        far = max(ta.find_nearest(v.co)[3] for v in b.vertices); _calmed(b, len(a.polygons))
    tb = _tree(b)
    for p in a.polygons:
        co, n, _, d = tb.find_nearest(p.center); stray.append(d)
        if n is not None and n.dot(p.normal) < -.2:          # two pieces that touch have faces back to back: right when one that looks the same way is there too
            wrong += not any(h[1].dot(p.normal) > .2 for h in tb.find_nearest_range(p.center, d + size * .002))
    step = max(1, len(b.vertices) // 8000); lost = sorted(ta.find_nearest(b.vertices[i].co)[3] for i in range(0, len(b.vertices), step))
    r = {'reach': max(far, lost[-1] if lost else 0), 'stray': max(stray, default=0) / size, 'lost': lost[int(.99 * (len(lost) - 1))] / size if lost else 0, 'wrong': wrong / max(1, len(a.polygons)), 'notes': []}; N = r['notes']
    if r['wrong'] > .01: N.append(must(f'{r["wrong"]:.1%} of the light mesh lies on the wrong side of a thin wall: the bake reads the other side there', 'Give this part more faces, or make the light mesh from its cage'))
    if r['lost'] > .02: N.append(should(f'parts of the detailed model are {r["lost"]:.1%} of its size away from the light mesh: a normal map cannot bring back lost shape', 'Give this part more faces, or make what sticks out a part of its own'))
    if r['stray'] > .04: N.append(should(f'the light mesh leaves the detailed one by up to {r["stray"]:.1%} of its size', 'Give this part more faces, or close the holes in the detailed model'))
    if far: N.append(note('strands or ribs finer than its quads are in the bake only: up close its outline is smooth', 'Leave it, or give this part its strands as cards or a mesh of their own'))
    bpy.data.meshes.remove(a); bpy.data.meshes.remove(b)
    return r if finding.done(N, low.name, 'quads.fit', quiet, f'{low.name}: follows {high.name} (strays {r["stray"]:.2%}, loses {r["lost"]:.2%} of its size)') is N else r


def share(parts, faces=12000, least=24):
    """{part: faces}: one budget over the parts of a model. Small parts get more than their area says, because eyes and buckles are looked at;
    a part that is light and all quads already keeps its own count, and what it leaves over goes to the others."""
    info, low = {}, {}
    for o in parts:
        me = _evaluated(o); n, q = len(me.polygons), quad_share(me); info[o] = (sum(p.area for p in me.polygons) ** .5, n if q >= .8 or q >= .6 and n <= 400 or n <= 100 else math.inf); loose = len(_loose(me)); bpy.data.meshes.remove(me)
        low[o] = n if n <= 100 else max(least, n // 2) if n <= 400 and q >= .6 else min(n, max(least, 24 * loose))       # an eye or a button of 240 faces is light already: under half of them it stops being round
    if sum(low.values()) > .6 * faces: low = dict.fromkeys(low, least)
    if least * len(info) > faces: raise ValueError(f'{len(info)} parts cannot share {faces} faces: that is under {least} each. Raise the budget, or join small parts made of the same stuff')
    out, left, open_ = {}, faces, dict(info)
    while open_:
        total = sum(w for w, _ in open_.values()) or 1; want = {o: max(low[o], int(left * w / total)) for o, (w, _) in open_.items()}
        full = [o for o, (_, own) in open_.items() if own <= want[o]] or [o for o in open_ if want[o] == low[o] and low[o] > left * open_[o][0] / total]
        if not full: out.update(want); break
        for o in full: out[o] = min(want[o], int(open_[o][1])) if open_[o][1] != math.inf else want[o]; left -= out[o]; del open_[o]
    return {o: out[o] for o in info}


# ------------------------------------------------------------------ from a sculpt, a scan or a generated model to a skin of quads
TRIES = ((8, 0), (8, .3), (24, 0), (40, .3), (16, .3))
# What each try gives QuadriFlow: (faces of the rough skin for each quad asked for, how far what is thinner than three quads is thickened, in
# quads). It spreads its faces evenly and loses thin parts, on one input and not on another; thickened, they get their share, and the points are
# laid back on the sculpt after. Neither is better everywhere (the research note for issue 23), so the choice between tries decides.
OPEN_MOST = .15          # nor is one wider than this share of the size ever closed unasked, however few the faces
NARROWED = .008          # a thin part has to be narrower by this share of the size too, or a fine tip a few millimetres thick counts
ADDED = .02              # the skin may stand this share of the sculpt's size off where nothing of it is: beyond it there is a spike or a web
TOLERANCE = .015         # a point of the sculpt further from the skin than this share of its size, or than a whole quad, belongs to a part that was lost
NEAR = .01               # a skin that leaves any point of the sculpt further away than this share of its size is the best try, not a good one
OPENING = 3              # an opening wider than this many quads may be meant (a hood, a sleeve, the rim of a cup): it is closed only when asked


def _world(obj):
    """The mesh of obj as rendered, in world space."""
    me = _evaluated(obj); w = obj.matrix_world; me.transform(Matrix.Translation(w.translation) @ w.to_quaternion().to_matrix().to_4x4()); return me


def _shells(me):
    """[(tree, lower corner, upper corner, closed)] of each loose piece, and the piece of each face."""
    out, of = [], [0] * len(me.polygons)
    for k, ps in enumerate(_loose(me)):
        V = [me.vertices[i].co for p in ps for i in p.vertices]; at = {}
        faces = [[at.setdefault(i, len(at)) for i in p.vertices] for p in ps]
        for p in ps:
            of[p.index] = k
        n = {}
        for p in ps:
            for e in p.edge_keys: n[e] = n.get(e, 0) + 1
        out.append((BVHTree.FromPolygons([me.vertices[i].co.copy() for i in at], faces), Vector(map(min, zip(*V))), Vector(map(max, zip(*V))), all(c == 2 for c in n.values())))
    return out, of


def _buried(p, own, shells, eps):
    """Is p inside another closed piece? No skin can reach what lies there."""
    for k, shell in enumerate(shells):
        if k == own: continue
        tree, lo, hi, closed = shell
        if not closed or any(p[i] < lo[i] or p[i] > hi[i] for i in range(3)): continue
        if tree.find_nearest(p)[3] <= eps: continue
        votes = 0
        for d in (Vector((.577, .577, .577)), Vector((-.301, .904, .301)), Vector((.123, -.492, .862))):
            n, at = 0, p
            while n < 200:
                hit = tree.ray_cast(at, d)[0]
                if hit is None: break
                n += 1; at = hit + d * eps
            votes += n % 2
        if votes >= 2: return True
    return False


def _outside(me):
    """-> (what can be seen from outside the other pieces: a tree of all of it, one of what is the sculpt's own, one of the caps over its
    openings or None; points over its own: vertices and samples by area)."""
    shells, of = _shells(me); size = _size(me); many = 1 < len(shells) <= 300; cap = me.attributes.get('cap')
    seen = [p for p in me.polygons if not (many and _buried(p.center, of[p.index], shells, size * 1e-4))] or list(me.polygons)
    own = [p for p in seen if not (cap and cap.data[p.index].value)]; lids = [p for p in seen if cap and cap.data[p.index].value]
    V = [v.co.copy() for v in me.vertices]
    def tree(ps): return BVHTree.FromPolygons(V, [tuple(p.vertices) for p in ps]) if ps else None
    use = sorted({i for p in own for i in p.vertices}); step = max(1, len(use) // 12000)
    owner = {i: of[p.index] for p in own for i in p.vertices}
    points = [V[i] for i in use[::step] if not (many and _buried(V[i], owner[i], shells, size * 1e-4))]
    return tree(seen), tree(own), tree(lids), points + _samples(me, own, 12000, shells if many else None, of, size)


def _samples(me, faces, n, shells=None, of=None, size=1.0):
    import bisect, random
    r = random.Random(1); total, cum, tris = 0.0, [], []
    for p in faces:
        v = [me.vertices[i].co for i in p.vertices]
        for k in range(1, len(v) - 1):
            total += (v[k] - v[0]).cross(v[k + 1] - v[0]).length / 2; cum.append(total); tris.append((v[0], v[k], v[k + 1], p.index))
    out = []
    for _ in range(n if total else 0):
        a, b, c, f = tris[min(len(tris) - 1, bisect.bisect(cum, r.random() * total))]; u, v = math.sqrt(r.random()), r.random()
        q = a * (1 - u) + b * (u * (1 - v)) + c * (u * v)
        if not (shells and _buried(q, of[f], shells, size * 1e-4)): out.append(q)
    return out


def _parts(points, far, reach):
    """The points of the sculpt that lie far from the skin, gathered into the parts they belong to: [{'centre', 'size', 'far', 'points'}]."""
    from mathutils.kdtree import KDTree
    tree = KDTree(len(points))
    for i, p in enumerate(points): tree.insert(p, i)
    tree.balance(); up = list(range(len(points)))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for i, p in enumerate(points):
        for _, j, _ in tree.find_range(p, reach): up[top(j)] = top(i)
    groups = {}
    for i in range(len(points)): groups.setdefault(top(i), []).append(i)
    out = []
    for g in groups.values():
        if len(g) < 3: continue
        lo, hi = Vector(map(min, zip(*(points[i] for i in g)))), Vector(map(max, zip(*(points[i] for i in g))))
        out.append({'centre': (lo + hi) / 2, 'size': max(hi - lo), 'far': max(far[i] for i in g), 'points': len(g)})
    return sorted(out, key=lambda x: -x['far'])


def _narrow(low_tree, high_tree, points, missed, size, mm):
    """Parts of the sculpt that came back thinner: a blade worn at both edges, a strap, a rod. Along the line from the skin to a missed point,
    the width is taken back across the sculpt from that point and back across the skin under it. -> [{'centre', 'was_mm', 'is_mm', 'lost': share, 'points'}] worst first."""
    def ends(tree, m, u):                                           # how far to the surface both ways from a point inside
        a, b = tree.ray_cast(m, u), tree.ray_cast(m, -u)
        return (a[3], b[3]) if a[0] is not None and b[0] is not None else None
    import numpy as np
    from mathutils.kdtree import KDTree
    near = KDTree(len(points))
    for i, p in enumerate(points): near.insert(p, i)
    near.balance(); eps = size * 2e-4; found = {}
    for i, p in enumerate(points):
        d = missed[i]
        if d < .003 * size: continue
        q, n = low_tree.find_nearest(p)[:2]; u = (p - q).normalized()
        if u.dot(n) < .9: continue                                  # the skin stands outside the sculpt here, or the way back is not straight across it
        start = p - u * eps
        around = [j for _, j, _ in near.find_range(p, .03 * size)]
        if len(around) >= 8:
            X = np.array([points[j] for j in around]); ev, E = np.linalg.eigh(np.cov(X.T))
            if ev[0] < .15 * ev[1]:                                 # a plate: its width is taken in its own plane, half way through it
                t = Vector(E[:, 0]); flat = u - t * u.dot(t); m = p - high_tree.find_nearest(p)[1] * eps; e = ends(high_tree, m, t)
                if flat.length > .5 and e and max(e) < .05 * size: u = flat.normalized(); start = m + t * (e[0] - e[1]) / 2 - u * eps
        e = ends(high_tree, start, u)
        if e is None: continue
        was = e[0] + e[1]
        if was > .25 * size or d < .12 * was: continue              # only what is thin, and only where it went back far enough to tell
        into = low_tree.ray_cast(start, -u, was + eps)              # into the skin, and out at its other side
        if into[0] is None: continue
        out = low_tree.ray_cast(into[0] - u * eps, -u)
        if out[0] is None: continue
        left = out[3] + eps
        if left >= .75 * was or was - left < NARROWED * size: continue
        found[i] = (1 - left / was, was, left)
    if not found: return []
    at = list(found); out = []
    for g in _parts([points[i] for i in at], [found[i][0] for i in at], .03 * size):
        if g['points'] < 8: continue
        near = sorted((found[i] for i in at if (points[i] - g['centre']).length <= g['size'] * .87 + .001 * size), reverse=True)
        if not near: continue
        share, was, left = near[len(near) // 10]                    # not the single worst point
        out.append({'centre': tuple(g['centre']), 'was_mm': was * mm, 'is_mm': left * mm, 'lost': share, 'points': g['points']})
    return sorted(out, key=lambda x: -x['lost'])


def _compare(low, high_tree, caps, high_points, size, mm):
    """low, the trees and the points are all in one space. Everything is measured against the sculpt as it is. caps: the lids laid over its
    openings, if any: 'stray' is 'added' without the skin that lies over them, to tell a spike from a closed opening."""
    a = _tree(low); missed = [a.find_nearest(p)[3] for p in high_points]
    mine = [v.co.copy() for v in low.vertices][::max(1, len(low.vertices) // 12000)] + _samples(low, low.polygons, 8000)
    added = [high_tree.find_nearest(p)[3] for p in mine]
    edge = math.sqrt(sum(p.area for p in low.polygons) / max(1, len(low.polygons))); tol = max(TOLERANCE * size, edge)
    stray = [d for d, p in zip(added, mine) if caps.find_nearest(p)[3] > tol] if caps else added      # only what lies on a lid is left out
    away = [i for i, d in enumerate(missed) if d > tol]; pts = [high_points[i] for i in away]
    lost = _parts(pts, [missed[i] for i in away], max(1.5 * edge, tol)) if pts else []
    def two(d): s = sorted(d) or [0]; return {'max_mm': s[-1] * mm, 'p99_mm': s[int(.99 * (len(s) - 1))] * mm, 'max_percent': s[-1] / size * 100, 'p99_percent': s[int(.99 * (len(s) - 1))] / size * 100}
    worst = tuple(high_points[max(range(len(missed)), key=missed.__getitem__)]) if missed else (0, 0, 0)
    return {'missed': two(missed), 'added': two(added), 'stray': two(stray), 'worst': worst, 'share': len(away) / max(1, len(high_points)),
            'narrow': _narrow(a, high_tree, high_points, missed, size, mm),
            'lost': [{'centre': tuple(x['centre']), 'size_mm': x['size'] * mm, 'far_mm': x['far'] * mm, 'far_percent': x['far'] / size * 100, 'points': x['points']} for x in lost]}


def _told(r, name, of):
    notes = []
    if r['lost']:
        worst = r['lost'][0]; big = [x for x in r['lost'] if x['points'] >= 12] or r['lost'][:1]; small = len(r['lost']) - len(big)
        where = '; '.join(f'at ({", ".join(f"{c:.2f}" for c in x["centre"])}), {x["far_mm"]:.0f} mm' for x in big[:3]) + (f'; and {small} small patches' if small else '')
        cure = 'Try another face count (more is not always better), or make that part an object of its own with its own faces'; n, s = len(big), 's' * (len(big) > 1)
        if worst['far_percent'] > 3: notes.append(must(f'{n} part{s} of {of} not followed by {name}: {where}', cure))
        else: notes.append(should(f'{n} part{s} of {of} not followed by {name}: {where}', cure))
    if r.get('narrow'):
        w = max(r['narrow'], key=lambda w: (w['lost'] >= .5, w['was_mm'] - w['is_mm'])); where = f'the part of {of} at ({", ".join(f"{c:.2f}" for c in w["centre"])}) is {w["is_mm"]:.3g} of {w["was_mm"]:.3g} mm wide in {name}' + (f', and {len(r["narrow"]) - 1} more places' if len(r['narrow']) > 1 else '')
        cure = 'Give it more faces, or make it an object of its own with its own faces'
        if w['lost'] >= .5: notes.append(must(f'half or more of a width of {of} is gone in {name}: {where}', cure))
        else: notes.append(should(f'a thin part of {of} came back narrower in {name}: {where}', cure))
    if r['stray']['max_percent'] > ADDED * 100: notes.append(should(f'{name} stands up to {r["stray"]["max_percent"]:.1f} % of its size ({r["stray"]["max_mm"]:.3g} mm) off {of} where nothing of it is', 'Lay it again with another face count, or look for a spike or a web between two parts'))
    return notes


def _say_compare(r, name, of):
    return f'{name} against {of}: missed {r["missed"]["max_percent"]:.2f} % of the size at most, {r["missed"]["p99_percent"]:.2f} % for 99 in 100 ({r["missed"]["max_mm"]:.3g} and {r["missed"]["p99_mm"]:.3g} mm); added {r["added"]["max_percent"]:.2f} and {r["added"]["p99_percent"]:.2f} % ({r["added"]["max_mm"]:.3g} and {r["added"]["p99_mm"]:.3g} mm)'


def compare(low, high, quiet=False):
    """How far apart are a light mesh and the sculpt, both ways, and which parts of the sculpt did it lose? {'missed': from the sculpt to the
    light mesh, 'added': from the light mesh to the sculpt (each 'max_mm', 'p99_mm', 'max_percent', 'p99_percent' of the sculpt's largest
    dimension), 'worst': where the farthest point of the sculpt is, 'share': of the sculpt's samples that lie in parts not followed,
    'lost': [{'centre', 'size_mm', 'far_mm', 'far_percent', 'points'}] worst first, 'narrow': [{'centre', 'was_mm', 'is_mm', 'lost', 'points'}]
    thin parts that came back a quarter narrower or more, 'stray': 'added' without the skin on a lid over an opening, 'notes'}. An opening of
    the sculpt that the light mesh closes is said. What lies inside another piece of the sculpt is left out. Changes neither."""
    a, b = _world(low), _world(high); mm = 1000 * bpy.context.scene.unit_settings.scale_length; size = _size(b)
    openings = _fill(b); _, own, caps, points = _outside(b); r = _compare(a, own, caps, points, size, mm)
    r['notes'] = _told(r, low.name, high.name)
    if caps:
        skin_, tol = _tree(a), TOLERANCE * size
        shut = [(at, wide) for at, wide in openings if wide > 2 * tol and skin_.find_nearest(caps.find_nearest(at)[0])[3] < tol]
        if shut:
            W = high.matrix_world; W = Matrix.Translation(W.translation) @ W.to_quaternion().to_matrix().to_4x4()
            r['notes'].append(should(f'{low.name} closes {"an opening" if len(shut) == 1 else f"{len(shut)} openings"} of {high.name}: {_opening_list(shut, W, mm)}', 'Take out the faces over it, unless it is meant to be closed'))
    finding.done(r['notes'], low.name, 'quads.compare', quiet, _say_compare(r, low.name, high.name))
    bpy.data.meshes.remove(a); bpy.data.meshes.remove(b); return r


def _rims(bm):
    """The openings of a mesh, each the edges of one rim."""
    left = {e for e in bm.edges if e.is_boundary}; out = []
    while left:
        rim = [left.pop()]
        for e in rim:
            for v in e.verts:
                for f in v.link_edges:
                    if f in left: left.remove(f); rim.append(f)
        out.append(rim)
    return out


def _fill(me):
    """Lay a cap over every opening of `me` and mark the caps, so that they are not taken for the sculpt. Returns [(centre, width across)]."""
    bm = bmesh.new(); bm.from_mesh(me); size = _size(me); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=size * 5e-5)
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    rims = _rims(bm); out = []
    for rim in rims:
        P = [v.co for e in rim for v in e.verts]; lo, hi = Vector(map(min, zip(*P))), Vector(map(max, zip(*P))); out.append(((lo + hi) / 2, max(hi - lo)))
    if rims:
        cap = bm.faces.layers.int.new('cap'); made = bmesh.ops.holes_fill(bm, edges=[e for rim in rims for e in rim], sides=0)['faces']
        for f in made: f[cap] = 1
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    return sorted(out, key=lambda x: -x[1])


def _opening_list(openings, to_world, mm):
    said = '; '.join(f'{across * mm:.0f} mm across at ({", ".join(f"{c:.2f}" for c in to_world @ at)})' for at, across in openings[:4])
    return said + (f'; and {len(openings) - 4} smaller' if len(openings) > 4 else '')


def _solid(me, name, close, to_world, mm, faces):
    """Weld, drop what is loose and cap the openings of `me`, which the voxel step needs. An opening wide enough to be meant is refused unless
    `close`. Returns [(centre, width across)] of what was closed."""
    size = _size(me); openings = _fill(me); bm = bmesh.new(); bm.from_mesh(me)
    area = sum(f.calc_area() for f in bm.faces); flat = abs(bm.calc_volume(signed=True)) < area * size * 1e-3
    left = sum(e.is_boundary for e in bm.edges); bm.free()
    if flat: raise ValueError(f'{name} is a sheet with no inside, and a skin cannot be laid over it. Give it a thickness (a Solidify modifier) first')
    wide = [o for o in openings if o[1] > min(OPENING * math.sqrt(area / faces), OPEN_MOST * size)]
    if wide and not close:
        raise ValueError(f'{name} has {len(wide)} wide opening{"s" * (len(wide) > 1)} that a skin would close: {_opening_list(wide, to_world, mm)}. If it is meant (a hood, a sleeve, the rim of a cup, a sheet), give {name} a thickness first (a Solidify modifier). If it is damage or a bottom that may be closed, say so: close_openings=True')
    if left: raise ValueError(f'{name} has holes that could not be closed ({left} open edges). Close it (intake.clean does the safe repairs) and run again')
    return openings


def _voxel(me, voxel):
    tmp = bpy.data.objects.new('quads voxel', me); bpy.context.scene.collection.objects.link(tmp)
    m = tmp.modifiers.new('v', 'REMESH'); m.mode, m.voxel_size = 'VOXEL', voxel; bpy.context.view_layer.update()
    new = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(tmp); bpy.data.meshes.remove(me); return new


def _rough(me, voxel):
    """The voxel skin of `me` (which it uses up). A thing of a few centimetres or less is worked at ten units across, or the remesh gives nothing."""
    k = 10 / _size(me) if _size(me) < .05 else 1; me.transform(Matrix.Scale(k, 4)); new = _voxel(me, voxel * k); new.transform(Matrix.Scale(1 / k, 4)); return new


def _thicken(me, amount, edge, step):
    """Push the surface out along its normals where the part behind it is thinner than three quads of `edge`, by up to `amount` of one.
    step: the size of a face of `me`, which the ray starts below."""
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); tree = BVHTree.FromBMesh(bm); push = []
    for v in bm.verts:
        hit = tree.ray_cast(v.co - v.normal * step * .5, -v.normal, 3 * edge)
        if hit[0] is not None: push.append((v, v.normal * amount * edge * min(1.0, 2 * max(0.0, 1 - (hit[3] + step * .5) / (3 * edge)))))
    for v, d in push: v.co += d
    bm.to_mesh(me); bm.free(); me.update(); return me


def _sew(me):
    """QuadriFlow lays one half and mirrors it, and leaves the two unsewn, each often closed by a lid of its own in the mirror plane. The lids
    are taken out, then every point of a rim is paired with its mirror image on the other rim: pairs are made one point on the plane; a rim that
    is apart all the way round, by a quad at most, is joined to its twin by a strip of quads, turned as the faces beside it. Nothing is filled.
    Returns True when every rim was paired and no face lies in the mirror plane; whether the result holds together is for the caller to count."""
    from mathutils.kdtree import KDTree
    bm = bmesh.new(); bm.from_mesh(me); edge = math.sqrt(sum(f.calc_area() for f in bm.faces) / max(1, len(bm.faces)))
    lids = [f for f in bm.faces if all(abs(v.co.x) < .02 * edge for v in f.verts)]
    if lids: bmesh.ops.delete(bm, geom=lids, context='FACES')               # with the edges and points that only they used
    rim = [v for v in bm.verts if v.is_boundary]; sound = True
    if rim:
        half = {v: sum(f.calc_center_median().x for f in v.link_faces) > 0 for v in rim}      # which half a point belongs to, also on the plane
        sides = [[v for v in rim if half[v] == h] for h in (False, True)]; trees = []
        for some in sides:
            tree = KDTree(len(some))
            for i, v in enumerate(some): tree.insert(v.co, i)
            tree.balance(); trees.append(tree)
        twin = {}
        for v in rim:
            other = not half[v]; _, i, d = trees[other].find(Vector((-v.co.x, v.co.y, v.co.z))) if sides[other] else (None, None, math.inf)
            if d > .35 * edge: sound = False
            else: twin[v] = sides[other][i]
        sound = sound and all(twin.get(twin[v]) is v for v in twin)
        if sound:
            join = []; done = set()
            for loop in _rims(bm):
                V = {v for e in loop for v in e.verts}
                if min(abs(v.co.x) for v in V) >= .3 * edge:               # apart all the way round: a strip of quads across, taken once, from the +X side
                    if max(abs(v.co.x) for v in V) > edge: sound = False     # a hole far from the middle is no seam: no tube through the body
                    if half[next(iter(V))]: join += loop
                    done |= V | {twin[v] for v in V}
            weld = {}
            for v in rim:
                if v in done or v in weld or v in weld.values(): continue
                w = twin[v]; v.co = (v.co + w.co) / 2; v.co.x = 0
                if w is not v: weld[w] = v
            if weld: bmesh.ops.weld_verts(bm, targetmap=weld)
            for e in join if sound else []:
                loop = e.link_loops[0]; a, b = loop.vert, loop.link_loop_next.vert
                try: bm.faces.new((b, a, twin[a], twin[b]))          # the other way along the shared edge than the face beside it
                except ValueError: sound = False
    sound = sound and not any(all(abs(v.co.x) < 1e-6 for v in f.verts) for f in bm.faces)
    bm.to_mesh(me); bm.free(); me.update(); return sound


def _open_edges(me): return sum(n == 1 for n in _edge_faces(me).values())


def _volume(me):
    """The volume inside `me`: below zero when it is turned inside out."""
    bm = bmesh.new(); bm.from_mesh(me); v = bm.calc_volume(signed=True); bm.free(); return v


def _wanted(me, size):
    """How many pieces a skin of `me` should have: its shells that do not overlap or lie inside one another."""
    shells, of = _shells(me); n = len(shells)
    if n < 2 or n > 300: return n
    up = list(range(n))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    first = {}
    for p in me.polygons: first.setdefault(of[p.index], p.center)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = shells[i], shells[j]
            if any(a[1][k] > b[2][k] or b[1][k] > a[2][k] for k in range(3)): continue
            if a[0].overlap(b[0]) or _buried(first[i], 0, [None, b], size * 1e-4) or _buried(first[j], 0, [None, a], size * 1e-4): up[top(j)] = top(i)
    return len({top(i) for i in range(n)})


def _score(missed, added, lost, crossing, loose, open_, melted=0, narrow=0.0):
    """How bad one try is, from plain numbers; lower is better. missed: (99th percentile, farthest) and added: farthest, in % of the sculpt's
    size; lost: the share of the sculpt's samples that lie in parts not followed; crossing: faces that pass through others; loose: pieces over
    what the try's rough skin has; open_: open edges left; melted: pieces of the sculpt that stand apart and are joined; narrow: the worst
    share of its width a thin part lost (from a quarter). A mesh that does not hold together loses to any that does; then the one with the
    right number of pieces; then what is lost and stands off over the line count together; then crossing faces, then how narrow."""
    p99, far = missed
    return (loose > 0 or open_ > 0, max(0, loose) + open_, melted, round(100 * lost + max(0, added - ADDED * 100), 2), crossing, round(narrow, 1), round(p99, 3), round(far, 3))


def _enough(lost_parts, added, crossing, loose, open_, melted=0, narrow=()):
    """Is there nothing left for another try to mend?"""
    return not lost_parts and not narrow and added <= ADDED * 100 and not crossing and loose <= 0 and melted <= 0 and not open_


def _drop(o):
    me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)


def _halves(me, tree, size, mirror):
    """Every point back onto the sculpt; with mirror, each and its twin move alike, and the middle stays in the middle."""
    from mathutils.kdtree import KDTree
    me.update(); N = [v.normal.copy() for v in me.vertices]; P = [v.co.copy() for v in me.vertices]; twin = []
    if mirror:
        k = KDTree(len(P))
        for i, p in enumerate(P): k.insert(p, i)
        k.balance(); twin = [k.find(Vector((-p.x, p.y, p.z))) for p in P]
        near = .25 * math.sqrt(sum(p.area for p in me.polygons) / max(1, len(me.polygons)))      # untangling can have nudged one side
    to = [(_surface(tree, p, n, size) or p) for p, n in zip(P, N)]
    for i, v in enumerate(me.vertices):
        q = to[i]
        if mirror and twin[i][2] < near and twin[twin[i][1]][1] == i:
            j = twin[i][1]; other = to[j]; q = Vector(((q.x - other.x) / 2, (q.y + other.y) / 2, (q.z + other.z) / 2))
            if j == i: q.x = 0
        v.co = q


def skin(high, faces=6000, symmetric=False, name=None, quiet=False, close_openings=False, tries=len(TRIES)):
    """From a dense mesh (a sculpt, a scan, a generated model) to a clean skin of at most `faces` quads, in stages: a rough even skin of small
    cubes over a copy, quads laid on that (QuadriFlow), every point put back on the sculpt. The sculpt is not changed, nor the selection.

    QuadriFlow can lose an ear, cut a thin bar in two or throw a spike on one input and not on the next. While something is lost, stands more
    than 2 % off or passes through itself, it is tried again on another input (on some with what is thin thickened first), up to `tries` times, and the best is kept; a line is printed for
    each. One try took 7 to 48 s for a sculpt of 100,000 to 500,000 triangles (2,000 to 16,000 faces), and all of them up to four and a half
    minutes on four cores. The same input may not give the same mesh twice where faces of a try cross.

    symmetric: both halves the same across the object's own X; the sculpt must be symmetric itself. Where no try can be sewn down the middle,
    the skin is laid without symmetry and that is said. Openings up to three quads across are closed in the copy and named; a wider one is
    refused unless close_openings=True. A sheet is refused. Distances are measured against the sculpt as it is. Returns {'low': the new object,
    'faces', 'holes', 'openings', 'worst', 'tries', 'symmetric', 'crossing', 'pieces', 'missed', 'added', 'stray', 'lost', 'notes'} (compare
    says what they mean; 'stray' is 'added' without the skin over closed openings)."""
    if high.type != 'MESH' or not high.data.polygons: raise ValueError(f'{high.name} is not a mesh with faces')
    if faces < 6 or tries < 1: raise ValueError(f'faces={faces}, tries={tries}: a skin needs at least 6 faces and one try')
    was = (bpy.context.view_layer.objects.active, list(bpy.context.selected_objects), bpy.context.object.mode if bpy.context.object else 'OBJECT')
    if was[2] != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    objects, meshes = set(bpy.data.objects), set(bpy.data.meshes); result = None
    src = _evaluated(high)
    try:
        mm = 1000 * bpy.context.scene.unit_settings.scale_length; W = high.matrix_world; W = Matrix.Translation(W.translation) @ W.to_quaternion().to_matrix().to_4x4()
        openings = _solid(src, high.name, close_openings, W, mm, faces); holes = len(openings); size = _size(src); area = sum(p.area for p in src.polygons); tree, own, caps, points = _outside(src)
        notes = [note(f'{holes} opening{"s" * (holes > 1)} of {high.name} closed in the copy the skin was laid on: {_opening_list(openings, W, mm)}', 'If one is meant, give the mesh a thickness (a Solidify modifier) and run again')] if holes else []
        if symmetric:
            off = [tree.find_nearest(Vector((-p.x, p.y, p.z)))[3] for p in points]
            if sorted(off)[int(.99 * (len(off) - 1))] > TOLERANCE * size:
                notes.append(should(f'{high.name} is not the same on both sides of its own X, and a symmetric skin cannot follow it', 'Sculpt it symmetric, or put its origin on its middle, or ask for symmetric=False'))
        best, count, why, wanted, turned = None, 0, '', _wanted(src, size), 0
        for mirror in ([True, False] if symmetric else [False]):
            for density, thick in TRIES[:tries]:
                start = time.time(); step = max(math.sqrt(area / (faces * density)), size / 600); rough = _rough(src.copy(), step)
                whole = len(_loose(rough))                                  # the pieces this try's rough skin has
                if thick: _thicken(rough, thick, math.sqrt(area / faces), step)
                tmp = _placed('quads rough', rough, high); count += 1; before = set(bpy.data.meshes)
                try: low = _remesh(tmp, faces, 'quadriflow', False, name or high.name + ' skin', True, mirror=mirror, calm=False)
                except (RuntimeError, ValueError) as e:                     # what it was working on is left behind: take it out
                    why = str(e)
                    for m in [m for m in bpy.data.meshes if m not in before and not m.users]: bpy.data.meshes.remove(m)
                    continue
                finally: bpy.data.objects.remove(tmp); bpy.data.meshes.remove(rough)
                sewn = _sew(low.data) if mirror else True
                loose, open_ = len(_loose(low.data)) - whole, _open_edges(low.data)
                if mirror and (not sewn or loose > 0 or open_):
                    if not quiet: print(f'  try {count}: {density} to 1{", thickened" * bool(thick)}, cannot be sewn down the middle ({time.time() - start:.0f} s)')
                    _drop(low); continue
                if _volume(low.data) <= 0:
                    turned += 1
                    if not quiet: print(f'  try {count}: {density} to 1{", thickened" * bool(thick)}, comes out inside out ({time.time() - start:.0f} s)')
                    _drop(low); continue
                _halves(low.data, tree, size, mirror); low.data.update()
                r = _compare(low.data, own, caps, points, size, mm); r['symmetric'] = mirror; r['crossing'] = len(mesh_check.crossing(low.data)); r['pieces'] = max(0, loose); r['open'] = open_; r['melted'] = max(0, wanted - len(_loose(low.data)))
                score = _score((r['missed']['p99_percent'], r['missed']['max_percent']), r['stray']['max_percent'], r['share'], r['crossing'], loose, open_, r['melted'], r['narrow'][0]['lost'] if r['narrow'] else 0)
                if not quiet: print(f'  try {count}: {density} to 1{", thickened" * bool(thick)}, missed {r["missed"]["max_mm"]:.1f} mm, stands off {r["stray"]["max_mm"]:.1f} mm, {len(r["lost"])} lost, {r["crossing"]} crossing ({time.time() - start:.0f} s)')
                if best is None or score < best[0]:
                    if best: _drop(best[1])
                    best = (score, low, r)
                else: _drop(low)
                b = best[2]
                if _enough(b['lost'], b['stray']['max_percent'], b['crossing'], b['pieces'], b['open'], b['melted'], b['narrow']): break
            if best: break                              # without symmetry only when no symmetric try could be sewn
        if best is None: raise RuntimeError(f'{high.name}: no quad skin could be laid: {why or ("every try came out inside out" if turned else "no try could be sewn down the middle")}')
        _, low, r = best; low.name = name or high.name + ' skin'; low.data.name = low.name; low['quads'] = 'a voxel skin and QuadriFlow'
        r['worst'] = tuple(W @ Vector(r['worst'])); r['openings'] = [{'centre': tuple(W @ at), 'across_mm': across * mm} for at, across in openings]
        for x in r['lost'] + r['narrow']: x['centre'] = tuple(W @ Vector(x['centre']))
        notes += _told(r, low.name, high.name); open_ = r.pop('open'); r.pop('share')
        if r['melted']: notes.append(should(f'{r["melted"]} piece{"s" * (r["melted"] > 1)} of {high.name} that stand apart are melted together in {low.name}', 'Give it more faces, or skin each piece as an object of its own'))
        if symmetric and not r['symmetric']: notes.append(should(f'{low.name} is not symmetric: no try could be sewn down the middle without cutting {high.name} apart', 'Its two halves differ there, as round a ring that lies across the middle: try another face count, or use it without symmetry'))
        if r['pieces']: notes.append(must(f'{low.name} comes in {r["pieces"]} more pieces than {high.name}: something thin is cut through', 'Try another face count, or make the thin part an object of its own'))
        if r['crossing']: notes.append(should(f'{r["crossing"]} faces of {low.name} pass through others', 'Try another face count; mesh_check.self_hits says where'))
        if r['missed']['max_percent'] > NEAR * 100:
            notes.append(should(f'{low.name} is the best of {count} tr{"ies" if count > 1 else "y"} and still leaves {high.name} {r["missed"]["max_percent"]:.1f} % of its size ({r["missed"]["max_mm"]:.3g} mm) off at ({", ".join(f"{c:.2f}" for c in r["worst"])})', 'Try another face count (more is not always better); a thin part that stays lost needs an object of its own with its own faces'))
        if open_: notes.append(must(f'{open_} edges of {low.name} are open', 'Try another face count, or close them by hand'))
        odd = sum(p.loop_total != 4 for p in low.data.polygons)
        if odd: notes.append(should(f'{odd} faces of {low.name} are not quads', 'Redraw them, or try another face count'))
        finding.done(notes, low.name, 'quads.skin', quiet, _say_compare(r, low.name, high.name) + f' ({len(low.data.polygons):,} quads)'); result = low
        return {'low': low, 'faces': len(low.data.polygons), 'holes': holes, 'tries': count, **r, 'notes': notes}
    finally:
        for o in [o for o in bpy.data.objects if o not in objects and o != result]: bpy.data.objects.remove(o)      # also when it is stopped by hand
        for m in [m for m in bpy.data.meshes if m not in meshes and not m.users]: bpy.data.meshes.remove(m)
        for o in bpy.context.selected_objects: o.select_set(False)
        for o in was[1]: o.select_set(True)
        bpy.context.view_layer.objects.active = was[0]
        if was[2] != 'OBJECT' and was[0]: bpy.ops.object.mode_set(mode=was[2])
