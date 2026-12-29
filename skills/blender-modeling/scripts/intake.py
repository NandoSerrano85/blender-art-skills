"""What arrives with a model made elsewhere, and the safe repairs. A downloaded house, an exported figure, a scan or a printable part
comes in at the wrong size, turned, in pieces, inside out in places and with materials nobody would have made by hand. Run this
before anything else touches it: bevels, materials, scattering, rigging and simulation all go wrong on what it finds.

    import intake
    objs = intake.load('house.obj')                    # by the file's ending (.blend: appends its objects); Collada is refused with the reason
    rows = intake.report(objs, size=(6, 15))           # [(name, [notes])]; size = the range in metres its largest side should be in
    done, rows = intake.clean(objs, size=(6, 15))      # the safe repairs, every one listed; rows = what is left for a person

Nothing is changed without being listed, and clean() keeps each mesh as it arrived (a copy named "<mesh>.as_imported") unless told
keep=False. What it will not do by itself is in clean()'s docstring. Record where the model came from and its licence in SOURCES.json.
"""
import math, os, re
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'intake.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
import mesh_check

THE_SET = '(the set)'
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
    before = set(bpy.data.objects); mod, name = READERS[ext].split('.')
    getattr(getattr(bpy.ops, mod), name)(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    junk = [o for o in new if o.type == 'MESH' and not o.users_collection]       # the glTF importer's bone shapes: in the file's data, in no collection
    return [o for o in new if o not in junk]


# ------------------------------------------------------------------ measuring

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


def _animated(o): return bool(o.animation_data and (o.animation_data.action or o.animation_data.drivers or o.animation_data.nla_tracks))


def _leaf_ends(rig):
    """Bones an FBX exporter adds at the tip of every chain: named *_end, no children, and no mesh weighted to them."""
    used = {g.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) for g in o.vertex_groups}
    return [b.name for b in rig.data.bones if b.name.lower().endswith('_end') and not b.children and b.name not in used]


# ------------------------------------------------------------------ the report

