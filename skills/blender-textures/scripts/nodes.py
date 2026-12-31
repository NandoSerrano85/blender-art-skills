"""A small helper that makes shader node setups readable. Used by pbr.py and procedural.py.
    n = Nodes('clay');  wear = n.noise(scale=8);  n.bsdf(base=n.mix(wear, '#b5653f', '#d58a5e'), rough=.8, bump=(wear, .1))"""
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'nodes.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')


def lin(c):
    """'#rrggbb' as painters pick it -> the linear RGBA that Blender's inputs expect. Tuples are passed through as linear."""
    if isinstance(c, str):
        v = [int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v) + (1.0,)
    return tuple(c) if len(c) == 4 else tuple(c) + (1.0,)


class Nodes:
    def __init__(self, name):
        old = bpy.data.materials.get(name)
        self.mat = old or bpy.data.materials.new(name)
        if hasattr(self.mat, 'use_nodes') and not self.mat.use_nodes: self.mat.use_nodes = True      # use_nodes is deprecated in Blender 5 and due to go in 6: asked for, not assumed. The same test in the other scripts is for the same reason
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new('ShaderNodeOutputMaterial')
        self._co = None

    @classmethod
    def on(cls, mat):
        """Go on with a material that is there already, without clearing it. `shader` is its Principled BSDF, or None."""
        n = cls.__new__(cls); n.mat, n.nt, n._co = mat, mat.node_tree, None
        n.out = next((x for x in n.nt.nodes if x.type == 'OUTPUT_MATERIAL'), None); n.shader = next((x for x in n.nt.nodes if x.type == 'BSDF_PRINCIPLED'), None); return n

    def add(self, kind, inputs=None, **props):
        n = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inputs or {}).items(): self.put(n, k, v)
        return n

    def put(self, node, socket, v):
        if v is None: return
        s = node.inputs[socket]
        if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, s)
        elif isinstance(v, bpy.types.Node): self.nt.links.new(v.outputs[0], s)
        elif isinstance(v, str) or (hasattr(v, '__len__') and s.type == 'RGBA'): s.default_value = lin(v)
        else: s.default_value = v

    # --- coordinates: object space in metres, so patterns keep their real size and do not need UVs
    @property
    def co(self):
        if self._co is None: self._co = self.add('TexCoord').outputs['Object']
        return self._co

    def scaled(self, x=1, y=1, z=1, rot=(0, 0, 0), co=None):
        return self.add('Mapping', {'Vector': co or self.co, 'Scale': (x, y, z), 'Rotation': rot}).outputs[0]

    def noise(self, scale=5, detail=4, rough=0.55, warp=0.0, co=None):
        return self.add('TexNoise', {'Vector': co or self.co, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': warp}).outputs[0]

    def cells(self, scale=5, feature='F1', random=1.0, co=None):
        return self.add('TexVoronoi', {'Vector': co or self.co, 'Scale': scale, 'Randomness': random}, feature=feature).outputs['Distance']

    def wave(self, scale=5, warp=2, detail=2, dscale=1, direction='X', kind='BANDS', profile='SIN', co=None):
        n = self.add('TexWave', {'Vector': co or self.co, 'Scale': scale, 'Distortion': warp, 'Detail': detail, 'Detail Scale': dscale}, wave_type=kind, wave_profile=profile)
        if kind == 'BANDS': n.bands_direction = direction
        else: n.rings_direction = direction
        return n.outputs['Fac'] if 'Fac' in n.outputs else n.outputs[1]

    def visible(self, width):
        """1 while a detail this wide (metres) covers four pixels or more, 0 once it is under two. Multiply fine patterns by it: threads and
        brush marks smaller than a pixel turn into false stripes. It follows the camera and the picture size by itself."""
        v = self.add('Value'); v.outputs[0].default_value = 2600
        d = v.outputs[0].driver_add('default_value').driver; d.type, d.expression = 'SCRIPTED', 'w * p / 100 * l / 36'
        for k, path in (('w', 'render.resolution_x'), ('p', 'render.resolution_percentage'), ('l', 'camera.data.lens')):
            x = d.variables.new(); x.name, x.type = k, 'CONTEXT_PROP'
            x.targets[0].context_property, x.targets[0].data_path = 'ACTIVE_SCENE', path
        px = self.math('DIVIDE', self.math('MULTIPLY', v.outputs[0], width), self.add('CameraData').outputs['View Distance'])
        return self.ramp(px, 2.0, 4.0)

    # --- arithmetic and colour
    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.add('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if i < len(n.inputs): self.put(n, i, v)
        return n.outputs[0]

    def ramp(self, v, lo, hi, a=0.0, b=1.0):
        """Stretch v so that lo..hi becomes a..b, clamped, with soft ends."""
        n = self.add('MapRange', {'Value': v, 'From Min': lo, 'From Max': hi, 'To Min': a, 'To Max': b}, interpolation_type='SMOOTHSTEP')
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.add('Mix', data_type='RGBA', blend_type=blend)
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v if i == 0 else lin(v)
        return n.outputs[2]

    def edges(self, width=0.004):
        """1 on exposed edges and corners, 0 on flat areas and in the dents. Cycles only: Eevee gives a flat value."""
        p = self.add('NewGeometry').outputs['Pointiness']
        return self.ramp(p, 0.50, 0.56)

    def corners(self, width=0.004):
        """1 where an edge or corner sticks out, within `width` metres of it, 0 on flat areas and in dents. Unlike edges() it does not depend on
        how dense the mesh is. Cycles only (it bakes): Eevee gives 0."""
        geo = self.add('NewGeometry'); off = self.math('SUBTRACT', 1.0, self.add('VectorMath', {0: self.add('Bevel', {'Radius': width}, samples=8), 1: geo.outputs['Normal']}, operation='DOT_PRODUCT').outputs['Value'])
        open_ = self.ramp(self.add('AmbientOcclusion', {'Distance': width * 3}, samples=8).outputs['AO'], 0.55, 0.85)
        return self.math('MULTIPLY', self.ramp(off, 0.01, 0.10), open_)

    def crevices(self, distance=0.05):
        """1 in corners and gaps, 0 in the open. Works in both engines."""
        ao = self.add('AmbientOcclusion', {'Distance': distance}).outputs['AO']
        return self.ramp(ao, 0.95, 0.35)

    def bsdf(self, base, rough=0.5, metal=0.0, bump=None, normal=None, **more):
        """Finish with a Principled BSDF. bump is (height, depth in metres) or a list of them, coarse first."""
        n = self.add('BsdfPrincipled')
        self.put(n, 'Base Color', base); self.put(n, 'Roughness', rough); self.put(n, 'Metallic', metal)
        for h, depth in (bump if isinstance(bump, list) else [bump] if bump else []):
            b = self.add('Bump', {'Height': h, 'Distance': depth, 'Strength': 1.0})
            if normal is not None: self.put(b, 'Normal', normal)
            normal = b.outputs[0]
        if normal is not None: self.put(n, 'Normal', normal)
        for k, v in more.items():
            k = {'coat': 'Coat Weight', 'coat_rough': 'Coat Roughness', 'sheen': 'Sheen Weight', 'sheen_rough': 'Sheen Roughness', 'sheen_tint': 'Sheen Tint', 'sss': 'Subsurface Weight', 'sss_radius': 'Subsurface Radius',
                 'sss_scale': 'Subsurface Scale', 'transmission': 'Transmission Weight', 'ior': 'IOR', 'alpha': 'Alpha', 'emission': 'Emission Color', 'glow': 'Emission Strength', 'aniso': 'Anisotropic', 'specular': 'Specular IOR Level'}[k]
            self.put(n, k, v)
        self.nt.links.new(n.outputs[0], self.out.inputs['Surface'])
        self.shader = n
        return self.mat
