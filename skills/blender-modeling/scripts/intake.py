"""What arrives with a model made elsewhere, and the safe repairs. A downloaded house, an exported figure, a scan or a printable part
comes in at the wrong size, turned, in pieces, inside out in places and with materials nobody would have made by hand. Run this
before anything else touches it: bevels, materials, scattering, rigging and simulation all go wrong on what it finds.

    import intake
    objs = intake.load('house.obj')                    # by the file's ending (.blend: appends its objects); Collada is refused with the reason
    rows = intake.report(objs, size=(6, 15))           # [(name, [notes])]; size = the range in metres its largest side should be in
    done, rows = intake.clean(objs, size=(6, 15))      # the safe repairs, every one listed; rows = what is left for a person

    intake.discard()                                   # drop the copies clean() kept of each mesh as it arrived, once the result is accepted

Nothing is changed without being listed, and clean() keeps each mesh as it arrived (a copy named "<mesh>.as_imported", which
doubles the mesh data in the file until discard() is called) unless told keep=False. What it will not do by itself is in clean()'s
docstring. Record where the model came from and its licence in SOURCES.json.

What stands behind each reader: OBJ, STL, FBX, glTF, PLY, USD and Alembic files broken on purpose are in tests/fixtures and each
fault seeded in them is found by a test; tests/README.md says who wrote each file. A file from a program not listed there may
carry something no rule here looks for: read the report as what was found, not as proof that nothing else is wrong.
"""
import math, os, re, sys
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'intake.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding, mesh_check
from finding import must, note, should

THE_SET = '(the set)'
KEPT = '.as_imported'
READERS = {'.fbx': 'wm.fbx_import', '.obj': 'wm.obj_import', '.stl': 'wm.stl_import', '.ply': 'wm.ply_import', '.glb': 'import_scene.gltf', '.gltf': 'import_scene.gltf',
           '.usd': 'wm.usd_import', '.usda': 'wm.usd_import', '.usdc': 'wm.usd_import', '.usdz': 'wm.usd_import', '.abc': 'wm.alembic_import'}
UNITS = ((0.001, 'millimetres'), (0.01, 'centimetres'), (0.0254, 'inches'), (0.3048, 'feet'), (10, 'decimetres taken for metres'), (100, 'metres taken for centimetres'), (1000, 'metres taken for millimetres'))
PIXELS_PER_METRE = 64          # house value: below this a picture shows as blur or blocks at arm's length. A 2 m wall wants 128 pixels at the very least
MANY_MATERIALS, MANY_BONES, MANY_OBJECTS = 8, 150, 100
# notes of mesh_check that are advice for something being modelled, not faults of something that arrived
ADVICE = ('razor-sharp', 'flat shaded', 'comes before', 'largest side is', 'not applied', 'stretched scale', 'smooth shading runs')


