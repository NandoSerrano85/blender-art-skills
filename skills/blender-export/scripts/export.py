"""Hand a prop or a whole scene to another program: a file that holds what the render shows, and a report that reads that file back.

    import export
    r = export.prop(crate, 'out/crate.glb', bake='out/textures')     # one object and its children, its origin at the file's origin
    r = export.scene('out/yard.glb', target='godot')                 # everything a render would show, where it stands
    r = export.report('out/yard.glb', target='bevy')                 # any .glb, .gltf, .fbx or .usda: what is really in it

What is written is a stand-in of each thing, made from the evaluated scene and thrown away afterwards: modifiers at their render level, a
scatter or a collection instance as real nodes that share one mesh, scale in the points and not on the node, nothing that is hidden from the
render. The scene is left as it was, also when the export fails. A file is written over only when an earlier export wrote it (a hidden
record beside the target says so). What was written is opened again and rendered beside the scene (compare.py): a material that looks
different is a must fix. Things that move (keys, drivers, constraints, a rig, shape keys) and what is
parented with them go out as they are; a character is written by motion.export_gltf or motion.export_fbx (blender-character-animation).
The levels of detail that issue 48 also named are a job of their own and are not made here.
"""
import contextlib, hashlib, importlib, json, math, os, re, shutil, struct, sys, tempfile, urllib.parse, zlib
import bpy, bmesh
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'export.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == '__main__': sys.path.insert(0, HERE)        # blender -P does not look beside the script
import compare, finding, gamedata, leaving, look, rig_check
from finding import must, note, should

# ------------------------------------------------------------------ the targets
# What a target cannot read when a file requires it (Bevy: the table in bevy_gltf 0.20.1; Godot: Draco is refused without an add-on, recorded).
PACKED = {'KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_meshopt_compression', 'EXT_texture_webp', 'KHR_texture_basisu', 'KHR_mesh_quantization'}
# budgets: (triangles, longest side of a picture, megabytes), for a prop and for a scene. House defaults, see the research note: no program's rule.
PROP_WEB, SCENE_WEB, PROP_GAME, SCENE_GAME = (100_000, 2048, 10), (300_000, 2048, 30), (100_000, 4096, 50), (1_500_000, 4096, 200)
PRESETS = {
    'web':    dict(ends=('.glb', '.gltf'), prop=PROP_WEB,  scene=SCENE_WEB,  draco=True,  instancing=True,  unread=set()),
    'three':  dict(ends=('.glb', '.gltf'), prop=PROP_WEB,  scene=SCENE_WEB,  draco=True,  instancing=True,  unread=set()),
    'godot':  dict(ends=('.glb', '.gltf'), prop=PROP_GAME, scene=SCENE_GAME, draco=False, instancing=False, unread={'KHR_draco_mesh_compression'}),
    'bevy':   dict(ends=('.glb', '.gltf'), prop=PROP_GAME, scene=SCENE_GAME, draco=False, instancing=False, unread=PACKED | {'EXT_mesh_gpu_instancing', 'KHR_animation_pointer', 'KHR_materials_sheen', 'KHR_materials_iridescence'}),
    'unity':  dict(ends=('.fbx',),         prop=PROP_GAME, scene=SCENE_GAME, draco=False, instancing=False, unread=set()),
    'unreal': dict(ends=('.fbx',),         prop=PROP_GAME, scene=SCENE_GAME, draco=False, instancing=False, unread=set()),
    'usd':    dict(ends=('.usda',),        prop=PROP_WEB,  scene=SCENE_WEB,  draco=False, instancing=False, unread=set()),
}
BY_ENDING = {'.glb': 'web', '.gltf': 'web', '.fbx': 'unity', '.usda': 'usd'}
SOLID = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'}          # what becomes triangles
# The closed list of what is carried. Any other type of object that would show in a render is named as not carried.
CARRIED = SOLID | {'EMPTY', 'LIGHT', 'CAMERA', 'ARMATURE', 'LATTICE'}
# Modifiers that are worked out frame by frame from what came before: one frame cannot be trusted to be the render's, and no file holds them.
SIMULATED = {'CLOTH', 'SOFT_BODY', 'FLUID', 'DYNAMIC_PAINT', 'EXPLODE'}
# Targets that are known to read a light a file requires (KHR_lights_punctual), so nobody needs to be warned.
READS_LIGHTS = {'three', 'godot', 'bevy'}
MOST_LOOKED = 3000                                             # a scene of more objects is not opened again to be compared: it costs as much as the export
AREA_SPOT = math.radians(170)                                  # an area light is written as a spot this wide: glTF has no area light


def _target(path, target):
    ending = os.path.splitext(path)[1].lower()
    if target is None:
        if ending not in BY_ENDING: raise ValueError(f'{os.path.basename(path)}: this writes .glb, .gltf, .fbx and .usda')
        target = BY_ENDING[ending]
    if target not in PRESETS: raise ValueError(f'no target "{target}": there are {", ".join(PRESETS)}')
    if ending not in PRESETS[target]['ends']: raise ValueError(f'the target "{target}" takes {" or ".join(PRESETS[target]["ends"])}, not {ending or "a name without an ending"}')
    return target


def _need(skill, name):
    """A script of another skill: from the path, or from that skill's folder beside this one."""
    try: return importlib.import_module(name)
    except ImportError:
        folder = os.path.normpath(os.path.join(HERE, '..', '..', skill, 'scripts'))
        if not os.path.isfile(os.path.join(folder, name + '.py')): raise RuntimeError(f'{name}.py of the {skill} skill is needed for this: put that skill beside blender-export, or its scripts on sys.path')
        sys.path.append(folder); return importlib.import_module(name)


# ------------------------------------------------------------------ what goes out
def _in_render(scene):
    """The objects a render of this view layer would show: not hidden from the render, and in a collection that renders. A collection that
    was ticked again under an unticked one renders: exclusion is not handed down, hiding from the render is."""
    out = set()
    def walk(layer, hidden):
        hidden = hidden or layer.collection.hide_render
        if not hidden and not layer.exclude: out.update(o for o in layer.collection.objects if not o.hide_render)
        for c in layer.children: walk(c, hidden)
    walk(bpy.context.view_layer.layer_collection, False)
    return out


def _instanced_renders(collection, out=None, seen=None):
    """What of an instanced collection a render shows, nested instances included."""
    out = set() if out is None else out; seen = set() if seen is None else seen
    if collection.hide_render or collection in seen: return out
    seen.add(collection)
    for o in collection.objects:
        if o.hide_render: continue
        out.add(o.as_pointer())
        if o.instance_type == 'COLLECTION' and o.instance_collection: _instanced_renders(o.instance_collection, out, seen)
    for c in collection.children: _instanced_renders(c, out, seen)
    return out


def _keyed(thing):
    ad = getattr(thing, 'animation_data', None)
    return bool(ad and (ad.action or ad.drivers or ad.nla_tracks))


def _clipped(thing):
    ad = getattr(thing, 'animation_data', None)
    return bool(ad and (ad.action or ad.nla_tracks))


def _lineage(o):
    while o: yield o; o = o.parent


def _moves(o):
    """Why an object cannot be replaced by a still copy, or None."""
    if o.type == 'ARMATURE': return 'a rig'
    if any(m.type == 'ARMATURE' and m.object for m in o.modifiers): return 'skinned to a rig'
    if _keyed(o): return 'animated'
    if o.type in SOLID and _keyed(o.data): return 'animated'
    # a constraint on something that stands still gives a still result: only one that follows something moving moves
    if any(_keyed(x) for c in o.constraints if (t := getattr(c, 'target', None)) for x in _lineage(t)): return 'moved by a constraint'
    if o.type == 'MESH' and o.data.shape_keys: return 'has shape keys'
    if o.rigid_body and (o.rigid_body.type == 'ACTIVE' or o.rigid_body.kinematic): return 'moved by physics'
    return None


def _root(o):
    while o.parent: o = o.parent
    return o


def _clips(objects):
    """The clips the file should list: the current action and the tracks of each thing that goes out as it is. And where each starts."""
    out, starts = [], set()
    for o in objects:
        for owner in (o, o.data.shape_keys if o.type == 'MESH' else None):
            ad = owner.animation_data if owner else None
            if not ad: continue
            if ad.action: out.append(ad.action.name); starts.add(round(ad.action.frame_range[0]))
            for t in ad.nla_tracks:
                for x in t.strips:
                    if x.action: out.append(x.action.name); starts.add(round(x.frame_start))
    return list(dict.fromkeys(out)), starts


