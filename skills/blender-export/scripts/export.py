"""Hand a prop or a whole scene to another program: a file that holds what the render shows, and a report that reads that file back.

    import export
    r = export.prop(crate, 'out/crate.glb', bake='out/textures')     # one object and its children, its origin at the file's origin
    r = export.scene('out/yard.glb', target='godot')                 # everything a render would show, where it stands
    r = export.report('out/yard.glb', target='bevy')                 # any .glb, .gltf, .fbx or .usda: what is really in it

What is written is a stand-in of each thing, made from the evaluated scene and thrown away afterwards: modifiers at their render level, a
scatter or a collection instance as real nodes that share one mesh, scale in the points and not on the node, nothing that is hidden from the
render. The scene is left as it was, also when the export fails. Things that move (keys, drivers, constraints, a rig, shape keys) and what is
parented with them go out as they are; a character is written by motion.export_gltf or motion.export_fbx (blender-character-animation).
The levels of detail that issue 48 also named are a job of their own and are not made here.
"""
import contextlib, importlib, json, math, os, re, struct, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'export.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == '__main__': sys.path.insert(0, HERE)        # blender -P does not look beside the script
import finding, leaving, look, rig_check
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
    """The objects a render of this view layer would show: not hidden from the render, and in a collection that renders."""
    out = set()
    def walk(layer, off):
        off = off or layer.exclude or layer.collection.hide_render
        if not off: out.update(o for o in layer.collection.objects if not o.hide_render)
        for c in layer.children: walk(c, off)
    walk(bpy.context.view_layer.layer_collection, False)
    return out


def _moves(o):
    """Why an object cannot be replaced by a still copy, or None."""
    ad = o.animation_data
    if o.type == 'ARMATURE': return 'a rig'
    if any(m.type == 'ARMATURE' and m.object for m in o.modifiers): return 'skinned to a rig'
    if ad and (ad.action or ad.drivers or ad.nla_tracks): return 'animated'
    own = getattr(o.data, 'animation_data', None) if o.type in SOLID else None
    if own and (own.action or own.drivers or own.nla_tracks): return 'animated'
    if o.constraints: return 'moved by a constraint'
    if o.type == 'MESH' and o.data.shape_keys: return 'has shape keys'
    if o.rigid_body: return 'moved by physics'
    return None


def _root(o):
    while o.parent: o = o.parent
    return o


def _clips(objects):
    """The clips the file should list: the current action and the tracks of each thing that goes out as it is."""
    out = []
    for o in objects:
        for owner in (o, o.data.shape_keys if o.type == 'MESH' else None):
            ad = owner.animation_data if owner else None
            if not ad: continue
            if ad.action: out.append(ad.action.name)
            out += [s.action.name for t in ad.nla_tracks for s in t.strips if s.action]
    return list(dict.fromkeys(out))


