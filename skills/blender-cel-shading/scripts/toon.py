"""A cel-shading kit: flat tones with chosen shadow colours, ink lines that behave, and lighting that is decided by the artist.

    import toon as t
    t.setup()                                               # Eevee, exact colours, one sample is enough
    t.light((-0.5, -0.7, 0.6))                              # one direction for the whole picture
    red = t.toon('red', '#e2574c')                          # the shadow colour is worked out, or give your own
    t.ink(obj, 0.012);  t.creases(obj, 0.008)               # outline, then the lines inside the form
    t.ink_mesh(obj, 0.012)                                  # the outline inside the mesh itself, for a file that leaves Blender
    t.look(objects, 'fish.look.json')                       # the look as data beside fish.glb

A toon material is not inside an exported .glb or .fbx: its tones are worked out from the light, in Blender. A flat() colour is, marked unlit.
What a file can carry is in references/pitfalls.md, "Leaving Blender"; cel_check.leaving() says it for the scene at hand.
"""
import colorsys, math
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'toon.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector

LIGHT = 'toon light'


def lin(c):
    if not isinstance(c, str): return (*tuple(c)[:3], 1.0)
    v = [int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v) + (1.0,)


def shadow_of(color, depth=0.74, cool=0.10, rich=1.18):
    """A painter's shadow: darker, richer, and turned toward blue-violet instead of toward black."""
    r, g, b = (int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    target = 0.70                                          # blue-violet
    d = ((target - h + 0.5) % 1.0) - 0.5
    h = (h + d * cool) % 1.0
    s = min(1.0, s * rich + (0.07 if s < 0.15 else 0.0))   # greys and whites get a tint, or they look dirty
    if s < 0.16: h = 0.68
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v * depth))


def light_of(color, amount=0.35):
    r, g, b = (int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    d = ((0.13 - h + 0.5) % 1.0) - 0.5
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in colorsys.hsv_to_rgb((h + d * 0.06) % 1, s * (1 - amount * 0.7), v + (1 - v) * amount))


