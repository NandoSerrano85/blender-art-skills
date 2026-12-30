"""Find the modelling faults that make renders look wrong or break later stages. Run on a file, or call check() inside Blender.

    blender -b scene.blend -P mesh_check.py            (or)            import mesh_check; mesh_check.check()

    rows, triangles = mesh_check.check(objs, expect_size=(.02, 3))     # rows: [(object name, triangles, [notes])]
    mesh_check.contact(objs)                                           # parts that touch nothing: they float
    mesh_check.printable(obj)                                          # holes, thin walls and overhangs, before 3D printing

Every note names a fault and its cure, and says how bad it is: must fix, should fix or a note (finding.py). As a command it ends with exit
code 1 while a must fix stands, and  -- --json out.json  writes the list to a file. What each one looks like in a render, and why it matters, is in references/pitfalls.md.
"""
import math, os, sys
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'mesh_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BENDS = {'SUBSURF', 'MULTIRES', 'ARMATURE'}          # under these, topology decides how the surface behaves


def check(objects=None, budget=2_000_000, quiet=False, expect_size=None, json=None, closed=None):
    """expect_size=(smallest, largest) in metres: the range the largest side of each object should fall in, for example (.02, 3) for
    things on a table and in a room. Without it only absurd sizes are reported. json: a path to write the findings to, with the stamp (finding.py).
    closed: True, or a list of objects: these are meant to be solid, so any open edge left in them is a must fix. Without it a hole is only a
    note, because the mesh does not say whether it is a broken box or a sleeve. As a command:  -- --closed"""
    if closed is None: closed = __name__ == '__main__' and finding.asked('--closed')
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and not o.hide_render]
    dg = bpy.context.evaluated_depsgraph_get()
    rows, total, seen, where = [], 0, {}, []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        tris = len(me.loop_triangles); total += tris
        after = None
        whole = closed is True or bool(closed) and o in closed
        if o.modifiers and o.data.name not in seen and (whole or tris < 400_000):      # what the modifiers leave behind: a mirror with a gap, a failed cut
            fb = bmesh.new(); fb.from_mesh(me)
            after = (sum(1 for e in fb.edges if e.is_boundary), sum(1 for e in fb.edges if not e.is_manifold and not e.is_boundary and e.link_faces), *_unmet(o, fb)); fb.free()
        ev.to_mesh_clear()
        M = o.matrix_world; step = max(1, len(o.data.vertices) // 24)
        where.append((o, [M @ o.data.vertices[k].co for k in range(0, len(o.data.vertices), step)], max(o.dimensions), len(o.data.vertices)))
        if o.data.name in seen: continue
        seen[o.data.name] = 1
        bm = bmesh.new(); bm.from_mesh(o.data)
        shell = bm.faces.layers.int.get('ink_shell')         # an outline that toon.ink_mesh put in the mesh is a copy turned inside out on purpose: the skin is judged without it
        if shell: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[shell]], context='FACES')
        bm.normal_update()
        notes = []
        size = max(o.dimensions) or 1
        kinds = {m.type for m in o.modifiers}
        thin, mirrored = 'SOLIDIFY' in kinds, 'MIRROR' in kinds
        solid = [e for e in bm.edges if not e.is_manifold and not e.is_boundary and e.link_faces]
        edge = [e for e in bm.edges if e.is_boundary]
        if solid: notes.append(must(f'{len(solid)} edges shared by more than two faces', 'delete the inner face or the fin'))
        loose = sum(1 for v in bm.verts if not v.link_faces) + sum(1 for e in bm.edges if not e.link_faces)
        if loose: notes.append(should(f'{loose} loose points or edges with no face', 'delete loose'))
        if whole:
            if after[0] if after else edge: notes.append(must(f'{after[0] if after else len(edge)} open edges in a thing that is meant to be closed', 'Fill the holes, or leave it out of closed= if it is open on purpose'))
        elif edge and not thin and not mirrored: notes.append(note(f'{len(edge)} open edges: fine for a card, a sleeve or a plane, a hole in anything solid', 'Fill it if the thing is meant to be closed; check(objects, closed=True) then holds it to that'))
        elif after and after[0] and (mirrored or 'BOOLEAN' in kinds):
            join = 'Turn on clipping and merge, and put the middle points on the mirror plane'
            if after[2]: notes.append(must(f'{after[2]} open edges are left on the mirror plane after the modifiers: the mirror halves do not meet', join))
            elif after[3]: notes.append(should(f'{after[3]} open edges are left close to the mirror plane after the modifiers: the mirror halves do not meet, or this is an opening down the middle', join + ', unless it is meant to be open there'))
            elif 'BOOLEAN' in kinds and (not edge or mirrored and sum(_unmet(o, bm)) == len(edge)): notes.append(must(f'{after[0]} open edges are left after the modifiers: a cut did not go through', 'Close the cutter, let it reach past the surface, and turn its faces outward'))
            else: notes.append(note(f'{after[0]} open edges are left after the modifiers, none where the mirror halves meet: fine for clothes and other things open on purpose, a hole in anything solid', 'Fill it if the thing is meant to be closed'))
        if after and after[1] and not solid: notes.append(must(f'{after[1]} edges are shared by more than two faces after the modifiers', 'a boolean or mirror overlapped itself'))
        bow = sum(1 for v in bm.verts if not v.is_manifold and v.link_faces and all(e.is_manifold or e.is_boundary for e in v.link_edges) and not any(e.is_boundary for e in v.link_edges))
        if bow: notes.append(should(f'{bow} points where two surfaces touch at a single point', 'split them apart or join them with faces, slicers and booleans fail there'))
        order = [m.type for m in o.modifiers]
        def before(a, b): return a in order and b in order and order.index(a) < order.index(b)
        if before('BEVEL', 'BOOLEAN'): notes.append(should('Bevel comes before Boolean: the cut edge stays razor sharp', 'Order: mirror, solidify, boolean, bevel, subdivision, deformers'))
        if before('SUBSURF', 'MIRROR'): notes.append(should('Subdivision comes before Mirror: a crease shows down the middle', 'Put Mirror first'))
        if before('SUBSURF', 'BOOLEAN'): notes.append(should('Subdivision comes before Boolean: the cut is made in the dense mesh and comes out ragged and slow'))
        if before('WEIGHTED_NORMAL', 'BEVEL'): notes.append(should('Weighted Normal comes before Bevel', 'it must come last to keep the big faces flat'))
        merge, cards, apart = merge_map(bm, size * 1e-5); doubles = len(merge)
        parts = face_islands(bm)
        stray = [p for p in parts if len(p) <= 2 and not all(f in cards for f in p)]
        if len(parts) > 1 and stray: notes.append(should(f'{len(stray)} stray pieces of one or two faces, separate from the rest', 'delete them, or they render as specks and break booleans' + (' (unless they are cards: leaves, grass, strips of hair)' if len(stray) >= 12 else '')))
        flat = [f for f in bm.faces if f.calc_area() < (size * 1e-6) ** 2]
        if flat: notes.append(should(f'{len(flat)} faces with no area', 'dissolve degenerate'))
        flipped = [e for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous]
        if flipped: notes.append(must(f'{len(flipped)} edges between faces that point opposite ways', 'recalculate normals'))
        elif bm.faces and not edge and not solid and bm.calc_volume(signed=True) < 0:
            if _room(o): notes.append(note('every face points inward: right for a room seen from inside, and the camera or other things are inside it', 'Recalculate normals outside if it is seen from outside too'))
            else: notes.append(must('every face points inward, the mesh is inside out', 'recalculate normals outside'))
        if cards: notes.append(note(f'{len(cards)} faces lie on another face that points the other way: two-sided cards (leaves, hair, cloth for an engine that draws one side of a face)', 'Their points are meant to lie on each other: merging by distance would remove one side'))
        if doubles: notes.append(should(f'{doubles} points on top of each other', 'merge by distance' + (' (the two-sided cards are not counted)' if cards else '')))
        if apart: notes.append(note(f'{apart} points lie on each other where separate parts touch', 'leave them apart. Merging them would join the parts along an edge that three faces share; join parts on purpose with a boolean union instead'))
        if doubles and not flipped:                         # faces that share no edge cannot disagree across one: a wall turned inside out hides until the points are merged
            bm.verts.index_update(); mb = bm.copy(); mb.verts.ensure_lookup_table()
            bmesh.ops.weld_verts(mb, targetmap={mb.verts[a.index]: mb.verts[b.index] for a, b in merge.items()}); mb.normal_update()
            hidden = sum(1 for e in mb.edges if len(e.link_faces) == 2 and not e.is_contiguous); mb.free()
            if hidden: notes.append(must(f'once those points are merged, {hidden} edges lie between faces that point opposite ways', 'merge by distance, then recalculate normals'))
        s = o.matrix_world.to_scale()
        if min(s) < 0:                                      # 5.0.0 and 5.0.1 leave the faces reversed when the scale is applied; 5.1.0 and later turn them back (measured)
            if bpy.app.version < (5, 1): notes.append(must('negative scale: the object is a mirror image of its mesh. It renders right, but applying the scale on this Blender (5.0) turns every face inside out', 'Apply the scale, then recalculate the normals'))
            else: notes.append(should('negative scale: the object is a mirror image of its mesh. It renders right, but Blender 5.0 turns every face inside out when the scale is applied there', 'Apply the scale here'))
        elif max(s) / max(1e-9, min(s)) > 1.01 and kinds & {'BEVEL', 'SOLIDIFY', 'SUBSURF'}:
            notes.append(should('stretched scale under a bevel or solidify', 'apply the scale or the edges come out uneven'))
        elif max(abs(x - 1) for x in s) > 0.01 and o.data.users == 1:
            notes.append(should(f'scale is {s.x:.3g}, {s.y:.3g}, {s.z:.3g} and not applied', 'apply it before modifiers, unwrapping, rigging or export'))
        sharp = sum(1 for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(60))
        if sharp and not kinds & {'BEVEL', 'SUBSURF'} and len(bm.faces) < 200:
            notes.append(should(f'{sharp} razor-sharp edges and no bevel: nothing will catch the light'))
        smeared = sum(1 for e in bm.edges if e.smooth and len(e.link_faces) == 2 and all(f.smooth for f in e.link_faces) and e.calc_face_angle(0) > math.radians(60))
        if smeared and not kinds & {'BEVEL', 'SUBSURF', 'WEIGHTED_NORMAL'}: notes.append(should(f'smooth shading runs across {smeared} hard edges: dark smears on the flat faces', 'Shade smooth by angle (build.smooth_by_angle) or bevel'))
        if not o.data.polygons or not any(p.use_smooth for p in o.data.polygons):
            if len(bm.faces) > 60: notes.append(should('flat shaded: facets will show', 'Shade smooth by angle'))
        if kinds & BENDS:                                   # what is harmless on a rigid flat part pinches on one that bends
            ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
            if ngons: notes.append(should(f'{ngons} n-gons (faces with more than four sides) under subdivision or a rig: they pinch and shade badly', 'Cut them into quads'))
            stars = sum(1 for v in bm.verts if len(v.link_edges) >= 6 and _curved(v))
            if stars: notes.append(should(f'{stars} points where six or more edges meet at one point on a curved surface: they pinch', 'Move them to a flat place or reroute the loops'))
            tri = sum(1 for f in bm.faces if len(f.verts) == 3)
            if tri > 0.25 * len(bm.faces) and len(bm.faces) > 12 and not stars: notes.append(note(f'{tri} triangles of {len(bm.faces)} faces under subdivision or a rig: quads bend and subdivide more evenly'))
        c = _centre(o)
        if size > 0 and (c - o.matrix_world.translation).length > 3 * size:
            notes.append(should(f'origin is {(c - o.matrix_world.translation).length:.2f} m from the mesh: it turns and scales about the wrong point', 'Set the origin to the geometry or the base'))
        lo, hi = expect_size or (0.0005, 2000)
        if not lo <= size <= hi: notes.append(should(f'largest side is {size:.4g} metres, expected {lo:g} to {hi:g}', 'one unit is one metre, check the scale'))
        if not o.material_slots or not any(m.material for m in o.material_slots): notes.append(note('no material'))
        bm.free()
        rows.append((o.name, tris, notes))
    by = {r[0]: r for r in rows}
    for i, (a, pa, da, na) in enumerate(where):             # a copy left exactly on its original: the same points in the same places
        for b, pb, db, nb in where[i + 1:]:
            if na == nb and da > 0 and len(pa) == len(pb) and all((x - y).length < 1e-4 * da for x, y in zip(pa, pb)):
                for x, y in ((a, b), (b, a)):
                    if x.name in by: by[x.name][2].append(should(f'in exactly the same place as {y.name}: a duplicate left behind, it flickers and doubles the shadows'))
    for name, _, notes in rows: finding.about(notes, name, 'mesh_check.check')
    if json: finding.write(json, rows)
    if not quiet:
        for name, tris, notes in rows:
            if notes: print(f'  {name} ({tris:,} triangles)'); finding.show(notes)
        clean = sum(1 for r in rows if not r[2])
        print(f'{clean} of {len(rows)} meshes are clean. {len(objects)} objects, {total:,} triangles' + (f', over the {budget:,} budget' if over_budget(total, budget) else ''))
    return rows, total