def _shape(inst):
    """A number for how one thing of the evaluated scene looks now: where it is and, for a mesh, where its points are."""
    o = inst.object; M = tuple(round(x, 4) for row in inst.matrix_world for x in row)
    if not isinstance(o.data, bpy.types.Mesh): return M, ()
    co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', co); co = co.astype(np.float64)
    return M, (len(co) // 3, round(float(co.sum()), 2), round(float((co * co).sum()), 2), round(float((co * np.arange(len(co))).sum()) / max(len(co), 1), 2))


def _can_change():
    """Is there anything in the file that could make one frame differ from another?"""
    if bpy.data.actions or bpy.data.particles: return True
    if any(getattr(x.animation_data, 'drivers', None) for kind in (bpy.data.objects, bpy.data.meshes, bpy.data.shape_keys, bpy.data.node_groups, bpy.data.curves, bpy.data.metaballs, bpy.data.lattices, bpy.data.cameras) for x in kind if x.animation_data): return True
    return any(m.type in ('WAVE', 'BUILD', 'OCEAN', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE', 'NODES') for o in bpy.data.objects for m in o.modifiers)


def _changing(chosen):
    """{(name of the object or its instancer, name of what is drawn, is it an instance): (object, points change, placing changes)} for all
    that is not the same at a few frames of the scene's range."""
    sc = bpy.context.scene
    if not _can_change(): return {}
    a, b = sc.frame_start, sc.frame_end
    now = (sc.frame_current, sc.frame_subframe)
    frames = sorted({sc.frame_current, *(round(a + (b - a) * f) for f in (0, .13, .37, .5, .71, 1))})
    tops = {o.as_pointer(): o for o in chosen}; seen = {}
    for f in frames:
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        for inst in dg.object_instances:
            top = tops.get((inst.parent if inst.is_instance else inst.object).original.as_pointer())
            if top is None: continue
            key = (top, inst.object.original.name, inst.is_instance, tuple(inst.persistent_id) if inst.is_instance else (), inst.object.type)
            seen.setdefault(key, {})[f] = _shape(inst)
    sc.frame_set(now[0], subframe=now[1])                       # the stand-ins are made from the frame that was set, not from the last one looked at
    out = {}
    for (top, name, instance, _, _), at in seen.items():
        placed = len({v[0] for v in at.values()}) > 1 or len(at) < len(frames); pointed = len({v[1] for v in at.values()}) > 1
        if placed or pointed:
            old = out.get((top.name, name, instance), (top, False, False))
            out[(top.name, name, instance)] = (top, old[1] or pointed, old[2] or placed)
    return out


def _lost_movement(chosen, as_is, changing, frame, notes):
    """Name what changes over the frames and has no clip or shape key in the file."""
    lost = {}
    for (_, name, instance), (o, pointed, placed) in changing.items():
        boned = o.type == 'ARMATURE' or any(m.type == 'ARMATURE' and m.object for m in o.modifiers)
        keys = o.type == 'MESH' and o.data.shape_keys and _keyed(o.data.shape_keys)
        clipped = o in as_is and not instance and (boned or not ((placed and not any(_clipped(x) for x in _lineage(o))) or (pointed and not keys)))
        driven = o in as_is and not boned and o.animation_data and o.animation_data.drivers
        if not clipped or driven: lost.setdefault(o.name, name)
    if lost: notes.append(must(f'{", ".join(list(lost)[:6])} changes over the frames (a driver, a constraint, a modifier, physics, or something it instances) and no clip in the file holds that: it arrives as at frame {frame}',
                               'Bake the motion to keys (bpy.ops.nla.bake) or to shape keys first'))
    simulated = [o.name for o in chosen if any(m.type in SIMULATED and m.show_render for m in o.modifiers) or (o.rigid_body and o.rigid_body.type == 'ACTIVE' and not _clipped(o))]
    if simulated: notes.append(must(f'{", ".join(simulated[:6])} is simulated (physics): no file holds the simulation, and what is written is one state of it', 'Bake the simulation to keys or shape keys first'))


def _uncarried(chosen, dg, notes, ending):
    """Name all that a render shows and the file cannot hold."""
    tops = {o.as_pointer() for o in chosen}; other = {}
    for inst in dg.object_instances:
        top = (inst.parent if inst.is_instance else inst.object).original
        if top.as_pointer() in tops and inst.object.type not in CARRIED: other.setdefault(inst.object.type, set()).add(inst.object.original.name)
    for kind, names in sorted(other.items()):
        notes.append(must(f'{", ".join(sorted(names)[:4])} is a {kind.lower().replace("_", " ")} object, which is not carried: it is not in the file', 'Convert it to a mesh first'))
    hair = [o.name for o in chosen if any(m.type == 'PARTICLE_SYSTEM' and m.show_render and m.particle_system.settings.render_type not in ('NONE', 'OBJECT', 'COLLECTION') for m in o.modifiers)]
    if hair: notes.append(must(f'the particles (hair) of {", ".join(hair[:4])} are not in the file', 'Convert them to a mesh (Object > Convert), or to cards'))
    hidden = [o.name for o in chosen if o.type in SOLID and (not o.visible_camera or o.is_holdout or o.is_shadow_catcher)]
    if hidden: notes.append(should(f'{", ".join(hidden[:4])} is invisible to the camera, a holdout or a shadow catcher in the render, and is written as an ordinary thing', 'Leave it out of the export, or hide it from the render'))
    if ending != '.usda':
        shifted = [o.name for o in chosen if o.type == 'CAMERA' and (abs(o.data.shift_x) > 1e-6 or abs(o.data.shift_y) > 1e-6)]
        if shifted: notes.append(must(f'the shift of the camera {", ".join(shifted[:4])} is in no .glb or .fbx: its picture is framed differently', 'Aim the camera instead of shifting it, or set the shift in the program that opens the file'))


def _keyed_values():
    """[(thing, path to the owner, property, index or None, value)] of everything that has keys of its own: a change of frame puts the keyed value
    back, also where it was changed by hand and not keyed yet. The owner is kept as a path and looked up again when it is written: a point of a
    mesh lies in an array that Blender replaces while it renders, and writing to the old place corrupts the memory (it crashed one run in four)."""
    out = []
    owners = [x for kind in ('objects', 'lights', 'cameras', 'meshes', 'materials', 'worlds', 'scenes', 'shape_keys', 'curves', 'node_groups') for x in getattr(bpy.data, kind)]
    owners += [x.node_tree for kind in ('materials', 'worlds', 'lights') for x in getattr(bpy.data, kind) if getattr(x, 'node_tree', None)]
    for x in owners:
        ad = getattr(x, 'animation_data', None)
        if not ad: continue
        actions = [(ad.action, getattr(ad, 'action_slot', None))] + [(s.action, getattr(s, 'action_slot', None)) for t in ad.nla_tracks for s in t.strips]
        curves = []
        for action, slot in actions:
            if not action or slot is None: continue
            for layer in action.layers:
                for strip in layer.strips:
                    bag = strip.channelbag(slot)
                    if bag: curves += list(bag.fcurves)
        for c in curves:
            path = c.data_path
            cut = path.rfind('["') if path.endswith('"]') else path.rfind('.') + 1
            head, prop = path[:cut].rstrip('.'), path[cut:]
            try:
                owner = x.path_resolve(head) if head else x
                value = owner[json.loads(prop[1:-1])] if prop[0] == '[' else getattr(owner, prop)
                index = c.array_index if hasattr(value, '__len__') and not isinstance(value, str) else None
                out.append((x, head, prop, index, value[index] if index is not None else value))
            except (AttributeError, TypeError, ValueError, KeyError, IndexError): continue
    return out


@contextlib.contextmanager
def _untouched():
    """Whatever is done inside, the scene is afterwards as it was: names, selection, active object and its mode, frame, transforms, visibility,
    modifiers, the data of lamps, the unit setting, and nothing new left in the file."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    mode = vl.objects.active.mode if vl.objects.active else 'OBJECT'
    if mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    kinds = ('objects', 'meshes', 'materials', 'images', 'lights', 'cameras', 'collections', 'node_groups', 'worlds', 'actions', 'armatures', 'curves', 'textures', 'scenes')
    old = {k: {x.session_uid for x in getattr(bpy.data, k)} for k in kinds}
    chosen, active, frame = {o for o in vl.objects if o.select_get()}, vl.objects.active, (sc.frame_current, sc.frame_subframe)
    seen = [(o, o.hide_viewport) for o in bpy.data.objects]; eyes = [(o, o.hide_get()) for o in vl.objects]; pickable = [(o, o.hide_select) for o in sc.objects]
    shown = [(c, c.hide_viewport, c.hide_select) for c in bpy.data.collections]
    shut = []
    def walk(layer):
        shut.append((layer, layer.hide_viewport))
        for c in layer.children: walk(c)
    walk(vl.layer_collection)
    mods = [(o, [(m, m.show_viewport, getattr(m, 'levels', None)) for m in o.modifiers]) for o in bpy.data.objects]
    lamps = [(o, o.data) for o in bpy.data.objects if o.type in ('LIGHT', 'MESH')]            # data that is swapped for the time of the export
    unit, simpler = sc.unit_settings.scale_length, sc.render.simplify_subdivision; renamed = []
    span = (sc.frame_start, sc.frame_end, sc.render.fps, sc.render.fps_base)
    keyed = _keyed_values() if _can_change() else []
    fine = [(p, p.display_percentage) for p in bpy.data.particles]
    round_ = [(c, a, getattr(c, a)) for c in bpy.data.curves for a in ('resolution_u', 'resolution_v') if hasattr(c, a)]
    balls = [(b, b.resolution) for b in bpy.data.metaballs]
    try: yield renamed
    finally:
        for o, d in lamps: o.data = d
        for k in kinds:
            new = [x for x in getattr(bpy.data, k) if x.session_uid not in old[k]]
            if new: bpy.data.batch_remove(new)
        for thing, name in reversed(renamed):
            try: thing.name = name
            except ReferenceError: pass                          # made during the export, and gone with it
        for o, was in mods:
            ours = {m for m, _, _ in was}
            for m in [m for m in o.modifiers if m not in ours]: o.modifiers.remove(m)
            for m, on, n in was:
                m.show_viewport = on
                if m.type in ('SUBSURF', 'MULTIRES'): m.levels = n
        sc.unit_settings.scale_length, sc.render.simplify_subdivision = unit, simpler
        sc.frame_start, sc.frame_end, sc.render.fps, sc.render.fps_base = span
        for x, v in fine: x.display_percentage = v
        for x, a, v in round_: setattr(x, a, v)
        for x, v in balls: x.resolution = v
        for layer, h in shut: layer.hide_viewport = h
        for c, a, b in shown: c.hide_viewport, c.hide_select = a, b
        for o, h in seen:                                        # written only where it differs: each write costs time that grows with the scene
            if o.hide_viewport != h: o.hide_viewport = h
        for o, h in pickable:
            if o.hide_select != h: o.hide_select = h
        for o, h in eyes:
            if o.hide_get() != h: o.hide_set(h)
        if (sc.frame_current, sc.frame_subframe) != frame or keyed: sc.frame_set(frame[0], subframe=frame[1])
        for thing, head, prop, index, value in keyed:
            try:
                owner = thing.path_resolve(head) if head else thing
                if index is None: setattr(owner, prop, value) if prop[0] != '[' else owner.__setitem__(json.loads(prop[1:-1]), value)
                else: (getattr(owner, prop) if prop[0] != '[' else owner[json.loads(prop[1:-1])])[index] = value
            except (AttributeError, TypeError, ValueError, KeyError, IndexError, ReferenceError): pass          # read only, or gone
        vl.update()
        for o in vl.objects: o.select_set(o in chosen)
        vl.objects.active = active
        if mode != 'OBJECT' and active: bpy.ops.object.mode_set(mode=mode)


def _show(objects):
    """For the time of the export: everything that goes out can be evaluated and selected, as the render sees it."""
    stack = [bpy.context.view_layer.layer_collection]
    while stack:
        x = stack.pop(); stack += list(x.children)
        if not x.exclude and not x.collection.hide_render: x.hide_viewport = False
    for c in bpy.data.collections:                               # also those that are only instanced
        if not c.hide_render: c.hide_viewport = c.hide_select = False
    for o in bpy.data.objects:
        if not o.hide_render and o.hide_viewport: o.hide_viewport = False
    for o in objects:
        if o.hide_viewport: o.hide_viewport = False
        if o.hide_select: o.hide_select = False
        if o.hide_get(): o.hide_set(False)
    # the evaluated scene is the viewport's: give it what the render uses, also on the sources of instances, which may be outside the scene
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.show_viewport != m.show_render: m.show_viewport = m.show_render
            if m.type in ('SUBSURF', 'MULTIRES') and m.levels != m.render_levels: m.levels = m.render_levels
    r = bpy.context.scene.render
    if r.use_simplify: r.simplify_subdivision = r.simplify_subdivision_render
    for p in bpy.data.particles:
        if p.display_percentage != 100: p.display_percentage = 100
    for c in bpy.data.curves:
        for way in ('u', 'v'):
            fine = getattr(c, f'render_resolution_{way}', 0)
            if fine and getattr(c, f'resolution_{way}') != fine: setattr(c, f'resolution_{way}', fine)
    for b in bpy.data.metaballs:
        if b.resolution != b.render_resolution: b.resolution = b.render_resolution
    bpy.context.view_layer.update()


def _free(thing, renamed):
    """Give a name up for the time of the export, so that the stand-in can carry it."""
    if thing.library: return
    renamed.append((thing, thing.name)); thing.name = f'{thing.name[:200]} (kept aside)'


def _same(a, b): return max(abs(x - y) for i in range(4) for x, y in zip(a[i], b[i])) < 1e-5


def _gather(still, dg):
    """Read the evaluated scene once: a row for each stand-in to be made. Meshes are made here, while the depsgraph holds them."""
    rows, meshes, names = [], {}, {}
    owners = {o.as_pointer(): o.session_uid for o in still}
    renders = {o.as_pointer(): _instanced_renders(o.instance_collection) for o in still if o.instance_type == 'COLLECTION' and o.instance_collection}
    # text, curves, surfaces and metaballs are listed twice: as themselves and as the mesh they come to. The mesh is used, once.
    twice = {}
    for inst in dg.object_instances:
        o = inst.object
        if o.type == 'MESH' and o.original.type != 'MESH': twice.setdefault((inst.parent.original.as_pointer() if inst.is_instance else 0, o.original.as_pointer()), []).append(inst.matrix_world.copy())
    for inst in dg.object_instances:
        top = (inst.parent if inst.is_instance else inst.object).original
        if top.as_pointer() not in owners: continue
        o = inst.object; M = inst.matrix_world.copy(); source = o.original.as_pointer()
        if top.as_pointer() in renders and inst.is_instance and source not in renders[top.as_pointer()]: continue      # hidden from the render in the instanced collection
        if o.type in SOLID and o.type != 'MESH':
            holder = top.as_pointer() if inst.is_instance else source
            if any(_same(x, M) for x in twice.get((holder, source), ())): continue
        instance = inst.is_instance and not (o.original == top and o.type == 'MESH' and top.type != 'MESH' and _same(M, top.matrix_world))
        row = dict(owner=owners[top.as_pointer()], matrix=M, instance=instance, mesh=None, source=o.original.name)
        bare = not inst.is_instance and o.original == top and top.is_instancer and not top.show_instancer_for_render          # it carries its copies and is not drawn
        # geometry that nodes instance arrives as a passing object that answers to the instancer's name: only its own data is the geometry
        passing = inst.is_instance and o.original == top
        if o.type in SOLID and bare: row['name'] = o.original.name
        elif o.type in SOLID:
            if passing and not isinstance(o.data, bpy.types.Mesh): continue
            slots = tuple(m.original if m else None for m in o.data.materials) if passing else tuple(s.material.original if s.material else None for s in o.material_slots)
            key = (o.data.as_pointer() if o.data else source, tuple(m.as_pointer() if m else 0 for m in slots))
            if key not in meshes:
                me = o.data.copy() if passing else bpy.data.meshes.new_from_object(o, preserve_all_data_layers=True, depsgraph=dg)
                for i, m in enumerate(slots):
                    if i < len(me.materials): me.materials[i] = m
                    else: me.materials.append(m)
                meshes[key] = me; names[key] = (o.data.name if o.data else o.name)
            if len(meshes[key].polygons): row['mesh'] = key
            elif instance: continue
            row['name'] = 'copy' if passing else o.original.name
        elif o.type == 'LIGHT' and inst.is_instance:            # a lamp inside an instanced collection is a lamp of the scene
            row.update(lamp=o.original.data, name=o.original.name)
        elif inst.is_instance: continue                         # an empty or a camera inside an instance: nothing of it is rendered
        rows.append(row)
    return rows, meshes, names


def _looking(world):
    """How a lamp or a camera is turned, from the way it looks and its top. Taken apart, a mirrored matrix turns both round."""
    M = world.to_3x3(); z = (M @ Vector((0, 0, 1))).normalized(); y = M @ Vector((0, 1, 0)); y = (y - z * y.dot(z)).normalized()
    return Matrix((y.cross(z), y, z)).transposed().to_quaternion()


def _camera(data, metres):
    d = data.copy(); d.ortho_scale *= metres; d.clip_start *= metres; d.clip_end *= metres; d.dof.focus_distance *= metres
    return d


def _light(data, gltf, notes=None, name='', metres=1.0):
    """A copy of a light that the file can hold, and what was changed, in words. metres: how long one unit of the scene is."""
    notes = [] if notes is None else notes
    d = data.copy(); said = []
    colour = Vector(d.color); power = d.energy
    nt = d.node_tree if getattr(d, 'use_nodes', False) else None
    glow = next((n for n in nt.nodes if n.type == 'EMISSION' and n.outputs[0].links), None) if nt else None
    if glow:                                                     # a lamp's nodes: plain values are folded into the lamp, wired ones cannot be
        if glow.inputs['Color'].links or glow.inputs['Strength'].links: notes.append(must(f'the lamp {name} works its colour or strength out with nodes, which no file holds', 'Give it plain values'))
        else:
            colour = Vector(a * b for a, b in zip(colour, glow.inputs['Color'].default_value)); power *= glow.inputs['Strength'].default_value
            # the nodes go also when they change nothing: after a Cycles render, the glTF exporter of 5.1 and 5.2 writes a sun that
            # still has them at half its strength
            nt.nodes.clear()
    if d.use_temperature: colour = Vector(a * b for a, b in zip(colour, d.temperature_color)); d.use_temperature = False
    power *= 2 ** d.exposure; d.exposure = 0
    if d.type == 'AREA' and not d.normalize: power *= d.area_shape_area if hasattr(d, 'area_shape_area') else d.size * (d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size)
    elif d.type in ('POINT', 'SPOT') and not getattr(d, 'normalize', True):          # Blender's exporter stops with an error at this on 5.0
        power *= 4 * math.pi * d.shadow_soft_size ** 2 if d.shadow_soft_size > 0 else 4.0
        d.normalize = True
    if d.type != 'SUN':                                          # watts fall off over distances, and the distances shrink to metres
        power *= metres ** 2; d.shadow_soft_size *= metres
        if d.use_custom_distance: d.cutoff_distance *= metres
        if d.type == 'AREA': d.size *= metres; d.size_y *= metres
    peak = max(colour)
    if peak > 1: colour /= peak; power *= peak                  # glTF allows no light colour over 1: the strength takes it
    if gltf and d.type == 'AREA':
        old = d.name; bpy.data.lights.remove(d); d = bpy.data.lights.new(old, 'SPOT')
        d.spot_size, d.spot_blend = AREA_SPOT, 1.0; power *= 4       # straight ahead, a flat lamp gives four times what a point of the same watts does
        said.append('an area light, written as a wide spot of the same strength straight ahead: its shadows are sharper and its soft shine is gone')
    d.color = colour; d.energy = power
    return d, said


def _stand(chosen, renamed, notes, gltf, shift, factor, lights, collection, shared, bake, flat, metres, checking, baked, aliases):
    """Make the stand-ins of the still objects."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    rows, meshes, meshnames = _gather(chosen, dg)
    copied = {m for r in rows if r['instance'] and r['mesh'] is not None for m in meshes[r['mesh']].materials if m}
    asis = {key: me.copy() for key, me in meshes.items()} if checking else {}          # as the scene has them, to compare the file with
    swapped = _as_alpha(meshes.values(), renamed)
    originals = {o.session_uid: o for o in chosen}; within = set(chosen)
    parents = {o.session_uid: o.parent.session_uid if o.parent in within else None for o in chosen}
    names = {o.session_uid: o.name for o in chosen}; twice = sorted({n for n in names.values() if list(names.values()).count(n) > 1}) if len(set(names.values())) < len(names) else []
    if twice: notes.append(note(f'two things are named {", ".join(twice[:3])} (one from a linked file): the file numbers them'))
    data = {o.session_uid: o.data for o in chosen}; datanames = {u: d.name for u, d in data.items() if d}
    props = {o.session_uid: {k: o[k] for k in o.keys()} for o in chosen}; kinds = {o.session_uid: o.type for o in chosen}
    for o in chosen: _free(o, renamed)
    for d in {o.data for o in chosen if o.type in ('MESH', 'LIGHT', 'CAMERA') and o.data not in shared}: _free(d, renamed)          # the stand-ins carry the data names too
    if bake:
        mine = {os.path.realpath(bpy.path.abspath(i.filepath, library=i.library)) for i in bpy.data.images if i.source in ('FILE', 'TILED') and i.filepath}
        notes += _bake(rows, meshes, names, collection, renamed, *bake, mine, baked, aliases)
    def frame(M, uniform, looking=False):
        """The node a thing gets: where it is and how it is turned, and its size only when instances share a mesh."""
        loc, rot, scale = M.decompose()
        if looking: return Matrix.LocRotScale((loc - shift) * factor, _looking(M), (1, 1, 1))
        s = scale.x if uniform and M.to_3x3().determinant() > 0 and max(abs(x - scale.x) for x in scale) < 1e-4 * max(abs(scale.x), 1e-9) else 1.0
        return Matrix.LocRotScale((loc - shift) * factor, rot, (s, s, s))
    uses = {}
    for r in rows:
        if r['mesh'] is not None: uses[r['mesh']] = uses.get(r['mesh'], 0) + 1
    made, nodes, shaped, dropped_lights, count, uneven = [], {}, {}, [], {}, {}
    def new(name, what):
        o = bpy.data.objects.new(name, what); collection.objects.link(o); made.append(o); return o
    for r in rows:                                               # the objects themselves first, so that their instances have a parent to hang on
        if r['instance']: continue
        uid = r['owner']; name = names[uid]; kind = kinds[uid]; src = originals[uid]; M = r['matrix']
        node = frame(M, False, kind in ('LIGHT', 'CAMERA')); what = None
        if kind == 'CAMERA' and M.determinant() < 0: notes.append(should(f'{name} is mirrored: its picture in the render is flipped left to right, and no file holds that', 'Take the mirroring off the camera'))
        if kind in SOLID and r['mesh'] is not None:
            what = _shaped(meshes, shaped, r['mesh'], node, M, shift, factor, meshnames[r['mesh']])
        elif kind == 'LIGHT':
            if lights == 'drop': dropped_lights.append(name); continue
            what, said = _light(data[uid], gltf, notes, name, metres); what.name = datanames[uid]
            notes += [should(f'{name} is {s}') for s in said]
        elif kind == 'CAMERA': what = _camera(data[uid], metres); what.name = datanames[uid]
        o = new(name, what); nodes[uid] = (o, node)
        for k, v in props[uid].items():
            try: o[k] = v
            except (TypeError, ValueError): pass
        if kind == 'EMPTY': o.empty_display_type = src.empty_display_type
    for i, r in enumerate(rows):
        if not r['instance'] or (r['mesh'] is None and 'lamp' not in r): continue
        owner = r['owner']; count[owner] = count.get(owner, 0) + 1
        name = f'{names[owner]}_{r["name"]}_{count[owner]:04d}_i'
        if 'lamp' in r:
            if lights == 'drop': dropped_lights.append(r['name']); continue
            node = frame(r['matrix'], False, True); what, said = _light(r['lamp'], gltf, notes, r['name'], metres)
            notes += [should(f'{r["name"]} is {s}') for s in said if not any(f'{r["name"]} is {s}' == n for n in notes)]
        else:
            node = frame(r['matrix'], uses[r['mesh']] > 1)
            what = _shaped(meshes, shaped, r['mesh'], node, r['matrix'], shift, factor, meshnames[r['mesh']])
            uneven.setdefault(r['source'], []).append(what)
        o = new(name, what); nodes[(owner, i)] = (o, node); parents[(owner, i)] = owner
    for source, whats in uneven.items():
        if len(whats) > 8 and len(set(whats)) > len(whats) / 2:
            notes.append(should(f'the {len(whats)} copies of {source} have uneven sizes, so they are written as {len(set(whats))} meshes, not one', 'Scale the copies evenly to keep the file small'))
    deep = False
    for key, (o, node) in nodes.items():
        p = parents.get(key)
        if flat:                                                 # FBX with the turn in the points places a third level of parents wrong (Blender's exporter)
            while p in nodes and parents.get(p) in nodes: p = parents[p]; deep = True
        if p in nodes: o.parent = nodes[p][0]; o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = nodes[p][1].inverted() @ node
        else: o.matrix_basis = node
    if deep: notes.append(note('parents deeper than two levels are hung on the top one: every thing stands where it did (Blender\'s FBX exporter places a third level wrong for Unity)'))
    if dropped_lights: notes.append(should(f'the light {", ".join(dropped_lights[:6])} is not in the file: lights="drop" was asked', 'Light the scene in the program that opens it'))
    sides = []
    if checking:
        done = set()
        for r in sorted((r for r in rows if r['mesh'] is not None and r['mesh'] in asis), key=lambda r: r['instance']):
            if r['mesh'] in done: continue
            done.add(r['mesh']); uid = r['owner']; i = rows.index(r)
            at = nodes.get(uid if not r['instance'] else (uid, i))
            if at is None: continue
            # the object itself shows what the render shows, also what hangs on its own shape (generated coordinates after modifiers)
            itself = originals[uid] if not r['instance'] and _alone(originals[uid]) else None
            sides.append((at[0].name, itself, asis[r['mesh']], r['matrix'], [m.name for m in meshes[r['mesh']].materials if m], meshnames[r['mesh']]))
    return made, copied, sides, swapped


def _alone(o):
    """Can the object be rendered by itself as it is rendered in the scene?"""
    return (o.instance_type == 'NONE' and not o.particle_systems and o.visible_camera and not o.is_holdout and not o.is_shadow_catcher
            and not any(m.type == 'NODES' for m in o.modifiers))


def _shaped(meshes, shaped, key, node, world, shift, factor, name):
    """The mesh as this node has to hold it: size, shear and mirroring are in the points. Nodes that need the same points share one mesh."""
    loc, rot, scale = world.decompose(); s = node.to_scale().x
    L = rot.to_matrix().inverted() @ world.to_3x3() * (factor / s)
    big = max(abs(x) for row in L for x in row) or 1.0
    want = (key, f'{big:.5g}', tuple(round(x / big, 4) for row in L for x in row))         # by the largest number, so that small sizes stay apart
    if want not in shaped:
        me = meshes[key].copy(); normals = None
        if me.has_custom_normals:                                # normals turn with the inverse transpose, not as the points do
            turn = L.inverted_safe().transposed(); normals = {}
            for p in me.polygons:
                for i in p.loop_indices: normals[(p.index, me.loops[i].vertex_index)] = (turn @ me.corner_normals[i].vector).normalized()
        me.transform(L.to_4x4())
        if L.determinant() < 0: me.flip_normals()
        if normals: me.normals_split_custom_set([normals[(p.index, me.loops[i].vertex_index)] for p in me.polygons for i in p.loop_indices])
        me.name = name; shaped[want] = me
    return shaped[want]


# ------------------------------------------------------------------ sockets, events and properties
def _events(objs, as_is, ending, notes):
    """The pose markers of what moves, as motion.event keeps them: {name of the clip in the file: (length in seconds, [(event, seconds, frame)])}.
    A .glb holds one clip for each action; an FBX holds one take of the scene's frames, so a marker is placed where its clip plays."""
    sc = bpy.context.scene; rate = gamedata.fps(sc); out, unplayed, left = {}, set(), set()
    owners = [(o, x) for o in objs for x in (o, o.data.shape_keys if o.type == 'MESH' else None) if x is not None and x.animation_data]
    take, length = [], (sc.frame_end - sc.frame_start) / rate
    for o, x in owners:
        ad = x.animation_data; strips = [(t, s) for t in ad.nla_tracks for s in t.strips if s.action]
        marked = {a for a in [ad.action, *(s.action for _, s in strips)] if a and a.pose_markers}
        if not marked: continue
        if o not in as_is or ending == '.usda': left.update(a.name for a in marked); continue
        if ending != '.fbx':
            for a in marked:
                zero = a.frame_range[0]                  # counted from the clip's first frame: write_events puts them on the file's clock
                out[a.name] = ((a.frame_range[1] - zero) / rate, gamedata.of_clip(a, zero, rate))
            continue
        plays = [(ad.action, 0, 1, 1, None)] if ad.action else []
        plays += [(s.action, s.frame_start - s.action_frame_start * s.scale, s.scale, max(int(s.repeat), 1), s) for t, s in strips if ad.use_nla and not t.mute and not s.mute]
        for a in marked - {p[0] for p in plays}: unplayed.add(a.name)
        for a, shift, scale, times, s in plays:
            for k in a.pose_markers:
                for i in range(times):
                    at = shift + k.frame * scale + (i * (s.action_frame_end - s.action_frame_start) * scale if s else 0)
                    heard = s is None or s.action_frame_start <= k.frame <= s.action_frame_end and at <= s.frame_end + 1e-6
                    take.append((k.name, (at - sc.frame_start) / rate if heard else -1.0, round(at, 3)))
    if take: out[sc.name] = (length, take)
    if unplayed: notes.append(note(f'the events of {", ".join(sorted(unplayed)[:4])} are not written: the take of the FBX holds what plays in the scene\'s frames, and that clip does not', 'Make it the current action, or write a .glb'))
    if left: notes.append(should(f'the events of {", ".join(sorted(left)[:4])} are not written: ' + ('a .usda holds no clips' if ending == '.usda' else 'what they belong to goes out without movement'), 'Key what moves on the object, and write a .glb or .fbx'))
    return out


def _carried(objs, r, notes):
    """Empties (sockets) and custom properties that were to go along and are not in the file that was read back."""
    lost = [o.name for o in objs if o.type == 'EMPTY' and o.instance_type == 'NONE' and not o.children and o.name not in r['sockets']]
    if lost: notes.append(should(f'the empty {", ".join(lost[:4])} is in the scene and not in the file', 'Look for something else of that name, and export again'))
    dropped = [f'{k} of {o.name}' for o in objs for k in gamedata.own(o) if gamedata.plain(o[k]) is not None and k not in r['properties'].get(o.name, {})]
    if dropped: notes.append(should(f'the custom property {", ".join(dropped[:4])} is in the scene and not in the file', 'Give it a plain value on an object that is written'))
    inside = [x.name for o in objs if o.instance_type == 'COLLECTION' and o.instance_collection for x in o.instance_collection.all_objects if x.type == 'EMPTY' and x.instance_type == 'NONE']
    if inside: notes.append(should(f'the empty {", ".join(inside[:4])} sits inside an instanced collection and is not in the file', 'Make the instance real, or put the empty on the object that holds the instance'))


# ------------------------------------------------------------------ writing
def _look_due(objects, copied):
    """Will a look file be written beside the .glb? Then one that is there has to be an export's own."""
    return look.drawn(objects) or any(leaving.drawn(m) in ('toon', 'ink', 'mixed') for m in copied)


def _look(path, objects, copied, baked, notes, unit):
    """Toon materials and outlines are in no .glb: write them beside it, as motion.export_gltf does (look.py). copied: the materials of
    scattered and instanced copies, which none of the objects need carry."""
    beside = look.beside(path); carriers = []
    for m in sorted(copied, key=lambda m: m.name):                   # look.py reads materials off objects: one for each, for the time of the writing
        me = bpy.data.meshes.new('look carrier'); me.materials.append(m); carriers.append(bpy.data.objects.new('look carrier', me))
    everything = [*objects, *carriers]
    try:
        if not look.drawn(everything):
            if os.path.isfile(beside): notes.append(should(f'{os.path.basename(beside)} lies beside the file and nothing here is drawn as cel: it is from an earlier export', 'Delete it, or an engine will apply it'))
            return
        lined = [m.name for m in copied if leaving.drawn(m) == 'ink']
        if lined: notes.append(should(f'the outline of the scattered copies ({", ".join(lined[:4])}) is described for none of them: the look file names nodes of objects, not of copies', 'Let the engine outline them'))
        try:
            r = look.write(everything, beside, glb=path, quiet=True, baked={o.name for o in baked}, unit=unit)
            folder, name = os.path.split(os.path.abspath(path)); _claim(folder, name, [os.path.basename(beside), *r['pictures']], notes)
        except (OSError, ValueError) as e:
            old = f'. The {os.path.basename(beside)} that is there is from before and describes another look: delete it' if os.path.isfile(beside) else ''
            notes.append(should(f'the look file was not written, so an engine has nothing to rebuild the cel look from: {e}{old}', 'Put that right and call toon.look(meshes, path)'))
    finally:
        for o in carriers: me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)


def _gltf(path, opts, apply_modifiers, compress, instancing):
    # normals held in the object (a head with eyes set in, after toon.round_normals) stay: the morph targets' own would shade a blink in patches
    held = {'export_morph_normal': False} if any(o.type == 'MESH' and o.data.shape_keys and (n := o.data.attributes.get('custom_normal')) and n.data_type == 'FLOAT_VECTOR' for o in bpy.context.selected_objects) else {}
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB' if path.lower().endswith('.glb') else 'GLTF_SEPARATE', use_selection=True,
                              export_apply=apply_modifiers, export_yup=True, export_extras=True, export_lights=opts['lights'], export_cameras=opts['cameras'],
                              export_import_convert_lighting_mode='SPEC', export_animations=opts['animate'], export_anim_slide_to_zero=opts['slide'], export_anim_single_armature=False,
                              export_rest_position_armature=True, export_image_format='AUTO', export_draco_mesh_compression_enable=compress == 'draco',
                              export_gpu_instances=instancing, export_tangents=opts['tangents'], **held)


def _fbx(path, opts, apply_modifiers, unreal, still, notes):
    # unity and unreal: no node carries a scale. unity: nothing is turned either, when nothing moves. unreal: the numbers are centimetres.
    # the meshes are triangles already (rig_check.cut_for_fbx): the exporter's own cut loses custom normals.
    # one take, the scene's frames, with everything in it: a take for each action mixes them up between the objects and loses their order.
    # Where the axes are not baked into the points (something moves, or Unreal), an empty keeps Blender's and what is hung on it lies down
    empties = [] if still and not unreal else [o for o in bpy.context.selected_objects if o.type == 'EMPTY' and o.instance_type == 'NONE' and o.parent]
    moved = [o for o in empties if gamedata.driven(o) or o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks)]
    if moved: notes.append(should(f'the empty {", ".join(o.name for o in moved[:4])} moves by itself, so it keeps Blender\'s axes in the FBX: what an engine hangs on it lies down', 'Hang it on a thing that moves and keep it still on that, or write a .glb'))
    # every property, each in a form Blender's exporter can write: it stops at three whole numbers
    with gamedata.turned([o for o in empties if o not in moved]), gamedata.only_properties(None):
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY', 'OTHER'} | ({'LIGHT'} if opts['lights'] else set()) | ({'CAMERA'} if opts['cameras'] else set()),
                                 apply_scale_options='FBX_SCALE_NONE' if unreal else 'FBX_SCALE_UNITS', bake_space_transform=still and not unreal, use_mesh_modifiers=apply_modifiers,
                                 use_triangles=False, mesh_smooth_type='FACE', use_custom_props=True, path_mode='COPY', embed_textures=True, add_leaf_bones=False,
                                 bake_anim=not still, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False)


