"""Find what turns a cel-shaded picture grey, jagged, faceted or unlit before it is rendered.

    import cel_check
    notes = cel_check.check()                 # [] when the scene is ready; each note names the fault and the cure
    cel_check.tones('picture.png')            # after rendering: how many flat tones the picture really has, and how much is in between
    cel_check.leaving()                       # before a .glb or .fbx: what of the look the file will not hold
    cel_check.gaps()                          # where an outline is wider than the gap it sits in: between fingers, at a collar (check() asks too)

What each fault looks like in the picture is in references/pitfalls.md.
"""
import math, os, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'cel_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should


def _toon(mat):
    """Is this one of the kit's toon materials (lit by the light empty through drivers)?"""
    nt = mat.node_tree if mat else None
    return bool(nt and nt.animation_data and nt.animation_data.drivers)


def _curved_but_flat(me):
    if len(me.polygons) < 60 or sum(p.use_smooth for p in me.polygons) > 0.5 * len(me.polygons): return False
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); a = sorted(e.calc_face_angle(0) for e in bm.edges if len(e.link_faces) == 2); bm.free()
    return bool(a) and math.radians(1) < a[len(a) // 2] < math.radians(30)


def shell_width(obj, stored=False):
    """How far the outline that ink_mesh put in a mesh really stands off the surface: the median distance, in the object's own units, from the
    points of the shell to the nearest face of the skin, once the modifiers have run, or (stored=True) in the mesh as stored, which is what
    a file written without Apply Modifiers holds. None when the mesh holds no such outline."""
    import toon
    return toon._gap(obj, stored)


SAMPLES = 200_000                                            # points a mesh that the gap search looks from; a denser one is looked at from every second, third ... point


def _look(o, depsgraph):
    """The mesh of an object as drawn, in the world: (points, their normals, skin faces, their normals, the material of each, shell faces). The shell is the faces in
    an ink material: the outline, from the modifier or from ink_mesh."""
    import leaving as lv
    ev = o.evaluated_get(depsgraph); me = ev.to_mesh()
    try:
        M = ev.matrix_world; N = M.to_3x3().inverted_safe().transposed()     # a normal under an uneven or mirrored scale
        inked = {i for i, m in enumerate(me.materials) if m and lv.drawn(m) == 'ink'}
        P = [M @ v.co for v in me.vertices]; n = [(N @ v.vector).normalized() for v in me.vertex_normals]
        skin, faces, worn, shell = [], [], [], []
        mats = list(me.materials)
        for p in me.polygons:
            if p.material_index in inked: shell.append(tuple(p.vertices))
            else:
                skin.append(tuple(p.vertices)); faces.append((N @ p.normal).normalized())
                worn.append(mats[p.material_index].name if p.material_index < len(mats) and mats[p.material_index] else None)
        return P, n, skin, faces, worn, shell
    finally: ev.to_mesh_clear()


def _open(tree, p, n, reach):
    """Can anything outside see this point? Rays fan out over the side the surface faces; one that meets nothing within `reach` gets out.
    A point under clothes, or a sole on a floor, sends none out: a line there shows to nobody."""
    a = n.orthogonal().normalized(); b = n.cross(a)
    for up in (8, 35, 65):
        c, s = math.cos(math.radians(up)), math.sin(math.radians(up))
        for k in range(12):
            d = (a * math.cos(k * math.pi / 6) + b * math.sin(k * math.pi / 6)) * c + n * s
            if tree.ray_cast(p, d, reach)[0] is None: return True
    return False


def _pieces(faces):
    """The number of the connected piece that each face belongs to."""
    up = {}
    def root(i):
        while up.setdefault(i, i) != i: up[i] = up[up[i]]; i = up[i]
        return i
    for f in faces:
        for i in f[1:]: up[root(i)] = root(f[0])
    return [root(f[0]) for f in faces]


def _seen():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_render and o.visible_get()]


