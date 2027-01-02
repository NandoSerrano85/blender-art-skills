"""What a game needs beside the mesh and the clips: sockets, clip events and facts about an object.

    import motion as m
    m.socket(rig, 'hand.R', 'socket_hand.R', at=(x, y, z), turn=(0, 0, 0))    # an empty on a bone: a node under that joint in the file
    m.event(clip, 'step', 7)                                                   # a pose marker; in fox.events.json as seconds from the clip's start
    m.export_gltf('fox.glb', rig, props=('material_kind',))                    # sockets and events go by themselves, properties by name

motion.export_gltf, motion.export_fbx and blender-export write them, and rig_check.gltf_report and fbx_report list what they find in a file."""
import contextlib, json, math, os, re, struct
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'gamedata.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Euler, Matrix, Vector
from finding import about, must, note, should

FORMAT = 'blender-art-skills events'
# what the kit writes on objects for its own use: nobody needs to hear that these stay behind
KIT = {'socket', 'clip', 'order', 'joints', 'kit figure', 'hand poses', 'ink', 'ink_mesh', 'ink_mesh_scale', 'ink_mesh_taper', 'outline', 'intake_saved_by', 'nature', 'made_as', 'shade',
       'lowpoly', 'hero', 'hero asset', 'hero files', 'hero target', 'parts', 'wrapper', 'studio', 'cycles'}


def beside(path):
    """The name of the events file that belongs to an exported file: fox.glb -> fox.events.json, and fox.fbx -> fox.fbx.events.json, because
    the two are often written side by side and do not name their clips alike."""
    stem, ending = os.path.splitext(path)
    return stem + ('.fbx' if ending.lower() == '.fbx' else '') + '.events.json'


# ------------------------------------------------------------------ in Blender
def wanted(o):
    """The name a socket was asked to have: Blender numbers the second socket_hand of a scene, the file of each character does not."""
    asked = o.get('socket')
    return asked if isinstance(asked, str) and re.fullmatch(re.escape(asked) + r'(\.\d{3})?', o.name) else o.name


def sockets(rig, scene=None):
    """The empties that sit on a bone of the rig: made by socket(), or parented to a bone by hand."""
    return [o for o in (scene or bpy.context.scene).objects if o.type == 'EMPTY' and o.parent == rig and o.parent_type == 'BONE' and o.instance_type == 'NONE']


def socket(rig, bone, name, at=None, turn=(0, 0, 0)):
    """An attachment point: an empty on a bone, exported as a node under that joint, where an engine hangs a sword or starts an effect.
    at: a point in the rig's own space with the skeleton at rest, the space the bones were drawn in (m.rig, and what hands.grip answers);
    left out, the head of the bone. turn: degrees about the rig's x, y, z, or a Quaternion or 3x3 Matrix; at (0, 0, 0) the socket's axes are the
    rig's, so a thing modelled upright at the origin sits upright in it. The socket has no scale of its own, also on a scaled rig.
    Calling it again with the same name moves the socket."""
    if rig.type != 'ARMATURE': raise ValueError(f'socket: {rig.name} is not a rig')
    b = rig.data.bones.get(bone)
    if b is None: raise ValueError(f'socket: {rig.name} has no bone {bone!r} (it has {", ".join(x.name for x in rig.data.bones[:8])}{" ..." if len(rig.data.bones) > 8 else ""})')
    if not name or name in rig.data.bones or name == rig.name: raise ValueError(f'socket: {name!r} is empty or already the name of the rig or of a bone, and the file would hold two nodes of that name')
    scene = bpy.context.scene
    o = next((x for x in sockets(rig) if wanted(x) == name), None)
    if o is None:
        there = bpy.data.objects.get(name)
        if there is not None and 'socket' not in there: raise ValueError(f'socket: something else is already called {name!r} (a {there.type.lower()}). Give the socket another name, or rename that')
        o = there if there is not None and there.parent is None else bpy.data.objects.new(name, None)
        if not o.users_collection: (rig.users_collection[0] if rig.users_collection else scene.collection).objects.link(o)
        o.empty_display_type, o.empty_display_size = 'ARROWS', .1
    o['socket'] = name; o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone
    bpy.context.view_layer.update()
    world = rig.matrix_world; turned = turn.to_quaternion() if isinstance(turn, Matrix) else turn if hasattr(turn, 'to_matrix') else Euler([math.radians(a) for a in turn]).to_quaternion()
    want = Matrix.LocRotScale(world @ Vector(b.head_local if at is None else at), world.to_quaternion() @ turned, (1, 1, 1))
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