def _usd(path, opts):
    bpy.ops.wm.usd_export(filepath=path, selected_objects_only=True, convert_orientation=True, export_global_forward_selection='NEGATIVE_Z', export_global_up_selection='Y',
                          export_lights=opts['lights'], export_cameras=opts['cameras'], evaluation_mode='RENDER', export_textures_mode='NEW', overwrite_textures=True,
                          relative_paths=True, convert_world_material=False)


def _digest(path):
    with open(path, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()


def _record(folder, tag):
    """What earlier exports wrote into a folder: {name: digest}. Kept in a hidden file, and the only thing that allows writing over one."""
    path = os.path.join(folder, f'.{tag}.export.json')
    try:
        with open(path, encoding='utf-8') as f: held = json.load(f)
        return path, {k: v for k, v in held.items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError): return path, {}


def _ours(folder, name, record):
    """Is the file there one that an export wrote, and unchanged since?"""
    to = os.path.join(folder, name)
    return os.path.isfile(to) and not os.path.islink(to) and record.get(name) == _digest(to)


def _refuse_target(path):
    if os.path.islink(path): raise ValueError(f'{path} is a link: nothing was changed. Give the path of a file')
    if os.path.isdir(path): raise ValueError(f'{path} is a folder, and a folder is never written over: nothing was changed. Give the name of a file')


def _also_named(folder, r, name):
    """The other .gltf and .usda files of a folder that name the file r: writing over it would change them."""
    found = []
    for f in sorted(os.listdir(folder)):
        if f == name or not f.lower().endswith(('.gltf', '.usda')): continue
        try:
            with open(os.path.join(folder, f), 'rb') as x: data = x.read()
            if f.lower().endswith('.usda'): named = r.encode() in data
            else: doc = json.loads(data); named = any(urllib.parse.unquote(y.get('uri', '')) == r for k in ('images', 'buffers') for y in doc.get(k, ()))
        except (OSError, ValueError, AttributeError, TypeError): continue
        if named: found.append(f)
    return found


def _claim(folder, name, files, said):
    """Write into the record of `name` that an export wrote these files, as they are now."""
    where, record = _record(folder, name)
    record.update({r: _digest(os.path.join(folder, r)) for r in files})
    try:
        with open(where, 'w', encoding='utf-8') as f: json.dump(record, f, indent=0)
    except OSError as e:
        said.append(should(f'the record of what this export wrote could not be saved ({e.strerror or e}): the next export will not write over these files', 'Delete them first, or free the record'))


@contextlib.contextmanager
def _staged(path, also=(), said=None):
    """Write into a folder of our own beside the target, and move the files over only when all of them are there. A failed export leaves
    what was there. A file is written over only when the record says an export wrote it and it is as that export left it. also: files beside
    the target that the caller writes afterwards, held to the same rule."""
    target = os.path.abspath(path); folder, name = os.path.split(target)
    _refuse_target(target)
    with tempfile.TemporaryDirectory(prefix='.export-', dir=folder) as box:
        new, old = os.path.join(box, 'new'), os.path.join(box, 'old'); os.makedirs(new)
        yield os.path.join(new, name)
        if not os.path.isfile(os.path.join(new, name)): raise RuntimeError(f'the exporter wrote no file at {path}')
        made = sorted((os.path.relpath(os.path.join(at, f), new).replace(os.sep, '/') for at, _, files in os.walk(new) for f in files), key=lambda r: r == name)   # the target itself last
        where, record = _record(folder, name)
        clash, same, shared = [], set(), []
        for r in made:
            to = os.path.join(folder, r); above = os.path.dirname(to)
            if os.path.lexists(above) and not os.path.isdir(above): clash.append(os.path.relpath(above, folder))
            elif not os.path.lexists(to): continue
            elif os.path.isfile(to) and not os.path.islink(to) and _digest(to) == _digest(os.path.join(new, r)):
                if not _ours(folder, r, record): same.add(r)          # left as it is, and not ours
            elif not _ours(folder, r, record): clash.append(r)
            elif r != name: shared += [(r, f) for f in _also_named(folder, r, name)]
        clash += [os.path.basename(x) for x in also if os.path.lexists(x) and not _ours(folder, os.path.basename(x), record)]
        if clash: raise ValueError(f'this export would write over {", ".join(dict.fromkeys(clash[:4]))} in {folder}, which no export of {name} wrote (or which was changed since): nothing was changed. '
                                   'Write under another name or into another folder, or move that file away')
        if shared: raise ValueError(f'this export would change {shared[0][0]} in {folder}, which {shared[0][1]} also shows: nothing was changed. Write into another folder, or give the picture another name')
        moved = []
        try:
            for r in made:
                if r in same: continue
                to = os.path.join(folder, r); os.makedirs(os.path.dirname(to), exist_ok=True)
                kept = None
                if os.path.lexists(to): kept = os.path.join(old, r); os.makedirs(os.path.dirname(kept), exist_ok=True); os.replace(to, kept)
                moved.append((to, kept))
                os.replace(os.path.join(new, r), to)
        except BaseException:
            for to, kept in reversed(moved):
                if os.path.lexists(to): os.remove(to)
                if kept: os.replace(kept, to)
            raise
        _claim(folder, name, [r for r in made if r not in same], [] if said is None else said)


def prop(obj, path, target=None, bake=None, size=2048, lights='keep', compress=None, instancing=False, check=True, budget=None):
    """Write one object and everything parented to it, with the object's own origin at the file's origin.
    target: 'web', 'three', 'godot', 'bevy' (.glb, .gltf), 'unity', 'unreal' (.fbx), 'usd' (.usda); left out, it follows the ending.
    bake: a folder for pictures; materials that only Blender can read are baked into them (blender-textures). lights: 'keep' or 'drop'.
    compress: 'draco', where the target reads it. Returns report(path) with the notes of the export in front; the file is written either way."""
    objs = [obj, *obj.children_recursive]
    with rig_check.out_of_edit(objs): return _write(path, objs, _target(path, target), 'prop', obj, bake, size, lights, compress, instancing, check, budget)


def scene(path, target=None, bake=None, size=1024, lights='keep', compress=None, instancing=False, check=True, budget=None):
    """Write everything the render of this scene would show, where it stands, with its lights and cameras. Arguments as prop()."""
    objs = list(bpy.context.scene.objects)
    with rig_check.out_of_edit(objs): return _write(path, objs, _target(path, target), 'scene', None, bake, size, lights, compress, instancing, check, budget)


def _write(path, objs, target, scope, root, bake, size, lights, compress, instancing, check, budget):
    preset = PRESETS[target]; ending = os.path.splitext(path)[1].lower(); gltf = ending in ('.glb', '.gltf'); notes = []
    _refuse_target(os.path.abspath(path))
    if lights not in ('keep', 'drop'): raise ValueError(f'lights is "keep" or "drop", not {lights!r}')
    if compress not in (None, 'draco'): raise ValueError(f'compress is None or "draco", not {compress!r}')
    if compress and not preset['draco']: raise ValueError(f'the target "{target}" does not read Draco: export without compress=')
    if instancing and not (gltf and preset['instancing']): raise ValueError(f'instancing writes EXT_mesh_gpu_instancing, which the target "{target}" does not take: leave it out')
    sc = bpy.context.scene; shown = _in_render(sc); vl = bpy.context.view_layer
    vl.update()                                                  # what was set a line ago is not yet in matrix_world
    left = [o for o in objs if o not in shown]; objs = [o for o in objs if o in shown]
    if root is not None and root not in shown: raise ValueError(f'{root.name} would not show in a render (hidden from the render, or its collection is), so it is not written. Let it render first')
    if not any(o.type in CARRIED - {'LATTICE'} for o in objs): raise ValueError('there is nothing to write: no object of the scene would show in a render')
    if left: notes.append(note(f'{len(left)} objects that a render does not show are left out ({", ".join(o.name for o in left[:5])})'))
    solids = [o.name for o in left if o.name.startswith(('UCX_', 'UBX_', 'USP_', 'UCP_'))]
    if solids: notes.append(should(f'the collision shape {", ".join(solids[:4])} is hidden from the render, so it is not written', 'Let it render for this export'))
    for g in bpy.data.node_groups:
        kinds = {n.bl_idname for n in getattr(g, 'nodes', ())}
        if g.users and 'GeometryNodeIsViewport' in kinds: notes.append(should(f'the node group {g.name} asks "Is Viewport": the file holds what the viewport gets, not the render', 'Set the viewport and render branches alike for the export'))
        if g.users and 'GeometryNodeInputSceneTime' in kinds: notes.append(should(f'the node group {g.name} moves with the scene time: the file holds frame {sc.frame_current} only'))
    why = {o: _moves(o) for o in objs}
    if scope == 'prop' and any(w in ('a rig', 'skinned to a rig') for w in why.values()):
        raise ValueError(f'{root.name} has a rig: write a character with motion.export_gltf or motion.export_fbx (blender-character-animation), which keep its clips and bones in order')
    trees = {_root(o) for o in objs if why[o]}
    as_is = [o for o in objs if _root(o) in trees]; moving = set(as_is); still = [o for o in objs if o not in moving]
    unreal = target == 'unreal' and not as_is; unit = sc.unit_settings.scale_length
    factor = (100.0 if unreal else 1.0) * (unit if not as_is else 1.0)          # file units in one Blender unit
    if abs(unit - 1) > 1e-6:
        if as_is: notes.append(must(f'the unit scale of the scene is {unit:g}, and things that move cannot be converted: they can arrive {1 / unit:g} times too large', 'Set the unit scale to 1 and scale the scene to match'))
        else: notes.append(note(f'the unit scale of the scene is {unit:g}: the file is converted to metres'))
    if target == 'unreal' and as_is: notes.append(should('things that move go out in metres, as FBX Units Scale writes them, not in centimetres', 'Let Unreal convert the units on import ("Convert Scene Unit")'))
    folder = os.path.dirname(os.path.abspath(path)); os.makedirs(folder, exist_ok=True)
    stray = sorted(x for x in os.listdir(folder) if x.startswith('.export-') and os.path.isdir(os.path.join(folder, x)))
    if stray: notes.append(should(f'the folder {", ".join(stray[:3])} lies beside the file: an export was interrupted, and its "old" folder holds the files from before it', 'Take back what is needed and delete the folder'))
    if len(objs) > 3000: print(f'exporting {len(objs):,} objects: this takes from a few seconds to some minutes')
    if sc.background_set: notes.append(must(f'the background scene {sc.background_set.name} shows in the render and is not in the file', 'Link its collections into this scene for the export'))
    if vl.material_override: notes.append(must(f'the view layer renders everything with {vl.material_override.name} (Material Override): the file holds the objects\' own materials', 'Take the override off, or assign that material'))
    def odd(layer): return [*([layer.collection.name] if layer.holdout or layer.indirect_only else []), *(n for c in layer.children if not c.exclude for n in odd(c))]
    if odd(vl.layer_collection): notes.append(should(f'the collection {", ".join(odd(vl.layer_collection)[:4])} is set to Holdout or Indirect Only, and is written as ordinary things', 'Exclude it from the view layer for the export'))
    clips, starts = _clips(as_is); shift = root.matrix_world.translation.copy() if root is not None else Vector()
    modified = [o for o in as_is if any(m.type != 'ARMATURE' and m.show_render for m in o.modifiers)]
    keyed = [o for o in as_is if o.type == 'MESH' and o.data.shape_keys]
    apply_modifiers = not any(o in keyed for o in modified)
    if not apply_modifiers: notes.append(should(f'{", ".join(o.name for o in modified if o in keyed)} has shape keys, so ' + ('its modifiers are not applied' if ending == '.fbx' else 'no modifier of a thing that moves is applied'), 'Apply the modifiers by hand where the shape keys allow it'))
    for o in as_is:
        scale = o.matrix_world.to_scale()
        if any(abs(x - 1) > 1e-3 for x in scale): notes.append(must(f'{o.name} goes out as it is ({why[o] or "parented with what moves"}), with a scale of {scale.x:.3g}, {scale.y:.3g}, {scale.z:.3g} that is not applied', 'Apply it (intake.clean does)'))
    instancers = [o.name for o in as_is if o.instance_type != 'NONE' or (o.type == 'MESH' and any(m.type == 'NODES' for m in o.modifiers))]
    if instancers: notes.append(must(f'{", ".join(instancers[:4])} moves (or hangs on what moves) and instances other things, or scatters them with geometry nodes: those copies are not written', 'Make them real objects first'))
    if scope == 'prop' and as_is and shift.length > 1e-6: notes.append(should(f'{root.name} moves, so it is written where it stands, not at the origin'))
    if as_is: shift = Vector()
    zooming = [o.name for o in objs if o.type == 'CAMERA' and _keyed(o.data)]
    if zooming: notes.append(should(f'the animation of the camera {", ".join(zooming[:4])} (lens, focus) is not in the file: it arrives as at frame {sc.frame_current}'))
    driven = [o.name for o in objs if o.type in SOLID and any(getattr(getattr(x, 'animation_data', None), 'drivers', None) for x in (o, o.data))]
    if driven: notes.append(should(f'{", ".join(driven[:4])} has a driver, which no file holds: check what it does over the frames, also between the few that are compared'))
    if lights == 'keep':
        animated = [o.name for o in objs if o.type == 'LIGHT' and o.data.animation_data]
        if animated: notes.append(should(f'the animation of the light {", ".join(animated[:4])} is not in the file'))
    mats = {s.material for o in objs for s in o.material_slots if s.material}
    animated = sorted(m.name for m in mats if m.node_tree and _timed(m.node_tree))
    if animated: notes.append(should(f'the animation of the material {", ".join(animated[:4])} is not in the file'))
    if scope == 'scene' and _lit_world(sc): notes.append(should('the light of the world (sky, background) is not in the file' if ending != '.usda' else 'the world is not written', 'Set a sky or an environment light in the program that opens it'))
    # Blender's glTF exporter stops with an error when it slides clips to 0 while a lamp, a camera or a material has keys of its own
    keyed_data = any(o.type in ('LIGHT', 'CAMERA') and _clipped(o.data) for o in objs) or any(m.node_tree and _clipped(m.node_tree) for m in mats)
    slide = len(starts) <= 1 and not keyed_data
    opts = dict(lights=lights == 'keep', cameras=scope == 'scene' and any(o.type == 'CAMERA' for o in objs), slide=slide, animate=bool(as_is))
    if len(starts) > 1 and gltf: notes.append(note('the clips start at different frames: they keep their times, so that their order is kept'))
    if ending == '.fbx' and clips: notes.append(note(f'the FBX holds one take, frames {sc.frame_start} to {sc.frame_end} of the scene, with everything that moves in it: the names of the actions are not kept'))
    if ending == '.usda' and as_is: notes.append(must(f'this USD export holds no movement: {", ".join(o.name for o in as_is[:4])} is written as at frame {sc.frame_current}', 'Write a .glb or .fbx for what moves'))
    expect = dict(clips=([sc.name] if ending == '.fbx' else [] if ending == '.usda' else clips) if clips else [], lights=0, size=None)
    keyshapes = {o.data for o in as_is if o.type == 'MESH' and o.data.shape_keys and ending != '.usda'}
    expect['shapes'] = sum(len(m.shape_keys.key_blocks) - 1 for m in keyshapes)
    held = [a.name for a in bpy.data.actions if a.frame_range[1] - a.frame_range[0] < 1e-6]          # a pose on one key: nothing is lost
    if clips and set(clips) <= set(held): expect['clips'] = []
    baked, aliases = set(), {}
    with _untouched() as renamed:
        _show(objs)
        changing = _changing(objs)
        _lost_movement(objs, moving, changing, sc.frame_current, notes)
        _uncarried(objs, bpy.context.evaluated_depsgraph_get(), notes, ending)
        notes += leaving.carried(objs)
        if gltf:                                                 # an outline modifier is drawn by the engine from the look file: in the .glb it would be drawn twice
            for o in bpy.data.objects:
                line = look._modifier(o)
                if line: line[0].show_viewport = False
            bpy.context.view_layer.update()
        collection = bpy.data.collections.new('export stand-ins'); sc.collection.children.link(collection)
        shared = {o.data for o in as_is if o.type == 'MESH'}
        flat = ending == '.fbx' and not as_is and not unreal
        made, copied, sides, swapped = _stand(still, renamed, notes, gltf, shift, factor, lights, collection, shared, (bake, size) if bake else None, flat, unit if not as_is else 1.0, check, baked, aliases)
        vl.update()
        out = made + as_is
        if lights == 'keep':
            converted = {}
            for o in as_is:                                      # a lamp that moves needs the same conversion as one that stands
                if o.type != 'LIGHT': continue
                if o.data not in converted:
                    was = o.data; name = was.name; converted[was], said = _light(was, gltf, notes, o.name); _free(was, renamed); converted[was].name = name
                    notes += [should(f'{o.name} is {x}') for x in said]
                    o.data = converted[was]
                else: o.data = converted[o.data]
        used = [m for m in dict.fromkeys(s.material for o in out for s in o.material_slots) if m]
        _told(made, as_is, notes)
        # every material of the scene that goes out, under its own name: the originals, not the stand-ins' baked or rewired ones
        originals = {}
        for o in objs:
            for slot in o.material_slots:
                if slot.material: originals.setdefault(slot.material.name.removesuffix(' (kept aside)'), slot.material)
        for name, m in swapped.items(): originals.setdefault(name, m)
        for _n, _i, mesh, _matrix_, _names, _data in sides:
            for m in mesh.materials:
                if m: originals.setdefault(m.name.removesuffix(' (kept aside)'), m)
        if ending == '.fbx':
            glossy = [m.name for m in used if _principled_has(m, 'Metallic') or _principled_has(m, 'Transmission Weight')]
            if glossy: notes.append(should(f'{", ".join(glossy[:4])} is metal or glass, which an FBX does not carry reliably: it can arrive as a painted surface', 'Set metal or glass in the engine, or write a .glb'))
        white = {m.name for m in used if _plain(m, 1.0) or _missing(m)}; grey = {m.name for m in used if _plain(m, .8)}
        faint, veiled = _faint_sheen(used) if gltf else ([], [])
        extra = _unsaid(used) if gltf else []
        if extra: notes.append(should(f'{"; ".join(extra[:4])}: no place for this in a .glb, it arrives without', 'Bake it into the colour, or set it in the engine'))
        if veiled: notes.append(should(f'the sheen of {", ".join(veiled[:4])} is wired to other nodes or sits in a node group: the file holds it at full strength, a white veil', 'Bake the material, or give the sheen one plain strength'))
        vl.update()
        # a normal map without stored tangents is left to each reader to work out, and they do not all do it alike
        opts['tangents'] = any(n.type == 'NORMAL_MAP' for m in used if m.node_tree for n in m.node_tree.nodes)
        expect['lights'] = sum(o.type == 'LIGHT' for o in out) if lights == 'keep' else 0
        if not as_is: expect['size'] = [x / (100.0 if unreal else 1.0) for x in _extent(made)]
        if not as_is: sc.unit_settings.scale_length = 0.01 if unreal else 1.0
        most = (budget or preset[scope])[0]
        tris = sum(len(p.vertices) - 2 for o in out if o.type == 'MESH' for p in o.data.polygons)
        if tris > most: print(f'writing {tris:,} triangles, over the {most:,} set for a {scope} on {target}')
        chosen = set(out)
        for o in vl.objects: o.select_set(o in chosen)
        vl.objects.active = next(iter(out), None)
        carried = {o.material_slots[i].material.name.removesuffix(' (kept aside)') for o in out if o.type == 'MESH' for i in _used_slots(o.data, [x.material for x in o.material_slots])}
        events = _events(objs, moving, ending, notes)
        also = [look.beside(os.path.abspath(path)), *look.picture_files(list(objs), look.beside(os.path.abspath(path)))] if gltf and _look_due(list(objs), copied) else []
        if events: also.append(gamedata.beside(os.path.abspath(path)))
        try:
            with _staged(path, also, notes) as staged:
                if gltf: _gltf(staged, opts, apply_modifiers, compress, instancing)
                elif ending == '.fbx':
                    with rig_check.cut_for_fbx([o for o in out if o.type == 'MESH'], posed=not any(o.type == 'ARMATURE' for o in out)): _fbx(staged, opts, apply_modifiers, unreal, not as_is, notes)
                else: _usd(staged, opts)
        finally:
            for socket, value in faint: socket.default_value = value
        found, looked, why = {}, set(), {}
        if check and ending == '.fbx':
            try: notes += rig_check.normals_apart(path, [o for o in out if o.type == 'MESH'], posed=not any(o.type == 'ARMATURE' for o in out), ours=True)
            except Exception as ex: notes.append(should(f'the normals in the file could not be compared with the scene: {type(ex).__name__}: {ex}'))
        if check:
            try:
                if len(made) + len(as_is) > MOST_LOOKED: why = {n: f'the file has more than {MOST_LOOKED:,} things' for n in carried}
                else:
                    for o in made: bpy.data.objects.remove(o)
                    found, looked, why = _compare(path, sides, as_is, renamed)
                    why.update({n: why.get(n, 'no mesh of theirs was rendered') for n in carried if n not in looked and n not in found})
            except Exception as ex:                              # the file is written: what went wrong is said, with the other notes
                said = (str(ex).strip().splitlines() or [''])[-1]
                found, looked, why = {}, set(), {n: f'the comparison failed ({type(ex).__name__}: {said[:160]})' for n in carried}
        else: notes.append(note('check=False: nothing of what was written was opened or compared with the scene'))
        _judge(originals, carried, found, looked, why, notes, bool(bake), baked, aliases)
    if gltf: _look(path, list(objs), copied, [o for o in still], notes, unit)
    if ending != '.usda':
        written, late = gamedata.write_events(path, events, gamedata.spans_gltf(path) if gltf else None); notes += late
        if written: _claim(folder, os.path.basename(path), [os.path.basename(written)], notes)
    if not check:
        for f in notes: f.check = f.check or 'export.' + scope
        return dict(path=path, notes=finding.about(notes, os.path.basename(path), 'export.' + scope))
    r = report(path, target, scope=scope, clips=expect['clips'], lights=expect['lights'], size=expect['size'], budget=budget, white=white | grey if ending == '.fbx' else white, shapes=expect['shapes'], held=held)
    if compress and 'KHR_draco_mesh_compression' not in r['required']:
        r['notes'].append(must('Draco compression was asked for and is not in the file: this Blender cannot compress (the exporter only logs it and writes the file plain)', 'Use a full Blender, or compress with a tool of the target', check='export.' + scope))
    for f in notes: f.check = f.check or 'export.' + scope
    if ending != '.usda' and not _unreadable(r):
        _carried(objs, r, notes)
        for f in notes: f.check = f.check or 'export.' + scope
    r['notes'] = finding.about(notes, os.path.basename(path), 'export.' + scope) + r['notes']
    print(f'{path} ({target}): {r["triangles"]:,} triangles, {" x ".join(f"{x:.3g}" for x in r["size"])} m, {r["megabytes"]:.2f} MB'); finding.show(r['notes'], '  ')
    return r


def _output(mat):
    """The output node that counts: the active one of those with a surface."""
    nt = getattr(mat, 'node_tree', None)
    outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links] if nt else []
    return next((n for n in outs if n.is_active_output), outs[0] if outs else None)