class _Drawn:
    """The skins of meshes as drawn, in the world, in one tree, and which of their connected pieces are joined."""

    def __init__(self, objs):
        from mathutils.bvhtree import BVHTree
        dg = bpy.context.evaluated_depsgraph_get()
        self.looks = {o: _look(o, dg) for o in dict.fromkeys(objs)}
        co, tris, self.facing, self.owner, self.piece, self.parts, self.wears, self.first = [], [], [], [], [], {}, {}, {}
        for o, (P, _, skin, faces, worn, _) in self.looks.items():
            base = len(co); co += P; self.first[o] = len(tris); tris += [tuple(base + i for i in f) for f in skin]; self.facing += faces; self.owner += [o] * len(skin)
            for f, k, w in zip(skin, _pieces(skin), worn): self.piece.append((o, k)); self.parts.setdefault((o, k), []).append(f); self.wears.setdefault((o, k), w)
        self.everything = BVHTree.FromPolygons(co, tris) if tris else None
        self.trees, self.joined, self.rooted = {}, {}, {}

    def cut(self, a, b):
        """Do the surfaces of two pieces pass through each other?"""
        from mathutils.bvhtree import BVHTree
        if a == b: return False
        if (a, b) not in self.joined:
            for k in (a, b):
                if k not in self.trees: self.trees[k] = BVHTree.FromPolygons(self.looks[k[0]][0], self.parts[k])
            self.joined[a, b] = self.joined[b, a] = bool(self.trees[a].overlap(self.trees[b]))
        return self.joined[a, b]

    def together(self, a, b):
        """Are two pieces joined: they cut each other, or others of their one material lead from one to the other."""
        if a == b: return False
        if self.cut(a, b): return True
        if self.wears[a] is None or self.wears[a] != self.wears[b]: return False
        if a not in self.rooted:
            cluster, edge = {a}, [a]
            while edge:
                here = edge.pop()
                for k in self.parts:
                    if k not in cluster and self.wears[k] == self.wears[a] and self.cut(here, k): cluster.add(k); edge.append(k)
            for k in cluster: self.rooted[k] = cluster
        return b in self.rooted[a]


REST = 'ink_rest'                                           # for a moment: where each point of the stored mesh is, carried through the modifiers


