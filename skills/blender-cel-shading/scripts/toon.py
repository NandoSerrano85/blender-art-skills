"""A cel-shading kit: flat tones with chosen shadow colours, ink lines that behave, and lighting that is decided by the artist.

    import toon as t
    t.setup()                                               # Eevee, exact colours, one sample is enough
    t.light((-0.5, -0.7, 0.6))                              # one direction for the whole picture
    red = t.toon('red', '#e2574c')                          # the shadow colour is worked out, or give your own
    t.ink(obj, 0.012);  t.creases(obj, 0.008)               # outline, then the lines inside the form
    t.ink_mesh(obj, 0.012)                                  # the outline as a mesh of its own, for a file that leaves Blender

None of these materials is inside an exported .glb or .fbx: the tones are worked out from the light, in Blender. What a file can carry is in references/pitfalls.md, "Leaving Blender".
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
         fade=None, cast=False, texture=None, texture_scale=1.0, band=None, light=LIGHT, paint=None):
    """One flat material.
    at: where light turns to shadow (-1 all lit, 0 half, 1 all shadow). soft: 0.01 a clean edge, 0.15 an airbrushed one.
    deep: a third, darkest tone. shine: a hard highlight (1 for glass and hair, 0.4 for plastic). rim: a lit edge on the light side.
    fade: (colour, z_low, z_high), a soft wash up the object in world height, like an airbrush over the cel.
    cast=True lets other objects throw shadows on it: Eevee only, and light(..., cast=True) must be on. texture: 'hatch', 'dots' or 'brush', drawn in the shadow or on the edge.
    paint: name of a grey vertex colour, 0.5 neutral, that pushes parts into light or shadow whatever the lamp does.
    band: (z, height, colour) the jagged halo of light on anime hair."""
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
    dark = shadow or shadow_of(color)
    col = n.mix(tone, dark, color)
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
    mat['cel'] = {'base': color, 'shadow': dark, 'at': float(at), 'soft': float(soft)}     # a file that leaves Blender holds none of this: see material_check
    return mat


def flat(name, color, strength=1.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat); em, out = n.add('Emission', {'Color': lin(color), 'Strength': strength}), n.add('OutputMaterial')
    n.nt.links.new(em.outputs[0], out.inputs['Surface'])
    return mat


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
    m = obj.modifiers.new('ink', 'SOLIDIFY')
    m.thickness, m.offset, m.use_flip_normals, m.use_rim = -width, -1, True, False          # grown outward, inside out
    m.offset, m.thickness = 1, width
    m.material_offset = slot
    m.use_quality_normals = True
    if group and obj.type == 'MESH': m.vertex_group = group
    return m


def ink_mesh(obj, width, color='#3a2a35', group=None):
    """The outline as a mesh of its own, for a file that leaves Blender. ink() is a modifier, and an exported file holds a modifier only when
    all modifiers are applied, which throws the shape keys away. This makes a second object, '<name> ink': the same points pushed out by `width`
    along their normals, turned inside out, with the same vertex groups, the same Armature modifier and the same shape keys, each grown from its own
    shape. Exported as it is, both objects keep their shape keys, and the shell arrives one-sided, so an engine that hides back faces shows only
    its rim. It replaces the ink() modifier on obj. In Blender the shell's shape keys follow obj's through drivers; drivers are not exported,
    so an engine has to set the same weights on both meshes. group: a vertex group that scales the width, as in ink(). Returns the new object."""
    if obj.type != 'MESH': raise ValueError(f'{obj.name}: ink_mesh needs a mesh')
    old = obj.modifiers.get('ink')
    if old: obj.modifiers.remove(old)
    shell = obj.copy(); shell.data = obj.data.copy(); shell.name = shell.data.name = obj.name + ' ink'
    for c in (obj.users_collection or [bpy.context.scene.collection]): c.objects.link(shell)
    me = shell.data; me.materials.clear(); me.materials.append(_ink_material(color))
    g = obj.vertex_groups.get(group) if group else None

    def scale(i):
        if g is None: return 1.0
        try: return g.weight(i)
        except RuntimeError: return 0.0
    w = [width * scale(v.index) for v in me.vertices]
    keys = me.shape_keys.key_blocks if me.shape_keys else None
    if keys:
        for kb in keys:
            N = kb.normals_vertex_get()                     # each shape grows along its own normals, so a smile keeps an even line
            for i, d in enumerate(kb.data): d.co = d.co + Vector(N[3 * i:3 * i + 3]) * w[i]
        for v in me.vertices: v.co = keys[0].data[v.index].co     # the mesh's own points are the first shape
        for kb in keys[1:]:                                 # the shell follows the face it is drawn round
            f = kb.driver_add('value').driver; f.type = 'AVERAGE'
            var = f.variables.new(); var.type = 'SINGLE_PROP'; var.targets[0].id_type, var.targets[0].id = 'KEY', obj.data.shape_keys; var.targets[0].data_path = f'key_blocks["{kb.name}"].value'
    else:
        for v in me.vertices: v.co = v.co + v.normal * w[v.index]
    me.flip_normals(); me.update()
    return shell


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
def round_normals(obj, centre=None, amount=1.0, squash=(1, 1, 1)):
    """Shade the object as if it were a simple ball or egg, whatever its real bumps. Faces, hair and foliage need this: their own normals break
    the light into crumbs, and a clean single shadow edge is what reads as drawn."""
    me = obj.data; c = Vector(centre) if centre is not None else sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    out = []
    for v in me.vertices:
        d = v.co - c; d = Vector((d.x / squash[0], d.y / squash[1], d.z / squash[2])).normalized()
        out.append(v.normal.lerp(d, amount).normalized())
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