def _cutout(mat):
    """(Principled node, factor socket, is the factor the transparency) of a leaf card: Principled and plain Transparent through a Mix Shader."""
    out = _output(mat); found = _behind(out.inputs['Surface']) if out else None
    if not found or found[2] or found[0].type != 'MIX_SHADER' or leaving.drawn(mat) is not None: return None
    mix = found[0]; sides = [_behind(i) for i in list(mix.inputs)[1:3]]
    if not all(x and not x[2] for x in sides): return None
    clear = [k for k, x in enumerate(sides) if x[0].type == 'BSDF_TRANSPARENT']
    if len(clear) != 1 or sides[1 - clear[0]][0].type != 'BSDF_PRINCIPLED': return None
    through, solid = sides[clear[0]][0], sides[1 - clear[0]][0]
    colour = through.inputs['Color']; alpha = solid.inputs['Alpha']
    if colour.links or min(colour.default_value[:3]) < .999 or alpha.links or alpha.default_value < .999: return None
    if clear[0] == 1 and mix.inputs[0].links: return None      # the exporters drop the "one minus" of a picture: it would arrive inverted
    return solid, mix.inputs[0], clear[0] == 1


def _as_alpha(meshes, renamed):
    """No exporter follows a Mix Shader with a Transparent shader: for the time of the export such a material is a copy that says the same
    with the Alpha input. Returns {name: the original material}."""
    copies = {}
    for me in meshes:
        for i, m in enumerate(me.materials):
            if m is None or (m not in copies and _cutout(m) is None): continue
            if m not in copies:
                name = m.name; new = m.copy(); _free(m, renamed); new.name = name; nt = new.node_tree
                solid, factor, backwards = _cutout(new); alpha = solid.inputs['Alpha']
                if factor.links:
                    source = factor.links[0].from_socket
                    if backwards:
                        less = nt.nodes.new('ShaderNodeMath'); less.operation = 'SUBTRACT'; less.inputs[0].default_value = 1
                        nt.links.new(source, less.inputs[1]); source = less.outputs[0]
                    nt.links.new(source, alpha)
                else: alpha.default_value = 1 - factor.default_value if backwards else factor.default_value
                nt.links.new(solid.outputs[0], _output(new).inputs['Surface'])
                copies[m] = new
            me.materials[i] = copies[m]
    return {new.name: old for old, new in copies.items()}


