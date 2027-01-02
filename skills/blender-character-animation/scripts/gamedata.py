"""What a game needs beside the mesh and the clips: sockets, clip events and facts about an object.

    import motion as m
    m.socket(rig, 'hand.R', 'socket_hand.R', at=(x, y, z), turn=(0, 0, 0))    # an empty on a bone: a node under that joint in the file
    m.event(clip, 'step', 7)                                                   # a pose marker; in fox.events.json as seconds from the clip's start
    m.export_gltf('fox.glb', rig, props=('material_kind',))                    # sockets and events go by themselves, properties by name

motion.export_gltf, motion.export_fbx and blender-export write them, and rig_check.gltf_report and fbx_report list what they find in a file."""
import contextlib, json, math, os, re, struct
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'gamedata.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Euler, Matrix, Quaternion, Vector
from finding import about, must, note, should

FORMAT = 'blender-art-skills events'
# what the kit writes on objects for its own use: nobody needs to hear that these stay behind
KIT = {'socket', 'clip', 'order', 'joints', 'kit figure', 'hand poses', 'ink', 'ink_mesh', 'ink_mesh_scale', 'ink_mesh_taper', 'outline', 'intake_saved_by', 'nature', 'made_as', 'shade',
       'lowpoly', 'hero', 'hero asset', 'hero files', 'hero target', 'parts', 'wrapper', 'studio', 'cycles', 'fourlegs'}
# of those, the names nobody types by chance: a clean figure of the kit carries them, and an export of one has nothing to say about them
MARKS = {'socket', 'clip', 'order', 'joints', 'kit figure', 'hand poses', 'ink', 'ink_mesh', 'ink_mesh_scale', 'ink_mesh_taper', 'cycles', 'fourlegs', 'intake_saved_by', 'made_as', 'hero asset', 'hero files', 'hero target'}
TURN = Matrix.Rotation(math.pi / 2, 4, 'X')          # a node under a bone keeps Blender's axes in an FBX (Z up): turned so that it has the file's


def beside(path):
    """The name of the events file that belongs to an exported file: fox.glb -> fox.events.json, fox.fbx -> fox.fbx.events.json and fox.gltf ->
    fox.gltf.events.json, because these are often written side by side and do not hold the same."""
    stem, ending = os.path.splitext(path)
    return stem + (ending.lower() if ending.lower() in ('.fbx', '.gltf') else '') + '.events.json'


# ------------------------------------------------------------------ in Blender
def wanted(o):
    """The name a socket was asked to have: Blender numbers the second socket_hand of a scene, the file of each character does not."""
    asked = o.get('socket')
    return asked if isinstance(asked, str) and re.fullmatch(re.escape(asked) + r'(\.\d{3})?', o.name) else o.name


def sockets(rig, scene=None):
    """The empties that sit on a bone of the rig: made by socket(), or parented to a bone by hand."""
    return [o for o in (scene or bpy.context.scene).objects if o.type == 'EMPTY' and o.parent == rig and o.parent_type == 'BONE' and o.instance_type == 'NONE']


def _numbers(v):
    """Is it a row of finite numbers?"""
    try: return all(math.isfinite(x) for x in v)
    except TypeError: return False