def write_events(path, clips):
    """Write the events file beside an exported file. clips: {name of the clip in the file: (length in seconds, [(name, seconds, frame)])}.
    Returns (the file written or None, notes). A file of that name that is not an events file is left alone, and one from an earlier export
    is named when there is nothing to write now."""
    to = beside(path); notes, table = [], {}
    for clip, (length, found) in clips.items():
        inside, outside = timed(found, length)
        if outside: notes.append(must(f'an event lies outside its clip and is not written: {", ".join(f"{n} on frame {f}" for n, f in outside[:4])} in {clip}, which is {length:.3g} s long',
                                      'Move the marker into the frames of the clip, or make the clip longer'))
        if inside: table[clip] = {'length': round(length, 6), 'events': [{'name': n, 'time': t} for n, t in inside]}
    there = _load(to)
    if os.path.exists(to) and there is None:
        if table: notes.append(must(f'the events are not written: {os.path.basename(to)} is there and is not an events file', 'Move that file away, or export under another name'))
        return None, about(notes, os.path.basename(path), 'gamedata.write_events')
    if not table:
        if there is not None: notes.append(should(f'{os.path.basename(to)} lies beside the file and no clip has an event now: it is from an earlier export', 'Delete it, or an engine will apply it'))
        return None, about(notes, os.path.basename(path), 'gamedata.write_events')
    with open(to, 'w', encoding='utf-8') as f: json.dump({'format': FORMAT, 'version': 1, 'file': os.path.basename(path), 'clips': table}, f, indent=1)
    return to, about(notes, os.path.basename(path), 'gamedata.write_events')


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


class _Only:
    """A thing as the FBX exporter sees it, with no more than the asked custom properties."""
    def __init__(self, thing, names): self.thing, self.names, self.bl_rna = thing, names, thing.bl_rna
    def items(self): return [(k, v) for k, v in self.thing.items() if k in self.names]


@contextlib.contextmanager
def only_properties(names):
    """For as long as it runs, Blender's FBX exporter writes the named custom properties and no others. The scene is not touched."""
    from io_scene_fbx import export_fbx_bin as exporter
    real = getattr(exporter, 'fbx_data_element_custom_properties', None)
    if not callable(real): raise RuntimeError(f'the FBX add-on of Blender {bpy.app.version_string} has changed, and the chosen properties cannot be written: export without props=')
    exporter.fbx_data_element_custom_properties = lambda props, thing: real(props, _Only(thing, names))
    try: yield
    finally: exporter.fbx_data_element_custom_properties = real


