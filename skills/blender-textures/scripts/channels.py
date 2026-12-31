"""Read one property of a material (its colour, its roughness, how metallic it is ...) as something that can be baked, whatever shaders and
node groups the material is built from.

    import channels
    channels.read(mat, 'metallic')                  # the number when it is the same everywhere, channels.VARIES when it is not
    with channels.doubles(mats, 'metallic') as of:  # {material: a stand-in that shows only this property, as light}
        slot.material = of[slot.material]           # bake with type='EMIT', then put the material back

Blender's own bake passes answer for the light that comes back, not for the property: a metal has no diffuse colour, glass bakes black, and
alpha under 1 mixes black into every pass. So the shader graph is walked from the output instead, through Mix Shader (by its factor), Add Shader and node
groups at any depth, and the property is worked out beside it. The material itself is never touched: everything happens on a copy.
"""
import contextlib
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'channels.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')

VARIES = 'varies'                                           # not the same all over: it takes a picture
FACING = 'facing'                                           # an unlinked Normal input: the way the surface itself faces
NEUTRAL = {'color': (0.0, 0.0, 0.0), 'roughness': 1.0, 'metallic': 0.0, 'alpha': 1.0, 'transmission': 0.0, 'emission': (0.0, 0.0, 0.0), 'normal': FACING}
SOCKET = {'color': 'NodeSocketColor', 'emission': 'NodeSocketColor', 'normal': 'NodeSocketVector'}

PRINCIPLED = {'color': 'Base Color', 'roughness': 'Roughness', 'metallic': 'Metallic', 'alpha': 'Alpha', 'transmission': 'Transmission Weight', 'normal': 'Normal'}
PLAIN = {'color': 'Color', 'metallic': 0.0, 'alpha': 1.0, 'transmission': 0.0, 'normal': 'Normal'}      # a name is an input, a number stands for itself
SHADERS = {                                                 # what each shader says about each property; what is missing here it has no say in
    'BSDF_PRINCIPLED': PRINCIPLED,
    'BSDF_DIFFUSE': {**PLAIN, 'roughness': 1.0},
    'BSDF_GLOSSY': {**PLAIN, 'roughness': 'Roughness', 'metallic': 1.0},
    'BSDF_METALLIC': {**PLAIN, 'color': 'Base Color', 'roughness': 'Roughness', 'metallic': 1.0},
    'BSDF_GLASS': {**PLAIN, 'roughness': 'Roughness', 'transmission': 1.0},
    'BSDF_REFRACTION': {**PLAIN, 'roughness': 'Roughness', 'transmission': 1.0},
    'BSDF_TRANSLUCENT': {**PLAIN, 'roughness': 1.0},
    'BSDF_SHEEN': {**PLAIN, 'roughness': 1.0},
    'BSDF_TOON': {**PLAIN, 'roughness': 1.0},
    'SUBSURFACE_SCATTERING': {**PLAIN, 'roughness': 1.0},
    'BSDF_TRANSPARENT': {'alpha': 0.0},
    'EMISSION': {'metallic': 0.0, 'transmission': 0.0},
}

GLASS = ('BSDF_GLASS', 'BSDF_REFRACTION')