def _lit_world(sc):
    w = sc.world
    if not w: return False
    nt = w.node_tree
    bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None) if nt else None
    if bg is None: return max(w.color) > .01
    return bg.inputs['Color'].is_linked or (max(bg.inputs['Color'].default_value[:3]) > .01 and bg.inputs['Strength'].default_value > 0)


def _extent(objects):
    """The size of the points themselves: the box around a round thing that is turned would be too large."""
    lo, hi = None, None
    for o in objects:
        if o.type != 'MESH' or not len(o.data.vertices): continue
        co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', co); M = np.array(o.matrix_world)
        corner = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', corner)       # a stray point is in no file
        co = co.reshape(-1, 3)[np.unique(corner)] if len(corner) else co.reshape(-1, 3)
        pts = co.astype(np.float64) @ M[:3, :3].T + M[:3, 3]
        lo = pts.min(0) if lo is None else np.minimum(lo, pts.min(0)); hi = pts.max(0) if hi is None else np.maximum(hi, pts.max(0))
    return [0.0, 0.0, 0.0] if lo is None else [float(x) for x in hi - lo]


def _timed(tree):
    """Does the material change with time: keys, or a driver that reads the frame?"""
    ad = tree.animation_data
    return bool(ad and (ad.action or ad.nla_tracks or any(d.driver.type == 'SCRIPTED' and 'frame' in d.driver.expression for d in ad.drivers)))


def _behind(socket, groups=()):
    """(node, its output, the groups it lies in) that feeds a socket, past reroutes and node groups; None when nothing is wired to it."""
    for l in socket.links:
        if l.is_muted: continue
        n, out = l.from_node, l.from_socket
        if n.type == 'REROUTE': return _behind(n.inputs[0], groups)
        if n.type == 'GROUP' and n.node_tree:
            end = next((x for x in n.node_tree.nodes if x.type == 'GROUP_OUTPUT' and x.is_active_output), None)
            inner = next((i for i in end.inputs if i.identifier == out.identifier), None) if end else None
            return _behind(inner, groups + (n,)) if inner else None
        if n.type == 'GROUP_INPUT' and groups:
            outer = next((i for i in groups[-1].inputs if i.identifier == out.identifier), None)
            return _behind(outer, groups[:-1]) if outer else None
        return n, out, groups
    return None


def _lost_nodes(mat):
    """The nodes between the values of a material and its surface that no file holds, by kind. The list of what is understood is closed:
    a surface (Principled, Emission, Background, with or without a transparent part); plain values; a picture (on the mesh's own UV map,
    moved by a Mapping node or not); a colour attribute; a normal map; one channel of a picture; a multiplication by a plain value."""
    out = _output(mat)
    if out is None or leaving.drawn(mat) is not None: return []       # nothing, or a cel look, which leaving.note describes
    lost, seen = [], set()

    def textured(n, seen_):                                      # is a procedural texture at or behind this node?
        if n.type.startswith('TEX_') and n.type not in ('TEX_COORD', 'TEX_IMAGE'): return True
        seen_.add(n)
        return any(l.from_node not in seen_ and textured(l.from_node, seen_) for i in n.inputs for l in i.links)

    def refuse(n): lost.append(('procedural ' if textured(n, set()) else '') + n.bl_label)

    def where(socket, groups):                                   # where on the mesh a picture is read
        found = _behind(socket, groups)
        if not found: return
        n, o, g = found
        if n.type == 'UVMAP' or (n.type == 'TEX_COORD' and o.name == 'UV'): return
        if n.type == 'MAPPING' and n.vector_type in ('POINT', 'TEXTURE') and n.inputs['Vector'].links and not any(n.inputs[k].links for k in ('Location', 'Rotation', 'Scale')): where(n.inputs['Vector'], g); return
        refuse(n)

    def value(socket, groups, cut=False):                       # cut: into Alpha, where a step is carried
        found = _behind(socket, groups)
        if not found: return
        n, o, g = found
        if n.type == 'TEX_IMAGE':
            if n.projection != 'FLAT': lost.append(f'{n.projection.lower()} projection')
            where(n.inputs['Vector'], g)
        elif n.type in ('VERTEX_COLOR', 'RGB', 'VALUE') or (n.type == 'ATTRIBUTE' and n.attribute_type == 'GEOMETRY'): return
        elif n.type == 'NORMAL_MAP' and not n.inputs['Strength'].links: value(n.inputs['Color'], g)
        elif n.type in ('SEPARATE_COLOR', 'SEPXYZ'): value(n.inputs[0], g)
        elif n.type == 'MIX' and n.data_type == 'RGBA' and n.blend_type == 'MULTIPLY' and not n.inputs[0].links and n.inputs[0].default_value > .999:
            value(n.inputs[6], g); value(n.inputs[7], g)
        elif n.type == 'MATH' and (n.operation == 'MULTIPLY' or (cut and n.operation in ('ROUND', 'GREATER_THAN', 'LESS_THAN'))) and sum(bool(i.links) for i in n.inputs) <= 1:
            for i in n.inputs: value(i, g, cut)
        else: refuse(n)

    def surface(socket, groups):
        found = _behind(socket, groups)
        if not found or (found[0], found[2]) in seen: return
        n, o, g = found; seen.add((n, g))
        if n.type in ('BSDF_PRINCIPLED', 'EMISSION', 'BACKGROUND'):
            off = []                                             # what a weight of nothing switches off cannot be missed
            for weight, starts in (('Coat Weight', 'Coat '), ('Sheen Weight', 'Sheen '), ('Subsurface Weight', 'Subsurface '), ('Emission Strength', 'Emission Color'), ('Thin Film Thickness', 'Thin Film ')):
                w = n.inputs.get(weight)
                if w is not None and not w.links and w.default_value == 0: off.append(starts)
            for i in n.inputs:
                if i.links and not any(i.name.startswith(x) and i.name != 'Thin Film Thickness' for x in off): value(i, g, i.name == 'Alpha')
        elif n.type == 'BSDF_TRANSPARENT': return
        elif n.type == 'MIX_SHADER':
            sides = [_behind(i, g) for i in list(n.inputs)[1:3]]
            if not any(x and x[0].type == 'BSDF_TRANSPARENT' for x in sides): refuse(n); return
            if sides[1] and sides[1][0].type == 'BSDF_TRANSPARENT' and n.inputs[0].links: refuse(n)      # arrives the wrong way round
            value(n.inputs[0], g)
            for i in list(n.inputs)[1:3]: surface(i, g)
        else: refuse(n)

    surface(out.inputs['Surface'], ())
    if out.inputs['Displacement'].links: lost.append('Displacement')
    if out.inputs['Volume'].links: lost.append('a volume')
    return list(dict.fromkeys(lost))


def _principled(mat):
    out = _output(mat)
    found = _behind(out.inputs['Surface']) if out else None
    return found[0] if found and found[0].type == 'BSDF_PRINCIPLED' else None


def _principled_has(mat, name):
    p = _principled(mat)
    return bool(p and (p.inputs[name].links or p.inputs[name].default_value > .01))


def _plain(mat, level):
    """Is the material really a plain white (or grey) one, so that arriving as such is no loss?"""
    p = _principled(mat)
    return bool(p and not p.inputs['Base Color'].links and all(abs(x - level) < 2e-3 for x in p.inputs['Base Color'].default_value[:3]))