def load(path):
    """Import a model file by its ending and return the new objects. Blender 5 reads FBX, OBJ, STL, PLY, glTF, USD and Alembic.
    Collada (.dae) was removed in 5.0: the error says so and what to do. A .blend file has its objects appended, and each is
    marked with the Blender version that saved the file (object['intake_saved_by'], for example (3, 6)) for report() to read."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.dae': raise ValueError(f'{os.path.basename(path)} is Collada, which Blender 5 cannot read (the importer was removed in 5.0). Convert it to glTF or FBX in the program it came from, or in Blender 4.5, and load that.')
    if ext == '.blend':
        if not os.path.exists(path): raise FileNotFoundError(path)
        with bpy.data.libraries.load(path, link=False) as (src, dst): dst.objects = list(src.objects); saved = tuple(src.version[:2])
        for o in dst.objects: bpy.context.scene.collection.objects.link(o); o['intake_saved_by'] = saved
        return list(dst.objects)
    if ext not in READERS: raise ValueError(f'{os.path.basename(path)}: no importer for "{ext}". Blender 5 reads ' + ', '.join(sorted(READERS)))
    if not os.path.exists(path): raise FileNotFoundError(path)
    if ext in ('.obj', '.gltf', '.usda'):                   # text formats: two bytes a letter is read as an empty or broken model, without an error
        with open(path, 'rb') as f: head = f.read(2048)
        if head[:2] in (b'\xff\xfe', b'\xfe\xff') or b'\x00' in head: raise ValueError(f'{os.path.basename(path)} is saved as UTF-16 text (two bytes a letter), which Blender reads as an empty or broken model without saying so. Save it again as plain text (UTF-8) in a text editor or in the program it came from, and load that.')
    before = set(bpy.data.objects); mod, name = READERS[ext].split('.')
    getattr(getattr(bpy.ops, mod), name)(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    junk = [o for o in new if o.type == 'MESH' and not o.users_collection]       # the glTF importer's bone shapes: in the file's data, in no collection
    return [o for o in new if o not in junk]


# ------------------------------------------------------------------ measuring

def _kept_name(me): return me.name[:255 - len(KEPT) - 4] + KEPT          # room for the suffix, and for a number, under Blender's limit on names


def discard(objects=None):
    """Remove the meshes clean() kept as they arrived: all of them, or those of the given objects. Returns how many. A kept mesh
    that somebody has put on an object is in use and stays. The materials only they held (the copies a merge replaced) lose their
    last user with them and go when the file is saved."""
    names = None if objects is None else {_kept_name(o.data) for o in objects if o.type == 'MESH'}
    gone = [m for m in bpy.data.meshes if m.name.endswith(KEPT) and m.users <= (1 if m.use_fake_user else 0) and (names is None or m.name in names)]
    for m in gone: bpy.data.meshes.remove(m)
    return len(gone)


def _box(objects):
    """(lowest corner, highest corner) of everything with a shape, in the world, or None."""
    pts = [o.matrix_world @ Vector(c) for o in objects if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'ARMATURE') and max(o.dimensions) > 0 for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))) if pts else None


def units(largest, size):
    """Every common unit that brings largest into size=(lo, hi): [(factor, name)]. Empty when it is in range already, or when no
    unit explains it."""
    lo, hi = size
    if lo <= largest <= hi: return []
    return [(f, name) for f, name in UNITS if lo <= largest * f <= hi]


def unit(largest, size):
    """(factor, name of the unit the file was drawn in) when exactly one common unit brings largest into size=(lo, hi), else None.
    Two that fit (300 against 1 to 10 m is 3 m in centimetres and 7.6 m in inches) are not guessed between: report() names both
    and asks for a narrower size, and clean() leaves the size alone."""
    fits = units(largest, size)
    return fits[0] if len(fits) == 1 else None


def _turned(o): return o.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE') and max(abs(a) for a in o.rotation_euler) > math.radians(.5) or o.rotation_mode == 'QUATERNION' and abs(o.rotation_quaternion.w) < .99999


def _signature(m):
    """What a material looks like, so that copies of one material can be told: the values and pictures of its shader nodes."""
    if m is None: return None
    if not m.node_tree: return ('plain', tuple(round(c, 4) for c in m.diffuse_color))
    sig = []
    for n in sorted(m.node_tree.nodes, key=lambda n: (n.bl_idname, n.name)):
        vals = []
        for i in n.inputs:
            v = getattr(i, 'default_value', None)
            if i.is_linked: vals.append((i.name, 'linked', i.links[0].from_node.bl_idname, i.links[0].from_socket.name))
            elif v is not None and not isinstance(v, (str, bpy.types.ID)): vals.append((i.name, tuple(round(x, 4) for x in v) if hasattr(v, '__len__') else round(v, 4) if isinstance(v, float) else v))
        sig.append((n.bl_idname, getattr(getattr(n, 'image', None), 'name', None), tuple(vals)))
    return tuple(sig)


def _pictures(m): return [n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image] if m and m.node_tree else []


def _copies(o):
    """Groups of slots on one object that hold the same material under different names: [[slot index, ...], ...]."""
    by = {}
    for i, s in enumerate(o.material_slots):
        if s.material: by.setdefault(_signature(s.material), []).append(i)
    return [g for g in by.values() if len({o.material_slots[i].material.name for i in g}) > 1]


def _cached(o):
    """Read from the file at every frame: an Alembic or USD file with motion arrives with a Transform Cache constraint on what moves
    and a Mesh Sequence Cache modifier on what changes shape, and no keys at all."""
    return any(c.type == 'TRANSFORM_CACHE' for c in o.constraints) or any(m.type == 'MESH_SEQUENCE_CACHE' for m in o.modifiers)


def _animated(o): return bool(o.animation_data and (o.animation_data.action or o.animation_data.drivers or o.animation_data.nla_tracks)) or _cached(o)


def _leaf_ends(rig):
    """Bones an FBX exporter adds at the tip of every chain: named *_end, no children, and no mesh weighted to them."""
    used = {g.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) for g in o.vertex_groups}
    return [b.name for b in rig.data.bones if b.name.lower().endswith('_end') and not b.children and b.name not in used]


# ------------------------------------------------------------------ the report

def report(objects=None, size=None, quiet=False, json=None):
    """[(name, [notes])] for everything that arrived, with a last row named '(the set)' for what concerns them together. An empty
    list of notes means nothing was found. size=(smallest, largest): the range in metres that the largest side of the whole set
    should lie in (a house: (6, 15); a chair: (.7, 1.2)); without it only absurd sizes are reported. The size is asked of the set
    as a whole, so give it for one thing: for a kit of thirty props laid out in a row, pass the objects of one prop, or leave size
    out. A thing that is rightly outside the range (a miniature, a wing of a building) is reported, never scaled, unless exactly
    one common unit brings it inside: a size that is wrong for the thing is wrong for the answer. Closed pieces inside others are told;
    those that only stick into each other are not, since most models are built that way: ask mesh_check.self_hits for them."""
    objects = list(objects or bpy.context.scene.objects); rows = {o.name: [] for o in objects}; whole = []
    meshes = [o for o in objects if o.type == 'MESH']
    cloud = {o.name for o in meshes if len(o.data.vertices) and not o.data.polygons}
    for name, _, notes in (mesh_check.check(meshes, quiet=True)[0] if meshes else ()):      # an empty list would mean "the whole scene" there
        rows[name] += [n for n in notes if not any(a in n for a in ADVICE) and not (name in cloud and ('loose points' in n or 'no material' in n))]
    for o in objects:
        notes = rows[o.name]; s = o.scale
        if max(abs(x - 1) for x in s) > 1e-3:
            what = 'the rig' if o.type == 'ARMATURE' else 'an empty that other things hang from' if o.type == 'EMPTY' and o.children else 'the object'
            notes.append(should(f'scale is {s.x:.4g}, {s.y:.4g}, {s.z:.4g} on {what} and not applied: bevels, modifiers, physics and export all read it wrong', 'Apply it (clean does, where nothing is animated)'))
        if o.type in ('MESH', 'ARMATURE', 'EMPTY') and _turned(o) and not _animated(o):
            deg = [round(math.degrees(a)) for a in o.rotation_euler] if o.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE') else [round(math.degrees(a)) for a in o.rotation_quaternion.to_euler()]
            notes.append(should(f'turned {deg[0]}, {deg[1]}, {deg[2]} degrees and the turn is not applied: an importer stands a model up by turning the object, so its own up is not up', 'Apply the rotation (clean does)'))
        if o.type == 'MESH':
            me = o.data
            if o.name in cloud: notes.append(note(f'{len(me.vertices)} points and no faces: a point cloud (a scan, or places to scatter things on), not a surface. It does not render and nothing here repairs it; clean leaves it as it is. A surface has to be built over it (in the scanning program, or by hand over the points)'))
            if me.has_custom_normals: notes.append(note('carries its own normals from the file: smooth by angle, Weighted Normal and a bevel will not show until they are cleared (mesh.customdata_custom_splitnormals_clear), and they are wrong once the mesh is edited'))
            if me.polygons: notes += _within(o)
            tri = sum(1 for p in me.polygons if len(p.vertices) == 3)
            if me.polygons and tri == len(me.polygons) and tri > 12: notes.append(note(f'all {tri} faces are triangles: fine for a game or a print, but subdivision, loop cuts and bevels need quads. clean(quads=True) joins what it can'))
            slots = [sl.material for sl in o.material_slots]
            if any(m is None for m in slots) and any(slots): notes.append(should(f'{sum(1 for m in slots if m is None)} empty material slots', 'remove them (clean does)'))
            if len([m for m in slots if m]) > MANY_MATERIALS: notes.append(should(f'{len([m for m in slots if m])} materials on one object: each is a draw call and a thing to keep in step', 'Merge the copies, then bake the rest to one set (material_check.merge)'))
            for g in _copies(o): notes.append(should(f'{len(g)} materials are copies of one another ({", ".join(o.material_slots[i].material.name for i in g[:4])}{" ..." if len(g) > 4 else ""}): change one and the rest stay behind', 'Merge them (clean does)'))
            side = max(o.dimensions)
            for m in {m for m in slots if m}:
                for img in _pictures(m):                    # missing: a size of 0 is the sign on every Blender 5; has_data stays True for a missing file on 5.0
                    if img.source == 'TILED' and not img.packed_file:     # UDIM tiles: one file each; a generated or packed picture has no file to miss
                        lost = [t.number for t in img.tiles if not os.path.exists(bpy.path.abspath(img.filepath).replace('<UDIM>', str(t.number)).replace('<UVTILE>', f'u{(t.number - 1001) % 10 + 1}_v{(t.number - 1001) // 10 + 1}'))]
                        if lost: notes.append(must(f'the picture "{img.name}" of material "{m.name}" is made of tiles and the files of {", ".join(map(str, lost[:6]))} are not there ({img.filepath}): those parts render pink or plain', 'Put the files there, or load the picture again'))
                    if img.source == 'FILE' and not img.packed_file and not img.size[0]: notes.append(must(f'the picture "{img.name}" of material "{m.name}" is not there ({img.filepath or "no path"}): the surface renders pink or plain', 'Find the file or give the material a colour'))
                    elif img.size[0] and side > 0 and max(img.size) / side < PIXELS_PER_METRE: notes.append(should(f'the picture "{img.name}" is {img.size[0]} x {img.size[1]} on an object {side:.2g} m across ({max(img.size) / side:.0f} pixels a metre): it shows as blur or blocks', 'Replace it: a poor picture is worse than none'))
                    if img.is_dirty and not img.packed_file: notes.append(must(f'the picture "{img.name}" exists only in memory', 'save or pack it, or it is lost when Blender closes'))
                for n in (m.node_tree.nodes if m.node_tree else ()):     # the USD reader leaves the node and no picture when the file is not found, and says nothing
                    if n.type == 'TEX_IMAGE' and n.image is None and any(s.is_linked for s in n.outputs):
                        notes.append(must(f'material "{m.name}" has a picture node with no picture in it, wired to {", ".join(sorted({l.to_socket.name for s in n.outputs for l in s.links}))}: the file it named was not found at import, and the surface renders black', 'Find the picture and load it into the node, or remove the node'))
                if _pictures(m) and not me.uv_layers: notes.append(must(f'material "{m.name}" uses a picture and the mesh has no UV map: the picture cannot be placed', 'Unwrap it, or take the file again with its UVs'))
            if any(m.type == 'NODES' and m.node_group and m.node_group.name.startswith('Auto Smooth') for m in o.modifiers):
                notes.append(should('has a modifier named "Auto Smooth": the Auto Smooth switch of a file older than Blender 4.1, turned into a modifier at the end of the stack. Anything added after it (a bevel, Weighted Normal) undoes it', 'Apply it, or remove it and shade smooth by angle (build.smooth_by_angle)'))
            old = tuple(o.get('intake_saved_by', ()))
            if old and old < (4, 0) and any(n.type == 'BSDF_PRINCIPLED' for m in slots if m and m.node_tree for n in m.node_tree.nodes):
                notes.append(note(f'its materials were made in Blender {old[0]}.{old[1]}: the Principled shader was rebuilt in 4.0 and old values were converted, not kept (measured on a 3.6 file: Subsurface 0.3 arrives as Subsurface Weight 1.0, Clearcoat 0.5 as Coat Weight 0.125, Sheen 0.4 as Sheen Weight 0.08)', 'Look at subsurface, coat and sheen again'))
        if o.type == 'ARMATURE':
            layers = [c.name for c in o.data.collections_all if re.fullmatch(r'Layer \d+', c.name)]
            if layers: notes.append(note(f'bone collections named {", ".join(layers[:4])}{" ..." if len(layers) > 4 else ""}: the numbered bone layers of a file older than Blender 4.0. Name them for what they hold (deform, controls, face), nothing else says it'))
            n = len(o.data.bones); ends = _leaf_ends(o)
            if ends: notes.append(should(f'{len(ends)} bones named *_end that deform nothing ({", ".join(ends[:3])}{" ..." if len(ends) > 3 else ""}): FBX export adds one at the tip of every chain', 'Delete them (clean does)'))
            if n - len(ends) > MANY_BONES: notes.append(note(f'{n - len(ends)} bones: a figure from a parametric tool brings a dense lattice of face bones. Keep them only if the face will be animated; a game rig usually carries far fewer'))
        ad = o.animation_data
        if ad and ad.action and any(s.name_display == 'Legacy Slot' for s in ad.action.slots):
            notes.append(note(f'the action "{ad.action.name}" was made before Blender 4.4: its one slot is named "Legacy Slot". It plays, but a second object given this action takes the same slot and the same curves; rename the slot after what it moves'))
        if ad and ad.action and ad.action_slot is None: notes.append(must(f'has the action "{ad.action.name}" and no slot of it: nothing will play', 'Choose a slot (clean does when exactly one fits)'))
        if _cached(o):
            how = ' and '.join(w for w, yes in (('its place', any(c.type == 'TRANSFORM_CACHE' for c in o.constraints)), ('its shape', any(m.type == 'MESH_SEQUENCE_CACHE' for m in o.modifiers))) if yes)
            notes.append(note(f'{how} is read from the file at every frame (a cache, as Alembic and USD bring motion): whatever is changed here is overwritten at the next frame, so clean leaves it alone. Put it right in the program it came from; or, to keep one frame only, apply the modifier or the constraint at that frame'))
        if o.type == 'EMPTY' and not o.children and not _animated(o): notes.append(note('an empty with nothing under it: left over from the file, delete it unless it marks a place'))
    box = _box(objects)
    if box:
        lo, hi = box; largest = max(hi - lo); height = hi.z - lo.z
        if size:
            u = unit(largest, size); several = units(largest, size)
            if u: whole.append(must(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}: it looks drawn in {u[1]}', f'Scale everything by {u[0]:g} (clean(size=...) does)'))
            elif len(several) > 1: whole.append(must(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}: it could be drawn in ' + ' or '.join(f'{name} ({largest * f:.3g} m)' for f, name in several) + '. The size given is too wide to tell', 'Give a narrower size, or measure one known length'))
            elif not size[0] <= largest <= size[1]: whole.append(must(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}, and no common unit explains it', 'measure one known length and scale by hand'))
        elif not 0.001 <= largest <= 500: whole.append(should(f'the largest side is {largest:.4g} m: one unit is one metre here, so unless it is a landscape or a grain of sand the file was drawn in another unit', 'Say what size it should be (size=...)'))
        if height > 0 and abs(lo.z) > 0.02 * height: whole.append(note(f'the lowest point is at z = {lo.z:.3g} m: it does not stand on the ground. clean(ground=True) puts it there; leave it if it hangs or floats on purpose'))
    if len(meshes) > MANY_OBJECTS: whole.append(note(f'{len(meshes)} separate meshes: join those that share a material and never move apart, or the scene is slow to handle'))
    files = sorted({bpy.path.basename(c.filepath) for c in bpy.data.cache_files} if any(_cached(o) for o in objects) else ())
    if files: whole.append(note(f'the scene reads {", ".join(files)} at every frame: keep that file where it is, beside the .blend, or what moves stops moving'))
    numbered = [o.name for o in objects if len(o.name) > 4 and o.name[-4] == '.' and o.name[-3:].isdigit()]
    if len(numbered) >= 3: whole.append(should(f'{len(numbered)} names end in a number such as {numbered[0]}: the file had clashing names', 'Rename what will be handed on'))
    out = [(o.name, list(dict.fromkeys(rows[o.name]))) for o in objects] + [(THE_SET, whole)]
    for name, notes in out: finding.about(notes, name, 'intake.report')
    if json: finding.write(json, out)                       # with the stamp (finding.py)
    if not quiet:
        for name, notes in out:
            if notes: print(f'  {name}'); finding.show(notes)
        print(f'{sum(1 for _, n in out[:-1] if not n)} of {len(objects)} objects arrived clean.')
    return out


# ------------------------------------------------------------------ the repairs

def _apply(o, done):
    """Put the object's turn and scale into its data, keeping everything where it is. Children keep their place too."""
    loc, rot, sca = o.matrix_basis.decompose(); R = rot.to_matrix().to_4x4() @ Matrix.Diagonal((*sca, 1))
    if all(abs(R[i][j] - (i == j)) < 1e-6 for i in range(3) for j in range(3)): return
    if o.type == 'MESH':
        o.data.transform(R)
        if R.determinant() < 0: o.data.flip_normals()
    elif o.type == 'ARMATURE': o.data.transform(R)
    for c in o.children: c.matrix_parent_inverse = R @ c.matrix_parent_inverse
    o.matrix_basis = Matrix.Translation(loc); done.append(f'{o.name}: applied its turn and scale (it stays where it was)')


