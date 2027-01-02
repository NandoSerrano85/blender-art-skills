"""2D faces on a 3D head: a strip of drawn frames, a thin patch on the face that shows one of them, and a bone that picks it.

    import sheet, motion as m
    eyes = sheet.render(eye_parts, [{}, {'blink.L': 1, 'blink.R': 1}], '/tmp/eyes.png')     # from figure.expressions(), or sheet.strip(your own pictures)
    patch = sheet.patch(head.mesh, eyes, name='eyes')                                       # then take the drawn parts out of the picture
    sheet.face_control(r, patch)                                                            # bone 'eyes frame' under the head, limited, driving the patch
    sheet.key(r, 'eyes', {1: 0, 9: 1, 11: 0}, loop=24)                                      # frame of the clip: frame of the strip, held, on twos
    sheet.check();  sheet.write('/tmp/fox.glb', r)                                          # the faults, and what an engine needs beside the file

A face that has to reach an engine as geometry that moves is figure.expressions() as it is (shape keys); this is for faces that are drawn."""
import contextlib, json, math, os, shutil, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'sheet.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finding
from finding import must, note, should
import motion

SHEET = 'face sheet'                    # a material's record: {'frames', 'skin', 'lift', 'name', 'names', and with a control 'step'}; a control bone carries the sheet's name
LOC = 'nodes["frame"].inputs[1].default_value'
SUFFIX = ' frame'                       # the control bone of a sheet called 'eyes' is 'eyes frame'
STEP = SHEET + ' step'                  # on the control bone too: a driver or a patch laid again keeps the step that the clips are keyed in


def _rig_of(o):
    """The armature that moves an object: by its modifier, or as its parent."""
    return next((x.object for x in o.modifiers if x.type == 'ARMATURE' and x.object), o.parent if o.parent and o.parent.type == 'ARMATURE' else None)


@contextlib.contextmanager
def _at_rest(objects):
    """The rigs that move these objects at rest, for as long as it lasts: what is drawn and laid there is where the skin was modelled."""
    rigs = [r for r in dict.fromkeys(_rig_of(o) for o in objects) if r and r.data.pose_position == 'POSE']
    try:
        for r in rigs: r.data.pose_position = 'REST'
        bpy.context.view_layer.update(); yield
    finally:
        for r in rigs: r.data.pose_position = 'POSE'
        bpy.context.view_layer.update()


@contextlib.contextmanager
def _no_outline(head):
    """The head without its outline modifier (toon.ink: a shell turned inside out), which is no skin to lay a face on."""
    on = [x for x in head.modifiers if x.type == 'SOLIDIFY' and x.use_flip_normals and x.show_viewport]
    try:
        for x in on: x.show_viewport = False
        bpy.context.view_layer.update(); yield
    finally:
        for x in on: x.show_viewport = True
        bpy.context.view_layer.update()


def _skin(head):
    """The head's skin as it stands, in the world: without face sheets joined into it and without the faces of an outline in the mesh."""
    from mathutils.bvhtree import BVHTree
    left = {i for i, s in enumerate(head.material_slots) if s.material and (SHEET in s.material or 'cel_ink' in s.material)}
    ev = head.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); M = head.matrix_world
    me.calc_loop_triangles()                       # the triangles that are drawn: a bent quad split the other way lies elsewhere
    tree = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles if t.material_index not in left]); ev.to_mesh_clear()
    return tree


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


def _cell(img):
    """The pixels of one frame as a PNG holds them. A 16-bit or float picture is handed out linear and multiplied by its alpha: put back."""
    a = _pixels(img)
    if img.is_float and a.shape[2] == 4:
        a = a.copy(); rgb, al = a[..., :3], a[..., 3:]; np.divide(rgb, al, out=rgb, where=al > 0)
        if img.colorspace_settings.name != 'Non-Color': rgb[:] = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.power(np.maximum(rgb, 1e-8), 1 / 2.4) - .055)
        a = np.clip(a, 0, 1)
    return a