def socket(rig, bone, name, at=None, turn=(0, 0, 0), like=None):
    """An attachment point: an empty on a bone, exported as a node under that joint, where an engine hangs a sword or starts an effect.
    at: a point in the rig's own space with the skeleton at rest, the space the bones were drawn in (m.rig);
    left out, the head of the bone. turn: degrees about the rig's x, y, z, or a Quaternion or 3x3 Matrix; at (0, 0, 0) the socket's axes are the
    rig's, so a thing modelled upright at the origin sits upright in it (.glb and .fbx). On an evenly scaled rig the socket has no scale of
    its own; with an uneven scale it takes some of it, so apply that first.
    like: an object that sits in the hand (or wherever) as it should in the game: the socket goes where it is, turned as it is, in the pose the
    rig is in. Instead of at= and turn=.
    Calling it again with the same name moves the socket."""
    if rig.type != 'ARMATURE': raise ValueError(f'socket: {rig.name} is not a rig')
    b = rig.data.bones.get(bone)
    if b is None: raise ValueError(f'socket: {rig.name} has no bone {bone!r} (it has {", ".join(x.name for x in rig.data.bones[:8])}{" ..." if len(rig.data.bones) > 8 else ""})')
    if not name or name in rig.data.bones or name == rig.name: raise ValueError(f'socket: {name!r} is empty or already the name of the rig or of a bone, and the file would hold two nodes of that name')
    scene = bpy.context.scene
    # worked out before anything is made, so that a wrong at= or turn= leaves no half-made socket behind
    bpy.context.view_layer.update()
    if like is not None:                                    # where the thing is against its bone now, carried back to the rest pose
        if at is not None or tuple(turn) != (0, 0, 0): raise ValueError('socket: give like= or at= and turn=, not both')
        M = b.matrix_local @ rig.pose.bones[bone].matrix.inverted() @ rig.matrix_world.inverted() @ like.matrix_world
        at, turn = M.translation, M.to_quaternion()
    point = Vector(b.head_local if at is None else at) if at is None or _numbers(at) else None
    if point is None or len(point) != 3: raise ValueError(f'socket: at= is a point (x, y, z), not {at!r}')
    if isinstance(turn, (Matrix, Euler)): turned = turn.to_quaternion()
    elif isinstance(turn, Quaternion): turned = turn
    elif _numbers(turn) and len(turn) == 3: turned = Euler([math.radians(a) for a in turn]).to_quaternion()
    else: raise ValueError(f'socket: turn= is degrees about x, y and z, a Quaternion, an Euler or a 3x3 Matrix, not {turn!r}')
    world = rig.matrix_world; want = Matrix.LocRotScale(world @ point, world.to_quaternion() @ turned, (1, 1, 1))
    o = next((x for x in sockets(rig) if wanted(x) == name), None)
    if o is None:
        there = bpy.data.objects.get(name)
        if there is not None and 'socket' not in there: raise ValueError(f'socket: something else is already called {name!r} (a {there.type.lower()}). Give the socket another name, or rename that')
        o = there if there is not None and there.parent is None else bpy.data.objects.new(name, None)
        if not o.users_collection: (rig.users_collection[0] if rig.users_collection else scene.collection).objects.link(o)
        o.empty_display_type, o.empty_display_size = 'ARROWS', .1
    o['socket'] = name; o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone
    # from the rest pose, whatever pose the rig is in now: a bone's child hangs at the bone's tail
    o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = (world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ want
    bpy.context.view_layer.update()
    return o


def event(clip, name, frame):
    """Say that something happens on a frame of a clip: a foot lands, a blade is drawn. clip: the action (what motion.clip returns) or its name.
    Kept as a pose marker, so it is seen in the Action Editor and moves with the clip; the export writes it in seconds from the clip's start."""
    act = bpy.data.actions.get(clip) if isinstance(clip, str) else clip
    if act is None: raise ValueError(f'event: there is no clip {clip!r}. There are: {", ".join(a.name for a in bpy.data.actions) or "none"}')
    if not name: raise ValueError('event: it needs a name, which is what the engine is told')
    if frame != int(frame): raise ValueError(f'event: a marker sits on a whole frame, not on {frame}')
    mark = next((k for k in act.pose_markers if k.name == name and k.frame == int(frame)), None) or act.pose_markers.new(name)
    mark.frame = int(frame)
    return mark


def fps(scene=None):
    r = (scene or bpy.context.scene).render
    return r.fps / r.fps_base


def timed(found, length):
    """(the events of one clip that are inside it, sorted, and those that are not). found: [(name, seconds, frame)]."""
    inside = sorted({(n, round(max(t, 0), 6)) for n, t, _ in found if -1e-6 <= t <= length + 1e-6}, key=lambda e: (e[1], e[0]))
    return inside, [(n, f) for n, t, f in found if not -1e-6 <= t <= length + 1e-6]


def of_clip(act, zero, rate):
    """[(name, seconds after frame zero, frame)] of a clip's pose markers."""
    return [(k.name, (k.frame - zero) / rate, k.frame) for k in act.pose_markers]


def write_events(path, clips, spans=None, base=1.0):
    """Write the events file beside an exported file. clips: {name of the clip in the file: (length in seconds, [(name, seconds, frame)])},
    the seconds counted from the clip's first frame. spans: {name: (first, last second)} as spans_gltf reads them from the written file: the
    times are put on the file's own clock, which starts where the file starts the clip and runs as fast (Blender writes 29.97 a second 0.2 %
    short). Returns (the file written or None, notes). A file of that name that is not an events file is left alone; one that an earlier
    export of this model wrote is written again with no clips when there is nothing to write now."""
    to = beside(path); notes, table = [], {}
    for clip, (length, found) in clips.items():
        inside, outside = timed(found, length)
        if outside: notes.append(must(f'an event lies outside its clip and is not written: {", ".join(f"{n} on frame {f}" for n, f in outside[:4])} in {clip}, which is {length:.3g} s long',
                                      'Move the marker into the frames of the clip, or make the clip longer'))
        if spans and clip in spans and (spans[clip][1] > spans[clip][0] or not length):
            first, last = spans[clip]; pace = (last - first) / length if length else 1.0
            if inside and not alike(last - first, length): notes.append(should(f'the clip {clip} is {last - first:.4g} s long in the file and {length:.4g} s in Blender: its events are put on the file\'s time, as its keys are',
                                      f'Set a frame rate with a base of 1 or 1.001: Blender\'s glTF writer gets the length wrong with the base {base:.4g}' if abs(base - 1) > .002 else 'Check the frame range of the clip'))
            inside, length = [(n, round(first + t * pace, 6)) for n, t in inside], last
        if inside: table[clip] = {'length': round(length, 6), 'events': [{'name': n, 'time': t} for n, t in inside]}
    there = _load(to); ours = there is not None and there.get('file') == os.path.basename(path)
    if os.path.exists(to) and there is None:
        if table: notes.append(must(f'the events are not written: {os.path.basename(to)} is there and is not an events file', 'Move that file away, or export under another name'))
        return None, about(notes, os.path.basename(path), 'gamedata.write_events')
    if not table and not ours:
        if there is not None: notes.append(should(f'{os.path.basename(to)} lies beside the file, belongs to {there.get("file")} and was left alone', 'Delete it if an engine would apply it to this model'))
        return None, about(notes, os.path.basename(path), 'gamedata.write_events')
    with open(to, 'w', encoding='utf-8') as f: json.dump({'format': FORMAT, 'version': 1, 'file': os.path.basename(path), 'clips': table}, f, indent=1)
    if not table and there['clips']: notes.append(note(f'{os.path.basename(to)} held the events of an earlier export and no clip has one now: it is written again with none'))
    return to if table else None, about(notes, os.path.basename(path), 'gamedata.write_events')


def alike(in_file, in_blender):
    """Is a clip's length in the file the one it has in Blender, but for rounding?"""
    return abs(in_file - in_blender) <= max(.005 * in_blender, 2e-3)


def _gltf_doc(path):
    """(the JSON of a .glb or .gltf, its bytes, the length of the JSON chunk of a .glb or 0)."""
    with open(path, 'rb') as f: data = f.read()
    n = struct.unpack('<I', data[12:16])[0] if data[:4] == b'glTF' else 0
    return json.loads(data[20:20 + n]) if n else json.loads(data), data, n


def spans_gltf(path):
    """{clip: (its first, its last second)} as a written .glb or .gltf has them."""
    doc = _gltf_doc(path)[0]; out = {}
    for a in doc.get('animations', []):
        times = [doc['accessors'][s['input']] for s in a.get('samplers', [])]
        if times: out[a.get('name', '')] = (min(t['min'][0] for t in times), max(t['max'][0] for t in times))
    return out


def _load(path):
    try:
        with open(path, encoding='utf-8') as f: d = json.load(f)
    except (OSError, ValueError): return None
    return d if isinstance(d, dict) and d.get('format') == FORMAT and isinstance(d.get('clips'), dict) else None


# ------------------------------------------------------------------ properties
def plain(v):
    """A custom property as JSON can hold it; None when it cannot."""
    if hasattr(v, 'to_dict'): v = v.to_dict()
    elif hasattr(v, 'to_list'): v = v.to_list()
    if isinstance(v, (bool, int, str)): return v
    if isinstance(v, float): return v if math.isfinite(v) else None
    if isinstance(v, (list, tuple)):
        out = [plain(x) for x in v]
        return None if any(x is None for x in out) else out
    if isinstance(v, dict):
        out = {k: plain(x) for k, x in v.items()}
        return None if any(x is None for x in out.values()) else out
    return None


def own(o):
    """The custom properties of a thing that a person or a script of theirs put there."""
    return [k for k in o.keys() if k not in KIT and not k.startswith('_')]


class _Vector:
    """Three numbers as the FBX exporter takes them for a vector."""
    def __init__(self, numbers): self.numbers = [float(x) for x in numbers]
    def to_list(self): return self.numbers


def _for_fbx(v):
    """A plain value as Blender's FBX exporter can write it. Left to itself it stops at three whole numbers and writes a dict as its address."""
    if isinstance(v, (bool, int, float, str)): return v
    if isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v): return _Vector(v)
    return json.dumps(v, ensure_ascii=False)