class _Double:
    """A copy of a material on which one property is worked out. gone: the copies of node groups made on the way. unknown: shaders it cannot read."""

    def __init__(self, mat, kind):
        self.mat, self.kind, self.gone, self.unknown = mat.copy(), kind, [], set()
        nt = self.mat.node_tree
        self.end = nt.get_output_node('CYCLES') if nt else None
        self.value = self.through(nt, self.end.inputs['Surface'], ()) if self.end else None

    def remove(self):
        bpy.data.materials.remove(self.mat)
        for g in reversed(self.gone): bpy.data.node_groups.remove(g)

    # ---- the walk. Every step returns None (no say), a number or colour (the same everywhere), FACING, or a socket of the tree it was asked in
    def through(self, nt, sock, path):
        """The property of the shader that is linked into this socket."""
        links = [l for l in sock.links if l.is_valid and not l.is_muted]
        return self.of(nt, links[0].from_node, links[0].from_socket, path) if links else None

    def of(self, nt, n, out, path):
        shaders = [s for s in n.inputs if s.type == 'SHADER']
        if n.mute or n.type == 'REROUTE': return next((self.through(nt, s, path) for s in shaders or n.inputs[:1] if s.links), None)
        if n.type == 'MIX_SHADER': return self.mixed(nt, _value(n.inputs[0], path), *(self.through(nt, s, path) for s in shaders))
        if n.type == 'ADD_SHADER': return self.added(nt, *(self.through(nt, s, path) for s in shaders))
        if n.type == 'GROUP' and n.node_tree: return self.inside(n, out, path)
        if n.type == 'GROUP_INPUT' and path: return self.outside(nt, n, out, path)
        return self.leaf(nt, n, path)

    def leaf(self, nt, n, path):
        k = self.kind
        if n.type not in SHADERS: self.unknown.add(n.bl_label); return None
        if k == 'emission':
            if n.type == 'BSDF_PRINCIPLED': return self.scaled(nt, _value(n.inputs['Emission Color'], path), _value(n.inputs['Emission Strength'], path))
            return self.scaled(nt, _value(n.inputs['Color'], path), _value(n.inputs['Strength'], path)) if n.type == 'EMISSION' else None
        if k not in NEUTRAL:                                # an input of the Principled shader by its own name; how glass bends light is asked of glass too
            return _value(n.inputs[k], path) if k in n.inputs and (n.type == 'BSDF_PRINCIPLED' or k == 'IOR' and n.type in GLASS) else None
        says = SHADERS[n.type].get(k)
        if not isinstance(says, str): return says
        s = n.inputs[says]
        return FACING if k == 'normal' and not s.links else _value(s, path if k != 'normal' else None)

    def inside(self, n, out, path):
        """The property at an output of a node group: worked out in a copy of the group and led out through a socket of its own."""
        if n.node_tree not in self.gone: n.node_tree = n.node_tree.copy(); self.gone.append(n.node_tree)
        inner = n.node_tree; end = next((x for x in inner.nodes if x.type == 'GROUP_OUTPUT' and x.is_active_output), None)
        into = next((s for s in end.inputs if s.identifier == out.identifier), None) if end else None
        got = self.through(inner, into, path + ((n, n.id_data),)) if into else None
        if not isinstance(got, bpy.types.NodeSocket): return got
        door = inner.interface.new_socket('bake ' + self.kind, in_out='OUTPUT', socket_type=SOCKET.get(self.kind, 'NodeSocketFloat'))
        inner.links.new(got, next(s for s in end.inputs if s.identifier == door.identifier))
        return next(s for s in n.outputs if s.identifier == door.identifier)

    def outside(self, nt, n, out, path):
        """A shader that is handed into a group: the property is worked out where the shader is, and led in."""
        group, tree = path[-1]
        got = self.through(tree, next(s for s in group.inputs if s.identifier == out.identifier), path[:-1])
        if not isinstance(got, bpy.types.NodeSocket): return got
        door = nt.interface.new_socket('bake in ' + self.kind, in_out='INPUT', socket_type=SOCKET.get(self.kind, 'NodeSocketFloat'))
        tree.links.new(got, next(s for s in group.inputs if s.identifier == door.identifier))
        return next(s for s in n.outputs if s.identifier == door.identifier)

    # ---- arithmetic between two shaders
    def mixed(self, nt, part, a, b):
        if self.kind == 'emission': a, b = (NEUTRAL['emission'] if x is None else x for x in (a, b))
        if a is None or b is None: return b if a is None else a
        if isinstance(part, float) and part <= 0 or isinstance(a, (float, tuple)) and a == b or a is FACING and b is FACING: return a
        if isinstance(part, float) and part >= 1: return b
        if all(isinstance(v, float) for v in (part, a, b)): return a + (b - a) * part
        x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'VECTOR' if self.kind == 'normal' else 'RGBA' if _wide(a, b) else 'FLOAT'
        i, j, o = {'FLOAT': (2, 3, 0), 'VECTOR': (4, 5, 1), 'RGBA': (6, 7, 2)}[x.data_type]
        for s, v in ((x.inputs[0], part), (x.inputs[i], a), (x.inputs[j], b)): _put(nt, s, v)
        return x.outputs[o]

    def added(self, nt, a, b):
        if a is None or b is None: return b if a is None else a
        if self.kind in ('alpha', 'transmission') and isinstance(a, float) and isinstance(b, float): return max(a, b)
        if self.kind != 'emission': return a                # diffuse with a gloss on top: the first shader is the body
        x = nt.nodes.new('ShaderNodeVectorMath'); x.operation = 'ADD'; _put(nt, x.inputs[0], a); _put(nt, x.inputs[1], b)
        return x.outputs[0]

    def scaled(self, nt, colour, strength):
        if strength == 0 or colour == (0.0, 0.0, 0.0): return NEUTRAL['emission']
        if isinstance(strength, float) and isinstance(colour, tuple): return tuple(c * strength for c in colour)
        x = nt.nodes.new('ShaderNodeVectorMath'); x.operation = 'SCALE'; _put(nt, x.inputs[0], colour); _put(nt, x.inputs['Scale'], strength)
        return x.outputs[0]

    # ---- the stand-in
    def show(self, kind, vary=0.0):
        """Wire the output of the copy to what was found. Light and occlusion have no value of their own: they see a white, solid surface."""
        nt = self.mat.node_tree
        if not self.end: self.end = nt.nodes.new('ShaderNodeOutputMaterial')
        for s in ('Volume',):
            for l in list(self.end.inputs[s].links): nt.links.remove(l)
        if self.kind == 'normal':
            x = nt.nodes.new('ShaderNodeBsdfDiffuse'); x.inputs['Color'].default_value = (1, 1, 1, 1)
            if isinstance(self.value, bpy.types.NodeSocket): nt.links.new(self.value, x.inputs['Normal'])
        else:
            x = nt.nodes.new('ShaderNodeEmission'); v = NEUTRAL[self.kind] if self.value is None else self.value
            if kind == 'roughness' and vary and isinstance(v, float): v = _uneven(nt, v, vary)
            _put(nt, x.inputs['Color'], 1.0 if kind == 'hit' else v)
        nt.links.new(x.outputs[0], self.end.inputs['Surface'])
        return self.mat