@contextlib.contextmanager
def _untouched():
    """Whatever is done inside, the scene is afterwards as it was: names, selection, active object, frame, visibility, modifier levels,
    the unit setting, and nothing new left in the file."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    if vl.objects.active and vl.objects.active.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    kinds = ('objects', 'meshes', 'materials', 'images', 'lights', 'cameras', 'collections', 'node_groups', 'worlds', 'actions')
    old = {k: {x.session_uid for x in getattr(bpy.data, k)} for k in kinds}
    chosen, active, frame = [o for o in vl.objects if o.select_get()], vl.objects.active, (sc.frame_current, sc.frame_subframe)
    seen = [(o, o.hide_viewport) for o in sc.objects]; eyes = [(o, o.hide_get()) for o in vl.objects]; pickable = [(o, o.hide_select) for o in sc.objects]
    shut = []
    def walk(layer):
        shut.append((layer, layer.hide_viewport, layer.collection.hide_viewport, layer.collection.hide_select))
        for c in layer.children: walk(c)
    walk(vl.layer_collection)
    mods = [(m, m.show_viewport, getattr(m, 'levels', None)) for o in bpy.data.objects for m in o.modifiers]
    unit, simpler = sc.unit_settings.scale_length, sc.render.simplify_subdivision; renamed = []
    try: yield renamed
    finally:
        for k in kinds:
            new = [x for x in getattr(bpy.data, k) if x.session_uid not in old[k]]
            if new: bpy.data.batch_remove(new)
        for thing, name in reversed(renamed): thing.name = name
        for m, seen_, n in mods:
            m.show_viewport = seen_
            if m.type in ('SUBSURF', 'MULTIRES'): m.levels = n
        sc.unit_settings.scale_length, sc.render.simplify_subdivision = unit, simpler
        for layer, a, b, c in shut: layer.hide_viewport, layer.collection.hide_viewport, layer.collection.hide_select = a, b, c
        for o, h in seen: o.hide_viewport = h
        for o, h in pickable: o.hide_select = h
        for o, h in eyes: o.hide_set(h)
        sc.frame_set(frame[0], subframe=frame[1])
        vl.update()
        for o in vl.objects: o.select_set(o in chosen)
        vl.objects.active = active


def _show(objects):
    """For the time of the export: everything that goes out can be evaluated and selected."""
    for layer in [bpy.context.view_layer.layer_collection]:
        stack = [layer]
        while stack:
            x = stack.pop(); stack += list(x.children)
            if not x.exclude and not x.collection.hide_render: x.hide_viewport = x.collection.hide_viewport = x.collection.hide_select = False
    for o in objects:
        o.hide_viewport = o.hide_select = False; o.hide_set(False)
    # the evaluated scene is the viewport's: give it what the render uses, also on the sources of instances, which may be outside the scene
    for o in bpy.data.objects:
        for m in o.modifiers:
            m.show_viewport = m.show_render
            if m.type in ('SUBSURF', 'MULTIRES'): m.levels = m.render_levels
    r = bpy.context.scene.render
    if r.use_simplify: r.simplify_subdivision = r.simplify_subdivision_render
    bpy.context.view_layer.update()


def _free(thing, renamed):
    """Give a name up for the time of the export, so that the stand-in can carry it."""
    if thing.library: return
    renamed.append((thing, thing.name)); thing.name = f'{thing.name[:200]} (kept aside)'


def _gather(still, dg):
    """Read the evaluated scene once: a row for each stand-in to be made. Meshes are made here, while the depsgraph holds them."""
    rows, meshes, names = [], {}, {}
    owners = {o.as_pointer(): o.name for o in still}
    for inst in dg.object_instances:
        top = (inst.parent if inst.is_instance else inst.object).original
        if top.as_pointer() not in owners: continue
        o = inst.object; M = inst.matrix_world.copy()
        row = dict(owner=owners[top.as_pointer()], matrix=M, instance=inst.is_instance, mesh=None, source=o.original if not inst.is_instance else None)
        # geometry that nodes instance arrives as a passing object that answers to the instancer's name: only its own data is the geometry
        passing = inst.is_instance and o.original == top
        if o.type in SOLID:
            if passing and not isinstance(o.data, bpy.types.Mesh): continue
            slots = tuple(m.original if m else None for m in o.data.materials) if passing else tuple(s.material.original if s.material else None for s in o.material_slots)
            key = (o.data.as_pointer() if o.data else o.original.as_pointer(), tuple(m.as_pointer() if m else 0 for m in slots))
            if key not in meshes:
                me = o.data.copy() if passing else bpy.data.meshes.new_from_object(o, preserve_all_data_layers=True, depsgraph=dg)
                for i, m in enumerate(slots):
                    if i < len(me.materials): me.materials[i] = m
                    else: me.materials.append(m)
                meshes[key] = me; names[key] = (o.data.name if o.data else o.name)
            if len(meshes[key].polygons): row['mesh'] = key
            elif inst.is_instance: continue
            row['name'] = 'copy' if passing else o.name
        elif inst.is_instance: continue                         # a light or an empty inside an instance: named below
        rows.append(row)
    return rows, meshes, names


def _light(data, gltf):
    """A copy of a light that the file can hold, and what was changed, in words."""
    d = data.copy(); said = []
    colour = Vector(d.color)
    if d.use_temperature: colour = Vector(a * b for a, b in zip(colour, d.temperature_color)); d.use_temperature = False
    power = d.energy * 2 ** d.exposure; d.exposure = 0
    if d.type == 'AREA' and not d.normalize: power *= d.area_shape_area if hasattr(d, 'area_shape_area') else d.size * (d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size)
    peak = max(colour)
    if peak > 1: colour /= peak; power *= peak                  # glTF allows no light colour over 1: the strength takes it
    if gltf and d.type == 'AREA':
        name = d.name; bpy.data.lights.remove(d); d = bpy.data.lights.new(name, 'SPOT')
        d.spot_size, d.spot_blend = AREA_SPOT, 1.0; power *= 4       # straight ahead, a flat lamp gives four times what a point of the same watts does
        said.append('an area light, written as a wide spot of the same strength straight ahead: its shadows are sharper and its soft shine is gone')
    d.color = colour; d.energy = power
    return d, said


def _stand(chosen, renamed, notes, gltf, shift, factor, lights, collection, shared):
    """Make the stand-ins of the still objects."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    rows, meshes, meshnames = _gather(chosen, dg)
    copied = {m for r in rows if r['instance'] and r['mesh'] is not None for m in meshes[r['mesh']].materials if m}
    originals = {o.name: o for o in chosen}; parents = {o.name: o.parent.name if o.parent in chosen else None for o in chosen}
    data = {o.name: o.data for o in chosen}; props = {o.name: {k: o[k] for k in o.keys()} for o in chosen}; kinds = {o.name: o.type for o in chosen}
    for o in chosen: _free(o, renamed)
    for d in {o.data for o in chosen if o.type == 'MESH' and o.data not in shared}: _free(d, renamed)          # the stand-ins carry the mesh names too
    def frame(M, uniform):
        """The node a thing gets: where it is and how it is turned, and its size only when instances share a mesh."""
        loc, rot, scale = M.decompose()
        s = scale.x if uniform and M.to_3x3().determinant() > 0 and max(abs(x - scale.x) for x in scale) < 1e-4 * max(abs(scale.x), 1e-9) else 1.0
        return Matrix.LocRotScale((loc - shift) * factor, rot, (s, s, s))
    uses = {}
    for r in rows:
        if r['mesh'] is not None: uses[r['mesh']] = uses.get(r['mesh'], 0) + 1
    made, nodes, shaped, dropped_lights, count = [], {}, {}, [], {}
    def new(name, what):
        o = bpy.data.objects.new(name, what); collection.objects.link(o); made.append(o); return o
    for r in rows:                                               # the objects themselves first, so that their instances have a parent to hang on
        if r['instance']: continue
        name = r['owner']; kind = kinds[name]; src = originals[name]; M = r['matrix']
        node = frame(M, False); what = None
        if kind in SOLID and r['mesh'] is not None:
            what = _shaped(meshes, shaped, r['mesh'], node, M, shift, factor, meshnames[r['mesh']])
        elif kind == 'LIGHT':
            if lights == 'drop': dropped_lights.append(name); continue
            what, said = _light(data[name], gltf)
            notes += [should(f'{name} is {s}') for s in said]
        elif kind == 'CAMERA': what = data[name].copy()
        o = new(name, what); nodes[name] = (o, node)
        for k, v in props[name].items():
            try: o[k] = v
            except (TypeError, ValueError): pass
        if kind == 'EMPTY': o.empty_display_type = src.empty_display_type
    for r in rows:
        if not r['instance'] or r['mesh'] is None: continue
        owner = r['owner']; count[owner] = count.get(owner, 0) + 1
        node = frame(r['matrix'], uses[r['mesh']] > 1)
        what = _shaped(meshes, shaped, r['mesh'], node, r['matrix'], shift, factor, meshnames[r['mesh']])
        o = new(f'{owner}_{r["name"]}_{count[owner]:04d}_i', what); nodes[o.name] = (o, node); parents[o.name] = owner
    for name, (o, node) in nodes.items():
        p = parents.get(name)
        if p in nodes: o.parent = nodes[p][0]; o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = nodes[p][1].inverted() @ node
        else: o.matrix_basis = node
    if dropped_lights: notes.append(should(f'the light {", ".join(dropped_lights[:6])} is not in the file: lights="drop" was asked', 'Light the scene in the program that opens it'))
    return made, copied