def _unsaid(materials):
    """Plain values of a Principled shader that glTF has no place for."""
    out = []
    for m in materials:
        p = _principled(m)
        if p is None: continue
        def v(k): i = p.inputs.get(k); return None if i is None or i.links else i.default_value
        what = [k for k in ('Subsurface Weight', 'Thin Film Thickness', 'Diffuse Roughness') if (v(k) or 0) > 1e-4]
        tint = p.inputs.get('Coat Tint')
        if tint is not None and not tint.links and (v('Coat Weight') or 0) > 0 and min(tint.default_value[:3]) < .999: what.append('Coat Tint')
        if what: out.append(f'{m.name} ({", ".join(what)})')
    return out


def _faint_sheen(materials):
    """The exporter writes the tint of a sheen and forgets its weight: for as long as it runs, the tint is as faint as the sheen.
    Returns ([(socket, its value before)], [names of materials where that cannot be done])."""
    faint, veiled = [], []
    for m in materials:
        p = _principled(m)
        if p is None:
            if m.node_tree and any(n.type == 'GROUP' for n in m.node_tree.nodes) and any(x.type == 'BSDF_PRINCIPLED' and x.inputs['Sheen Weight'].default_value > 0 for n in m.node_tree.nodes if n.type == 'GROUP' and n.node_tree for x in n.node_tree.nodes): veiled.append(m.name)
            continue
        weight, tint = p.inputs['Sheen Weight'], p.inputs['Sheen Tint']
        if weight.is_linked or (tint.is_linked and weight.default_value > 0): veiled.append(m.name)
        elif 0 < weight.default_value < 1:
            was = tuple(tint.default_value); faint.append((tint, was)); tint.default_value = [c * weight.default_value for c in was[:3]] + [1]
    return faint, veiled


def _bake(rows, meshes, names, collection, renamed, folder, size, mine, baked, aliases):
    """Bake the materials that only Blender can read into pictures, once for each mesh, on the thing as it stands: before its size is put
    into the points, so that object and world coordinates are those of the render."""
    u = _need('blender-textures', 'uv_bake'); mc = _need('blender-textures', 'material_check'); notes, stems, kept, done = [], set(), [], []
    said = {m.as_pointer(): m.name for me in meshes.values() for m in me.materials if m}
    where, record = _record(folder, 'bake')
    for key, me in meshes.items():
        users = [r for r in rows if r['mesh'] == key]
        mats = [m for m in me.materials if m]
        if not users or not any(_lost_nodes(m) for m in mats): continue
        first = next((r for r in users if not r['instance']), users[0])
        who = names[first['owner']] if not first['instance'] else first['source']
        cel = [said[m.as_pointer()] for m in mats if leaving.drawn(m) in ('toon', 'ink', 'mixed')]
        if cel: notes.append(should(f'{who} is not baked: {", ".join(cel[:3])} is a cel material, and a bake would paint one moment of the light into it')); continue
        cannot = [f'{said[m.as_pointer()]}: {c}' for m in mats for c in mc.unbakeable(m)[1]]
        if cannot: notes.append(must(f'{who} is not baked, a set of pictures cannot hold what it has ({"; ".join(cannot[:3])})', 'Give it a material a picture can hold')); continue
        if len(users) > 1 and any(n.type in ('OBJECT_INFO', 'NEW_GEOMETRY') for m in mats for n in m.node_tree.nodes):
            notes.append(should(f'{who} and {len(users) - 1} more share one mesh and one set of pictures, and the material reads where an object is or a number of its own: they all get the pattern of {who}', 'Give them meshes of their own before the export'))
        stem = base = bpy.path.clean_name(who); k = 2
        while stem.lower() in stems or not _free_stem(folder, stem, record, mine, u): stem = f'{base}_{k}'; k += 1
        stems.add(stem.lower())
        if stem != base and not stem.lower().startswith(tuple(x for x in stems if x != stem.lower())):
            notes.append(note(f'the pictures of {who} are named {stem}_...: pictures named {base}_... are there already that no export wrote or that a material reads, and they are left alone'))
        o = bpy.data.objects.new(who, me); collection.objects.link(o); o.matrix_world = first['matrix']
        # unwrap puts the scale into the points: done on a spare, and only the UV map brought back
        spare = bpy.data.objects.new('export unwrap', me.copy()); collection.objects.link(spare); spare.matrix_world = first['matrix']
        u.unwrap(spare, layer='atlas')
        uv = np.empty(len(me.loops) * 2, np.float32); spare.data.uv_layers['atlas'].data.foreach_get('uv', uv)
        was = spare.data; bpy.data.objects.remove(spare); bpy.data.meshes.remove(was)
        old = [l.name for l in me.uv_layers if l.name != 'atlas']
        atlas = me.uv_layers.get('atlas') or me.uv_layers.new(name='atlas'); atlas.data.foreach_set('uv', uv)
        me.uv_layers['atlas'].active_render = not old
        me.uv_layers.active = me.uv_layers['atlas']
        baked.update(said[m.as_pointer()] for m in mats); done.append((me, [said[m.as_pointer()] for m in mats]))
        written = u.bake_set(o, None, os.path.join(folder, stem), size=size)
        record.update({os.path.basename(f): _digest(f) for f in written.values()})
        os.makedirs(folder, exist_ok=True)
        with open(where, 'w', encoding='utf-8') as f: json.dump(record, f, indent=0)
        for name in old: me.uv_layers.remove(me.uv_layers[name])
        me.uv_layers['atlas'].active_render = True
        if len(mats) == 1: kept.append((me, mats[0]))
        bpy.data.objects.remove(o)
        notes.append(note(f'{who}: {", ".join(said[m.as_pointer()] for m in mats[:4])} baked to pictures of {size} pixels'))
    freed = set()
    for me, original in kept:                                    # the file keeps the material's own name
        name = said[original.as_pointer()]
        if original not in freed: _free(original, renamed); freed.add(original)
        me.materials[0].name = name
    for me, of in done:
        for m in me.materials:
            if m: aliases.setdefault(m.name.removesuffix(' (kept aside)'), set()).update(of)
    return notes


def _free_stem(folder, stem, record, mine, u):
    """May a bake write pictures of this name? Not over one that no export wrote, and never over one that a picture of the scene reads."""
    for kind in u.MAPS:
        name = f'{stem}_{kind}.png'; to = os.path.abspath(os.path.join(folder, name))
        if not os.path.lexists(to): continue
        if not _ours(folder, name, record) or os.path.realpath(to) in mine: return False
    return True


def _missing(mat):
    """The pictures a material reads that are not on disk."""
    return [n.image.name for n in (mat.node_tree.nodes if mat.node_tree else ()) if n.type == 'TEX_IMAGE' and n.image and n.image.source == 'FILE' and not n.image.packed_file
            and not os.path.isfile(bpy.path.abspath(n.image.filepath, library=n.image.library)) and any(x.links for x in n.outputs)]


def _told(made, as_is, notes):
    """Name the materials that will not arrive as they look, where that is certain. Returns {material name: what the node list doubts}."""
    seen, doubted = set(), {}
    for o in list(made) + list(as_is):
        for slot in o.material_slots:
            m = slot.material
            if m is None or m in seen: continue
            seen.add(m); said = leaving.note(m)
            if said: notes.append(said.of(m.name)); continue
            gone = _missing(m)
            if gone: notes.append(must(f'{m.name}: the picture {", ".join(gone[:3])} is missing from disk', 'Give its path again, or pack it'))
    for o in list(made) + list(as_is):
        if o.type == 'MESH' and not any(x.material for x in o.material_slots): notes.append(should(f'{o.name} has no material: it arrives as the reader\'s default, often plain white', 'Give it a material'))
    return doubted


def _doubts(m, baking):
    """(the procedural textures among the nodes of a material that are not followed, all of those nodes, what to do about them)."""
    lost = _lost_nodes(m)
    how = 'Pass bake="folder" to bake it' if not baking else 'Bake it by hand (uv_bake.bake_set)'
    return [x.removeprefix('procedural ') for x in lost if x.startswith('procedural ')], lost, how


def _bare(name): return re.sub(r'(\.\d{3})+$', '', name.removesuffix(' (kept aside)'))


def _folded(name): return re.sub(r'\W', '_', name)


def _used_slots(mesh, materials):
    """The slots that faces of a mesh use and that hold a material."""
    slot = np.empty(len(mesh.polygons), np.int32); mesh.polygons.foreach_get('material_index', slot)
    return [int(i) for i in np.unique(np.minimum(slot, max(len(materials) - 1, 0))) if int(i) < len(materials) and materials[int(i)]]


def _placed(m):
    """Does a material read where a thing stands, which thing it is, or what is stored on it? Then what one mesh shows says nothing of the next."""
    seen = set()
    def walk(tree):
        if tree in seen: return False
        seen.add(tree)
        for n in tree.nodes:
            if n.type in ('OBJECT_INFO', 'NEW_GEOMETRY', 'ATTRIBUTE', 'VERTEX_COLOR', 'HAIR_INFO', 'POINT_INFO', 'PARTICLE_INFO', 'CURVES_INFO', 'CAMERA', 'LIGHT_PATH', 'TANGENT', 'VECT_TRANSFORM'): return True
            if n.type == 'TEX_COORD' and any(o.links for o in n.outputs if o.name != 'UV'): return True
            if n.type == 'TEX_IMAGE' and n.projection != 'FLAT': return True
            if n.type.startswith('TEX_') and n.type not in ('TEX_COORD', 'TEX_IMAGE', 'TEX_ENVIRONMENT') and 'Vector' in n.inputs and not n.inputs['Vector'].links: return True
            if n.type == 'NORMAL_MAP' and n.space != 'TANGENT': return True
            if n.type == 'GROUP' and n.node_tree and walk(n.node_tree): return True
        return False
    return bool(m.node_tree) and walk(m.node_tree)


def _split_flat(me):
    """Blender 5.0 and 5.1 render a mesh wrongly where flat and smooth faces share points: a copy with the points parted there and the same
    normals, or None where there is nothing to part. Done to both sides of a comparison."""
    if bpy.app.version >= (5, 2) or len({p.use_smooth for p in me.polygons}) < 2: return None
    me = me.copy()
    def corners(): return [(p.index, tuple(round(c, 5) for c in me.vertices[me.loops[i].vertex_index].co)) for p in me.polygons for i in p.loop_indices]
    kept = dict(zip(corners(), [tuple(me.corner_normals[i].vector) for p in me.polygons for i in p.loop_indices]))
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if not e.smooth or not all(f.smooth for f in e.link_faces)]); bm.to_mesh(me); bm.free()
    me.normals_split_custom_set([kept[c] for c in corners()])
    return me


def _compare(path, sides, as_is, renamed):
    """Open the written file and render the faces of each material beside the same faces in the scene. sides: rows of _stand, for what stands
    still. Returns ({name of a material: (object, mean, share)} for those that look different, {names whose faces were seen and rendered},
    {name: why it was not compared})."""
    rows, why = list(sides), {}
    dg = bpy.context.evaluated_depsgraph_get
    for o in as_is:
        if o.type != 'MESH': continue
        rest = [m for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport]       # a rigged mesh is compared as it is bound
        for m in rest: m.show_viewport = False
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(dg())) if any(m.show_render for m in o.modifiers) else o.data.copy()
        for m in rest: m.show_viewport = True
        mats = [x.material for x in o.material_slots]
        for i, m in enumerate(mats):
            if i < len(mesh.materials): mesh.materials[i] = m
        rows.append((o.name, None, mesh, o.matrix_world.copy(), [m.name.removesuffix(' (kept aside)') for m in mats if m], o.data.name))
    def judged(m): return leaving.drawn(m) is None and not _missing(m)
    kinds = {}                                                   # one thing for each set of materials and way of being made: a look, not each copy of it
    for r in rows:
        if r[4] and any(m and judged(m) for m in r[2].materials): kinds.setdefault((tuple(r[4]), tuple(m.type for m in r[1].modifiers) if r[1] else (), not r[2].uv_layers), r)
    rows = list(kinds.values())
    if not rows: return {}, set(), why
    def names_of(mesh): return {mesh.materials[i].name.removesuffix(' (kept aside)') for i in _used_slots(mesh, mesh.materials) if judged(mesh.materials[i])}
    everything = set().union(*(names_of(r[2]) for r in rows))
    for o in as_is: _free(o, renamed)                            # the importer gives its objects the names that the file holds
    for g in bpy.data.node_groups:                               # the importer takes a group of the scene by this name for its own, and stops
        if g.name.startswith('glTF'): _free(g, renamed)
    before = {o.session_uid for o in bpy.data.objects}; pictures_before = {i.name for i in bpy.data.images}
    with tempfile.TemporaryDirectory() as folder:
        try:
            if path.lower().endswith('.fbx'):                    # the importer unpacks pictures beside the file it reads: read a copy
                twin = os.path.join(folder, os.path.basename(path)); shutil.copyfile(path, twin); bpy.ops.import_scene.fbx(filepath=twin)
            elif path.lower().endswith('.usda'): bpy.ops.wm.usd_import(filepath=os.path.abspath(path))
            else: bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
        except Exception as e:
            said = next((x for x in reversed(str(e).splitlines()) if 'Error:' in x), type(e).__name__)
            return {}, set(), {n: f'the file could not be opened again here ({said[:160]})' for n in everything}
        bpy.context.view_layer.update()
        for i in bpy.data.images:                                # the scene's pictures keep their colour under a hole apart from the alpha: read these alike
            if i.name not in pictures_before and i.alpha_mode == 'CHANNEL_PACKED': i.alpha_mode = 'STRAIGHT'
        free = [o for o in bpy.data.objects if o.session_uid not in before and o.type == 'MESH']
        def forms(x): x = x.removesuffix(' (kept aside)'); return {x, _folded(x), _folded(_bare(x))}
        def centre(mesh, matrix):
            points, _ = compare._faces(mesh, None, matrix)
            return Vector((points.min(0) + points.max(0)) / 2) if points is not None else matrix.translation
        others = {}
        # by the name, of the object or of its mesh; among several that fold into one (USD writes "crate 1" and "crate.1" alike) by where it stands
        for k, (name, _i, mesh, matrix, _n, data) in enumerate(rows):
            want, at = forms(name) | forms(data), centre(mesh, matrix)
            near = sorted(((centre(o.data, o.matrix_world) - at).length, o.name != name, o.name, o) for o in free if (forms(o.name) | forms(o.data.name)) & want)
            others[k] = near[0][3] if near else None
            if near: free.remove(near[0][3])
        jobs, mats = [], {}
        for k, (name, itself, mesh, matrix, _names, _data) in enumerate(rows):
            other = others[k]
            if other is None: why.update({n: 'their mesh was not found in the file again' for n in names_of(mesh)}); continue
            here, there = _used_slots(mesh, mesh.materials), _used_slots(other.data, other.data.materials)
            parted = _split_flat(mesh) if not (itself and itself.modifiers) else None
            if parted: mesh, itself = parted, None
            theirs = _split_flat(other.data) or other.data
            for at, i in enumerate(here):
                m = mesh.materials[i]
                if not judged(m): continue
                n = m.name.removesuffix(' (kept aside)')
                match = next((j for same in (lambda a: a == n, lambda a: _bare(a) == _bare(n), lambda a: _folded(_bare(a)) == _folded(_bare(n)))
                              for j in there if same(other.data.materials[j].name)), there[at] if len(here) == len(there) else None)
                if match is None: why[n] = 'no face in the file carries them'; continue
                jobs.append(((k, i), (mesh, matrix, i, itself), (theirs, other.matrix_world.copy(), match, None))); mats[(k, i)] = (name, n)
        different, seen, left = compare.differing(jobs)
    found, looked, unseen = {}, set(), set()
    for key, (name, n) in mats.items():
        if key in different: found.setdefault(n, []).append((name, *different[key]))
        if key in seen: looked.add(n)
        else: unseen.add(n); why[n] = 'there was no time for all of them' if key in left else 'too little of their faces came into view'
    why = {n: w for n, w in why.items() if n not in found}
    return found, looked - unseen - set(why), why


