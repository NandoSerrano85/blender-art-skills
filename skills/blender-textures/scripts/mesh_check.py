"""Find the modelling faults that make renders look wrong or break later stages. Run on a file, or call check() inside Blender.

    blender -b scene.blend -P mesh_check.py            (or)            import mesh_check; mesh_check.check()

    rows, triangles = mesh_check.check(objs, expect_size=(.02, 3))     # rows: [(object name, triangles, [notes])]
    mesh_check.contact(objs)                                           # parts that touch nothing: they float
    mesh_check.layers([body, trousers, shirt])                         # cloth or skin that pokes through a layer over it, innermost first
    mesh_check.printable(obj)                                          # holes, thin walls and overhangs, before 3D printing
    mesh_check.self_hits(obj)                                          # where the skin passes through itself, doubled faces, shells facing inward
    mesh_check.hero(parts)                                             # a hero asset: built of parts, each with its own material, quads, a budget
    mesh_check.retopology(obj, rig)                                      # after retopology: all quads, where the poles sit, hard corners, open middle

Every note names a fault and its cure, and says how bad it is: must fix, should fix or a note (finding.py). As a command it ends with exit
code 1 while a must fix stands, and  -- --json out.json  writes the list to a file. What each one looks like in a render, and why it matters, is in references/pitfalls.md.
"""
import contextlib, math, os, re, sys
import bpy, bmesh
from mathutils import geometry
if bpy.app.version < (5, 0): raise RuntimeError(f'mesh_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from types import SimpleNamespace

BENDS = {'SUBSURF', 'MULTIRES', 'ARMATURE'}          # under these, topology decides how the surface behaves


def check(objects=None, budget=None, quiet=False, expect_size=None, json=None, closed=None, hero=None, hidden=False):
    """budget: triangles the objects may cost in an engine, modifiers and instances included; over it is a must fix that names what costs most (without
    it only an absurd count, over 2,000,000, is reported). expect_size=(smallest, largest) in metres: the range the largest side of each object should fall in, for example (.02, 3) for
    things on a table and in a room. Without it only absurd sizes are reported. json: a path to write the findings to, with the stamp (finding.py).
    closed: True, or a list of objects: these are meant to be solid, so any open edge left in them is a must fix. Without it a hole is only a
    note, because the mesh does not say whether it is a broken box or a sleeve. As a command:  -- --closed
    hero: True, or the list of objects that make up a hero asset: they are then also held to hero(). Left alone it is every object that says so
    itself (obj['hero'], which uv_bake.bake_hero_asset writes), each asset by itself; False leaves it out. Its findings come as a row of their own, "hero asset".
    hidden: True looks at objects that are switched off in renders too."""
    if closed is None: closed = __name__ == '__main__' and finding.asked('--closed')
    asked = [o for o in (objects or bpy.context.scene.objects) if hidden or not o.hide_render]
    objects = [o for o in asked if o.type == 'MESH']
    dg = bpy.context.evaluated_depsgraph_get()
    rows, total, seen, where = [], 0, {}, []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        tris = len(me.loop_triangles); total += tris
        after = None
        whole = closed is True or bool(closed) and o in closed
        if o.modifiers and o.data.name not in seen and (whole or tris < 400_000):      # what the modifiers leave behind: a mirror with a gap, a failed cut
            fb = bmesh.new(); fb.from_mesh(me); after = _left(o, fb)
        ev.to_mesh_clear()
        M = o.matrix_world; step = max(1, len(o.data.vertices) // 24)
        where.append((o, [M @ o.data.vertices[k].co for k in range(0, len(o.data.vertices), step)], max(o.dimensions), len(o.data.vertices)))
        if o.data.name in seen: continue
        seen[o.data.name] = 1
        bm = bmesh.new(); bm.from_mesh(o.data); wide = _span(bm)
        turned = {f: p.loop_start for f, p in zip(bm.faces, o.data.polygons)} if o.data.has_custom_normals else {}
        shell = bm.faces.layers.int.get('ink_shell')         # an outline that toon.ink_mesh put in the mesh is a copy turned inside out on purpose: the skin is judged without it
        if shell: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[shell]], context='FACES')
        bm.normal_update()
        notes = []
        size = max(o.dimensions) or 1
        kinds = {m.type for m in o.modifiers}
        thin, mirrored = 'SOLIDIFY' in kinds, 'MIRROR' in kinds
        whole_skin = _closed_up(bm, wide * 1e-5); merge, cards, apart = whole_skin.merge, whole_skin.cards, whole_skin.apart; doubles = len(merge); seams = _seams(o.data, bm, merge, whole_skin.twins, turned) if doubles else 0
        pulled = None
        if doubles and after: pulled = _pulled(o, whole_skin, after); dg = bpy.context.evaluated_depsgraph_get()
        if pulled and pulled.now: after = pulled.now        # what would be left with the seams merged: only that is a hole
        edge = whole_skin.edge                              # a hole is what is still open once the seams are closed
        solid = [e for e in bm.edges if not e.is_manifold and not e.is_boundary and e.link_faces]
        if solid: notes.append(must(f'{len(solid)} edges shared by more than two faces', 'delete the inner face or the fin'))
        loose = sum(1 for v in bm.verts if not v.link_faces) + sum(1 for e in bm.edges if not e.link_faces)
        if loose: notes.append(should(f'{loose} loose points or edges with no face', 'delete loose'))
        if whole:
            if (gaps := max(after.open, after.on) if after else len(edge)): notes.append(must(f'{gaps} open edges in a thing that is meant to be closed', 'Fill the holes, or leave it out of closed= if it is open on purpose'))
        elif edge and not thin and not mirrored:
            if (bare := sum(1 for e in edge if e.link_faces[0] not in whole_skin.there)): notes.append(note(f'{bare} open edges: fine for a card, a sleeve or a plane, a hole in anything solid', 'Fill it if the thing is meant to be closed; check(objects, closed=True) then holds it to that'))
        elif after and (after.open or after.on or after.near) and (mirrored or 'BOOLEAN' in kinds):
            join = 'Turn on clipping and merge, and put the middle points on the mirror plane'
            if after.on: notes.append(must(f'{after.on} open edges are left on the mirror plane after the modifiers: the mirror halves do not meet', join))
            elif after.near: notes.append(should(f'{after.near} open edges are left close to the mirror plane after the modifiers: the mirror halves do not meet, or this is an opening down the middle', join + ', unless it is meant to be open there'))
            elif 'BOOLEAN' in kinds and (not edge or mirrored and sum(_unmet(o, whole_skin.skin, edge)) == len(edge)): notes.append(must(f'{after.open} open edges are left after the modifiers: a cut did not go through', 'Close the cutter, let it reach past the surface, and turn its faces outward'))
            else: notes.append(note(f'{after.open} open edges are left after the modifiers, none where the mirror halves meet: fine for clothes and other things open on purpose, a hole in anything solid', 'Fill it if the thing is meant to be closed'))
        if pulled:
            what = 'texture seams' if seams else 'doubled points'
            if pulled.edges: notes.append((must if whole else should)(f'{pulled.edges} open edges: the modifiers pull the {what} apart', PULLED))
            elif pulled.pieces: notes.append(should(f'the modifiers pull the {what} apart: {pulled.pieces[0]} pieces, where the merged mesh has {pulled.pieces[1]}', PULLED))
            elif pulled.render: notes.append(should(f'in renders the modifiers pull the {what} apart', PULLED))
            if pulled.uncut: notes.append(must(f'the boolean fails at the {what}: ' + ('nothing is left of the object' if not tris else 'nothing is cut'), PULLED))
        if not tris and len(o.data.polygons) and 'BOOLEAN' in kinds and not (pulled and pulled.uncut): notes.append(must('nothing is left of it after the boolean', 'The cutter swallows it, or its faces point inward: move it or turn them outward'))
        if after and after.three and not solid: notes.append(must(f'{after.three} edges are shared by more than two faces after the modifiers', 'a boolean or mirror overlapped itself'))
        bow = sum(1 for v in bm.verts if not v.is_manifold and v.link_faces and all(e.is_manifold or e.is_boundary for e in v.link_edges) and not any(e.is_boundary for e in v.link_edges))
        if bow: notes.append(should(f'{bow} points where two surfaces touch at a single point', 'split them apart or join them with faces, slicers and booleans fail there'))
        order = [m.type for m in o.modifiers]
        def before(a, b): return a in order and b in order and order.index(a) < order.index(b)
        if before('BEVEL', 'BOOLEAN'): notes.append(should('Bevel comes before Boolean: the cut edge stays razor sharp', 'Order: mirror, solidify, boolean, bevel, subdivision, deformers'))
        if before('SUBSURF', 'MIRROR'): notes.append(should('Subdivision comes before Mirror: a crease shows down the middle', 'Put Mirror first'))
        if before('SUBSURF', 'BOOLEAN'): notes.append(should('Subdivision comes before Boolean: the cut is made in the dense mesh and comes out ragged and slow'))
        if before('WEIGHTED_NORMAL', 'BEVEL'): notes.append(should('Weighted Normal comes before Bevel', 'it must come last to keep the big faces flat'))
        parts = whole_skin.pieces(); stray = [p for p in parts if len(p) <= 2]
        if stray and (len(parts) > 1 or whole_skin.there): notes.append(should(f'{len(stray)} stray pieces of one or two faces, separate from the rest', 'delete them, or they render as specks and break booleans' + (' (unless they are cards: leaves, grass, strips of hair)' if len(stray) >= 12 else '')))
        flat = [f for f in bm.faces if f.calc_area() < (wide * 1e-6) ** 2]
        if flat: notes.append(should(f'{len(flat)} faces with no area', 'dissolve degenerate'))
        flipped = [e for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous]
        if flipped: notes.append(must(f'{len(flipped)} edges between faces that point opposite ways', 'recalculate normals'))
        opposed = sum(1 for e in whole_skin.skin.edges if len(e.link_faces) == 2 and not e.is_contiguous) if doubles and not flipped else 0      # faces that share no edge cannot disagree across one: a wall turned inside out hides until the points are merged
        if bm.faces and not flipped and not opposed and not edge and not solid and whole_skin.skin.calc_volume(signed=True) < 0:
            inward = sum(1 for part in parts if sum(l[0].vert.co.dot(l[1].vert.co.cross(l[2].vert.co)) for f in part for l in _fan(f)) < 0)
            if inward < len(parts): notes.append(must(f'{inward} of {len(parts)} pieces face inward, among them the largest', 'recalculate normals outside, piece by piece'))
            elif _room(o): notes.append(note('every face points inward: right for a room seen from inside, and the camera or other things are inside it', 'Recalculate normals outside if it is seen from outside too'))
            else: notes.append(must('every face points inward, the mesh is inside out', 'recalculate normals outside'))
        if cards: notes.append(note(f'{len(cards)} faces lie on another face that points the other way: two-sided cards (leaves, hair, cloth for an engine that draws one side of a face)', 'Their points are meant to lie on each other: merging by distance would remove one side'))
        if seams:
            text = f'{seams} points are split where a texture seam or a hard edge runs, as glTF and every engine store them: no damage'
            if pulled and pulled.bevel: notes.append(should(text + ' in itself, but the bevel passes over those edges', 'Merge by distance first (intake.clean does); the texture stays where it is'))
            else: notes.append(note(text + (', but the modifiers were not tried on it: too many faces' if o.modifiers and not after else ''), 'Merge by distance before modelling on it (intake.clean does); the texture stays where it is'))
        ends = {v for pair in merge.items() for v in pair}
        if whole_skin.twins: notes.append(should(f'{whole_skin.double} faces lie on another face that points the same way: the two flicker', 'Merge by distance: it keeps one of each pair (intake.clean does)' if all(v in ends for t in whole_skin.twins for f in t for v in f.verts) else 'Delete one of each pair by hand: they touch a card or another part, and a merge leaves those points alone'))
        if doubles - seams: notes.append(should(f'{doubles - seams} points on top of each other', 'merge by distance' + (' (the two-sided cards are not counted)' if cards else '')))
        if apart: notes.append(note(f'{apart} points lie on each other where separate parts touch', 'leave them apart. Merging them would join the parts along an edge that three faces share; join parts on purpose with a boolean union instead'))
        if opposed: notes.append(must(f'once those points are merged, {opposed} edges lie between faces that point opposite ways', 'merge by distance, then recalculate normals'))
        s = o.matrix_world.to_scale()
        if min(s) < 0:                                      # 5.0.0 and 5.0.1 leave the faces reversed when the scale is applied; 5.1.0 and later turn them back (measured)
            if bpy.app.version < (5, 1): notes.append(must('negative scale: the object is a mirror image of its mesh. It renders right, but applying the scale on this Blender (5.0) turns every face inside out', 'Apply the scale, then recalculate the normals'))
            else: notes.append(should('negative scale: the object is a mirror image of its mesh. It renders right, but Blender 5.0 turns every face inside out when the scale is applied there', 'Apply the scale here'))
        elif max(s) / max(1e-9, min(s)) > 1.01 and kinds & {'BEVEL', 'SOLIDIFY', 'SUBSURF'}:
            notes.append(should('stretched scale under a bevel or solidify', 'apply the scale or the edges come out uneven'))
        elif max(abs(x - 1) for x in s) > 0.01 and o.data.users == 1:
            notes.append(should(f'scale is {s.x:.3g}, {s.y:.3g}, {s.z:.3g} and not applied', 'apply it before modifiers, unwrapping, rigging or export'))
        shot = _shot(o)
        if shot: notes.append(must(f'the thickness modifier throws {shot[0]} points up to {shot[1]:.0f} times its thickness away: a spike', 'Turn off Even Thickness on it (use_even_offset), or smooth the fold where the skin turns back on itself'))
        sharp = sum(1 for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(60))
        if sharp and not kinds & {'BEVEL', 'SUBSURF'} and len(bm.faces) < 200 and not o.get('lowpoly'):   # a low-poly thing is faceted on purpose
            notes.append(should(f'{sharp} razor-sharp edges and no bevel: nothing will catch the light'))
        baked = bool(o.data.materials) and all(m and 'source' in m for m in o.data.materials)      # uv_bake.bake_hero_asset: the normal map was baked against this very shading and takes the smears out
        smeared = 0 if baked else sum(1 for e in bm.edges if e.smooth and len(e.link_faces) == 2 and all(f.smooth for f in e.link_faces) and e.calc_face_angle(0) > math.radians(60))
        if smeared and not kinds & {'BEVEL', 'SUBSURF', 'WEIGHTED_NORMAL'}: notes.append(should(f'smooth shading runs across {smeared} hard edges: dark smears on the flat faces', 'Shade smooth by angle (build.smooth_by_angle) or bevel'))
        if not o.data.polygons or not any(p.use_smooth for p in o.data.polygons):
            if len(bm.faces) > 60 and not o.get('lowpoly'): notes.append(should('flat shaded: facets will show', 'Shade smooth by angle'))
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
        whole_skin.free(); bm.free()
        rows.append((o.name, tris, notes))
    by = {r[0]: r for r in rows}
    for i, (a, pa, da, na) in enumerate(where):             # a copy left exactly on its original: the same points in the same places
        for b, pb, db, nb in where[i + 1:]:
            if na == nb and da > 0 and len(pa) == len(pb) and all((x - y).length < 1e-4 * da for x, y in zip(pa, pb)):
                for x, y in ((a, b), (b, a)):
                    if x.name in by: by[x.name][2].append(should(f'in exactly the same place as {y.name}: a duplicate left behind, it flickers and doubles the shadows'))
    limit = 2_000_000 if budget is None else budget
    if budget is not None:                                    # counted as an engine gets them: the render's modifiers, instances, curves as meshes
        cost = triangles(asked, hidden); total = sum(n for _, n, _ in cost)
    if over_budget(total, limit):
        worst = sorted(cost if budget is not None else [(r[0], r[1], {}) for r in rows], key=lambda c: -c[1])[:3]
        named = ', '.join(f'{name} {n:,} ({n / total:.0%}' + ('' if len(parts) < 2 else ', of it ' + ', '.join(f'{p} {k:,}' for p, k in sorted(parts.items(), key=lambda x: -x[1])[:3])) + ')' for name, n, parts in worst)
        rows.append(('budget', 0, [(should if budget is None else must)(f'{total:,} triangles, over the budget of {limit:,}. The most: {named}', 'Take fewer sides, loops or levels there, or leave out what the picture does not need')]))
    for name, _, notes in rows: finding.about(notes, name, 'mesh_check.check')
    marked = {} if hero is False else finding.heroes(objects) if hero is None else {'': list(objects) if hero is True else [o for o in hero if o.type == 'MESH']}
    assets = [(f'hero asset {name}'.strip() if len(marked) > 1 else 'hero asset', 0, _as_hero(parts, quiet=True)['notes']) for name, parts in marked.items() if parts]; rows += assets
    if json: finding.write(json, rows)
    if not quiet:
        for name, tris, notes in rows:
            if notes: print(f'  {name}' + (f' ({tris:,} triangles)' if tris else '')); finding.show(notes)
        own = [r for r in rows[:len(rows) - len(assets)] if r[0] != 'budget' or r[1]]; clean = sum(1 for r in own if not r[2])
        print(f'{clean} of {len(own)} meshes are clean. {len(objects)} objects, {total:,} triangles' + (f', over the {limit:,} budget' if over_budget(total, limit) else ''))
    return rows, total