def _shaped(meshes, shaped, key, node, world, shift, factor, name):
    """The mesh as this node has to hold it: size, shear and mirroring are in the points. Nodes that need the same points share one mesh."""
    loc, rot, scale = world.decompose(); s = node.to_scale().x
    L = rot.to_matrix().inverted() @ world.to_3x3() * (factor / s)
    want = (key, tuple(round(x, 4) for row in L for x in row))
    if want not in shaped:
        me = meshes[key].copy(); me.transform(L.to_4x4())
        if L.determinant() < 0: me.flip_normals()
        me.name = name; shaped[want] = me
    return shaped[want]


# ------------------------------------------------------------------ writing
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
        if abs(unit - 1) > 1e-6: notes.append(should('the outline widths in the look file are in Blender units, and the unit scale is not 1', 'Scale them by the unit scale in the engine'))
        try: look.write(everything, beside, glb=path, quiet=True, baked={o.name for o in baked})
        except (OSError, ValueError) as e:
            old = f'. The {os.path.basename(beside)} that is there is from before and describes another look: delete it' if os.path.isfile(beside) else ''
            notes.append(should(f'the look file was not written, so an engine has nothing to rebuild the cel look from: {e}{old}', 'Put that right and call toon.look(meshes, path)'))
    finally:
        for o in carriers: me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)


