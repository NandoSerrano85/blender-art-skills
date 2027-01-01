"""Show finished work: turntables, camera moves, shots cut together, titles and sound. Blender 5.0 and later. Needs Pillow to write a
film; an MP4 is written by the ffmpeg program where there is one, and by Blender where there is not. The checks are in show_check.py.

    import show, show_check
    show.turntable([fox], 'out/turn', frames=96)                              # folder of frames; the scene is left as it was
    show.move(camera, 'push', 1, 72, subject=[fox])                           # orbit, push, pull, crane, drift: keys on the camera
    edit = show.cut([{'folder': 'out/turn', 'loop': True}, {'folder': 'out/close', 'cross': 8}],
                    titles=[show.title('Maple', at=12, length=60)], sounds=[show.sound('hum.wav', at=0.5)])
    show.write(edit, 'out/film.webp'); show_check.film('out/film.webp.edit.json')

A film is put together here, in numpy, from frame folders that were rendered before: the same result on every Blender, and no colour is
changed on the way. to_sequencer() builds the same film as strips, to go on with in Blender."""
import contextlib, hashlib, json, math, os, re, shutil, struct, tempfile, time, unicodedata, wave
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'show.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
import blf, imbuf, aud
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector, kdtree
import finding, joining, studio

RATE = 48000                                                # samples a second of every sound track
SOCIAL = (.15, .18, .35, .05)                               # top, right, bottom, left of a 9:16 frame: phone apps draw there (research note)


# ------------------------------------------------------------------ pictures
def _load(path):
    """A PNG as bytes 0..255 in floats, (rows, columns, 4), top row first: the numbers as stored."""
    img = bpy.data.images.load(os.path.abspath(path)); img.colorspace_settings.name = 'Non-Color'; w, h = img.size
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1] * 255


def _save(a, path):
    """(rows, columns, 3 or 4) in 0..255 to a PNG, the numbers as given."""
    h, w = a.shape[:2]; alpha = a.shape[2] == 4
    img = bpy.data.images.new('show', w, h, alpha=True); img.colorspace_settings.name = 'Non-Color'
    b = np.ones((h, w, 4), np.float32); b[..., :a.shape[2]] = np.round(np.clip(a, 0, 255)) / 255
    img.pixels.foreach_set(b[::-1].ravel()); img.file_format = 'PNG'
    img.filepath_raw = os.path.abspath(path); img.alpha_mode = 'STRAIGHT' if alpha else 'NONE'
    try: img.save()
    finally: bpy.data.images.remove(img)
    return path


def frame_files(folder):
    """The frames of a folder in their order: 0000.png, 0001.png, ... as turntable writes them."""
    if not os.path.isdir(folder): raise ValueError(f'{folder} is not a folder of frames')
    names = sorted((f for f in os.listdir(folder) if re.fullmatch(r'\d+\.png', f)), key=lambda f: int(f[:-4]))
    if not names: raise ValueError(f'{folder} holds no frames (0000.png, 0001.png, ...): render 0000.png on, or use show.turntable')
    gap = next((k for k, f in enumerate(names) if int(f[:-4]) != int(names[0][:-4]) + k), None)
    if gap is not None: raise ValueError(f'{folder}: the frames are not numbered one after another: {names[gap - 1]} is followed by {names[gap]}')
    return [os.path.join(folder, f) for f in names]


# ------------------------------------------------------------------ subjects
def _keys(thing, path, values, index=-1):
    """Straight keys {frame: value}, a key for each, in the action that the thing's data block has (or gets)."""
    for f, v in values.items():
        if index >= 0: getattr(thing, path)[index] = v
        else: setattr(thing, path, v)
        thing.keyframe_insert(path, index=index, frame=f)
    _linear(thing, path)


def _linear(owner, path):
    ad = owner.animation_data
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            for c in bag.fcurves if bag else ():
                if c.data_path == path:
                    for k in c.keyframe_points: k.interpolation = 'LINEAR'


def _clip(owner, name):
    """A new action for the keys that follow. The one before it is kept on a muted track, so an export still writes it."""
    ad = owner.animation_data or owner.animation_data_create(); old = ad.action
    if old:
        track = ad.nla_tracks.new(); track.name = old.name; strip = track.strips.new(old.name, int(old.frame_range[0]), old); track.mute = True
        if strip.action_slot is None and len(old.slots): strip.action_slot = old.slots[0]
    act = bpy.data.actions.new(name); ad.action = act; ad.action_slot = act.slots.new(id_type=owner.id_type, name=owner.name)


def _render(folder, count, fps):
    """Frames 1..count of the scene as 0000.png, ..., each stamped with what made it. The output settings are put back."""
    sc = bpy.context.scene; r = sc.render; i = r.image_settings; out = []
    keep = [(i, n, getattr(i, n)) for n in ('media_type', 'file_format', 'color_mode', 'color_depth')] + [(r, 'use_multiview', r.use_multiview)]
    try:
        if i.media_type != 'IMAGE': i.media_type = 'IMAGE'
        i.file_format = 'PNG'; r.use_multiview = False
        for k in range(count):
            sc.frame_set(k + 1); r.filepath = os.path.join(folder, f'{k:04d}.png'); bpy.ops.render.render(write_still=True)
            finding.mark(r.filepath, {**finding.stamp(), 'frame': k + 1, 'fps': fps}); out.append(r.filepath)
    finally:
        for owner, name, value in keep: setattr(owner, name, value)
    return out


