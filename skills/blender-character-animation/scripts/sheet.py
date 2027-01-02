"""2D faces on a 3D head: a strip of drawn frames, a thin patch on the face that shows one of them, and a bone that picks it.

    import sheet, motion as m
    eyes = sheet.render(eye_parts, [{}, {'blink.L': 1, 'blink.R': 1}], '/tmp/eyes.png')     # from figure.expressions(), or sheet.strip(your own pictures)
    patch = sheet.patch(head.mesh, eyes, name='eyes')                                       # then take the drawn parts out of the picture
    sheet.face_control(r, patch)                                                            # bone 'eyes frame' under the head, limited, driving the patch
    sheet.key(r, 'eyes', {1: 0, 9: 1, 11: 0}, loop=24)                                      # frame of the clip: frame of the strip, held, on twos
    sheet.check();  sheet.write('/tmp/fox.glb')                                             # the faults, and what an engine needs beside the file

A face that has to reach an engine as geometry that moves is figure.expressions() as it is (shape keys); this is for faces that are drawn."""
import json, math, os, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'sheet.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finding
from finding import must, note, should
import motion

SHEET = 'face sheet'                    # a material's record: {'frames', 'head', 'lift', 'name', and with a control 'rig', 'bone', 'step'}
SUFFIX = ' frame'                       # the control bone of a sheet called 'eyes' is 'eyes frame'


class Strip:
    """A strip of frames side by side. path: the .png; frames: how many; box: (x0, z0, x1, z1) in the world when render() made it;
    names: a word for each frame, from the shape keys that render() set ('rest', 'blink.L+blink.R') or the names of the pictures."""
    def __init__(self, path, frames, box=None, names=None): self.path, self.frames, self.box, self.names = path, frames, box, names or [str(i) for i in range(frames)]


def _pixels(image):
    a = np.empty(len(image.pixels), np.float32); image.pixels.foreach_get(a)
    return a.reshape(image.size[1], image.size[0], image.channels)


def _save(array, path):
    h, w = array.shape[:2]; img = bpy.data.images.new('face sheet', w, h, alpha=True)
    try:
        img.pixels.foreach_set(array.astype(np.float32).ravel()); img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    finally: bpy.data.images.remove(img)


def strip(frames, path, pad=2):
    """frames: pictures in order (paths or Blender images), drawn or generated. All one size, each with a transparent ground. A clear
    margin of `pad` pixels is put round every frame, so that smoothing never shows a neighbour."""
    frames = list(frames)
    if not frames: raise ValueError('strip: no frames')
    cells = []
    for f in frames:
        img = f if isinstance(f, bpy.types.Image) else bpy.data.images.load(os.path.abspath(f))
        try:
            a = _pixels(img)
            if a.shape[2] != 4 or a[..., 3].min() > .5: raise ValueError(f'strip: {img.name} has no transparent ground: the patch would cover the face with it. Save it with an alpha channel')
            cells.append(a)
        finally:
            if img is not f: bpy.data.images.remove(img)
    sizes = sorted({c.shape[:2] for c in cells})
    if len(sizes) > 1: raise ValueError(f'strip: the frames are not one size ({", ".join(f"{w}x{h}" for h, w in sizes)}): draw them on one canvas, or the face jumps')
    _save(np.concatenate([np.pad(c, ((pad, pad), (pad, pad), (0, 0))) for c in cells], axis=1), path)
    return Strip(path, len(cells), names=[os.path.splitext(os.path.basename(f.name if isinstance(f, bpy.types.Image) else f))[0] for f in frames])