def report(objects=None, size=None, quiet=False):
    """[(name, [notes])] for everything that arrived, with a last row named '(the set)' for what concerns them together. An empty
    list of notes means nothing was found. size=(smallest, largest): the range in metres that the largest side of the whole set
    should lie in (a house: (6, 15); a chair: (.7, 1.2)); without it only absurd sizes are reported."""
    objects = list(objects or bpy.context.scene.objects); rows = {o.name: [] for o in objects}; whole = []
    meshes = [o for o in objects if o.type == 'MESH']
    for name, _, notes in (mesh_check.check(meshes, quiet=True)[0] if meshes else ()):      # an empty list would mean "the whole scene" there
        rows[name] += [n for n in notes if not any(a in n for a in ADVICE)]
    for o in objects:
        notes = rows[o.name]; s = o.scale
        if max(abs(x - 1) for x in s) > 1e-3:
            what = 'the rig' if o.type == 'ARMATURE' else 'an empty that other things hang from' if o.type == 'EMPTY' and o.children else 'the object'
            notes.append(f'scale is {s.x:.4g}, {s.y:.4g}, {s.z:.4g} on {what} and not applied: bevels, modifiers, physics and export all read it wrong. Apply it (clean does, where nothing is animated)')
        if o.type in ('MESH', 'ARMATURE', 'EMPTY') and _turned(o) and not _animated(o):
            deg = [round(math.degrees(a)) for a in o.rotation_euler] if o.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE') else [round(math.degrees(a)) for a in o.rotation_quaternion.to_euler()]
            notes.append(f'turned {deg[0]}, {deg[1]}, {deg[2]} degrees and the turn is not applied: an importer stands a model up by turning the object, so its own up is not up. Apply the rotation (clean does)')
        if o.type == 'MESH':
            me = o.data
            if me.has_custom_normals: notes.append('carries its own normals from the file: smooth by angle, Weighted Normal and a bevel will not show until they are cleared (mesh.customdata_custom_splitnormals_clear), and they are wrong once the mesh is edited')
            tri = sum(1 for p in me.polygons if len(p.vertices) == 3)
            if me.polygons and tri == len(me.polygons) and tri > 12: notes.append(f'all {tri} faces are triangles: fine for a game or a print, but subdivision, loop cuts and bevels need quads. clean(quads=True) joins what it can')
            slots = [sl.material for sl in o.material_slots]
            if any(m is None for m in slots) and any(slots): notes.append(f'{sum(1 for m in slots if m is None)} empty material slots: remove them (clean does)')
            if len([m for m in slots if m]) > MANY_MATERIALS: notes.append(f'{len([m for m in slots if m])} materials on one object: each is a draw call and a thing to keep in step. Merge the copies, then bake the rest to one set (material_check.merge)')
            for g in _copies(o): notes.append(f'{len(g)} materials are copies of one another ({", ".join(o.material_slots[i].material.name for i in g[:4])}{" ..." if len(g) > 4 else ""}): change one and the rest stay behind. Merge them (clean does)')
            side = max(o.dimensions)
            for m in {m for m in slots if m}:
                for img in _pictures(m):                    # missing: a size of 0 is the sign on every Blender 5; has_data stays True for a missing file on 5.0
                    if img.source == 'FILE' and not img.packed_file and not img.size[0]: notes.append(f'the picture "{img.name}" of material "{m.name}" is not there ({img.filepath or "no path"}): the surface renders pink or plain. Find the file or give the material a colour')
                    elif img.size[0] and side > 0 and max(img.size) / side < PIXELS_PER_METRE: notes.append(f'the picture "{img.name}" is {img.size[0]} x {img.size[1]} on an object {side:.2g} m across ({max(img.size) / side:.0f} pixels a metre): it shows as blur or blocks. Replace it: a poor picture is worse than none')
                    if img.is_dirty and not img.packed_file: notes.append(f'the picture "{img.name}" exists only in memory: save or pack it, or it is lost when Blender closes')
                if _pictures(m) and not me.uv_layers: notes.append(f'material "{m.name}" uses a picture and the mesh has no UV map: the picture cannot be placed')
            if any(m.type == 'NODES' and m.node_group and m.node_group.name.startswith('Auto Smooth') for m in o.modifiers):
                notes.append('has a modifier named "Auto Smooth": the Auto Smooth switch of a file older than Blender 4.1, turned into a modifier at the end of the stack. Anything added after it (a bevel, Weighted Normal) undoes it: apply it, or remove it and shade smooth by angle (build.smooth_by_angle)')
            old = tuple(o.get('intake_saved_by', ()))
            if old and old < (4, 0) and any(n.type == 'BSDF_PRINCIPLED' for m in slots if m and m.node_tree for n in m.node_tree.nodes):
                notes.append(f'its materials were made in Blender {old[0]}.{old[1]}: the Principled shader was rebuilt in 4.0 and old values were converted, not kept (measured on a 3.6 file: Subsurface 0.3 arrives as Subsurface Weight 1.0, Clearcoat 0.5 as Coat Weight 0.125, Sheen 0.4 as Sheen Weight 0.08). Look at subsurface, coat and sheen again')
        if o.type == 'ARMATURE':
            layers = [c.name for c in o.data.collections_all if re.fullmatch(r'Layer \d+', c.name)]
            if layers: notes.append(f'bone collections named {", ".join(layers[:4])}{" ..." if len(layers) > 4 else ""}: the numbered bone layers of a file older than Blender 4.0. Name them for what they hold (deform, controls, face), nothing else says it')
            n = len(o.data.bones); ends = _leaf_ends(o)
            if ends: notes.append(f'{len(ends)} bones named *_end that deform nothing ({", ".join(ends[:3])}{" ..." if len(ends) > 3 else ""}): FBX export adds one at the tip of every chain. Delete them (clean does)')
            if n - len(ends) > MANY_BONES: notes.append(f'{n - len(ends)} bones: a figure from a parametric tool brings a dense lattice of face bones. Keep them only if the face will be animated; a game rig usually carries far fewer')
        ad = o.animation_data
        if ad and ad.action and any(s.name_display == 'Legacy Slot' for s in ad.action.slots):
            notes.append(f'the action "{ad.action.name}" was made before Blender 4.4: its one slot is named "Legacy Slot". It plays, but a second object given this action takes the same slot and the same curves; rename the slot after what it moves')
        if ad and ad.action and ad.action_slot is None: notes.append(f'has the action "{ad.action.name}" and no slot of it: nothing will play. Choose a slot (clean does when exactly one fits)')
        if o.type == 'EMPTY' and not o.children and not _animated(o): notes.append('an empty with nothing under it: left over from the file, delete it unless it marks a place')
    box = _box(objects)
    if box:
        lo, hi = box; largest = max(hi - lo); height = hi.z - lo.z
        if size:
            u = unit(largest, size); several = units(largest, size)
            if u: whole.append(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}: it looks drawn in {u[1]}. Scale everything by {u[0]:g} (clean(size=...) does)')
            elif len(several) > 1: whole.append(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}: it could be drawn in ' + ' or '.join(f'{name} ({largest * f:.3g} m)' for f, name in several) + '. The size given is too wide to tell: give a narrower one, or measure one known length')
            elif not size[0] <= largest <= size[1]: whole.append(f'the largest side is {largest:.4g} m, expected {size[0]:g} to {size[1]:g}, and no common unit explains it: measure one known length and scale by hand')
        elif not 0.001 <= largest <= 500: whole.append(f'the largest side is {largest:.4g} m: one unit is one metre here, so the file was drawn in another unit. Say what size it should be (size=...)')
        if height > 0 and abs(lo.z) > 0.02 * height: whole.append(f'the lowest point is at z = {lo.z:.3g} m: it does not stand on the ground. clean(ground=True) puts it there; leave it if it hangs or floats on purpose')
    if len(meshes) > MANY_OBJECTS: whole.append(f'{len(meshes)} separate meshes: join those that share a material and never move apart, or the scene is slow to handle')
    numbered = [o.name for o in objects if len(o.name) > 4 and o.name[-4] == '.' and o.name[-3:].isdigit()]
    if len(numbered) >= 3: whole.append(f'{len(numbered)} names end in a number such as {numbered[0]}: the file had clashing names. Rename what will be handed on')
    out = [(o.name, list(dict.fromkeys(rows[o.name]))) for o in objects] + [(THE_SET, whole)]
    if not quiet:
        for name, notes in out:
            if notes: print(f'  {name}'); [print('     -', n) for n in notes]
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