class _Only:
    """A thing as the FBX exporter sees it: the asked custom properties (names None: all of them), each as a plain value where it has one."""
    def __init__(self, thing, names): self.thing, self.names, self.bl_rna = thing, names, thing.bl_rna
    def items(self):
        if self.names is None: return [(k, v if (p := plain(v)) is None else _for_fbx(p)) for k, v in self.thing.items()]
        return [(k, _for_fbx(p)) for k, v in self.thing.items() if k in self.names and (p := plain(v)) is not None]


@contextlib.contextmanager
def only_properties(names):
    """For as long as it runs, Blender's FBX exporter writes the named custom properties and no others (None: every one), each in a form it
    can write. The scene is not touched."""
    from io_scene_fbx import export_fbx_bin as exporter
    real = getattr(exporter, 'fbx_data_element_custom_properties', None)
    if not callable(real): raise RuntimeError(f'the FBX add-on of Blender {bpy.app.version_string} has changed, and the chosen properties cannot be written: export without props=')
    exporter.fbx_data_element_custom_properties = lambda props, thing: real(props, _Only(thing, names))
    try: yield
    finally: exporter.fbx_data_element_custom_properties = real


def _same(found, sent):
    """Is what the file holds the value that was to be written?"""
    if isinstance(sent, _Vector): sent = sent.numbers
    if isinstance(sent, float) or isinstance(found, float): return isinstance(found, (int, float)) and isinstance(sent, (int, float)) and abs(found - sent) <= 1e-6 * max(1.0, abs(sent))
    if isinstance(sent, list): return isinstance(found, list) and len(found) == len(sent) and all(map(_same, found, sent))
    if isinstance(sent, dict): return isinstance(found, dict) and found.keys() == sent.keys() and all(_same(found[k], x) for k, x in sent.items())
    return found == sent