def render(parts, faces, path, size=256, margin=.08):
    """A strip drawn by the kit: `parts` (drawn meshes with shape keys, as figure.expressions() returns them) seen from the front, once for
    each setting of `faces` ({key: value}, as for figure.express). A setting may also be (other_parts, {key: value}): other drawn
    parts for that one frame, as eyes built with look=(1, 0) for a glance aside. Every frame has the same window, which is kept in .box.
    The parts and the scene are left as they were."""
    asked = [(f[0], f[1]) if isinstance(f, tuple) else (parts, f) for f in faces]
    asked = [([o for o in p if o.type == 'MESH'], f) for p, f in asked]
    if not asked or not all(p for p, _ in asked): raise ValueError('render: parts (drawn meshes) and faces (a list of {key: value}) are both needed')
    parts = list(dict.fromkeys(o for p, _ in asked for o in p)); faces = [f for _, f in asked]
    keys = [k for o in parts if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]]
    odd = {n for f in faces for n in f} - {k.name for k in keys}
    if odd: raise ValueError(f'render: no shape key called {", ".join(sorted(odd))} on these parts. There are: {", ".join(sorted({k.name for k in keys})) or "none"}')
    was = [k.value for k in keys]; sc = bpy.data.scenes.new('face sheet'); cam = bpy.data.cameras.new('face sheet'); eye = bpy.data.objects.new('face sheet', cam); made = []
    try:
        low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        for o in parts: sc.collection.objects.link(o)
        for shown, f in asked:                              # one window for all of them
            for k in keys: k.value = f.get(k.name, 0)
            with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]): dg = bpy.context.evaluated_depsgraph_get()
            for o in shown:
                ev = o.evaluated_get(dg)
                for v in ev.data.vertices:
                    p = o.matrix_world @ v.co; low = Vector(map(min, low, p)); high = Vector(map(max, high, p))
        w, h = (high.x - low.x) * (1 + 2 * margin), (high.z - low.z) * (1 + 2 * margin); cx, cz = (low.x + high.x) / 2, (low.z + high.z) / 2
        cam.type = 'ORTHO'; cam.ortho_scale = max(w, h); cam.clip_start = .001; cam.clip_end = 100
        eye.location = (cx, low.y - 2, cz); eye.rotation_euler = (math.pi / 2, 0, 0); sc.collection.objects.link(eye); sc.camera = eye
        r = sc.render; r.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = False; r.film_transparent = True; sc.view_settings.view_transform = 'Standard'
        r.resolution_x, r.resolution_y = (size, max(1, round(size * h / w))) if w >= h else (max(1, round(size * w / h)), size); r.resolution_percentage = 100
        r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
        hidden = [o.hide_render for o in parts]
        for i, (shown, f) in enumerate(asked):
            for k in keys: k.value = f.get(k.name, 0)
            for o in parts: o.hide_render = o not in shown
            r.filepath = f'{os.path.splitext(os.path.abspath(path))[0]}.{i:02d}.png'; bpy.ops.render.render(write_still=True, scene=sc.name); made.append(r.filepath)
        for o, was_hidden in zip(parts, hidden): o.hide_render = was_hidden
        out = strip(made, path); out.names = ['+'.join(k for k, v in f.items() if v) or ('rest' if p == asked[0][0] else f'look {i}') for i, (p, f) in enumerate(asked)]
        px = w / r.resolution_x * 2, h / r.resolution_y * 2    # the margin that strip() adds, in the world
        out.box = (cx - w / 2 - px[0], cz - h / 2 - px[1], cx + w / 2 + px[0], cz + h / 2 + px[1])
        return out
    finally:
        for k, v in zip(keys, was): k.value = v
        bpy.data.scenes.remove(sc); bpy.data.objects.remove(eye); bpy.data.cameras.remove(cam)
        for f in made:
            if os.path.exists(f): os.remove(f)