def _gltf(path, opts, apply_modifiers, compress, instancing):
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB' if path.lower().endswith('.glb') else 'GLTF_SEPARATE', use_selection=True,
                              export_apply=apply_modifiers, export_yup=True, export_extras=True, export_lights=opts['lights'], export_cameras=opts['cameras'],
                              export_import_convert_lighting_mode='SPEC', export_anim_slide_to_zero=True, export_anim_single_armature=False,
                              export_rest_position_armature=True, export_image_format='AUTO', export_draco_mesh_compression_enable=compress == 'draco',
                              export_gpu_instances=instancing, export_tangents=opts['tangents'])


def _fbx(path, opts, apply_modifiers, unreal, still):
    # unity and unreal: no node carries a scale. unity: nothing is turned either, when nothing moves. unreal: the numbers are centimetres.
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY', 'OTHER'} | ({'LIGHT'} if opts['lights'] else set()) | ({'CAMERA'} if opts['cameras'] else set()),
                             apply_scale_options='FBX_SCALE_NONE' if unreal else 'FBX_SCALE_UNITS', bake_space_transform=still and not unreal, use_mesh_modifiers=apply_modifiers,
                             use_triangles=True, mesh_smooth_type='FACE', use_custom_props=True, path_mode='COPY', embed_textures=True, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=True)


def _usd(path, opts):
    bpy.ops.wm.usd_export(filepath=path, selected_objects_only=True, convert_orientation=True, export_global_forward_selection='NEGATIVE_Z', export_global_up_selection='Y',
                          export_lights=opts['lights'], export_cameras=opts['cameras'], evaluation_mode='RENDER', export_textures_mode='NEW', overwrite_textures=True,
                          relative_paths=True, convert_world_material=False)


def prop(obj, path, target=None, bake=None, size=2048, lights='keep', compress=None, instancing=False, check=True, budget=None):
    """Write one object and everything parented to it, with the object's own origin at the file's origin.
    target: 'web', 'three', 'godot', 'bevy' (.glb, .gltf), 'unity', 'unreal' (.fbx), 'usd' (.usda); left out, it follows the ending.
    bake: a folder for pictures; materials that only Blender can read are baked into them (blender-textures). lights: 'keep' or 'drop'.
    compress: 'draco', where the target reads it. Returns report(path) with the notes of the export in front; the file is written either way."""
    objs = [obj, *obj.children_recursive]
    return _write(path, objs, _target(path, target), 'prop', obj, bake, size, lights, compress, instancing, check, budget)