# ------------------------------------------------------------------ an empty in an FBX
def driven(o):
    """Is it moved by a driver or a constraint of its own?"""
    return any(c.enabled for c in o.constraints) or bool(o.animation_data and o.animation_data.drivers)


@contextlib.contextmanager
def turned(empties):
    """For as long as it runs, each empty is a quarter turn further about its own X, which gives it the axes of an FBX file (Y up) when its
    parent keeps Blender's; what hangs on it stays where it is. Put back afterwards. The turn is made in the empty's parent inverse, so it holds
    for as long as the empty itself does not turn. Give it only empties with a parent: Blender reads no parent inverse on one without,
    so only what hangs on it would move."""
    done = []
    try:
        bpy.context.view_layer.update()
        for o in empties:
            for x in (o, *o.children): done.append((x, x.matrix_parent_inverse.copy()))
            basis = o.matrix_basis.copy()
            o.matrix_parent_inverse = o.matrix_parent_inverse @ basis @ TURN @ basis.inverted()
            for c in o.children: c.matrix_parent_inverse = TURN.inverted() @ c.matrix_parent_inverse
        yield
    finally:
        for o, was in reversed(done): o.matrix_parent_inverse = was


# ------------------------------------------------------------------ what a character export takes along
class Carried:
    """The sockets, events and chosen properties of one character, and what of the scene stays behind. Used by motion's two exports."""
    def __init__(self, rig, meshes, props=(), fbx=False):
        self.rig, self.meshes, self.props, self.fbx = rig, list(meshes), (props,) if isinstance(props, str) else tuple(props), fbx
        self.notes, self.sockets, self.names, self.hidden, vl = [], [], {}, set(), bpy.context.view_layer
        vl.update()                                         # an object that a script linked a moment ago is not in the view layer's list before this
        bones = rig.data.bones if rig else ()
        helpers = any(not b.use_deform for b in bones)                      # then only deform bones are written; an FBX also keeps the bones they hang from
        written = {b.name for b in bones if not helpers or b.use_deform or fbx and any(c.use_deform for c in b.children_recursive)}
        every = sockets(rig) if rig else []
        for asked in dict.fromkeys(wanted(o) for o in every):               # a copy of a socket carries its name along: only one can have it
            rivals = sorted((o for o in every if wanted(o) == asked), key=lambda o: (o.name != asked, o.name))
            self.names[rivals[0]] = asked
            for o in rivals[1:]:
                self.names[o] = o.name
                self.notes.append(should(f'{o.name} is a second socket {asked} of {rig.name} (a copy keeps the name) and goes out as {o.name}', 'Call motion.socket with a name of its own for it'))
        for o in every:
            name = self.names[o]
            if o.parent_bone not in written:
                self.notes.append(must(f'the socket {name} is on {o.parent_bone or "no bone"}, a helper bone that is not exported, so the socket is not written', 'Put it on a deform bone (motion.socket)'))
            elif o.name not in vl.objects:
                self.notes.append(must(f'the socket {name} is not in the file: it is in no collection of the view layer', 'Include its collection and export again'))
            else:
                self.sockets.append(o)
                ad = o.animation_data
                if driven(o): self.notes.append(should(f'the socket {name} is moved by a driver or a constraint, which no file holds: a .glb has it where it stands now, and an .fbx may also have it turned', 'Animate the bone it sits on, and take the driver or constraint off the socket'))
                if ad and (ad.action or ad.nla_tracks): self.notes.append(should(f'the keys of the empty {name} are not written, nor their markers: a socket goes out where it stands now', 'Animate the bone it sits on, or hang a bone of its own under it'))
        kept = set(self.meshes) | set(every)
        for o in sorted({c for top in [*([rig] if rig else []), *self.meshes] for c in top.children_recursive}, key=lambda o: o.name):
            if o in kept or o.name not in bpy.context.scene.objects: continue
            if o.type == 'EMPTY' and o.name.split('.')[0] == 'grip' and o.parent != rig: self.notes.append(note(f'the empty {o.name} marks where a hand holds {o.parent.name if o.parent else "a thing"} and is not in the file'))
            elif o.type in ('LIGHT', 'CAMERA') and rig: self.notes.append(note(f'the {o.type.lower()} {o.name} hangs on {rig.name} and is not in the file: an export of a character writes neither', 'Put it on a socket in the engine, or write the scene (export.scene)'))
            elif o.type == 'EMPTY': self.notes.append(should(f'the empty {o.name} is not in the file: it is not on a bone of a rig', 'If it is an attachment point, make it one with motion.socket' if rig else 'export.prop of blender-export takes empties along'))
            elif o.type == 'MESH' and rig: self.notes.append(note(f'the mesh {o.name} hangs on {rig.name} and is not in the file: it has no Armature modifier and was not named in meshes=', 'Bind it (motion.bind), or export it by itself to hang on a socket'))
        for o in bpy.context.scene.objects if rig else ():
            if o.type == 'EMPTY' and o not in kept and o.parent != rig and any(getattr(c, 'target', None) == rig and getattr(c, 'subtarget', '') for c in o.constraints):
                self.notes.append(should(f'the empty {o.name} follows a bone by a constraint and is not in the file', 'Make it a socket (motion.socket)'))
        alike_names = {}                                    # Godot writes a dot as _, and Windows and Unreal do not count capitals
        for name in [*(self.names[o] for o in self.sockets), *(b.name for b in bones), *(o.name for o in self.meshes)]:
            alike_names.setdefault(name.replace('.', '_').lower(), set()).add(name)
        clash = [sorted(v) for v in alike_names.values() if len(v) > 1 and any(self.names[o] in v for o in self.sockets)]
        if clash: self.notes.append(should(f'names that an engine can take for one ({"; ".join(" and ".join(c) for c in clash[:3])}): Godot writes a dot as _', 'Give the socket a name of its own'))

    def name(self, o):
        name = self.names.get(o) or wanted(o)
        return f'{o.name}_L_{o.library.name}' if self.fbx and o.library else name          # what Blender's FBX exporter calls a linked object

    @property
    def things(self): return ([self.rig] if self.rig else []) + self.meshes + self.sockets

    def unchosen(self):
        own_names = set()
        for o in self.things:
            left = [k for k in own(o) if k not in self.props]
            own_names.update(k for k in o.keys() if k in KIT - MARKS and k not in self.props)
            if left: self.notes.append(note(f'the custom propert{"y" if len(left) == 1 else "ies"} {", ".join(left[:5])}{f" and {len(left) - 5} more" if len(left) > 5 else ""} of {self.name(o)} {"is" if len(left) == 1 else "are"} not in the file', 'Name what the game needs in props='))
        if own_names: self.notes.append(note(f'also not in the file, under names the kit uses for itself: {", ".join(sorted(own_names))}', 'If one is yours, name it in props='))
        for k in self.props:
            holders = [o for o in self.things if k in o.keys()]
            if not holders: self.notes.append(must(f'the property {k!r} was asked for, and neither the rig, a mesh nor a socket has it', 'Check the spelling, and that it is on the object, not on its mesh data'))
            for o in holders:
                if plain(o[k]) is None: self.notes.append(must(f'the property {k} of {self.name(o)} is not a number, a text or a list of them, so it is not in the file', 'Give it a plain value'))

    @contextlib.contextmanager
    def ready(self):
        """For the time of an export: every socket can be selected, carries the name that was asked for and stands still; for an FBX it is also
        turned a quarter about its X, so that in the file its axes are the file's. Everything is put back."""
        shown, renamed, still = [], [], []
        try:
            for o in self.sockets:
                shown.append((o, o.hide_get(), o.hide_viewport, o.hide_select)); o.hide_select = False; o.hide_viewport = False; o.hide_set(False)
                ad = o.animation_data
                if ad:
                    still.append((ad, ad.action, ad.action_slot if ad.action else None, [(t, t.mute) for t in ad.nla_tracks]))
                    ad.action = None
                    for t in ad.nla_tracks: t.mute = True
            bpy.context.view_layer.update()
            self.hidden = {o for o in self.sockets if not o.visible_get()}          # still unseen: its collection is hidden
            for o in self.sockets:
                name = self.name(o)
                if o.name == name or o.library: continue          # a linked object cannot be renamed
                other = bpy.data.objects.get(name)
                if other: renamed.append((other, other.name)); other.name = f'{name} (kept aside)'
                renamed.append((o, o.name)); o.name = name
            with turned(self.sockets if self.fbx else ()):
                yield
        finally:
            for o, name in reversed(renamed): o.name = name
            for ad, action, slot, tracks in still:
                ad.action = action
                if slot: ad.action_slot = slot
                for t, mute in tracks: t.mute = mute
            for o, eye, viewport, select in shown: o.hide_set(eye); o.hide_viewport = viewport; o.hide_select = select

    def values(self):
        """{name of the object in the file: {property: value}} for what was chosen."""
        out = {}
        for o in self.things:
            held = {k: v for k in self.props if k in o.keys() and (v := plain(o[k])) is not None}
            if held: out[self.name(o)] = held
        return out

    def check(self, r, clips, gltf=True, closed=None):
        """What was to be in the file and is not: the findings, from the report of the file. clips: {name in the file: (length, events)}. closed:
        {name: does it end on its first pose}, for a format whose report does not say."""
        out = []
        for o in self.sockets:
            name = self.name(o)
            if name not in r['sockets']:
                out.append(must(f'the socket {name} is in the scene and not in the file' + (': it is in a hidden collection' if o in self.hidden else ''), 'Show the collection and export again' if o in self.hidden else 'Look for something else of that name, and export again'))
            elif r['sockets'].get(name, o.parent_bone) != o.parent_bone: out.append(must(f'the socket {name} sits on {o.parent_bone} in Blender and under {r["sockets"][name] or "nothing"} in the file', 'Export again with the bone visible and deforming'))
        for name, held in self.values().items():
            for k, v in held.items():
                found = r['properties'].get(name, {})
                if k not in found: out.append(must(f'the property {k} of {name} is in the scene and not in the file', 'Give the object a name that nothing else has, and export again'))
                elif not _same(found[k], v if gltf else _for_fbx(v)): out.append(must(f'the property {k} of {name} is {found[k]!r:.60} in the file and {v!r:.60} in Blender', 'Give it a simpler value'))
        for clip, (length, found) in clips.items():
            if not found: continue
            seconds = r['animations'].get(clip) if gltf else r['lengths'].get(clip) if clip in r['animations'] else None
            if seconds is None: out.append(must(f'the clip {clip} has events and is not in the file', 'Export the clip, or take its markers away'))
            elif not gltf and not alike(seconds, length): out.append(should(f'the clip {clip} is {seconds:.4g} s long in the file and {length:.4g} s in Blender: its events may be at the wrong times', 'Check the frame range of the clip'))
            inside = timed(found, length)[0]
            twice = sorted({n for n, t in inside if t < 1e-6} & {n for n, t in inside if abs(t - length) < 1e-6})
            if twice and (r['closed'] if gltf else closed or {}).get(clip): out.append(note(f'{", ".join(twice[:4])} is on the first and the last frame of {clip}, which closes: played as a loop it is heard twice at the turn', 'Keep the one on the first frame'))
        return about(out, self.rig.name if self.rig else '', 'gamedata.check')