def _judge(materials, used, found, looked, why, notes, baking, baked, aliases):
    """The notes about looks: from the comparison where it saw a material, from the node list where it did not. used: the names of the materials
    that faces of the written things carry."""
    def scene(names):                                            # the name in the scene of a name in the file: a bake may have made new ones
        return [x for n in names for x in (aliases.get(n) or (n,))]
    strange = [n for n in found if not all(x in materials for x in scene([n]))]
    if strange: notes.append(should(f'{", ".join(sorted(strange)[:4])} in the file looks different from the scene and is no material of it', 'Open the file in the target and look'))
    seen_where = {}
    for n, places in found.items():                             # every place where it differs is said
        for x in scene([n]): seen_where.setdefault(x, []).extend(places)
    looked = set(scene(looked)) - set(scene(why)); missed = {x: w for n, w in why.items() for x in scene([n])}
    for name, m in materials.items():
        if leaving.drawn(m) is not None or _missing(m): continue
        procedural, lost, how = _doubts(m, baking)
        seen = ''
        if name in seen_where:
            where, mean, share = max(seen_where[name], key=lambda v: v[1])
            also = ', '.join(sorted({v[0] for v in seen_where[name]} - {where})[:4])
            seen = f' (rendered from the file, {where} differs from the scene by {mean:.2f} of full white on average, {share:.0%} of it clearly{"; also " + also if also else ""})'
            if name in baked: notes.append(must(f'{name} was baked and still does not look as it does in the scene{seen}', 'Bake larger (size=), or look at a pattern that modifiers stretch')); continue
        elif name in baked: continue
        elif name in looked and not _placed(m):                  # seen in both: what shows little is still not in the file
            if lost: notes.append(note(f'{name}: {", ".join(lost[:3])} is on the way to the surface and in no file; seen side by side it made no clear difference'))
            continue
        if procedural: notes.append(must(f'{name} is built from procedural nodes ({", ".join(procedural[:3])}), which no file holds: it arrives without them{seen}', how))
        elif lost: notes.append(must(f'{name}: {", ".join(lost[:3])} on the way to the surface is in no file: it arrives without it{seen}', how))
        elif seen: notes.append(must(f'{name} does not arrive as it looks{seen}', how + ', or keep to what travels (see the skill); where the mesh has custom normals, its shading may be the cause'))
    names = set(scene(used))
    for reason in dict.fromkeys(missed.values()):
        which = sorted(n for n, w in missed.items() if w == reason and n in names and n not in seen_where)
        if which: notes.append(should(f'{", ".join(which[:5])} was not compared with the scene by looking: {reason}', 'Open the file in the target and look'))


# ------------------------------------------------------------------ reading the file back
def _matrix(n):
    if 'matrix' in n: return Matrix([n['matrix'][i::4] for i in range(4)])
    q = n.get('rotation', [0, 0, 0, 1])
    from mathutils import Quaternion
    return Matrix.LocRotScale(Vector(n.get('translation', [0, 0, 0])), Quaternion((q[3], q[0], q[1], q[2])), Vector(n.get('scale', [1, 1, 1])))


def _picture_size(b):
    """(width, height) of a PNG, JPEG or WebP, read from its first bytes; None when it is none of them."""
    if b[:8] == b'\x89PNG\r\n\x1a\n': return struct.unpack('>II', b[16:24])
    if b[:2] == b'\xff\xd8':
        at = 2
        while at + 9 < len(b):
            if b[at] != 0xff: at += 1; continue
            kind = b[at + 1]
            if 0xc0 <= kind <= 0xcf and kind not in (0xc4, 0xc8, 0xcc): return struct.unpack('>HH', b[at + 5:at + 9])[::-1]
            at += 2 + struct.unpack('>H', b[at + 2:at + 4])[0]
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        if b[12:16] == b'VP8X': return (int.from_bytes(b[24:27], 'little') + 1, int.from_bytes(b[27:30], 'little') + 1)
        if b[12:16] == b'VP8L': v = int.from_bytes(b[21:25], 'little'); return ((v & 0x3fff) + 1, (v >> 14 & 0x3fff) + 1)
        if b[12:16] == b'VP8 ': return (struct.unpack('<H', b[26:28])[0] & 0x3fff, struct.unpack('<H', b[28:30])[0] & 0x3fff)
    return None


FBX_FOOT = bytes.fromhex('f85a8c6adef5d97eece90ce3758f290b')          # the last bytes of every whole binary FBX
WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
BYTES = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}


def _beside(path, uri):
    from urllib.parse import unquote
    return os.path.join(os.path.dirname(os.path.abspath(path)), unquote(uri))


def _broken(path):
    """Why the file is not whole, by what the file itself declares, as a list of sentences; empty when it is."""
    ending = os.path.splitext(path)[1].lower()
    with open(path, 'rb') as f: data = f.read()
    if not data: return ['the file is empty']
    if ending == '.fbx':
        if data[:18] == b'Kaydara FBX Binary' and data[-16:] != FBX_FOOT: return ['the file is cut off: the end that every binary FBX has is not there']
        return []
    if ending == '.usda':
        if b'\x00' in data: return ['the file is broken: it holds empty bytes']
        text = re.sub(r'"(?:\\.|[^"\\\n])*"|@[^@\n]*@|#[^\n]*', '', data.decode('utf-8', 'replace')); open_ = []
        for c in re.findall(r'[{}()\[\]]', text):
            if c in '{([': open_.append(c)
            elif not open_ or '{([\x00'['})]'.index(c)] != open_.pop(): return ['the file is broken: its brackets do not match']
        return ['the file is cut off: it opens more brackets than it closes'] if open_ else []
    try:
        blob = None
        if data[:4] == b'glTF':
            length = struct.unpack('<I', data[8:12])[0]
            if length != len(data): return [f'the file is cut off or added to: it says it is {length} bytes long and is {len(data)}']
            n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n]); blob = data[28 + n:]
        else: doc = json.loads(data)
        buffers, views, said = doc.get('buffers', []), doc.get('bufferViews', []), []
        for i, b in enumerate(buffers):
            uri = b.get('uri')
            if uri is None:
                if blob is None or len(blob) < b['byteLength']: said.append('the data inside the file is shorter than the file says')
            elif not uri.startswith('data:'):
                q = _beside(path, uri)
                if not os.path.isfile(q): said.append(f'{uri}, which holds the shapes, is not beside the file')
                elif os.path.getsize(q) != b['byteLength']: said.append(f'{uri} is {os.path.getsize(q)} bytes and the file says {b["byteLength"]}: the two are from different exports, or one is cut off')
        for v in views:
            if v.get('byteOffset', 0) + v['byteLength'] > buffers[v['buffer']]['byteLength']: said.append('a part of the data reaches past the end of its buffer')
        for a in doc.get('accessors', []):
            if 'bufferView' in a and not a.get('sparse'):
                v = views[a['bufferView']]; one = WIDE[a['type']] * BYTES[a['componentType']]
                if a['count'] and a.get('byteOffset', 0) + (a['count'] - 1) * (v.get('byteStride') or one) + one > v['byteLength']: said.append('a list of values is longer than the data it lies in')
        for m in doc.get('meshes', []):
            for q in m['primitives']: [doc['accessors'][i] for i in [*q['attributes'].values(), *([q['indices']] if 'indices' in q else [])]]
        for node in doc.get('nodes', []): [doc['nodes'][c] for c in node.get('children', [])]; 'mesh' in node and doc['meshes'][node['mesh']]
        return list(dict.fromkeys(said))
    except (ValueError, KeyError, IndexError, TypeError, struct.error) as e:
        return [f'the file cannot be read as glTF: it is cut off or not what its ending says ({type(e).__name__})']


def _points(doc, blob, path, i):
    """The points of a position accessor as an array, or None when they are not stored plain."""
    a = doc['accessors'][i]
    if 'bufferView' not in a or a.get('sparse') or a.get('componentType') != 5126 or a.get('type') != 'VEC3': return None
    v = doc['bufferViews'][a['bufferView']]
    if v.get('extensions'): return None
    uri = doc['buffers'][v.get('buffer', 0)].get('uri')
    if uri is None: data = blob
    elif uri.startswith('data:'): return None
    else:
        with open(_beside(path, uri), 'rb') as f: data = f.read()
    at, step = v.get('byteOffset', 0) + a.get('byteOffset', 0), v.get('byteStride') or 12
    raw = np.frombuffer(data, np.uint8, count=(a['count'] - 1) * step + 12, offset=at)
    return raw[(np.arange(a['count'])[:, None] * step + np.arange(12))].copy().view('<f4').reshape(-1, 3).astype(np.float64)


