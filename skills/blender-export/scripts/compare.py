"""Does a material of a written file look like the same material of the scene?

The faces that carry it are rendered alone (the other faces of the mesh are made see-through, so shape and normals stay as they are), filling
the picture, from the side they look to and from behind, under the same light for both. No list of node set-ups is needed: what the exporter
dropped shows, whatever it was. What was not in view is said to be not seen, never to be sound."""
import math, os, tempfile, time
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'compare.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix, Vector

SIZE = 96
VIEWS = ((.6, -1.0, .55), (-.7, .9, .8))
APART, PATCH = .015, .04        # a mean difference over the thing, or this share of its pixels clearly different
SEEN = .05                      # the share of the picture the faces have to cover, in both files, to have been seen
BEHIND = (0, .7, .9)            # what the camera sees where there is nothing


def _stage():
    sc = bpy.data.scenes.new('export compare'); r = sc.render
    r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = SIZE; r.resolution_percentage = 100; r.use_compositing = r.use_sequencer = False
    sc.cycles.transparent_max_bounces = 128
    sc.cycles.samples, sc.cycles.seed, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling, sc.cycles.filter_width = 12, 5, False, False, 1.0
    r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_mode = 'RGB'
    w = bpy.data.worlds.new('export compare sky'); sc.world = w; nt = w.node_tree; nt.nodes.clear()
    def node(kind, **k):
        n = nt.nodes.new(kind)
        for a, v in k.items(): setattr(n, a, v)
        return n
    # behind the thing a loud colour, so that a hole shows; the light it gets is uneven, so that a shine and a roughness show
    where, split, sky, loud, pick, path, back, out = (node('ShaderNodeTexCoord'), node('ShaderNodeSeparateXYZ'), node('ShaderNodeMapRange'), node('ShaderNodeBackground'),
                                                     node('ShaderNodeMixShader'), node('ShaderNodeLightPath'), node('ShaderNodeBackground'), node('ShaderNodeOutputWorld'))
    nt.links.new(where.outputs['Generated'], split.inputs[0]); nt.links.new(split.outputs['Z'], sky.inputs['Value'])
    sky.inputs['From Min'].default_value, sky.inputs['From Max'].default_value, sky.inputs['To Min'].default_value, sky.inputs['To Max'].default_value = -.3, .9, .05, 1.1
    nt.links.new(sky.outputs[0], back.inputs['Color']); loud.inputs['Color'].default_value = (*BEHIND, 1)
    nt.links.new(path.outputs['Is Camera Ray'], pick.inputs[0]); nt.links.new(back.outputs[0], pick.inputs[1]); nt.links.new(loud.outputs[0], pick.inputs[2]); nt.links.new(pick.outputs[0], out.inputs['Surface'])
    sun = bpy.data.lights.new('export compare sun', 'SUN'); sun.energy, sun.angle = 2.5, math.radians(20)
    o = bpy.data.objects.new('export compare sun', sun); sc.collection.objects.link(o); o.rotation_euler = (math.radians(40), math.radians(25), 0)
    cam = bpy.data.cameras.new('export compare eye'); cam.type = 'ORTHO'
    sc.camera = bpy.data.objects.new('export compare eye', cam); sc.collection.objects.link(sc.camera)
    return sc


def _faces(mesh, index, matrix):
    """(the points used by the faces of slot `index`, where they stand; the mean way those faces look, by area). Points that no face uses are
    not in any file and would frame the two sides differently."""
    co = np.empty(len(mesh.vertices) * 3, np.float32); mesh.vertices.foreach_get('co', co); M = np.array(matrix)
    n = len(mesh.polygons)
    slot, total, corner = np.empty(n, np.int32), np.empty(n, np.int32), np.empty(len(mesh.loops), np.int32)
    mesh.polygons.foreach_get('material_index', slot); mesh.polygons.foreach_get('loop_total', total); mesh.loops.foreach_get('vertex_index', corner)
    mine = np.ones(n, bool) if index is None else np.minimum(slot, max(len(mesh.materials) - 1, 0)) == index
    used = np.unique(corner[np.repeat(mine, total)])
    if not len(used): return None, None
    points = co.reshape(-1, 3)[used] @ M[:3, :3].T + M[:3, 3]
    turn = Matrix(matrix).to_3x3().inverted_safe().transposed()
    look, area = Vector(), 0.0
    for i in np.flatnonzero(mine):
        p = mesh.polygons[int(i)]; w = turn @ p.normal
        if w.length > 1e-9: look += w.normalized() * p.area; area += p.area
    return points, (look / area if area else look)


def views(look):
    """From where to look at faces that look `look` on average: at them and from behind; all round, and from below, when they look every way."""
    if look is None or look.length < .3: return [Vector(d).normalized() for d in VIEWS] + [-Vector(d).normalized() for d in VIEWS]
    n = look.normalized(); side = n.orthogonal().normalized(); up = n.cross(side)
    return [(n + side * .35 + up * .25).normalized(), (-n - side * .35 + up * .25).normalized()]


def _hole():
    m = bpy.data.materials.new('export compare hole'); nt = m.node_tree; nt.nodes.clear()
    see, out = nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(see.outputs[0], out.inputs['Surface']); return m


