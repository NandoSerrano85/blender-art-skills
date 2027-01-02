"""A house of two storeys from a plan (blender-architecture), pictured drawn and in daylight, with a 1.7 m figure beside the door; and a
small cottage of one and a half storeys from the same builders, for the difference a plan makes.

    python examples/cottage.py out_folder [drawn] [day] [room] [small]      # all four without a choice; PCT=50 for half-size trials

`cottage()` is the plan itself; the tests read it from here."""
import math, os, sys
import bpy
from mathutils import Vector
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
for d in ('blender-architecture', 'blender-cel-shading', 'blender-lighting-render', 'blender-art-director'): sys.path.append(K + d + '/scripts')
import house

# (where the camera stands, what it looks at, lens, level camera with shift)
VIEWS = {'eye': ((-4.5, -11, 1.6), (4.2, 2, 3.0), 32, True), 'above': ((-8.5, -11, 11.5), (4.2, 3, 2.4), 40, False),
         'close': ((-1.6, -3.4, 1.6), (2.4, 1.6, 4.5), 42, True)}
FIGURE = (2.1, .55, 0)


def cottage():
    """An L: the main house behind, a gable that comes forward on the right, the door in the corner it makes."""
    p = house.Plan([(0, 1.6), (5, 1.6), (5, 0), (8.8, 0), (8.8, 6.6), (0, 6.6)], storeys=2, storey=2.6, upper='render')
    p.door(0, at=3.7); p.window(0, at=1.6, width=1.35)
    for x in (1.6, 3.7): p.window(0, at=x, height=1.0, width=1.0, storey=1)
    p.window(2, at=1.9, width=1.7, height=1.25, sill=.75); p.window(2, at=1.9, width=1.25, height=1.0, storey=1)
    p.window(3, at=2.0); p.window(3, at=4.9, width=.9); p.window(3, at=2.0, storey=1, height=1.0)
    p.window(5, at=3.0, width=1.5, height=1.3, sill=.8); p.window(4, at=2.2); p.window(4, at=6.4); p.window(4, at=4.3, storey=1, height=1.0)
    p.partition((5.5, 0), (5.5, 6.6)); p.door('p0', at=2.2, width=.96)
    p.roof('gable', pitch=45, overhang=.34, verge=.2)
    p.chimney(); p.chimney(at=(6.9, .8)); p.steps(); p.porch()
    return p


def small_cottage():
    """Low eaves, a loft under a steep roof, thick walls, small windows: one and a half storeys."""
    p = house.Plan([(0, 0), (7.4, 0), (7.4, 4.8), (0, 4.8)], storeys=1, storey=2.5, knee=1.35, wall=.45, walls='render')
    p.door(0, at=2.9, width=.96, height=2.05)
    p.window(0, at=1.3, width=.8, height=.9, sill=.9); p.window(0, at=5.5, width=1.15, height=.9, sill=.9)
    for x in (1.3, 5.5): p.window(0, at=x, width=.85, height=.75, sill=.2, storey=1)
    p.window(1, at=2.4, width=.8, height=.9, sill=.9); p.window(3, at=2.4, width=.7, height=.8, sill=1.0)
    p.roof('gable', pitch=50, overhang=.25, verge=.25)
    p.chimney(at=(6.5, 2.4), size=.6); p.steps(going=.3); p.porch(out=.8)
    return p


def figure(at, height=1.7, name='figure'):
    """A plain mannequin of that height, for the scale."""
    m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.7, .68, .64, 1)
    made = []; at = Vector(at); k = height / 1.7
    def take(o):
        o.data.materials.append(m); o.name = name; made.append(o)
    def limb(a, b, r):
        a, b = Vector(a) * k, Vector(b) * k; d = b - a
        bpy.ops.mesh.primitive_cylinder_add(radius=r * k, depth=d.length, location=at + (a + b) / 2, vertices=12)
        bpy.context.object.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); take(bpy.context.object)
    for s in (-1, 1): limb((s * .1, 0, 0), (s * .1, 0, .86), .065); limb((s * .21, 0, 1.38), (s * .27, 0, .76), .045)
    limb((0, 0, .82), (0, 0, 1.44), .15)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.125 * k, location=at + Vector((0, 0, 1.575 * k))); take(bpy.context.object)
    return made