def _material(name, sheet):
    mat = bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear(); N = nt.nodes.new
    uv, move, img, clear, mix, out = (N(k) for k in ('ShaderNodeUVMap', 'ShaderNodeMapping', 'ShaderNodeTexImage', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader', 'ShaderNodeOutputMaterial'))
    uv.uv_map = 'UVMap'; move.name = 'frame'; img.image = bpy.data.images.load(os.path.abspath(sheet.path), check_existing=True); img.extension = 'CLIP'; img.image.pack()
    L = nt.links.new
    L(uv.outputs['UV'], move.inputs['Vector']); L(move.outputs['Vector'], img.inputs['Vector'])
    L(img.outputs['Alpha'], mix.inputs['Fac']); L(clear.outputs['BSDF'], mix.inputs[1])
    L(img.outputs['Color'], mix.inputs[2]); L(mix.outputs['Shader'], out.inputs['Surface'])     # the colour straight into the shader socket: exported unlit, with its alpha
    mat.surface_render_method = 'BLENDED'; mat.use_backface_culling = True
    return mat


def patch(head, sheet, name='face', box=None, lift=None, cuts=24):
    """A thin patch laid on the head from the front that shows one frame of the strip. It is flat by choice: the strip's own colours under
    any light and in any cast shadow, as drawn eyes and mouths are kept in anime.
    box: (x0, z0, x1, z1) in the world; a strip from render() knows its own. lift: how far it stands off the skin (.006 of the head's height).
    The head is the figure's: facing -Y. The patch may be joined into the head afterwards: the material carries everything."""
    box = box or sheet.box
    if not box: raise ValueError('patch: give box=(x0, z0, x1, z1), where on the face the frames belong; only a strip from render() knows its own')
    if sheet.frames < 1: raise ValueError('patch: the strip has no frames')
    bpy.context.view_layer.update(); M = head.matrix_world; back = M.inverted()
    corners = [M @ Vector(c) for c in head.bound_box]; tall = max(p.z for p in corners) - min(p.z for p in corners); front = min(p.y for p in corners)
    lift = .006 * tall if lift is None else lift
    x0, z0, x1, z1 = box; verts, uvs = [], []
    for j in range(cuts + 1):
        for i in range(cuts + 1):
            p = Vector((x0 + (x1 - x0) * i / cuts, front - tall, z0 + (z1 - z0) * j / cuts))
            ok, hit, _, _ = head.ray_cast(back @ p, (back.to_3x3() @ Vector((0, 1, 0))).normalized())
            if not ok: raise ValueError(f'patch: the box reaches past the head at ({p.x:.3f}, {p.z:.3f}): give a smaller one, or the right head')
            q = M @ hit; verts.append((q.x, q.y - lift, q.z)); uvs.append((i / cuts / sheet.frames, j / cuts))
    n = cuts + 1; faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(cuts) for i in range(cuts)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name='UVMap')
    for loop in me.loops: layer.data[loop.index].uv = uvs[loop.vertex_index]
    for f in me.polygons: f.use_smooth = True
    mat = _material(name, sheet); me.materials.append(mat)
    mat[SHEET] = {'frames': sheet.frames, 'head': head.name, 'lift': lift, 'name': name, 'names': list(sheet.names)}
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def _sheets():
    """(object, material) for every face sheet in the scene, on its own patch or joined into a head."""
    return [(o, s.material) for o in bpy.context.scene.objects if o.type == 'MESH' for s in o.material_slots if s.material and SHEET in s.material]


def face_control(rig, patch, bone='head'):
    """The bone that picks the frame: '<name> frame', a child of `bone`, in the bone collection 'face', that moves along its own X only and
    only as far as the strip is long. One step is a tenth of `bone`'s length. The patch is bound to `bone`, and the bone drives the
    picture to the nearest whole frame. Returns the new bone's name."""
    mat = next((s.material for s in patch.material_slots if s.material and SHEET in s.material), None)
    if mat is None: raise ValueError(f'face_control: {patch.name} has no face sheet: make it with sheet.patch')
    if bone not in rig.data.bones: raise ValueError(f'face_control: {rig.name} has no bone "{bone}": give bone= the name of its head bone')
    info = dict(mat[SHEET]); name = info['name'] + SUFFIX; frames = info['frames']
    if name in rig.data.bones: raise ValueError(f'face_control: {rig.name} already has "{name}": give the patch another name')
    head = rig.data.bones[bone]; step = head.length * .1
    vl = bpy.context.view_layer; old = vl.objects.active; vl.objects.active = rig
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
        bpy.ops.object.mode_set(mode='EDIT')
        e = rig.data.edit_bones.new(name); parent = rig.data.edit_bones[bone]
        e.head = parent.tail + Vector((0, 0, parent.length * .3)); e.tail = e.head + Vector((0, 0, parent.length * .3)); e.parent = parent; e.roll = 0
        bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = old
    group = rig.data.collections.get('face') or rig.data.collections.new('face'); group.assign(rig.data.bones[name])
    if 'order' in rig: rig['order'] = list(rig['order']) + [name]
    p = rig.pose.bones[name]; p.rotation_mode = 'QUATERNION'; p.lock_location = (False, True, True); p.lock_rotation = (True,) * 3; p.lock_rotation_w = True; p.lock_scale = (True,) * 3
    c = p.constraints.new('LIMIT_LOCATION'); c.owner_space = 'LOCAL'; c.use_transform_limit = True
    for axis in 'xyz':
        setattr(c, f'use_min_{axis}', True); setattr(c, f'use_max_{axis}', True); setattr(c, f'min_{axis}', 0.0); setattr(c, f'max_{axis}', step * (frames - 1) if axis == 'x' else 0.0)
    if patch.parent is None and not any(m.type == 'ARMATURE' for m in patch.modifiers):
        g = patch.vertex_groups.new(name=bone); g.add(range(len(patch.data.vertices)), 1.0, 'REPLACE')
        patch.modifiers.new('rig', 'ARMATURE').object = rig
        w = patch.matrix_world.copy(); patch.parent = rig; patch.matrix_world = w
    d = mat.node_tree.driver_add('nodes["frame"].inputs[1].default_value', 0).driver; d.type = 'SCRIPTED'
    v = d.variables.new(); v.name = 'x'; v.type = 'TRANSFORMS'; t = v.targets[0]; t.id = rig; t.bone_target = name; t.transform_type = 'LOC_X'; t.transform_space = 'LOCAL_SPACE'
    d.expression = f'min(max(floor(x/{step:.8g}+0.5),0),{frames - 1})/{frames}'      # a simple expression: no script has to be allowed to run
    mat[SHEET] = {**info, 'rig': rig.name, 'bone': name, 'step': step}
    vl.update()
    return name


def _control(rig, name):
    for o, mat in _sheets():
        info = mat[SHEET]
        if info['name'] == name and info.get('rig') == rig.name: return dict(info)
    raise ValueError(f'{rig.name} has no face control for "{name}": call sheet.face_control first')


def key(rig, name, frames, loop=None, twos=True, start=1):
    """frames: {frame of the clip: frame of the strip, by number or by its word in the strip's names}. Each drawing is held until the next key. twos: keys fall on every second frame from
    `start`, as the body's drawings do. loop: the length of a loop; the first drawing is keyed again at start+loop, so the clip closes."""
    info = _control(rig, name); n = info['frames']
    names = list(info['names'])
    odd = [v for v in frames.values() if isinstance(v, str) and v not in names]
    if odd: raise ValueError(f'key: {name} has no frame called {odd[0]!r}. There are: {", ".join(names)}')
    frames = {f: names.index(v) if isinstance(v, str) else v for f, v in sorted(frames.items())}
    bad = [v for v in frames.values() if not (v == int(v) and 0 <= v < n)]
    if bad: raise ValueError(f'key: {name} has frames 0 to {n - 1}, not {bad[0]}')
    if twos and any((f - start) % 2 for f in frames): raise ValueError(f'key: frames {[f for f in frames if (f - start) % 2]} are not on twos from {start}: move them by one, or pass twos=False')
    if loop:
        end = start + loop
        if start not in frames: raise ValueError(f'key: a loop needs a drawing at frame {start}')
        if any(not start <= f <= end for f in frames): raise ValueError(f'key: a loop of {loop} runs from {start} to {end}')
        if frames.get(end, frames[start]) != frames[start]: raise ValueError(f'key: frame {end} is frame {start} again: it must show the same drawing, or the loop jumps')
        frames[end] = frames[start]
    p = rig.pose.bones[info['bone']]
    for f, v in frames.items():
        p.location.x = v * info['step']; p.keyframe_insert('location', index=0, frame=f)
    path = f'pose.bones["{info["bone"]}"].location'
    for c in motion.of(rig):
        if c.data_path == path:
            for k in c.keyframe_points: k.interpolation = 'CONSTANT'
            c.update()
    bpy.context.view_layer.update()


def check(quiet=False):
    """The faults of the face sheets in the scene: a control that is missing, unlimited or keyed past its strip, a key that slides, a patch
    sunk into the head or floating off it, frames that touch each other, a strip that does not divide."""
    notes = []; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    sheets = _sheets()
    if not sheets: notes.append(note('no face sheet here: nothing was checked', 'Make one with sheet.patch'))
    for o, mat in sheets:
        info = mat[SHEET]; name, n = info['name'], info['frames']
        img = next(x.image for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeTexImage')
        if img.size[0] % n: notes.append(must(f'{name}: the strip is {img.size[0]} pixels wide, which is not {n} frames of one size', 'Make it with sheet.strip'))
        else:
            a = _pixels(img); w = img.size[0] // n
            if any(a[:, [k * w, (k + 1) * w - 1], 3].max() > .02 for k in range(n)): notes.append(should(f'{name}: a frame draws to its very edge, so smoothing shows a line of the next one', 'Leave a clear margin (sheet.strip does)'))
        rig = bpy.data.objects.get(info.get('rig', '')); bone = info.get('bone')
        if rig is None or bone not in rig.pose.bones:
            notes.append(must(f'{name}: no bone picks its frame', 'Call sheet.face_control(rig, patch)'))
        else:
            d = mat.node_tree.animation_data
            if not (d and any(x.data_path == 'nodes["frame"].inputs[1].default_value' and x.driver.is_valid for x in d.drivers)):
                notes.append(must(f'{name}: the driver from "{bone}" to the picture is gone or broken, so the face never changes', 'Call sheet.face_control again on a new patch'))
            limits = [c for c in rig.pose.bones[bone].constraints if c.type == 'LIMIT_LOCATION' and not c.mute and c.use_min_x and c.use_max_x]
            if not limits: notes.append(should(f'{name}: "{bone}" can be dragged past the strip', 'Give it back its Limit Location constraint'))
            path = f'pose.bones["{bone}"].location'
            for act in bpy.data.actions:
                for c in motion.curves(act):
                    if c.data_path != path or c.array_index != 0: continue
                    values = [k.co.y / info['step'] for k in c.keyframe_points]
                    off = [v for v in values if not -.01 <= v <= n - 1 + .01 or abs(v - round(v)) > .01]
                    if off: notes.append(should(f'{name}: {act.name} keys "{bone}" at {off[0]:.2f} of a strip of frames 0 to {n - 1}', 'Key it with sheet.key'))
                    if any(k.interpolation != 'CONSTANT' for k in c.keyframe_points): notes.append(must(f'{name}: {act.name} slides "{bone}" between keys, so drawings show that nobody asked for', 'Key it with sheet.key, or set the keys to constant'))
        _off_the_skin(o, mat, info, dg, notes)
    finding.done(notes, '', 'sheet.check', quiet, 'The face sheets are sound.')
    return notes


def _off_the_skin(o, mat, info, dg, notes):
    """Is the patch on the head: every point of it, as posed, just outside the skin?"""
    from mathutils.bvhtree import BVHTree
    head = o if o.name == info['head'] or info['head'] not in bpy.context.scene.objects else bpy.context.scene.objects[info['head']]
    sheets = {i for i, s in enumerate(head.material_slots) if s.material and SHEET in s.material}
    ev = head.evaluated_get(dg); me = ev.to_mesh(); M = head.matrix_world
    skin = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons if p.material_index not in sheets]); ev.to_mesh_clear()
    slot = next(i for i, s in enumerate(o.material_slots) if s.material == mat)
    ev = o.evaluated_get(dg); me = ev.to_mesh(); M = o.matrix_world
    points = [M @ me.vertices[i].co for i in {i for p in me.polygons if p.material_index == slot for i in p.vertices}]
    faces = [(M @ p.center, (M.to_3x3() @ p.normal).normalized()) for p in me.polygons if p.material_index == slot]; ev.to_mesh_clear()
    lift = info['lift'] or 1e-4; sunk, far = 0, 0
    for p in points + [c for c, _ in faces]:
        hit, n, _, d = skin.find_nearest(p)
        if hit is None: continue
        if (p - hit).dot(n) < lift * .05: sunk += 1
        elif d > lift * 4: far += 1
    if sunk: notes.append(must(f'{info["name"]}: {sunk} points of the patch are in the head or on its skin: the face shows through the drawing', 'Lay it again with sheet.patch, with a larger lift= or more cuts='))
    if far: notes.append(should(f'{info["name"]}: {far} points of the patch stand more than {lift * 4 * 1000:.2g} mm off the head: from the side it floats', 'Lay it again with sheet.patch, and weight it as the skin under it is'))


