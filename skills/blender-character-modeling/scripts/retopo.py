"""Retopology by hand in Blender's window, set up the same way every time, and finished in the right order.

    import retopo as r
    low = r.setup(sculpt)            # a first quad on the front of the sculpt: mirrored with clipping, snapping to the surface, laid on it by a Shrinkwrap
    ...                              # draw in the window: extrude edges, rings round the eyes and mouth first (references/topology.md)
    r.finish(low)                    # apply Mirror (the middle welded), preview subdivision away, Shrinkwrap; checks the middle and the distance

For a skin that a script can lay by itself, use quads.skin (even quads, no loops for a face). Neither changes the sculpt.
"""
import json
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'retopo.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import finding, mesh_check, quads
from finding import must, note, should

OFFSET = .004       # how far above the sculpt the drawn mesh is held while drawing, as a share of the sculpt's size
MIDDLE = .005       # a point of the border this near the mirror plane, as a share of the size, belongs to the middle line


def _apply(obj, name):
    quads._only(obj); bpy.ops.object.modifier_apply(modifier=name)


def _tools():
    ts = bpy.context.scene.tool_settings
    return {'use_snap': ts.use_snap, 'use_snap_translate': ts.use_snap_translate, 'base': sorted(ts.snap_elements_base), 'individual': sorted(ts.snap_elements_individual)}


def _put_back(was):
    ts = bpy.context.scene.tool_settings
    ts.use_snap, ts.use_snap_translate = was['use_snap'], was['use_snap_translate']
    ts.snap_elements_base = set(was['base'])
    if was['individual']: ts.snap_elements_individual = set(was['individual'])


def _home(sculpt):
    """A collection of the sculpt that is switched on in the view layer, to put the new object in."""
    on = set()
    def walk(layer):
        if layer.exclude or layer.hide_viewport or layer.collection.hide_viewport: return
        on.add(layer.collection)
        for child in layer.children: walk(child)
    walk(bpy.context.view_layer.layer_collection)
    return next((c for c in sculpt.users_collection if c in on), bpy.context.scene.collection)