def path(made, slabs=6):
    """A few stone slabs from the foot of the steps away from the door."""
    bpy.context.view_layer.update(); o = made['stair'][0]; co = [o.matrix_world @ v.co for v in o.data.vertices]
    x, y = (min(c.x for c in co) + max(c.x for c in co)) / 2, min(c.y for c in co)
    for k in range(slabs):
        m = house._Mesh(); w, y0 = .9 - .05 * (k % 2), y - .16 - .68 * k; dx = (0, .05, -.04)[k % 3]
        m.cell([(x - w / 2 + dx, y0 - .52), (x + w / 2 + dx, y0 - .52), (x + w / 2 + dx, y0), (x - w / 2 + dx, y0)], 0, .025, ('m',) * 6)
        house._object('path', m, bpy.context.scene.collection, None, 'path', {'m': house.material('stone')}, bevel=.008)


def ground(colour):
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -.002)); o = bpy.context.object; o.name = 'ground'
    m = bpy.data.materials.new('grass'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1); b.inputs['Roughness'].default_value = .95; o.data.materials.append(m); return o


def camera(at, to, lens, shift):
    sc = bpy.context.scene; d = bpy.data.cameras.new('cam'); d.lens = lens; c = bpy.data.objects.new('cam', d); sc.collection.objects.link(c)
    c.location = at; way = Vector(to) - Vector(at)
    if shift:                                                       # level, so that walls stay upright
        flat = Vector((way.x, way.y, 0)); c.rotation_euler = flat.to_track_quat('-Z', 'Y').to_euler(); d.shift_y = way.z / flat.length * lens / 36
    else: c.rotation_euler = way.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = c; bpy.context.view_layer.update(); return c


def size(w, h):
    r = bpy.context.scene.render; r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = int(os.environ.get('PCT', 100))


def render(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True); print('saved', path)


def build(plan=cottage, at=FIGURE):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = house.build(plan(), 'cottage'); figure(at); path(made)
    return made


def weathered(made, plinth=.3):
    """A little age for a render in daylight: splash up from the plinth, a streak under each sill, a soft bump in the render. A file for a
    game does not carry shader nodes; bake them (blender-textures) if it should."""
    bpy.context.view_layer.update()
    sills = [[o.matrix_world @ Vector(c) for c in o.bound_box] for o in made.get('sill', [])]
    for key in ('render', 'brick', 'stone'):
        m = bpy.data.materials.get(f'house {key}')
        if m is None: continue
        nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        def op(kind, a, b=0.0):
            n = nt.nodes.new('ShaderNodeMath'); n.operation = kind
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: nt.links.new(v, n.inputs[i])
            return n.outputs[0]
        def noise(scale):
            vec = nt.nodes.new('ShaderNodeMapping'); vec.inputs['Scale'].default_value = scale; nt.links.new(where, vec.inputs[0])
            n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.0; nt.links.new(vec.outputs[0], n.inputs['Vector']); return n.outputs['Fac']
        where = nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        xyz = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(where, xyz.inputs[0]); x, y, z = xyz.outputs
        within = lambda v, a, b: op('MULTIPLY', op('GREATER_THAN', v, a), op('LESS_THAN', v, b))
        fade = lambda top, deep: op('MAXIMUM', op('SUBTRACT', 1.0, op('DIVIDE', op('SUBTRACT', top, z), deep)), 0.0)      # 1 at the top, 0 `deep` under it
        splash = op('MINIMUM', op('MAXIMUM', op('SUBTRACT', 1.0, op('DIVIDE', op('SUBTRACT', z, plinth), .5)), 0.0), 1.0)      # 1 at the plinth, 0 half a metre up
        dirt = op('MULTIPLY', splash, noise((5, 5, 5)))
        for box in sills:
            xs, ys, zs = zip(*box)
            along, across, a0, a1, b0, b1 = (x, y, min(xs), max(xs), min(ys), max(ys)) if max(xs) - min(xs) >= max(ys) - min(ys) else (y, x, min(ys), max(ys), min(xs), max(xs))
            for end, long in ((a0 + .06, .75), (a1 - .06, .5)):        # water leaves a sill at its two ends: a soft streak under each, one longer
                near_end = op('MAXIMUM', op('SUBTRACT', 1.0, op('DIVIDE', op('ABSOLUTE', op('SUBTRACT', along, end)), .11)), 0.0)
                here = op('MULTIPLY', op('MULTIPLY', near_end, within(across, b0 - .02, b1 + .02)), op('LESS_THAN', z, min(zs) + .001))
                dirt = op('MAXIMUM', dirt, op('MULTIPLY', op('MULTIPLY', here, fade(min(zs), long)), noise((22, 22, 1.5))))
        into = bsdf.inputs['Base Color']; mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        if into.links: nt.links.new(into.links[0].from_socket, mix.inputs[6])
        else: mix.inputs[6].default_value = into.default_value
        mix.inputs[7].default_value = (.42, .38, .30, 1); nt.links.new(op('MINIMUM', op('MULTIPLY', dirt, 1.1), 1.0), mix.inputs[0]); nt.links.new(mix.outputs[2], into)
        if key == 'render':
            bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .35; bump.inputs['Distance'].default_value = .02
            nt.links.new(noise((7, 7, 7)), bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])