PULLED = 'Merge by distance before the modifiers (intake.clean does, or a Weld modifier first in the stack): the texture stays where it is'
ALIKE = ('MASK',)      # works by the weights of the points, which a merge changes: left out of the comparison


def _run(o, me, render=False, skip=()):
    """What the modifiers of o make of the mesh me, as a bmesh. It runs in a scene of its own that is taken away again, so the scene at hand stays as it is.
    render: as they are set for renders, a subdivision at one level at most (enough to see where it tears)."""
    sc = bpy.data.scenes.new('.mesh_check'); t = o.copy(); bm = bmesh.new()
    try:
        t.data = me; sc.frame_current = bpy.context.scene.frame_current; sc.collection.objects.link(t)
        for m in t.modifiers:
            if render: m.show_viewport = m.show_render
            if render and hasattr(m, 'render_levels'): m.levels = min(m.render_levels, 1)
            if m.type in skip: m.show_viewport = False
        layer = sc.view_layers[0]; layer.update(); ev = t.evaluated_get(layer.depsgraph); bm.from_mesh(ev.to_mesh()); ev.to_mesh_clear()
    finally: bpy.data.objects.remove(t); bpy.data.scenes.remove(sc)
    return bm


def _left(o, bm):
    """What the modifiers of o left behind in bm, which is freed: open: open edges with the seams closed; three: edges of three faces; on, near: what a mirror leaves
    open, on its plane also where the halves lie on each other and were not merged; pieces, faces. An outline from toon.ink_mesh is not counted."""
    shell = bm.faces.layers.int.get('ink_shell')
    if shell: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[shell]], context='FACES')
    left = _closed_up(bm, _span(bm) * 1e-5)
    out = SimpleNamespace(open=len(left.edge), three=sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary and e.link_faces), on=_unmet(o, bm)[0], near=_unmet(o, left.skin, left.edge)[1], pieces=len(left.pieces()), faces=len(bm.faces))
    left.free(); bm.free(); return out


def _pulled(o, skin, after):
    """What the modifiers of o do to its split points, measured: they run on the mesh as it is and on the same mesh with those points merged, and what differs is the
    seams' doing. skin: its _closed_up(); after: _left() of the mesh as it is. None if nothing differs, else edges: open edges too
    many; pieces: (now, merged); render: it happens in renders only; bevel: it passes over the seams; uncut: a boolean fails at them; now: _left() of the merged mesh."""
    kinds = {m.type for m in o.modifiers if m.show_viewport}; out = SimpleNamespace(edges=0, pieces=None, render=False, bevel=False, uncut=False, now=None)
    both = {m.type for m in o.modifiers if m.show_render and not (m.show_viewport and getattr(m, 'levels', 1))}
    if not both and not after.open and not after.on and after.pieces <= len(skin.pieces()) and not kinds & {'BEVEL', 'BOOLEAN'}: return None
    whole, plain = o.data.copy(), o.data.copy()
    try:
        for me, bm in ((whole, skin.skin), (plain, skin.bm)): bm.to_mesh(me)
        def run(me, *a, **k): return _left(o, _run(o, me, *a, **k))
        was = run(plain, skip=ALIKE) if kinds & set(ALIKE) or len(skin.bm.faces) != len(o.data.polygons) else after; now = run(whole, skip=ALIKE)
        out.edges = max(0, was.open - now.open)
        if was.pieces > now.pieces: out.pieces = was.pieces, now.pieces
        out.bevel = 'BEVEL' in kinds and was.faces < now.faces
        if 'BOOLEAN' in kinds:
            less = ALIKE + ('BOOLEAN',); a, b = run(plain, skip=less), run(whole, skip=less)
            out.uncut = was.faces == 0 < now.faces or was.faces == a.faces and now.faces != b.faces
        if out.edges or out.pieces or out.uncut: out.now = now
        elif both:
            was, now = run(plain, True, ALIKE), run(whole, True, ALIKE); out.render = was.open > now.open or was.pieces > now.pieces; out.bevel |= 'BEVEL' in both and was.faces < now.faces
    finally:
        for me in (whole, plain): bpy.data.meshes.remove(me)
    return out if out.edges or out.pieces or out.render or out.bevel or out.uncut else None


def _fan(f):
    """The triangles of a face, as corners, for a volume."""
    l = f.loops[:]; return [(l[0], l[i], l[i + 1]) for i in range(1, len(l) - 1)]


def _unmet(o, bm, open_=None):
    """(on, near): open edges that run along a mirror plane of o with their face on the far side of them, where a mirror leaves its seam when
    the halves do not join. on: within 0.5 % of the mesh's size of the plane; near: within 3 %. The hem of a sleeve crosses the plane, and the
    rim of a narrow strip has its face between itself and the plane, so neither is counted."""
    on = near = 0; open_ = [e for e in bm.edges if e.is_boundary] if open_ is None else open_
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


def over_budget(triangles, budget): return triangles > budget


def triangles(objects=None, hidden=False):
    """[(object name, triangles, {part: triangles})] as an engine gets them: the modifiers of the final render applied, instances counted where
    their instancer stands, curves and text as the meshes they become. What renders counts, hidden in the viewport or not; what is
    switched off for renders (the object, or every collection that holds it) does not, also as the source of an instanced collection;
    hidden=True counts what it is asked for all the same. Sources of instances are taken at their render settings too. Parts are those
    lowpoly.py names."""
    shown = _rendered(); renders = lambda o: not o.hide_render and (o.name in shown or not o.users_collection)
    objects = [o for o in (objects or bpy.context.scene.objects) if hidden or renders(o)]
    every = {o.name_full: o for o in (*objects, *bpy.context.scene.objects, *(x for c in bpy.data.collections for x in c.objects))}
    every = list(every.values())
    wanted = {o.name: o for o in objects}; count = {o.name: 0 for o in objects}; parts = {o.name: {} for o in objects}; known = {}
    with _shown([o for o in every if o in objects or not o.hide_render]), _open_collections(), as_rendered(every):
        dg = bpy.context.evaluated_depsgraph_get(); where = lambda i: (i.object.original.name, (i.parent if i.is_instance else i.object).original.name, tuple(round(x, 5) for row in i.matrix_world for x in row))
        converted = {where(i) for i in dg.object_instances if i.object.type == 'MESH' and i.object.original.type != 'MESH'}
        for inst in dg.object_instances:
            ob = inst.object; owner = (inst.parent if inst.is_instance else ob).original.name
            if ob.type != 'MESH' and where(inst) in converted: continue          # Blender lists a curve, text, surface or metaball also as the mesh it becomes: once is enough
            if owner not in wanted or ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'): continue
            if inst.is_instance and inst.parent.original.instance_type == 'COLLECTION' and not hidden:
                if ob.original.hide_render or ob.original.name not in _rendered(inst.parent.original.instance_collection): continue
            key = (ob.original.name, ob.data.as_pointer() if ob.data else 0)          # one object can instance many meshes
            if key not in known:
                me = ob.to_mesh(); own = {}
                if me:
                    me.calc_loop_triangles(); a = me.attributes.get('part'); names = list(ob.original.get('parts', []))
                    for t in me.loop_triangles:
                        i = a.data[t.polygon_index].value if a and names else -1
                        label = names[i] if 0 <= i < len(names) else ''
                        own[label] = own.get(label, 0) + 1
                ob.to_mesh_clear(); known[key] = own
            for label, n in known[key].items():
                count[owner] += n
                if label: parts[owner][label] = parts[owner].get(label, 0) + n
    return [(name, count[name], parts[name]) for name in wanted if count[name]]


@contextlib.contextmanager
def _open_collections():
    """Collections that render are shown in the viewport for as long as this lasts: an instanced one is empty while it is hidden there."""
    was = [c for c in bpy.data.collections if c.hide_viewport and not c.hide_render]
    for c in was: c.hide_viewport = False
    try: yield
    finally:
        for c in was: c.hide_viewport = True
        bpy.context.view_layer.update()


HERO_FACES = (5_000, 25_000)                                # quads for a hero asset, all parts together
PLAIN = ('cube', 'sphere', 'icosphere', 'cylinder', 'cone', 'torus', 'plane', 'circle', 'grid', 'mesh', 'object', 'obj', 'node', 'geometry', 'group', 'default', 'suzanne', 'roundcube', 'part')