# ------------------------------------------------------------------ what a character export takes along
class Carried:
    """The sockets, events and chosen properties of one character, and what of the scene stays behind. Used by motion's two exports."""
    def __init__(self, rig, meshes, props=()):
        self.rig, self.meshes, self.props = rig, list(meshes), (props,) if isinstance(props, str) else tuple(props)
        self.notes, self.sockets, vl = [], [], bpy.context.view_layer
        bones = rig.data.bones if rig else ()
        helpers = any(not b.use_deform for b in bones)                      # then only deform bones are written, and the bones they hang from
        written = {b.name for b in bones if not helpers or b.use_deform or any(c.use_deform for c in b.children_recursive)}
        for o in sockets(rig) if rig else ():
            name = wanted(o)
            if o.parent_bone not in written:
                self.notes.append(must(f'the socket {name} is on {o.parent_bone or "no bone"}, a helper bone that is not exported, so the socket is not written', 'Put it on a deform bone (motion.socket)'))
            elif o.name not in vl.objects:
                self.notes.append(must(f'the socket {name} is not in the file: it is in no collection of the view layer', 'Include its collection and export again'))
            else: self.sockets.append(o)
        if rig:
            kept = set(self.meshes) | set(sockets(rig))
            for o in rig.children_recursive:
                if o in kept or o.name not in bpy.context.scene.objects: continue
                if o.type == 'EMPTY': self.notes.append(should(f'the empty {o.name} is not in the file: it is not on a bone of {rig.name}', 'If it is an attachment point, make it one with motion.socket'))
                elif o.type == 'MESH': self.notes.append(note(f'the mesh {o.name} hangs on {rig.name} and is not in the file: it has no Armature modifier and was not named in meshes=', 'Bind it (motion.bind), or export it by itself to hang on a socket'))
            for o in bpy.context.scene.objects:
                if o.type == 'EMPTY' and o not in kept and o.parent != rig and any(getattr(c, 'target', None) == rig and getattr(c, 'subtarget', '') for c in o.constraints):
                    self.notes.append(should(f'the empty {o.name} follows a bone by a constraint and is not in the file', 'Make it a socket (motion.socket)'))

    @property
    def things(self): return ([self.rig] if self.rig else []) + self.meshes + self.sockets

    def unchosen(self):
        for o in self.things:
            left = [k for k in own(o) if k not in self.props]
            if left: self.notes.append(note(f'the custom propert{"y" if len(left) == 1 else "ies"} {", ".join(left[:5])} of {wanted(o)} {"is" if len(left) == 1 else "are"} not in the file', 'Name what the game needs in props='))
        for k in self.props:
            holders = [o for o in self.things if k in o.keys()]
            if not holders: self.notes.append(must(f'the property {k!r} was asked for, and neither the rig, a mesh nor a socket has it', 'Check the spelling, and that it is on the object, not on its mesh data'))
            for o in holders:
                if plain(o[k]) is None: self.notes.append(must(f'the property {k} of {wanted(o)} is not a number, a text or a list of them, so it is not in the file', 'Give it a plain value'))

    @contextlib.contextmanager
    def ready(self):
        """For the time of an export: every socket can be selected and carries the name that was asked for."""
        shown, renamed = [], []
        try:
            for o in self.sockets:
                shown.append((o, o.hide_get(), o.hide_viewport, o.hide_select)); o.hide_select = False; o.hide_viewport = False; o.hide_set(False)
            for o in self.sockets:
                name = wanted(o)
                if o.name == name: continue
                other = bpy.data.objects.get(name)
                if other: renamed.append((other, other.name)); other.name = f'{name} (kept aside)'
                renamed.append((o, o.name)); o.name = name
            yield
        finally:
            for o, name in reversed(renamed): o.name = name
            for o, eye, viewport, select in shown: o.hide_set(eye); o.hide_viewport = viewport; o.hide_select = select

    def values(self):
        """{name of the object in the file: {property: value}} for what was chosen."""
        out = {}
        for o in self.things:
            held = {k: v for k in self.props if k in o.keys() and (v := plain(o[k])) is not None}
            if held: out[wanted(o)] = held
        return out

    def check(self, r, clips, gltf=True):
        """What was to be in the file and is not: the findings, from the report of the file. clips: {name in the file: (length, events)}."""
        out = []
        for o in self.sockets:
            name = wanted(o)
            if name not in r['sockets']: out.append(must(f'the socket {name} is in the scene and not in the file', 'Look for something else of that name, and export again'))
            elif r['sockets'][name] != o.parent_bone: out.append(must(f'the socket {name} sits on {o.parent_bone} in Blender and under {r["sockets"][name] or "nothing"} in the file', 'Export again with the bone visible and deforming'))
        for name, held in self.values().items():
            for k in held:
                if k not in r['properties'].get(name, {}): out.append(must(f'the property {k} of {name} is in the scene and not in the file', 'Give the object a name that nothing else has, and export again'))
        for clip, (length, found) in clips.items():
            if not found: continue
            seconds = r['animations'].get(clip) if gltf else r['lengths'].get(clip) if clip in r['animations'] else None
            if seconds is None: out.append(must(f'the clip {clip} has events and is not in the file', 'Export the clip, or take its markers away'))
            elif abs(seconds - length) > 2e-3: out.append(should(f'the clip {clip} is {seconds:.4g} s long in the file and {length:.4g} s in Blender: its events may be at the wrong times', 'Check the frame range of the clip'))
        return about(out, self.rig.name if self.rig else '', 'gamedata.check')


def patch_gltf(path, values):
    """Write the chosen properties into a .glb or .gltf as the extras of their nodes. Blender's own switch would write every property there is."""
    if not values: return
    with open(path, 'rb') as f: data = f.read()
    glb = data[:4] == b'glTF'
    n = struct.unpack('<I', data[12:16])[0] if glb else 0
    doc = json.loads(data[20:20 + n]) if glb else json.loads(data)
    nodes = doc.get('nodes', []); joints = {j for s in doc.get('skins', []) for j in s.get('joints', [])}
    for i, node in enumerate(nodes):
        if i not in joints and node.get('name') in values: node.setdefault('extras', {}).update(values[node['name']])
    text = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    if glb:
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
        notes.append(note(f'{os.path.basename(to)} belongs to {d.get("file")}, not to this file, and was not read')); return {}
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