def _value(sock, path=None):
    """What an input holds: its own value as a number or a colour, or the socket that feeds it. With path (the groups it lies in) one number that comes
    from a Value or RGB node, through reroutes and in and out of groups, is that number and not a socket: it does not vary."""
    for l in sock.links:
        if l.is_valid and not l.is_muted:
            v = _constant(l, path) if path is not None else None
            return l.from_socket if v is None else _as(sock, v)
    return _plain(sock.default_value)


def _constant(link, path):
    """The one number or colour that comes down this link, or None when it is worked out."""
    n, out = link.from_node, link.from_socket
    if n.mute: return None
    if n.type in ('VALUE', 'RGB'): return _plain(out.default_value)
    if n.type == 'REROUTE': into, path = n.inputs[0], path
    elif n.type == 'GROUP_INPUT' and path: into, path = next((s for s in path[-1][0].inputs if s.identifier == out.identifier), None), path[:-1]
    elif n.type == 'GROUP' and n.node_tree:
        end = next((x for x in n.node_tree.nodes if x.type == 'GROUP_OUTPUT' and x.is_active_output), None)
        into, path = next((s for s in end.inputs if s.identifier == out.identifier), None) if end else None, path + ((n, n.id_data),)
    else: return None
    if into is None or n.type == 'REROUTE' and not into.links: return None
    v = _value(into, path); return None if isinstance(v, bpy.types.NodeSocket) else v


def _plain(v): return float(v) if isinstance(v, (int, float)) else tuple(float(x) for x in v)[:3]


def _as(sock, v):
    """A number for a colour input, or a colour for a number input, the way Blender turns one into the other."""
    if sock.type in ('VALUE', 'INT', 'BOOLEAN'): return v if isinstance(v, float) else .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    return (v,) * 3 if isinstance(v, float) else v


def _wide(*values): return any(isinstance(v, tuple) or isinstance(v, bpy.types.NodeSocket) and v.type in ('RGBA', 'VECTOR') for v in values)


def _put(nt, sock, v):
    """Give an input a value or a link."""
    if v is FACING: v = nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal']
    if isinstance(v, bpy.types.NodeSocket): nt.links.new(v, sock); return
    if isinstance(sock.default_value, float): sock.default_value = v if isinstance(v, float) else sum(v) / 3
    else: n = len(sock.default_value); sock.default_value = ((v,) * 3 if isinstance(v, float) else v) + (1.0,) * (n - 3)


def _uneven(nt, value, amount):
    """One number made fine and uneven: hands, dust and wear leave no surface even. Patches of some centimetres, and grain of some millimetres."""
    co = nt.nodes.new('ShaderNodeTexCoord'); total = value
    for scale, part in ((14, .6), (160, .4)):
        x = nt.nodes.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = 3
        nt.links.new(co.outputs['Object'], x.inputs['Vector'])
        y = nt.nodes.new('ShaderNodeMath'); y.operation = 'MULTIPLY_ADD'; nt.links.new(x.outputs[0], y.inputs[0])
        y.inputs[1].default_value = amount * 4 * part; y.inputs[2].default_value = -amount * 2 * part
        z = nt.nodes.new('ShaderNodeMath'); z.use_clamp = scale == 160; _put(nt, z.inputs[0], total); nt.links.new(y.outputs[0], z.inputs[1])
        total = z.outputs[0]
    return total


def read(mat, kind):
    """The value of a property when it is the same all over (a number, or red, green and blue), VARIES when it is not, None when no shader of
    the material has a say in it. kind: a key of NEUTRAL, or the name of an input of the Principled shader ('Coat Weight')."""
    d = _Double(mat, kind)
    try: return VARIES if isinstance(d.value, bpy.types.NodeSocket) else d.value
    finally: d.remove()


def unread(mat):
    """The names of shaders in this material that no property can be read from (a holdout, a hair shader): a bake leaves them out."""
    d = _Double(mat, 'color')
    try: return sorted(d.unknown)
    finally: d.remove()


def filled(mat):
    """The name of the shader that fills the inside of this material (smoke, tinted glass), or None. No picture can hold it."""
    end = mat.node_tree.get_output_node('CYCLES') if mat.node_tree else None
    link = next((l for l in end.inputs['Volume'].links if l.is_valid and not l.is_muted), None) if end else None
    return link.from_node.bl_label if link else None


@contextlib.contextmanager
def doubles(materials, kind, vary=0.0):
    """{material: its stand-in} for the time of a bake. kind: a key of NEUTRAL, 'ao' (white and solid, with its bumps) or 'hit' (all white: where
    rays arrive). vary: how much a roughness that is one number is made uneven."""
    made = {}
    try:
        for m in materials:
            made[m] = _Double(m, {'ao': 'normal', 'hit': 'color'}.get(kind, kind)); made[m].show(kind, vary)
        yield {m: d.mat for m, d in made.items()}
    finally:
        for d in made.values(): d.remove()