def _shot(obj):
    """(points, how many times the thickness) that Even Thickness throws off the skin: it divides by the angle between faces, and where a sheet folds
    back on itself that is nearly nothing. A right corner moves a point 1.7 times the thickness. None when all stay near."""
    even = [m for m in obj.modifiers if m.type == 'SOLIDIFY' and m.show_render and m.use_even_offset and m.solidify_mode == 'EXTRUDE' and m.thickness]
    if not even: return None
    shown = [(m, m.show_viewport) for m in obj.modifiers]
    try:
        for m, _ in shown: m.show_viewport = m == even[0]   # it alone, so that nothing else moves a point
        bpy.context.view_layer.update(); ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); n = len(obj.data.vertices); t = abs(even[0].thickness)
        far = [d for d in ((me.vertices[i + k * n].co - obj.data.vertices[i].co).length / t for k in range(min(2, len(me.vertices) // max(n, 1))) for i in range(n)) if d > 6]
        ev.to_mesh_clear()
    finally:
        for m, v in shown: m.show_viewport = v
        bpy.context.view_layer.update()
    return (len(far), max(far)) if far else None


def _flat_side(f, e):
    """Is this side of the edge a flat side of something hard? The next edge over then hardly turns, or turns as sharply. Round things that
    fold (a lock of hair, a lid) turn a little everywhere, and their folds are meant."""
    if len(f.verts) != 4: return True
    far = next((x for x in f.edges if not set(x.verts) & set(e.verts)), None); t = far.calc_face_angle(0) if far and len(far.link_faces) == 2 else 0
    return t < math.radians(8) or t > math.radians(60)


@contextlib.contextmanager
def as_rendered(objects):
    """The objects with the subdivision and the modifiers of the final render, for as long as this lasts: what the viewport shows may be a lighter one."""
    was = [(m, m.show_viewport, getattr(m, 'levels', None)) for o in objects for m in o.modifiers]
    curves = [(o.data, o.data.resolution_u) for o in objects if o.type in ('CURVE', 'SURFACE', 'FONT') and o.data.render_resolution_u]
    for c, _ in curves: c.resolution_u = c.render_resolution_u
    for m, _, level in was:
        m.show_viewport = m.show_render
        if level is not None and hasattr(m, 'render_levels'): m.levels = m.render_levels
    bpy.context.view_layer.update()
    try: yield
    finally:
        for c, level in curves: c.resolution_u = level
        for m, show, level in was:
            m.show_viewport = show
            if level is not None: m.levels = level
        bpy.context.view_layer.update()


def _finer(o):
    """How many times more faces the render has than the viewport."""
    k = 1
    for m in o.modifiers:
        if m.type in ('SUBSURF', 'MULTIRES') and m.show_render: k *= 4 ** (m.render_levels - (m.levels if m.show_viewport else 0))
    return k


def _without_ink(bm, mats):
    """Take the outline off: a copy of the skin turned inside out on purpose (toon.ink, toon.ink_mesh)."""
    ink = {i for i, m in enumerate(mats) if m and m.name.startswith('ink ')}; shell = bm.faces.layers.int.get('ink_shell')
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in ink or shell and f[shell]], context='FACES')


def _part(o):
    """What hero() has to know of one part: its counts, its materials, and where they meet."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    mats = [s.material for s in ev.material_slots]; bm = bmesh.new(); bm.from_mesh(me); ev.to_mesh_clear(); _without_ink(bm, mats)
    k = abs(o.matrix_world.determinant()) ** (2 / 3); own = {f.material_index for f in bm.faces}; pieces = face_islands(bm)
    p = {'object': o, 'faces': len(bm.faces), 'quads': sum(len(f.verts) == 4 for f in bm.faces)}
    p['area'] = k * sum(f.calc_area() for f in bm.faces); p['square'] = k * sum(f.calc_area() for f in bm.faces if len(f.verts) == 4)
    p['materials'] = {mats[i].name for i in own if i < len(mats) and mats[i]}; p['bare'] = not p['materials'] or any(i >= len(mats) or not mats[i] for i in own)
    p['pieces'] = len(pieces); p['kinds'] = len({frozenset(f.material_index for f in piece) for piece in pieces})
    p['painted'] = [[mats[i].name if mats[i] else 'nothing' for i in pair] for pair in _soft_borders(bm) if max(pair) < len(mats)]
    p['razor'] = _razor(bm); bm.free(); return p


def _made(bm, e):
    """An edge that somebody put there: marked sharp, or creased."""
    crease = bm.edges.layers.float.get('crease_edge'); return not e.smooth or bool(crease) and e[crease] > .3


def _soft_borders(bm):
    """Pairs of material numbers that meet mostly in the middle of a smooth skin."""
    at = {}
    for e in bm.edges:
        if len(e.link_faces) != 2: continue
        a, b = (f.material_index for f in e.link_faces)
        if a == b: continue
        n = at.setdefault(tuple(sorted((a, b))), [0, 0]); n[1] += 1
        n[0] += not _made(bm, e) and e.calc_face_angle(0) < math.radians(20)
    return [pair for pair, (flat, whole) in at.items() if flat > .5 * whole]


def _razor(bm):
    """How many hard edges stand between flat faces with nothing to soften them, or 0 when they are few. Measured by their length against the size of
    the part, because a raw box cut into a thousand faces is as raw as one of six."""
    cut = [e for e in bm.edges if len(e.link_faces) == 2 and not _made(bm, e) and e.calc_face_angle(0) > math.radians(60) and all(_flat_side(f, e) for f in e.link_faces)]
    if not cut: return 0
    size = max(max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3)); return len(cut) if sum(e.calc_length() for e in cut) > RAZOR * size else 0


RAZOR = 1.5                                                 # a tip and a fold are shorter than this many times the size; the rim of a raw disc is six times


def hero(objects, faces=HERO_FACES, least=2, quiet=False):
    """Is this built the way an asset that others will rig, dress and repaint has to be? Separate things as separate parts (eyes, brows, locks
    of hair, layers of clothing, straps, trims), each an object with a name and a material of its own, edges between them that are made and not painted,
    clean quads, and a face budget. objects: all the parts together. faces: (fewest, most) as it is rendered, outlines left out.
    least: the fewest parts (1 for a thing that is one piece in life, a stone or a coin). Returns {'parts', 'materials', 'faces', 'quads', 'notes'}."""
    objects = [o for o in objects if o.type == 'MESH']; heavy = [o for o in objects if len(o.data.polygons) * _finer(o) > 20 * faces[1]]      # only counted: a hundred times the budget is not worth building
    with as_rendered([o for o in objects if o not in heavy]): P = [_part(o) for o in objects]
    for p in P:
        if p['object'] in heavy: k = _finer(p['object']); p['faces'] *= k; p['quads'] *= k
    total, quads = (sum(p[k] for p in P) for k in ('faces', 'quads')); pieces = sum(p['pieces'] for p in P); used = set().union(*(p['materials'] for p in P))
    N = _parts_told_apart(P, pieces, used, least)
    painted = [(p['object'].name, *pair) for p in P for pair in p['painted']]; razor = [p for p in P if p['razor']]
    if painted: N.append(should(f'{painted[0][0]}: {painted[0][1]} and {painted[0][2]} meet in the middle of a smooth skin, as if painted on' + (f', and {len(painted) - 1} more borders like it' if len(painted) > 1 else ''), 'Make the border: a part of its own, or a bevel or crease along it (skin and lips may stay as they are)'))
    if razor: N.append(should(f'{sum(p["razor"] for p in razor)} razor-sharp edges without a bevel or a crease in {_some(p["object"].name for p in razor)}', 'Bevel them (build.bevel), or mark them sharp where the bake holds the edge'))
    share = quads / max(1, total); whole = sum(p['area'] for p in P); square = sum(p['square'] for p in P)      # the corners of a rounded box are triangles: they are many and tiny, so the skin that quads cover counts too
    if total and share < .95 and (share < .85 or square < .97 * whole):
        worst = sorted((p for p in P if p['quads'] < .95 * p['faces']), key=lambda p: p['quads'] - p['faces'])
        N.append(must(f'only {share:.1%} of the faces are quads' + (f' (most of the rest in {_some(p["object"].name for p in worst)})' if worst else ''), 'Lay quads over it (quads.remesh, or figure.retopo for a body)'))
    if total > faces[1]: N.append(must(f'{total:,} faces, over the hero budget of {faces[1]:,}', 'Lay a lighter mesh over it and bake the detail (uv_bake.bake_hero_asset), or set faces='))
    elif 0 < total < faces[0]: N.append(note(f'{total:,} faces, under the {faces[0]:,} a hero asset usually has', 'Right for a simple thing; look at its outline close up'))
    finding.done(N, 'hero asset', 'mesh_check.hero', quiet, f'hero asset: {pieces} pieces in {len(objects)} parts, {len(used)} materials, {total:,} faces, {share:.0%} quads')
    return {'parts': len(objects), 'pieces': pieces, 'materials': sorted(used), 'faces': total, 'quads': share, 'notes': N}


_as_hero = hero                                             # check() has an argument of that name


def _some(names, most=6): names = list(dict.fromkeys(names)); return ', '.join(names[:most]) + (' ...' if len(names) > most else '')


def _parts_told_apart(P, pieces, used, least):
    """Can each thing be chosen, moved, rigged and repainted by itself?"""
    N = []; loose = [p for p in P if p['pieces'] > 1 and (p['kinds'] > 1 or len(P) == 1)]; bare = [p['object'].name for p in P if p['bare']]; plain = [p['object'].name for p in P if p['object'].name.lower().rstrip('0123456789._- ') in PLAIN]
    if len(P) < least:
        cure = 'Build what is separate in life as its own part: eyes, brows, locks of hair, layers of clothing, straps, trims (least=1 for a thing that is one piece)'
        if pieces < 2: N.append(must('the hero asset is one single skin: nothing in it can be chosen, moved, rigged or repainted by itself', cure))
        else: N.append(must(f'{pieces} loose pieces are joined in {len(P)} object{"s" * (len(P) > 1)}: none can be chosen, moved or rigged by its name', 'Split it into named parts (build.split)' + ('' if least < 3 else '. ' + cure)))
    elif loose: N.append(should(f'{loose[0]["object"].name} holds {loose[0]["pieces"]} loose pieces in one object' + (' of different materials' if loose[0]['kinds'] > 1 else '') + ': they cannot be told apart by name' + (f', and so do {_some(p["object"].name for p in loose[1:])}' if loose[1:] else ''), 'Split it into named parts (build.split)'))
    if P and pieces >= max(2, least) and len(used) < 2 and not bare: N.append(must(f'all parts share the one material {next(iter(used), "")}: nothing says which face is what', 'Give each kind of stuff its own material (skin, cloth, metal)'))
    if bare: N.append(must(f'faces without a material in {_some(bare)}', 'Give every part a material: it is the ID that texturing programs and engines sort by'))
    if plain: N.append(should(f'parts named after what they were made from: {_some(plain)}', 'Name each after what it is (strap.L, lid, lock.03)'))
    return N


FACING = .5                                                 # the cosine: two faces look the same way when within 60 degrees
REACH = .03                                                 # of the outer layer's size: a piece that lies this close over it, and nowhere under, is worth a word
NEAR = .05                                                  # of the outer layer's size: how far from the layer a point is still measured; beyond it the part goes on through
SHARE = .15                                                 # of the ways out of a place, how many must be free for a camera to have a fair look at it
FOLD = .03                                                  # of the outer layer's size: this close to where the outer layer crosses itself is in its fold


def _outward(m, v, group):
    """How far this Solidify modifier takes the skin out at vertex v of a bmesh: a negative thickness grows the other way, and a vertex group thins it."""
    t = max(m.thickness * (1 + m.offset) / 2, -m.thickness * (1 - m.offset) / 2)
    if group is None: return t
    w = v[group[0]].get(group[1], 0); w = 1 - w if m.invert_vertex_group else w
    return t * (m.thickness_vertex_group + (1 - m.thickness_vertex_group) * w)


def _layer(objects):
    """One bmesh of the side of these objects that is seen from outside, in the world, and the names of the closed ones that are inside out. A Solidify
    modifier would add a lining whose faces point the other way, so it is switched off (inside as_rendered, which puts it back) and the points are moved
    out by as much as it adds outward. Outlines are left out."""
    walls = {o: [m for m in o.modifiers if m.type == 'SOLIDIFY' and m.show_viewport and not m.use_flip_normals] for o in objects}
    for m in (m for o in objects for m in o.modifiers if m.type == 'SOLIDIFY'): m.show_viewport = False
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); out = bmesh.new(); inward = []
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); bm = bmesh.new(); bm.from_mesh(me); _without_ink(bm, [s.material for s in ev.material_slots]); ev.to_mesh_clear()
        bm.normal_update(); deform = bm.verts.layers.deform.active; move = [0.0] * len(bm.verts)
        for m in walls[o]:
            g = o.vertex_groups.get(m.vertex_group) if m.vertex_group and deform else None
            for i, v in enumerate(bm.verts): move[i] += _outward(m, v, (deform, g.index) if g else None)
        for v, n, t in [(v, v.normal.copy(), t) for v, t in zip(bm.verts, move) if t]: v.co += n * t
        bm.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        if bm.faces and all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True) < 0: inward.append(o.name)
        tmp = bpy.data.meshes.new('layer'); bm.to_mesh(tmp); bm.free(); out.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    if out.verts: bmesh.ops.remove_doubles(out, verts=out.verts[:], dist=1e-6 * _span(out))
    out.normal_update()
    for seq in (out.verts, out.edges, out.faces): seq.ensure_lookup_table(); seq.index_update()
    return out, inward


def _closed(bm):
    """The faces of the shells with no open edge: a solid, such as a garment closed by a floor at its hem."""
    return {f.index for p in _patches(bm.verts) if not any(v.is_boundary for v in p) for v in p for f in v.link_faces}


def _without_lining(bm, skins):
    """bm without the lining of an applied thickness: in a closed shell, a smooth stretch of faces that mostly look at a layer under them, each with the
    shell's own wall right behind it. What is left is open at its rims, as the same garment is while the thickness is still a modifier."""
    closed = _closed(bm)
    if not closed or not skins: return bm
    bm.faces.ensure_lookup_table(); tree = BVHTree.FromBMesh(bm); thick = NEAR * _span(bm); lining, rest, seen = [], [], set()
    shell = sum(f.calc_area() for f in bm.faces if f.index in closed)
    for first in bm.faces:
        if first.index in seen or first.index not in closed: continue
        stretch, todo = [first], [first]; seen.add(first.index)
        while todo:
            for e in todo.pop().edges:
                for g in e.link_faces:
                    if g.index not in seen and g.normal.dot(e.link_faces[0].normal if g != e.link_faces[0] else e.link_faces[-1].normal) > FACING:
                        seen.add(g.index); stretch.append(g); todo.append(g)
        looking = whole = 0.0
        for f in stretch:
            c, n, area = f.calc_center_median(), f.normal, f.calc_area(); whole += area
            ahead = False
            for s in skins:
                q = s.tree.find_nearest(c)[0]; way = q - c
                ahead = ahead or way.dot(n) > FACING * way.length > 0
            if not ahead: continue
            hit, face, i, far = tree.ray_cast(c - n * 2e-4 * thick, -n, thick)
            if i == f.index: hit, face, i, far = tree.ray_cast(hit - n * 2e-4 * thick, -n, thick)      # a bent quad: its middle lies beside its own triangles
            if hit is not None and face.dot(n) < -FACING: looking += area
        if whole > .1 * shell and looking > .6 * whole: lining += stretch      # a few faces taken out of a shell would open it, and its lining would count
        else: rest.append(stretch)
    if not lining: return bm
    inside = {v for f in lining for v in f.verts}
    lining += [f for stretch in rest if all(inside & set(f.verts) for f in stretch) for f in stretch]      # the rim: every face of it touches the lining
    bmesh.ops.delete(bm, geom=lining, context='FACES')
    bm.normal_update()
    for seq in (bm.verts, bm.edges, bm.faces): seq.ensure_lookup_table(); seq.index_update()
    return bm


def _folds(skin, reach):
    """Where a layer passes through itself, as a tree of the places, or None. A thick coat does in the crease of an armpit and at the crotch."""
    bm = skin.bm; hit = set()
    for i, j in skin.tree.overlap(skin.tree):
        if i < j and not set(bm.faces[i].verts) & set(bm.faces[j].verts):
            a, b = bm.faces[i], bm.faces[j]
            if not any(set(v.link_faces) & set(w.link_faces) for v in a.verts for w in b.verts): hit |= {i, j}
    if not hit: return None
    tree = KDTree(len(hit))
    for k, i in enumerate(hit): tree.insert(bm.faces[i].calc_center_median(), k)
    tree.balance(); return lambda p: tree.find(p)[2] <= reach


@contextlib.contextmanager
def _shown(objects):
    """The objects shown in the viewport for as long as this lasts: Blender works out no modifiers for a hidden one, whatever the render does."""
    hidden = [o for o in objects if not o.visible_get()]; was = [(o, o.hide_viewport, o.hide_get()) for o in hidden]; lent = bpy.data.collections.new('shown for a check') if hidden else None
    try:
        if lent:
            bpy.context.scene.collection.children.link(lent)
            for o in hidden:
                o.hide_viewport = False
                if not o.visible_get(): lent.objects.link(o)
                o.hide_set(False)
        yield
    finally:
        for o, viewport, eye in was:
            if lent and o.name in lent.objects: lent.objects.unlink(o)
            o.hide_viewport = viewport
            if o.name in bpy.context.view_layer.objects: o.hide_set(eye)
        if lent: bpy.data.collections.remove(lent)
        bpy.context.view_layer.update()


def _rendered(root=None):
    """The names of the objects that some collection shows to the render: of the scene, or of the collection root and what it instances."""
    found, todo, seen = set(), [root or bpy.context.scene.collection], set()
    while todo:
        c = todo.pop()
        if c.hide_render or c.name_full in seen: continue
        seen.add(c.name_full); found |= {o.name for o in c.objects}; todo += c.children
        if root: todo += [o.instance_collection for o in c.objects if o.instance_type == 'COLLECTION' and o.instance_collection and not o.hide_render]
    return found


class _Skin:
    """A layer as something to hold points against."""
    def __init__(self, bm):
        self.bm, self.tree, self.closed, self.near = bm, BVHTree.FromBMesh(bm), _closed(bm), 1e-6 * _span(bm)

    def nearest(self, p):
        """(how far, on which side (+ in front), whether it is the open edge of the sheet that is nearest: p is then past its end, the nearest face)"""
        q, m, i, d = self.tree.find_nearest(p); f = self.bm.faces[i]
        end = any(e.is_boundary and (q - geometry.intersect_point_line(q, e.verts[0].co, e.verts[1].co)[0]).length <= self.near for e in f.edges)
        return d, (p - q).dot(m), end, i

    def crossing(self, e):
        """Where this edge goes through the layer: (the face of the layer) or None."""
        a, b = e.verts; way = b.co - a.co; long = way.length
        if not long: return None
        i = self.tree.ray_cast(a.co, way / long, long)[2]
        return None if i is None else self.bm.faces[i]


def _patches(points, cut=()):
    """The points, in the groups that edges join, not going over an edge of `cut`."""
    left, out = set(points), []
    while left:
        v = left.pop(); patch, todo = [v], [v]
        while todo:
            for e in todo.pop().link_edges:
                if e in cut: continue
                for w in e.verts:
                    if w in left: left.remove(w); patch.append(w); todo.append(w)
        out.append(patch)
    return out


WAYS = [Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z)) for z, a in ((1 - (2 * i + 1) / 96, i * math.pi * (3 - math.sqrt(5))) for i in range(96))]