def patch_gltf(path, values, still=()):
    """Write the chosen properties into a .glb or .gltf as the extras of their nodes (Blender's own switch would write every property there is),
    and take out what moves the nodes named in still: Blender writes the keys of an empty from its tracks also when they are muted."""
    doc, data, n = _gltf_doc(path)
    nodes = doc.get('nodes', []); joints = {j for s in doc.get('skins', []) for j in s.get('joints', [])}
    held = {i for i, node in enumerate(nodes) if i not in joints and node.get('name') in still}
    moving = any(c['target'].get('node') in held for a in doc.get('animations', []) for c in a['channels'])
    if not values and not moving: return
    for i, node in enumerate(nodes):
        if i not in joints and node.get('name') in values: node.setdefault('extras', {}).update(values[node['name']])
    for a in doc.get('animations', []) if moving else ():
        channels = [c for c in a['channels'] if c['target'].get('node') not in held]
        used = sorted({c['sampler'] for c in channels})
        for c in channels: c['sampler'] = used.index(c['sampler'])
        a['channels'], a['samplers'] = channels, [a['samplers'][i] for i in used]          # their accessors and bytes stay behind, unused: valid, and a few hundred bytes
    if moving:
        doc['animations'] = [a for a in doc['animations'] if a['channels']]
        if not doc['animations']: del doc['animations']
    text = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    if n:
        text += b' ' * (-len(text) % 4); rest = data[20 + n:]
        data = struct.pack('<4sII', b'glTF', 2, 20 + len(text) + len(rest)) + struct.pack('<I4s', len(text), b'JSON') + text + rest
    else: data = text
    with open(path, 'wb') as f: f.write(data)