def setup(size=(1600, 1200), transparent=False, supersample=1):
    """Standard view, so '#e2574c' on the palette is '#e2574c' in the picture. AgX or Filmic would grey every flat colour."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = 32
    v = sc.view_settings; v.view_transform, v.look, v.exposure, v.gamma = 'Standard', 'None', 0, 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100 * supersample
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA' if transparent else 'RGB'


def light(direction, name=LIGHT, cast=False):
    """Where the light comes FROM. Kept on an empty: turn it to move every shadow in the picture, or give one character its own (name=).
    cast=True adds a real sun that turns with it, so materials made with toon(cast=True) receive hard shadows from other objects."""
    e = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if not e.users_collection: bpy.context.scene.collection.objects.link(e)
    e.empty_display_type = 'SINGLE_ARROW'
    e.rotation_mode = 'QUATERNION'; e.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized())
    if cast and not bpy.data.objects.get(name + ' sun'):
        L = bpy.data.lights.new(name + ' sun', 'SUN'); L.energy, L.angle = 100.0, 0.0
        o = bpy.data.objects.new(name + ' sun', L); o.parent = e; bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return e


class _N:
    def __init__(self, mat): self.nt = mat.node_tree; self.nt.nodes.clear()
    def add(self, kind, inputs=None, **props):
        n = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inputs or {}).items(): self.put(n, k, v)
        return n
    def put(self, n, k, v):
        s = n.inputs[k]
        if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, s)
        else: s.default_value = v
    def m(self, op, a, b=0.0, c=0.0):
        n = self.add('Math', operation=op)
        for i, v in enumerate((a, b, c)): self.put(n, i, v)
        return n.outputs[0]
    def v(self, op, a, b=(0, 0, 0)):
        n = self.add('VectorMath', operation=op); self.put(n, 0, a); self.put(n, 1, b)
        return n.outputs['Value' if op in ('DOT_PRODUCT', 'LENGTH') else 'Vector']
    def step(self, x, at, soft):                            # 0 below, 1 above, across a band `soft` wide
        n = self.add('MapRange', {'Value': x, 'From Min': at - soft / 2, 'From Max': at + soft / 2}, interpolation_type='SMOOTHSTEP')
        return n.outputs[0]
    def mix(self, f, a, b, blend='MIX'):
        n = self.add('Mix', data_type='RGBA', blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v if i == 0 else lin(v)
        return n.outputs[2]


def toon(name, color, shadow=None, highlight=None, at=0.02, soft=0.012, deep=None, deep_at=-0.55, shine=0.0, shine_size=0.12, rim=0.0, rim_color='#fff4dc', rim_width=0.30,
         fade=None, cast=False, texture=None, texture_scale=1.0, band=None, light=LIGHT, paint=None, picture=None, layers=()):
    """One flat material.
    at: where light turns to shadow (-1 all lit, 0 half, 1 all shadow). soft: 0.01 a clean edge, 0.15 an airbrushed one.
    deep: a third, darkest tone. shine: a hard highlight (1 for glass and hair, 0.4 for plastic). rim: a lit edge on the light side.
    fade: (colour, z_low, z_high), a soft wash up the object in world height, like an airbrush over the cel.
    cast=True lets other objects throw shadows on it: Eevee only, and light(..., cast=True) must be on. texture: 'hatch', 'dots' or 'brush', drawn in the shadow or on the edge.
    paint: name of a grey vertex colour, 0.5 neutral, that pushes parts into light or shadow whatever the lamp does.
    band: (z, height, colour) the jagged halo of light on anime hair.
    picture: a colour picture placed by UVs, for a painted or baked surface; it must hold no light of its own (bake_hero_asset takes it out).
    color is then the one colour that stands for it: its shadow is turned and darkened the way shadow_of(color) is.
    layers: [(attribute, colour) or (attribute, colour, shadow), ...], other colours painted over color where that point attribute (0 to 1) is over a half, each
    over those before it, with a torn edge about a metre wide: a drawn ground from the masks of a layered one, e.g. ('mask.path', '#e2c98c')."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat)
    if light not in bpy.data.objects: globals()['light']((-0.45, -0.65, 0.62), light)
    geo = n.add('NewGeometry')
    normal, view = geo.outputs['Normal'], geo.outputs['Incoming']
    vec = n.add('CombineXYZ')
    lamp = bpy.data.objects[light]
    for i in range(3):                                      # read the light's direction off the empty, live (driver paths count columns first)
        d = vec.inputs[i].driver_add('default_value').driver
        d.type, d.expression = 'SCRIPTED', 'v'
        var = d.variables.new(); var.name, var.type = 'v', 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = lamp, f'matrix_world[2][{i}]'
    L = n.v('NORMALIZE', vec.outputs[0])
    lit = n.v('DOT_PRODUCT', normal, L)
    if paint:
        a = n.add('Attribute', attribute_name=paint)
        lit = n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', a.outputs['Fac'], 0.5), 2.0))
    if texture == 'brush':                                  # an uneven, painted edge between the tones
        co = n.add('TexCoord').outputs['Object']
        lit = n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', n.add('TexNoise', {'Vector': co, 'Scale': 9 * texture_scale, 'Detail': 4.0}).outputs[0], 0.5), 0.5))
    tone = n.step(lit, at, soft)
    if cast:
        s = n.add('ShaderToRGB'); n.nt.links.new(n.add('BsdfDiffuse', {'Color': (1, 1, 1, 1)}).outputs[0], s.inputs[0])
        bw = n.add('RGBToBW', {'Color': s.outputs[0]}).outputs[0]
        tone = n.m('MINIMUM', tone, n.step(bw, 2.0, 0.8))         # the sun is far brighter than any sky, so only its shadow falls below this
    dark = shadow or shadow_of(color); lit_col, dark_col = color, dark
    if picture:
        img = n.add('TexImage'); img.image = picture if isinstance(picture, bpy.types.Image) else bpy.data.images.load(bpy.path.abspath(str(picture)), check_existing=True)
        if img.image.colorspace_settings.name != 'sRGB': img.image.colorspace_settings.name = 'sRGB'          # setting it again would empty a picture that is not on disk yet
        lit_col = img.outputs[0]; k = [min(1.0, d / max(c, 1e-3)) for c, d in zip(lin(color)[:3], lin(dark)[:3])]
        x = n.add('Mix', data_type='RGBA', blend_type='MULTIPLY'); x.inputs[0].default_value = 1; n.nt.links.new(lit_col, x.inputs[6]); x.inputs[7].default_value = (*k, 1); dark_col = x.outputs[2]
    for layer in layers:
        attribute, colour = layer[0], layer[1]; under = layer[2] if len(layer) > 2 else shadow_of(colour)
        ragged = n.m('MULTIPLY', n.m('SUBTRACT', n.add('TexNoise', {'Vector': geo.outputs['Position'], 'Scale': 1.4, 'Detail': 3.0}).outputs[0], 0.5), 0.7)
        here = n.step(n.m('ADD', n.add('Attribute', attribute_name=attribute).outputs['Fac'], ragged), 0.5, 0.005)
        dark_col = n.mix(here, dark_col, under); lit_col = n.mix(here, lit_col, colour)
    col = n.mix(tone, dark_col, lit_col)
    if deep: col = n.mix(n.step(lit, deep_at, soft), deep if isinstance(deep, str) else shadow_of(dark, 0.82), col)
    if fade: col = n.mix(n.m('MULTIPLY', n.add('MapRange', {'Value': n.add('SeparateXYZ', {'Vector': geo.outputs['Position']}).outputs['Z'], 'From Min': fade[1], 'From Max': fade[2]}, interpolation_type='SMOOTHSTEP').outputs[0], 1.0), col, fade[0]) if len(fade) == 3 else col
    if texture in ('hatch', 'dots'):
        win = n.add('TexCoord').outputs['Window']; r = bpy.context.scene.render
        k = 90 * texture_scale
        mp = n.add('Mapping', {'Vector': win, 'Scale': (k * r.resolution_x / r.resolution_y, k, 1), 'Rotation': (0, 0, 0.78)}).outputs[0]
        sep = n.add('SeparateXYZ', {'Vector': mp})
        depth = n.m('MULTIPLY', n.m('SUBTRACT', at, lit), 0.9)              # heavier marks the further from the light
        if texture == 'dots':
            f = [n.m('SUBTRACT', n.m('FRACT', sep.outputs[i]), 0.5) for i in range(2)]
            d = n.m('SQRT', n.m('ADD', n.m('MULTIPLY', f[0], f[0]), n.m('MULTIPLY', f[1], f[1])))
        else: d = n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', sep.outputs[0]), 0.5))
        col = n.mix(n.m('MULTIPLY', n.step(n.m('SUBTRACT', depth, d), 0.0, 0.06), 0.8), col, shadow_of(dark, 0.72))
    if band:
        sep = n.add('SeparateXYZ', {'Vector': n.add('TexCoord').outputs['Object']}); ang = n.m('ARCTAN2', sep.outputs[0], sep.outputs[1])
        teeth = n.m('ADD', n.m('MULTIPLY', n.m('SINE', n.m('MULTIPLY', ang, 23.0)), 0.30), n.m('MULTIPLY', n.m('SINE', n.m('MULTIPLY', ang, 41.0)), 0.22))
        d = n.m('DIVIDE', n.m('ABSOLUTE', n.m('SUBTRACT', sep.outputs[2], band[0])), band[1])
        col = n.mix(n.m('MULTIPLY', n.step(n.m('SUBTRACT', n.m('ADD', 0.62, teeth), d), 0.0, 0.05), tone), col, band[2])
    if shine:
        half = n.v('NORMALIZE', n.v('ADD', L, view))
        spec = n.v('DOT_PRODUCT', normal, half)
        col = n.mix(n.m('MULTIPLY', n.step(spec, 1 - shine_size * shine_size * 0.5, 0.004 + soft * 0.1), shine), col, highlight or light_of(color, 0.8))
    if rim:
        edge = n.step(n.m('SUBTRACT', 1.0, n.v('DOT_PRODUCT', normal, view)), 1 - rim_width, 0.03)
        col = n.mix(n.m('MULTIPLY', n.m('MULTIPLY', edge, n.step(lit, 0.0, 0.2)), rim), col, rim_color)
    em, out = n.add('Emission', {'Color': col}), n.add('OutputMaterial')
    n.nt.links.new(em.outputs[0], out.inputs['Surface'])
    mat.diffuse_color = lin(color)
    made = {'base': color, 'shadow': dark, 'deep': (deep if isinstance(deep, str) else shadow_of(dark, 0.82)) if deep else '', 'rim': rim_color if rim else '', 'band': band[2] if band else '', 'fade': fade[0] if fade else ''}
    mat['cel'] = {**{k: v for k, v in made.items() if isinstance(v, str) and v}, 'at': float(at), 'soft': float(soft)}     # a file that leaves Blender holds none of this: leaving.note names them
    return mat