def _seen(p, n, skins, tol, folded=None):
    """Can a camera outside have a fair look at this place, past these layers? Of the ways out, SHARE must be free; in a fold of the outer layer, half."""
    start = p + n * max(tol * .5, skins[-1].near); ways = [w for w in WAYS if w.dot(n) > .2]
    need = len(ways) * (.5 if folded and folded(p) else SHARE); free = 0
    for k, w in enumerate(ways):
        if all(s.tree.ray_cast(start, w)[0] is None for s in skins):
            free += 1
            if free >= need: return True
        if free + len(ways) - k - 1 < need: return False
    return False


def _crossed(points, skin):
    """{edge at one of the points: the face of `skin` it goes through}"""
    found = ((e, skin.crossing(e)) for e in {e for v in points for e in v.link_edges})
    return {e: f for e, f in found if f is not None}


def _alongside(e, face): return any(g.normal.dot(face.normal) > FACING for g in e.link_faces)


def _stands_out(inner, skin, tol):
    """([(point, how far), ...] that poke through, [...] that only pass squarely through a closed shell): the points of inner that stand outside the layer
    `skin`: in front of it, not past its open edge, with the back of nothing of it over them, and joined to a place where the inner mesh goes through it.
    A hand held in front of a shirt or a leg that goes on past a hem is joined to no such place. A closed shell, such as a shirt with a floor at its hem,
    has no open edge to be past: there a point counts only with the front of the layer straight under it and a way through that runs alongside."""
    far, over = {}, set()
    for v in inner.verts:
        d, side, end, i = skin.nearest(v.co)
        if side <= 0 or end: continue
        hit, face, _, _ = skin.tree.ray_cast(v.co + v.normal * tol, v.normal)
        if hit is not None and face.dot(v.normal) > 0: continue          # the back of cloth is cover; the front of another leg is not
        hit, face, _, _ = skin.tree.ray_cast(v.co, -v.normal)
        under = hit is not None and face.dot(v.normal) > FACING
        if not under and skin.bm.faces[i].normal.dot(v.normal) < -FACING: continue   # the nearest of the layer looks back at it: that is round another limb
        far[v] = d
        if under or i not in skin.closed: over.add(v)
    cut = _crossed(far, skin)
    def through(v, shut): return any(e in cut and (_alongside(e, cut[e]) if cut[e].index in skin.closed else not shut) for e in v.link_edges)
    found = {v for p in _patches(over) if any(through(v, False) for v in p) for v in p}
    square = lambda v: any(e in cut and cut[e].index in skin.closed and not _alongside(e, cut[e]) for e in v.link_edges)
    passed = [v for p in _patches(set(far) - found) if any(square(v) for v in p) for v in p]
    return tuple([(v.co.copy(), far[v], v.normal.copy(), v.co.copy()) for v in group if far[v] > tol] for group in (found, passed))


def _dipped(outer, cloth, skin, tol):
    """[(point, how far), ...]: the points of the outer mesh that have gone under the inner layer `skin`, between its points, where only they can show
    it. What cannot be seen from outside is left out, and a patch that takes in its open edge is a hem or a collar that ends inside."""
    deep, up, closed = {}, {}, cloth.closed
    for v in outer.verts:
        if any(f.index in closed for f in v.link_faces): continue          # the floor of a closed garment lies inside what it is worn on
        hit, face, _, _ = skin.tree.ray_cast(v.co, v.normal)
        if hit is None or face.dot(v.normal) <= FACING: continue
        d = skin.nearest(v.co)[0]; over, facing, _, _ = cloth.tree.ray_cast(v.co + v.normal * tol, v.normal)
        if d > tol and (over is None or facing.dot(v.normal) <= 0):
            q, m, _, _ = skin.tree.find_nearest(v.co); deep[v], up[v] = d, (q, m)             # the place of the layer that is over it: what is seen or not
    cut = _crossed(deep, skin)
    return [(v.co.copy(), deep[v], up[v][1].copy(), up[v][0].copy()) for p in _patches(deep) if not any(v.is_boundary for v in p) and any(e in cut for v in p for e in v.link_edges) for v in p]


def _all_round(inner, skin, tol, reach):
    """[(point, how far), ...]: pieces of the inner layer that lie close over `skin` and nowhere pass under it, so that nothing crosses to tell."""
    out = []
    for piece in _patches(inner.verts):
        over, under = [], False
        for v in piece:
            d, side, end, _ = skin.nearest(v.co)
            if end or d <= tol: continue
            if side < 0: under = True; break
            hit, face, _, _ = skin.tree.ray_cast(v.co, -v.normal)
            if d <= reach and hit is not None and face.dot(v.normal) > FACING: over.append((v.co.copy(), d))
        if over and not under and not any(skin.crossing(e) for v in piece for e in v.link_edges): out += over
    return out


def _turned_in(outer, skin):
    """Do the two layers mostly look opposite ways where they are close? Then the faces of one of them point inward. A closed shell is left out: its
    lining looks the other way on purpose, and one that is inside out is known by its volume."""
    against = with_ = 0; closed = _closed(outer)
    for f in outer.faces:
        if f.index in closed: continue
        turn = skin.tree.find_nearest(f.calc_center_median())[1].dot(f.normal); against += turn < -FACING; with_ += turn > FACING
    return against > with_