def _unmet(o, bm):
    """(on, near): open edges that run along a mirror plane of o with their face on the far side of them, where a mirror leaves its seam when
    the halves do not join. on: within 0.5 % of the mesh's size of the plane; near: within 3 %. The hem of a sleeve crosses the plane, and the
    rim of a narrow strip has its face between itself and the plane, so neither is counted."""
    on = near = 0; open_ = [e for e in bm.edges if e.is_boundary]
    for m in o.modifiers:
        if m.type != 'MIRROR' or not open_: continue
        T = m.mirror_object.matrix_world.inverted() @ o.matrix_world if m.mirror_object else Matrix()
        P = {v: T @ v.co for v in bm.verts}; size = max(max(p[i] for p in P.values()) - min(p[i] for p in P.values()) for i in range(3)) or 1
        for axis in (i for i in range(3) if m.use_axis[i]):
            for e in open_:
                a, b = P[e.verts[0]], P[e.verts[1]]; far = max(abs(a[axis]), abs(b[axis])); f = e.link_faces[0]
                if far > .03 * size or abs(a[axis] - b[axis]) > .5 * (a - b).length: continue
                if abs(sum(P[v][axis] for v in f.verts)) / len(f.verts) <= abs(a[axis] + b[axis]) / 2: continue
                if far <= .005 * size: on += 1
                else: near += 1
    return on, near