def _read_gltf(path, white=(), held=()):
    with open(path, 'rb') as f: data = f.read()
    blob = b''
    if data[:4] == b'glTF':
        n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n]); blob = data[28 + n:]
    else: doc = json.loads(data)
    r = rig_check.gltf_report(path, held, rigged=bool(doc.get('skins')), white=white)          # the same read-back that motion.export_gltf uses
    nodes, meshes, acc, views = doc.get('nodes', []), doc.get('meshes', []), doc.get('accessors', []), doc.get('bufferViews', [])
    users, found = {}, {}
    for n in nodes:
        if 'mesh' in n: users[n['mesh']] = users.get(n['mesh'], 0) + 1
    scaled, triangles, corners = {}, 0, []
    joints = {j for s in doc.get('skins', []) for j in s.get('joints', [])}
    def walk(i, M):
        nonlocal triangles
        n = nodes[i]; M = M @ _matrix(n); s = n.get('scale', [1, 1, 1])
        if 'matrix' in n: s = list(_matrix(n).to_scale()) if _matrix(n).determinant() > 0 else [-1, -1, -1]
        shared = 'mesh' in n and users[n['mesh']] > 1 and min(s) > 0 and max(s) - min(s) < 1e-3
        if i not in joints and 'skin' not in n and any(abs(x - 1) > 1e-3 for x in s) and not shared: scaled[n.get('name', f'node {i}')] = tuple(round(x, 4) for x in s)
        if 'mesh' in n:
            copies = 1; inst = n.get('extensions', {}).get('EXT_mesh_gpu_instancing')
            if inst:
                copies = acc[next(iter(inst['attributes'].values()))]['count']
            for p in meshes[n['mesh']].get('primitives', []):
                at = p['attributes']['POSITION']; a = acc[at]
                count = acc[p['indices']]['count'] if 'indices' in p else a['count']
                triangles += copies * {4: count // 3, 5: max(count - 2, 0), 6: max(count - 2, 0)}.get(p.get('mode', 4), 0)
                if at not in found:
                    own = _points(doc, blob, path, at); lo, hi = a.get('min'), a.get('max')
                    # compressed points cannot be read here: the corners of their box stand in for them
                    found[at] = own if own is not None else np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) if lo else None
                if found[at] is None: continue
                for T in ([Matrix()] if not inst else _instances(doc, blob, inst['attributes'], copies)):
                    W = np.array(M @ T); pts = found[at] @ W[:3, :3].T + W[:3, 3]; corners.extend((Vector(pts.min(0)), Vector(pts.max(0))))
        for c in n.get('children', []): walk(c, M)
    for i in (doc.get('scenes') or [{}])[doc.get('scene', 0)].get('nodes', []): walk(i, Matrix())
    size = [max(p[k] for p in corners) - min(p[k] for p in corners) for k in (0, 2, 1)] if corners else [0.0, 0.0, 0.0]   # the file is Y up
    pictures = {}
    for k, im in enumerate(doc.get('images', [])):
        name = im.get('name', f'picture {k}')
        if 'bufferView' in im: v = views[im['bufferView']]; pictures[name] = _picture_size(blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        elif 'uri' in im and not im['uri'].startswith('data:'):
            from urllib.parse import unquote
            p = os.path.join(os.path.dirname(os.path.abspath(path)), unquote(im['uri']))
            if os.path.isfile(p):
                with open(p, 'rb') as f: pictures[name] = _picture_size(f.read(65536))
            else: pictures[name] = None; r['notes'].append(must(f'the picture {im["uri"]} is named and is not beside the file', 'Send the pictures with it, or write a .glb'))
    megabytes = len(data)
    if data[:4] != b'glTF':
        for x in doc.get('buffers', []) + doc.get('images', []):
            if 'uri' in x and not x['uri'].startswith('data:'):
                from urllib.parse import unquote
                p = os.path.join(os.path.dirname(os.path.abspath(path)), unquote(x['uri'])); megabytes += os.path.getsize(p) if os.path.isfile(p) else 0
    used = {p.get('material') for m in meshes for p in m.get('primitives', [])}
    if None in used: r['notes'].append(should('a part of a mesh has no material: it arrives as the reader\'s default', 'Give every face a material'))
    keyed = sum(len(m['primitives'][0].get('targets', [])) for m in meshes if m.get('primitives'))
    return dict(r, shape_keys=keyed, triangles=triangles, size=size, megabytes=megabytes / 1e6, pictures=pictures, scaled=scaled,
                clips=list(r['animations']), light_count=sum('KHR_lights_punctual' in n.get('extensions', {}) for n in nodes),
                used=list(doc.get('extensionsUsed', [])))


def _instances(doc, blob, attributes, count):
    """The transforms of EXT_mesh_gpu_instancing, as far as they are stored plain in this file."""
    from mathutils import Quaternion
    def read(key, wide, missing):
        if key not in attributes: return [missing] * count
        a = doc['accessors'][attributes[key]]; v = doc['bufferViews'][a['bufferView']]
        if a.get('componentType') != 5126 or v.get('buffer', 0) != 0 or v.get('extensions') or not blob: return [missing] * count
        at, step = v.get('byteOffset', 0) + a.get('byteOffset', 0), v.get('byteStride') or 4 * wide
        return [struct.unpack_from(f'<{wide}f', blob, at + i * step) for i in range(count)]
    T, R, S = read('TRANSLATION', 3, (0, 0, 0)), read('ROTATION', 4, (0, 0, 0, 1)), read('SCALE', 3, (1, 1, 1))
    return [Matrix.LocRotScale(Vector(t), Quaternion((q[3], q[0], q[1], q[2])), Vector(s)) for t, q, s in zip(T, R, S)]


def _read_fbx(path, white=(), held=()):
    r = rig_check.fbx_report(path, held)
    from io_scene_fbx import parse_fbx
    root, _ = parse_fbx.parse(path)
    def kids(e, name): return [c for c in e.elems if c.id == name]
    def name(e): return e.props[1].split(b'\x00')[0].decode('utf-8', 'replace')
    def props(e): return {q.props[0].decode(): q.props[4:] for p in kids(e, b'Properties70') for q in p.elems}
    objs = {e.props[0]: e for o in kids(root, b'Objects') for e in o.elems}
    parent, geometry, textured = {}, {}, set()
    for con in kids(root, b'Connections'):
        for c in con.elems:
            a, b = c.props[1], c.props[2]
            if a in objs and objs[a].id == b'Model': parent[a] = b
            elif a in objs and objs[a].id == b'Geometry': geometry.setdefault(b, []).append(a)
            elif a in objs and objs[a].id == b'Texture' and b in objs: textured.add(b)
    def local(e):
        from mathutils import Euler
        p = props(e)
        def turn(key): return Euler([math.radians(x) for x in p.get(key, [0, 0, 0])[:3]], 'XYZ').to_matrix().to_4x4()
        S = Matrix.Diagonal((*p.get('Lcl Scaling', [1, 1, 1])[:3], 1))
        return Matrix.Translation(p.get('Lcl Translation', [0, 0, 0])[:3]) @ turn('PreRotation') @ turn('Lcl Rotation') @ S
    def world(i): return world(parent[i]) @ local(objs[i]) if parent.get(i) in objs else local(objs[i])
    settings = props(kids(root, b'GlobalSettings')[0]); metres = settings.get('UnitScaleFactor', [1.0])[0] / 100
    order = [settings.get(k, [d])[0] for k, d in (('CoordAxis', 0), ('FrontAxis', 2), ('UpAxis', 1))]
    corners, triangles, lights = [], 0, 0
    for i, e in objs.items():
        if e.id == b'Model' and len(e.props) > 2 and e.props[2] == b'Light': lights += 1
        if e.id != b'Model': continue
        M = world(i)
        for g in geometry.get(i, []):
            vert = kids(objs[g], b'Vertices'); index = kids(objs[g], b'PolygonVertexIndex')
            if not vert or not index: continue
            v = vert[0].props[0]
            used = sorted({x if x >= 0 else -x - 1 for x in index[0].props[0]})          # a stray point is no part of the size
            pts = [M @ Vector(v[k * 3:k * 3 + 3]) for k in used]
            if pts: corners += [Vector([min(p[k] for p in pts) for k in range(3)]), Vector([max(p[k] for p in pts) for k in range(3)])]
            n = 0
            for x in index[0].props[0]:
                n += 1
                if x < 0: triangles += n - 2; n = 0
    size = [(max(p[k] for p in corners) - min(p[k] for p in corners)) * metres for k in order] if corners else [0.0, 0.0, 0.0]
    materials, grey = {}, []
    for i, e in objs.items():
        if e.id != b'Material': continue
        c = props(e).get('DiffuseColor', [0.8, 0.8, 0.8])
        materials[name(e)] = 'pictures' if i in textured else 'colour'
        if i not in textured and name(e) not in white and all(abs(x - .8) < 1e-4 for x in c[:3]): materials[name(e)] = 'grey'; grey.append(name(e))
    pictures = {}
    for e in objs.values():
        if e.id == b'Video':
            c = kids(e, b'Content'); b = c[0].props[0] if c and c[0].props and isinstance(c[0].props[0], bytes) else b''
            pictures[name(e)] = _picture_size(b) if b else None
    if grey: r['notes'].append(should(f'{", ".join(grey[:4])} arrives as plain grey with no picture: a material built from procedural nodes looks like this in an FBX', 'Bake it (bake="folder") unless grey was meant'))
    scaled = dict(r['scaled'])
    return dict(r, materials=materials, triangles=triangles, size=size, megabytes=os.path.getsize(path) / 1e6, pictures=pictures, scaled=scaled,
                clips=[a.split('|')[-1] for a in r['animations']], light_count=lights, required=[], used=[], lights=[])


def _read_usda(path):
    """A .usda that Blender wrote, read as text: enough of the format for units, sizes, triangles, materials and lights."""
    with open(path, encoding='utf-8') as f: text = f.read()
    if not text.startswith('#usda'): raise ValueError(f'{os.path.basename(path)} is not a text USD: write .usda to have it read back')
    notes = []
    stack = [dict(kind='root', name='', attrs={}, M=Matrix())]; prims = []; pending = None; parens = 0
    for line in text.split('\n'):
        bare = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
        m = re.match(r'\s*def\s+(\w+)\s+"([^"]*)"', line)
        if m and not parens: pending = dict(kind=m[1], name=m[2], attrs={}, M=None)
        if not parens and pending is None:
            a = re.match(r'\s*(?:custom\s+)?(?:uniform\s+)?[\w\[\]]+\s+([\w:]+(?:\.connect)?)\s*=\s*(.*)$', line)
            if a: stack[-1]['attrs'][a[1]] = a[2]
        for ch in bare:
            if ch == '(': parens += 1
            elif ch == ')': parens -= 1
            elif ch == '{' and not parens:
                frame = pending or dict(kind=None, name='', attrs=stack[-1]['attrs'], M=None)
                if pending: prims.append((pending, list(stack))); pending = None
                stack.append(frame)
            elif ch == '}' and not parens and len(stack) > 1: stack.pop()
    head = text[:text.find('\ndef ')] if '\ndef ' in text else text
    m = re.search(r'metersPerUnit\s*=\s*([\d.eE+-]+)', head); unit = float(m[1]) if m else 0.01
    m = re.search(r'upAxis\s*=\s*"(\w)"', head); up = m[1] if m else 'Y'
    def nums(s): return [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', s)]
    def local(p):
        from mathutils import Euler, Quaternion
        a = p['attrs']; M = Matrix()
        for op in re.findall(r'"(xformOp:[\w:]+)"', a.get('xformOpOrder', '')):
            v = nums(a.get(op, ''))
            if op.startswith('xformOp:translate'): M = M @ Matrix.Translation(v)
            elif op.startswith('xformOp:rotateXYZ'): M = M @ Euler([math.radians(x) for x in v], 'XYZ').to_matrix().to_4x4()
            elif op.startswith('xformOp:scale'): M = M @ Matrix.Diagonal((*v, 1))
            elif op.startswith('xformOp:orient'): M = M @ Quaternion(v).to_matrix().to_4x4()
            elif op.startswith('xformOp:transform'): M = M @ Matrix([v[i::4] for i in range(4)])
        return M
    corners, triangles, lights, scaled, materials, pictures, unmeasured = [], 0, 0, {}, {}, {}, set()
    for p, above in prims:
        M = Matrix()
        for x in [*above[1:], p]:
            if x['kind']: M = M @ local(x)
        if p['kind'] == 'Mesh':
            counts = nums(p['attrs'].get('faceVertexCounts', '')); triangles += int(sum(counts) - 2 * len(counts))
            pts = nums(p['attrs'].get('points', ''))
            if pts:                                              # the points themselves, turned: the box around them would be too large
                W = np.array(M); q = np.array(pts[:len(pts) // 3 * 3]).reshape(-1, 3)
                used = [int(i) for i in nums(p['attrs'].get('faceVertexIndices', '')) if int(i) < len(q)]
                if used: q = q[sorted(set(used))]                # a stray point is no part of the size
                q = q @ W[:3, :3].T + W[:3, 3]
                corners += [Vector(q.min(0)), Vector(q.max(0))]
            e = [] if pts else nums(p['attrs'].get('extent', ''))
            if len(e) == 6: corners += [M @ Vector((x, y, z)) for x in (e[0], e[3]) for y in (e[1], e[4]) for z in (e[2], e[5])]
        if p['kind'] in ('Cube', 'Sphere', 'Cylinder', 'Cone', 'Capsule', 'Points', 'BasisCurves', 'PointInstancer'): unmeasured.add(p['kind'])
        s = nums(p['attrs'].get('xformOp:scale', ''))
        if s and any(abs(x - 1) > 1e-3 for x in s): scaled[p['name']] = tuple(s)
        if p['kind'].endswith('Light') and p['kind'] != 'DomeLight': lights += 1
        if p['kind'] == 'Shader':
            owner = next((x['name'] for x in reversed(above) if x['kind'] == 'Material'), None)
            if 'UsdPreviewSurface' in p['attrs'].get('info:id', ''):
                c = p['attrs'].get('inputs:diffuseColor')
                materials[owner] = 'pictures' if 'inputs:diffuseColor.connect' in p['attrs'] else 'colour' if c else 'blank'
            f = p['attrs'].get('inputs:file')
            if f:
                rel = f.strip().split('@')[1] if '@' in f else ''
                full = os.path.join(os.path.dirname(os.path.abspath(path)), rel)
                if os.path.isfile(full):
                    with open(full, 'rb') as fh: pictures[os.path.basename(rel)] = _picture_size(fh.read(65536))
                else: pictures[os.path.basename(rel)] = None; notes.append(must(f'the picture {rel} is named and is not beside the file', 'Send the textures folder with it'))
    if re.search(r'(references|payload|subLayers)\s*=', text): unmeasured.add('a reference to another file')
    if unmeasured: notes.append(should(f'{", ".join(sorted(unmeasured))} is not measured here: the size and triangle count leave it out', 'Open the file in a USD viewer to check it'))
    order = (0, 2, 1) if up == 'Y' else (0, 1, 2)
    size = [(max(p[k] for p in corners) - min(p[k] for p in corners)) * unit for k in order] if corners else [0.0, 0.0, 0.0]
    blank = [k for k, v in materials.items() if v == 'blank']
    if blank: notes.append(must(f'{", ".join(blank[:4])} has no colour and no picture in the file', 'Bake it (bake="folder")'))
    megabytes = (os.path.getsize(path) + sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(os.path.join(os.path.dirname(os.path.abspath(path)), 'textures')) for f in fs if f in pictures)) / 1e6
    return dict(materials=materials, triangles=triangles, size=size, megabytes=megabytes, pictures=pictures, scaled=scaled, clips=[], light_count=lights, shape_keys=0,
                required=[], used=[], lights=[], notes=notes, sockets={}, properties={}, events={})


def _unreadable(r): return 'sockets' not in r


def _unread(path, target, broken, quiet):
    notes = finding.about([must(f'{os.path.basename(path)}: {x}', 'Write the file again, and send all of it') for x in broken[:4]], os.path.basename(path), 'export.report')
    if not quiet: finding.show(notes, '  ')
    return dict(path=path, target=target, triangles=0, size=[0.0, 0.0, 0.0], materials={}, pictures={}, scaled={}, clips=[], light_count=0, shape_keys=0, required=[], used=[], lights=[],
                look=None, megabytes=os.path.getsize(path) / 1e6, notes=notes)


def report(path, target=None, scope='prop', clips=(), lights=0, size=None, budget=None, quiet=True, white=(), shapes=0, held=()):
    """Read a written file and say what is really in it: {'triangles', 'size' [x, y, z] in metres with Blender's axes (Z up), 'materials'
    {name: how it arrives}, 'pictures' {name: (width, height)}, 'scaled' {node: scale left on it}, 'clips', 'light_count', 'required',
    'sockets' {name: the node it hangs on}, 'properties' {node: values}, 'events' {clip: [(name, seconds)]} from <name>.events.json,
    'megabytes', 'notes'}. target and scope ('prop' or 'scene') choose the budget. What you expect may be given, and is checked: clips (names
    that must be in it), lights (how many), size (metres, as three numbers or the longest side). budget: (triangles, picture side, megabytes)."""
    if not os.path.isfile(path): raise FileNotFoundError(path)
    target = _target(path, target); preset = PRESETS[target]; ending = os.path.splitext(path)[1].lower()
    if scope not in ('prop', 'scene'): raise ValueError(f'scope is "prop" or "scene", not {scope!r}')
    broken = _broken(path)
    if broken: return _unread(path, target, broken, quiet)
    try: r = _read_gltf(path, white, held) if ending in ('.glb', '.gltf') else _read_fbx(path, white, held) if ending == '.fbx' else _read_usda(path)
    except (ValueError, KeyError, IndexError, TypeError, struct.error, zlib.error, UnicodeError, EOFError, AssertionError, SyntaxError) as e:
        broken = [f'the file cannot be read: it is damaged ({type(e).__name__})']
        return _unread(path, target, broken, quiet)
    if target in READS_LIGHTS and r['required'] == ['KHR_lights_punctual']: r['notes'] = [n for n in r['notes'] if not n.startswith('the file requires KHR_lights_punctual')]
    N = []
    for name, s in list(r['scaled'].items())[:6]:
        N.append(must(f'{name} has a scale of {", ".join(f"{x:.3g}" for x in s)} on its node: an unapplied scale, which an engine reads into sizes and physics', 'Apply it before the export (export.prop and export.scene do)'))
    longest = max(r['size'])
    if longest and (longest > (100 if scope == 'prop' else 5000) or longest < .005):
        N.append(should(f'the longest side is {longest:.4g} m: that is hardly in metres', 'Check the size in Blender; a file drawn in centimetres or millimetres needs scaling by 0.01 or 0.001'))
    if size is not None:
        want = [size] * 3 if isinstance(size, (int, float)) else list(size); got = [longest] * 3 if isinstance(size, (int, float)) else r['size']
        if any(abs(a - b) > max(.01 * max(want), 1e-4) for a, b in zip(got, want)):
            N.append(must(f'the file measures {" x ".join(f"{x:.3g}" for x in r["size"])} m and should measure {" x ".join(f"{x:.3g}" for x in want)} m', 'Check the scale of the objects and what was hidden from the render'))
    gone = [c for c in clips if c not in r['clips']]
    if gone: N.append(must(f'the clip {", ".join(gone[:4])} is not in the file (it holds {", ".join(r["clips"][:4]) or "none"})', 'Check that it is the current action of its object, or on a track'))
    if r['shape_keys'] < shapes: N.append(must(f'{shapes} shape keys were to be written and {r["shape_keys"]} are in the file: the others were dropped', 'Apply or take off the modifiers of that thing'))
    if r['light_count'] < lights: N.append(must(f'{lights} lights were to be written and {r["light_count"]} are in the file: the others were dropped', 'Use sun, point or spot lights, and a format that holds them'))
    cannot = [e for e in r['required'] if e in preset['unread']]
    if cannot: N.append(must(f'the file requires {", ".join(cannot)}, which {target} does not read: it refuses the file', 'Export without that compression or format'))
    optional = [e for e in r['used'] if e in preset['unread'] and e not in r['required']]
    if optional: N.append(note(f'{target} does not read {", ".join(optional)}: the file loads and that part is missing'))
    most, side, mb = budget or preset[scope]
    if r['triangles'] > most: N.append(should(f'{r["triangles"]:,} triangles, over the {most:,} set for a {scope} on {target}', 'Lower the render subdivision, thin the scatter, or give budget='))
    big = [f'{k} ({v[0]} x {v[1]})' for k, v in r['pictures'].items() if v and max(v) > side]
    if big: N.append(should(f'the picture {", ".join(big[:4])} is larger than {side}', 'Bake or save it smaller, or give budget='))
    if r['megabytes'] > mb: N.append(should(f'{r["megabytes"]:.1f} MB, over the {mb} MB set for a {scope} on {target}', 'Smaller pictures weigh the most; then fewer triangles'))
    r['look'] = None
    if ending in ('.glb', '.gltf') and os.path.isfile(look.beside(path)):
        r['look'] = look.beside(path); N += look.report(r['look'], glb=path)['notes']
    r['notes'] = finding.about(r['notes'] + N, os.path.basename(path), 'export.report'); r['path'] = path; r['target'] = target
    if not quiet: finding.show(r['notes'], '  ')
    return r


if __name__ == '__main__':
    # blender -b -P export.py -- file.glb [target]      reads that file
    # blender -b scene.blend -P export.py               writes the open scene to a throwaway .glb and reports what a hand-over would lose
    rest = finding.arguments()[0]
    def trial():
        with tempfile.TemporaryDirectory() as d: return scene(os.path.join(d, 'scene.glb'))['notes']
    finding.command((lambda: report(rest[0], rest[1] if len(rest) > 1 else None, quiet=False)['notes']) if rest else trial)