def layers(stack, quiet=False, tol=None):
    """Where one layer pokes through another: skin through trousers, trousers through a shirt. stack: the layers from the innermost out, each an object (or
    what figure.body returns) or a list of them that count as one. Each is held against every layer after it, both ways round: points of the inner one that
    stand out, and points of the outer one that have gone under it between the inner one's points. Only what is named is looked at, so things that are
    meant to sink into each other (an eye in a head, a button in cloth) are simply left out; what is hidden from the render is left out too. The end of a
    sleeve, a hem or a collar is not a fault, and layers that only touch are none. Faces must point outward: that is what says which side of a sheet is
    outside, and layers that face inward get a must fix in place of an answer. A thickness given by a Solidify modifier is counted; of one already applied,
    the lining is left out where it can be told from the outside (a sharp rim between them).
    A should fix is only what a camera outside has a fair look at. Crossings that no camera sees (a fold of the outer layer, under another layer) are one
    note. A piece that lies close over a layer and nowhere goes under it is a note, and so is what only goes squarely through a closed shell, since a floor
    at a hem looks the same. A point is measured up to NEAR of the outer layer's size; a part that goes on beyond is said to pass through, with no number.
    tol: metres a point may stand out unreported (default: a thousandth of the outer layer's largest side).
    Returns {'pairs': [{'inner', 'outer', 'points' (of the inner one, standing out), 'under' (of the outer one, gone under), 'depth' (metres), 'beyond'
    (it goes on past what is measured), 'at' (the deepest place, in the world)}], 'notes'}: a pair is listed only when it has points. The line printed when
    there is no must or should fix says what was not looked for.
    Weak: a hole right at a rim (the end of a trouser leg, a coat beside the neck) can be missed."""
    if not isinstance(stack, (list, tuple)): raise ValueError('give a list of layers, the innermost first: layers([body, trousers, shirt])')
    if tol is not None and (isinstance(tol, bool) or not isinstance(tol, (int, float)) or not tol >= 0): raise ValueError(f'tol is a distance in metres, not {tol!r}')
    groups = [[getattr(o, 'mesh', o) for o in (g if isinstance(g, (list, tuple)) else [g])] for g in stack]
    if len(groups) < 2: raise ValueError('give two layers or more, the innermost first: layers([body, trousers, shirt])')
    odd = [str(getattr(o, 'name', o)) for g in groups for o in g if getattr(o, 'type', None) != 'MESH']
    if odd: raise ValueError(f'these are not mesh objects: {", ".join(odd)}')
    shown = _rendered(); there = lambda o: not o.hide_render and (o.name in shown or not o.users_collection)
    hidden = [o.name for g in groups for o in g if not there(o)]; groups = [g for g in ([o for o in g if there(o)] for g in groups) if g]
    names = [g[0].name + (f' and {len(g) - 1} more' if len(g) > 1 else '') for g in groups]; pairs, notes, used, unseen, shut = [], [], 0.0, [], []
    if hidden: notes.append(note(f'hidden from the render, so not looked at: {", ".join(hidden)}', 'Show them if they are part of the picture'))
    everything = [o for g in groups for o in g]
    with _shown(everything), as_rendered(everything):
        built = [_layer(g) for g in groups]
    bms = [bm for bm, _ in built]; inside_out = [n for _, names_ in built for n in names_]
    for k in range(len(bms)):
        if bms[k].faces: bms[k] = _without_lining(bms[k], [_Skin(bm) for bm in bms[:k] if bm.faces])
    if inside_out: notes.append(must(f'{", ".join(inside_out)}: the faces point inward, so nothing can be said of what pokes through', 'Turn them outward (Mesh > Normals > Recalculate Outside), then run this again', object=inside_out[0]))
    empty = [names[i] for i, bm in enumerate(bms) if not bm.faces]
    if empty: notes.append(must(f'{", ".join(empty)}: no faces, so no layer to hold anything against', 'Give the layer its mesh, or leave it out'))
    skins = [_Skin(bm) if bm.faces else None for bm in bms]
    for j in range(1, len(groups)):
        if inside_out or not skins[j]: continue
        size = max(max(v.co[k] for v in bms[j].verts) - min(v.co[k] for v in bms[j].verts) for k in range(3))
        fine = size * .001 if tol is None else tol; used = max(used, fine); folded = _folds(skins[j], FOLD * size); every = [s for s in skins if s]
        if skins[j].closed: shut.append(names[j])
        for i in range(j):
            if not skins[i]: continue
            if _turned_in(bms[j], skins[i]):
                notes.append(must(f'{names[i]} and {names[j]} face opposite ways: the faces of one of them point inward, so nothing can be said of what pokes through', 'Turn them outward (Mesh > Normals > Recalculate Outside), then run this again', object=groups[j][0].name)); continue
            (got, passed), dip = _stands_out(bms[i], skins[j], fine), _dipped(bms[j], skins[j], skins[i], fine)
            crossed = bool(got or dip or passed)
            def look(group, proof=None):
                near = [g for g in group if g[1] <= max(NEAR * size, 3 * fine)]; seen = [g for g in near if _seen(g[3], g[2], every, fine, folded)]
                unseen.extend((names[i], names[j], g[0]) for g in near if g not in seen)
                if seen and proof and not any(proof(g, g in near) for g in seen + [g for g in group if g not in near]):
                    unseen.extend((names[i], names[j], g[0]) for g in seen); return [], False
                return seen, len(near) < len(group)
            def stands(g, close):                           # out of this cloth, not merely across a fold of it: the layer is straight under it, or faces its way
                hit, face, _, how = skins[j].tree.ray_cast(g[3], -g[2])
                if hit is not None and face.dot(g[2]) > FACING and how <= 1.5 * g[1]: return close or _seen(g[3], g[2], every, fine, folded)
                return close and skins[j].tree.find_nearest(g[0])[1].dot(g[2]) > FACING
            (got, far), (dip, deep) = look(got, stands), look(dip)
            if passed:
                at = min(passed, key=lambda g: g[1])[0]
                notes.append(note(f'{names[i]} passes squarely through the closed {names[j]}, as at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})',
                                  'Right where that is the floor of a hem or an end; a fault where it goes through a side', object=groups[i][0].name))
            if not crossed:
                lies = _all_round(bms[i], skins[j], fine, max(REACH * size, 3 * fine))
                if lies:
                    at, depth = max(lies, key=lambda g: g[1])
                    notes.append(note(f'{names[i]} lies outside {names[j]} and nowhere goes under it: {len(lies):,} points, up to {depth * 1000:.1f} mm over, as at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})',
                                      'Right where it is meant to be worn over it; otherwise the inner layer is too wide all the way round', object=groups[i][0].name))
            if not got and not dip: continue
            at, depth = max(got + dip, key=lambda g: g[1])[:2]; beyond = far or deep
            pairs.append({'inner': names[i], 'outer': names[j], 'points': len(got), 'under': len(dip), 'depth': depth, 'beyond': beyond, 'at': tuple(round(x, 4) for x in at)})
            seen = ([f'{len(got):,} points of {names[i]} stand through {names[j]}'] if got else []) + ([f'{len(dip):,} points of {names[j]} have gone under {names[i]}'] if dip else [])
            much = 'and it goes right through, on beyond what is measured, as' if beyond else f'up to {depth * 1000:.1f} mm, the furthest'
            notes.append(should(f'{" and ".join(seen)}, {much} at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})',
                                'Draw the inner layer in there, widen the outer one, or hide what is covered with a Mask modifier', object=groups[i][0].name))
    if unseen:
        a, b, at = unseen[0]; who = sorted({f'{a} through {b}' for a, b, _ in unseen})
        notes.append(note(f'hidden crossings: {", ".join(who[:4])}{" ..." * (len(who) > 4)}, {len(unseen):,} points in folds or out of sight, as at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})',
                          'No camera outside has a fair look at them, or they lie across a fold: they matter only if a pose opens the place or the layer over it comes off'))
    for bm in bms: bm.free()
    missed = ['what slips between the points of both layers', 'hair and loose strands', 'a piece that stands outside whole and well clear', 'what no camera outside has a fair look at or lies across a fold']
    if shut: missed.append(f'dents in the closed shells of {", ".join(shut)}')
    if hidden: missed.append(f'{", ".join(hidden)} (hidden from the render)')
    if any(not m.show_render for o in everything for m in o.modifiers): missed.append('what modifiers that are off in the render would change')
    clean = f'{", ".join(names)}: nothing found over {used * 1000:.2g} mm; not looked for: {", ".join(missed)}'
    finding.done(notes, '', 'mesh_check.layers', quiet, clean)
    if notes and not quiet and all(n.severity == 'note' for n in notes): print('  ' + clean)
    return {'pairs': pairs, 'notes': notes}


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