def sheet(folder, dst='sheet.png', columns=8, width=240):
    """Every frame of a folder on one picture, in order, left to right: look at it before cutting. Needs Pillow."""
    try: from PIL import Image
    except ImportError: raise ValueError('sheet: needs Pillow') from None
    ims = [Image.open(p).convert('RGBA') for p in frame_files(folder)]; h = round(width * ims[0].height / ims[0].width)
    W = Image.new('RGB', (columns * width, -(-len(ims) // columns) * h), (225, 230, 230))
    for k, im in enumerate(ims): im = im.resize((width, h), Image.BOX); W.paste(im, ((k % columns) * width, k // columns * h), im)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True); W.save(dst)
    return dst


SOLID = {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD'}       # what has points that can be measured


def _mark(path):
    """[size, SHA-256] of a file: how a file that was written here is known again."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return [os.path.getsize(path), h.hexdigest()]


def _replaceable(who, path, mark):
    """Refuses unless nothing is at path, or the very file that was written here before, and not protected."""
    if not os.path.lexists(path): return
    if not os.path.isfile(path) or mark is None or _mark(path) != mark: raise ValueError(f'{who}: {path} is there and is not the file that was written here before. Give another name, or move it away')
    if not os.stat(path).st_mode & 0o222: raise ValueError(f'{who}: {path} is write-protected. Give another name, or lift the protection')


def _swap(new, gone, temp):
    """new: [(file made in temp, its place)]; gone: places whose file goes. What is there is moved aside, the new files are moved in, and
    only then is the old deleted. Stopped anywhere, everything is moved back: there is always one whole set."""
    aside = os.path.join(temp, 'before'); os.makedirs(aside); moved, put = [], []
    try:
        for i, p in enumerate([place for _, place in new] + gone):
            if os.path.lexists(p): os.replace(p, os.path.join(aside, str(i))); moved.append((os.path.join(aside, str(i)), p))
        for made, place in new: os.replace(made, place); put.append(place)
    except BaseException:
        for p in put: os.remove(p)
        for old, p in moved: os.replace(old, p)
        raise
    shutil.rmtree(aside)


def _clear(temp):
    """Takes the working folder away, unless old files could not be moved back and still lie in it."""
    aside = os.path.join(temp, 'before')
    if not (os.path.isdir(aside) and os.listdir(aside)): shutil.rmtree(temp, ignore_errors=True)


def _alive(pid):
    if os.name == 'nt':                                     # signal 0 is not a question there
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if h: ctypes.windll.kernel32.CloseHandle(h)
        return bool(h)
    try: os.kill(pid, 0)
    except ProcessLookupError: return False
    except OSError: return True
    return True


@contextlib.contextmanager
def _claimed(who, lock):
    """One run at a time writes to a place: a small file with the process and the time says who. What a run that is gone left behind is
    taken over, and said."""
    said = f'{who}: another run is writing here ({lock}). Wait for it, or remove that file if no run is left'
    for _ in range(2):
        try: fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); break
        except FileExistsError:
            try:
                with open(lock, encoding='utf-8') as f: pid = int(f.read().split()[0])
            except (OSError, ValueError, IndexError): pid = None
            if (pid and _alive(pid)) or (pid is None and time.time() - os.path.getmtime(lock) < 60): raise ValueError(said) from None
            print(f'{who}: a run that is gone left {lock}; taken over'); os.remove(lock)
    else: raise ValueError(said)
    with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write(f'{os.getpid()} {time.strftime("%Y-%m-%dT%H:%M:%S")}')
    try: yield
    finally:
        if os.path.exists(lock): os.remove(lock)


def _shown(subject):
    """The objects a picture is of: the ones given (one object or a list), or everything that renders and is neither lamp, camera, backdrop
    nor something the studio made. A given object of a kind that cannot be measured is refused by name, never left out."""
    if isinstance(subject, bpy.types.Object): subject = [subject]
    if subject is not None:
        objs = list(subject)
        for o in objs:
            if o.type in ('LIGHT', 'CAMERA', 'LIGHT_PROBE', 'SPEAKER'): raise ValueError(f'{o.name}: a {o.type.lower().replace("_", " ")} is not part of a subject. Leave it out of subject=; lamps and camera stay where they are')
            if o.type not in SOLID | {'ARMATURE', 'EMPTY', 'LATTICE'}: raise ValueError(f'{o.name}: a {o.type.lower()} object has no points to measure. Leave it out of subject=, or convert it to a mesh')
    else: objs = [o for o in bpy.context.scene.objects if o.name in studio.shown() and not o.get('studio') and o.name.split('.')[0] != 'sweep' and o.type in SOLID | {'ARMATURE', 'EMPTY'}]
    if not [o for o in objs if o.type in SOLID or o.instance_type == 'COLLECTION' or o.children]: raise ValueError('there is nothing to show: give subject= the objects')
    return objs


def _family(objs):
    """The objects and all that hangs on them: what belongs to the subject."""
    kids = _children(); out, todo = {}, list(objs)
    while todo:
        o = todo.pop()
        if o.name in out: continue
        out[o.name] = o; todo += [c for c in kids.get(o.name, []) if c.type in SOLID | {'ARMATURE', 'EMPTY'}]
    return list(out.values())


def _children():
    kids = {}
    for o in bpy.context.scene.objects:
        if o.parent: kids.setdefault(o.parent.name, []).append(o)
    return kids


@contextlib.contextmanager
def _as_rendered():
    """For the time of a measurement the viewport shows what a render shows: what is hidden from view only, and modifiers off on screen only."""
    keep, shut = [], []
    def layers():
        todo = [((), bpy.context.view_layer.layer_collection)]
        while todo:
            path, c = todo.pop()
            if c.exclude or c.collection.hide_render: continue
            todo += [(path + (k.name,), k) for k in c.children]
            yield path, c
    def layer(path):
        c = bpy.context.view_layer.layer_collection
        for name in path: c = c.children[name]
        return c
    try:
        for c in [c.collection for _, c in layers() if c.collection.hide_viewport]: keep.append((c, 'hide_viewport', True)); c.hide_viewport = False
        for path in [path for path, c in layers() if c.hide_viewport]: shut.append(path); layer(path).hide_viewport = False
        for o in bpy.context.view_layer.objects:
            if o.hide_render: continue
            if o.hide_viewport: keep.append((o, 'hide_viewport', True)); o.hide_viewport = False
            if o.hide_get(): keep.append((o, None, True)); o.hide_set(False)
            for m in o.modifiers:
                if m.show_viewport != m.show_render: keep.append((m, 'show_viewport', m.show_viewport)); m.show_viewport = m.show_render
        bpy.context.view_layer.update()
        yield
    finally:
        for owner, name, value in reversed(keep):
            if name: setattr(owner, name, value)
            else: owner.hide_set(value)
        for path in shut: layer(path).hide_viewport = True
        bpy.context.view_layer.update()


def _co(ob):
    """Every point of one evaluated object, in its own space."""
    if ob.type in ('CURVES', 'POINTCLOUD'):
        a = ob.data.attributes.get('position'); n = len(a.data) if a else 0; co = np.empty(n * 3, np.float32)
        if n: a.data.foreach_get('vector', co)
        return co.reshape(n, 3)
    me = ob.to_mesh()
    if me is None: return np.empty((0, 3), np.float32)
    n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); ob.to_mesh_clear()
    return co.reshape(n, 3)


def _outline(ob, few):
    """Points of one evaluated object in its own space: the farthest in 26 directions, so that no spike is missed, and a sample between."""
    co = _co(ob); n = len(co)
    if not n: return []
    ways = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], np.float32)
    keep = set(int(i) for i in np.argmax(co @ ways.T, axis=0))
    if not few: keep.update(range(0, n, max(1, n // 3000)))
    return [Vector(co[i].tolist()) for i in sorted(keep)]


def _cloud(seen, full=False, per=400, marks=None):
    """{object that renders: its points in the world now}, instances counted to the object that makes them. full: every point, else at
    most `per` of them, the same ones each time. marks={} is filled with the middle and the box corners of each, which do not depend on the
    order of the points."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); out, known, nine = {}, {}, {}
    for inst in dg.object_instances:
        top = inst.parent if inst.is_instance else inst.object
        if top is None or top.original.name not in seen: continue
        ob = inst.object
        if ob.type not in SOLID: continue
        key = (ob.data.as_pointer() if ob.data else ob.name, inst.is_instance)
        if key not in known:
            co = _co(ob).astype(np.float64); mark = None
            if marks is not None and len(co):
                lo, hi = co.min(0), co.max(0)
                mark = np.array([co.mean(0)] + [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            if not full and len(co) > per: co = co[::-(-len(co) // per)]
            known[key] = co, mark
        M = np.array(inst.matrix_world, np.float64); co, mark = known[key]
        out.setdefault(top.original.name, []).append(co @ M[:3, :3].T + M[:3, 3])
        if mark is not None: nine.setdefault(top.original.name, []).append(mark @ M[:3, :3].T + M[:3, 3])
    if marks is not None: marks.update({n: np.array((v.min(0), v.max(0), v.mean(0))) for n, v in ((n, np.concatenate(v)) for n, v in nine.items())})
    out = {n: np.concatenate(v) for n, v in out.items()}
    return out if full else {n: v[::-(-len(v) // per)] if len(v) > per else v for n, v in out.items()}


def surface_points(objs):
    """Points on what renders of these objects, as it is at this frame: meshes, curves and text with their modifiers, and the instances they
    make (geometry nodes, object particles, collection instances). Strand hair is not measured."""
    wanted = {o.name for o in objs}; seen = studio.shown(); dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P, known = [], {}
    for inst in dg.object_instances:
        top = inst.parent if inst.is_instance else inst.object
        if top is None or top.original.name not in wanted or top.original.name not in seen or top.original.get('studio'): continue
        ob = inst.object
        if ob.type not in SOLID: continue
        key = (ob.data.as_pointer() if ob.data else ob.name, inst.is_instance)
        if key not in known: known[key] = _outline(ob, inst.is_instance)
        M = inst.matrix_world.copy(); P += [M @ v for v in known[key]]
    if not P: raise ValueError('there is nothing to show: nothing of the subject renders')
    return P


# ------------------------------------------------------------------ what turns
def _pointed(thing):
    """The objects that a modifier names in its own fields."""
    for p in thing.bl_rna.properties:
        if p.type == 'POINTER' and p.identifier != 'rna_type' and p.fixed_type and p.fixed_type.identifier == 'Object':
            t = getattr(thing, p.identifier)
            if t: yield t


def _node_objects(m):
    """The objects that a geometry-nodes modifier is given, or that its nodes name."""
    inputs = getattr(getattr(m, 'properties', None), 'inputs', None)
    if inputs is not None: values = [getattr(getattr(inputs, p.identifier, None), 'value', None) for p in inputs.bl_rna.properties if p.identifier not in ('rna_type', 'name')]
    else: values = [m[k] for k in m.keys()]
    values += [s.default_value for n in m.node_group.nodes for s in n.inputs if s.type == 'OBJECT' and not s.is_linked]
    return [v for v in values if isinstance(v, bpy.types.Object)]


def _textured(tree, seen):
    """The objects whose coordinates the nodes of a material take."""
    if tree is None or tree.name_full in seen: return
    seen.add(tree.name_full)
    for n in tree.nodes:
        if n.type == 'TEX_COORD' and n.object: yield n.object
        elif n.type == 'GROUP': yield from _textured(n.node_tree, seen)


def _needs(o):
    """[(object that o reads, by what)]: modifiers, geometry nodes, constraints of the object and of its bones."""
    out = []
    for m in o.modifiers:
        if not m.show_render: continue
        out += [(t, f'modifier {m.name}') for t in _pointed(m)]
        if m.type == 'UV_PROJECT': out += [(p.object, f'modifier {m.name}') for p in m.projectors if p.object]
        if m.type == 'NODES' and m.node_group: out += [(t, f'modifier {m.name}') for t in _node_objects(m)]
    for c in list(o.constraints) + [c for b in (o.pose.bones if o.pose else []) for c in b.constraints]:
        if c.mute or c.influence == 0: continue
        out += [(t, f'constraint {c.name}') for t in list(_pointed(c)) + [x.target for x in getattr(c, 'targets', [])] if t]
    for slot in o.material_slots:
        m = slot.material
        if m and m.use_nodes: out += [(t, f'material {m.name}') for t in _textured(m.node_tree, set())]
    return [(t, how) for t, how in out if t != o]


def _solid(o, seen):
    """Does it put something into the picture?"""
    if o.name not in seen: return False
    if o.instance_type == 'COLLECTION': return True
    if o.type == 'CURVE': return bool(o.data.bevel_depth or o.data.extrude or o.data.bevel_object)
    return o.type in SOLID


def _roots(objs, mine, seen, kids):
    """The top objects to turn: a parent is taken with them only while nothing under it belongs to the set around the subject."""
    def under(x):
        while x:
            if x.name in mine: return True
            x = x.parent
        return False
    known = {}
    def shared(p):
        if p.name not in known:
            todo, known[p.name] = [p], False
            while todo:
                x = todo.pop(); todo += kids.get(x.name, [])
                if x.type == 'CAMERA' or (x.type == 'LIGHT' and not under(x)) or (_solid(x, seen) and not under(x)): known[p.name] = True; break
        return known[p.name]
    out = {}
    for o in objs:
        while o.parent and (o.parent.name in mine or not shared(o.parent)): o = o.parent
        out[o.name] = o
    def held(o):
        while o.parent:
            o = o.parent
            if o.name in out: return True
        return False
    return [o for o in out.values() if not held(o)]


def _turning(objs):
    """(the top objects to turn, everything that turns with them). What the subject reads and nobody sees (a cutter, an empty, a lattice,
    a rig) is turned along. Whether the rest works out is not guessed here: _measure tries it."""
    seen = studio.shown(); kids = _children(); mine = {o.name for o in objs}; todo = list(objs); helpers = set()
    def below(r):
        out, todo = {}, [r]
        while todo:
            x = todo.pop(); out[x.name] = x; todo += kids.get(x.name, [])
        return out
    while True:
        roots = _roots(todo, mine, seen, kids); turned = {}
        for r in roots: turned.update(below(r))
        more = []
        for x in turned.values():
            for t, how in _needs(x):
                if t.name not in turned and t.type not in ('CAMERA', 'LIGHT') and not any(_solid(y, seen) for y in below(t).values()): more.append(t)
        if not more: break
        mine.update(t.name for t in more); helpers.update(t.name for t in more); todo += more
    for x in bpy.context.scene.objects:                    # a helper that something outside reads too must not move
        if x.name in turned or x.name not in seen: continue
        for t, how in _needs(x):
            if t.name in helpers and t.type != 'ARMATURE': raise ValueError(f'turntable: {x.name} would move with the subject: both use {t.name} ({how}). Give {x.name} a {t.type.lower()} of its own')
    for x in turned.values():
        rb, world = x.rigid_body, bpy.context.scene.rigidbody_world
        if rb and rb.type == 'ACTIVE' and not rb.kinematic and world and world.enabled: raise ValueError(f'turntable: {x.name} is an active rigid body, which the simulation places and no parent turns. Bake it to keys or take the rigid body off')
        for m in x.modifiers:
            if m.type in ('CLOTH', 'SOFT_BODY') and m.show_render and not m.point_cache.is_baked: raise ValueError(f'turntable: {x.name} has {m.name}, which would simulate again while it turns. Apply it at the frame you want')
    return roots, list(turned.values())


def _held_by(o):
    """What could hold an object or its points in place, for the sentence that refuses it."""
    got = [f'the constraint {c.name}' for c in o.constraints if not c.mute and c.influence]
    if o.animation_data and o.animation_data.drivers: got.append('a driver')
    got += [f'the modifier {m.name}' for m in o.modifiers if m.show_render and (_needs_any(m) or m.type in ('CLOTH', 'SOFT_BODY', 'NODES'))]
    if o.parent and o.parent_type in ('VERTEX', 'VERTEX_3'): got.append('a vertex parent')
    parts = [m.particle_system.settings for m in o.modifiers if m.type == 'PARTICLE_SYSTEM']
    if any(p.type == 'EMITTER' or p.render_type in ('OBJECT', 'COLLECTION') for p in parts):
        placed = ', nor do the instances they place' if any(p.render_type in ('OBJECT', 'COLLECTION') for p in parts) else ''
        got.insert(0, f'particles that simulate and do not turn with it{placed} (bake them into geometry, or turn without them)')
    return ', '.join(got[:2]) or 'something that reads a place in the world'


def _needs_any(m):
    return any(True for _ in _pointed(m)) or any(p.type == 'POINTER' and p.fixed_type and p.fixed_type.identifier == 'Collection' and getattr(m, p.identifier) for p in m.bl_rna.properties)


def _materials(o):
    return [s.material for s in o.material_slots if s.material and s.material.use_nodes and s.material.node_tree]


def _no_surface(o):
    """A fog or a smoke box: every material gives a volume and no surface."""
    def bare(m):
        out = m.node_tree.get_output_node('ALL')
        return out is not None and not out.inputs['Surface'].is_linked and out.inputs['Volume'].is_linked
    got = _materials(o); return bool(got) and len(got) == len(o.material_slots) and all(bare(m) for m in got)


def _left_inside(turned):
    """What renders, is not part of the subject and stands within its box: most likely a piece that was left out of subject=. A floor, a
    plinth or a table lies under the box, a backdrop reaches round it, a thing beside it lies outside."""
    sc = bpy.context.scene; mine = {x.name for x in turned}; cloud = _cloud(studio.shown())
    own = [v for n, v in cloud.items() if n in mine]
    if not own: return []
    own = np.concatenate(own); lo, hi = own.min(0), own.max(0); slack = .05 * float(np.linalg.norm(hi - lo)); out = []
    for name, v in cloud.items():
        o = sc.objects[name]
        if name in mine or o.get('studio') or name.split('.')[0] == 'sweep' or not o.visible_camera or _no_surface(o): continue
        if (v.min(0) >= lo - slack).all() and (v.max(0) <= hi + slack).all() and v.max(0)[2] > lo[2] + slack: out.append(name)
    return sorted(out)


def _apart(a, b):
    """The largest distance from a point of one set to the nearest of the other, both ways."""
    worst = 0.0
    for x, y in ((a, b), (b, a)):
        tree = kdtree.KDTree(len(y))
        for i, v in enumerate(y): tree.insert(v, i)
        tree.balance()
        for v in x[::max(1, len(x) // 2000)]: worst = max(worst, tree.find(v)[2])
    return worst


def _same(want, got, tol):
    """Are two {name: points} the same shape in the same place? By the order of the points first; then as sets, over all of them at once,
    for a solver gives the same points in another order, and blades of a fan change places. The sets need every point, not a sample."""
    if want.keys() == got.keys() and all(want[n].shape == got[n].shape and (not len(want[n]) or np.abs(got[n] - want[n]).max() <= tol) for n in want): return True
    if not want or not got: return False
    a, b = np.concatenate(list(want.values())), np.concatenate(list(got.values()))
    if a.shape == b.shape:                                  # cheap and enough where it holds: sorted along a slant, they pair off
        way = np.array((.5377, .6131, .5781))
        if not len(a) or np.abs(a[np.argsort(a @ way)] - b[np.argsort(b @ way)]).max() <= tol: return True
    return len(a) > 0 and len(b) > 0 and _apart(a, b) <= tol


def _sample(seen):
    return max(16, min(400, 200000 // max(1, len(seen))))


def _posed(frames):
    """Before the turntable is put in: where everything stands on every frame."""
    sc = bpy.context.scene; seen = studio.shown(); out = {}
    for f in range(1, frames + 1):
        sc.frame_set(f); marks = {}; out[f] = _cloud(seen, per=_sample(seen), marks=marks), marks
    sc.frame_set(1); return out


def _measure(pivot, turned, axis, frames, base):
    """Turns the pivot by hand and compares every point: what belongs to the subject must be where a rigid turn puts it, everything else
    that renders must not have moved, and with the pivot at 0 the subject must be where it was before the pivot went in. A few angles are
    tried first, then every frame at its own angle. Refuses by name what fails."""
    sc = bpy.context.scene; seen = studio.shown(); mine = {x.name for x in turned}; per = _sample(seen); centre = np.array((axis[0], axis[1], 0.0))
    def turn(P, a):
        c, s = math.cos(a), math.sin(a); return (P - centre) @ np.array(((c, s, 0), (-s, c, 0), (0, 0, 1))) + centre
    def posed(a, full=False, marks=None):
        pivot.rotation_euler.z = a; bpy.context.view_layer.update(); return _cloud(seen, full=full, per=per, marks=marks)
    def compare(f, a, before, scale):
        tol = 1e-3 * max(1e-3, scale[0]) + 1e-6 * scale[1]; now = posed(a)
        def fits(name, was, is_):
            if was is None or is_ is None: return False
            want = turn(was, a) if name in mine else was
            return want.shape == is_.shape and (not len(want) or np.abs(is_ - want).max() <= tol)
        if all(fits(n, before.get(n), now.get(n)) for n in set(before) | set(now)): return
        was, is_ = posed(0.0, True), posed(a, True)          # by order it does not fit: as sets, with every point
        whole = _same({n: turn(v, a) for n, v in was.items() if n in mine}, {n: v for n, v in is_.items() if n in mine}, tol)
        for name in sorted(set(was) | set(is_)):
            w, i, o = was.get(name), is_.get(name), sc.objects[name]
            if name in mine and whole: continue
            if w is not None and i is not None and _same({name: turn(w, a) if name in mine else w}, {name: i}, tol): continue
            if name not in mine:
                reads = next((t.name for t, _ in _needs(o) if t.name in mine), None)
                raise ValueError(f'turntable: {name} moves with the subject{f", both use {reads}" if reads else ""}, and it is not part of it. Add it to subject=, or cut what ties it to the subject')
            same = w is not None and i is not None and w.shape == i.shape
            if same and np.abs(i - w).max() <= tol: how = 'stands still while the rest turns'
            elif same and np.abs(i - turn(w, 2 * a)).max() <= tol: how = 'turns twice as far as the rest'
            else: how = 'does not turn as one with the rest'
            raise ValueError(f'turntable: {name} {how} (frame {f}): it has {_held_by(o)}. Apply or remove that, or give subject= what it reads')
    def scale_of(before):
        own = [v for n, v in before.items() if n in mine and len(v)]
        if not own: raise ValueError('there is nothing to show: nothing of the subject renders')
        own = np.concatenate(own); return float(np.linalg.norm(own.max(0) - own.min(0))), float(np.abs(own).max())
    for f in sorted({1, 1 + frames // 3, 1 + 2 * frames // 3}):         # quick: most of what fails, fails here
        sc.frame_set(f); before = posed(0.0); scale = scale_of(before)
        for degrees in (37, 90, 180): compare(f, math.radians(degrees), before, scale)
    for f in range(1, frames + 1):                                      # and every frame that will be rendered, at its angle
        sc.frame_set(f); marks = {}; before = posed(0.0, marks=marks); scale = scale_of(before); tol = 1e-3 * max(1e-3, scale[0]) + 1e-6 * scale[1]
        was, were = base[f]
        for name in sorted(mine & (set(was) | set(before))):
            w, i = was.get(name), before.get(name)
            if w is not None and i is not None and w.shape == i.shape and (not len(w) or np.abs(i - w).max() <= tol): continue
            if name in were and name in marks and np.abs(marks[name] - were[name]).max() <= tol: continue
            raise ValueError(f'turntable: {name} is not where your animation puts it once the turntable is in (frame {f}): it hangs on something that moves and holds more than the subject. Give that to subject= too, or unparent it')
        compare(f, 2 * math.pi * (f - 1) / frames, before, scale)
    pivot.rotation_euler.z = 0.0


def _slides(turned):
    """[object and what it reads]: patterns that are read from something which does not turn, and so move over the surface."""
    names = {x.name for x in turned}; out = []
    for x in turned:
        uv = {f'modifier {m.name}' for m in x.modifiers if m.type in ('UV_PROJECT', 'UV_WARP')}
        out += [f'{x.name} reads {t.name}' for t, how in _needs(x) if t.name not in names and (how.startswith('material ') or how in uv)]
    return sorted(set(out))


@contextlib.contextmanager
def _restored():
    """Everything a turntable adds or changes is taken back at the end, also when it fails half way."""
    sc = bpy.context.scene; r = sc.render
    kinds = ('scenes', 'objects', 'meshes', 'materials', 'lights', 'cameras', 'worlds', 'collections', 'actions')
    before = {k: set(getattr(bpy.data, k)) for k in kinds}
    keep = [(sc, n, getattr(sc, n)) for n in ('camera', 'world', 'frame_start', 'frame_end')]
    keep += [(r, n, getattr(r, n)) for n in ('resolution_x', 'resolution_y', 'resolution_percentage', 'filepath', 'use_border', 'use_crop_to_border', 'use_sequencer')]
    keep += [(m, 'camera', m.camera) for m in sc.timeline_markers if m.camera]
    now = sc.frame_current, sc.frame_subframe; fake = {w: w.use_fake_user for w in bpy.data.worlds}
    parents = []
    try:
        yield parents
    finally:
        for o, parent, kind, bone, inverse in parents:
            o.parent = parent
            if parent: o.parent_type = kind; o.parent_bone = bone
            o.matrix_parent_inverse = inverse
        for o, n, v in keep: setattr(o, n, v)
        for w, v in fake.items(): w.use_fake_user = v
        for k in kinds:                                     # objects first, then what only they used
            for d in [d for d in getattr(bpy.data, k) if d not in before[k]]: getattr(bpy.data, k).remove(d)
        sc.frame_set(now[0], subframe=now[1])


def _swept(P, axis, n=24):
    """Points that bound the solid which the subject sweeps in one turn about the upright axis: rings at the heights where it is."""
    P = np.array([tuple(p) for p in P]); r = np.hypot(P[:, 0] - axis[0], P[:, 1] - axis[1]); lo, hi = P[:, 2].min(), P[:, 2].max()
    span = max(hi - lo, 1e-9); k = np.minimum(((P[:, 2] - lo) / span * n).astype(int), n - 1); out = []
    for i in sorted(set(k)):
        s = k == i; R = r[s].max() / math.cos(math.pi / 16)      # 16 corners that hold the circle, not cut it
        for z in (P[s, 2].min(), P[s, 2].max()):
            out += [Vector((axis[0] + R * math.cos(a), axis[1] + R * math.sin(a), z)) for a in (2 * math.pi * j / 16 for j in range(16))]
    return out


def _dots(points):
    """One object of one vertex for each point, so that studio's framing, which reads the boxes of objects, reads these points."""
    out = []
    for i, p in enumerate(points):
        me = bpy.data.meshes.new('swept'); me.from_pydata([tuple(p)], [], []); o = bpy.data.objects.new(f'swept {i}', me)
        bpy.context.scene.collection.objects.link(o); out.append(o)
    return out


def in_frame(camera, P):
    """(lowest x, lowest y, highest x, highest y) of the points in the picture, 0..1 from the lower left; None when one is behind the camera."""
    sc = bpy.context.scene; bpy.context.view_layer.update(); q = [world_to_camera_view(sc, camera, p) for p in P]
    if any(p.z <= 0 for p in q): return None
    return [min(p.x for p in q), min(p.y for p in q), max(p.x for p in q), max(p.y for p in q)]


def _tones(path, camera, P):
    """(burnt, sunk): the shares of the points of the subject whose picture is white to the top of the file, or black to the bottom of it.
    Nothing is left to see there."""
    a = _load(path); h, w = a.shape[:2]; sc = bpy.context.scene
    q = [world_to_camera_view(sc, camera, p) for p in P[::max(1, len(P) // 1500)]]
    at = [(min(h - 1, int((1 - p.y) * h)), min(w - 1, int(p.x * w))) for p in q if 0 <= p.x < 1 and 0 < p.y <= 1]
    n = max(1, len(at))
    return sum(bool(a[i, j, :3].min() >= 254) for i, j in at) / n, sum(bool(a[i, j, :3].max() <= 4) for i, j in at) / n


def _lamp_places():
    return {o.name: [round(v, 5) for row in o.matrix_world for v in row] for o in studio.lamps()}


# ------------------------------------------------------------------ turntable
def _at_edge(count, objs, camera, folder):
    """Per frame, whether the subject touches the edge of the picture, read from a small render of it alone: a scene of its own with the
    subject and the camera, no world and nothing else. It sees what the points may miss, and the person's scene is not touched."""
    main = bpy.context.scene; alone = bpy.data.scenes.new('turntable alone'); out = []
    try:
        for o in objs + [camera]: alone.collection.objects.link(o)
        alone.camera = camera; alone.world = None; r = alone.render; r.engine = 'CYCLES'; alone.cycles.samples = 1; alone.cycles.use_denoising = False
        r.film_transparent = True; r.use_compositing = False; r.use_sequencer = False; r.use_motion_blur = False
        r.resolution_x, r.resolution_y = main.render.resolution_x, main.render.resolution_y; r.pixel_aspect_x, r.pixel_aspect_y = main.render.pixel_aspect_x, main.render.pixel_aspect_y
        r.resolution_percentage = max(1, min(100, round(16000 / max(r.resolution_x, r.resolution_y))))
        r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.filepath = os.path.join(folder, 'alone.png')
        for k in range(count):
            alone.frame_set(k + 1); bpy.ops.render.render(write_still=True, scene=alone.name)
            a = _load(r.filepath)[..., 3] > 127
            out.append(bool(a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any()))
    finally: bpy.data.scenes.remove(alone)
    return out


def turntable(subject, folder, frames=96, elevation=12, lens=70, margin=1.12, size=(1200, 1200), fps=24, camera=None, light='auto', backdrop=True, axis=None, _look=True):
    """The subject turns once round an upright axis through the middle of its footprint (axis=(x, y) for another), and the camera, the lamps
    and the backdrop stand still. Writes folder/0000.png ... and folder/turntable.json, which show_check.turntable reads. N frames are N
    equal steps: the frame after the last would be the first, so it is not rendered. The camera is framed by studio.camera on the solid
    that the turn sweeps, so a long subject stays inside (camera= keeps yours). light='auto' sets studio.softbox and a backdrop only when
    the scene has no lamp of its own. Renders with the engine, samples and view transform the scene has (studio.settings). The scene is left
    as it was, also when a render fails. Returns the record."""
    if frames < 3: raise ValueError('turntable: fewer than 3 frames is no turn')
    if min(size) < 1 or lens <= 0 or fps <= 0 or margin <= 0 or not -90 < elevation < 90: raise ValueError('turntable: size, lens, fps and margin are above 0, and elevation lies between -90 and 90')
    sc = bpy.context.scene; folder = os.path.abspath(folder); os.makedirs(folder, exist_ok=True)
    objs = _shown(subject); mine = os.path.join(folder, 'turntable.json')
    _turning(objs)                                           # what is refused without trying is refused before a file is made
    with _claimed('turntable', os.path.join(folder, '.lock')): return _turn(objs, folder, frames, elevation, lens, margin, size, fps, camera, light, backdrop, axis, _look)


def _earlier(folder):
    """What an earlier turntable wrote into a folder, {name: mark}. Refuses what is in the way."""
    mine = os.path.join(folder, 'turntable.json')
    old = {}                                                # frames that an earlier turntable wrote here: these and no others are replaced
    if os.path.isfile(mine):
        try:
            with open(mine, encoding='utf-8') as f: record = json.load(f)
        except ValueError: record = None
        if not isinstance(record, dict) or record.get('kind') != 'turntable': raise ValueError(f'turntable: {mine} is there and no turntable wrote it. Give it an empty folder')
        old = {n: m for n, m in (record.get('marks') or {}).items() if re.fullmatch(r'\d+\.png', n)}      # names of our own kind only: nothing outside the folder
        if not os.stat(mine).st_mode & 0o222: raise ValueError(f'turntable: {mine} is write-protected. Give another folder, or lift the protection')
    stray = sorted(f for f in os.listdir(folder) if re.fullmatch(r'\d+\.png', f) and f not in old)
    if stray: raise ValueError(f'turntable: {folder} already holds {len(stray)} frames that no turntable wrote ({stray[0]}). Give it an empty folder')
    for n, m in old.items(): _replaceable('turntable', os.path.join(folder, n), m)
    return old


def _turn(objs, folder, frames, elevation, lens, margin, size, fps, camera, light, backdrop, axis, _look):
    sc = bpy.context.scene; mine = os.path.join(folder, 'turntable.json'); old = _earlier(folder)
    temp = tempfile.mkdtemp(prefix='.rendering-', dir=folder)          # a new folder; an earlier turn stays until this one is whole
    try:
        with _as_rendered(), _restored() as parents:
            for m in sc.timeline_markers: m.camera = None
            sc.render.use_border = sc.render.use_crop_to_border = sc.render.use_sequencer = False
            roots, turned = _turning(objs); whole = [x for x in turned if x.type in SOLID | {'ARMATURE', 'EMPTY'}]
            P = []                                              # what the subject's own motion sweeps, not only where it starts
            for f in range(1, frames + 1, max(1, frames // 16)): sc.frame_set(f); P += surface_points(whole)
            sc.frame_set(1)
            if axis is None: axis = tuple((min(p[i] for p in P) + max(p[i] for p in P)) / 2 for i in (0, 1))
            seen = studio.shown(); mine_ = {x.name for x in turned}
            start_ = _cloud(seen, full=True); sc.frame_set(frames + 1); end_ = _cloud(seen, full=True); sc.frame_set(1)     # the subject's own loop, before it is turned
            wide = float(np.linalg.norm(np.ptp(np.concatenate([v for n, v in start_.items() if n in mine_]), axis=0))) or 1.0
            one, two = ({n: v for n, v in c.items() if n in mine_ and len(v)} for c in (start_, end_))
            jumps = {} if _same(one, two, 1e-3 * wide) else {n: _apart(v, two[n]) / wide if n in two else 1.0 for n, v in one.items()}
            dots = _dots(_swept(P, axis))
            if camera is None:
                camera = studio.camera(dots, azimuth=0, elevation=elevation, lens=lens, margin=margin, size=size)
            else:
                sc.camera = camera; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
            if light == 'auto' and not studio.lamps() and not any(o.get('studio') for o in sc.objects):
                studio.softbox(dots)
            if backdrop and light == 'auto' and not any(o.name.split('.')[0] == 'sweep' for o in sc.objects) and not sc.render.film_transparent:
                studio.sweep(dots)
            for o in dots: bpy.data.objects.remove(o)
            base = _posed(frames)
            pivot = bpy.data.objects.new('turntable spin', None); sc.collection.objects.link(pivot); pivot.location = (axis[0], axis[1], 0)
            bpy.context.view_layer.update()
            held = [(o, o.matrix_world.copy(), o.matrix_basis.copy()) for o in roots]
            for o, world, basis in held:
                parents.append((o, o.parent, o.parent_type, o.parent_bone, o.matrix_parent_inverse.copy()))
                inverse = pivot.matrix_world.inverted() @ world @ basis.inverted() if o.parent else pivot.matrix_world.inverted()
                o.parent = pivot; o.parent_type = 'OBJECT'; o.matrix_parent_inverse = inverse
            _measure(pivot, turned, axis, frames, base)
            slides = _slides(turned)
            if slides: print(f'turntable: a pattern slides over the surface: {"; ".join(slides[:3])}, which does not turn')
            sc.frame_set(1); bpy.context.view_layer.update(); left = _left_inside(turned)
            if left: print(f'turntable: {", ".join(left[:5])} stands inside the subject and does not turn with it. Give it to subject= too, or hide it from the render')
            _keys(pivot, 'rotation_euler', {1: 0.0, frames + 1: 2 * math.pi}, index=2)
            sc.frame_start, sc.frame_end = 1, frames
            still = None
            for f in range(1, frames + 1):                      # the camera stands still: asked of its place on every frame, whatever might move it
                sc.frame_set(f); lensed = camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=size[0], y=size[1])
                at = np.concatenate([np.array(camera.matrix_world).ravel(), np.array(lensed).ravel()])
                if still is None: still = at
                elif np.abs(at - still).max() > 1e-5 * max(1.0, float(np.abs(still).max())): raise ValueError(f'turntable: {camera.name} moves or changes its lens (frame {f}): on a turntable the camera stands still. Leave camera= out, or stop what moves it')
            paths = _render(temp, frames, fps) if _look else []
            if not _look:
                record_jump = round(max(jumps.values(), default=0.0), 4); return {'jump': record_jump, 'left': left, 'slides': slides}          # measured and posed, nothing rendered: for the tests
            record = {'kind': 'turntable', 'frames': frames, 'fps': fps, 'size': list(size), 'axis': [round(v, 5) for v in axis], 'view transform': sc.view_settings.view_transform,
                      'files': [os.path.basename(p) for p in paths], 'angles': [], 'lamps': [], 'box': [], 'blown': [], 'sunk': [], 'jump': round(max(jumps.values(), default=0.0), 4),
                      'jumping': sorted(n for n, v in jumps.items() if v > .01), 'left': left, 'slides': slides,
                      'unmeasured': sorted(o.name for o in whole if any(p.settings.type == 'HAIR' and p.settings.render_type == 'PATH' for p in o.particle_systems))}
            for k, path in enumerate(paths):
                sc.frame_set(1 + k); bpy.context.view_layer.update(); P = surface_points(whole)
                record['angles'].append(round(math.degrees(pivot.matrix_world.to_euler().z) % 360, 4))
                record['lamps'].append(_lamp_places()); box = in_frame(camera, P)
                record['box'].append(None if box is None else [round(v, 4) for v in box]); burnt, sunk = _tones(path, camera, P); record['blown'].append(round(burnt, 4)); record['sunk'].append(round(sunk, 4))
            if _look: record['edge'] = _at_edge(frames, whole, camera, temp)
        record['marks'] = {n: _mark(os.path.join(temp, n)) for n in record['files']}
        made = os.path.join(temp, 'turntable.json')
        with open(made, 'w', encoding='utf-8') as f: json.dump(record, f, indent=1)
        if _earlier(folder) != old: raise ValueError(f'turntable: {folder} changed while the turn was rendered. Nothing there was touched; render into another folder')
        _swap([(os.path.join(temp, n), os.path.join(folder, n)) for n in record['files']] + [(made, mine)], [os.path.join(folder, n) for n in old if n not in record['files']], temp)
    finally: _clear(temp)
    return record


# ------------------------------------------------------------------ camera moves
def ease(u):
    """0 to 1 for 0 to 1, starting and ending at rest and without a jolt: 10u^3 - 15u^4 + 6u^5 (speed and acceleration 0 at both ends)."""
    u = min(1.0, max(0.0, u))
    return u * u * u * (10 - u * (15 - 6 * u))


MOVES = {'orbit': 60.0, 'push': .35, 'pull': .35, 'crane': 20.0, 'drift': 6.0}


def move(camera, kind, start, end, subject=None, amount=None, margin=1.05, focus=True, floor=None):
    """Keys the camera from frame start to end, a key on every frame, eased by ease(). It looks at the middle of the subject, upright (no
    roll), and is drawn back, by the same factor on every frame, until the subject is inside every frame. kind, and what amount says:
        orbit   degrees of arc round the subject (60), centred on where the camera stands
        push    how much further off it starts, as a share of the distance (.35); it ends where the camera stands
        pull    the same the other way: starts where the camera stands, ends further off
        crane   degrees of height it rises to the camera's place (20); a shorter rise where that would start under floor (default: the foot
                of the subject)
        drift   degrees of arc (6), with a push of a hundredth of that: a still picture that breathes
    focus: with depth of field on, the focus distance is keyed to the subject. The keys go into a clip of their own (the camera's earlier action is kept on a muted track).
    show_check.move looks at the result."""
    if kind not in MOVES: raise ValueError(f'move: no move is called {kind}. There are {", ".join(MOVES)}')
    if end - start < 2: raise ValueError('move: a move needs at least 3 frames')
    if camera.parent or camera.constraints: raise ValueError(f'move: {camera.name} hangs on a parent or a constraint, which would move it too. Use a free camera (studio.camera)')
    if any(x.animation_data and x.animation_data.drivers for x in (camera, camera.data)): raise ValueError(f'move: {camera.name} has drivers, which would pull against the keys. Remove them, or use a free camera (studio.camera)')
    if camera.data.type not in ('PERSP', 'ORTHO'): raise ValueError(f'move: {camera.name} is a {camera.data.type.lower()} camera. A move is made for a perspective or an orthographic one')
    amount = MOVES[kind] if amount is None else amount
    if margin <= 0 or (kind in ('push', 'pull', 'crane') and amount < 0): raise ValueError('move: margin is above 0, and amount of a push, pull or crane is not below 0 (pull is the other way of push)')
    sc = bpy.context.scene; bpy.context.view_layer.update(); objs = _family(_shown(subject))
    with _as_rendered(): P = surface_points(objs)
    lo = Vector([min(p[i] for p in P) for i in range(3)]); hi = Vector([max(p[i] for p in P) for i in range(3)])
    look = (lo + hi) / 2; floor = lo.z if floor is None else floor
    off = camera.matrix_world.translation - look; d0 = off.length
    if d0 < 1e-6 * max(1.0, (hi - lo).length): raise ValueError(f'move: {camera.name} stands in the middle of the subject, so there is no direction to move from. Frame it first (studio.camera)')
    data = camera.data; ortho = data.type == 'ORTHO'; s0 = data.ortho_scale if ortho else 0.0
    az0 = math.degrees(math.atan2(off.x, -off.y)); el0 = math.degrees(math.asin(max(-1, min(1, off.z / d0))))

    def pose(s):
        az, el, dist = az0, el0, d0
        if kind == 'orbit': az = az0 + amount * (s - .5)
        elif kind == 'push': dist = d0 * (1 + amount * (1 - s))
        elif kind == 'pull': dist = d0 * (1 + amount * s)
        elif kind == 'crane': el = el0 - amount * (1 - s)
        else: az, dist = az0 + amount * (s - .5), d0 * (1 + amount / 100 * (1 - s))
        return az, el, dist
    steps = [ease((f - start) / (end - start)) for f in range(start, end + 1)]
    low = math.degrees(math.asin(max(-1, min(1, (floor + .02 * (hi - lo).length - look.z) / d0))))     # the lowest the camera may look from
    if kind == 'crane' and el0 - amount < low: amount = max(0.0, el0 - low)        # a shorter rise, not a path bent where it meets the floor

    def place(s, far):
        """(eye, aim, ortho scale): an orthographic camera does not see distance, so its frame grows where another would draw back."""
        az, el, dist = pose(s); eye = look + studio.direction(az, el) * (d0 if ortho else dist * far)
        return eye, (look - eye).to_track_quat('-Z', 'Y'), s0 * (dist / d0) * far
    keep = camera.matrix_world.copy(); far = 1.0
    for _ in range(4):                                      # draw back until the subject is inside every frame
        worst = 0.0
        for s in steps:
            eye, q, scale = place(s, far); camera.matrix_world = Matrix.LocRotScale(eye, q, None)
            if ortho: data.ortho_scale = scale
            box = in_frame(camera, P)
            worst = max(worst, 2 if box is None else 2 * max(abs(v - .5) for v in box))
        if worst * margin <= 1.001: break
        far *= worst * margin
    camera.matrix_world = keep
    if ortho: data.ortho_scale = s0
    eye, q, scale = place(steps[0] if kind == 'pull' else steps[-1], far)          # where the camera was to stand
    if kind in ('push', 'pull', 'crane'):
        off_by = (eye - keep.translation).length; turn = math.degrees(q.rotation_difference(keep.to_quaternion()).angle)
        if off_by > .01 * d0 or turn > .5 or (ortho and abs(scale - s0) > .01 * s0): print(f'move: a move looks at the middle of the subject and keeps it inside the frame, so the {"start" if kind == "pull" else "end"} is not where {camera.name} stood: {off_by:.2f} off and turned {turn:.1f} degrees')
    _clip(camera, f'{camera.name} {kind}'); camera.rotation_mode = 'XYZ'; last = None; locs, rots = {}, {}
    for k, s in enumerate(steps):
        eye, q, _ = place(s, far); last = q.to_euler('XYZ', last) if last else q.to_euler('XYZ'); locs[start + k] = tuple(eye); rots[start + k] = tuple(last)
    _keys(camera, 'location', locs); _keys(camera, 'rotation_euler', rots)
    on_data = {}
    if ortho: on_data['ortho_scale'] = {start + k: place(s, far)[2] for k, s in enumerate(steps)}
    if focus and data.dof.use_dof:
        data.dof.focus_object = None; near = {}
        for k, s in enumerate(steps):
            eye, q, _ = place(s, far); axis = q @ Vector((0, 0, -1)); depth = sorted((p - eye).dot(axis) for p in P)
            near[start + k] = depth[int(len(depth) * .2)]              # the front of the subject, not its middle
        on_data['dof.focus_distance'] = near
    for path, values in on_data.items():                    # into the action the camera data has: a zoom keyed there goes on
        for f, v in values.items():
            if path == 'ortho_scale': data.ortho_scale = v
            else: data.dof.focus_distance = v
            data.keyframe_insert(path, frame=f)
        _linear(data, path)
    sc.frame_set(start)
    return camera


# ------------------------------------------------------------------ titles and sound
def title(text='', at=0, length=None, position='lower', size=None, color='#ffffff', box=None, box_opacity=.6, font=None, image=None, fade=6, safe=None):
    """One title of a film, as a plain dictionary for cut(). at and length: frames of the film, from 0; without length it stays long enough
    to read (1.5 s, or one second for every 12 characters). position: 'lower', 'centre', 'upper', or 'left', 'right' (half way down, in that half of the safe area: beside a subject in a wide picture). size: the height of the letters as a share of
    the shorter side (.075). box='#000000' puts a plate behind the words. font: a .ttf or .otf that you give; without it Blender's own.
    image: a PNG of words made elsewhere, for scripts Blender cannot set (it does not join or reorder letters). safe: (top, right, bottom,
    left) shares kept free; the default is 5 % all round, and for a tall phone picture what apps cover. Titles wrap and shrink to fit."""
    if position not in ('lower', 'centre', 'upper', 'left', 'right'): raise ValueError(f'title: position is lower, centre, upper, left or right, not {position}')
    if at < 0 or fade < 0 or (length is not None and length < 1) or (size is not None and size <= 0) or not 0 <= box_opacity <= 1: raise ValueError('title: at and fade are not below 0, length is 1 frame or more, size is above 0 and box_opacity lies in 0..1')
    if not text.strip() and not image: raise ValueError('title: no words and no picture of words')
    if not image: _refuse(text)
    if font and not os.path.isfile(font): raise ValueError(f'title: there is no font file {font}')
    return {'text': text, 'at': int(at), 'length': None if length is None else int(length), 'position': position, 'size': size, 'color': color, 'box': '#000000' if box is True else box,
            'box_opacity': box_opacity, 'font': os.path.abspath(font) if font else None, 'image': os.path.abspath(image) if image else None, 'fade': int(fade), 'safe': list(safe) if safe else None}


def _refuse(text):
    """Blender sets one letter after another from left to right. Where that gives wrong words, say so instead of drawing them."""
    for c in text:
        o = ord(c); how = unicodedata.bidirectional(c)
        if how in ('R', 'AL', 'AN'): why = 'runs from right to left'
        elif 0x0900 <= o < 0x0E00 or 0x0F00 <= o < 0x10A0 or 0x1780 <= o < 0x1800: why = 'joins and reorders its letters'
        elif unicodedata.category(c) in ('Cn', 'Co', 'Cs') or (unicodedata.category(c) == 'Cc' and c != '\n'): raise ValueError(f'title: U+{o:04X} is not a character that any font can be asked for')
        else: continue
        raise ValueError(f'title: "{c}" (U+{o:04X}) is of a script that {why}, and Blender cannot set it: the words would come out wrong. Make a PNG of them in a program that can and give title(image=...)')


def safe_margins(size, safe=None):
    """(top, right, bottom, left) in pixels of a frame (width, height)."""
    W, H = size; t, r, b, l = safe or (SOCIAL if H / W > 1.5 else (.05,) * 4)
    return t * H, r * W, b * H, l * W


def _wrap(text, wide, room):
    """(lines no wider than room, whether a word had to be broken). Broken between words; inside one only when it cannot fit. Chinese,
    Japanese and other writing without spaces breaks anywhere, which is no broken word."""
    lines, broke = [], False
    for part in text.split('\n'):
        line = ''
        for word in part.split(' '):
            trial = f'{line} {word}' if line else word
            if wide(trial) <= room: line = trial; continue
            if line: lines.append(line); line = ''
            while wide(word) > room and len(word) > 1:
                k = len(word) - 1
                while k > 1 and wide(word[:k]) > room: k -= 1
                if not any(ord(c) >= 0x2E80 for c in word): broke = True
                lines.append(word[:k]); word = word[k:]
            line = word
        lines.append(line)
    return lines, broke


def _draw_words(lines, font, px, pad):
    """The alpha of the words, (rows, columns) 0..1, each line centred, with pad pixels of room on every side."""
    blf.size(font, px); wide = [blf.dimensions(font, t)[0] for t in lines]; row = round(px * 1.3)
    w, h = int(max(wide)) + 2 * pad + 2, row * len(lines) + 2 * pad
    ib = imbuf.new((w, h))
    with blf.bind_imbuf(font, ib):
        blf.color(font, 1, 1, 1, 1)
        for i, t in enumerate(lines):
            blf.position(font, (w - wide[i]) / 2, h - pad - row * (i + 1) + round(px * .32), 0); blf.draw_buffer(font, t)
    return _roundtrip(ib)


def _roundtrip(ib):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'words.png'); imbuf.write(ib, filepath=path)
        return _load(path)[..., 3] / 255


def _rgb(color):
    h = color.lstrip('#'); h = ''.join(c * 2 for c in h) if len(h) == 3 else h
    if not re.fullmatch(r'[0-9a-fA-F]{6}', h): raise ValueError(f'"{color}" is no colour. Write "#rrggbb"')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def layout(t, size):
    """Where a title goes in a frame (width, height): (words, plate, info). words and plate are RGBA layers of the whole frame, 0..255,
    alpha 0..255; plate is None without box. info: px, lines, ink=(left, top, right, bottom) of the letters, shrunk, overflow."""
    W, H = size; top, right, bottom, left = safe_margins(size, t.get('safe'))
    full, room_h = W - left - right, H - top - bottom; short = min(W, H)
    room_w = full // 2 if t.get('position') in ('left', 'right') else full
    info = {'px': None, 'lines': [], 'shrunk': False, 'overflow': False}
    if t.get('image'):
        a = _load(t['image']); k = min(1.0, room_w / a.shape[1], room_h * .6 / a.shape[0])
        if k < 1:
            ys = (np.arange(int(a.shape[0] * k)) / k).astype(int); xs = (np.arange(int(a.shape[1] * k)) / k).astype(int); a = a[ys][:, xs]; info['shrunk'] = True
        alpha = a[..., 3] / 255; colour = a[..., :3]
    else:
        font = blf.load(t['font']) if t.get('font') else 0
        if font < 0: raise ValueError(f'title: Blender cannot read the font {t["font"]}')
        want = max(8, round(short * (t.get('size') or .075))); least = max(8, round(short * .035)); px = want
        while True:
            blf.size(font, px); lines, broke = _wrap(t['text'], lambda s: blf.dimensions(font, s)[0], room_w - px)
            fits = len(lines) <= max(3, t['text'].count('\n') + 1) and len(lines) * px * 1.3 <= room_h
            if (fits and not broke) or px <= least: break
            px = max(least, int(px * .92))
        info.update(px=px, lines=lines, shrunk=px < want, overflow=not fits)
        pad = max(2, px // 3); alpha = _draw_words(lines, font, px, pad)
        colour = np.broadcast_to(_rgb(t['color']), alpha.shape + (3,))
        if t.get('font'): blf.unload(t['font'])
    h, w = alpha.shape
    y = {'upper': top, 'lower': top + room_h - h}.get(t['position'], top + (room_h - h) / 2)
    x = left + {'left': 0, 'right': full - w}.get(t['position'], (full - w) / 2); x, y = int(round(x)), int(round(y))
    words = np.zeros((H, W, 4), np.float32)
    def put(layer, sub, x, y):
        x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + sub.shape[1]), min(H, y + sub.shape[0])
        if x1 > x0 and y1 > y0: layer[y0:y1, x0:x1] = sub[y0 - y:y1 - y, x0 - x:x1 - x]
    put(words, np.dstack([colour, alpha * 255]).astype(np.float32), x, y)
    ys, xs = np.nonzero(alpha > .5)
    info['ink'] = [x + int(xs.min()), y + int(ys.min()), x + int(xs.max()) + 1, y + int(ys.max()) + 1] if len(xs) else [x, y, x, y]
    plate = None
    if t.get('box'):
        plate = np.zeros((H, W, 4), np.float32)
        put(plate, np.broadcast_to(np.r_[_rgb(t['box']), 255 * t['box_opacity']].astype(np.float32), (h, w, 4)), x, y)
    return words, plate, info


def over(base, layer, strength=1.0):
    """layer (RGBA 0..255) on base (RGB or RGBA 0..255), on the stored numbers, as Blender's sequencer does. A transparent base stays
    transparent where the layer is."""
    a = layer[..., 3:] / 255 * strength
    if base.shape[-1] == 3: return base * (1 - a) + layer[..., :3] * a
    under = base[..., 3:] / 255 * (1 - a); total = a + under
    return np.concatenate([(layer[..., :3] * a + base[..., :3] * under) / np.maximum(total, 1e-6), total * 255], axis=-1)


def _fade(t, f):
    """How strong a title is at film frame f: 0 outside its time."""
    k = f - t['at']; n = t['length']
    if not 0 <= k < n: return 0.0
    ramp = t['fade']
    return min(1.0, (k + 1) / (ramp + 1), (n - k) / (ramp + 1)) if ramp else 1.0


def sound(path, at=0.0, sample=None, volume=1.0):
    """One sound of a film. at: seconds from the start of the film; sample= says it to the sample (48,000 a second) instead. Any file Blender
    can read. It is not cut to a frame."""
    if not os.path.isfile(path): raise ValueError(f'sound: there is no file {path}')
    if not volume >= 0: raise ValueError(f'sound: volume is 0 or more, not {volume}')
    return {'path': os.path.abspath(path), 'sample': int(round(at * RATE)) if sample is None else int(sample), 'volume': float(volume)}


def _samples(path):
    """The sound as (samples, 2) at 48,000 a second."""
    try:
        s = aud.Sound(path); rate, channels = s.specs
        if int(rate) != RATE: s = s.resample(RATE, 1)
        a = np.array(s.data(), np.float32)
    except Exception as e: raise ValueError(f'{path}: Blender cannot read it as sound ({e})') from None
    a = a.reshape(len(a), -1); n = a.shape[1]
    if n == 1: return np.repeat(a, 2, 1)
    if n == 2: return a
    left, right = a[:, 0].copy(), a[:, 1].copy()             # Blender's order: left, right, then centre, bass and the back pairs
    centre = 2 if n in (3, 6, 8) else None; backs = {4: (2, 3), 5: (3, 4), 6: (4, 5), 7: (4, 5), 8: (4, 5)}.get(n)
    if n == 5: centre = 2
    if n == 7: centre = 2
    if centre is not None: left += .707 * a[:, centre]; right += .707 * a[:, centre]
    for pair in [backs] + ([(6, 7)] if n == 8 else []):
        if pair: left += .707 * a[:, pair[0]]; right += .707 * a[:, pair[1]]
    return np.stack([left, right], axis=1)


def mix(sounds, frames, fps, path):
    """Write the sound of a film of `frames` frames: a WAV exactly as long as the picture. Returns the facts about it."""
    n = int(round(frames * RATE / fps)); track = np.zeros((n, 2), np.float32); facts = []
    for s in sounds:
        a = _samples(s['path']) * s['volume']; at = s['sample']; skip = max(0, -at); start = max(0, at); take = max(0, min(len(a) - skip, n - start))
        piece = a[skip:skip + take].copy(); ramp = min(240, take)                  # 5 ms: a sound cut at full level clicks
        if ramp and skip: piece[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)[:, None]
        if ramp and take < len(a) - skip: piece[-ramp:] *= np.linspace(1, 0, ramp, dtype=np.float32)[:, None]
        track[start:start + take] += piece
        facts.append({**s, 'samples': len(a), 'heard': take})
    peak = float(np.abs(track).max()) if n else 0.0
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((np.clip(track, -1, 1) * 32767).round().astype('<i2').tobytes())
    return {'file': path, 'rate': RATE, 'samples': n, 'peak': round(peak, 4), 'sounds': facts}


# ------------------------------------------------------------------ the edit
def _png_size(path):
    with open(path, 'rb') as f: head = f.read(26)
    if head[:8] == b'\x89PNG\r\n\x1a\n' and head[12:16] == b'IHDR': return list(struct.unpack('>II', head[16:24])), head[25] in (3, 4, 6)
    a = _load(path); return [a.shape[1], a.shape[0]], True


def cut(shots, fps=24, titles=(), sounds=()):
    """Shots in their order, as a plain list that another program could put together too. A shot is a folder of frames, or a dictionary:
        folder   of frames (turntable, or rendered 0000.png on)       name     default: the name of the folder
        first    the frame of the folder it starts with (0) length   frames of the film; default all from first
        loop     True: may be longer than the folder, which starts again (a turntable)
        cross    frames of cross-fade with the shot before (0: a cut)
    titles: from title(); sounds: from sound(). All shots must have one size."""
    if not shots: raise ValueError('cut: no shots')
    if not fps > 0: raise ValueError(f'cut: fps is above 0, not {fps}')
    out, at, size = [], 0, None
    for i, s in enumerate(shots):
        s = {'folder': s} if isinstance(s, (str, os.PathLike)) else dict(s)
        odd = set(s) - {'folder', 'name', 'first', 'length', 'loop', 'cross'}
        if odd: raise ValueError(f'cut: a shot has no {", ".join(sorted(odd))}')
        folder = os.path.abspath(s['folder']); files = frame_files(folder)
        first = int(s.get('first', 0)); loop = bool(s.get('loop')); length = int(len(files) - first if s.get('length') is None else s['length'])
        name = s.get('name') or os.path.basename(folder)
        if not 0 <= first < len(files) or length < 1: raise ValueError(f'cut: {name} has {len(files)} frames; first={first} and length={length} take none of them')
        if not loop and first + length > len(files): raise ValueError(f'cut: {name} has {len(files)} frames, not the {first + length} asked for (loop=True starts again)')
        for path in files:
            here = _png_size(path)[0]
            if size is None: size = here
            elif here != size: raise ValueError(f'cut: {os.path.basename(path)} of {name} is {here[0]} x {here[1]} and the film is {size[0]} x {size[1]}. Render every frame at one size')
        cross = int(s.get('cross', 0))
        if cross and (i == 0 or cross >= length or cross > out[-1]['length'] - out[-1]['cross']): raise ValueError(f'cut: a cross-fade of {cross} frames at {name} does not fit into the shots it joins')
        at -= cross
        out.append({'name': name, 'folder': folder, 'first': first, 'start': at, 'length': length, 'loop': loop, 'cross': cross}); at += length
    ts = []
    for t in titles:
        t = dict(t)
        if t['length'] is None: t['length'] = int(math.ceil(max(1.5, len(t['text']) / 12) * fps)) + 2 * t['fade']
        ts.append(t)
    return {'format': 'blender-art-skills/edit', 'version': 1, 'fps': fps, 'size': size, 'length': at, 'shots': out, 'titles': ts, 'sounds': [dict(s) for s in sounds]}


def _frame_of(shot, f):
    files = frame_files(shot['folder']) if 'files' not in shot else shot['files']
    return files[(shot['first'] + f - shot['start']) % len(files)]


def picture(edit, f, cache=None):
    """Film frame f without titles, (rows, columns, 3) in 0..255: one shot, or two during a cross-fade (frame k of n shows k/n of the
    second, as Blender's Cross strip does)."""
    live = [s for s in edit['shots'] if s['start'] <= f < s['start'] + s['length']]
    if not live: raise ValueError(f'frame {f} is outside the film')
    def read(s):
        p = _frame_of(s, f)
        if cache is not None and p in cache: return cache[p]
        a = _load(p)
        if (a[..., 3] >= 254.5).all(): a = a[..., :3]
        if cache is not None:
            if len(cache) > 32: cache.clear()
            cache[p] = a
        return a
    a = read(live[0])
    if len(live) == 1: return a
    b = live[-1]; w = (f - b['start']) / b['cross']; c = read(b)
    if a.shape[-1] == 3 and c.shape[-1] == 3: return a * (1 - w) + c * w
    def full(x): return x if x.shape[-1] == 4 else np.concatenate([x, np.full(x.shape[:2] + (1,), 255, np.float32)], axis=-1)
    a, c = full(a), full(c); alpha = a[..., 3:] * (1 - w) + c[..., 3:] * w
    return np.concatenate([(a[..., :3] * a[..., 3:] * (1 - w) + c[..., :3] * c[..., 3:] * w) / np.maximum(alpha, 1e-6), alpha], axis=-1)


def save_edit(edit, path, base=None):
    """The edit as a JSON file; folders and files are written relative to it where they lie beside or under it."""
    base = base or os.path.dirname(os.path.abspath(path)); os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    def rel(p): return os.path.relpath(p, base).replace(os.sep, '/') if p and os.path.splitdrive(p)[0] == os.path.splitdrive(base)[0] else p
    d = json.loads(json.dumps(edit))
    for s in d['shots']: s['folder'] = rel(s['folder'])
    for t in d['titles']: t.update(font=rel(t['font']), image=rel(t['image']))
    for s in d['sounds']: s['path'] = rel(s['path'])
    for k in ('frames', 'film'):
        if d.get(k): d[k] = rel(d[k])
    if d.get('track'): d['track']['file'] = rel(d['track']['file']); [s.update(path=rel(s['path'])) for s in d['track']['sounds']]
    with open(path, 'w', encoding='utf-8') as f: json.dump(d, f, indent=1, ensure_ascii=False)
    return path


def load_edit(path):
    """An edit file with its paths made whole again."""
    if os.path.splitext(path)[1].lower() in ('.webp', '.gif', '.mp4'):            # the film itself: its list lies beside it
        if not os.path.isfile(path + '.edit.json'): raise ValueError(f'{path} is a film and no edit list lies beside it ({os.path.basename(path)}.edit.json)')
        path = path + '.edit.json'
    try:
        with open(path, encoding='utf-8') as f: d = json.load(f)
    except (ValueError, OSError) as e: raise ValueError(f'{path} cannot be read as an edit list ({e})') from None
    if not isinstance(d, dict) or d.get('format') != 'blender-art-skills/edit': raise ValueError(f'{path} is not an edit list of show.cut')
    lacks = [k for k in ('fps', 'size', 'length', 'shots', 'titles', 'sounds') if k not in d]
    if not lacks and any(not isinstance(s, dict) or not {'folder', 'start', 'length', 'first', 'cross', 'loop', 'name'} <= set(s) for s in d['shots']): lacks = ['a folder or another part of a shot']
    if lacks: raise ValueError(f'{path}: the edit list lacks {", ".join(lacks)}')
    base = os.path.dirname(os.path.abspath(path))
    def whole(p): return os.path.normpath(os.path.join(base, p)) if p else p
    for s in d['shots']: s['folder'] = whole(s['folder'])
    for t in d['titles']: t.update(font=whole(t['font']), image=whole(t['image']))
    for s in d['sounds']: s['path'] = whole(s['path'])
    for k in ('frames', 'film'):
        if d.get(k): d[k] = whole(d[k])
    if d.get('track'): d['track']['file'] = whole(d['track']['file'])
    return d


def _real(path): return os.path.normcase(os.path.realpath(path))


def _guard(edit, dst):
    """Refuses, before anything is written, to write over an input of the film or over a file that is not, byte for byte, the one an earlier
    write() of this film left. Returns the earlier record with only names of our own kind, or {}."""
    meta, wav, folder = dst + '.edit.json', dst + '.wav', dst + '.frames'
    old = {}
    if os.path.lexists(meta):
        try:
            with open(meta, encoding='utf-8') as f: old = json.load(f)
        except (ValueError, OSError): old = None
        if not isinstance(old, dict) or old.get('format') != 'blender-art-skills/edit': raise ValueError(f'write: {meta} is there and is not an edit list of this film. Give another name')
        if not isinstance(old.get('wrote'), list) or not isinstance(old.get('marks'), dict): raise ValueError(f'write: {meta} is a list that no write() left, so nothing beside it is replaced. Give another name, or move it away')
        if not os.stat(meta).st_mode & 0o222: raise ValueError(f'write: {meta} is write-protected. Give another name, or lift the protection')
    if os.path.lexists(folder) and not os.path.isdir(folder): raise ValueError(f'write: {folder} is a file, and the frames of the film go into a folder of that name. Move it away')
    outputs = [dst, meta] + ([wav] if edit['sounds'] else [])
    inputs = [s['path'] for s in edit['sounds']] + [t[k] for t in edit['titles'] for k in ('font', 'image') if t.get(k)]
    for path in inputs + [s['folder'] for s in edit['shots']]:
        if _real(path) in {_real(p) for p in outputs} or (_real(path) + os.sep).startswith(_real(folder) + os.sep): raise ValueError(f'write: {path} is an input of the film and would be written over. Give the film another name')
    marks = old.get('marks', {})
    for kind, names in (('frames', old.get('wrote', [])), ('strips', old.get('strips', []))):
        for f in names:
            if re.fullmatch(r'f\d{5}\.png|(plate|title|ground)\d+\.png', str(f)): _replaceable('write', os.path.join(folder, f), (marks.get(kind) or {}).get(f))
    _replaceable('write', dst, marks.get('film'))
    if edit['sounds'] or marks.get('wav'): _replaceable('write', wav, marks.get('wav'))
    old['wrote'] = [f for f in old.get('wrote', []) if re.fullmatch(r'f\d{5}\.png', str(f))]
    old['strips'] = [f for f in old.get('strips', []) if re.fullmatch(r'(plate|title)\d+\.png|ground\d+\.png', str(f))]
    strange = sorted(f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if re.fullmatch(r'f\d{5}\.png', f) and f not in old['wrote'])
    if strange: raise ValueError(f'write: {folder} holds {len(strange)} frames that no earlier write() of this film left ({strange[0]}). Give the film another name')
    return old


def write(edit, dst, background=None):
    """Put the film together and write it: dst ending .webp, .gif (Pillow) or .mp4 (joining.py: ffmpeg, or Blender's own). Beside it:
    <dst>.edit.json (show_check.film reads it), the folder <dst>.frames and, with sounds, <dst>.wav, as long as the picture to the sample.
    WebP and GIF carry no sound; an MP4 gets it. Transparent frames stay transparent in a WebP; for a GIF or an MP4 say
    background='#rrggbb'. Returns the path of the edit file."""
    dst = os.path.abspath(dst); ext = os.path.splitext(dst)[1].lower()
    if ext not in ('.webp', '.gif', '.mp4'): raise ValueError(f'write: a film is .webp, .gif or .mp4, not {ext or "a file without an ending"}')
    edit = json.loads(json.dumps(edit)); W, H = edit['size']; edit.pop('track', None); edit.pop('strips', None)
    placed = [(t, *layout(t, (W, H))) for t in edit['titles']]
    for t, _, _, info in placed:
        if info['overflow']: raise ValueError(f'write: the title "{t["text"][:40]}" does not fit the picture even at its smallest size: say less, or make two titles')
    run = {**edit, 'shots': [{**s, 'files': frame_files(s['folder'])} for s in edit['shots']]}
    under = None if background is None else _rgb(background)
    if under is None and ext != '.webp':
        for path in sorted({p for s in run['shots'] for p in s['files']}):
            if _png_size(path)[1] and (_load(path)[..., 3] < 254.5).any(): raise ValueError(f'write: {path} is transparent, which a {ext[1:]} film does not keep. Say background="#rrggbb", or write .webp')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with _claimed('write', dst + '.lock'): return _write(edit, run, placed, dst, ext, under, background)


def _write(edit, run, placed, dst, ext, under, background):
    old = _guard(edit, dst)
    meta, wav, folder = dst + '.edit.json', dst + '.wav', dst + '.frames'
    cache = {}; names = []
    temp = tempfile.mkdtemp(prefix='.writing-', dir=os.path.dirname(dst))          # everything is made here first: a run that stops leaves the earlier film whole
    try:
        for f in range(edit['length']):
            a = picture(run, f, cache)
            if under is not None and a.shape[-1] == 4: a = over(np.broadcast_to(under, a.shape[:2] + (3,)), a)
            for t, words, plate, _ in placed:
                k = _fade(t, f)
                if k:
                    if plate is not None: a = over(a, plate, k)
                    a = over(a, words, k)
            names.append(f'f{f:05d}.png'); _save(a, os.path.join(temp, names[-1]))
        edit['frames'] = folder; edit['wrote'] = names; edit['background'] = background
        edit['titles'] = [{**t, 'layout': info} for t, _, _, info in placed]
        if edit['sounds']: edit['track'] = mix(edit['sounds'], edit['length'], edit['fps'], os.path.join(temp, 'track.wav'))
        made = os.path.join(temp, 'film' + ext)
        joining.join([os.path.join(temp, n) for n in names], made, edit['fps'], sound=os.path.join(temp, 'track.wav') if ext == '.mp4' and edit['sounds'] else None)
        if not os.path.isfile(made): raise ValueError(f'write: no film was made at {dst}')
        os.makedirs(folder, exist_ok=True)
        edit['film'] = dst; edit['marks'] = {'film': _mark(made), 'frames': {n: _mark(os.path.join(temp, n)) for n in names}}
        pairs = [(os.path.join(temp, n), os.path.join(folder, n)) for n in names] + [(made, dst)]
        gone = [os.path.join(folder, f) for f in old.get('wrote', []) + old.get('strips', []) if f not in names]
        if edit['sounds']: edit['marks']['wav'] = _mark(os.path.join(temp, 'track.wav')); edit['track']['file'] = wav; pairs.append((os.path.join(temp, 'track.wav'), wav))
        elif old.get('marks', {}).get('wav'): gone.append(wav)
        listed = os.path.join(temp, 'edit.json'); save_edit(edit, listed, base=os.path.dirname(meta)); pairs.append((listed, meta))
        if _guard(edit, dst) != old: raise ValueError(f'write: what is at {dst} or beside it changed while the film was made. Nothing there was touched; give another name')
        _swap(pairs, [p for p in gone if os.path.isfile(p)], temp)
        return meta
    finally: _clear(temp)


# ------------------------------------------------------------------ Blender's sequencer
def to_sequencer(edit_path, name='film'):
    """The film as strips in a new scene, to go on with in Blender: the shots with their cross-fades, each title as a picture over them,
    and the mixed sound as one strip at the first frame. The view transform is Standard, or every colour would be changed once more.
    edit_path: the .edit.json that write() returned. Returns the scene. To render it, make it the window's scene first
    (bpy.context.window.scene = it): rendered by name from another scene it was seen to come out black."""
    import tempfile
    edit = load_edit(edit_path); W, H = edit['size']; folder = edit.get('frames')
    if not folder: raise ValueError(f'to_sequencer: {edit_path} is a list that write() did not write. Give the .edit.json that write() returned')
    if os.path.splitext(edit_path)[1].lower() != '.json': edit_path += '.edit.json'
    os.makedirs(folder, exist_ok=True); grounds = {}; under = _rgb(edit['background']) if edit.get('background') else None
    if under is not None:                                   # transparent frames: copies on the background, as write() laid them
        with open(edit_path, encoding='utf-8') as f: record = json.load(f)
        listed = set(record.get('strips', [])); theirs = (record.get('marks') or {}).get('strips') or {}
        for path in (p for s in edit['shots'] for p in frame_files(s['folder'])):
            if path in grounds or not _png_size(path)[1]: continue
            a = _load(path)
            if (a[..., 3] >= 254.5).all(): continue
            made = os.path.join(folder, f'ground{len(grounds)}.png')
            name_ = os.path.basename(made); _replaceable('to_sequencer', made, theirs.get(name_) if name_ in listed else None)
            grounds[path] = _save(over(np.broadcast_to(under, a.shape[:2] + (3,)), a), made)
    sc = bpy.data.scenes.new(name)
    sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = 100
    sc.render.fps = max(1, round(edit['fps'])); sc.render.fps_base = sc.render.fps / edit['fps']
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.frame_start, sc.frame_end = 1, edit['length']
    ed = sc.sequence_editor_create(); strips = []
    def pictures(label, files, channel, start):
        s = ed.strips.new_image(label, files[0], channel, start)
        for p in files[1:]: s.elements.append(os.path.basename(p))
        return s
    for i, shot in enumerate(edit['shots']):
        files = [grounds.get(p, p) for p in frame_files(shot['folder'])]; run = [files[(shot['first'] + k) % len(files)] for k in range(shot['length'])]
        strips.append(pictures(shot['name'], run, 1 + i % 2, 1 + shot['start']))
        if shot['cross']: ed.strips.new_effect(f'cross {shot["name"]}', 'CROSS', 3, 1 + shot['start'], length=shot['cross'], input1=strips[-2], input2=strips[-1])
    channel = 4
    with open(edit_path, encoding='utf-8') as f: record = json.load(f)
    ours = set(record.get('strips', [])); names = [f'{label}{i}.png' for i in range(len(edit['titles'])) for label in ('plate', 'title')]
    theirs = (record.get('marks') or {}).get('strips') or {}
    for n in names:                                         # asked before the first is written
        if n.startswith('title') or edit['titles'][int(n[5:-4])].get('box'): _replaceable('to_sequencer', os.path.join(folder, n), theirs.get(n) if n in ours else None)
    for i, t in enumerate(edit['titles']):
        words, plate, _ = layout(t, (W, H)); n = max(1, min(t['length'], edit['length'] - t['at']))
        for label, layer in (('plate', plate), ('title', words)):        # two strips, faded one after the other, as write() does
            if layer is None: continue
            png = _save(layer, os.path.join(folder, f'{label}{i}.png'))
            s = pictures(f'{label} {i}', [png] * n, channel, 1 + t['at']); s.blend_type = 'ALPHA_OVER'; channel += 1
            for f in range(t['at'], t['at'] + n):
                s.blend_alpha = _fade(t, f); s.keyframe_insert('blend_alpha', frame=1 + f)
    record['strips'] = sorted(ours | {n for n in names if os.path.isfile(os.path.join(folder, n))} | {os.path.basename(p) for p in grounds.values()})
    record.setdefault('marks', {})['strips'] = {n: _mark(os.path.join(folder, n)) for n in record['strips'] if os.path.isfile(os.path.join(folder, n))}
    with open(edit_path, 'w', encoding='utf-8') as f: json.dump(record, f, indent=1)
    if edit.get('track'): ed.strips.new_sound('sound', edit['track']['file'], channel, 1)
    return sc