# ------------------------------------------------------------------ reading a file back (plain Python)
def _beside_notes(path, lengths, notes):
    """{clip: [(name, seconds)]} of the events file of `path`, held against the clips that are in the file."""
    to = beside(path); d = _load(to)
    if d is None: return {}
    if d.get('file') != os.path.basename(path):
        notes.append(should(f'{os.path.basename(to)} belongs to {d.get("file")}, not to this file, and was not read: its events are not applied here', 'Give the model its old name back, or export it again')); return {}
    out = {}
    for clip, held in d['clips'].items():
        try: out[clip] = [(e['name'], float(e['time'])) for e in held['events']]
        except (KeyError, TypeError, ValueError): notes.append(must(f'the events of {clip} in {os.path.basename(to)} cannot be read', 'Write the file again')); continue
        if clip not in lengths: notes.append(must(f'{os.path.basename(to)} has events for the clip {clip}, which is not in the file', 'Export the file and its events together')); continue
        late = [f'{n} at {t:.3g} s' for n, t in out[clip] if not -1e-6 <= t <= lengths[clip] + 2e-3]
        if late: notes.append(must(f'{", ".join(late[:4])} lies outside the clip {clip}, which is {lengths[clip]:.3g} s long: an engine never reaches it', 'Export the file and its events together'))
    return out