def _solid(shells):
    """The triangles and the box of every shell (lists of faces), as _around() wants them."""
    import numpy as np
    out = []
    for fs in shells:
        T = np.array([[f.verts[0].co, f.verts[k].co, f.verts[k + 1].co] for f in fs for k in range(1, len(f.verts) - 1)], np.float64); out.append((T, T.min((0, 1)), T.max((0, 1)), np.array([f.calc_center_median() for f in fs[:: max(1, len(fs) // 8)][:8]], np.float64)))
    return out


def _around(solid, me):
    """The shells that enclose shell number `me` whole. solid: from _solid(). From up to eight places on it three rays go out: a shell whose wall is
    crossed an odd number of times by two of the three, at every place, is around it. The crossings are counted among all its triangles at once,
    in double precision: a ray that is sent on from wall to wall meets the same wall twice when the step is lost in rounding."""
    import numpy as np
    out = {i for i, (_, lo, hi, _) in enumerate(solid) if i != me and all((lo <= p).all() and (p <= hi).all() for p in solid[me][3])}
    for i in sorted(out):
        A = solid[i][0]; a, b = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]
        for p in solid[me][3]:
            odd = 0
            for way in ((.4327, .2911, .8532), (-.6181, .7413, .2614), (.2236, -.5477, -.8062)):
                h = np.cross(way, b); d = (a * h).sum(1); d = np.where(d == 0, np.inf, d); t = p - A[:, 0]; u = (t * h).sum(1) / d; q = np.cross(t, a); v = q @ np.array(way) / d
                odd += np.count_nonzero((u >= 0) & (v >= 0) & (u + v < 1) & ((b * q).sum(1) / d > 0)) % 2
            if odd < 2: out.discard(i); break
    return out


def _of(what, key, kind, wide=1):
    import numpy as np
    a = np.empty(len(what) * wide, kind); what.foreach_get(key, a); return a.reshape(-1, wide) if wide > 1 else a


def _cuts(me):
    """The points of a mesh, and the ways in which its faces are cut into triangles: (V, [(T, of), ...]), the triangles and the face that each belongs to. First the cut that Blender draws and that the glTF and
    STL exports write, corner for corner, for the crossing test hears the order of the corners. When a face is bent, two more: the cut of Blender's triangulate operator, which Blender's own FBX export (File > Export) and Ctrl+T make,
    and each quad from its first corner, as many readers of a file with quads do. Each is a whole cut, to be tested by itself: a thin wall has both its sides cut by one rule in a file, never by two."""
    import numpy as np
    me.calc_loop_triangles(); V = _of(me.vertices, 'co', np.float32, 3).astype(float); T, of = _of(me.loop_triangles, 'vertices', np.int32, 3), _of(me.loop_triangles, 'polygon_index', np.int32); out = [(T, of)]
    if len(T) == len(me.polygons): return V, out
    start, many = _of(me.polygons, 'loop_start', np.int32), _of(me.polygons, 'loop_total', np.int32); at = _of(me.loops, 'vertex_index', np.int32); N = _of(me.polygons, 'normal', np.float32, 3).astype(float)
    if np.abs(((V[at] - np.repeat(V[at[start]], many, 0)) * np.repeat(N, many, 0)).sum(1)).max() <= 1e-6 * np.ptp(V, axis=0).max(): return V, out           # flat faces are one surface, however they are cut
    bm = bmesh.new(); bm.from_mesh(me); was = bm.faces.layers.int.new('was of')
    for i, f in enumerate(bm.faces): f[was] = i
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); cut = bpy.data.meshes.new('cut'); bm.to_mesh(cut); bm.free(); out.append((_of(cut.loops, 'vertex_index', np.int32).reshape(-1, 3), _of(cut.attributes['was of'].data, 'value', np.int32))); bpy.data.meshes.remove(cut)
    quad = many == 4; C = at[start[quad][:, None] + np.arange(4)]; fan = C[:, [[0, 1, 2], [0, 2, 3]]]; A = V[fan[:, :, 0]]; n = np.cross(V[fan[:, :, 1]] - A, V[fan[:, :, 2]] - A)
    inside = ((n * N[quad][:, None]).sum(2) > 0).all(1); F = T.copy(); F[quad[of]] = np.where(inside[:, None, None], fan, T[quad[of]].reshape(-1, 2, 3)).reshape(-1, 3); out.append((F, of))      # a hollow quad as drawn: from its first corner it may be cut outside itself
    return V, out


def _sheet(V, T, of):
    """A bmesh of these triangles, their corners in order. Its layer `was` has the face that each came from."""
    import numpy as np
    me = bpy.data.meshes.new('cut'); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel()); me.loops.add(3 * len(T)); me.loops.foreach_set('vertex_index', T.ravel())
    me.polygons.add(len(T)); me.polygons.foreach_set('loop_start', np.arange(0, 3 * len(T), 3, np.int32)); me.attributes.new('was', 'INT', 'FACE').data.foreach_set('value', of); me.update(calc_edges=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); return bm


def _through(bm):
    """The triangles of a _sheet that pass through another one of the same skin."""
    bm.faces.ensure_lookup_table(); bm.faces.index_update(); bm.normal_update(); of = {f.index: i for i, fs in enumerate(face_islands(bm)) for f in fs}; tree = BVHTree.FromBMesh(bm, epsilon=1e-6)
    return [bm.faces[k] for k in sorted({k for i, j in tree.overlap(tree) if of[i] == of[j] and bm.faces[i].normal.length > .5 and bm.faces[j].normal.length > .5 for k in (i, j)})]


def as_drawn(obj):
    """Cut the faces of a mesh into the triangles that Blender draws and that the .glb and .stl hold, so that every file has the same ones. For a mesh that self_hits finds sound as drawn and not when it is cut
    another way: Ctrl+T, like Blender's own FBX export (File > Export), may take the other diagonal. UV maps, materials, shape keys, weights and custom normals stay. Returns how many faces were cut."""
    me = obj.data; held = [m.name for m in obj.modifiers if m.show_viewport and m.type != 'ARMATURE']
    if held: raise ValueError(f'{obj.name} has modifiers ({", ".join(held[:3])}) that come after the cut: apply them first')
    own = me.has_custom_normals; bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); n = sum(len(f.verts) > 3 for f in bm.faces)
    if own:
        keep = bm.loops.layers.float_vector.new('as drawn'); bm.faces.ensure_lookup_table(); N = [x.vector.copy() for x in me.corner_normals]
        for f in bm.faces:
            for l in f.loops: l[keep] = N[l.index]
    kinds = {}; tris = bm.calc_loop_triangles()
    for a, b in zip(tris, tris[1:]):
        f = a[0].face
        if f is b[0].face and len(f.verts) == 4: first = f.loops[0]; kinds.setdefault('FIXED' if first in a and first in b else 'ALTERNATE', []).append(f)
    many = [f for f in bm.faces if len(f.verts) > 4]
    for how, faces in kinds.items(): bmesh.ops.triangulate(bm, faces=faces, quad_method=how)
    if many: bmesh.ops.triangulate(bm, faces=many, ngon_method='EAR_CLIP')
    bm.to_mesh(me); bm.free()
    if own: N = [x.vector.copy() for x in me.attributes['as drawn'].data]; me.attributes.remove(me.attributes['as drawn']); me.normals_split_custom_set(N)
    me.update(); return n


def self_hits(obj, quiet=False):
    """Where a mesh passes through itself. {'inside': triangles that cross another one of the same connected skin, 'other': when there are none, how many
    do once the bent faces are cut by Ctrl+T, by Blender's own FBX export or by a program that reads quads, 'between': triangles that cross another shell, 'flat': faces that lie in the plane of another face and on top of it, 'double': faces that exist twice, 'inverted': shells
    that face inward and are not a hollow inside another, 'shells', 'where': the middle of the first crossing in the world, 'notes'}.
    It looks at the triangles that Blender draws and that the .glb and .stl hold. Crossings between shells are how hair, buttons and handles are built and slicers merge them; inside one skin they break bakes, cloth and prints."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg); me = ev.to_mesh(); V, cuts = _cuts(me); bm = bmesh.new(); bm.from_mesh(me); was = bm.faces.layers.int.new('was')
    for i, f in enumerate(bm.faces): f[was] = i
    _without_ink(bm, [s.material for s in ev.material_slots]); ev.to_mesh_clear(); out = {'inside': 0, 'other': 0, 'between': 0, 'flat': 0, 'double': 0, 'inverted': 0, 'shells': 0, 'where': None}; notes = []
    if len(bm.faces):
        c = [v.co for v in bm.verts]; lo, hi = [min(p[i] for p in c) for i in range(3)], [max(p[i] for p in c) for i in range(3)]; mid = (Vector(lo) + Vector(hi)) / 2; k = 1000 / max((Vector(hi) - Vector(lo)).length, 1e-12)
        bm.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-mid))                                     # at a fixed size, so that the tolerances mean the same on a ring and on a ship
        bm.faces.ensure_lookup_table(); same = {}
        for f in bm.faces: same.setdefault(tuple(sorted(tuple(round(x, 2) + 0.0 for x in v.co) for v in f.verts)), []).append(f)
        twice = [f for fs in same.values() for f in fs[1:]]; out['double'] = len(twice); bmesh.ops.delete(bm, geom=twice, context='FACES')      # a weld would swallow them unseen
        stay = np.zeros(1 + max(of.max() for _, of in cuts), bool); stay[[f[was] for f in bm.faces]] = True; bm.free(); V = (V - np.array(mid)) * k; cuts = [(T[stay[of]], of[stay[of]]) for T, of in cuts]      # without the outline and the copies
        bm = _sheet(V, *cuts[0]); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-3); bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:]); bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.faces.ensure_lookup_table(); bm.faces.index_update(); bm.normal_update(); shells = face_islands(bm); of = {f.index: i for i, fs in enumerate(shells) for f in fs}; out['shells'] = len(shells)
        tree = BVHTree.FromBMesh(bm, epsilon=1e-6); inside, between, flat = set(), set(), set()
        for i, j in {tuple(sorted(p)) for p in tree.overlap(tree)}:
            a, b = bm.faces[i], bm.faces[j]
            if a.normal.length < .5 or b.normal.length < .5: continue
            (inside if of[i] == of[j] else between).update((i, j))
        for f in bm.faces:                                  # the crossing test is blind to faces in one plane
            m = f.calc_center_median()
            for _, n, j, _ in tree.find_nearest_range(m, 1e-3):
                g = bm.faces[j]
                if j != f.index and abs(n.dot(f.normal)) > .9999 and not set(f.verts) & set(g.verts): flat.add(f.index); break
        out['inside'], out['between'], out['flat'] = len(inside), len(between), len(flat); first_ = next(iter(sorted(inside) or sorted(flat) or sorted(between)), None); away = None
        if first_ is not None: out['where'] = tuple(round(x, 4) for x in obj.matrix_world @ (bm.faces[first_].calc_center_median() / k + mid))
        for T, of_ in cuts[1:] if not inside else ():
            way = _sheet(V, T, of_); bmesh.ops.remove_doubles(way, verts=way.verts[:], dist=1e-3); hit = _through(way); out['other'] = max(out['other'], len(hit))
            if hit and not away: away = tuple(round(x, 4) for x in obj.matrix_world @ (hit[0].calc_center_median() / k + mid))
            way.free()
        if away and not flat: out['where'] = away
        solid = None
        for i, fs in enumerate(shells):
            if any(f.index in inside for f in fs) or any(not e.is_manifold for f in fs for e in f.edges): continue        # a skin that crosses itself has no clear inside
            if sum(f.verts[0].co.dot(f.verts[1].co.cross(f.verts[2].co)) for f in fs) >= 0: continue
            solid = solid or _solid(shells)
            if not _around(solid, i): out['inverted'] += 1                 # facing inward is right for the inner wall of a hollow
    else: away = None
    bm.free(); at = lambda p: f' (first at {", ".join(f"{x:.3g}" for x in p)})' if p else ''; spot = at(out['where'])
    if out['inside']: notes.append(must(f'{out["inside"]} triangles pass through the same skin{spot}', 'Pull the folds apart, or fuse them (build.fuse) and lay quads over the result: bakes, cloth and slicers all go wrong there'))
    if out['other']: notes.append(should(f'{out["other"]} triangles pass through the same skin{at(away)} once the bent faces are cut by Ctrl+T, by Blender\'s own FBX export (File > Export) or by a program that reads quads; as Blender draws them, and as motion.export_fbx and export.prop write them, none does', 'mesh_check.as_drawn(obj) fixes the cut that is drawn, for every file. Ctrl+T may choose the other one'))
    if out['double'] or out['flat']: notes.append(must(f'{out["double"] + out["flat"]} faces lie exactly on top of others' + ('' if out['inside'] or not out['flat'] else spot), 'Delete the copies, or move one part off by a hair: two faces in one place flicker'))
    if out['inverted']: notes.append(must(f'{out["inverted"]} closed shell{"s" * (out["inverted"] > 1)} facing inward and not inside another', 'Recalculate normals outside, shell by shell'))
    if out['between']: notes.append(note(f'{out["between"]} faces cross into another shell', 'Fine for a picture, a game and most slicers, which merge them; for resin and for glass join them with a boolean union'))
    finding.done(notes, obj.name, 'mesh_check.self_hits', quiet, f'{obj.name}: the skin never crosses itself')
    out['notes'] = notes; return out


WALLS = {'filament': .0012, 'resin': .0006, 'nylon powder': .001, 'binder jet': .003}      # metres, the advised wall; services and printer makers disagree by a factor of two


def crossing(me):
    """The numbers of the faces of a mesh that pass through another face of the same connected skin, in one of the ways that they are cut into triangles for a file.
    Without the welding of self_hits(): for a mesh fresh from a remesher."""
    V, cuts = _cuts(me); V = V * 1000 / max(1e-12, abs(V).max() if len(V) else 1); out = set()
    for T, of in cuts: bm = _sheet(V, T, of); was = bm.faces.layers.int['was']; out |= {f[was] for f in _through(bm)}; bm.free()
    return out


def _agree(me):
    """Let every quad begin at a corner from which Blender's triangulate operator cuts it, so that the drawn cut, Blender's own FBX export and a reader of quads take the same diagonal. No point moves; UV maps and the
    rest of what the corners carry turn along. The cure for a thin wall whose two sides are cut against each other."""
    import numpy as np
    V, cuts = _cuts(me)
    if len(cuts) < 2: return
    T, of = cuts[1]; start, many = _of(me.polygons, 'loop_start', np.int32), _of(me.polygons, 'loop_total', np.int32); at = _of(me.loops, 'vertex_index', np.int32); both = np.bincount(of, (T == at[start][of][:, None]).any(1), len(many))
    turn = start[(many == 4) & (both < 2)][:, None]; to = np.arange(len(at)); to[turn + np.arange(4)] = turn + np.array([1, 2, 3, 0])
    for a in ('vertex_index', 'edge_index'): me.loops.foreach_set(a, _of(me.loops, a, np.int32)[to])
    for a in me.attributes:
        if a.domain != 'CORNER' or a.name.startswith('.corner') or not len(a.data): continue
        key = next(k for k in ('value', 'vector', 'color') if hasattr(a.data[0], k)); x = getattr(a.data[0], key); wide = len(x) if hasattr(x, '__len__') else 1
        kind = {'BOOLEAN': bool, 'INT': np.int32, 'INT8': np.int32, 'INT16_2D': np.int32, 'INT32_2D': np.int32}.get(a.data_type, np.float32); a.data.foreach_set(key, _of(a.data, key, kind, wide)[to].ravel())
    me.update()


def untangle(me):
    """Pull apart the places where a mesh passes through itself, which a grid laid over a tight fold often does. When only the way in which its quads are cut is to blame, they are turned to agree and no
    point moves. Else the points there are drawn towards their neighbours, in a circle that widens as long as it does not help: the shape gives way a little and only there; open rims stay. A mesh that
    would lose more than a twentieth of its skin by that is left as it was. Returns how many faces still cross."""
    bad = crossing(me)
    if not bad: return 0
    whole = sum(p.area for p in me.polygons); V, cuts = _cuts(me)
    if len(cuts) > 1:
        bm = _sheet(V * 1000 / abs(V).max(), *cuts[1]); only = not _through(bm); bm.free()
        if only: _agree(me); bad = crossing(me)
        if not bad: return 0
    first = [v.co.copy() for v in me.vertices]; best = (len(bad), first); near = [[] for _ in me.vertices]
    for e in me.edges: a, b = e.vertices; near[a].append(b); near[b].append(a)
    held = {}
    for p in me.polygons:
        for k in p.edge_keys: held[k] = held.get(k, 0) + 1
    rim = {i for k, n in held.items() if n == 1 for i in k}
    for turn in range(24):
        points = {i for f in bad for i in me.polygons[f].vertices}
        for _ in range(turn // 3): points |= {j for i in points for j in near[i]}
        for _ in range(2):
            to = {i: sum((me.vertices[j].co for j in near[i]), Vector()) / len(near[i]) for i in points - rim if near[i]}
            for i, p in to.items(): me.vertices[i].co = me.vertices[i].co.lerp(p, .5)
        me.update(); bad = crossing(me)
        if len(bad) < best[0]: best = (len(bad), [v.co.copy() for v in me.vertices])
        if not bad: break
    me.vertices.foreach_set('co', [x for p in best[1] for x in p]); me.update()
    if sum(p.area for p in me.polygons) < .95 * whole: me.vertices.foreach_set('co', [x for p in first for x in p]); me.update(); return len(crossing(me))
    return best[0]


LEVEL = math.cos(math.radians(15))                          # two sides that lean together by less are a wall; by more, the last of a sharp edge, which every roof, cone and blade has


def _thin(bm, tree, wall, most=3000):
    """The places on a wall thinner than `wall`, each a dictionary: 'area' of its skin, 'level' the part of it whose two sides are nearly parallel, 'wall' at its thinnest, 'at'. At least one point of every face is
    asked, and more of the large ones, so that a small pin on a large body is not passed over. Two things must say so: the ray straight inward, and
    the largest ball that fits inside there. A ray alone is fooled by slopes, a ball alone by every edge."""
    import random
    r = random.Random(1); faces = [f for f in bm.faces if f.calc_area() > 0]; whole = sum(f.calc_area() for f in faces) or 1; eps = 1e-6 * max(1e-9, max((v.co.length for v in bm.verts), default=1)); hit_ = {}
    def spot(f, middle):
        if middle: return f.calc_center_median()
        k = r.randrange(1, len(f.verts) - 1); a, b = r.random(), r.random(); p, q, s = f.verts[0].co, f.verts[k].co, f.verts[k + 1].co
        if a + b > 1: a, b = 1 - a, 1 - b
        return p + (q - p) * a + (s - p) * b
    for f in faces:
        times = 1 + min(200, int(most * f.calc_area() / whole)); got = []
        for t in range(times):
            p = spot(f, t == 0); hit = tree.ray_cast(p - f.normal * eps, -f.normal)
            if hit[0] is None or hit[3] >= wall * .98 or f.normal.dot(hit[1]) > -.5: continue                  # the wall behind must face away: at a sharp edge it stands across
            ball = hit[3] / 2; near = tree.find_nearest(p - f.normal * ball)
            if near[0] is not None and near[3] > ball * .7: got.append((hit[3], p, f.normal.dot(hit[1]) < -LEVEL))
        if got: d, p, _ = min(got, key=lambda g: g[0]); a = f.calc_area() / times; hit_[f] = (a * len(got), d, p, a * sum(g[2] for g in got))
    out = []
    while hit_:                                             # thin faces that touch are one place
        todo, place = [next(iter(hit_))], []; place.append(hit_.pop(todo[0]))
        while todo:
            for v in todo.pop().verts:
                for g in v.link_faces:
                    if g in hit_: place.append(hit_.pop(g)); todo.append(g)
        d, p = min((x[1:3] for x in place), key=lambda x: x[0]); out.append({'area': sum(x[0] for x in place), 'wall': d, 'at': p, 'level': sum(x[3] for x in place)})
    return sorted(out, key=lambda x: (-x['level'], -x['area']))


def printable(obj, wall=0.0012, overhang=45, quiet=False):
    """What a slicer will refuse or print badly, for one object with its modifiers applied in thought. wall: thinnest wall in metres
    (0.0012 is safe for filament at a 0.4 mm nozzle, 0.0006 for resin), or a name from WALLS ('resin'). overhang: degrees from vertical that print without support (45 is
    the usual limit). It looks at every face, and for faces that cross each other: some 20 seconds for 200,000 faces. Returns notes."""
    if isinstance(wall, str):
        if wall not in WALLS: raise ValueError(f'wall is a thickness in metres or one of {", ".join(WALLS)}, not {wall!r}')
        wall = WALLS[wall]
    dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg); me = ev.to_mesh(); M = obj.matrix_world
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(M); bm.normal_update(); notes = []; hits = self_hits(obj, quiet=True)
    hole = sum(1 for e in bm.edges if not e.is_manifold)
    if hole:
        left = _closed_up(bm, _span(bm) * 1e-5); rim = {v for e in bm.edges if e.is_boundary for v in e.verts}; split = len({v for pair in left.merge.items() for v in pair} & rim); still = len(left.edge); left.free(); cure = 'Fill the holes; fuse separate parts with a union'
        if split:
            own = bmesh.new(); own.from_mesh(obj.data); mine = merge_map(own, _span(own) * 1e-5)[0]; own.free()
            cure = f'{split} points of the open edges lie on each other, as at texture seams: ' + ('merge by distance first (intake.clean does)' if mine else 'a modifier leaves them so: turn on its merge, or put a Weld last') + (f', then fill the holes: {still} edges stay open' if still else ', then look again')
        notes.append(must(f'{hole} edges are open or shared by more than two faces: a print needs one closed skin', cure))
    parts = face_islands(bm)
    if len(parts) > 1: notes.append(note(f'{len(parts)} separate shells' + (' that cross each other' if hits['between'] else ' that do not cross'), 'Filament slicers merge shells that cross; join them with a boolean union for resin and powder' if hits['between'] else 'What floats free prints as a loose piece, and a sealed hollow keeps its resin or powder unless it has a drain hole of 3.5 mm'))
    notes += [n for n in hits['notes'] if n.severity == 'must fix' and 'facing inward' not in n]
    if not hole:
        if hits['inverted']: notes.append(must('the mesh is inside out' if len(parts) == 1 else f'{hits["inverted"]} of {len(parts)} shells are inside out', 'recalculate normals outside'))
        else:
            places = _thin(bm, BVHTree.FromBMesh(bm), wall); thin = [t for t in places if t['level'] > .5 * wall ** 2]      # less is the last grain of a tip
            keen = [t for t in places if t not in thin and t['area'] > 4 * wall ** 2]
            if thin:
                t = thin[0]; worst = min(x['wall'] for x in thin); at = t['at']; area = sum(x['level'] for x in thin)
                notes.append((must if t['level'] > 4 * wall ** 2 else should)(f'{area * 1e6:.3g} mm² of its skin sit on a wall thinner than {wall * 1000:g} mm, in {len(thin)} place{"s" * (len(thin) > 1)}: down to about {worst * 1000:.2g} mm, the largest place at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})', 'thicken it, it will not print or will snap'))
            if keen:
                at = keen[0]['at']; notes.append(note(f'it thins out to a sharp edge or tip in {len(keen)} place{"s" * (len(keen) > 1)}, thinner than {wall * 1000:g} mm at the very end, the largest place at ({at.x:.3g}, {at.y:.3g}, {at.z:.3g})', 'The printer rounds it off; bevel it where the edge has to hold'))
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


def _span(bm):
    """The largest side of the mesh in its own measure: distances between its points are judged by this, whatever the scale of the object and the modifiers."""
    return max((max(c) - min(c) for c in zip(*(v.co for v in bm.verts))), default=0) or 1


def merge_map(bm, dist):
    """({point: the point it would merge into}, the set of card faces, points left apart) for a merge by distance that does no harm.

    Two faces on the same places that point opposite ways are a card made to be seen from both sides where only one side of a face
    is drawn; welding their points removes one of the two, so their points are left out. Two faces on the same places that point
    the same way are plain duplicates and are merged. Which side an edge is wound decides this; nothing is ray-cast, so an open
    sheet, a curtain or a roof of one layer is never taken for a fault.

    Separate parts that touch (a rafter on a roof, a sill in a wall) have points on each other too. Welding those joins the parts
    along an edge that three or more faces share, which bevels, booleans and slicers cannot work with, so they are left apart and
    counted."""
    return _doubles(bm, dist)[:3]


def _doubles(bm, dist):
    """What merge_map gives, and as a fourth the groups of faces that lie on each other and point the same way."""
    tm = bmesh.ops.find_doubles(bm, verts=bm.verts, dist=dist)['targetmap']
    if not tm: return {}, set(), 0, []
    at = lambda v: tm.get(v, v); by = {}; ends = {v for pair in tm.items() for v in pair}      # a set: looked up for every corner, a list would take minutes on a textured model
    for f in bm.faces:
        if any(v in ends for v in f.verts): by.setdefault(frozenset(at(v) for v in f.verts), []).append(f)
    cards = set(); twins = []
    for key, fs in by.items():
        if len(fs) > 1 and len(key) == len(fs[0].verts):
            for side in ([f for f in fs if f.normal.dot(fs[0].normal) >= 0], [f for f in fs if f.normal.dot(fs[0].normal) < 0]):
                if len(side) > 1: twins.append(side)
            for f in fs:
                if any(f.normal.dot(g.normal) < 0 for g in fs if g is not f): cards.add(f)
    keep = {v for f in cards for v in f.verts}
    lots = {}; merge = {}; apart = 0                        # by place: which of its points the others go to must not decide who merges
    for a, b in tm.items(): lots.setdefault(b, [b]).append(a)
    for lot in lots.values():
        lot = [v for v in lot if v not in keep]
        for v in lot[1:]: merge[v] = lot[0]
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
    return merge, cards, apart, twins


def _joined(bm, merge, cards):
    """(a copy of the mesh with those points merged, the faces of the copy that are cards)"""
    bm.verts.index_update(); bm.faces.index_update(); numbers = {f.index for f in cards}; mb = bm.copy(); mb.verts.ensure_lookup_table(); mb.faces.ensure_lookup_table(); there = {mb.faces[i] for i in numbers}
    bmesh.ops.weld_verts(mb, targetmap={mb.verts[a.index]: mb.verts[b.index] for a, b in merge.items()}); mb.normal_update(); return mb, there


class _closed_up:
    """A mesh with its seams closed. merge, cards, apart: from merge_map(). skin: the mesh with those points merged (the mesh itself if there are none), there: its
    faces that are cards. edge: its open edges, met: those where the skin goes on all the same, each with its place (see _met). twins: groups of faces that lie on each other and
    point the same way, double: how many of them are too many. Free it when done."""
    def __init__(self, bm, dist):
        self.bm = bm; self.merge, self.cards, self.apart, self.twins = _doubles(bm, dist); self.double = sum(len(t) - 1 for t in self.twins)
        self.skin, self.there = _joined(bm, self.merge, self.cards) if self.merge else (bm, self.cards)
        rim = [e for e in self.skin.edges if e.is_boundary]; self.met = _met(self.skin, rim, self.there, dist) if self.apart or self.there else {}; self.edge = [e for e in rim if e not in self.met]

    def pieces(self):
        """The connected pieces of the skin, each as a list of faces. What meets at an open edge is one piece. Cards are left out: the wall that two bricks share would be pieces of its own."""
        at = {}; parts = [p for p in face_islands(self.skin) if not all(f in self.there for f in p)]; up = list(range(len(parts))); out = {}
        def top(k):
            while up[k] != k: k = up[k]
            return k
        for k, p in enumerate(parts):
            for f in p if self.met else ():
                for e in f.edges:
                    if e in self.met: up[top(k)] = top(at.setdefault(self.met[e], k))
        for k, p in enumerate(parts): out.setdefault(top(k), []).extend(p)
        return list(out.values())

    def free(self):
        if self.skin is not self.bm: self.skin.free()


def _met(bm, edges, cards, dist):
    """The open edges that lie on another open edge that runs the other way, as the two sides of one skin do: the skin goes on there, though its points were left
    apart because it touches itself or another part at that place. The two sides of a card do not close each other (they are open on purpose), and a leaf that
    sits on a rim does not close it. The shared wall of two bricks looks like a card too, but there the skin goes on from most of its edges."""
    at = bmesh.ops.find_doubles(bm, verts=bm.verts if cards else list({v for e in edges for v in e.verts}), dist=dist)['targetmap']; by = {}; out = set(); way = {}          # {edge: its place}
    whole = {frozenset(at.get(v, v) for v in e.verts) for e in bm.edges if len(e.link_faces) == 2} if cards else ()
    for e in edges: l = e.link_loops[0]; way[e] = at.get(l.vert, l.vert), at.get(l.link_loop_next.vert, l.link_loop_next.vert)
    rims = {way[e] for e in edges if e.link_faces[0] not in cards}; goes = {}
    for e in edges:
        f = e.link_faces[0]
        if f in cards: goes.setdefault(f, []).append(way[e][::-1] in rims or frozenset(way[e]) in whole)
    walls = {f for f, on in goes.items() if 2 * sum(on) > len(on)}
    def free(f): return sum(1 for e in f.edges if e in way and way[e][::-1] not in by and frozenset(way[e]) not in whole)
    def place(e): f = e.link_faces[0]; return free(f), tuple(round(x / dist) for x in f.calc_center_median()), f.calc_area()
    for e in edges:
        f = e.link_faces[0]
        if f not in cards or f in walls: by.setdefault(way[e], ([], []))[f in cards].append(e)
    for es in by.values():                                  # where more edges run one way than the other: first the face that hangs free with the fewest edges (a side, not a fin), then by place, never by order in the mesh
        for x in es:
            if len(x) > 1: x.sort(key=place)
    for (a, b), (plain, card) in by.items():
        if frozenset((a, b)) in whole: out.update(card)
        there, back = by.get((b, a), ((), ())); n = min(len(card), len(there)); m = min(len(plain), len(back)); out.update(card[:n]); out.update(plain[:m + min(len(plain) - m, len(there) - n)])
    return {e: frozenset(way[e]) for e in out}


def _seams(me, bm, merge, twins, turned):
    """How many of the points to merge were split for a reason: a file format with one texture place and one normal per point writes a point twice where two
    differ. Points in one place that agree in both are plain doubles, and so is one without a face, or one of a face that lies on another (twins). turned: for
    each face where its normals start in the mesh, if it has normals of its own."""
    maps = list(bm.loops.layers.uv.values()); turn = me.corner_normals if turned else (); laid = {v for t in twins for f in t for v in f.verts}; lots = {}; out = 0
    def marks(v): return [{(round(l[k].uv.x, 5), round(l[k].uv.y, 5)) for l in v.link_loops} for k in maps]
    def ways(v): return [turn[turned[l.face] + l.face.loops[:].index(l)].vector for l in v.link_loops] if turned else []
    def alike(a, b): return all(p & q for p, q in zip(a[0], b[0])) and (not turned or any(x.dot(y) > .9999 for x in a[1] for y in b[1]))
    for a, b in merge.items(): lots.setdefault(b, [b]).append(a)
    for lot in lots.values():
        kinds = []                                          # points that agree, directly or through a third
        for v in lot:
            if not v.link_faces or v in laid: continue
            mine = [[(marks(v), ways(v))]]
            for k in kinds[:]:
                if any(alike(mine[0][0], x) for x in k): kinds.remove(k); mine.append(k)
            kinds.append(sum(mine, []))
        out += max(0, len(kinds) - 1)
    return out


def face_islands(bm, same=None):
    """The connected pieces, each as a list of faces. same(f, g): whether two neighbours may be in one piece (default: always). In the
    order of the faces, so that two runs say the same."""
    left, out = set(bm.faces), []
    for first in bm.faces:
        if first not in left: continue
        left.discard(first); stack, part = [first], []
        while stack:
            f = stack.pop(); part.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in left and (same is None or same(f, g)): left.discard(g); stack.append(g)
        out.append(part)
    return out


def _curved(v, degrees=12):
    n = [f.normal for f in v.link_faces if f.normal.length > 0]
    return any(a.angle(b) > math.radians(degrees) for i, a in enumerate(n) for b in n[i + 1:])


# ------------------------------------------------------------------ a light mesh after retopology (asked for, not part of check())
CORNER = 80          # degrees between two faces from which a normal map cannot carry the turn across a smooth edge
CREASE = 50          # degrees from which an edge is a crease, for a pole that sits on it
RIM = .04            # a strip between two sharp turns narrower than this share of the size is the edge of a thin wall (a hem, a solidified sheet)
JOINTS = ('forearm', 'lowerarm', 'shin', 'calf', 'lowerleg', 'leg', 'hand', 'foot')      # the bones whose head is a joint that bends: elbow, knee, wrist, ankle


def _rendered_mesh(o):
    """The mesh of o as rendered, in its own space (modifiers applied, no scale)."""
    o.update_tag(); o.data.update_tag(); bpy.context.view_layer.update()        # a mesh whose points a script has just moved is otherwise read as it was
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); return bpy.data.meshes.new_from_object(ev, depsgraph=bpy.context.evaluated_depsgraph_get())


def _bone_word(name):
    """A bone's name without what says which rig or which side it is from: 'J_Bip_L_UpperArm', 'mixamorig:LeftArm', 'upperarm_l' -> 'upperarm', 'arm', 'upperarm'."""
    n = re.sub(r'^(def|mch|org)[-_]|^mixamorig\w*:|^j_bip_[lrc]_|^bip0?1[ _]([lr][ _])?|^[lr][ _.-]', '', name.lower())
    return re.sub(r'left|right|[._-][lr](?![a-z])|[\s._-]|\d+', '', n)


def _on_rim(e, size, side):
    """Is a hard edge one side of a narrow strip whose other side is as hard: the rim round a thin wall (a hem, a solidified sheet, a board)?
    Narrow: under 4 % of the size, or under four of the object's own edges (`side`, the median) and a quarter of the size."""
    limit = min(.25 * size, max(RIM * size, 4 * side))
    for f in e.link_faces:
        if len(f.verts) != 4: continue
        across = next(x for x in f.edges if not set(x.verts) & set(e.verts))
        if len(across.link_faces) == 2 and across.calc_face_angle(0) >= math.radians(45):
            a, b = e.verts; d = (b.co - a.co).normalized()
            if max(((v.co - a.co) - d * (v.co - a.co).dot(d)).length for v in across.verts) < limit: return True
    return False


def _side(bm):
    L = sorted(e.calc_length() for e in bm.edges); return L[len(L) // 2] if L else 0


def corners(obj, angle=CORNER, quiet=False):
    """Hard right angles on a low mesh that is meant for a normal map: smooth-shaded edges that turn by `angle` degrees or more with nothing
    to split them (not marked sharp). A normal map cannot carry such a turn: it bakes as a smear. Round the rim of a thin wall (a garment, a
    board, a solidified sheet) it may be meant, and geometry cannot tell: there it is a note. Returns the findings."""
    me = _rendered_mesh(obj); bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.transform(obj.matrix_world.to_3x3().to_4x4()); bm.normal_update()
    size = max((max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3)), default=0) or 1
    turns = [e for e in bm.edges if len(e.link_faces) == 2 and e.smooth and all(f.smooth for f in e.link_faces) and e.calc_face_angle(0) >= math.radians(angle - .5)]
    side = _side(bm); rims = [e for e in turns if _on_rim(e, size, side)]; out = set(rims); hard = [e for e in turns if e not in out]
    long = sum(e.calc_length() for e in hard) / size; round_ = sum(e.calc_length() for e in rims) / size; bm.free(); N = []
    if round_ > .3: N.append(note(f'{len(rims)} smooth edges round the rim of something thin on {obj.name} turn by {angle} degrees or more: a normal map smears there too', 'Leave a hem that is not looked at closely; else bevel it, or mark it sharp and cut the unwrap there'))
    if long > .3: N.append(should(f'{len(hard)} smooth edges of {obj.name} turn by {angle} degrees or more, {long:.1f} times its size in length: a normal map smears there', 'Add a small bevel loop along them, or mark them sharp and cut the unwrap there (uv_bake.seams_by_angle)'))
    return finding.done(N, obj.name, 'mesh_check.corners', quiet, f'{obj.name}: no hard corner across a smooth edge')


def middle(obj, mirrored=None, quiet=False):
    """Is the middle line of a mirrored mesh open? Open edges that run along the object's own X plane with a twin on the other side of it, as
    left when a mirror was applied without merging, clipping was off while the centre was smoothed, or the halves were never welded. A border
    that looks at the plane and has its twin across it belongs to the seam however far off it is; one that crosses the plane, when it is a slit.
    mirrored: True to say it is; by default a mesh is taken as mirrored when it has a Mirror modifier on X or its two sides match. Only with
    the modifier or mirrored=True is it a must fix: without, edges that meet there may be the front opening of a coat, and it is a note. Returns the findings."""
    has = any(m.type == 'MIRROR' and m.use_axis[0] and m.show_viewport for m in obj.modifiers)
    me = _rendered_mesh(obj); bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); N = []
    xs = [v.co.x for v in bm.verts]; size = max((max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3)), default=0) or 1; tol = .006 * size
    sure = has or mirrored is True
    if mirrored is None: mirrored = has or (bool(xs) and abs(min(xs) + max(xs)) < .02 * size and _two_sided(bm, size))
    if mirrored:
        rim = _seam(bm, tol)
        mid = [(e.verts[0].co + e.verts[1].co) / 2 for e in rim]
        open_ = [i for i, m in enumerate(mid) if any(j != i and (n - Vector((-m.x, m.y, m.z))).length < tol for j, n in enumerate(mid))]
        if open_:
            gap = 2 * max(abs(mid[i].x) for i in open_)
            if sure: N.append(must(f'the middle line of {obj.name} is open: {len(open_)} edges with no face on one side, up to {gap * 1000:.2f} mm apart across the mirror plane', 'Turn on Clipping and Merge on the Mirror before smoothing, or weld: retopo.finish does it'))
            else: N.append(note(f'the middle line of {obj.name} is open: {len(open_)} edges with no face on one side, up to {gap * 1000:.2f} mm apart across the mirror plane', 'A front opening is meant to be so; the seam of a mirrored mesh is not: ask with mirrored=True'))
    bm.free()
    return finding.done(N, obj.name, 'mesh_check.middle', quiet, f'{obj.name}: the middle line is closed')