def scene(path, target=None, bake=None, size=1024, lights='keep', compress=None, instancing=False, check=True, budget=None):
    """Write everything the render of this scene would show, where it stands, with its lights and cameras. Arguments as prop()."""
    return _write(path, list(bpy.context.scene.objects), _target(path, target), 'scene', None, bake, size, lights, compress, instancing, check, budget)


def _write(path, objs, target, scope, root, bake, size, lights, compress, instancing, check, budget):
    preset = PRESETS[target]; ending = os.path.splitext(path)[1].lower(); gltf = ending in ('.glb', '.gltf'); notes = []
    if lights not in ('keep', 'drop'): raise ValueError(f'lights is "keep" or "drop", not {lights!r}')
    if compress not in (None, 'draco'): raise ValueError(f'compress is None or "draco", not {compress!r}')
    if compress and not preset['draco']: raise ValueError(f'the target "{target}" does not read Draco: export without compress=')
    if instancing and not (gltf and preset['instancing']): raise ValueError(f'instancing writes EXT_mesh_gpu_instancing, which the target "{target}" does not take: leave it out')
    sc = bpy.context.scene; shown = _in_render(sc); vl = bpy.context.view_layer
    vl.update()                                                  # what was set a line ago is not yet in matrix_world
    left = [o for o in objs if o not in shown]; objs = [o for o in objs if o in shown]
    if root is not None and root not in shown: raise ValueError(f'{root.name} would not show in a render (hidden from the render, or its collection is), so it is not written. Let it render first')
    if not any(o.type in SOLID | {'EMPTY', 'ARMATURE'} for o in objs): raise ValueError('there is nothing to write: no object of the scene would show in a render')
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
    as_is = [o for o in objs if _root(o) in trees]; still = [o for o in objs if o not in as_is]
    unreal = target == 'unreal' and not as_is; unit = sc.unit_settings.scale_length
    factor = (100.0 if unreal else 1.0) * (unit if not as_is else 1.0)          # file units in one Blender unit
    if abs(unit - 1) > 1e-6:
        if as_is: notes.append(must(f'the unit scale of the scene is {unit:g}, and things that move cannot be converted: they can arrive {1 / unit:g} times too large', 'Set the unit scale to 1 and scale the scene to match'))
        else: notes.append(note(f'the unit scale of the scene is {unit:g}: the file is converted to metres'))
    if target == 'unreal' and as_is: notes.append(should('things that move go out in metres, as FBX Units Scale writes them, not in centimetres', 'Let Unreal convert the units on import ("Convert Scene Unit")'))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clips = _clips(as_is); shift = root.matrix_world.translation.copy() if root is not None else Vector()
    modified = [o for o in as_is if any(m.type != 'ARMATURE' and m.show_render for m in o.modifiers)]
    keyed = [o for o in as_is if o.type == 'MESH' and o.data.shape_keys]
    apply_modifiers = not any(o in keyed for o in modified)
    if not apply_modifiers: notes.append(should(f'{", ".join(o.name for o in modified if o in keyed)} has shape keys, so no modifier of a thing that moves is applied', 'Apply the modifiers by hand where the shape keys allow it'))
    for o in as_is:
        s = o.matrix_world.to_scale()
        if any(abs(x - 1) > 1e-3 for x in s): notes.append(must(f'{o.name} goes out as it is ({why[o] or "parented with what moves"}), with a scale of {s.x:.3g}, {s.y:.3g}, {s.z:.3g} that is not applied', 'Apply it (intake.clean does)'))
        if o.constraints: notes.append(must(f'{o.name} is moved by a constraint, which no file holds', 'Bake the motion to keys (bpy.ops.nla.bake) first'))
        if o.instance_type == 'NONE' and any(m.type == 'NODES' for m in o.modifiers): notes.append(should(f'{o.name} moves and has geometry nodes: copies that they scatter are not written'))
    if scope == 'prop' and as_is and shift.length > 1e-6: notes.append(should(f'{root.name} moves, so it is written where it stands, not at the origin'))
    if as_is: shift = Vector()
    if lights == 'keep':
        animated = [o.name for o in objs if o.type == 'LIGHT' and o.data.animation_data]
        if animated: notes.append(should(f'the animation of the light {", ".join(animated[:4])} is not in the file'))
    mats = {s.material for o in objs for s in o.material_slots if s.material}
    animated = sorted(m.name for m in mats if m.node_tree and m.node_tree.animation_data)
    if animated: notes.append(should(f'the animation of the material {", ".join(animated[:4])} is not in the file'))
    if scope == 'scene' and _lit_world(sc): notes.append(should('the light of the world (sky, background) is not in the file' if ending != '.usda' else 'the world is not written', 'Set a sky or an environment light in the program that opens it'))
    opts = dict(lights=lights == 'keep' and any(o.type == 'LIGHT' for o in objs), cameras=scope == 'scene' and any(o.type == 'CAMERA' for o in objs))
    expect = dict(clips=clips, lights=0, size=None)
    with _untouched() as renamed:
        _show(objs)
        if gltf:                                                 # an outline modifier is drawn by the engine from the look file: in the .glb it would be drawn twice
            for o in bpy.data.objects:
                line = look._modifier(o)
                if line: line[0].show_viewport = False
            bpy.context.view_layer.update()
        collection = bpy.data.collections.new('export stand-ins'); sc.collection.children.link(collection)
        shared = {o.data for o in as_is if o.type == 'MESH'}
        made, copied = _stand(still, renamed, notes, gltf, shift, factor, lights, collection, shared)
        vl.update()
        if bake: notes += _bake(made, bake, size, renamed)
        _told(made, as_is, notes, bool(bake))
        vl.update()
        out = made + as_is
        out_names = list(objs)
        # a normal map without stored tangents is left to each reader to work out, and they do not all do it alike
        opts['tangents'] = any(n.type == 'NORMAL_MAP' for o in out for s in o.material_slots if s.material and s.material.node_tree for n in s.material.node_tree.nodes)
        expect['lights'] = sum(o.type == 'LIGHT' for o in out) if lights == 'keep' else 0
        if not as_is: expect['size'] = [x / (100.0 if unreal else 1.0) for x in _extent(made)]
        if not as_is: sc.unit_settings.scale_length = 0.01 if unreal else 1.0
        most = (budget or preset[scope])[0]
        tris = sum(len(p.vertices) - 2 for o in out if o.type == 'MESH' for p in o.data.polygons)
        if tris > most: print(f'writing {tris:,} triangles, over the {most:,} set for a {scope} on {target}')
        for o in vl.objects: o.select_set(o in out)
        vl.objects.active = next(iter(out), None)
        with _old_file_kept(path):
            if gltf: _gltf(path, opts, apply_modifiers, compress, instancing)
            elif ending == '.fbx': _fbx(path, opts, apply_modifiers, unreal, not as_is)
            else: _usd(path, opts)
    if gltf: _look(path, out_names, copied, [o for o in objs if why[o] is None and o in still], notes, unit)
    if not check: return dict(path=path, notes=notes)
    r = report(path, target, scope=scope, clips=expect['clips'], lights=expect['lights'], size=expect['size'], budget=budget)
    if compress and 'KHR_draco_mesh_compression' not in r['required']:
        r['notes'].append(must('Draco compression was asked for and is not in the file: this Blender cannot compress (the exporter only logs it and writes the file plain)', 'Use a full Blender, or compress with a tool of the target', check='export.' + scope))
    for f in notes: f.check = f.check or 'export.' + scope
    r['notes'] = finding.about(notes, os.path.basename(path), 'export.' + scope) + r['notes']
    print(f'{path} ({target}): {r["triangles"]:,} triangles, {" x ".join(f"{x:.3g}" for x in r["size"])} m, {r["megabytes"]:.2f} MB'); finding.show(r['notes'], '  ')
    return r