def _local(o):
    """A child's place under its parent, as one matrix, so that it can be applied like a parentless object's."""
    if o.parent is None: return
    o.matrix_basis = o.matrix_parent_inverse @ o.matrix_basis; o.matrix_parent_inverse = Matrix.Identity(4)


def clean(objects=None, size=None, ground=False, quads=False, keep=True, quiet=False):
    """The repairs that cannot spoil a model, each one listed. Returns (done, rows): done is a list of sentences, rows is report()
    after the repairs, which is what is left for a person to decide.

    Does: scale the whole set by a unit factor when size=(lo, hi) is given and a common unit explains the difference; apply turn
    and scale; merge points that lie on each other; delete loose points and faces without area; turn faces the same way, outward;
    remove empty material slots and merge materials that are copies of each other; delete FBX leaf bones that deform nothing;
    choose an action's slot when exactly one fits. With ground=True it stands the set on z = 0, with quads=True it joins triangles
    into quads where the result is flat and square enough.

    Leaves, and reports: anything animated or keyed (applying a scale under keys moves the animation); meshes with shape keys or
    shared by several objects; the file's own normals; missing and poor pictures; too many materials or bones; two objects in the
    same place (which one is the copy is not for a script to say); empties. Each mesh is kept as it arrived, as "<mesh>.as_imported",
    unless keep=False."""
    objects = list(objects or bpy.context.scene.objects); done = []; meshes = [o for o in objects if o.type == 'MESH']
    if keep:
        for me in {o.data for o in meshes}:
            if not me.name.endswith('.as_imported') and me.name + '.as_imported' not in bpy.data.meshes:
                c = me.copy(); c.name = me.name + '.as_imported'; c.use_fake_user = True
        if meshes: done.append(f'kept {len({o.data for o in meshes})} meshes as they arrived, named <mesh>.as_imported')
    moving = [o for o in objects if _animated(o)]
    roots = [o for o in objects if o.parent is None or o.parent not in objects]
    box = _box(objects)
    if size and box:
        u = unit(max(box[1] - box[0]), size)
        if u and not moving:
            for o in roots: o.matrix_basis = Matrix.Scale(u[0], 4) @ o.matrix_basis
            bpy.context.view_layer.update(); done.append(f'the set: scaled by {u[0]:g}, as drawn in {u[1]} (largest side {max(box[1] - box[0]):.4g} m before, {max(box[1] - box[0]) * u[0]:.4g} m now)')
    order = []; todo = list(roots)
    while todo: o = todo.pop(0); order.append(o); todo += [c for c in o.children if c in objects]
    for o in order:                                         # parents first, so that a child takes over what its parent gave up
        if o in moving or (o.type == 'ARMATURE' and any(_animated(c) for c in o.children)) or (o.type == 'MESH' and o.data.users > 1 + (1 if o.data.use_fake_user else 0)) or (o.type == 'MESH' and o.data.shape_keys): continue
        if o.type not in ('MESH', 'ARMATURE', 'EMPTY'): continue
        _local(o); _apply(o, done)
    bpy.context.view_layer.update()
    for o in meshes:
        me = o.data
        if me.shape_keys or me.users > 1 + (1 if me.use_fake_user else 0): continue
        bm = bmesh.new(); bm.from_mesh(me); side = max(o.dimensions) or 1; said = []
        merged = len(bm.verts); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=side * 1e-5); merged -= len(bm.verts)
        if merged: said.append(f'merged {merged} points that lay on each other')
        flat = len(bm.faces); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=side * 1e-6); flat -= len(bm.faces)
        if flat > 0: said.append(f'dissolved {flat} faces without area')
        loose = [v for v in bm.verts if not v.link_faces]                       # after the dissolve: what a face without area leaves behind is loose too
        if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS'); said.append(f'deleted {len(loose)} loose points')
        bm.normal_update(); wrong = sum(1 for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous)
        closed = bm.faces and all(e.is_manifold for e in bm.edges)
        if wrong or (closed and bm.calc_volume(signed=True) < 0): bmesh.ops.recalc_face_normals(bm, faces=bm.faces); said.append('turned its faces the same way, outward' + (f' ({wrong} edges lay between faces that disagreed)' if wrong else ' (it was inside out)'))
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
    if moving: rows[-1][1].append(f'{", ".join(o.name for o in moving[:4])}{" ..." if len(moving) > 4 else ""} is animated, so no turn, scale, unit or move to the ground was applied to the set: keys hold positions measured in the old scale. Put the size right in the program it came from and export again, or scale the keys by hand')
    if not quiet:
        print('Done:'); [print('  -', d) for d in done] if done else print('  nothing needed doing')
        left = [(n, notes) for n, notes in rows if notes]
        print('Left for you:' if left else 'Nothing is left.')
        for name, notes in left: print(f'  {name}'); [print('     -', n) for n in notes]
    return done, rows


if __name__ == '__main__':
    report()