def _room(obj, width, share):
    """For toon.ink(clamp=): at every point of the stored mesh, the share of `width` that the line may keep so as to take no more than
    `share` of the gap in front of it. The gap is measured from the points as drawn, along their normals, to the nearest surface of any
    visible mesh that faces back, past the point's own neighbourhood (its faces and those that share a point with them) and past pieces that are joined to its own.
    Points that nothing outside can see are left alone. A point of the stored mesh takes the least of the points drawn from it (both
    sides of a Mirror, both faces of a thickness)."""
    from mathutils.kdtree import KDTree
    me = obj.data; old = me.attributes.get(REST)
    if old: me.attributes.remove(old)
    me.attributes.new(REST, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for v in me.vertices for c in v.co])
    try:
        bpy.context.view_layer.update(); objs = _seen()
        d = _Drawn(objs if obj in objs else objs + [obj])
        ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); drawn = ev.to_mesh()
        a = drawn.attributes.get(REST)
        from_ = [Vector(x.vector) for x in a.data] if a and a.domain == 'POINT' else [v.co.copy() for v in drawn.vertices]
        ev.to_mesh_clear()
    finally: me.attributes.remove(me.attributes[REST]); me.update()
    left = [1.0] * len(me.vertices)
    P, normals, skin = d.looks[obj][:3]
    if not skin or not me.vertices: return left
    stored = KDTree(len(me.vertices))
    for v in me.vertices: stored.insert(v.co, v.index)
    stored.balance()
    on = {}
    for k, f in enumerate(skin):
        for i in f: on.setdefault(i, []).append(k)
    size = max(abs(x) for x in obj.matrix_world.to_scale()) or 1.0
    far = width * size / share; eps = width * size * 1e-3; start = d.first[obj]
    for i, mine in on.items():
        f = skin[mine[0]]; p = P[i].lerp(sum((P[j] for j in f), Vector()) / len(f), 0.02); n = normals[i]
        ring = set(mine)
        ring |= {k for f_ in list(ring) for j in skin[f_] for k in on[j]}
        side = n.orthogonal().normalized(); other = n.cross(side)
        ways = [(n, 1.0)] + [((n + side * math.cos(k * math.pi / 3) + other * math.sin(k * math.pi / 3)).normalized(), math.sqrt(2)) for k in range(6)]
        for way, lean in ways:                              # straight out, and six ways at 45 degrees: a point on the round of a finger is near the next one aslant
            at, gone = p + n * eps, eps
            for _ in range(8):
                hit = d.everything.ray_cast(at, way, far - gone)
                if hit[0] is None: break
                k = hit[2]
                if (d.owner[k] == obj and k - start in ring) or (d.facing[k].dot(n) > -0.85 and d.together(d.piece[start + mine[0]], d.piece[k])):
                    gone += hit[3] + eps; at = hit[0] + way * eps; continue
                gap = (gone + hit[3]) * lean                # the line grows along the normal: aslant it closes on the surface that much slower
                j = stored.find(from_[i])[1]; held = share * gap / (width * size)
                if held < left[j] and d.facing[k].dot(way) <= -0.5 and _open(d.everything, p + n * min(eps, gap / 2), n, width * size * 30): left[j] = held
                break
    near = [[] for _ in me.vertices]
    for e in me.edges: a_, b_ = e.vertices; near[a_].append(b_); near[b_].append(a_)
    return [min(x, sum(left[j] for j in near[i]) / len(near[i])) if near[i] else x for i, x in enumerate(left)]     # no step in the line: ease into a thin place


