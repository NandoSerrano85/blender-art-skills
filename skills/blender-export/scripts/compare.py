"""Does a mesh with the materials of a written file look like the same mesh with the materials of the scene?

Both are rendered alone, under the same light, from the same two sides, and the pixels are compared. No list of node set-ups is needed: what the
exporter dropped shows, whatever it was, and what it kept shows no difference."""
import math, os, tempfile, time
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'compare.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector

SIZE = 96
VIEWS = ((.6, -1.0, .55), (-.7, .9, .8))
APART, PATCH = .015, .04        # a mean difference over the thing, or this share of its pixels clearly different


def _stage():
    sc = bpy.data.scenes.new('export compare'); r = sc.render
    r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = SIZE; r.resolution_percentage = 100; r.use_compositing = r.use_sequencer = False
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
    nt.links.new(sky.outputs[0], back.inputs['Color']); loud.inputs['Color'].default_value = (0, .7, .9, 1)
    nt.links.new(path.outputs['Is Camera Ray'], pick.inputs[0]); nt.links.new(back.outputs[0], pick.inputs[1]); nt.links.new(loud.outputs[0], pick.inputs[2]); nt.links.new(pick.outputs[0], out.inputs['Surface'])
    sun = bpy.data.lights.new('export compare sun', 'SUN'); sun.energy, sun.angle = 2.5, math.radians(20)
    o = bpy.data.objects.new('export compare sun', sun); sc.collection.objects.link(o); o.rotation_euler = (math.radians(40), math.radians(25), 0)
    cam = bpy.data.cameras.new('export compare eye'); cam.type = 'ORTHO'
    sc.camera = bpy.data.objects.new('export compare eye', cam); sc.collection.objects.link(sc.camera)
    return sc


def box(mesh, matrix):
    """The two far corners of the points where they stand: the box of a turned box would frame the two sides differently."""
    co = np.empty(len(mesh.vertices) * 3, np.float32); mesh.vertices.foreach_get('co', co); M = np.array(matrix)
    p = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    return [Vector(p.min(0)), Vector(p.max(0))]


def _pictures(sc, o, corners, folder):
    """The two views of one object, alone in the stage."""
    sc.collection.objects.link(o)
    try:
        co = corners or box(o.data, o.matrix_world)
        lo = Vector([min(p[k] for p in co) for k in range(3)]); hi = Vector([max(p[k] for p in co) for k in range(3)])
        middle, across = (lo + hi) / 2, max((hi - lo).length, 1e-4)
        cam = sc.camera; cam.data.ortho_scale = across * 1.02; cam.data.clip_start, cam.data.clip_end = across * .01, across * 20
        got = []
        for d in VIEWS:
            away = Vector(d).normalized(); cam.location = middle + away * across * 3; cam.rotation_euler = (-away).to_track_quat('-Z', 'Y').to_euler()
            path = os.path.join(folder, 'view.exr'); sc.render.filepath = path; bpy.ops.render.render(write_still=True, scene=sc.name)
            img = bpy.data.images.load(path); a = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
            a = a.reshape(SIZE, SIZE, 4)[:, :, :3].reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))       # four pixels as one: half the noise of a see-through thing
            got.append(np.sqrt(np.clip(a.reshape(-1, 3), 0, 1)))
        return np.concatenate(got)
    finally: sc.collection.objects.unlink(o)


def apart(a, b):
    """(mean difference over the thing, share of its pixels that differ clearly) of two results of _pictures."""
    behind = np.sqrt(np.clip(np.array((0, .7, .9)), 0, 1))
    on = (np.abs(a - behind).max(1) > .02) | (np.abs(b - behind).max(1) > .02)
    if not on.any(): return 0.0, 0.0
    d = np.abs(a - b)[on]
    return float(d.mean()), float((d.max(1) > .12).mean())


def differing(pairs, seconds=60):
    """pairs: [(key, object as the scene has it, the corners of its box, object as the file has it)]. Both are linked into a stage of their own for the time of the
    render. Returns ({key: (mean, share)} for those that differ, [keys compared], [keys not reached within the time])."""
    different, done, left = {}, [], []
    if not pairs: return different, done, left
    sc = _stage(); start = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        for key, scene_side, corners, file_side in pairs:
            if time.monotonic() - start > seconds: left.append(key); continue
            mean, share = apart(_pictures(sc, scene_side, corners, folder), _pictures(sc, file_side, None, folder))
            done.append(key)
            if mean > APART or share > PATCH: different[key] = (mean, share)
    return different, done, left