def _volume(faces):
    """Signed volume of a closed piece: negative when its faces point inward."""
    return sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) for f in faces for i in range(1, len(f.verts) - 1)) / 6


INSIDE = ('keep', 'hollow', 'remove')
def _many(n, verb='lie', past=''): return f'{n} closed piece' + ('s ' + verb if n > 1 else ' ' + (past or verb + 's'))


def _odd(tree, p, reach):
    """Is this place inside the skin of the tree? Three rays, and two of them must cross the skin an odd number of times. A ray meets a triangle
    once at most, so each is counted once, however short the step past it. reach: the largest side of the skin."""
    inside = 0
    for way in ((.4327, .2911, .8532), (-.6181, .7413, .2614), (.2236, -.5477, -.8062)):
        way = Vector(way).normalized(); met = set(); at = 0; step = reach * 1e-6
        while at < 2 * reach:
            _, _, j, d = tree.ray_cast(p + way * at, way)
            if j is None: break
            step = 2 * step if j in met else reach * 1e-6; met.add(j); at += d + step
        inside += len(met) % 2
    return inside > 1


def _tree(T):
    import numpy as np
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(T.reshape(-1, 3).tolist(), np.arange(3 * len(T)).reshape(-1, 3).tolist(), all_triangles=True)


def _box_pairs(low, high, lo, hi):
    """(piece, box) for every box lo-hi that holds the box low-high of a piece. Halved along the longest side as long as that saves work, so that
    a heap of ten thousand stones is not compared stone by stone with all the others."""
    import numpy as np
    out = []; todo = [(np.arange(len(low)), np.arange(len(lo)))]
    while todo:
        p, b = todo.pop(); work = len(p) * len(b)
        if not work: continue
        if work > 4096:
            c = low[p]; axis = int(np.argmax(np.ptp(c, 0))); m = np.median(c[:, axis]); left = c[:, axis] <= m
            if left.all(): left = c[:, axis] < m
            two = [(p[left], b[lo[b, axis] <= m]), (p[~left], b[hi[b, axis] >= m])]
            if sum(len(x) * len(y) for x, y in two) < .9 * work: todo += two; continue
        for part in np.array_split(p, work // 4_000_000 + 1): x, y = np.nonzero(((lo[b] <= low[part][:, None]) & (hi[b] >= high[part][:, None])).all(2)); out += zip(part[x].tolist(), b[y].tolist())
    return sorted(out)


def _gapes(ends, lo, hi):
    """Is a whole side of this skin missing (a house without a floor, a lampshade), and not only a hole? ends: the two ends of every edge that one face
    has. Yes when one connected border is more than half as long, corner to corner of its box, as the skin itself."""
    root = {}; box = {}
    def top(p):
        while root[p] != p: root[p] = root[root[p]]; p = root[p]
        return p
    for a, b in ends:
        a, b = tuple(a), tuple(b); root.setdefault(a, a); root.setdefault(b, b); a, b = top(a), top(b)
        if a != b: root[a] = b
    for p in root: k = top(p); l, h = box.get(k, (p, p)); box[k] = tuple(map(min, l, p)), tuple(map(max, h, p))
    return any(math.dist(l, h) > .5 * math.dist(lo, hi) for l, h in box.values())


def _enclosed(solid, skins=()):
    """(around, poke, loose) for closed pieces as mesh_check._solid() gives them: for each its number and the set of pieces that hold it whole, of those that hold
    nine tenths of it while the two walls cross, and of the skins that hold most of it. skins: pieces with a hole or a fin, which are not closed but may be
    the wall round a hollow all the same. Boxes first, then a search tree: a generated model has thousands of pieces and a million faces."""
    import numpy as np
    around, poke, loose, trees, spots = [set() for _ in solid], [set() for _ in solid], [set() for _ in solid], {}, {}; every = [*solid, *skins]
    if len(every) < 2 or not solid: return around, poke, loose
    lo, hi = np.array([s[1] for s in every]), np.array([s[2] for s in every])
    def tree(k):
        if k not in trees: trees[k] = _tree(every[k][0])
        return trees[k]
    def places(k):                                          # forty over the whole piece, chosen by where they lie: the order of the faces must not decide
        if k not in spots: c = solid[k][0].mean(1); c = c[np.lexsort(np.round((c - lo[k]) @ np.array([(.61, .52, .6), (.17, -.78, .6)]).T / max((hi[k] - lo[k]).max(), 1e-30), 6).T[::-1])]; spots[k] = [Vector(p) for p in c[np.unique(np.linspace(0, len(c) - 1, 40).round().astype(int))]]
        return spots[k]
    many = np.array([len(s[0]) for s in solid]); mid = np.concatenate([s[0] for s in solid]).mean(1); of = np.repeat(np.arange(len(solid)), many); half = np.cumsum(many) - many + many // 2
    middle = np.stack([mid[np.lexsort((mid[:, a], of))[half], a] for a in range(3)], 1)         # a piece that lies mostly in another has its middle in the other's box
    for k, j in _box_pairs(middle, middle, lo, hi):
        if j == k: continue
        reach = float((hi[j] - lo[j]).max())
        if j >= len(solid):
            if 2 * sum(_odd(tree(j), p, reach) for p in places(k)) > len(places(k)): loose[k].add(j - len(solid))
            continue
        if tree(k).overlap(tree(j)):
            if sum(_odd(tree(j), p, reach) for p in places(k)) > .9 * len(places(k)): poke[k].add(j)
        elif _odd(tree(j), Vector(solid[k][3][0]), reach): around[k].add(j)          # walls that do not cross: one place answers for the whole piece
    return around, poke, loose


def _reach(faces):
    p = [v.co for f in faces for v in f.verts]; return [min(q[k] for q in p) for k in range(3)], [max(q[k] for q in p) for k in range(3)]


def _nested(bm):
    """(parts, shut, around, poke, loose): the connected pieces of a mesh, which of them are closed, and what _enclosed() says of those, by number of the piece."""
    bm.faces.ensure_lookup_table(); bm.faces.index_update(); parts = mesh_check.face_islands(bm)
    shut = [all(len(e.link_faces) == 2 for f in p for e in f.edges) for p in parts]; own = [i for i, s in enumerate(shut) if s]; torn = [i for i, s in enumerate(shut) if not s and len(parts[i]) > 3]
    torn = [i for i in torn if not _gapes([(e.verts[0].co, e.verts[1].co) for e in {e for f in parts[i] for e in f.edges} if len(e.link_faces) == 1], *_reach(parts[i]))] if own else []
    if own and len(own) + len(torn) > 1: found = _enclosed(mesh_check._solid([parts[i] for i in own]), mesh_check._solid([parts[i] for i in torn]))
    else: found = [[set() for _ in own] for _ in range(3)]
    return parts, shut, *({i: {of[j] for j in held} for i, held in zip(own, those)} for of, those in zip((own, own, torn), found))


def _in_line(held, around):
    """Do the pieces round one piece hold each other, so that their number is a depth? Two parts that only cross (an arm sunk into a body) do not."""
    return all(a == b or a in around[b] or b in around[a] for a in held for b in held)


def _eyes(o):
    """Where the cameras of every scene that shows this object stand now, in the world."""
    return [c.matrix_world.translation.copy() for sc in bpy.data.scenes if o.name in sc.objects for c in sc.objects if c.type == 'CAMERA']


def _watched(eyes, solid):
    """For each camera that stands in closed pieces the set of those pieces. eyes: places in the space of the mesh. solid: {number: a piece as mesh_check._solid() gives it}."""
    out, trees = [], {}
    for p in eyes:
        held = set()
        for i, (T, lo, hi, _) in solid.items():
            if all(lo[k] <= p[k] <= hi[k] for k in range(3)):
                if i not in trees: trees[i] = _tree(T)
                if _odd(trees[i], p, float((hi - lo).max())): held.add(i)
        if held and held not in out: out.append(held)
    return out


class _Order:
    """What the closed pieces of a mesh are to each other. around, poke: from _enclosed(). inward: those that face inward. eyes: from _watched().
    rooms: skins that face inward and hold something that faces outward. That is a room or a sky dome with things in it, or a model that is inside out as
    a whole with a hollow in it: a script cannot tell, so both are left as they are, and whatever can be seen from in there is seen.
    flips: outermost skins that face inward with all that is in them: only a model that is inside out looks like that."""
    def __init__(self, around, poke, inward, eyes):
        self.around, self.poke, self.inward, self.eyes = around, poke, inward, eyes; things = {}; self.rooms, self.flips = set(), set(); watched = set().union(*eyes)
        for i in around:
            for j in around[i] | poke[i]: things.setdefault(j, set()).add(i)
        for j, t in things.items():
            if j not in inward or j in watched: continue
            if not (around[j] or poke[j]): (self.flips if t <= inward else self.rooms).add(j)
            elif any(i not in inward and around[i] - {j} <= around[j] for i in t): self.rooms.add(j)
        self.views = {j: {j} | around[j] for j in self.rooms}

    def outermost(self, i): return {j for j in self.around[i] | self.poke[i] if not (self.around[j] or self.poke[j])}
    def turns(self, i): return i in self.flips or bool(top := self.outermost(i)) and top <= self.flips
    def _from(self, i): return [self.views[j] for j in (self.around[i] | self.poke[i] | {i}) & self.rooms] + self.eyes

    def seen(self, i, glass=frozenset()):
        """Can this piece be seen from outside, by a camera, or from a room? glass: the pieces one can look through."""
        near = self.around[i] - glass
        if self.outermost(i) & self.rooms and not _in_line(self.around[i], self.around): return True       # in a room and in a part that crosses its wall: that cannot be told
        return not near or any(near <= v and (i in v or v - glass <= self.around[i] | self.poke[i]) for v in self._from(i) + [self.views[j] for j in self.rooms & glass])

    def depth(self, i):
        """The pieces round this one that count for hollow and solid by turns: a room and the walls round it do not."""
        return self.around[i].difference(*(v for v in self._from(i) if v <= self.around[i]))

    def apart(self, i):
        """Is it a room, a wall round a camera, or a thing that stands in one?"""
        return i in self.rooms or any(i in v for v in self.eyes) or bool(self.around[i]) and not self.depth(i)


OPAQUE = ('BSDF_DIFFUSE', 'BSDF_GLOSSY', 'BSDF_ANISOTROPIC', 'BSDF_METALLIC', 'BSDF_SHEEN', 'BSDF_TOON', 'EMISSION')
LOOKS = ('AMBIENT_OCCLUSION', 'BEVEL', 'RAYCAST', 'SCRIPT')      # nodes that feel for other faces of the object: what is hidden changes the picture
STILL = ('WEIGHTED_NORMAL', 'NORMAL_EDIT', 'TRIANGULATE', 'EDGE_SPLIT', 'UV_PROJECT', 'UV_WARP', 'DATA_TRANSFER', 'VERTEX_WEIGHT_EDIT', 'VERTEX_WEIGHT_MIX', 'VERTEX_WEIGHT_PROXIMITY')      # modifiers that move no point


def _opaque(m):
    """Is it certain that what lies behind this material leaves no trace in the picture? Only what is known to be opaque counts, with nothing keyed or driven,
    no light that wanders under the skin, no true displacement: any doubt is a no, and what lies behind it is then left where it is."""
    def moves(x): a = x.animation_data; return bool(a and (a.action or len(a.drivers) or len(a.nla_tracks)))
    def nodes(tree):
        for n in tree.nodes:
            yield n
            if n.type == 'GROUP' and n.node_tree: yield from nodes(n.node_tree)
    known = {}
    def shader(socket):
        if not socket.is_linked or socket.links[0].is_muted: return False
        n, out = socket.links[0].from_node, socket.links[0].from_socket; key = n.as_pointer(), out.identifier
        if key not in known: known[key] = not n.mute and solid(n, out)
        return known[key]
    def solid(n, out):
        if n.type == 'REROUTE': return shader(n.inputs[0])
        if n.type in OPAQUE: return True
        if n.type == 'BSDF_PRINCIPLED': return not any(n.inputs[k].is_linked or abs(n.inputs[k].default_value - v) > 1e-3 for k, v in (('Transmission Weight', 0), ('Subsurface Weight', 0), ('Alpha', 1)))
        if n.type in ('MIX_SHADER', 'ADD_SHADER'): return all(shader(s) for s in n.inputs if s.type == 'SHADER')
        if n.type == 'GROUP' and n.node_tree and not moves(n.node_tree):
            end = next((q for q in n.node_tree.nodes if q.type == 'GROUP_OUTPUT' and q.is_active_output), None)
            return bool(end) and any(s.identifier == out.identifier and shader(s) for s in end.inputs)
        return False
    if m is None or m.node_tree is None: return True        # nothing given: it renders in plain grey
    ends = [m.node_tree.get_output_node(e) for e in ('CYCLES', 'EEVEE')]
    return not moves(m) and not moves(m.node_tree) and all(e and shader(e.inputs['Surface']) and (m.displacement_method == 'BUMP' or not e.inputs['Displacement'].is_linked) for e in ends) and not any(n.type in LOOKS for n in nodes(m.node_tree))


def _clear(slots, used, inward):
    """Can one see into a piece whose faces use these slots? Blender draws a face whose number is past the last slot with the last one. A material that
    culls the back of its faces shows what is behind it only where the piece faces inward."""
    those = {slots[min(k, len(slots) - 1)] for k in used} if slots else set()
    return any(not _opaque(m) or inward and m and m.use_backface_culling for m in those)


def _stirs(o):
    """What may bring to light what lies inside: modifiers that move points, and bones."""
    return [m.name for m in o.modifiers if m.type not in STILL] + ([f'the rig {o.parent.name}'] if o.parent and o.parent.type == 'ARMATURE' and o.parent_type == 'ARMATURE' else [])


def _never_seen(o, bm, nest, order):
    """Delete the closed pieces that lie whole inside another one that hides them. Left are those behind glass, in a room or with a camera beside them, in a skin
    with a hole, and those of an object that something moves (a mouth that opens). Returns two sentences or None: what was deleted, what was left."""
    parts, _, around, _, loose = nest; held = [i for i in around if around[i]]; leaky = sum(1 for i in around if loose[i] and not around[i])
    if held and (stirs := _stirs(o)): return None, f'left what is inside: {_many(len(held))} within another, but {", ".join(stirs)[:60]} may bring them to light'
    slots = [sl.material for sl in o.material_slots]; glass = {j for j in set().union(*(around[i] for i in held)) if _clear(slots, {f.material_index for f in parts[j]}, j in order.inward)}
    left = {i for i in held if order.seen(i, glass)}; gone = [i for i in held if i not in left]; faces = [f for i in gone for f in parts[i]]; inroom = sum(1 for i in left if order.seen(i))
    text = []; done = f'deleted what is never seen: {_many(len(gone), "lay", "lay")} inside another ({len(faces)} faces)' if gone else None
    if inroom: text.append(f'left what may be a room and the things in it: {_many(inroom)} in a skin that faces inward or has a camera in it')
    if len(left) > inroom: text.append(f'left what glass or another see-through material shows: {_many(len(left) - inroom)} behind it')
    if leaky: text.append(LEAKY.format(_many(leaky)))
    bmesh.ops.delete(bm, geom=faces, context='FACES'); return done, '; '.join(text) or None


LEAKY = 'left {} inside a skin that has a hole or a fin: close the skin first'


def _closed(me):
    """(solid, facts, skins). solid: the closed pieces of a mesh, [(triangles, low, high, places)] as mesh_check._solid() gives them. facts: for each its
    signed volume, its faces, the numbers of its materials, and how many of its edges lie between faces that disagree. skins: the same as solid for pieces of four faces
    and more that are not closed and miss no whole side (_gapes). Points on exactly one place count as one, since a texture seam splits a closed skin into open sheets. All at once with numpy: a million faces take seconds."""
    import numpy as np
    V, L, F = len(me.vertices), len(me.loops), len(me.polygons); co = np.empty(3 * V, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype(np.float64)
    at = np.empty(L, np.int64); me.loops.foreach_get('vertex_index', at); start, many = np.empty(F, np.int64), np.empty(F, np.int64); me.polygons.foreach_get('loop_start', start); me.polygons.foreach_get('loop_total', many)
    sort = np.lexsort(co.T); step = np.r_[0, (np.diff(co[sort], axis=0) != 0).any(1)]; same = np.empty(V, np.int64); same[sort] = np.cumsum(step)
    of = np.repeat(np.arange(F), many); first = np.repeat(start, many); a = same[at]; b = same[at[first + (np.arange(L) - first + 1) % np.repeat(many, many)]]
    real = a != b; edge = np.minimum(a, b) * V + np.maximum(a, b)
    if not real.any(): return [], [], []                    # nothing but faces without size
    _, at_edge, many_on = np.unique(edge, return_inverse=True, return_counts=True); crowd = many_on[at_edge.ravel()] > 2           # parts that touch along an edge: there the points stay as the file has them, as in clean
    c = at[first + (np.arange(L) - first + 1) % np.repeat(many, many)]; edge[crowd] = V * V + (np.minimum(at, c) * V + np.maximum(at, c))[crowd]
    order = np.argsort(edge[real], kind='stable'); e, f, way = edge[real][order], of[real][order], (a < b)[real][order]
    new = np.r_[True, e[1:] != e[:-1]]; count = np.diff(np.r_[np.nonzero(new)[0], len(e)]); alone = np.repeat(count, count) != 2
    p, q = f[:-1][~new[1:]], f[1:][~new[1:]]; root = np.arange(F); rim = np.nonzero(real)[0][order][np.repeat(count, count) == 1]
    while True:                                             # neighbours take the lower number of the two, until all of one piece have the same
        x, y = root[p], root[q]; go = x != y
        if not go.any(): break
        np.minimum.at(root, np.maximum(x, y)[go], np.minimum(x, y)[go])
        while (root[root] != root).any(): root = root[root]
    shut = np.ones(F, bool); shut[root[f[alone]]] = False; faces = np.bincount(root, minlength=F); torn = np.bincount(root[p[(way[1:] == way[:-1])[~new[1:]]]], minlength=F)
    me.calc_loop_triangles(); t = np.empty(3 * len(me.loop_triangles), np.int64); me.loop_triangles.foreach_get('vertices', t); face = np.empty(len(me.loop_triangles), np.int64); me.loop_triangles.foreach_get('polygon_index', face)
    look = np.empty(F, np.int64); me.polygons.foreach_get('material_index', look); own = root[face]; order = np.argsort(own, kind='stable'); order = order[shut[own[order]] | (faces[own[order]] > 3)]
    T, own, look = co[t.reshape(-1, 3)[order]], own[order], look[face[order]]; solid, facts, skins = [], [], []
    rim = rim[np.argsort(root[of[rim]], kind='stable')]; whose = root[of[rim]]
    for i in np.split(np.arange(len(own)), np.nonzero(np.diff(own))[0] + 1) if len(own) else ():
        P = T[i]; k = own[i[0]]; lo, hi = P.min((0, 1)), P.max((0, 1)); it = (P, lo, hi, P[:: max(1, len(P) // 8)][:8].mean(1))
        if not shut[k]:
            on = rim[np.searchsorted(whose, k):np.searchsorted(whose, k, 'right')]
            if not _gapes(zip(co[at[on]].tolist(), co[c[on]].tolist()), lo.tolist(), hi.tolist()): skins.append(it)
            continue
        Q = P - (lo + hi) / 2; v = float((Q[:, 0] * np.cross(Q[:, 1], Q[:, 2])).sum() / 6)
        if torn[k] or abs(v) > 1e-12 * float((hi - lo).max()) ** 3: solid.append(it); facts.append((v, int(faces[k]), set(look[i].tolist()), int(torn[k])))         # a leaf of two faces back to back holds nothing: its two halves cancel but for the rounding of the sum
    return solid, facts, skins


def _barred(o):
    """Why clean leaves this mesh as it is, or None."""
    me = o.data
    return 'it has shape keys' if me.shape_keys else f'{me.users - me.use_fake_user} objects share it' if me.users > 1 + me.use_fake_user else 'its points come from a cache' if _cached(o) else None


def _within(o):
    """Findings on closed pieces that lie inside others: hollows, solid lumps, rooms, those that face the wrong way for their depth, and those of which it cannot be said."""
    solid, facts, skins = _closed(o.data); found = _enclosed(solid, skins); around, poke, loose = (dict(enumerate(x)) for x in found); held = [i for i in around if around[i]]; out = []; bar = _barred(o); stirs = _stirs(o)
    if not (held or any(poke.values()) or any(loose.values())): return out
    size = [v[0] for v in facts]; inward = {i for i, v in enumerate(size) if v < 0}; slots = [sl.material for sl in o.material_slots]; walls = set().union(*around.values(), *poke.values())
    order = _Order(around, poke, inward, _watched([o.matrix_world.inverted_safe() @ p for p in _eyes(o)], {i: solid[i] for i in walls}))
    clear = {j for j in walls if _clear(slots, facts[j][2], j in inward)}
    def told(those):
        most = max(map(abs, size)); share = 100 * sum(abs(size[i]) for i in those) / most if most else 0
        return f'{_many(len(those))} whole inside another ({sum(facts[i][1] for i in those)} faces, {share:.{0 if share >= 10 else 2}{"f" if share >= 10 else "g"}} % of the volume of the largest piece)'
    def way(text): return f'clean leaves this mesh as it is, because {bar}. Once it has a mesh of its own without them: {text}' if bar else text
    def drop(those):
        n = sum(1 for i in those if order.seen(i, clear))
        if n == len(those): return 'It is seen through the glass round it, so clean(inside="remove") leaves it'
        return 'For a game or a picture clean(inside="remove") deletes what is hidden' + (f'; {n} of them are seen through glass and stay' if n else '') + (f', once {", ".join(stirs)[:60]} is gone' if stirs else '')
    kinds = {k: [] for k in ('torn', 'filmed', 'flipped', 'room', 'walled', 'cross', 'hollow', 'lump', 'wrong')}
    for i in held:
        deep = order.depth(i); odd = len(deep) % 2 == 1
        k = 'torn' if facts[i][3] else 'filmed' if order.apart(i) and any(i in v or v <= around[i] for v in order.eyes) else 'flipped' if order.turns(i) else 'walled' if order.apart(i) and not order.outermost(i) & order.rooms else 'room' if order.apart(i) else \
            'cross' if not _in_line(around[i], around) else 'hollow' if odd and i in inward else 'lump' if odd else 'wrong' if i in inward else ''
        if k: kinds[k].append(i)
    ends = lambda those: 's' * (len(those) == 1)
    if t := kinds['room']: out.append(note(f'{told(t)}, whose skin faces inward: a room or a dome with things in it, or a model that is inside out as a whole. That cannot be told, and clean leaves all of it', way('If it is a model, turn all its faces round (mesh.flip_normals()) and look again')))
    if t := kinds['walled']: out.append(note(f'{told(t)}, in or round a hollow that holds something solid: a room with real walls, or a core in a hollow. That cannot be told, and clean leaves all of it', 'If no picture shows it, delete it by hand'))
    if t := kinds['filmed']: out.append(note(f'{told(t)}, with a camera beside {"it" if len(t) == 1 else "them"}: seen from inside, so clean leaves the way {"it faces" if len(t) == 1 else "they face"}', 'Move the camera out first if it does not belong there'))
    if t := kinds['flipped']: out.append(note(f'{told(t)}, and all of it faces inward: a model that is inside out as a whole', way('clean() turns all of it outward')))
    if t := kinds['hollow']: out.append(note(f'{told(t)} and face{ends(t)} inward: a hollow. ' + ('A printer leaves it empty' if any(order.seen(i, clear) for i in t) else 'No picture shows it, a printer leaves it empty'), way('Keep it for a hollow print; if it is a solid core, turn it outward by hand. ' + drop(t))))
    if t := kinds['lump']: out.append(note(f'{told(t)} and face{ends(t)} the way a solid does: a core with a purpose, or a hollow turned the wrong way, which spoils a boolean and prints solid', way('clean(inside="hollow") makes hollows of them. ' + drop(t))))
    if t := kinds['wrong']: out.append(note(f'{told(t)} and face{ends(t)} inward, though the space round {"it is" if len(t) == 1 else "them is"} a hollow already: a solid in a hollow faces outward', way('clean(inside="hollow") turns them outward. ' + drop(t))))
    if t := kinds['cross']: out.append(note(f'{told(t)}, or rather inside parts that cross each other: how deep they lie cannot be told, and clean leaves the way they face', 'Fuse the parts round them first (build.fuse), then look again'))
    if t := kinds['torn']: out.append(note(f'{told(t)}, whose own faces disagree: hollow or solid cannot be told', way('clean() makes the faces agree and keeps the side that the larger part had; look at the report again after it')))
    if n := sum(map(bool, poke.values())): out.append(note(f'{_many(n)} nearly whole inside another and through its wall: neither inside nor outside, so clean leaves it as it is', 'Push it in or pull it out, or fuse the two (build.fuse)'))
    leak = [i for i in loose if loose[i] and not around[i] and not poke[i]]; n = sum(1 for i in leak if i in inward)
    if leak: out.append(note(f'{_many(len(leak))} inside a skin that has a hole or a fin' + (f', and {n} of them face{"s" * (n == 1)} inward: the wall of a hollow, or a solid turned inside out. That cannot be told, and clean leaves it as it is' if n else ': clean(inside=...) does nothing with it'), way('Close the skin first (mesh_check names the open edges), then look again')))
    return out


def _face_out(bm, inside, nest, order):
    """Turn faces the same way, piece by piece, and say what was done (or None). A piece is touched only if it needs it: a closed
    piece is turned outward, but one that lies inside another closed piece may be the wall of a hollow, which faces inward (turned out, a
    slicer fills the hollow), or a solid core: it keeps its side, or with inside='hollow' faces inward and outward by turns, by how many pieces are around it, where
    those hold each other. A model that faces inward with all that is in it is turned as a whole. What may be a room, or has a camera in it, keeps its side with all that
    stands in it, and so does a piece inside a skin with a hole. An open piece (a floor, a curtain, a leaf) has no outside, so where its faces disagree the larger part
    of its area decides and the rest follow, and where they agree it is left facing the way it came."""
    fixed = flipped = sheets = walls = 0; parts, shut, around, poke, loose = nest; back = []
    wrong = [sum(1 for e in {e for f in part for e in f.edges} if len(e.link_faces) == 2 and not e.is_contiguous) for part in parts]
    was = {f: f.normal.copy() for i, part in enumerate(parts) if wrong[i] and not shut[i] for f in part}
    if any(wrong): bmesh.ops.recalc_face_normals(bm, faces=[f for i, part in enumerate(parts) if wrong[i] for f in part]); bm.normal_update()       # all pieces at once, like the turning below: each call goes through the whole mesh
    for i, part in enumerate(parts):
        fixed += wrong[i]
        if shut[i]:
            before = i in order.inward; held = around[i] | poke[i]; now = _volume(part) < 0 if wrong[i] else before
            if order.apart(i): want = before
            elif inside == 'hollow' and around[i] and not poke[i] and _in_line(around[i], around): want = len(order.depth(i)) % 2 == 1
            elif held: want = before and not order.turns(i)
            else: want = before and bool(loose[i])
            if now != want: back += part
            if before != want and not wrong[i]: flipped += not held; walls += bool(held)
        elif wrong[i]:
            if sum(f.calc_area() * f.normal.dot(was[f]) for f in part) < 0: back += part
            sheets += 1
    if back: bmesh.ops.reverse_faces(bm, faces=back)
    if not (fixed or flipped or walls): return None
    bm.normal_update()
    return 'turned its faces the same way' + (f' ({fixed} edges lay between faces that disagreed' + (f'; on {sheets} open pieces, which have no outside, the larger part decided the side' if sheets else '') + ')' if fixed else '') + (f' ({flipped} closed pieces were inside out)' if flipped else '') + (f' (turned {walls} that lie inside another)' if walls else '')


def _inside_and_out(o, bm, inside, eyes):
    """Turn what faces the wrong way and, if asked, delete what is hidden. eyes: the cameras, in the world. Returns sentences. What is deleted can be all that
    spoke for a room, so then it looks again: a second call of clean must find nothing new."""
    said = []; left = None
    while True:
        bm.normal_update(); nest = _nested(bm); parts, _, around, poke, loose = nest; inward = {i for i in around if _volume(parts[i]) < 0}; walls = sorted(inward.union(*around.values(), *poke.values()))
        near = [o.matrix_world.inverted_safe() @ p for p in eyes]; order = _Order(around, poke, inward, _watched(near, dict(zip(walls, mesh_check._solid([parts[i] for i in walls])))) if near and walls else [])
        turned = _face_out(bm, inside, nest, order)
        if turned: said.append(turned)
        if inside == 'hollow' and (n := sum(1 for i in around if loose[i] and not around[i])): left = LEAKY.format(_many(n))
        if inside != 'remove': break
        if turned: order = _Order(around, poke, {i for i in around if _volume(parts[i]) < 0}, order.eyes)
        gone, left = _never_seen(o, bm, nest, order)         # after the turning
        if gone: said.append(gone)
        if not (gone and order.rooms): break
    return said + [left] * bool(left)


def _local(o):
    """A child's place under its parent, as one matrix, so that it can be applied like a parentless object's."""
    if o.parent is None: return
    o.matrix_basis = o.matrix_parent_inverse @ o.matrix_basis; o.matrix_parent_inverse = Matrix.Identity(4)


def clean(objects=None, size=None, ground=False, quads=False, keep=True, quiet=False, inside='keep'):
    """The repairs that cannot spoil a model, each one listed. Returns (done, rows): done is a list of sentences, rows is report()
    after the repairs, which is what is left for a person to decide.

    Does: scale the whole set by a unit factor when size=(lo, hi) is given and a common unit explains the difference; apply turn
    and scale; merge points that lie on each other; delete loose points and faces without area; turn faces the same way, outward;
    remove empty material slots and merge materials that are copies of each other; delete FBX leaf bones that deform nothing;
    choose an action's slot when exactly one fits. With ground=True it stands the set on z = 0, with quads=True it joins triangles
    into quads where the result is flat and square enough.

    inside: what to do with a closed piece that lies whole inside another one. 'keep' leaves it the way it faces. 'hollow' turns it into the wall
    of a hollow (and a piece inside that into a solid again). 'remove' deletes it, for a game or a picture, unless something may show it: a material that is not certainly
    opaque, a camera beside it, modifiers or bones. A skin that faces inward and holds something that faces outward may be a room or a sky dome: it is left with
    all that stands in it, whatever inside says, with its walls round it too. What still loses its contents is a room whose skin faces outward, without walls and without a camera
    in it: that looks like any other shell. Cameras count where they stand when clean is called. A piece in a skin with a hole is left.
    A hollow print wants 'keep' or 'hollow'; report() says what is there.

    Leaves, and reports: anything animated or keyed (applying a scale under keys moves the animation); meshes with shape keys or
    shared by several objects; the file's own normals; missing and poor pictures; too many materials or bones; two objects in the
    same place (which one is the copy is not for a script to say); empties; two-sided cards (two faces on the same places, facing
    opposite ways: their points stay doubled, or one side would go); an open piece whose faces agree (it has no outside to turn to).

    Each mesh is kept as it arrived, as "<mesh>.as_imported", unless keep=False: the points as the file gave them, before any turn
    or scale was applied, to compare with or to take normals and UV maps from. No object uses the copies, so no exporter writes
    them and no check or merge reads them; they are saved with the .blend, double what its meshes weigh, and keep alive the
    materials a merge replaced. They are not an undo: import the file again for that. discard() removes them."""
    if inside not in INSIDE: raise ValueError(f'clean: inside is one of {", ".join(INSIDE)}, not {inside!r}')
    objects = list(objects or bpy.context.scene.objects); done = []; meshes = [o for o in objects if o.type == 'MESH']
    if keep:
        kept = faces = 0
        for me in {o.data for o in meshes}:
            if not me.name.endswith(KEPT) and _kept_name(me) not in bpy.data.meshes:
                c = me.copy(); c.name = _kept_name(me); c.use_fake_user = True; kept += 1; faces += len(me.polygons)
        if kept: done.append(f'kept {kept} meshes as they arrived ({faces} faces), named <mesh>{KEPT}: to compare with, not an undo. They double the mesh data in the file until intake.discard()')
    moving = [o for o in objects if _animated(o)]
    roots = [o for o in objects if o.parent is None or o.parent not in objects]
    box = _box(objects); eyes = {o: _eyes(o) for o in meshes}; stood = {o: o.matrix_world.copy() for o in meshes}       # a camera stands where it stands to the model as it arrived
    if size and box:
        u = unit(max(box[1] - box[0]), size)
        if u and not moving:
            for o in roots: o.matrix_basis = Matrix.Scale(u[0], 4) @ o.matrix_basis
            bpy.context.view_layer.update(); done.append(f'the set: scaled by {u[0]:g}, as drawn in {u[1]} (largest side {max(box[1] - box[0]):.4g} m before, {max(box[1] - box[0]) * u[0]:.4g} m now)')
    for o in meshes: moved = o.matrix_world @ stood[o].inverted_safe(); eyes[o] = [moved @ p for p in eyes[o]]
    order = []; todo = list(roots)
    while todo: o = todo.pop(0); order.append(o); todo += [c for c in o.children if c in objects]
    for o in order:                                         # parents first, so that a child takes over what its parent gave up
        if o in moving or (o.type == 'ARMATURE' and any(_animated(c) for c in o.children)) or (o.type == 'MESH' and o.data.users > 1 + (1 if o.data.use_fake_user else 0)) or (o.type == 'MESH' and o.data.shape_keys): continue
        if o.type not in ('MESH', 'ARMATURE', 'EMPTY'): continue
        _local(o); _apply(o, done)
    bpy.context.view_layer.update(); told = set()
    for o in meshes:
        me = o.data
        if not me.polygons: continue                        # a point cloud, whose points are all "loose"
        if bar := _barred(o):
            if inside != 'keep' and me not in told and any(map(any, _enclosed(*_closed(me)[::2]))): done.append(f'{o.name}: inside="{inside}" did nothing here, because {bar}')
            told.add(me)
            continue
        bm = bmesh.new(); bm.from_mesh(me); side = mesh_check._span(bm); said = []
        merge, _, _ = mesh_check.merge_map(bm, side * 1e-5)          # two-sided cards and parts that only touch keep their doubled points: see mesh_check.merge_map
        if merge: bmesh.ops.weld_verts(bm, targetmap=merge); said.append(f'merged {len(merge)} points that lay on each other')
        flat = len(bm.faces)
        for _ in range(3):                                  # one pass can leave a sliver beside the one it took
            n = len(bm.faces); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=side * 1e-6)
            if len(bm.faces) == n: break
        flat -= len(bm.faces)
        if flat > 0: said.append(f'dissolved {flat} faces without area')
        loose = [v for v in bm.verts if not v.link_faces]                       # after the dissolve: what a face without area leaves behind is loose too
        if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS'); said.append(f'deleted {len(loose)} loose points')
        said += _inside_and_out(o, bm, inside, eyes[o])
        if quads:
            tri = sum(1 for f in bm.faces if len(f.verts) == 3)
            if tri: bmesh.ops.join_triangles(bm, faces=bm.faces, angle_face_threshold=math.radians(2), angle_shape_threshold=math.radians(40)); left = sum(1 for f in bm.faces if len(f.verts) == 3); said.append(f'joined triangles into quads: {tri} triangles before, {left} left')
        if said: bm.to_mesh(me); me.update()
        bm.free()
        groups = _copies(o)
        if groups:
            to = {}
            for g in groups: to.update({i: g[0] for i in g[1:]})
            for p in me.polygons:
                if p.material_index in to: p.material_index = to[p.material_index]
            said.append(f'merged {len(to)} materials that were copies into {len(groups)}')
        drop = sorted({i for i, s in enumerate(o.material_slots) if s.material is None} | (set(to) if groups else set()), reverse=True)
        if drop:
            empty = sum(1 for i in drop if o.material_slots[i].material is None); keepers = [i for i in range(len(o.material_slots)) if i not in drop]; new = {old: k for k, old in enumerate(keepers)}
            index = [new.get(p.material_index, 0) for p in me.polygons]; mats = [o.material_slots[i].material for i in keepers]
            me.materials.clear(); [me.materials.append(m) for m in mats]
            for p, k in zip(me.polygons, index): p.material_index = k
            if empty: said.append(f'removed {empty} empty material slots')
        if said: done.append(f'{o.name}: ' + '; '.join(said))
    for rig in [o for o in objects if o.type == 'ARMATURE']:
        ends = _leaf_ends(rig)
        if ends and not _animated(rig):
            was = bpy.context.view_layer.objects.active
            with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
                bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
                for n in ends: rig.data.edit_bones.remove(rig.data.edit_bones[n])
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.context.view_layer.objects.active = was; done.append(f'{rig.name}: deleted {len(ends)} leaf bones that deformed nothing ({", ".join(ends[:3])}{" ..." if len(ends) > 3 else ""})')
    for o in objects:
        ad = o.animation_data
        if ad and ad.action and ad.action_slot is None and len(ad.action_suitable_slots) == 1: ad.action_slot = ad.action_suitable_slots[0]; done.append(f'{o.name}: chose the only slot of its action "{ad.action.name}"')
    if ground:
        bpy.context.view_layer.update(); box = _box(objects)
        if box and abs(box[0].z) > 1e-6 and not moving:
            for o in roots: o.location.z -= box[0].z
            bpy.context.view_layer.update(); done.append(f'the set: moved {-box[0].z:+.4g} m so that its lowest point stands on z = 0')
    rows = report(objects, size=size, quiet=True)
    if moving:
        who = f'{", ".join(o.name for o in moving[:4])}{" ..." if len(moving) > 4 else ""}'
        rows[-1][1].append(should(f'{who} is animated or read from a cache, so no turn, scale, unit or move to the ground was applied to the set: keys hold positions measured in the old scale', 'Put the size right in the program it came from and export again, or scale the keys by hand', object=who, check='intake.clean'))
    if not quiet:
        print('Done:'); [print('  -', d) for d in done] if done else print('  nothing needed doing')
        left = [(n, notes) for n, notes in rows if notes]
        print('Left for you:' if left else 'Nothing is left.')
        for name, notes in left: print(f'  {name}'); finding.show(notes)
    return done, rows


if __name__ == '__main__':
    finding.command(report)