@contextlib.contextmanager
def _old_file_kept(path):
    """A failed export leaves the file that was there before, and no half of a new one."""
    kept = path + '.before'
    had = os.path.isfile(path)
    if had: os.replace(path, kept)
    try:
        yield
        if not os.path.isfile(path): raise RuntimeError(f'the exporter wrote no file at {path}')
    except BaseException:
        if os.path.isfile(path): os.remove(path)
        if had: os.replace(kept, path)
        raise
    if had: os.remove(kept)


def _lit_world(sc):
    w = sc.world
    if not w: return False
    nt = w.node_tree
    bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None) if nt else None
    if bg is None: return max(w.color) > .01
    return bg.inputs['Color'].is_linked or (max(bg.inputs['Color'].default_value[:3]) > .01 and bg.inputs['Strength'].default_value > 0)


def _extent(objects):
    pts = [o.matrix_world @ Vector(c) for o in objects if o.type == 'MESH' for c in o.bound_box]
    if not pts: return [0.0, 0.0, 0.0]
    return [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]


def _bake(made, folder, size, renamed):
    """Bake the materials that only Blender can read into pictures, once for each mesh."""
    u = _need('blender-textures', 'uv_bake'); mc = _need('blender-textures', 'material_check'); notes, done = [], set()
    for o in made:
        if o.type != 'MESH' or o.data.as_pointer() in done: continue
        done.add(o.data.as_pointer())
        mats = [s.material for s in o.material_slots if s.material]
        if not any(_blender_only(mc, m) for m in mats): continue
        cel = [m.name for m in mats if leaving.drawn(m) in ('toon', 'ink', 'mixed')]
        if cel: notes.append(should(f'{o.name} is not baked: {", ".join(cel[:3])} is a cel material, and a bake would paint one moment of the light into it')); continue
        cannot = [f'{m.name}: {c}' for m in mats for c in mc.unbakeable(m)[1]]
        if cannot: notes.append(must(f'{o.name} is not baked, a set of pictures cannot hold what it has ({"; ".join(cannot[:3])})', 'Give it a material a picture can hold')); continue
        me = o.data
        if not len(me.materials): continue
        u.unwrap(o, layer='atlas')
        o.data.uv_layers['atlas'].active_render = False
        old = [l.name for l in o.data.uv_layers if l.name != 'atlas']
        if not old: o.data.uv_layers['atlas'].active_render = True
        o.data.uv_layers.active = o.data.uv_layers['atlas']
        u.bake_set(o, None, os.path.join(folder, bpy.path.clean_name(o.name)), size=size)
        for name in old: o.data.uv_layers.remove(o.data.uv_layers[name])
        o.data.uv_layers['atlas'].active_render = True
        if len(mats) == 1 and o.material_slots[0].material != mats[0]:          # the file keeps the material's own name
            name = mats[0].name
            if not any(x is mats[0] for x, _ in renamed): _free(mats[0], renamed)
            o.material_slots[0].material.name = name
        notes.append(note(f'{o.name}: {", ".join(m.name for m in mats[:4])} baked to pictures of {size} pixels'))
    return notes