def setup(sculpt, offset=None, preview=1, name=None, middle=0.0, quiet=False):
    """A new object to draw the retopology on: one quad on the front (the sculpt's own -Y) just right of its middle, with Mirror (clipping and
    merging), a Subdivision to preview (`preview` levels) and a Shrinkwrap that keeps it `offset` above the surface (0.4 % of the size
    unless given). The mirror plane is the sculpt's own X, through its origin and turned as it is; middle= moves it that far along that axis,
    in metres. A sculpt whose sides do not match there is said. Turns snapping to faces on, each element projected (finish puts the former
    settings back). The object is active, with a wire over a colour that shows when the viewport colours by Object. The sculpt is not
    changed. Returns the object."""
    bpy.context.view_layer.update()
    if sculpt.name not in bpy.context.view_layer.objects: raise ValueError(f'{sculpt.name} is in a collection that is left out of the view layer: switch it on, then set up')
    if sculpt.type not in ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT'): raise ValueError(f'{sculpt.name} is a {sculpt.type.lower()}, with no surface to draw on')
    if not sculpt.visible_get(): raise ValueError(f'{sculpt.name} is hidden, and nothing can be drawn on what is not seen: show it, then set up')
    me = quads._evaluated(sculpt)
    if not me.polygons: bpy.data.meshes.remove(me); raise ValueError(f'{sculpt.name} has no faces to draw on')
    size = quads._size(me); lo = Vector(map(min, zip(*(v.co for v in me.vertices)))); hi = Vector(map(max, zip(*(v.co for v in me.vertices))))
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    step = max(1, len(me.vertices) // 4000); off = sorted(tree.find_nearest(Vector((2 * middle - v.co.x, v.co.y, v.co.z)))[3] for v in (me.vertices[i] for i in range(0, len(me.vertices), step))); bpy.data.meshes.remove(me)
    z, w = (lo.z + hi.z) / 2, .06 * size; offset = OFFSET * size if offset is None else offset

    def on(x, up):
        p = Vector((x, lo.y - size, up)); hit = tree.ray_cast(p, Vector((0, 1, 0)))[0]
        return hit if hit is not None else tree.find_nearest(p)[0]
    pts = [on(middle, z), on(middle + w, z), on(middle + w, z + w), on(middle, z + w)]
    data = bpy.data.meshes.new(name or sculpt.name + ' retopo')
    data.from_pydata([(0 if i in (0, 3) else p.x - middle, p.y - offset, p.z) for i, p in enumerate(pts)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(data.name, data); _home(sculpt).objects.link(o)
    W = sculpt.matrix_world; o.matrix_world = Matrix.Translation(W.translation) @ W.to_quaternion().to_matrix().to_4x4() @ Matrix.Translation((middle, 0, 0))
    m = o.modifiers.new('Mirror', 'MIRROR'); m.use_clip = True; m.use_mirror_merge = True; m.merge_threshold = size * .001
    s = o.modifiers.new('Preview', 'SUBSURF'); s.levels = preview; s.render_levels = preview
    w_ = o.modifiers.new('Shrinkwrap', 'SHRINKWRAP'); w_.target = sculpt; w_.wrap_method = 'NEAREST_SURFACEPOINT'; w_.wrap_mode = 'ABOVE_SURFACE'; w_.offset = offset
    w_.show_in_editmode = True; w_.show_on_cage = True
    sc = bpy.context.scene
    if 'retopo tools' not in sc: sc['retopo tools'] = json.dumps(_tools())      # what they were before the first set-up, kept until the last is finished
    o['retopo'] = 'drawing'
    o.color = (.1, .55, 1, 1); o.show_wire = True; o.show_in_front = True
    ts = bpy.context.scene.tool_settings; ts.use_snap = True; ts.snap_elements_individual = {'FACE_PROJECT'}; ts.use_snap_translate = True
    quads._only(o); o.data.polygons.foreach_set('use_smooth', [True]); bpy.context.view_layer.update()
    N = []
    if off[int(.99 * (len(off) - 1))] > quads.TOLERANCE * size:
        N.append(should(f'{sculpt.name} is not the same on both sides of the mirror plane of {o.name}, and a mirrored mesh cannot follow it', 'Put its origin on its middle, or pass middle=; a sculpt that is lopsided on purpose wants no Mirror: delete the modifier'))
    finding.done(N, o.name, 'retopo.setup', quiet, f'{o.name}: ready to draw on {sculpt.name}')
    return o


def finish(low, subdivide=0, offset=0.0, quiet=False):
    """Make the drawn mesh final, in the order that keeps it whole: points of the border near the mirror plane are put on it and Mirror is
    applied (so the middle welds), the preview subdivision is removed (or applied with `subdivide` levels, for a denser mesh), then the
    Shrinkwrap lays it on the sculpt (`offset` above it), and the middle stays in the middle. The snap settings and the colour go back to
    what they were before setup. Returns {'low', 'faces', 'welded': points moved onto the plane, 'missed', 'added', 'lost' (quads.compare
    against the sculpt), 'notes'}: open middle line, anything not a quad, and what of the sculpt it does not cover yet. The sculpt is not
    changed."""
    if low.mode != 'OBJECT': quads._only(low); bpy.ops.object.mode_set(mode='OBJECT')
    mods = {k: next((m for m in low.modifiers if m.type == k), None) for k in ('MIRROR', 'SUBSURF', 'SHRINKWRAP')}
    mirror, sub, wrap = mods['MIRROR'], mods['SUBSURF'], mods['SHRINKWRAP']
    if low.get('retopo') == 'finished' and not wrap: raise ValueError(f'{low.name} is finished already: there is nothing left to apply')
    if not wrap or not wrap.target: raise ValueError(f'{low.name} has no Shrinkwrap to a sculpt: start with retopo.setup(sculpt)')
    if low.data.shape_keys: raise ValueError(f'{low.name} has shape keys, and a modifier cannot be applied under them: finish it first, add the shapes after')
    if not low.data.polygons: raise ValueError(f'{low.name} has no faces: draw the mesh, then finish')
    sculpt = wrap.target; size = max(sculpt.dimensions) or 1; notes = []; welded = 0
    if low.data.users > 1: low.data = low.data.copy()
    if mirror:
        bm = bmesh.new(); bm.from_mesh(low.data); over = sum(v.co.x < -MIDDLE * size for v in bm.verts)
        for v in bm.verts:
            if (v.is_boundary or not v.link_faces) and abs(v.co.x) < MIDDLE * size and v.co.x: v.co.x = 0; welded += 1
        bm.to_mesh(low.data); bm.free()
        if over: notes.append(must(f'{over} points of {low.name} lie on the far side of the mirror plane, so mirroring lays faces over each other', 'Delete them, or move them back to the plane'))
        _apply(low, mirror.name)
    if sub:
        if subdivide: sub.levels = subdivide; sub.render_levels = subdivide; _apply(low, sub.name)
        else: low.modifiers.remove(sub)
    middle = [v.index for v in low.data.vertices if abs(v.co.x) < 1e-6 * size] if mirror else []
    wrap.offset = offset; wrap.wrap_mode = 'ABOVE_SURFACE' if offset else 'ON_SURFACE'; _apply(low, wrap.name)
    if middle:                                              # onto the sculpt again, but only along the plane: x = 0 alone would lift them off it
        bpy.context.view_layer.update(); target = quads._world(sculpt); target.transform(low.matrix_world.inverted())
        tree = BVHTree.FromPolygons([v.co.copy() for v in target.vertices], [tuple(p.vertices) for p in target.polygons]); bpy.data.meshes.remove(target)
        for i in middle:
            p = low.data.vertices[i].co.copy()
            for _ in range(8):
                hit, n = tree.find_nearest(p)[:2]; p = hit + n * offset; p.x = 0
            low.data.vertices[i].co = p
    bm = bmesh.new(); bm.from_mesh(low.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); still = sum(e.is_boundary for e in bm.edges)
    if not still and bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])          # the guess which way is out can be wrong
    bm.to_mesh(low.data); bm.free()
    low.show_in_front = False; low.show_wire = False; low.color = (1, 1, 1, 1); low.data.update()
    low['retopo'] = 'finished'; sc = bpy.context.scene
    if 'retopo tools' in sc and not any(o.get('retopo') == 'drawing' for o in sc.objects): _put_back(json.loads(sc['retopo tools'])); del sc['retopo tools']
    notes += mesh_check._plain(low) + mesh_check.middle(low, mirrored=True if mirror else None, quiet=True) + mesh_check.topology(low, quiet=True)['notes']
    if still and not any('open edges' in n for n in notes): notes.append(note(f'{still} edges of {low.name} are open', 'Right at an opening that is meant; else draw the missing faces'))
    r = quads.compare(low, sculpt, quiet=True); notes += r['notes']
    finding.done(notes, low.name, 'retopo.finish', quiet, f'{low.name}: {len(low.data.polygons):,} faces on {sculpt.name}, {still} open edges, missed {r["missed"]["max_percent"]:.2f} % of the size ({r["missed"]["max_mm"]:.3g} mm) at most')
    return {'low': low, 'faces': len(low.data.polygons), 'welded': welded, **{k: r[k] for k in ('missed', 'added', 'lost')}, 'notes': notes}