def strip(frames, path, pad=None):
    """frames: pictures in order (paths or Blender images), drawn or generated. All one size, each with a transparent ground. A clear
    margin of `pad` pixels (a sixteenth of the frame's width) is put at both sides of every frame, so that a face seen small shows nothing
    of the next one, and of two pixels above and below."""
    frames = list(frames); path = os.path.abspath(bpy.path.abspath(path))
    if not frames: raise ValueError('strip: no frames')
    cells = []
    for f in frames:
        img = f if isinstance(f, bpy.types.Image) else bpy.data.images.load(os.path.abspath(bpy.path.abspath(f)))
        try:
            a = _cell(img)
            if a.shape[2] != 4 or a[..., 3].min() > .5: raise ValueError(f'strip: {img.name} has no transparent ground: the patch would cover the face with it. Save it with an alpha channel')
            cells.append(a)
        finally:
            if img is not f: bpy.data.images.remove(img)
    sizes = sorted({c.shape[:2] for c in cells})
    if len(sizes) > 1: raise ValueError(f'strip: the frames are not one size ({", ".join(f"{w}x{h}" for h, w in sizes)}): draw them on one canvas, or the face jumps')
    pad = max(2, sizes[0][1] // 16) if pad is None else pad
    _save(np.concatenate([np.pad(c, ((min(pad, 2), min(pad, 2)), (pad, pad), (0, 0))) for c in cells], axis=1), path)
    out = Strip(path, len(cells), names=[os.path.splitext(os.path.basename(f.name if isinstance(f, bpy.types.Image) else f))[0] for f in frames]); out.pad = pad
    return out


def render(parts, faces, path, size=256, margin=.02):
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
    anim = list(dict.fromkeys(o.data.shape_keys.animation_data for o in parts if o.data.shape_keys and o.data.shape_keys.animation_data))
    moved = [(ad, ad.action, ad.action_slot, ad.use_nla, [(d, d.mute) for d in ad.drivers]) for ad in anim]; room = tempfile.mkdtemp()
    hidden = [o.hide_render for o in parts]
    try:
        for ad, _, _, _, drivers in moved:                  # an action or a driver would write over the values set here
            ad.action = None; ad.use_nla = False
            for d, _ in drivers: d.mute = True
        for o in parts: sc.collection.objects.link(o)
        with _at_rest(parts): return _draw(parts, asked, keys, sc, cam, eye, room, made, path, size, margin)
    finally:
        for k, v in zip(keys, was): k.value = v
        for o, was_hidden in zip(parts, hidden): o.hide_render = was_hidden
        for ad, action, slot, nla, drivers in moved:
            ad.action = action; ad.use_nla = nla
            if action: ad.action_slot = slot
            for d, m in drivers: d.mute = m
        bpy.data.scenes.remove(sc); bpy.data.objects.remove(eye); bpy.data.cameras.remove(cam); shutil.rmtree(room, ignore_errors=True)


def _draw(parts, asked, keys, sc, cam, eye, room, made, path, size, margin):
        low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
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
        for i, (shown, f) in enumerate(asked):
            for k in keys: k.value = f.get(k.name, 0)
            for o in parts: o.hide_render = o not in shown
            r.filepath = os.path.join(room, f'{i:02d}.png'); bpy.ops.render.render(write_still=True, scene=sc.name); made.append(r.filepath)
        out = strip(made, path); out.names = ['+'.join(k for k, v in f.items() if v) or ('rest' if p == asked[0][0] else f'look {i}') for i, (p, f) in enumerate(asked)]
        px = w / r.resolution_x * out.pad, h / r.resolution_y * min(out.pad, 2)    # the margin that strip() adds, in the world
        out.box = (cx - w / 2 - px[0], cz - h / 2 - px[1], cx + w / 2 + px[0], cz + h / 2 + px[1])
        return out


def _material(name, sheet, uv_name):
    mat = bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear(); N = nt.nodes.new
    uv, move, img, clear, mix, out = (N(k) for k in ('ShaderNodeUVMap', 'ShaderNodeMapping', 'ShaderNodeTexImage', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader', 'ShaderNodeOutputMaterial'))
    uv.uv_map = uv_name; move.name = 'frame'; img.image = bpy.data.images.load(os.path.abspath(sheet.path), check_existing=False); img.extension = 'CLIP'; img.image.pack()
    L = nt.links.new
    L(uv.outputs['UV'], move.inputs['Vector']); L(move.outputs['Vector'], img.inputs['Vector'])
    L(img.outputs['Alpha'], mix.inputs['Fac']); L(clear.outputs['BSDF'], mix.inputs[1])
    L(img.outputs['Color'], mix.inputs[2]); L(mix.outputs['Shader'], out.inputs['Surface'])     # the colour straight into the shader socket: exported unlit, with its alpha
    mat.surface_render_method = 'BLENDED'; mat.use_backface_culling = True
    return mat


def _inked(alpha, frames):
    """Where any frame of a strip draws: one frame's worth of pixels."""
    wide = alpha.shape[1] // frames
    return np.logical_or.reduce([alpha[:, k * wide:(k + 1) * wide] > .02 for k in range(frames)])


def _covers(drawn, u0, u1, v0, v1):
    """Is anything drawn in the cell from u0 to u1 and v0 to v1, each as a share of one frame?"""
    h, w = drawn.shape
    return drawn[max(int(v0 * h + 1e-6), 0):int(np.ceil(v1 * h - 1e-6)), max(int(u0 * w + 1e-6), 0):int(np.ceil(u1 * w - 1e-6))].any()


def patch(head, sheet, name='face', box=None, lift=None, cuts=36):
    """A thin patch laid on the head from the front that shows one frame of the strip. It is flat by choice: the strip's own colours under
    any light and in any cast shadow, as drawn eyes and mouths are kept in anime.
    box: (x0, z0, x1, z1) in the world; a strip from render() knows its own. Where the box hangs past the head (beside a narrow chin) the
    patch is left open, as long as every frame is clear there; a drawing that would be cut is refused. lift: how far it stands off the skin (.006 of the head's height).
    The head is the figure's: facing -Y. The patch may be joined into the head afterwards: the material carries everything."""
    box = box or sheet.box
    if not box: raise ValueError('patch: give box=(x0, z0, x1, z1), where on the face the frames belong; only a strip from render() knows its own')
    if sheet.frames < 1: raise ValueError('patch: the strip has no frames')
    bpy.context.view_layer.update(); M = head.matrix_world
    corners = [M @ Vector(c) for c in head.bound_box]; tall = max(p.z for p in corners) - min(p.z for p in corners); front = min(p.y for p in corners)
    lift = .006 * tall if lift is None else lift
    x0, z0, x1, z1 = box; verts, uvs = [], []
    with _at_rest([head]), _no_outline(head):          # laid on the skin as modelled: the armature then poses patch and head alike
        skin = _skin(head)
        for j in range(cuts + 1):
            for i in range(cuts + 1):
                q = skin.ray_cast(Vector((x0 + (x1 - x0) * i / cuts, front - tall, z0 + (z1 - z0) * j / cuts)), Vector((0, 1, 0)))[0]
                verts.append((q.x, q.y - lift, q.z) if q else None); uvs.append((i / cuts / sheet.frames, j / cuts))
    n = cuts + 1; faces = []; img = bpy.data.images.load(os.path.abspath(sheet.path), check_existing=False); drawn = _inked(_pixels(img)[..., 3], sheet.frames); bpy.data.images.remove(img)
    for j in range(cuts):
        for i in range(cuts):
            cell = (j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
            if all(verts[v] for v in cell): faces.append(cell)
            elif _covers(drawn, i / cuts, (i + 1) / cuts, j / cuts, (j + 1) / cuts):
                raise ValueError(f'patch: the box reaches past the head with a drawing on it, near x {x0 + (x1 - x0) * (i + .5) / cuts:.3f}, z {z0 + (z1 - z0) * (j + .5) / cuts:.3f}: give a smaller one, or the right head')
    if not faces: raise ValueError('patch: the box reaches past the head everywhere: give another one, or the right head')
    used = sorted({v for cell in faces for v in cell}); new = {v: k for k, v in enumerate(used)}
    verts, uvs, faces = [verts[v] for v in used], [uvs[v] for v in used], [tuple(new[v] for v in cell) for cell in faces]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    uv_name = head.data.uv_layers[0].name if head.data.uv_layers else 'UVMap'       # one map after a join, and the first: an engine reads that one
    layer = me.uv_layers.new(name=uv_name)
    for loop in me.loops: layer.data[loop.index].uv = uvs[loop.vertex_index]
    for f in me.polygons: f.use_smooth = True
    mat = _material(name, sheet, uv_name); me.materials.append(mat)
    mat[SHEET] = {'frames': sheet.frames, 'skin': head, 'lift': lift, 'name': name, 'names': list(sheet.names)}
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def _sheets():
    """(object, material) for every face sheet in the scene, on its own patch or joined into a head."""
    return [(o, s.material) for o in bpy.context.scene.objects if o.type == 'MESH' for s in o.material_slots if s.material and SHEET in s.material]


def _driver(mat):
    ad = mat.node_tree.animation_data
    return next((x for x in ad.drivers if x.data_path == LOC), None) if ad else None


def _driven(mat):
    """(rig, bone name) that the driver of a sheet reads, whatever they have been renamed to. (None, None) when there is no driver."""
    f = _driver(mat)
    for v in f.driver.variables if f else ():
        t = v.targets[0]
        if t.id and t.id.type == 'ARMATURE' and t.bone_target in t.id.pose.bones: return t.id, t.bone_target
    return None, None


def _sound(mat, rig, bone):
    """Does the driver of this sheet read this bone of this rig, and work? One that is muted, invalid (as after a bone is renamed) or
    changed does not."""
    f = _driver(mat)
    return _driven(mat) == (rig, bone) and not f.mute and f.driver.is_valid and f.driver.expression == _expression(mat[SHEET]['step'], mat[SHEET]['frames'])


def _marked(rig, name):
    """The control bone of the sheet called `name` on this rig."""
    return next((b.name for b in rig.data.bones if b.get(SHEET) == name), None)


def _expression(step, frames):
    return f'min(max(floor(x/{step:.8g}+0.5),0),{frames - 1})/{frames}'      # a simple expression: no script has to be allowed to run


def face_control(rig, patch, bone='head'):
    """The bone that picks the frame: '<name> frame', a child of `bone`, in the bone collection 'face', that moves along its own X (the
    world's, on an upright head) and only as far as the strip is long. One step is a tenth of `bone`'s length; each further sheet's bone
    sits above the last. The patch is bound to `bone`, and the bone drives the picture to the nearest whole frame. Called again for a
    sheet whose driver is lost, it lays the driver on the bone that is there, with the step it had. A patch that shares its material with
    the patch of another rig (a figure copied with Shift+D) is given a material of its own. Returns the bone's name."""
    slot = next((s for s in patch.material_slots if s.material and SHEET in s.material), None); mat = slot.material if slot else None
    if mat is None: raise ValueError(f'face_control: {patch.name} has no face sheet: make it with sheet.patch')
    if bone not in rig.data.bones: raise ValueError(f'face_control: {rig.name} has no bone "{bone}": give bone= the name of its head bone')
    info = dict(mat[SHEET]); frames = info['frames']; old_bone = _marked(rig, info['name']); name = old_bone or info['name'] + SUFFIX
    if len(name.encode()) > 63: raise ValueError(f'face_control: "{name}" is {len(name.encode())} bytes and a bone name holds 63: give the patch a shorter name')
    if old_bone and any(_sound(m, rig, old_bone) for _, m in _sheets()) or not old_bone and name in rig.data.bones:
        raise ValueError(f'face_control: {rig.name} already has "{name}": give the patch another name')
    if not old_bone and not rig.visible_get(): raise ValueError(f'face_control: {rig.name} is hidden or not in the view layer: show it, then call again')
    head = rig.data.bones[bone]; step = (rig.data.bones[old_bone].get(STEP) if old_bone else None) or head.length * .1
    if _driven(mat)[0] not in (None, rig) and any(m == mat and x != patch for x, m in _sheets()):
        mat = mat.copy()
        if patch.data.users > 1: slot.link = 'OBJECT'
        slot.material = mat; skin = info.get('skin')
        if skin and _rig_of(skin) not in (None, rig):      # the copy of the head that this rig moves
            info['skin'] = next((x for x in bpy.context.scene.objects if x.type == 'MESH' and _rig_of(x) == rig and len(x.data.vertices) == len(skin.data.vertices)), skin)
    if not old_bone:
        row = sum(1 for b in rig.data.bones if SHEET in b)
        vl = bpy.context.view_layer; old = vl.objects.active; mode = rig.mode; vl.objects.active = rig
        with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig]):
            bpy.ops.object.mode_set(mode='EDIT')
            e = rig.data.edit_bones.new(name); parent = rig.data.edit_bones[bone]
            e.head = parent.tail + Vector((0, 0, parent.length * (.3 + .25 * row))); e.tail = e.head + Vector((0, 0, parent.length * .2)); e.parent = parent; e.roll = 0
            bpy.ops.object.mode_set(mode=mode if mode in ('OBJECT', 'POSE') else 'OBJECT')
        vl.objects.active = old
        rig.data.bones[name][SHEET] = info['name']
        group = rig.data.collections.get('face') or rig.data.collections.new('face'); group.assign(rig.data.bones[name])
        if 'order' in rig: rig['order'] = list(rig['order']) + [name]
    rig.data.bones[name][STEP] = step
    p = rig.pose.bones[name]; p.rotation_mode = 'QUATERNION'; p.lock_location = (False, True, True); p.lock_rotation = (True,) * 3; p.lock_rotation_w = True; p.lock_scale = (True,) * 3
    for c in [c for c in p.constraints if c.type == 'LIMIT_LOCATION']: p.constraints.remove(c)
    c = p.constraints.new('LIMIT_LOCATION'); c.owner_space = 'LOCAL'; c.use_transform_limit = True
    for axis in 'xyz':
        setattr(c, f'use_min_{axis}', True); setattr(c, f'use_max_{axis}', True); setattr(c, f'min_{axis}', 0.0); setattr(c, f'max_{axis}', step * (frames - 1) if axis == 'x' else 0.0)
    if patch.parent is None and not any(m.type == 'ARMATURE' for m in patch.modifiers):
        g = patch.vertex_groups.new(name=bone); g.add(range(len(patch.data.vertices)), 1.0, 'REPLACE')
        patch.modifiers.new('rig', 'ARMATURE').object = rig
        w = patch.matrix_world.copy(); patch.parent = rig; patch.matrix_world = w
    if _driver(mat): mat.node_tree.driver_remove(LOC)
    d = mat.node_tree.driver_add(LOC, 0).driver; d.type = 'SCRIPTED'
    v = d.variables.new(); v.name = 'x'; v.type = 'TRANSFORMS'; t = v.targets[0]; t.id = rig; t.bone_target = name; t.transform_type = 'LOC_X'; t.transform_space = 'LOCAL_SPACE'
    d.expression = _expression(step, frames)
    mat[SHEET] = {**info, 'step': step}
    bpy.context.view_layer.update()
    return name


def _control(rig, name):
    for o, mat in _sheets():
        info = mat[SHEET]; on, bone = _driven(mat)
        if info['name'] == name and on == rig: return {**dict(info), 'bone': bone}
    raise ValueError(f'{rig.name} has no face control for "{name}": call sheet.face_control first')


def _path(bone): return f'pose.bones["{bpy.utils.escape_identifier(bone)}"].location'


def key(rig, name, frames, loop=None, twos=True, start=1):
    """frames: {frame of the clip: frame of the strip, by number or by its word in the strip's names}. Each drawing is held until the next
    key. twos: keys fall on every second frame from `start`, as the body's drawings do. loop: the length of a loop; the keys that the bone
    had from start to start+loop are cleared first (it says so), and the first drawing is keyed again at start+loop, so the clip closes.
    Without loop the keys are added to those that are there."""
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
    p = rig.pose.bones[info['bone']]; path = _path(info['bone'])
    if loop:
        gone = 0
        for c in motion.of(rig):
            if c.data_path == path:
                for k in reversed([k for k in c.keyframe_points if start - 1e-3 <= k.co.x <= start + loop + 1e-3]): c.keyframe_points.remove(k); gone += c.array_index == 0
        if gone: print(f'key: {gone} keys that {name} had from frame {start} to {start + loop} are replaced')
    for f, v in frames.items():
        p.location.x = v * info['step']; p.keyframe_insert('location', index=0, frame=f)
    for c in motion.of(rig):
        if c.data_path == path:
            for k in c.keyframe_points: k.interpolation = 'CONSTANT'
            c.update()
    bpy.context.view_layer.update()


def _wiring(o, mat, info, notes):
    """The picture itself: there, divided into its frames, clear at the edges of each, moved by the node the driver moves, read through the
    first UV map of its mesh."""
    name, n = info['name'], info['frames']; nodes = mat.node_tree.nodes
    tex = next((x for x in nodes if x.bl_idname == 'ShaderNodeTexImage'), None); img = tex.image if tex else None
    if img is None or not img.size[0]: notes.append(must(f'{name}: the strip\'s picture is gone from the material', 'Lay the patch again with sheet.patch')); return
    if img.size[0] % n: notes.append(must(f'{name}: the strip is {img.size[0]} pixels wide, which is not {n} frames of one size', 'Make it with sheet.strip'))
    else:
        a = _pixels(img); w = img.size[0] // n
        if any(a[:, [k * w, (k + 1) * w - 1], 3].max() > .02 for k in range(n)): notes.append(should(f'{name}: a frame draws to its very edge, so smoothing shows a line of the next one', 'Leave a clear margin (sheet.strip does)'))
    move = nodes.get('frame'); came = tex.inputs['Vector'].links
    if not (move and came and came[0].from_node == move and move.inputs['Vector'].links): notes.append(must(f'{name}: the picture is no longer moved by the node "frame", so the face never changes', 'Lay the patch again with sheet.patch'))
    uv = next((x.uv_map for x in nodes if x.bl_idname == 'ShaderNodeUVMap'), None); maps = o.data.uv_layers
    if not maps or maps[0].name != uv:
        notes.append(must(f'{name}: its UV map "{uv}" is not the first of {o.name}, so an engine draws nothing or the wrong part of the strip', f'Give the patch\'s map the name of the first map of {o.name} before the join, or drag it to the top'))


def _clip_curves(rig, bone):
    """[(clip, curve)] of the bone's sideways move, in this rig's own action and NLA strips only."""
    path = _path(bone)
    return [(act, c) for act, slot in motion._clips(rig).items() for c in motion._keyed(act, slot) if c.data_path == path and c.array_index == 0]


def check(quiet=False):
    """The faults of the face sheets in the scene: a picture that is gone, cut wrong or read through the wrong UV map; a control that is
    missing, muted, wired wrong, unlimited or keyed past its strip; a key that slides; a patch without its armature, sunk into the head or
    floating off it."""
    notes = []; bpy.context.view_layer.update()
    sheets = _sheets()
    if sheets and abs(bpy.context.scene.render.fps_base - 1) > 1e-6: notes.append(note(f'frames a second have a base of {bpy.context.scene.render.fps_base:g}: the .glb and the side file hold the times that Blender\'s exporter writes, which are not the times here', 'Set the base to 1 and the rate in frames a second'))
    if not sheets: notes.append(note('no face sheet here: nothing was checked', 'Make one with sheet.patch'))
    for o, mat in sheets:
        info = mat[SHEET]; name, n = info['name'], info['frames']; again = 'Call sheet.face_control(rig, patch) again'
        _wiring(o, mat, info, notes)
        rig, bone = _driven(mat); f = _driver(mat)
        others = [x.name for x, m in sheets if m == mat and x != o]; own = _rig_of(o)
        if others and rig and own and own != rig:
            notes.append(must(f'{name}: {o.name} and {others[0]} share one material, so {o.name} shows what {rig.name} picks', f'Call sheet.face_control({own.name}, {o.name}): it gets a material of its own'))
            continue
        tex = next((x.image for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeTexImage'), None); wide = tex.size[0] if tex else 0
        if wide >= 4096: notes.append((should if wide >= 8192 else note)(f'{name}: the strip is {wide} pixels wide, and many phones stop at 4096 or 8192: a wider one is not drawn', 'Smaller frames, or fewer of them in one strip'))
        if rig is None: notes.append(must(f'{name}: no bone picks its frame: the driver to the picture is gone, so the face never changes', again))
        else:
            step = info['step']
            if f.mute: notes.append(must(f'{name}: the driver from "{bone}" to the picture is muted, so the face never changes', 'Unmute it'))
            elif not f.driver.is_valid or f.driver.expression != _expression(step, n): notes.append(must(f'{name}: the driver no longer picks whole frames of {n} (it says {f.driver.expression!r})', again))
            if rig.data.bones[bone].get(SHEET) != name: notes.append(must(f'{name}: the driver reads "{bone}", which is not the bone of this sheet', again))
            limits = [c for c in rig.pose.bones[bone].constraints if c.type == 'LIMIT_LOCATION' and not c.mute and c.use_min_x and c.use_max_x and c.min_x > -step * .01 and c.max_x < step * (n - 1 + .01)]
            if not limits: notes.append(should(f'{name}: "{bone}" can be dragged past the strip', again.replace('again', 'after removing the driver')))
            held = any(m.type == 'ARMATURE' and m.object == rig and m.show_viewport for m in o.modifiers) or o.parent == rig and o.parent_type == 'BONE'
            if not held: notes.append(must(f'{name}: {o.name} is not bound to {rig.name}, so the face stays behind when the head turns', 'Give it the Armature modifier again, or lay it again with sheet.patch'))
            for act, c in _clip_curves(rig, bone):
                values = [k.co.y / step for k in c.keyframe_points]
                off = [v for v in values if not -.01 <= v <= n - 1 + .01 or abs(v - round(v)) > .01]
                if off: notes.append(should(f'{name}: {act.name} keys "{bone}" at {off[0]:.2f} of a strip of frames 0 to {n - 1}', 'Key it with sheet.key'))
                if any(k.interpolation != 'CONSTANT' for k in c.keyframe_points): notes.append(must(f'{name}: {act.name} slides "{bone}" between keys, so drawings show that nobody asked for', 'Key it with sheet.key, or set the keys to constant'))
        _off_the_skin(o, mat, info, notes)
    for rig, bone, name in dict.fromkeys((*_driven(m), m[SHEET]['name']) for _, m in sheets):
        if rig: _pulled(rig, bone, name, notes)
    finding.done(notes, '', 'sheet.check', quiet, 'The face sheets are sound.')
    return notes


def _pulled(rig, bone, name, notes):
    """Skin or hair with weight on a control bone moves when the drawing changes."""
    for o in bpy.context.scene.objects:
        g = o.vertex_groups.get(bone) if o.type == 'MESH' and _rig_of(o) == rig else None
        n = sum(1 for v in o.data.vertices if any(x.group == g.index and x.weight > .001 for x in v.groups)) if g else 0
        if n: notes.append(must(f'{name}: {n} points of {o.name} have weight on "{bone}", so they move when the drawing changes', f'Remove the vertex group "{bone}" from {o.name}, or bind it again with motion.bind_auto'))


def _off_the_skin(o, mat, info, notes):
    """Is the patch on the head: every point of it, as posed, just outside the skin? And has it a face wherever a frame draws?"""
    head = info.get('skin'); joined = any(p.material_index < len(o.material_slots) and not (o.material_slots[p.material_index].material and SHEET in o.material_slots[p.material_index].material) for p in o.data.polygons)
    if head is None or head.name not in bpy.context.scene.objects:
        if not joined: notes.append(should(f'{info["name"]}: the head it was laid on is not in the scene', 'Lay it again with sheet.patch'))
        return
    with _no_outline(head):
        skin = _skin(head); _on(o, mat, info, skin, notes)


def _on(o, mat, info, skin, notes):
    slot = next(i for i, s in enumerate(o.material_slots) if s.material == mat)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); M = o.matrix_world
    mine = [p for p in me.polygons if p.material_index == slot]
    tex = next((x.image for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeTexImage'), None)
    layer = me.uv_layers.get(next((x.uv_map for x in mat.node_tree.nodes if x.bl_idname == 'ShaderNodeUVMap'), ''))
    if tex and tex.size[0] and layer:                       # only where a frame draws: what sags under the skin in a clear cell is not seen
        drawn = _inked(_pixels(tex)[..., 3], info['frames']); h, w = drawn.shape; have = np.zeros_like(drawn)
        def cell(p):
            uv = [layer.data[i].uv for i in p.loop_indices]
            return min(u.x for u in uv) * info['frames'], max(u.x for u in uv) * info['frames'], min(u.y for u in uv), max(u.y for u in uv)
        for p in mine:
            u0, u1, v0, v1 = cell(p); have[max(int(v0 * h + 1e-6), 0):int(np.ceil(v1 * h - 1e-6)), max(int(u0 * w + 1e-6), 0):int(np.ceil(u1 * w - 1e-6))] = True
        lost = int((drawn & ~have).sum())
        if lost: notes.append(must(f'{info["name"]}: a frame draws {lost} pixels where the patch has no face, so that part of the drawing is gone', 'Lay it again with sheet.patch: a changed strip needs a new patch'))
        mine = [p for p in mine if _covers(drawn, *cell(p))]
    points = [M @ me.vertices[i].co for i in {i for p in mine for i in p.vertices}]
    faces = [(M @ p.center, (M.to_3x3() @ p.normal).normalized()) for p in mine]; ev.to_mesh_clear()
    lift = info['lift'] or 1e-4; sunk, far = 0, 0
    for p in points + [c for c, _ in faces]:
        hit, n, _, d = skin.find_nearest(p)
        if hit is None: continue
        if (p - hit).dot(n) < lift * .05: sunk += 1
        elif d > lift * 4: far += 1
    if sunk: notes.append(must(f'{info["name"]}: {sunk} points of the patch are in the head or on its skin: the face shows through the drawing', 'Lay it again with sheet.patch, with a larger lift= or more cuts='))
    if far: notes.append(should(f'{info["name"]}: {far} points of the patch stand more than {lift * 4 * 1000:.2g} mm off the head: from the side it floats', 'Lay it again with sheet.patch, and weight it as the skin under it is'))


def write(glb, rig=None):
    """Beside a .glb, '<name>.faces.json': what an engine needs to show the faces of one rig (given, or the only one). A .glb holds the
    strip, the patch and the bones' keys, but no driver, and it holds the keys as samples that slide: so the file lists, for each clip, the
    keys as [seconds from the start of the clip, frame of the strip] (an empty list: a clip with no face keys). For posing by hand it also says where the bone rests, the direction
    it moves in and the step."""
    mine = [(o, mat, *_driven(mat)) for o, mat in _sheets()]
    if not mine: raise ValueError('write: no face sheet in this scene')
    loose = [mat[SHEET]['name'] for _, mat, on, _ in mine if on is None]
    if rig is None:
        if loose: raise ValueError(f'write: {loose[0]} has no control: call sheet.face_control first')
        rigs = {on for _, _, on, _ in mine}
        if len(rigs) > 1: raise ValueError(f'write: {len(rigs)} rigs have face sheets here: say which one with rig=')
        rig = rigs.pop()
    mine = [x for x in mine if x[2] == rig]
    if not mine: raise ValueError(f'write: no face sheet of {rig.name} has a control: call sheet.face_control first')
    fps = bpy.context.scene.render.fps * bpy.context.scene.render.fps_base; out = []          # as the glTF exporter counts
    for o, mat, _, bone in mine:
        info = mat[SHEET]; wrong = []; _wiring(o, mat, info, wrong)
        faults = [x for x in wrong if x.severity == 'must fix']
        if faults: raise ValueError(f'write: {faults[0]}')
        b = rig.data.bones[bone]; local = b.parent.matrix_local.inverted() @ b.matrix_local; clips = {}
        curves = dict(_clip_curves(rig, bone))
        for act, slot in motion._clips(rig).items():
            if not motion._keyed(act, slot): continue
            first = int(act.frame_range[0])                  # where the exporter starts a clip: its own range if it has one, else the first key of any slot
            clips[act.name] = [[round((k.co.x - first) / fps, 5), min(max(math.floor(k.co.y / info['step'] + .5), 0), info['frames'] - 1)] for k in curves[act].keyframe_points] if act in curves else []
        out.append({'material': mat.name, 'frames': info['frames'], 'names': list(info['names']), 'node': b.name, 'rest': [round(x, 6) for x in local.to_translation()],
                    'axis': [round(x, 6) for x in local.to_3x3().col[0].normalized()], 'step': round(info['step'], 6), 'clips': clips})
    path = os.path.splitext(os.path.abspath(bpy.path.abspath(glb)))[0] + '.faces.json'
    with open(path, 'w', encoding='utf-8') as f: json.dump({'format': 'face sheets', 'version': '1.0', 'sheets': out}, f, indent=1)
    return path