def flat(name, color, strength=1.0, light=False):
    """One colour with no shading. It is a Background node wired to the output: it renders exactly as an Emission node does, in Eevee and in
    Cycles, and it is the layout Blender exports as an unlit material with its colour. A file holds the colour and not the strength.
    light=True says the thing should shine: an Emission node, which a file keeps as emission with its strength, and which an engine blooms
    and exposes like a lamp. Which of the two is made depends on `light` alone, never on the strength."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat); out = n.add('OutputMaterial')
    one = n.add('Emission' if light else 'Background', {'Color': lin(color), 'Strength': strength})
    n.nt.links.new(one.outputs[0], out.inputs['Surface'])
    mat.diffuse_color = lin(color)
    return mat


def look(objects, path, glb=None):
    """The look of these objects as data beside their .glb: 'fish.look.json' for 'fish.glb'. It holds the colours, the shadow edge, the light,
    the outline widths and more, read from the materials themselves, for an engine to rebuild what the .glb does not hold. The fields, the
    shading formula and what is left out: references/look-file.md. Returns look.report(path): the checks of the file against the .glb."""
    import look as lk
    return lk.write(objects, path, glb)


# ------------------------------------------------------------------ lines
def _ink_material(color):
    mat = bpy.data.materials.get('ink ' + color) or bpy.data.materials.new('ink ' + color)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat)                                              # seen from its back it is invisible; that is the whole trick
    face, clear, em, mix, out = n.add('NewGeometry').outputs['Backfacing'], n.add('BsdfTransparent'), n.add('Emission', {'Color': lin(color)}), n.add('MixShader'), n.add('OutputMaterial')
    n.nt.links.new(face, mix.inputs[0]); n.nt.links.new(em.outputs[0], mix.inputs[1]); n.nt.links.new(clear.outputs[0], mix.inputs[2]); n.nt.links.new(mix.outputs[0], out.inputs['Surface'])
    mat.use_backface_culling = True
    mat.use_backface_culling_shadow = True; mat.surface_render_method = 'DITHERED'
    return mat


def ink(obj, width, color='#3a2a35', group=None, taper=None):
    """The outline: a copy of the skin, turned inside out and grown a little, so only its rim shows. Even all round, and it moves with rigs.
    group: a vertex group that scales the width (0 no line). taper=(z0, z1) thins the line toward z1, in the object's own heights.
    For a line of the same thickness on screen at any distance, take width from px()."""
    if not obj.data.materials: raise ValueError(f'{obj.name}: give it its colour before its line')
    mat = _ink_material(color)
    if mat.name not in obj.data.materials: obj.data.materials.append(mat)
    slot = list(obj.data.materials).index(mat)
    if taper and obj.type == 'MESH':
        group = group or 'ink width'
        g = obj.vertex_groups.get(group) or obj.vertex_groups.new(name=group)
        for v in obj.data.vertices: g.add([v.index], max(0.05, min(1, 1 - 0.85 * (v.co.z - taper[0]) / ((taper[1] - taper[0]) or 1))), 'REPLACE')
    old = obj.modifiers.get('ink')
    if old: obj.modifiers.remove(old)
    if obj.type == 'MESH': _drop_shell(obj)
    m = obj.modifiers.new('ink', 'SOLIDIFY')
    m.thickness, m.offset, m.use_flip_normals, m.use_rim = -width, -1, True, False          # grown outward, inside out
    m.offset, m.thickness = 1, width
    m.material_offset = slot
    m.use_quality_normals = True
    if group and obj.type == 'MESH': m.vertex_group = group
    return m


SHELL = 'ink_shell'                                         # a face attribute: 1 on the faces of an outline that ink_mesh put in the mesh


def _drop_shell(obj):
    """Take an outline made by ink_mesh out of the mesh again. Returns how many faces went."""
    me = obj.data
    if SHELL not in me.attributes: return 0
    bm = bmesh.new(); bm.from_mesh(me); mark = bm.faces.layers.int.get(SHELL); gone = [f for f in bm.faces if f[mark]]
    if gone: bmesh.ops.delete(bm, geom=gone, context='FACES'); bm.to_mesh(me)
    bm.free(); me.attributes.remove(me.attributes[SHELL]); me.update()
    for k in ('ink_mesh', 'ink_mesh_scale', 'ink_mesh_taper'):
        if k in obj: del obj[k]
    return len(gone)


def _gap(obj, stored=False):
    """How far an outline that ink_mesh put in a mesh stands off the surface: the median distance, in the object's own units, from the points of
    the shell to the nearest face of the skin, once the modifiers have run, or in the mesh as stored. None when the mesh holds no outline."""
    from mathutils.bvhtree import BVHTree
    ev = None if stored else obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = obj.data if stored else ev.to_mesh()
    try:
        slots = {i for i, m in enumerate(me.materials) if m and m.name.startswith('ink ')}
        shell = [p for p in me.polygons if p.material_index in slots]; skin = [p for p in me.polygons if p.material_index not in slots]
        if not shell or not skin: return None
        tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in skin])
        d = sorted(tree.find_nearest(me.vertices[i].co)[3] for i in {i for p in shell for i in p.vertices})
        return d[len(d) // 2]
    finally:
        if ev: ev.to_mesh_clear()


def ink_mesh(obj, width, color='#3a2a35', group=None, modifiers=False):
    """The outline inside the mesh itself, for a file that leaves Blender. ink() is a modifier, and an exported file holds a modifier only when
    all modifiers are applied, which throws the shape keys away. This adds the shell to the mesh as real faces: a copy of every point, pushed
    out by `width` along its normal and turned inside out, with the ink material, the same vertex groups, and every shape key grown from its
    own shape. A .glb then holds one mesh in two parts that share one skin and one set of shape-key weights, so nothing has to be kept in step
    by the engine. The shell arrives one-sided: an engine that hides back faces shows only its rim.
    It replaces the ink() modifier and an earlier ink_mesh; width 0 only removes. group: a vertex group that scales the width, as in ink().
    Which mesh the width is for has to be said, because a modifier that reshapes the mesh afterwards (Subdivision, Bevel) reshapes the shell too:
    modifiers=False: as wide as asked on the mesh as stored. That is what a file holds when it is written without Apply Modifiers, the only
        way shape keys survive. In Blender's own picture the line is then thinner under such a modifier: cel_check.check measures it.
    modifiers=True: as wide as asked once the object's modifiers have run, for Blender's own picture and for a file written with Apply
        Modifiers. The shell is made wider in the stored mesh to make up for what the modifiers take; cel_check.leaving says what a file
        without them holds. Call it again after changing the modifiers.
    Run mesh_check before this, not after: the shell doubles the point count and is inside out on purpose. Returns the number of faces added."""
    if obj.type != 'MESH': raise ValueError(f'{obj.name}: ink_mesh needs a mesh')
    if not obj.data.materials: raise ValueError(f'{obj.name}: give it its colour before its line')
    old = obj.modifiers.get('ink')
    if old: obj.modifiers.remove(old)
    _drop_shell(obj)
    if not width: return 0
    added = _shell(obj, width, color, group); scale = 1.0
    if modifiers:
        bpy.context.view_layer.update(); base = _gap(obj, stored=True)
        for _ in range(5):                                  # widen the stored shell until the line the modifiers leave is the one asked for
            got = _gap(obj)
            if not got or not base or abs(got / base - 1) < 0.02: break
            scale *= base / got; _drop_shell(obj); added = _shell(obj, width * scale, color, group); bpy.context.view_layer.update()
    obj['ink_mesh'] = float(width); obj['ink_mesh_scale'] = float(scale)
    g = obj.vertex_groups.get(group) if group else None
    w = [next((x.weight for x in v.groups if x.group == g.index), 0.0) for v in obj.data.vertices] if g else [1.0]
    obj['ink_mesh_taper'] = [min(w), max(w)]                  # the look file says when a line varies, and a mesh alone does not show it well
    return added


def _shell(obj, width, color, group):
    me = obj.data; mat = _ink_material(color)
    if mat.name not in me.materials: me.materials.append(mat)
    slot = list(me.materials).index(mat)
    keys = me.shape_keys.key_blocks if me.shape_keys else None
    normals = {kb.name: kb.normals_vertex_get() for kb in keys} if keys else None      # each shape grows along its own normals, so a smile keeps an even line
    rest = [v.normal.copy() for v in me.vertices]           # one normal a point, shared by its faces: the shell cannot tear at a hard edge
    g = obj.vertex_groups.get(group) if group else None
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    mark = bm.faces.layers.int.new(SHELL); dl = bm.verts.layers.deform.active
    src = [v for v in bm.verts if v.link_faces]              # a loose point or edge has no surface to outline, and would stay behind when the shell is taken out
    w = [width * ((v[dl].get(g.index, 0.0) if dl else 0.0) if g else 1.0) for v in bm.verts]
    made = bmesh.ops.duplicate(bm, geom=src + [e for e in bm.edges if e.link_faces] + bm.faces[:]); twin = made['vert_map']
    faces = [f for f in made['geom'] if isinstance(f, bmesh.types.BMFace)]
    if keys:
        for kb in keys:
            sl = bm.verts.layers.shape[kb.name]; n = normals[kb.name]
            for v in src: twin[v][sl] = v[sl] + Vector(n[3 * v.index:3 * v.index + 3]) * w[v.index]
        first = bm.verts.layers.shape[keys[0].name]
        for v in src: twin[v].co = twin[v][first]         # the mesh's own points are the first shape
    else:
        for v in src: twin[v].co = v.co + rest[v.index] * w[v.index]
    bmesh.ops.reverse_faces(bm, faces=faces)
    for f in faces: f.material_index = slot; f[mark] = 1
    bm.to_mesh(me); bm.free(); me.update()
    return len(faces)


def px(pixels, at, cam=None):
    """World width that shows as this many pixels at the point `at`. 2 to 3 px at 1080 lines is a clean anime line; 5 to 6 is a sticker."""
    sc = bpy.context.scene; cam = cam or sc.camera; r = sc.render
    w, h = r.resolution_x, r.resolution_y
    if cam.data.type == 'ORTHO': return pixels * cam.data.ortho_scale / max(w, h)
    at = at.matrix_world.translation if hasattr(at, 'matrix_world') else Vector(at)
    d = -(cam.matrix_world.inverted() @ at).z
    return pixels * d * cam.data.sensor_width / cam.data.lens / max(w, h)


def creases(obj, width, angle=40, color='#3a2a35', material_edges=True, lift=0.3, only=None):
    """Lines inside the form: along edges sharper than `angle` and where one material meets another. Drawn as thin tapered cords, so they thin
    out at their ends the way a pen does. only=function(edge middle) picks which to keep: fewer lines nearly always look better."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    was = [(m, m.show_viewport) for m in obj.modifiers if m.name == 'ink']
    for m, _ in was: m.show_viewport = False
    dg.update(); ev = obj.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); ev.to_mesh_clear()
    for m, s in was: m.show_viewport = s
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max(obj.dimensions) * 1e-5)
    bm.normal_update()
    pick = {e for e in bm.edges if len(e.link_faces) == 2 and (e.calc_face_angle(0) > math.radians(angle) or (material_edges and e.link_faces[0].material_index != e.link_faces[1].material_index))
            and (only is None or only((e.verts[0].co + e.verts[1].co) / 2))}
    cu = bpy.data.curves.new(obj.name + ' lines', 'CURVE'); cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = '3D', width / 2, 1, True
    while pick:                                             # chain loose edges into long strokes
        e = pick.pop(); chain = [e.verts[0], e.verts[1]]
        for end in (1, 0):
            while True:
                v, prev = (chain[-1], chain[-2]) if end else (chain[0], chain[1])
                best = None
                for x in v.link_edges:
                    if x in pick:
                        o = x.other_vert(v); c = (v.co - prev.co).normalized().dot((o.co - v.co).normalized()) if (o.co - v.co).length else -1
                        if c > 0.5 and (best is None or c > best[0]): best = (c, x, o)
                if not best: break
                pick.discard(best[1]); chain.append(best[2]) if end else chain.insert(0, best[2])
        closed = chain[0] is chain[-1] and len(chain) > 3
        if closed: chain.pop()
        sp = cu.splines.new('POLY'); sp.points.add(len(chain) - 1); sp.use_cyclic_u = closed
        L = len(chain)
        for i, v in enumerate(chain):
            sp.points[i].co = (*(v.co + v.normal * width * lift), 1)
            sp.points[i].radius = 1 if closed or L < 4 else max(0.15, min(1, 5 * i / (L - 1), 5 * (L - 1 - i) / (L - 1)))
    bm.free()
    o = bpy.data.objects.new(obj.name + ' lines', cu); bpy.context.scene.collection.objects.link(o)
    o.parent = obj; cu.materials.append(flat('line ' + color, color))
    return o