def _long_way(u, v, right, up):
    """The long way of points seen at u, v, as a direction made of the camera's right and up; None when they have no long way."""
    flat_ = np.stack((u - u.mean(), v - v.mean())); spread, ways = np.linalg.eigh(flat_ @ flat_.T)
    if spread[1] <= 4 * spread[0]: return None
    long_ = right * float(ways[0, 1]) + up * float(ways[1, 1])
    # which end of the long way is which is not in the spread of the points: settle it, or two like sets of them come out turned
    return -long_ if (long_.dot(right) if abs(long_.dot(right)) > 1e-3 else long_.dot(up)) < 0 else long_


def _pictures(sc, mesh, matrix, index, itself, hole, looking, folder):
    """The views of the faces of slot `index` of a mesh (None: all of it), alone in the stage; with them the share of a picture they cover.
    itself: the object of the scene the mesh was worked out from, shown in its place so that what hangs on its own shape is as it renders."""
    points, _ = _faces(mesh, index, matrix)
    if points is None: return None, 0.0
    o = itself.copy() if itself else bpy.data.objects.new('export compare shown', mesh)
    if not itself: o.matrix_world = matrix
    o.hide_render = False; sc.collection.objects.link(o)
    try:
        for i, slot in enumerate(o.material_slots):             # on the slot of this object alone: the mesh and its materials are left as they are
            if index is not None and i != index: slot.link = 'OBJECT'; slot.material = hole
        lo, hi = Vector(points.min(0)), Vector(points.max(0))
        middle, across = (lo + hi) / 2, max((hi - lo).length, 1e-4)
        cam = sc.camera; cam.data.clip_start, cam.data.clip_end = across * .01, across * 20
        got, covers = [], 0.0
        once = np.unique(np.round(points, 4), axis=0, return_index=True)[1]
        for away in looking:
            cam.location = middle + away * across * 3; turn = (-away).to_track_quat('-Z', 'Y'); cam.rotation_euler = turn.to_euler()
            right, up = turn @ Vector((1, 0, 0)), turn @ Vector((0, 1, 0))
            u, v = points @ np.array(right), points @ np.array(up)
            # the camera is rolled to the long way of what it sees, so that a strip that lies slanted can be stretched to fill too
            # each place once: a file splits the points of a seam, and counting them twice turns the long way of a square
            long_ = _long_way(u[once], v[once], right, up)
            if long_:
                right, up = long_.normalized(), away.cross(long_).normalized()
                cam.rotation_euler = Matrix((right, up, away)).transposed().to_euler()
                u, v = points @ np.array(right), points @ np.array(up)
            wide, high = max(float(u.max() - u.min()), across * 1e-3) * 1.05, max(float(v.max() - v.min()), across * 1e-3) * 1.05
            # a thin thing is stretched to fill the picture, alike for both: at its own shape a rod or a strip would be a line of a few pixels
            cam.data.sensor_fit, cam.data.ortho_scale = 'HORIZONTAL', wide
            sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = min(max(wide / high, 1.0), 200.0), min(max(high / wide, 1.0), 200.0)
            cam.location += right * float((u.max() + u.min()) / 2 - middle.dot(right)) + up * float((v.max() + v.min()) / 2 - middle.dot(up))
            path = os.path.join(folder, 'view.exr'); sc.render.filepath = path; bpy.ops.render.render(write_still=True, scene=sc.name)
            img = bpy.data.images.load(path); a = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
            a = a.reshape(SIZE, SIZE, 4)[:, :, :3].reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))       # four pixels as one: half the noise of a see-through thing
            a = np.sqrt(np.clip(a.reshape(-1, 3), 0, 1)); got.append(a)
            covers = max(covers, float(_there(a).mean()))
        return np.concatenate(got), covers
    finally: sc.collection.objects.unlink(o); bpy.data.objects.remove(o)


def _there(a): return np.abs(a - np.sqrt(np.clip(np.array(BEHIND), 0, 1))).max(1) > .02


def apart(a, b):
    """(mean difference over the thing, share of its pixels that differ clearly) of two sets of pictures."""
    on = _there(a) | _there(b)
    if not on.any(): return 0.0, 0.0
    d = np.abs(a - b)[on]
    return float(d.mean()), float((d.max(1) > .12).mean())


def differing(pairs, seconds=60):
    """pairs: [(key, (mesh, matrix, slot, object or None) as the scene has it, the same as the file has it)]. Each is rendered in a stage of its own.
    Returns ({key: (mean, share)} for those that differ, {keys whose faces were seen in both}, [keys not reached within the time])."""
    different, seen, left = {}, set(), []
    if not pairs: return different, seen, left
    sc = _stage(); hole = _hole(); start = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        for key, scene_side, file_side in pairs:
            if time.monotonic() - start > seconds: left.append(key); continue
            looking = views(_faces(scene_side[0], scene_side[2], scene_side[1])[1])
            a, cover_a = _pictures(sc, *scene_side, hole, looking, folder)
            b, cover_b = _pictures(sc, *file_side, hole, looking, folder)
            if a is None or b is None: continue
            mean, share = apart(a, b)
            if mean > APART or share > PATCH: different[key] = (mean, share)
            if min(cover_a, cover_b) >= SEEN: seen.add(key)
    return different, seen, left