def _room(o):
    """True when the camera, or another whole mesh, is inside the bounds of o: a chair that stands on its floor counts, a copy of o does not."""
    C = [o.matrix_world @ Vector(c) for c in o.bound_box]; lo, hi = [min(c[i] for c in C) for i in range(3)], [max(c[i] for c in C) for i in range(3)]
    slack = 1e-3 * max(o.dimensions)
    def inside(p): return all(lo[i] - slack <= p[i] <= hi[i] + slack for i in range(3))
    sc = bpy.context.scene
    if sc.camera and inside(sc.camera.matrix_world.translation): return True
    return any(x is not o and x.type == 'MESH' and not x.hide_render and max(x.dimensions) < .9 * max(o.dimensions) and all(inside(x.matrix_world @ Vector(c)) for c in x.bound_box) for x in sc.objects)


def over_budget(triangles, budget): return triangles >= budget


def contact(objects=None, quiet=False, slack=0.01):
    """Parts that touch nothing. Each object must touch or overlap another, or be the lowest thing in the set (it stands on the ground).
    slack: the gap still counted as touching, as a share of the smaller object's size. Returns one line per floating object."""
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and not o.hide_render and len(o.data.polygons)]
    if len(objects) < 2: return []
    dg = bpy.context.evaluated_depsgraph_get(); T = []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); M = o.matrix_world
        V = [M @ v.co for v in me.vertices]; me.calc_loop_triangles()
        T.append((o, V, BVHTree.FromPolygons(V, [tuple(t.vertices) for t in me.loop_triangles]), min(v.z for v in V), max(o.dimensions)))
        ev.to_mesh_clear()
    floor = min(t[3] for t in T); out = []
    for o, V, tree, low, size in T:
        if low - floor <= slack * size: continue             # it stands on the ground
        best, name = 1e18, None
        for p, W, other, _, osize in T:
            if p is o: continue
            if tree.overlap(other): best, name = 0, p.name; break
            step = max(1, len(V) // 400)
            d = min((other.find_nearest(v)[3] or 1e18) for v in V[::step])
            if d < best: best, name = d, p.name
            if best <= slack * min(size, osize): break
        if best > slack * size: out.append(should(f'{o.name} floats: the nearest thing ({name}) is {best:.3f} m away', 'Things rest on, press into or hang from something', object=o.name, check='mesh_check.contact'))
    if not quiet: finding.show(out, '  ') if out else print('every part touches something')
    return out


def printable(obj, wall=0.0012, overhang=45, quiet=False):
    """What a slicer will refuse or print badly, for one object with its modifiers applied in thought. wall: thinnest wall in metres
    (0.0012 is safe for filament at a 0.4 mm nozzle, 0.0005 for resin). overhang: degrees from vertical that print without support (45 is
    the usual limit). Returns notes."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = obj.matrix_world
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(M); bm.normal_update(); notes = []
    hole = sum(1 for e in bm.edges if not e.is_manifold)
    if hole: notes.append(must(f'{hole} edges are open or shared by more than two faces: a print needs one closed skin', 'Fill the holes; fuse separate parts with a union'))
    parts = _islands(bm)
    if len(parts) > 1: notes.append(should(f'{len(parts)} separate shells: overlapping shells confuse slicers', 'Join them with a boolean union'))
    if not hole:
        if bm.calc_volume(signed=True) < 0: notes.append(must('the mesh is inside out', 'recalculate normals outside'))
        tree = BVHTree.FromBMesh(bm); thin = 0; faces = list(bm.faces)[:: max(1, len(bm.faces) // 3000)]
        for f in faces:                                     # from each face straight inward to the opposite wall
            hit = tree.ray_cast(f.calc_center_median() - f.normal * 1e-6, -f.normal)
            if hit[0] is not None and hit[3] < wall * 0.98: thin += 1
        if thin: notes.append(must(f'{thin} of {len(faces)} sampled faces sit on a wall thinner than {wall * 1000:g} mm', 'thicken it, it will not print or will snap'))
    low = min(v.co.z for v in bm.verts) if bm.verts else 0; limit = -math.cos(math.radians(90 - overhang)); area = sum(f.calc_area() for f in bm.faces) or 1
    hang = sum(f.calc_area() for f in bm.faces if f.normal.z < limit and f.calc_center_median().z > low + 1e-4 * max(obj.dimensions))
    if hang / area > 0.02: notes.append(should(f'{hang / area:.0%} of the surface overhangs by more than {overhang} degrees: it needs supports', 'Turn the model, split it at a flat base, or chamfer the undersides'))
    size = max(obj.dimensions)
    if size > 0.5: notes.append(note(f'largest side is {size:.3g} m: most printers take 0.2 to 0.3 m', 'Check that the export unit is millimetres'))
    bm.free(); ev.to_mesh_clear(); finding.about(notes, obj.name, 'mesh_check.printable')
    if not quiet: finding.show(notes, '  ') if notes else print(f'{obj.name}: ready to print')
    return notes


def _centre(o):
    c = Vector()
    for p in o.bound_box: c += o.matrix_world @ Vector(p)
    return c / 8


def merge_map(bm, dist):
    """({point: the point it would merge into}, the set of card faces, points left apart) for a merge by distance that does no harm.

    Two faces on the same places that point opposite ways are a card made to be seen from both sides where only one side of a face
    is drawn; welding their points removes one of the two, so their points are left out. Two faces on the same places that point
    the same way are plain duplicates and are merged. Which side an edge is wound decides this; nothing is ray-cast, so an open
    sheet, a curtain or a roof of one layer is never taken for a fault.

    Separate parts that touch (a rafter on a roof, a sill in a wall) have points on each other too. Welding those joins the parts
    along an edge that three or more faces share, which bevels, booleans and slicers cannot work with, so they are left apart and
    counted."""
    tm = bmesh.ops.find_doubles(bm, verts=bm.verts, dist=dist)['targetmap']
    if not tm: return {}, set(), 0
    at = lambda v: tm.get(v, v); by = {}
    for f in bm.faces:
        if any(v in tm for v in f.verts) or any(v in tm.values() for v in f.verts): by.setdefault(frozenset(at(v) for v in f.verts), []).append(f)
    cards = set()
    for key, fs in by.items():
        if len(fs) > 1 and len(key) == len(fs[0].verts):
            for f in fs:
                if any(f.normal.dot(g.normal) < 0 for g in fs if g is not f): cards.add(f)
    keep = {v for f in cards for v in f.verts}
    merge = {a: b for a, b in tm.items() if a not in keep and b not in keep}; apart = 0
    for _ in range(4):                                      # leave apart whatever would make an edge of three faces; taking those out can only take welds away
        if not merge: break
        bm.verts.index_update(); cb = bm.copy(); cb.verts.ensure_lookup_table(); tag = cb.verts.layers.int.new('was'); cb.verts.ensure_lookup_table()
        for v in cb.verts: v[tag] = v.index
        was = {frozenset(v.index for v in e.verts) for e in bm.edges if len(e.link_faces) > 2}
        bmesh.ops.weld_verts(cb, targetmap={cb.verts[a.index]: cb.verts[b.index] for a, b in merge.items()})
        bad = {v[tag] for e in cb.edges if len(e.link_faces) > 2 and frozenset(v[tag] for v in e.verts) not in was for v in e.verts}; cb.free()
        drop = [a for a, b in merge.items() if b.index in bad]
        if not drop: break
        apart += len(drop)
        for a in drop: del merge[a]
    return merge, cards, apart


def face_islands(bm):
    """The connected pieces, each as a list of faces."""
    left, out = set(bm.faces), []
    while left:
        stack, part = [left.pop()], []
        while stack:
            f = stack.pop(); part.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in left: left.discard(g); stack.append(g)
        out.append(part)
    return out


def _islands(bm):
    """Face counts of the connected pieces."""
    left, out = set(bm.faces), []
    while left:
        stack, n = [left.pop()], 0
        while stack:
            f = stack.pop(); n += 1
            for e in f.edges:
                for g in e.link_faces:
                    if g in left: left.discard(g); stack.append(g)
        out.append(n)
    return out


def _curved(v, degrees=12):
    n = [f.normal for f in v.link_faces if f.normal.length > 0]
    return any(a.angle(b) > math.radians(degrees) for i, a in enumerate(n) for b in n[i + 1:])


if __name__ == '__main__':
    finding.command(check, contact)
