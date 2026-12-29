"""What this Blender has: the checks behind the translation table of issue #37, kept as a script so the table can be re-run on a new release.

    python tests/version_probe.py                      print a table
    python tests/version_probe.py --json out.json      and save it
    python tests/version_probe.py --compare a.json b.json [c.json ...]     the rows on which saved runs differ

Run it with the Python that has `bpy`, or with `blender -b --factory-startup -P tests/version_probe.py`. It opens no window and renders
nothing: it says which types, properties, operators, bundled add-ons and bundled node groups exist, and a few defaults. It does not say
how anything looks. A row reads "yes", "no", or the value found; "error: ..." means the question could not be asked on this version.
The static rule in tests/test_static.py (no script uses an API that is gone) takes its list from GONE below."""
import json, os, sys

# Names an older tutorial uses that no Blender 5 has. tests/test_static.py holds that no script under skills/ uses one (old_api below),
# and a case in tests/test_director.py asks the Blender it runs on whether each is really gone (still_there below).
# (name as a script writes it, owners, how to ask this Blender, what to use on 5.0 and above)
# owners: None when the name is wrong wherever it stands; otherwise the kinds of thing it is wrong on (scene.node_tree is gone,
# material.node_tree is not). KINDS below says how old_api recognises a thing of each kind.
GONE = [
    ('use_bloom', None, ('prop', 'SceneEEVEE'), 'glow comes from a compositor Glare node, or finish.apply(glow=)'),
    ('use_ssr', None, ('prop', 'SceneEEVEE'), 'eevee.use_raytracing'),
    ('use_gtao', None, ('prop', 'SceneEEVEE'), 'eevee.use_raytracing'),
    ('use_soft_shadows', None, ('prop', 'SceneEEVEE'), 'nothing: shadows are soft by the size of the light'),
    ('feature_set', None, ('cycles',), 'use_adaptive_subdivision on the Subdivision modifier'),
    ('shadow_method', None, ('prop', 'Material'), 'material.use_transparent_shadow, and shadows per object under visibility'),
    ('use_auto_smooth', None, ('prop', 'Mesh'), 'object.shade_smooth_by_angle, or build.smooth_by_angle'),
    ('calc_normals', None, ('method', 'Mesh'), 'nothing: normals are kept up to date'),
    ('calc_normals_split', None, ('method', 'Mesh'), 'nothing: custom normals show without it'),
    ('use_freestyle_mark', None, ('prop', 'MeshEdge'), 'the edge attribute freestyle_edge'),
    ('sculpt_tool', None, ('prop', 'Brush'), 'brush.sculpt_brush_type; brushes are assets'),
    ('bone_groups', None, ('prop', 'Pose'), 'bone collections, and colours on the bone'),
    ('sequences', None, ('prop', 'SequenceEditor'), 'sequence_editor.strips'),
    ('sequences_all', None, ('prop', 'SequenceEditor'), 'sequence_editor.strips_all'),
    ('glare_type', None, ('prop', 'CompositorNodeGlare'), 'the menu input named Type on the Glare node'),
    ('collada_import', None, ('op', 'wm.collada_import'), 'FBX, OBJ, STL, PLY, glTF or USD'),
    ('collada_export', None, ('op', 'wm.collada_export'), 'FBX, OBJ, STL, PLY, glTF or USD'),
    ('convert_legacy_action', None, ('op', 'anim.convert_legacy_action'), 'nothing from 5.1 on: every action has slots'),
    ('node_tree', ('scene',), ('prop', 'Scene'), 'scene.compositing_node_group'),
    ('fcurves', ('action',), ('prop', 'Action'), 'the channelbag of the slot: motion.of(obj), motion.curves(action)'),
    ('groups', ('action',), ('prop', 'Action'), 'groups on the channelbag of the slot'),
    ('layers', ('bone', 'armature'), ('prop', 'Bone'), 'bone collections: armature.collections'),
    ('ShaderNodeTexMusgrave', None, ('type',), 'ShaderNodeTexNoise with noise_type'),
    ('ShaderNodeSeparateRGB', None, ('type',), 'ShaderNodeSeparateColor'),
    ('ShaderNodeCombineRGB', None, ('type',), 'ShaderNodeCombineColor'),
    ('ShaderNodeBsdfVelvet', None, ('type',), 'ShaderNodeBsdfSheen'),
    ('CompositorNodeComposite', None, ('type',), 'a compositor node group ends in a Group Output'),
    ('BLENDER_EEVEE_NEXT', None, ('engine',), "'BLENDER_EEVEE'"),
]
ONLY_5_0 = {'convert_legacy_action'}                        # still there on 5.0, gone from 5.1: no script may need it