def day(folder):
    import studio
    made = build(); weathered(made); ground((.09, .15, .035))
    studio.daylight([o for v in made.values() for o in v if o.type == 'MESH'], elevation=34, azimuth=-28, expose=.4)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(os.environ.get('SPP', 48)); sc.cycles.use_denoising = True
    glass = house.material('glass').node_tree.nodes['Principled BSDF']          # a little of the sky in the panes, or by day they are black holes
    glass.inputs['Emission Color'].default_value = (.22, .36, .55, 1); glass.inputs['Emission Strength'].default_value = .22
    pane = house.material('glass')
    for k, o in enumerate(made.get('glass', [])):                              # not every window the same: a curtained one lets its cloth show, some catch more sky
        curtained = any(c.name.split()[-2] == o.name.split()[-2] for c in made.get('curtain', []))
        if curtained or k % 3 == 0:
            m = pane.copy(); m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = .03 if curtained else .6; o.data.materials[0] = m
    cloth = house.material('cloth').node_tree.nodes['Principled BSDF']
    cloth.inputs['Emission Color'].default_value = (.9, .8, .6, 1); cloth.inputs['Emission Strength'].default_value = .18
    size(1200, 900)
    for name, view in VIEWS.items(): camera(*view); render(os.path.join(folder, f'day_{name}.png'))


def drawn(folder, plan=cottage, views=VIEWS, name='drawn', at=FIGURE):
    import toon as t
    made = build(plan, at); pictures = house.drawn(share=.15); grass = ground((.2, .3, .08)); size(1200, 900)
    t.setup((1200, 900)); bpy.context.scene.render.resolution_percentage = int(os.environ.get('PCT', 100))
    t.light((-.55, -.65, .55), cast=True)
    shades = {'brick': ('#c8694a', '#8d4453'), 'render': ('#f2e6c4', '#b7a6b4'), 'tile': ('#8a4a4c', '#5b3047'), 'stone': ('#d6ccb2', '#958aa0'),
              'wood': ('#f4efe2', '#a9a7c0'), 'door': ('#2f8a80', '#215572'), 'glass': ('#86b6cf', '#43608a'), 'metal': ('#4a5364', '#2e3148'),
              'pot': ('#c9684a', '#853f52'), 'boards': ('#b98a5c', '#7b5260'), 'plaster': ('#efe8da', '#b0a6b8'), 'ridge': ('#955150', '#653447'),
              'lead': ('#6d7388', '#474b66'), 'cloth': ('#f3d9a0', '#a98e9a')}
    new = {}
    for key, (light, shade) in shades.items():
        old = bpy.data.materials.get(f'house {key}'); picture = None
        if old is None: continue
        if key in ('brick', 'tile', 'boards'):                      # the drawn pictures: what a two-tone material reads
            img = next(n.image for n in old.node_tree.nodes if n.type == 'TEX_IMAGE'); picture = os.path.join(folder, f'{key}.png')
            img.filepath_raw, img.file_format = picture, 'PNG'; img.save()
        new[old.name] = t.toon(f'drawn {key}', light, shadow=shade, cast=True, picture=picture, shine=1.0 if key == 'glass' else 0.0)
        if key in ('brick', 'tile'): house.fade(new[old.name], near=16, far=40)
    plain = {'figure': ('#f1d9c4', '#b98d9b'), 'ground': ('#8fb55a', '#55793f')}
    for o in list(bpy.context.scene.objects):
        if o.type != 'MESH': continue
        for slot in o.material_slots:
            if slot.material.name in new: slot.material = new[slot.material.name]
        key = o.name.split('.')[0]
        if key in plain: o.data.materials.clear(); o.data.materials.append(t.toon(f'drawn {key}', plain[key][0], shadow=plain[key][1], cast=True))
    t.sky('#6fb4e8', '#fdf0da')
    for view_name, view in views.items():
        cam = camera(*view)
        for o in list(bpy.context.scene.objects):
            if o.type == 'MESH' and o is not grass and o.get('house') not in ('glass',):
                centre = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
                t.ink(o, t.px(2.2, centre, cam), color='#3a2838')
        render(os.path.join(folder, f'{name}_{view_name}.png'))