def _seam(bm, tol):
    """The open edges that run along the X plane and belong to the middle: within `tol` of it; or further off, looking at it (the face beside
    the edge lies on the far side), on a border that stays on one side of the plane or crosses it as a slit does."""
    left = {e for e in bm.edges if e.is_boundary}; out = []
    while left:
        loop = [left.pop()]
        for e in loop:
            for v in e.verts:
                for f in v.link_edges:
                    if f in left: left.remove(f); loop.append(f)
        V = [v.co for e in loop for v in e.verts]; xs = [p.x for p in V]
        extent = max(max(p[i] for p in V) - min(p[i] for p in V) for i in (1, 2))
        may = min(xs) > -tol or max(xs) < tol or max(map(abs, xs)) < .1 * extent
        for e in loop:
            a, b = (v.co for v in e.verts)
            if abs(a.x - b.x) >= .3 * e.calc_length(): continue
            m = (a + b) / 2; d = e.link_faces[0].calc_center_median() - m
            if abs(a.x) < tol and abs(b.x) < tol or may and d.x * (1 if m.x > 0 else -1) > .5 * d.length: out.append(e)
    return out


def _two_sided(bm, size):
    from mathutils.kdtree import KDTree
    bm.verts.ensure_lookup_table(); k = KDTree(len(bm.verts))
    for i, v in enumerate(bm.verts): k.insert(v.co, i)
    k.balance(); some = [bm.verts[i] for i in range(0, len(bm.verts), max(1, len(bm.verts) // 400))]
    return sum(k.find(Vector((-v.co.x, v.co.y, v.co.z)))[2] < .005 * size for v in some) > .95 * len(some)


def _joint_points(rig):
    """World points of the joints that bend, where the rig has them in its pose, read from the names of the bones (this kit's, Rigify's,
    Mixamo's, Unreal's, VRM's)."""
    bpy.context.view_layer.update()
    return [(_bone_word(p.name), rig.matrix_world @ p.head) for p in rig.pose.bones if p.parent and _bone_word(p.name) in JOINTS and not _second_half(p)]


def _second_half(bone):
    """Rigify cuts a limb bone in two (forearm.L, forearm.L.001): the head of the second is the middle of the limb, not a joint."""
    def side(name): return re.sub(r'\.\d+$', '', name.lower())
    return bool(bone.parent) and side(bone.parent.name) == side(bone.name)


def _unfound(joints):
    """Which of the eight joints a person has were not found, said."""
    out = []
    for kind, words in (('elbow', ('forearm', 'lowerarm')), ('knee', ('shin', 'calf', 'lowerleg', 'leg')), ('wrist', ('hand',)), ('ankle', ('foot',))):
        n = sum(w in words for w, _ in joints)
        if n < 2: out.append(f'{"one " if n else ""}{kind}{"" if n else "s"}')
    return out


def topology(obj, rig=None, quiet=False):
    """All quads, and where the poles sit (points inside the surface where the number of edges is not four). For a mesh after retopology.
    rig: an armature, to name poles of five and more at an elbow, knee, wrist or ankle. Returns {'faces', 'triangles', 'ngons', 'poles':
    {edges: count}, 'on crease', 'on joint', 'notes'}."""
    me = _rendered_mesh(obj); bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); M = obj.matrix_world; N = []
    tri = sum(len(f.verts) == 3 for f in bm.faces); many = [f for f in bm.faces if len(f.verts) > 4]; ngon = len(many); faces = len(bm.faces); bm.normal_update()
    flat = sum(max(abs((v.co - f.calc_center_median()).dot(f.normal)) for v in f.verts) < 1e-3 * math.sqrt(f.calc_area()) for f in many)      # a flat cap is allowed, and only said
    crease = bm.edges.layers.float.get('crease_edge')
    def creased(v): return any(len(e.link_faces) == 2 and (e.calc_face_angle(0) > math.radians(CREASE) or (crease and e[crease] > .3)) for e in v.link_edges)
    size = max((max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3)), default=0) or 1
    side = _side(bm)
    def rimmed(v): return any(len(e.link_faces) == 2 and e.calc_face_angle(0) >= math.radians(CORNER - .5) and _on_rim(e, size, side) for e in v.link_edges)
    poles = [v for v in bm.verts if v.link_faces and not v.is_boundary and len(v.link_edges) != 4 and not rimmed(v)]; by = {}      # the edge round a thin wall counts like an open border
    for v in poles: by[len(v.link_edges)] = by.get(len(v.link_edges), 0) + 1
    big = [v for v in poles if len(v.link_edges) >= 5]; on_crease = [v for v in big if creased(v)]; on_joint = []
    joints = _joint_points(rig) if rig else []
    if rig and not joints: N.append(note(f'no joints known by name in the rig of {obj.name}, so no pole was held against them', 'Name the limb bones as a common rig does: forearm, shin, hand, foot with a side'))
    elif rig and _unfound(joints): N.append(note(f'joints of the rig of {obj.name} not known by name, so no pole was held against them: {", ".join(_unfound(joints))}', 'Name the limb bones as a common rig does, or look at those by eye'))
    if joints:
        P = [M @ v.co for v in bm.verts]
        for _, j in joints:
            r = min((p - j).length for p in P) * 1.3
            on_joint += [v for v in big if (M @ v.co - j).length < r]
    six = sum(c for k, c in by.items() if k >= 6)
    if tri or ngon > flat: N.append(should(f'{obj.name} is not all quads: {tri} triangles and {ngon - flat} curved faces with more than four sides of {faces}', 'Redraw them, or lay the skin again with quads.skin'))
    if flat: N.append(note(f'{obj.name} has {flat} flat faces with more than four sides', 'Fine on a flat, rigid face; cut them into quads where the surface bends'))
    if six: N.append(should(f'{six} points of {obj.name} have six edges or more: they pinch when it bends or is subdivided', 'Move an edge loop so that the point has five at most'))
    if on_crease: N.append(note(f'{len(on_crease)} poles of five or more on {obj.name} sit on a crease', 'Move them to a flat place: the cheekbone, the temple, the side'))
    if on_joint: N.append(should(f'{len(set(on_joint))} poles of five or more on {obj.name} sit on an elbow, knee, wrist or ankle: they fold badly there', 'Move them away from the joint, up or down the limb'))
    bm.free()
    said = f'{obj.name}: {faces:,} faces, all quads, {len(poles)} poles' if not (tri or ngon) else f'{obj.name}: {len(poles)} poles'
    finding.done(N, obj.name, 'mesh_check.topology', quiet, said)
    return {'faces': faces, 'triangles': tri, 'ngons': ngon, 'poles': by, 'on crease': len(on_crease), 'on joint': len(set(on_joint)), 'notes': N}


def _plain(obj):
    """What check() says of open edges, turned faces, doubled faces and faces that point inward: a skin can hold none of them unnoticed."""
    rows = check([obj], quiet=True, hero=False, hidden=True)[0]
    words = ('open edges', 'point opposite ways', 'inward', 'inside out', 'on another face', 'shared by more than two', 'points on top')
    return [f for f in (rows[0][2] if rows else []) if any(w in f.seen for w in words)]


def retopology(obj, rig=None, quiet=False, mirrored=None):
    """A mesh after retopology, all at once: topology, corners, the middle line (mirrored: as for middle()), and from check() the open edges,
    turned, doubled and inward faces. Not for a flat-shaded low-poly prop, whose triangles and poles are its style. Returns the findings."""
    N = _plain(obj) + topology(obj, rig, quiet=True)['notes'] + corners(obj, quiet=True) + middle(obj, mirrored, quiet=True)
    return finding.done(N, obj.name, 'mesh_check.retopology', quiet, f'{obj.name}: sound as a retopology')


if __name__ == '__main__':
    finding.command(check, contact)