# How old_api tells what kind of thing an expression is, for the names above that are gone on one kind only.
# kind: (variable and attribute names that mean one of them, names of collections whose members are of this kind)
KINDS = {'scene': (('scene', 'sc', 'scn'), ('scenes',)), 'action': (('action', 'act'), ('actions',)),
         'bone': (('bone',), ('bones', 'edit_bones')), 'armature': (('armature',), ('armatures',))}


def old_api(source):
    """[(line, name, what to use instead)] for every use, in Python source, of a name that no Blender 5 has.

    What counts as a use (it reads the syntax tree, never the text, so a docstring, a comment or a sentence is not one):
      - an attribute with a name that is gone everywhere:        eevee.use_bloom, mesh.calc_normals()
      - a keyword argument with such a name:                     shade_smooth(use_auto_smooth=True)
      - a string that is exactly such a name:                    nodes.new('ShaderNodeTexMusgrave'), getattr(eevee, 'use_bloom'), {'use_bloom': True}
      - an attribute that is gone on one kind of thing only (scene.node_tree, action.fcurves, action.groups, bone.layers), when the
        thing it is read from can be seen to be of that kind. That is seen from:
          its name or last attribute (KINDS):                    scene.node_tree, context.scene.node_tree, strip.action.fcurves
          a member of a collection of them:                      bpy.data.scenes[0].node_tree, bpy.data.actions.new('a').fcurves
          a variable assigned from any of the above, or from another such variable, anywhere in the same function (or, for code
          outside functions, the same file):                     s = context.scene; s.node_tree
          the variable of a loop or comprehension over such a collection, also through enumerate:   for a in bpy.data.actions: a.fcurves

    What it cannot see, so the rule is an early warning and not proof (the proof is the suite, which runs every script on each
    supported Blender, where a gone name is an AttributeError): a thing of that kind under an unrelated name that arrives as a
    function argument, a return value, an element of a list of its own or an attribute of an object (tree_of(x): x.node_tree);
    a name put together at run time ('node' + '_tree'); setattr and getattr with a variable. A variable counts as the kind it was
    ever assigned in its function, so one name used for a scene and later for a material is reported: rename one of them."""
    import ast
    plain = {n: why for n, owners, _, why in GONE if owners is None}; owned = {n: (owners, why) for n, owners, _, why in GONE if owners}
    one = {w: k for k, (names, _) in KINDS.items() for w in names}; many = {w: k for k, (_, colls) in KINDS.items() for w in colls}
    def last(node): return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None
    def member(node):                                       # the kind of the members of a collection expression
        if isinstance(node, ast.Call) and last(node.func) in ('values', 'enumerate', 'list', 'reversed', 'sorted', 'tuple'):
            node = node.func.value if isinstance(node.func, ast.Attribute) else node.args[0] if node.args else node
        return many.get(last(node))
    def kind(node, env):
        if isinstance(node, ast.Name): return env.get(node.id, one.get(node.id))
        if isinstance(node, ast.Attribute): return one.get(node.attr)
        if isinstance(node, ast.Subscript): return member(node.value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('get', 'new'): return member(node.func.value)
        if isinstance(node, ast.BoolOp): return next((k for k in (kind(v, env) for v in node.values) if k), None)
        if isinstance(node, ast.IfExp): return kind(node.body, env) or kind(node.orelse, env)
        if isinstance(node, ast.NamedExpr): return kind(node.value, env)
        return None
    FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
    def inside(scope):                                      # every node of this scope, not those of the functions nested in it
        todo = list(ast.iter_child_nodes(scope))
        while todo:
            n = todo.pop(); yield n
            if not isinstance(n, FUNCS): todo.extend(ast.iter_child_nodes(n))
    def bind(target, value, env, elements=False):
        if isinstance(target, ast.Name):
            k = member(value) if elements else kind(value, env)
            if k: env[target.id] = k
        elif isinstance(target, (ast.Tuple, ast.List)):
            if elements and isinstance(value, ast.Call) and last(value.func) == 'enumerate' and len(target.elts) == 2: bind(target.elts[1], value, env, True)
            elif not elements and isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                for t, v in zip(target.elts, value.elts): bind(t, v, env)
    found = []
    def scan(scope, outer):
        env = dict(outer)
        if isinstance(scope, FUNCS):                        # an argument hides a variable of the same name outside
            a = scope.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]: env.pop(arg.arg, None)
        nodes = sorted(inside(scope), key=lambda n: (getattr(n, 'lineno', 0), getattr(n, 'col_offset', 0)))
        if isinstance(scope, FUNCS):                        # so does a variable the function assigns itself
            for n in nodes:
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store): env.pop(n.id, None)
        for _ in range(2):                                  # twice, so b = a; a = context.scene is followed whatever the order
            for n in nodes:
                if isinstance(n, ast.Assign):
                    for t in n.targets: bind(t, n.value, env)
                elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None: bind(n.target, n.value, env)
                elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)): bind(n.target, n.iter, env, True)
        for node in nodes:
            if isinstance(node, ast.Attribute):
                if node.attr in plain: found.append((node.lineno, node.attr, plain[node.attr]))
                elif node.attr in owned and kind(node.value, env) in owned[node.attr][0]: found.append((node.lineno, f'{kind(node.value, env)}.{node.attr}', owned[node.attr][1]))
            elif isinstance(node, ast.keyword) and node.arg in plain: found.append((node.value.lineno, node.arg, plain[node.arg]))
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in plain: found.append((node.lineno, node.value, plain[node.value]))
            elif isinstance(node, FUNCS): scan(node, env)
    scan(ast.parse(source), {})
    return sorted(set(found))