# ------------------------------------------------------------------ the shape of the shadows
def round_normals(obj, centre=None, amount=1.0, squash=(1, 1, 1), box=False, mask=None, chin=0.0, widths=(), smooth=0):
    """Shade the object as if it were a simple ball or egg, whatever its real bumps. Faces, hair and foliage need this: their own normals break
    the light into crumbs, and a clean single shadow edge is what reads as drawn. The normals are custom normals: they leave in a .glb.

    For a face, as on an egg (after the shading of aVersionOfReality's box and of anime-pilot; object space, the face looking to -Y):
    box=True takes the egg from the object's bounds, whatever the mesh. mask(point, normal) -> 0 keeps the mesh's own normal, 1 takes the egg's
    (figure: head.face_mask keeps back, ears and the underside of the chin). chin turns the lowest third downward, so that chin and jaw turn
    from a high light (0.4 is a start). widths: (height, factor) pairs, heights from 0 at the bottom of the object to 1 at its top: over 1 the
    shade at that height comes sooner from the sides, under 1 later. smooth: rounds of averaging each normal with its neighbours', over
    the whole mesh, masked or not: small waves in the shade's edge go (at the crown and sides too), cheek and nose stay (10 to 40 on a head
    of some 13,000 points)."""
    if not isinstance(smooth, int) or smooth < 0: raise ValueError(f'round_normals: smooth={smooth!r} is a number of rounds, 0 or more')
    if not isinstance(widths, (tuple, list)) or not all(isinstance(w, (tuple, list)) and len(w) == 2 for w in widths): raise ValueError(f'round_normals: widths={widths!r} is a list of (height, factor) pairs')
    me = obj.data; co = [v.co for v in me.vertices]
    kept = me.attributes.get('skin normal')           # a point that a shape key will move elsewhere (the lids of eye_set) is shaded as the skin it was cut from
    own = lambda i, n: Vector(kept.data[i].vector) if kept and Vector(kept.data[i].vector).length > .5 else n
    low, high = (Vector(g(p[i] for p in co) for i in range(3)) for g in (min, max))
    if box:
        c = (low + high) / 2 if centre is None else Vector(centre); squash = tuple(max((high[i] - low[i]) / 2, 1e-9) * squash[i] for i in range(3))
    else: c = Vector(centre) if centre is not None else sum(co, Vector()) / len(co)
    steps = sorted(widths); out = []
    for i, v in enumerate(me.vertices):
        d = v.co - c; d = Vector((d.x / squash[0], d.y / squash[1], d.z / squash[2]))
        h = (v.co.z - low.z) / max(high.z - low.z, 1e-9)
        if steps:
            k = next((k for k, (at, _) in enumerate(steps) if h <= at), len(steps)); (a, f), (b, g) = steps[max(k - 1, 0)], steps[min(k, len(steps) - 1)]
            d.x *= f + (g - f) * max(0.0, min(1.0, (h - a) / (b - a))) if b > a else f
        d.normalize()
        if chin and h < 1 / 3: t = 1 - 3 * h; d.z -= chin * t * t * (3 - 2 * t); d.normalize()
        normal = own(i, v.normal)
        share = amount if mask is None else amount * max(0.0, min(1.0, mask(v.co, normal)))
        out.append(normal.lerp(d, share).normalized())
    near = [[] for _ in out]
    for a, b in (e.vertices for e in me.edges) if smooth else ():
        near[a].append(b); near[b].append(a)
    for _ in range(smooth):
        out = [(n + sum((out[j] for j in near[i]), Vector()) / len(near[i])).normalized() if near[i] else n for i, n in enumerate(out)]
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(out)
    return obj


