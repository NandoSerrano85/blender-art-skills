"""Retopology by hand in Blender's window, set up the same way every time, and finished in the right order.

    import retopo as r
    low = r.setup(sculpt)            # a first quad on the front of the sculpt: mirrored with clipping, snapping to the surface, laid on it by a Shrinkwrap
    ...                              # draw in the window: extrude edges, rings round the eyes and mouth first (references/topology.md)
    r.finish(low)                    # apply Mirror (the middle welded), preview subdivision away, Shrinkwrap; checks the middle and the distance

For a skin that a script can lay by itself, use quads.skin (even quads, no loops for a face). Neither changes the sculpt.
"""
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'retopo.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import finding, mesh_check, quads
from finding import must, note, should

OFFSET = .004       # how far above the sculpt the drawn mesh is held while drawing, as a share of the sculpt's size
MIDDLE = .005       # a point of the border this near the mirror plane, as a share of the size, belongs to the middle line


def _apply(obj, name):
    quads._only(obj); bpy.ops.object.modifier_apply(modifier=name)


def setup(sculpt, offset=None, preview=1, name=None):
    """A new object to draw the retopology on: one quad on the front (-Y) of the sculpt, just right of its middle, with Mirror (clipping and
    merging), a Subdivision to preview (`preview` levels) and a Shrinkwrap that keeps it `offset` above the surface (0.4 % of the size
    unless given). Turns snapping to faces on, each element projected. The object is active, wireframe drawn over a bright colour. The sculpt
    is not changed. Returns the object."""
    me = quads._world(sculpt); size = quads._size(me); lo = Vector(map(min, zip(*(v.co for v in me.vertices)))); hi = Vector(map(max, zip(*(v.co for v in me.vertices))))
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); bpy.data.meshes.remove(me)
    cx, z, w = (lo.x + hi.x) / 2, (lo.z + hi.z) / 2, .06 * size; offset = OFFSET * size if offset is None else offset

    def on(x, up):
        p = Vector((x, lo.y - size, up)); hit = tree.ray_cast(p, Vector((0, 1, 0)))[0]
        return hit if hit is not None else tree.find_nearest(p)[0]
    pts = [on(cx, z), on(cx + w, z), on(cx + w, z + w), on(cx, z + w)]
    data = bpy.data.meshes.new(name or sculpt.name + ' retopo')
    data.from_pydata([(0 if i in (0, 3) else p.x - cx, p.y - offset, p.z) for i, p in enumerate(pts)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(data.name, data); (sculpt.users_collection or [bpy.context.scene.collection])[0].objects.link(o); o.location = (cx, 0, 0)
    m = o.modifiers.new('Mirror', 'MIRROR'); m.use_clip = True; m.use_mirror_merge = True; m.merge_threshold = size * .001
    s = o.modifiers.new('Preview', 'SUBSURF'); s.levels = preview; s.render_levels = preview
    w_ = o.modifiers.new('Shrinkwrap', 'SHRINKWRAP'); w_.target = sculpt; w_.wrap_method = 'NEAREST_SURFACEPOINT'; w_.wrap_mode = 'ABOVE_SURFACE'; w_.offset = offset
    w_.show_in_editmode = True; w_.show_on_cage = True
    o.color = (.1, .55, 1, 1); o.show_wire = True; o.show_in_front = True
    ts = bpy.context.scene.tool_settings; ts.use_snap = True; ts.snap_elements_base = {'FACE'}; ts.snap_elements_individual = {'FACE_PROJECT'}
    ts.use_snap_translate = True
    quads._only(o); o.data.polygons.foreach_set('use_smooth', [True]); bpy.context.view_layer.update()
    return o


def finish(low, subdivide=0, offset=0.0, quiet=False):
    """Make the drawn mesh final, in the order that keeps it whole: points of the border near the mirror plane are put on it and Mirror is
    applied (so the middle welds), the preview subdivision is removed (or applied with `subdivide` levels, for a denser mesh), then the
    Shrinkwrap lays it on the sculpt (`offset` above it), and the middle stays in the middle. Returns {'low', 'faces', 'welded': points moved
    onto the plane, 'missed', 'added', 'lost' (quads.compare against the sculpt), 'notes'}: open middle line, anything not a quad, and what of
    the sculpt it does not cover yet. The sculpt is not changed."""
    if low.mode != 'OBJECT': quads._only(low); bpy.ops.object.mode_set(mode='OBJECT')
    mods = {k: next((m for m in low.modifiers if m.type == k), None) for k in ('MIRROR', 'SUBSURF', 'SHRINKWRAP')}
    mirror, sub, wrap = mods['MIRROR'], mods['SUBSURF'], mods['SHRINKWRAP']
    if not wrap or not wrap.target: raise ValueError(f'{low.name} has no Shrinkwrap to a sculpt: start with retopo.setup(sculpt)')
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
        target = quads._world(sculpt); tree = BVHTree.FromPolygons([v.co.copy() for v in target.vertices], [tuple(p.vertices) for p in target.polygons]); bpy.data.meshes.remove(target)
        for i in middle:
            v = low.data.vertices[i]; p = low.location + v.co
            for _ in range(8):
                hit, n = tree.find_nearest(p)[:2]; p = hit + n * offset; p.x = low.location.x
            v.co = p - low.location; v.co.x = 0
    bm = bmesh.new(); bm.from_mesh(low.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(low.data); bm.free()
    low.show_in_front = False; low.show_wire = False; low.data.update()
    notes += mesh_check.middle(low, mirrored=True if mirror else None, quiet=True) + mesh_check.topology(low, quiet=True)['notes']
    r = quads.compare(low, sculpt, quiet=True); notes += r['notes']
    finding.done(notes, low.name, 'retopo.finish', quiet, f'{low.name}: {len(low.data.polygons):,} faces on {sculpt.name}, missed {r["missed"]["max_mm"]:.2f} mm at most')
    return {'low': low, 'faces': len(low.data.polygons), 'welded': welded, **{k: r[k] for k in ('missed', 'added', 'lost')}, 'notes': notes}