def still_there(gone=None):
    """The names in GONE (or in the list given) that this Blender still has: [] on every Blender 5, apart from ONLY_5_0 on 5.0. Needs Blender."""
    import bpy
    T = bpy.types; left = []
    for name, owners, how, _ in (GONE if gone is None else gone):
        if how[0] == 'prop': there = name in getattr(T, how[1]).bl_rna.properties
        elif how[0] == 'method': there = hasattr(getattr(T, how[1]), name)
        elif how[0] == 'type': there = hasattr(T, name)
        elif how[0] == 'cycles': there = name in bpy.context.scene.cycles.bl_rna.properties
        elif how[0] == 'engine': there = name in _settable_engines(bpy)
        else:
            mod, op = how[1].split('.')
            try: getattr(getattr(bpy.ops, mod), op).get_rna_type(); there = True
            except Exception: there = False
        if there and not (name in ONLY_5_0 and bpy.app.version[:2] == (5, 0)): left.append(name)
    return left


def probes():
    """[(group, question, function)] . Each function returns a value to print; it may raise."""
    import bpy
    T = bpy.types; P = []
    def add(group, question): return lambda fn: P.append((group, question, fn))
    def prop(cls, name): return name in getattr(T, cls).bl_rna.properties
    def items(cls, name): return [i.identifier for i in getattr(T, cls).bl_rna.properties[name].enum_items]
    def op(path):
        mod, name = path.split('.')
        try: getattr(getattr(bpy.ops, mod), name).get_rna_type(); return True
        except Exception: return False
    def fresh(): bpy.ops.wm.read_factory_settings(use_empty=True)
    def tree():
        m = bpy.data.materials.new('probe')
        if not m.use_nodes: m.use_nodes = True
        return m
    def node(kind):
        try: tree().node_tree.nodes.new(kind); return True
        except Exception: return False
    def bsdf(): return next(n for n in tree().node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    def bundled(name):
        """Inputs of a bundled node group, read from the asset files that ship with Blender."""
        import glob
        for f in sorted(glob.glob(os.path.join(bpy.utils.system_resource('DATAFILES'), 'assets', 'nodes', '*.blend'))):
            with bpy.data.libraries.load(f) as (src, dst):
                if name in src.node_groups: dst.node_groups = [name]
                else: continue
            g = dst.node_groups[0]; return [i.name for i in g.interface.items_tree if i.item_type == 'SOCKET' and i.in_out == 'INPUT']
        return None

    add('version', 'Blender')(lambda: bpy.app.version_string)
    add('version', 'Python')(lambda: '%d.%d' % sys.version_info[:2])

    add('version', 'names in GONE that this Blender still has')(still_there)
    add('render', 'eevee.use_bloom')(lambda: prop('SceneEEVEE', 'use_bloom'))
    add('render', 'eevee.use_ssr')(lambda: prop('SceneEEVEE', 'use_ssr'))
    add('render', 'eevee.use_gtao')(lambda: prop('SceneEEVEE', 'use_gtao'))
    add('render', 'eevee.use_soft_shadows')(lambda: prop('SceneEEVEE', 'use_soft_shadows'))
    add('render', 'eevee.use_raytracing, and its default')(lambda: (prop('SceneEEVEE', 'use_raytracing'), T.SceneEEVEE.bl_rna.properties['use_raytracing'].default))
    add('render', 'eevee.use_volumetric_shadows, and its default')(lambda: (prop('SceneEEVEE', 'use_volumetric_shadows'), T.SceneEEVEE.bl_rna.properties['use_volumetric_shadows'].default))
    add('render', 'eevee volumetric_samples, volumetric_tile_size')(lambda: (prop('SceneEEVEE', 'volumetric_samples'), prop('SceneEEVEE', 'volumetric_tile_size')))
    add('render', 'render engines')(lambda: sorted(_settable_engines(bpy)))
    add('render', "engine 'BLENDER_EEVEE_NEXT' can be set")(lambda: 'BLENDER_EEVEE_NEXT' in _settable_engines(bpy))
    add('render', 'light.use_shadow')(lambda: prop('Light', 'use_shadow'))
    add('render', 'cycles.feature_set')(lambda: hasattr(bpy.context.scene, 'cycles') and 'feature_set' in bpy.context.scene.cycles.bl_rna.properties)
    add('render', 'Subdivision modifier use_adaptive_subdivision')(lambda: prop('SubsurfModifier', 'use_adaptive_subdivision'))
    add('render', 'view transforms, and the default')(lambda: (_views(bpy), 'default ' + bpy.data.scenes.new('probe').view_settings.view_transform))
    add('render', 'image_settings.media_type')(lambda: prop('ImageFormatSettings', 'media_type'))
    add('render', 'file formats with AVIF')(lambda: 'AVIF' in items('ImageFormatSettings', 'file_format'))
    add('render', 'scene.compositor_effects')(lambda: prop('Scene', 'compositor_effects'))

    add('compositor', 'scene.node_tree')(lambda: prop('Scene', 'node_tree'))
    add('compositor', 'scene.compositing_node_group')(lambda: prop('Scene', 'compositing_node_group'))
    add('compositor', 'CompositorNodeComposite')(lambda: hasattr(T, 'CompositorNodeComposite'))
    add('compositor', 'Glare node: glare_type property; inputs')(lambda: _glare(bpy))
    add('compositor', 'sequence_editor.sequences; .strips')(lambda: (prop('SequenceEditor', 'sequences'), prop('SequenceEditor', 'strips')))

    add('materials', 'material.shadow_method')(lambda: prop('Material', 'shadow_method'))
    add('materials', 'material.blend_method')(lambda: prop('Material', 'blend_method'))
    add('materials', 'material.surface_render_method values')(lambda: items('Material', 'surface_render_method'))
    add('materials', 'material.use_transparent_shadow')(lambda: prop('Material', 'use_transparent_shadow'))
    add('materials', 'a new material already has nodes')(lambda: bpy.data.materials.new('probe2').use_nodes)
    add('materials', 'ShaderNodeTexMusgrave')(lambda: node('ShaderNodeTexMusgrave'))
    add('materials', 'ShaderNodeSeparateRGB; ShaderNodeBsdfVelvet')(lambda: (node('ShaderNodeSeparateRGB'), node('ShaderNodeBsdfVelvet')))
    add('materials', 'Noise Texture kinds')(lambda: items('ShaderNodeTexNoise', 'noise_type'))
    add('materials', 'Sky Texture kinds')(lambda: items('ShaderNodeTexSky', 'sky_type'))
    add('materials', 'Principled: old input names still there')(lambda: [n for n in ('Specular', 'Transmission', 'Clearcoat', 'Sheen', 'Emission', 'Subsurface') if n in bsdf().inputs])
    add('materials', 'Principled: Blender 4 and 5 input names')(lambda: [n for n in ('Specular IOR Level', 'Transmission Weight', 'Coat Weight', 'Sheen Weight', 'Emission Color', 'Emission Strength', 'Subsurface Weight') if n in bsdf().inputs])
    add('materials', 'Principled: Emission Strength default')(lambda: bsdf().inputs['Emission Strength'].default_value)
    add('materials', 'Principled: Thin Wall; a dispersion input')(lambda: ('Thin Wall' in bsdf().inputs, [i.name for i in bsdf().inputs if 'ispersion' in i.name]))
    add('materials', 'Normal Map node: convention')(lambda: prop('ShaderNodeNormalMap', 'convention'))
    add('materials', 'ShaderNodeShaderToRGB')(lambda: node('ShaderNodeShaderToRGB'))
    add('materials', 'shader nodes named Raycast or Lighting')(lambda: sorted(n for n in dir(T) if n.startswith('ShaderNode') and ('Raycast' in n or 'Lighting' in n)))
    add('materials', 'colour attributes on a mesh')(lambda: prop('Mesh', 'color_attributes'))

    add('mesh', 'mesh.use_auto_smooth')(lambda: prop('Mesh', 'use_auto_smooth'))
    add('mesh', 'mesh.calc_normals; calc_normals_split')(lambda: (hasattr(T.Mesh, 'calc_normals'), hasattr(T.Mesh, 'calc_normals_split')))
    add('mesh', 'object.shade_smooth_by_angle')(lambda: op('object.shade_smooth_by_angle'))
    add('mesh', 'edge.crease; edge.bevel_weight; edge.use_freestyle_mark')(lambda: (prop('MeshEdge', 'crease'), prop('MeshEdge', 'bevel_weight'), prop('MeshEdge', 'use_freestyle_mark')))
    add('mesh', 'Boolean solvers')(lambda: items('BooleanModifier', 'solver'))
    add('mesh', 'context.temp_override')(lambda: hasattr(bpy.context, 'temp_override'))

    add('animation', 'action.fcurves; action.slots; action.layers')(lambda: (prop('Action', 'fcurves'), prop('Action', 'slots'), prop('Action', 'layers')))
    add('animation', 'anim_utils.action_get_channelbag_for_slot')(lambda: hasattr(__import__('bpy_extras.anim_utils', fromlist=['x']), 'action_get_channelbag_for_slot'))
    add('animation', 'anim.convert_legacy_action')(lambda: op('anim.convert_legacy_action'))
    add('animation', 'bone.select; bone.layers; pose.bone_groups')(lambda: (prop('Bone', 'select'), prop('Bone', 'layers'), prop('Pose', 'bone_groups')))
    add('animation', 'pose bone select; armature.collections')(lambda: (prop('PoseBone', 'select'), prop('Armature', 'collections')))
    add('animation', 'poselib.create_pose_asset')(lambda: op('poselib.create_pose_asset'))

    add('files', 'wm.collada_import; wm.collada_export')(lambda: (op('wm.collada_import'), op('wm.collada_export')))
    add('files', 'wm.fbx_import; import_scene.fbx; export_scene.fbx')(lambda: (op('wm.fbx_import'), op('import_scene.fbx'), op('export_scene.fbx')))
    add('files', 'export_scene.gltf; its compression options')(lambda: (op('export_scene.gltf'), sorted(k for k in bpy.ops.export_scene.gltf.get_rna_type().properties.keys() if 'compression_enable' in k)))
    add('files', 'image.import_as_mesh_planes')(lambda: op('image.import_as_mesh_planes'))

    add('sculpt', 'brush.sculpt_tool; brush.sculpt_brush_type')(lambda: (prop('Brush', 'sculpt_tool'), prop('Brush', 'sculpt_brush_type')))
    add('sculpt', 'brush.asset_activate')(lambda: op('brush.asset_activate'))

    add('hair and scatter', 'object.quick_fur; curves.convert_from_particle_system')(lambda: (op('object.quick_fur'), op('curves.convert_from_particle_system')))
    add('hair and scatter', 'Generate Hair Curves inputs')(lambda: bundled('Generate Hair Curves'))
    add('hair and scatter', 'Interpolate Hair Curves inputs')(lambda: bundled('Interpolate Hair Curves'))
    def modifier_input():
        D = bpy.data
        g = D.node_groups.new('probe', 'GeometryNodeTree'); f = g.interface.new_socket('Amount', in_out='INPUT', socket_type='NodeSocketFloat')
        me = D.meshes.new('probe'); o = D.objects.new('probe', me); m = o.modifiers.new('probe', 'NODES'); m.node_group = g
        try:
            m[f.identifier] = 2.0; how = 'modifier[identifier]'
        except TypeError:
            getattr(m.properties.inputs, f.identifier).value = 2.0; how = 'modifier.properties.inputs.<identifier>.value'
        D.objects.remove(o); D.meshes.remove(me); D.node_groups.remove(g); return how
    add('hair and scatter', 'an input of a Geometry Nodes modifier is set at')(modifier_input)
    def shipped(names):
        import glob
        have = set()
        for f in sorted(glob.glob(os.path.join(bpy.utils.system_resource('DATAFILES'), 'assets', 'nodes', '*.blend'))):
            with bpy.data.libraries.load(f) as (src, dst): have.update(src.node_groups)
        return [n for n in names if n in have]
    add('hair and scatter', 'hair node groups that ship')(lambda: shipped(('Generate Hair Curves', 'Interpolate Hair Curves', 'Clump Hair Curves', 'Curl Hair Curves', 'Frizz Hair Curves', 'Trim Hair Curves', 'Braid Hair Curves', 'Set Hair Curve Profile')))
    def video():
        sc = bpy.data.scenes.new('probe video'); im = sc.render.image_settings
        try: im.file_format = 'FFMPEG'; first = 'accepted'
        except TypeError: first = 'refused'
        im.media_type = 'VIDEO'
        try: im.file_format = 'FFMPEG'; then = 'accepted'
        except TypeError: then = 'refused'
        bpy.data.scenes.remove(sc); return f"{first} at first, {then} once media_type is 'VIDEO'"
    add('render', "file_format = 'FFMPEG'")(video)
    def sky():
        n = tree().node_tree.nodes.new('ShaderNodeTexSky'); first = n.sky_type
        try: n.sky_type = 'NISHITA'; old = 'accepted'
        except TypeError: old = 'refused'
        return f"default {first}, 'NISHITA' {old}"
    add('materials', 'Sky Texture: default kind, and the old name')(sky)
    add('materials', 'mesh.vertex_colors beside color_attributes')(lambda: (prop('Mesh', 'vertex_colors'), prop('Mesh', 'color_attributes')))
    add('add-ons', 'bundled: MPFB (the successor of MakeHuman)')(lambda: _addons(('mpfb',)))
    add('hair and scatter', 'Scatter on Surface inputs')(lambda: bundled('Scatter on Surface'))
    add('hair and scatter', 'Curve to Tube inputs')(lambda: bundled('Curve to Tube'))
    add('hair and scatter', 'particle systems: kinds and what they draw')(lambda: (items('ParticleSettings', 'type'), items('ParticleSettings', 'render_type')))

    add('simulation', 'fluid domain kinds; simulation methods')(lambda: (items('FluidDomainSettings', 'domain_type'), items('FluidDomainSettings', 'simulation_method')))
    add('simulation', 'Cloth modifier')(lambda: hasattr(T, 'ClothModifier'))

    add('add-ons', 'bundled: A.N.T. Landscape, Sapling, LoopTools, Images as Planes, 3D Print, Rigify')(lambda: _addons(('ant_landscape', 'add_curve_sapling', 'mesh_looptools', 'io_import_images_as_planes', 'object_print3d_utils', 'rigify')))
    return P


def _settable_engines(bpy):
    sc = bpy.data.scenes.new('probe engines'); ok = set()
    for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'BLENDER_WORKBENCH', 'CYCLES'):
        try: sc.render.engine = e; ok.add(e)
        except Exception: pass
    bpy.data.scenes.remove(sc); return ok