def write(glb):
    """Beside a .glb, '<name>.faces.json': what an engine needs to show the faces. A .glb holds the strip, the patch and the bone's keys, and
    no driver. For each sheet: the material, the number of frames, the bone's node, its translation at rest in the file, the direction it
    moves in and the step; frame = round(dot(translation - rest, axis) / step), and the picture moves by frame / frames along U."""
    out = []
    for o, mat in _sheets():
        info = mat[SHEET]; rig = bpy.data.objects.get(info.get('rig', ''))
        if rig is None: raise ValueError(f'write: {info["name"]} has no control: call sheet.face_control first')
        b = rig.data.bones[info['bone']]; local = b.parent.matrix_local.inverted() @ b.matrix_local
        out.append({'material': mat.name, 'frames': info['frames'], 'names': list(info['names']), 'node': b.name, 'rest': [round(x, 6) for x in local.to_translation()],
                    'axis': [round(x, 6) for x in local.to_3x3().col[0].normalized()], 'step': round(info['step'], 6)})
    if not out: raise ValueError('write: no face sheet in this scene')
    path = os.path.splitext(os.path.abspath(glb))[0] + '.faces.json'
    with open(path, 'w', encoding='utf-8') as f: json.dump({'format': 'face sheets', 'version': '1.0', 'sheets': out}, f, indent=1)
    return path