def found_gltf(out, doc, path):
    """Add to a report of a .glb what it holds for a game: 'sockets' {name: the node it hangs on}, 'properties' {node: values}, 'events'."""
    nodes = doc.get('nodes', []); joints = {j for s in doc.get('skins', []) for j in s.get('joints', [])}
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    out['sockets'] = {n.get('name', f'node {i}'): nodes[parent[i]].get('name') if i in parent else None for i, n in enumerate(nodes)
                      if i not in joints and not any(k in n for k in ('mesh', 'skin', 'camera', 'extensions'))
                      and not any(c in joints or 'skin' in nodes[c] for c in n.get('children', ()))}          # that one is the rig itself
    out['properties'] = {n.get('name', f'node {i}'): n['extras'] for i, n in enumerate(nodes) if n.get('extras')}
    out['events'] = _beside_notes(path, out['animations'], out['notes'])


def found_fbx(out, root, path):
    """The same for an .fbx, from the tree of Blender's FBX parser."""
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def name(e): return e.props[1].split(b'\x00')[0].decode('utf-8', 'replace')
    models = {e.props[0]: e for o in kids(root, b'Objects') for e in o.elems if e.id == b'Model'}
    up = {c.props[1]: c.props[2] for con in kids(root, b'Connections') for c in con.elems if c.props[0] == b'OO' and c.props[1] in models and c.props[2] in models}
    rigs = {up[i] for i, e in models.items() if i in up and e.props[2] == b'LimbNode'}          # a null with bones under it is the rig itself
    out['sockets'] = {name(e): name(models[up[i]]) if i in up else None for i, e in models.items() if e.props[2] == b'Null' and i not in rigs}
    out['properties'] = {}
    for e in models.values():
        held = {}
        for q in (q for p in kids(e, b'Properties70') for q in p.elems):
            if b'U' in q.props[3] and len(q.props) > 4:
                v = list(q.props[4:]); v = [x.decode('utf-8', 'replace') if isinstance(x, bytes) else x for x in v]
                held[q.props[0].decode('utf-8', 'replace')] = v[0] if len(v) == 1 else v
        if held: out['properties'][name(e)] = held
    out['events'] = _beside_notes(path, out['lengths'], out['notes'])