def gaps(objs=None, quiet=False):
    """Where an outline is wider than the gap it sits in: between fingers, at a collar, in a fold. The shell then passes through the surface
    across the gap, which turns the gap solid ink and lays a patch on the other side. Measured on the meshes as they are drawn: from each
    point of an outlined object, along its normal, how far the outline reaches, and how far the next surface stands that faces back (of this
    or any other visible mesh: within 60 degrees of head on). Left alone: points that nothing outside can see; two pieces whose surfaces
    cut into each other, which are joined there (an ear in the head); and two pieces of one material that are joined through others of
    it (locks of hair rooted in one cap): the narrow wedge beside a join is not a gap. So a collar that is sunk into the neck anywhere is
    not measured against it, nor are fingers made as separate pieces that all go into one palm. It reads what the viewport shows, so
    a Subdivision set lower there than for the render is measured as the viewport has it.
    objs: the objects whose lines are asked about (all visible meshes). Returns {'places': [{'object', 'other', 'gap', 'width', 'at'}], 'notes'}:
    one note for each object with a place, on its tightest. Lengths in metres, 'at' in the world."""
    from mathutils.bvhtree import BVHTree
    sc = bpy.context.scene; bpy.context.view_layer.update()
    seen = _seen(); asked = [o for o in (list(objs) if objs else seen) if o.type == 'MESH' and (o.modifiers.get('ink') or o.get('ink_mesh'))]
    if not asked: return {'places': [], 'notes': []}
    d = _Drawn(seen + asked)
    if not d.everything: return {'places': [], 'notes': []}
    looks, everything, facing, owner, piece, together, places, notes = d.looks, d.everything, d.facing, d.owner, d.piece, d.together, [], []
    for o in asked:
        P, normals, skin, faces, _, shell = looks[o]
        if not shell or not skin: continue
        own = BVHTree.FromPolygons(P, shell)
        from_ = {}                                          # a point looks from just inside one of its faces: a ray through the very corner of a shell can slip between faces
        for f, n, k in zip(skin, faces, _pieces(skin)):
            mid = sum((P[i] for i in f), Vector()) / len(f)
            for i in f: from_.setdefault(i, (P[i].lerp(mid, 0.02), normals[i], (o, k)))
        samples = list(from_.values()) + [(sum((P[i] for i in f), Vector()) / len(f), n, (o, k)) for f, n, k in zip(skin, faces, _pieces(skin))]
        s = [abs(x) for x in o.matrix_world.to_scale()]
        ink = o.modifiers.get('ink'); most = (abs(ink.thickness) if ink else float(o['ink_mesh']) * float(o.get('ink_mesh_scale', 1.0))) * max(s)
        eps = most * 1e-3; found = []
        for p, n, mine_ in samples[::max(1, len(samples) // SAMPLES)]:
            wide = own.ray_cast(p + n * eps, n, most * 3)[3]
            if wide is None: continue
            wide += eps
            hit = everything.ray_cast(p + n * eps, n, wide)
            if hit[0] is None or facing[hit[2]].dot(n) > -0.5 or hit[3] + eps >= wide * 0.98 or together(mine_, piece[hit[2]]): continue
            if _open(everything, p + n * min(eps, hit[3] / 2), n, wide * 30): found.append((hit[3] + eps, wide, p, owner[hit[2]]))
        mine = []
        for gap, wide, p, other in sorted(found, key=lambda f: f[0]):
            if all((p - x['at']).length > 4 * wide for x in mine): mine.append({'object': o.name, 'other': other.name, 'gap': gap, 'width': wide, 'at': p})
        if not mine: continue
        places += mine; w = mine[0]; more = f', and in {len(mine) - 1} more place{"s" if len(mine) > 2 else ""}' if len(mine) > 1 else ''
        notes.append(should(f'{o.name}: its outline is {w["width"] * 1000:.3g} mm wide where the gap to {"itself" if w["other"] == o.name else w["other"]} is {w["gap"] * 1000:.2g} mm, at ({", ".join(f"{x:.3f}" for x in w["at"])}){more}: '
                            'the line passes through the surface across the gap and fills it with ink', 'toon.ink(obj, width, clamp=0.33), a vertex group that thins the line there, or a wider gap', object=o.name))
    for x in places: x['at'] = tuple(x['at'])
    finding.done(notes, '', 'cel_check.gaps', quiet, 'No outline is wider than the gap it sits in.')
    return {'places': places, 'notes': notes}


def _normal_mapped(mat):
    import leaving as lv
    return any(n.type == 'NORMAL_MAP' for n in lv._graph(mat))


def check(objs=None, quiet=False, json=None, hero=None):
    """The scene and its materials, before the render. hero: True holds the objects to hero() as well; left alone it is every object that says so
    itself (obj['hero'] == 'stylized_toon'); False leaves it out."""
    sc = bpy.context.scene; notes = []; bpy.context.view_layer.update(); r, v = sc.render, sc.view_settings
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = {s.material for o in objs for s in o.material_slots if s.material}
    toon = [m for m in mats if _toon(m)]
    if v.view_transform != 'Standard': notes.append(must(f'the view transform is {v.view_transform}: it greys and shifts every flat colour, so #e2574c on the palette is not #e2574c in the picture', 'Use Standard (toon.setup does)'))
    if v.look not in ('None', ''): notes.append(should(f'the look "{v.look}" changes contrast after the colours were chosen', 'set it to None'))
    if abs(v.exposure) > 0.01 or abs(v.gamma - 1) > 0.01: notes.append(should(f'exposure {v.exposure:+.2f}, gamma {v.gamma:.2f}: flat colours only come out as chosen at exposure 0 and gamma 1'))
    casting = [m.name for m in toon if any(n.bl_idname == 'ShaderNodeShaderToRGB' for n in m.node_tree.nodes)]
    if casting and r.engine == 'CYCLES': notes.append(must(f'{", ".join(casting[:4])} receive cast shadows, which only Eevee can do: in Cycles they render black', 'Render with Eevee, or make them without cast=True', object=", ".join(casting[:4])))
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render and o.data.energy > 0]
    if casting and not suns: notes.append(must(f'{", ".join(casting[:4])} wait for a cast shadow but there is no sun: they come out all in shadow', 'Call toon.light(direction, cast=True)', object=", ".join(casting[:4])))
    if casting and len(suns) > 1: notes.append(should(f'{len(suns)} suns light the cast-shadow materials: shadows double up', 'Keep the one that toon.light made'))
    for m in toon:
        bad = [d for d in m.node_tree.animation_data.drivers if not d.is_valid or any(t.id is None for var in d.driver.variables for t in var.targets)]
        if bad: notes.append(must(f'{m.name} has lost its light: the empty it reads was deleted or renamed, so the whole object is one tone', 'Call toon.light(...) again, then remake the material', object=m.name))
    if r.engine != 'CYCLES' and hasattr(sc, 'eevee') and sc.eevee.taa_render_samples < 8: notes.append(should(f'{sc.eevee.taa_render_samples} samples: lines and tone edges come out jagged', 'Use 16 or more, or supersample=2 in toon.setup'))
    if r.film_transparent and r.image_settings.color_mode != 'RGBA': notes.append(must('the background is transparent but the file keeps no alpha', 'set the colour mode to RGBA (toon.setup(transparent=True) does)'))
    if r.resolution_percentage < 100 and any(o.modifiers.get('ink') or o.get('ink_mesh') for o in objs): notes.append(should(f'the render is at {r.resolution_percentage} %: outlines were measured for the full size and come out {r.resolution_percentage} % as wide in pixels'))
    cam = sc.camera
    for o in objs:
        me = o.data
        mapped = [s.material.name for s in o.material_slots if _toon(s.material) and _normal_mapped(s.material)]
        if mapped:
            ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); got = ev.to_mesh(); bare = not got.uv_layers; ev.to_mesh_clear()
            if bare: notes.append(must(f'{o.name} has no UV map and {mapped[0]} reads a normal map: the picture cannot be placed, and its bends point anywhere', 'Unwrap the mesh (uv_bake.unwrap), or take the normal map off the material', object=o.name))
        if any(_toon(s.material) for s in o.material_slots) and _curved_but_flat(me): notes.append(should(f'{o.name} is flat shaded: every face takes its own tone and the shadow edge turns into steps', 'Shade it smooth (by angle), then round_normals for faces and hair', object=o.name))
        ink = o.modifiers.get('ink'); asked = abs(ink.thickness) if ink else float(o.get('ink_mesh', 0) or 0)
        if not asked: continue
        s = o.matrix_world.to_scale(); big = max(abs(x) for x in s); small = min(abs(x) for x in s)
        if big / max(small, 1e-9) > 1.05: notes.append(should(f'{o.name} is scaled unevenly ({s.x:.2g}, {s.y:.2g}, {s.z:.2g}): its outline is thicker along one axis', 'Apply the scale, then add the line', object=o.name))
        if not ink:
            got, kept, scale = shell_width(o), shell_width(o, stored=True), float(o.get('ink_mesh_scale', 1.0)); mods = ", ".join(m.type.lower() for m in o.modifiers if m.type != "ARMATURE") or "a modifier"
            if got is not None and kept and not 0.8 <= got * scale / kept <= 1.25:
                if abs(scale - 1) < 0.02: notes.append(note(f'{o.name}: the outline in its mesh was asked {asked:.3g} wide and is {got * asked / kept:.3g} once the modifiers have run ({got / kept:.0%}): it was grown from the mesh as stored, and {mods} reshapes it afterwards. A file written without Apply Modifiers holds neither that modifier nor the thinner line: there the line is as asked. For Blender\'s own picture, or a file with the modifier applied, call ink_mesh(obj, width, modifiers=True); or use ink() while the piece stays in Blender', object=o.name))
                else: notes.append(should(f'{o.name}: the outline in its mesh was sized for its modifiers and is now {got * scale / kept:.0%} of the width asked once they have run: the modifiers changed since', 'Call ink_mesh(obj, width, modifiers=True) again', object=o.name))
        if cam:
            import toon as t
            one = t.px(1, o, cam) * 100 / max(r.resolution_percentage, 1); wide = asked * big / max(one, 1e-12)
            if wide > 9: notes.append(should(f'{o.name}: the outline is about {wide:.0f} pixels wide, a sticker edge. 2 to 4 pixels at 1080 lines reads as drawn', 'Take the width from toon.px(3, object)', object=o.name))
            elif wide < 0.6: notes.append(should(f'{o.name}: the outline is about {wide:.1f} pixels wide and will flicker or vanish', 'Take the width from toon.px(2.5, object)', object=o.name))
        if not ink: continue
        after = [m.type for m in list(o.modifiers)[list(o.modifiers).index(ink) + 1:]]
        # a thickness added after the line thickens the line too
        if any(k in after for k in ('ARMATURE', 'MIRROR', 'SOLIDIFY')): notes.append(should(f'{o.name}: the outline comes before {", ".join(a.lower() for a in after)} in the stack', 'Add the line last, so it is grown from the final shape', object=o.name))
    asset = [] if hero is False else objs if hero else [o for o in objs if o.get('hero') == 'stylized_toon']
    if asset: notes += _as_hero(asset, quiet=True)['notes']
    finding.done(notes, '', 'cel_check.check', quiet, 'The cel scene is ready to render.')
    if json: finding.write(json, notes)                     # with the stamp (finding.py)
    return notes