def small(folder):
    drawn(folder, small_cottage, {'eye': ((-4.0, -9.5, 1.6), (3.7, 1.5, 2.5), 36, True)}, 'small', (1.6, -.65, 0))


def room(folder):
    """The ground floor room left of the partition, by the light of its window."""
    import studio
    made = build()
    for o in list(bpy.context.scene.objects):
        if o.name.startswith('figure'): o.location += Vector((1.3, 5.1, .3)) - Vector(FIGURE)
    ground((.09, .15, .035))
    studio.daylight([o for v in made.values() for o in v if o.type == 'MESH'], elevation=24, azimuth=-80, expose=2.6)
    for o in made.get('glass', []): o.visible_shadow = False            # or the sun reaches the floor only as noise: glass is no shade
    for o in made.get('glass', []):                                     # the sky as each window of the room gives it: a soft lamp behind the pane
        co = [o.matrix_world @ Vector(c) for c in o.bound_box]; lo = Vector([min(c[i] for c in co) for i in range(3)]); hi = Vector([max(c[i] for c in co) for i in range(3)])
        mid = (lo + hi) / 2; size_ = hi - lo
        if mid.z > 2.6 or mid.x > 5.5: continue
        out = Vector((0, 1, 0)) if size_.y < size_.x else Vector((1, 0, 0))
        if out.dot(mid - Vector((2.9, 4.1, mid.z))) < 0: out = -out
        d = bpy.data.lights.new('window', 'AREA'); d.shape = 'RECTANGLE'; d.size, d.size_y = max(size_.x, size_.y), size_.z; d.energy = 22 * d.size * d.size_y; d.color = (.82, .9, 1.0)
        lamp = bpy.data.objects.new('window', d); bpy.context.scene.collection.objects.link(lamp); lamp.location = mid - out * .06; lamp.rotation_euler = (-out).to_track_quat('-Z', 'Z').to_euler()
        lamp.visible_camera = False
    house.material('plaster').node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.9, .9, .88, 1)
    wood = house.material('boards'); linen = house.material('stone')
    def box(x0, y0, z0, x1, y1, z1, mat):
        m = house._Mesh(); m.cell([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, ('m',) * 6)
        o = house._object('furniture', m, bpy.context.scene.collection, None, 'furniture', {'m': mat}, bevel=.01); house.uv_true(o)
    z = .3
    box(2.0, 3.3, z + .72, 3.4, 4.2, z + .77, wood)
    for x in (2.05, 3.29):
        for y in (3.35, 4.09): box(x, y, z, x + .06, y + .06, z + .72, wood)
    box(3.7, 3.5, z + .43, 4.15, 3.95, z + .48, wood); box(4.1, 3.5, z + .48, 4.15, 3.95, z + .95, wood)
    for x in (3.72, 4.08):
        for y in (3.52, 3.88): box(x, y, z, x + .05, y + .05, z + .43, wood)
    box(.3, 6.28, z, 5.45, 6.3, z + .145, linen); box(.3, 1.9, z, 3.2, 1.92, z + .145, linen); box(.3, 1.92, z, .32, 6.28, z + .145, linen)     # skirting
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(os.environ.get('SPP', 96)); sc.cycles.use_denoising = True; sc.cycles.max_bounces = 10
    size(1200, 900); camera((5.1, 2.15, 1.75), (1.0, 4.7, 1.45), 20, True); render(os.path.join(folder, 'room.png'))


if __name__ == '__main__':
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'cottage'); os.makedirs(out, exist_ok=True)
    for what in sys.argv[2:] or ('drawn', 'day', 'room', 'small'): {'drawn': drawn, 'day': day, 'room': room, 'small': small}[what](out)