def _blender_only(mc, m):
    """Is this material built of things only Blender can work out?"""
    return any('procedural nodes' in f or 'box projection' in f for f in mc.material_notes(m, export=True))


def _told(made, as_is, notes, baking):
    """Name the materials that will not arrive as they look."""
    seen = set()
    for o in list(made) + list(as_is):
        for s in o.material_slots:
            m = s.material
            if m is None or m.name in seen: continue
            seen.add(m.name); said = leaving.note(m)
            if said: notes.append(said.of(m.name))
            elif leaving.drawn(m) is None and m.node_tree and any(n.type.startswith('TEX_') and n.type != 'TEX_IMAGE' and any(x.links for x in n.outputs) for n in m.node_tree.nodes):
                notes.append(must(f'{m.name} is built from procedural nodes, which no file holds: it arrives plain', 'Pass bake="folder" to bake it' if not baking else 'Bake it by hand (uv_bake.bake_set)'))
    for o in list(made) + list(as_is):
        if o.type == 'MESH' and not any(s.material for s in o.material_slots): notes.append(should(f'{o.name} has no material: it arrives as the reader\'s default, often plain white', 'Give it a material'))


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


def _read_gltf(path):
    with open(path, 'rb') as f: data = f.read()
    blob = b''
    if data[:4] == b'glTF':
        n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n]); blob = data[28 + n:]
    else: doc = json.loads(data)
    r = rig_check.gltf_report(path, rigged=bool(doc.get('skins')))          # the same read-back that motion.export_gltf uses
    nodes, meshes, acc, views = doc.get('nodes', []), doc.get('meshes', []), doc.get('accessors', []), doc.get('bufferViews', [])
    users = {}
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
                a = acc[p['attributes']['POSITION']]
                if p.get('mode', 4) == 4: triangles += copies * (acc[p['indices']]['count'] if 'indices' in p else a['count']) // 3
                lo, hi = a.get('min'), a.get('max')
                if lo and not inst: corners.extend(M @ Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2]))
                elif lo:
                    for T in _instances(doc, blob, inst['attributes'], copies): corners.extend(M @ T @ Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2]))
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
    return dict(r, triangles=triangles, size=size, megabytes=megabytes / 1e6, pictures=pictures, scaled=scaled,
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


def _read_fbx(path):
    r = rig_check.fbx_report(path)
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
            pts = [M @ Vector(v[k:k + 3]) for k in range(0, len(v), 3)]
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
        if i not in textured and all(abs(x - .8) < 1e-4 for x in c[:3]): materials[name(e)] = 'grey'; grey.append(name(e))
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
    corners, triangles, lights, scaled, materials, pictures = [], 0, 0, {}, {}, {}
    for p, above in prims:
        M = Matrix()
        for x in [*above[1:], p]:
            if x['kind']: M = M @ local(x)
        if p['kind'] == 'Mesh':
            counts = nums(p['attrs'].get('faceVertexCounts', '')); triangles += int(sum(counts) - 2 * len(counts))
            e = nums(p['attrs'].get('extent', ''))
            if len(e) == 6: corners += [M @ Vector((x, y, z)) for x in (e[0], e[3]) for y in (e[1], e[4]) for z in (e[2], e[5])]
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
    order = (0, 2, 1) if up == 'Y' else (0, 1, 2)
    size = [(max(p[k] for p in corners) - min(p[k] for p in corners)) * unit for k in order] if corners else [0.0, 0.0, 0.0]
    blank = [k for k, v in materials.items() if v == 'blank']
    if blank: notes.append(must(f'{", ".join(blank[:4])} has no colour and no picture in the file', 'Bake it (bake="folder")'))
    megabytes = (os.path.getsize(path) + sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(os.path.join(os.path.dirname(os.path.abspath(path)), 'textures')) for f in fs if f in pictures)) / 1e6
    return dict(materials=materials, triangles=triangles, size=size, megabytes=megabytes, pictures=pictures, scaled=scaled, clips=[], light_count=lights,
                required=[], used=[], lights=[], notes=notes)


def report(path, target=None, scope='prop', clips=(), lights=0, size=None, budget=None, quiet=True):
    """Read a written file and say what is really in it: {'triangles', 'size' [x, y, z] in metres with Blender's axes (Z up), 'materials'
    {name: how it arrives}, 'pictures' {name: (width, height)}, 'scaled' {node: scale left on it}, 'clips', 'light_count', 'required',
    'megabytes', 'notes'}. target and scope ('prop' or 'scene') choose the budget. What you expect may be given, and is checked: clips (names
    that must be in it), lights (how many), size (metres, as three numbers or the longest side). budget: (triangles, picture side, megabytes)."""
    if not os.path.isfile(path): raise FileNotFoundError(path)
    target = _target(path, target); preset = PRESETS[target]; ending = os.path.splitext(path)[1].lower()
    if scope not in ('prop', 'scene'): raise ValueError(f'scope is "prop" or "scene", not {scope!r}')
    r = _read_gltf(path) if ending in ('.glb', '.gltf') else _read_fbx(path) if ending == '.fbx' else _read_usda(path)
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