def shade_pieces(obj, lights=12, at=0.02):
    """Into how many patches light and shadow fall on an object, for lamps all round its front and a little above: 2 is one clean edge, as drawn.
    Counts patches of more than a hundredth of the points. Returns the middle value over the lamps."""
    import numpy as np
    me = obj.data; n = len(me.vertices); k = len(me.loops); N = np.empty(k * 3, np.float32); me.corner_normals.foreach_get('vector', N); v = np.empty(k, np.int32); me.loops.foreach_get('vertex_index', v)
    V = np.zeros((n, 3)); np.add.at(V, v, N.reshape(-1, 3)); V = V @ np.array(obj.matrix_world.to_quaternion().to_matrix()).T; V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
    E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2); out = []
    for i in range(lights):
        a = math.radians(-150 + 120 * i / max(1, lights - 1)); L = np.array((math.cos(a), math.sin(a), .5)); lit = V @ (L / np.linalg.norm(L)) > at
        own = np.arange(n); e = E[lit[E[:, 0]] == lit[E[:, 1]]]
        while True:                                         # every point takes the lowest number among its neighbours of the same tone, until nothing changes
            new = own.copy(); low = np.minimum(own[e[:, 0]], own[e[:, 1]]); np.minimum.at(new, e[:, 0], low); np.minimum.at(new, e[:, 1], low); new = new[new]
            if (new == own).all(): break
            own = new
        out.append(int((np.unique(own, return_counts=True)[1] > n / 100).sum()))
    return sorted(out)[len(out) // 2]


def hero(objs, faces=None, quiet=False):
    """The hero mode stylized_toon: every surface in stepped tones, one clean shadow edge on the face, an outline round the parts. objs: all
    parts. faces: the parts that show a face (default: those with the word head or face in the name). That the colour holds no light is for
    material_check.hero(mode='stylized_toon') to say. Returns {'materials', 'lined', 'notes'}."""
    import leaving as lv
    objs = [o for o in objs if o.type == 'MESH']; notes = []; mats = {}
    for o in objs:
        for s in o.material_slots:
            if s.material: mats.setdefault(s.material, []).append(o)
    soft = sorted(m.name for m in mats if lv.drawn(m) not in ('toon', 'unlit', 'glow', 'ink'))
    if soft or not mats: notes.append(must(f'{", ".join(soft[:4]) or "no part"} {"are" if len(soft) > 1 else "is"} shaded softly by the renderer' if soft else 'no part has a material', 'Give it stepped tones: toon.toon(name, colour, picture=...) for a baked colour, toon.toon(name, colour) for a flat one'))
    air = sorted(m.name for m in mats if lv.drawn(m) == 'toon' and float((m.get('cel') or {}).get('soft', 0)) > .2)
    if air: notes.append(should(f'the tones of {", ".join(air[:4])} run into each other', 'soft=0.012 gives a clean step, 0.15 an airbrushed one'))
    lined = [o for o in objs if o.modifiers.get('ink') or o.get('ink_mesh')]
    size = {o: sum(p.area for p in o.data.polygons) * abs(o.matrix_world.determinant()) ** (2 / 3) for o in objs}; whole = sum(size.values()) or 1
    bare = sorted((o for o in objs if o not in lined and size[o] > .1 * whole), key=size.get, reverse=True)
    if not lined: notes.append(must('no part has an outline', 'toon.ink(obj, toon.px(3, obj)) on each part that has an edge to draw'))
    elif bare: notes.append(should(f'large parts without an outline beside parts that have one: {", ".join(o.name for o in bare[:4])}', 'Line them too, or the drawing falls apart into two styles'))
    if faces is None: faces = [o for o in objs if finding.named(o.name, 'head', 'face') and len(o.data.polygons) > 100]
    for o in faces:
        n = shade_pieces(o)
        if n > 3: notes.append(should(f'{o.name}: light and shadow break into {n} patches: nose, sockets and cheeks crumble the shadow edge', 'toon.round_normals(obj): the face is then shaded like an egg, with one edge', object=o.name))
    finding.done(notes, 'hero asset', 'cel_check.hero', quiet, f'hero asset, stylized_toon: {len(mats)} materials in steps, {len(lined)} of {len(objs)} parts outlined')
    return {'materials': sorted(m.name for m in mats), 'lined': [o.name for o in lined], 'notes': notes}


_as_hero = hero                                             # check() has an argument of that name


def leaving(objs=None, quiet=False):
    """What of a cel look an exported .glb or .fbx will not hold. The file carries the mesh, the skin, the shape keys and the clips; the look
    is worked out inside Blender. Returns notes, [] when everything on the objects arrives as it looks. Each note says what arrives instead
    and what to do: rebuild the look in the engine from the colours named, or show the piece as rendered frames. Never bake a toon material.
    The sentences on materials come from leaving.py, the detector material_check and rig_check.gltf_report use too."""
    import leaving as lv
    sc = bpy.context.scene; notes = []
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = sorted({s.material for o in objs for s in o.material_slots if s.material}, key=lambda m: m.name)
    for m in mats:
        if lv.drawn(m) == 'ink': continue                   # said once for each object that carries a line, below
        said = lv.note(m)
        if said: notes.append(said.of(m.name))
    for o in objs:
        keys = bool(o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 1)
        if o.modifiers.get('ink'):
            notes.append(should(f'{o.name}: its outline is a modifier, so it is not in the file' + (', and applying modifiers on export to write it throws the shape keys away' if keys else ' unless modifiers are applied on export')
                         + '. toon.ink_mesh(obj, width) puts the line in the mesh itself' + (', shape keys and all' if keys else '') + '; there it is a one-sided dark shell, a line only where the engine hides back faces', object=o.name))
        reshaping = [m.type.lower() for m in o.modifiers if m.show_render and m.type not in ('ARMATURE', 'SOLIDIFY')]
        scale = float(o.get('ink_mesh_scale', 1.0))
        if abs(scale - 1) >= 0.02: notes.append(note(f'{o.name}: its outline was sized for its modifiers ({", ".join(reshaping) or "none now"}), so in the mesh as stored it is {scale:.0%} of the width asked ({float(o["ink_mesh"]) * scale:.3g} for {float(o["ink_mesh"]):.3g}). A file written without Apply Modifiers holds that wider line; one written with them holds the line asked, and no shape keys. For a file that keeps shape keys, call ink_mesh(obj, width) without modifiers=True', object=o.name))
        if reshaping and (keys or 'ink_mesh' in o): notes.append(should(f'{o.name}: {", ".join(reshaping)} is a modifier, so the file holds the mesh without it' + ('; applying modifiers on export throws the shape keys away' if keys else '') + '. Apply it in Blender first if the engine should get that shape', object=o.name))
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
    if suns: notes.append(lv.light_note(max(o.data.energy for o in suns) * lv.LUX_PER_WATT))
    if any(o.type == 'LIGHT' and o.data.type == 'AREA' and not o.hide_render for o in sc.objects): notes.append(note('area lights are not written to a .glb; a sun, a point or a spot light is, when lights are exported'))
    return finding.done(notes, '', 'cel_check.leaving', quiet, 'Everything on these objects arrives as it looks.')


def tones(path, mask=None, quiet=False):
    """Count the flat tones in a rendered picture. Returns {'tones': [(hex, share)], 'between': share of pixels that belong to no flat tone,
    'notes'}. A cel picture is a few flat tones with thin edges between them: when 'between' passes about a sixth, it has turned into soft 3D."""
    import numpy as np
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'      # the numbers as saved, which are the colours as chosen
    w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    a = a.reshape(h, w, 4); keep = a[..., 3] > 0.99 if mask is None else mask
    c = np.round(np.clip(a[..., :3][keep], 0, 1) * 255).astype(np.int32); n = max(len(c), 1); left = np.ones(len(c), bool); hexes = []
    for _ in range(40):                                     # take the commonest colour and everything within a dither step of it, again and again
        if not left.any(): break
        keys = (c[left, 0] << 16) | (c[left, 1] << 8) | c[left, 2]; vals, counts = np.unique(keys, return_counts=True); k = int(vals[counts.argmax()])
        centre = np.array([(k >> 16) & 255, (k >> 8) & 255, k & 255]); near = left & (np.abs(c - centre).max(1) <= 2)
        if near.sum() / n < 0.02: break
        hexes.append((centre, float(near.sum() / n))); left &= ~near
    # A flat tone stands alone. A soft gradient saved with 8 bits falls into bands a few levels apart, each of them common enough to pass for
    # a tone: so a colour with a neighbour of comparable size within 8 levels is a band in a gradient, and counts as in between.
    band = [any(j != i and np.abs(ci - cj).max() <= 8 and sj >= si / 2 for j, (cj, sj) in enumerate(hexes)) for i, (ci, si) in enumerate(hexes)]
    between = float(left.sum() / n) + sum(s for (c_, s), b in zip(hexes, band) if b)
    hexes = [('#%02x%02x%02x' % tuple(c_), s) for (c_, s), b in zip(hexes, band) if not b]; flat = hexes; notes = []
    if between > 0.15: notes.append(should(f'{between:.0%} of the picture lies between the flat tones: it reads as soft 3D, not as a drawing', 'Lower soft= in toon(), check the view transform is Standard, and remove ordinary lights and bloom'))
    if len(flat) > 12: notes.append(note(f'{len(flat)} separate flat tones: too many to read as designed', 'Two tones a material and a small palette look drawn'))
    if not quiet: print(f'{len(flat)} flat tones, {between:.0%} in between')
    finding.done(notes, os.path.basename(path), 'cel_check.tones', quiet)
    return {'tones': hexes, 'between': between, 'notes': notes}


if __name__ == '__main__':
    finding.command(check)