def paint(obj, value, name='shade'):
    """Write the grey map that toon(paint=name) reads. value(point, normal) -> 0 always in shadow, 0.5 leave it to the light, 1 always lit."""
    a = obj.data.attributes.get(name) or obj.data.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', [value(v.co, v.normal) for v in obj.data.vertices])
    return obj


# ------------------------------------------------------------------ backgrounds
def sky(top='#4fa3e0', horizon='#d9f0f5', middle=None, low=0.42, high=0.80):
    """A painted sky across the picture, top to bottom of the frame, that stays put when the camera turns."""
    sc = bpy.context.scene; w = sc.world or bpy.data.worlds.new('World'); sc.world = w
    if hasattr(w, 'use_nodes') and not w.use_nodes: w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new
    co, sep, ramp, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeValToRGB'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    e = ramp.color_ramp.elements; ramp.color_ramp.interpolation = 'EASE'
    e[0].position, e[0].color, e[1].position, e[1].color = low, lin(horizon), high, lin(top)
    if middle: x = e.new((low + high) / 2); x.color = lin(middle)
    for a, b in ((co.outputs['Window'], sep.inputs[0]), (sep.outputs['Y'], ramp.inputs[0]), (ramp.outputs[0], bg.inputs[0]), (bg.outputs[0], out.inputs[0])): nt.links.new(a, b)