def _views(bpy):
    sc = bpy.data.scenes.new('probe views'); ok = []
    for v in ('Standard', 'Filmic', 'AgX', 'Khronos PBR Neutral', 'ACES 1.3', 'ACES 2.0', 'Raw'):
        try: sc.view_settings.view_transform = v; ok.append(v)
        except Exception: pass
    bpy.data.scenes.remove(sc); return ok


def _glare(bpy):
    g = bpy.data.node_groups.new('probe glare', 'CompositorNodeTree'); n = g.nodes.new('CompositorNodeGlare')
    return ('glare_type' in n.bl_rna.properties, [i.name for i in n.inputs][:6])


def _addons(names):
    import addon_utils
    have = {m.__name__.split('.')[-1] for m in addon_utils.modules(refresh=True)}
    return {n: n in have for n in names}


def show(v):
    if v is True: return 'yes'
    if v is False: return 'no'
    if isinstance(v, float): return f'{v:g}'
    if isinstance(v, (tuple, list)): return ', '.join(show(x) for x in v) if v else 'none'
    if isinstance(v, dict): return ', '.join(f'{k}: {show(x)}' for k, x in v.items())
    return 'none' if v is None else str(v)


def run():
    """{question: answer} for this Blender, every answer a string."""
    out = {}
    for group, question, fn in probes():
        try: out[f'{group}: {question}'] = show(fn())
        except Exception as e: out[f'{group}: {question}'] = f'error: {type(e).__name__}: {str(e)[:80]}'
    return out


def compare(paths):
    runs = [json.load(open(p)) for p in paths]; names = [r.get('version: Blender', os.path.basename(p)) for r, p in zip(runs, paths)]
    rows = [k for k in runs[0] if len({r.get(k) for r in runs}) > 1 and not k.startswith('version')]
    print('| | ' + ' | '.join(names) + ' |'); print('|---|' + '---|' * len(names))
    for k in rows: print(f'| {k} | ' + ' | '.join(r.get(k, 'not asked') for r in runs) + ' |')
    print(f'\n{len(rows)} of {len(runs[0])} rows differ.')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if args[:1] == ['--compare']: compare(args[1:]); sys.exit(0)
    got = run()
    print('| Question | This Blender |'); print('|---|---|')
    for k, v in got.items(): print(f'| {k} | {v} |')
    if args[:1] == ['--json']: json.dump(got, open(args[1], 'w'), indent=1)