def cloud(name, at, size, color='#ffffff', shadow='#bcd3ea', seed=0, puffs=22, tall=0.62, haze=None, light=LIGHT):
    """A cumulus: a heap of balls, big in the middle and small at the rim, cut flat underneath. It is shaded half as one round mass and half
    as separate puffs, so the shadow is one clean shape with a cauliflower edge. haze: (colour) washes the base into the sky."""
    import random
    from mathutils import Matrix
    r = random.Random(seed); bm = bmesh.new()
    for i in range(puffs):
        x = r.uniform(-1, 1); h = (1 - x * x) ** 0.75 * tall
        z = r.uniform(0.0, 1.0) ** 0.8 * h
        k = 0.12 + 0.24 * (1 - abs(x)) * (1 - 0.55 * z / max(tall, .01)) + r.uniform(0, 0.07)
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=k, matrix=Matrix.Translation((x, r.uniform(-0.18, 0.18) - 0.10 * (1 - z / max(tall, .01)), z)))
    for v in bm.verts:
        if v.co.z < 0: v.co.z *= 0.10
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.location, o.scale = at, (size,) * 3
    round_normals(o, (0, 0.1, 0.12 * tall), 0.42)
    z0 = Vector(at).z
    me.materials.append(toon(name, color, shadow, at=0.16, soft=0.03, light=light, fade=(haze, z0 + size * tall * 0.75, z0 - size * 0.05) if haze else None))
    return o
