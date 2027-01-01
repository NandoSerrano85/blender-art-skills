"""A whole valley, put together in the order of blender-environments/references/assembly.md, once with real materials and once drawn. One script,
two sets of settings.

    python valley.py real valley.png              # Cycles; SPP=24 for a quick look
    python valley.py cel valley_drawn.png         # Eevee, flat colours
    PCT=50 python valley.py real valley.png       # half the size

As a module: valley.build('cel', size=(1920, 1080), sun=(28, -40), grass=8, colors={'grass': '#6fae4e'}) builds into the scene as it is, which must hold no ground yet."""
import math, os, sys
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
if '--' in sys.argv: sys.argv = [__file__] + sys.argv[sys.argv.index('--') + 1:]       # blender -b -P file.py -- arguments
for d in ('blender-environments', 'blender-nature', 'blender-modeling', 'blender-textures', 'blender-lighting-render', 'blender-cel-shading'): sys.path.append(K + d + '/scripts')
import bpy, bmesh
import numpy as np
from mathutils import Vector, noise
if bpy.app.version < (5, 0): raise RuntimeError(f'valley.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import scene

#: What the two looks differ in. Every key can be given to valley().
LOOKS = {
    'real': dict(sun=(16, -65), visibility=7000, expose=.7, samples=64, meadow=.88, flower_height=.5, grass=32.0, flowers=1.4, trees=14,
                 colors={'soil': '#5a5038', 'grass': '#536427', 'rock': '#77726a', 'path': '#8d7a58'},
                 ridges=('#33422c', '#3a4838', '#425047'), above=(1.8, 3.0, 4.2)),
    'cel': dict(sun=(34, -62), visibility=0, expose=0.0, samples=16, meadow=1.0, flower_height=.3, grass=6.0, flowers=2.0, trees=14,
                colors={'soil': '#9c8a55', 'grass': '#7fae45', 'patches': '#71a23e', 'rock': '#a49c94', 'path': '#e2c98c'},
                ridges=('#6f9c74', '#86aeb2', '#aac7da'), above=(1.8, 3.0, 4.2)),
}
PATH = ((2.0, -74.0), (.5, -62.0), (4.5, -48.0), (-1.5, -33.0), (1.0, -16.0), (-7.0, 4.0), (-4.0, 24.0))          # the way the eye is led, from the feet into the distance
EYE = (0.0, -70.0)


def _along(line, step=.5):
    P = []
    for a, b in zip(line, line[1:]):
        n = max(1, int(math.dist(a, b) / step)); P += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return np.array(P + [line[-1]])


def _smooth_line(line, times=3):
    P = [np.array(p, float) for p in line]
    for _ in range(times):                                          # corners cut, the ends kept: a way that winds and has no kink
        P = [P[0]] + [q for a, b in zip(P, P[1:]) for q in (a * .75 + b * .25, a * .25 + b * .75)] + [P[-1]]
    return [tuple(p) for p in P]


def paint_path(o, line, width=1.6, rough=.45, name='path', seed=1):
    """Writes on the points of a ground how much of a path lies there, 0 to 1, the edges broken by noise so that they are not ruled. -> the attribute's name"""
    from mathutils.kdtree import KDTree
    P = _along(line, .25); tree = KDTree(len(P))
    for i, (x, y) in enumerate(P.tolist()): tree.insert((x, y, 0), i)
    tree.balance(); M = o.matrix_world; off = Vector((seed * 3.3, seed * 1.7, 0)); out = np.zeros(len(o.data.vertices), np.float32)
    for v in o.data.vertices:
        p = M @ v.co; d = tree.find((p.x, p.y, 0))[2]
        if d > width * 2 + 1: continue
        d += rough * (noise.noise(Vector((p.x / .9, p.y / .9, 0)) + off) + .5 * noise.noise(Vector((p.x / .25, p.y / .25, 0)) - off))
        out[v.index] = min(1.0, max(0.0, (width / 2 + .3 - d) / .6))
    a = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', out); return name


def _boulder(name, seed, material):
    """A blob cut by nine planes: flat faces, sharp ridges, then small chips. Noise on a ball gives eggs."""
    import build
    o = build.blob(name, [((0, 0, .28), .5), ((.34, .1, .2), .34), ((-.3, -.12, .17), .3)], voxel=.05); bm = bmesh.new(); bm.from_mesh(o.data)
    rng, mid = np.random.default_rng(seed), Vector((0, 0, .25))
    for _ in range(9):
        n = Vector(rng.normal(size=3)); n.z = abs(n.z) * .7; n.normalize(); far = max((v.co - mid).dot(n) for v in bm.verts)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=mid + n * far * rng.uniform(.62, .86), plane_no=n, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .09], cuts=2, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free(); build.roughen(o, .025, scale=5, seed=seed); build.smooth_by_angle(o, 28)
    o.data.materials.clear(); o.data.materials.append(material); o.users_collection[0].objects.unlink(o); return o


def _pbr(name, color, rough=.95):
    import nodes
    m = bpy.data.materials.new(name); b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = nodes.lin(color); b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = .1; return m


def _toon_ground(mat, names, colors, patches=None):
    """The drawn form of a layered ground: the same masks, flat colours, hard borders, one shadow tone for each."""
    import toon
    m = toon.toon(mat, colors[names[0]], cast=True, at=.1); nt = m.node_tree
    tone = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeMix' and n.data_type == 'RGBA'); dark, lit = colors[names[0]], colors[names[0]]
    a = toon.lin(toon.shadow_of(colors[names[0]])); b = toon.lin(colors[names[0]]); a_from = b_from = None
    for layer in names[1:]:
        mask = nt.nodes.new('ShaderNodeAttribute'); mask.attribute_name = 'mask.' + layer
        edge = nt.nodes.new('ShaderNodeTexNoise'); geo = nt.nodes.new('ShaderNodeNewGeometry'); nt.links.new(geo.outputs['Position'], edge.inputs['Vector']); edge.inputs['Scale'].default_value = 1.4; edge.inputs['Detail'].default_value = 3
        add = nt.nodes.new('ShaderNodeMath'); add.operation = 'MULTIPLY_ADD'; nt.links.new(edge.outputs['Fac'], add.inputs[0]); add.inputs[1].default_value = .7; add.inputs[2].default_value = -.35
        both = nt.nodes.new('ShaderNodeMath'); both.operation = 'ADD'; nt.links.new(mask.outputs['Fac'], both.inputs[0]); nt.links.new(add.outputs[0], both.inputs[1])
        step = nt.nodes.new('ShaderNodeMath'); step.operation = 'GREATER_THAN'; nt.links.new(both.outputs[0], step.inputs[0]); step.inputs[1].default_value = .5
        def mix(before, plain, colour):
            x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; nt.links.new(step.outputs[0], x.inputs[0])
            if before is None: x.inputs[6].default_value = plain
            else: nt.links.new(before, x.inputs[6])
            x.inputs[7].default_value = toon.lin(colour); return x.outputs[2]
        a_from = mix(a_from, a, toon.shadow_of(colors[layer])); b_from = mix(b_from, b, colors[layer])
        if layer == 'grass' and patches:                            # painted patches: a drawn field is never one green
            big = nt.nodes.new('ShaderNodeTexNoise'); g2 = nt.nodes.new('ShaderNodeNewGeometry'); nt.links.new(g2.outputs['Position'], big.inputs['Vector']); big.inputs['Scale'].default_value = .16; big.inputs['Detail'].default_value = 4; big.inputs['Roughness'].default_value = .62
            where = nt.nodes.new('ShaderNodeMath'); where.operation = 'GREATER_THAN'; nt.links.new(big.outputs['Fac'], where.inputs[0]); where.inputs[1].default_value = .56
            on_grass = nt.nodes.new('ShaderNodeMath'); on_grass.operation = 'MULTIPLY'; nt.links.new(where.outputs[0], on_grass.inputs[0]); nt.links.new(step.outputs[0], on_grass.inputs[1]); step = on_grass
            a_from = mix(a_from, a, toon.shadow_of(patches)); b_from = mix(b_from, b, patches)
    nt.links.new(a_from, tone.inputs[6]); nt.links.new(b_from, tone.inputs[7]); return m


def build(look='real', size=(1280, 720), detail=.05, seed=1, **changes):
    """The valley: ground rising behind, a path that leads the eye, a tree at the left edge and groups beyond, rocks on a third, grass and flowers at the feet,
    three ridges with woods behind, light last. look: 'real' or 'cel'; any key of LOOKS[look] can be changed. detail: of the trees' leaves.
    -> {'camera', 'ground', 'patch', 'ridges', 'look', 'settings'}"""
    if look not in LOOKS: raise ValueError(f'look={look!r}: there are {", ".join(LOOKS)}')
    unknown = set(changes) - set(LOOKS[look])
    if unknown: raise ValueError(f'the valley has no setting {", ".join(sorted(unknown))}; there are {", ".join(sorted(LOOKS[look]))}')
    s = {**LOOKS[look], **changes}; s['colors'] = {**LOOKS[look]['colors'], **changes.get('colors', {})}; cel = look == 'cel'; sc = bpy.context.scene
    if any(o.get('environment') == 'ground' for o in sc.objects): raise ValueError('there is a ground in this scene already: build the valley in an empty one')
    import tree, flora, studio, air
    import drawn
    if cel: import toon
    else: import procedural
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100          # the picture size first: the patch and the camera rules count in it

    # 1. block out: ground, camera at a person's height, a figure for size, the path
    g = scene.ground(220, relief=3, backdrop_rise=7, near=EYE, seed=seed + 2, level=[(2.0, -66.0, 5)])
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (EYE[0], EYE[1], scene.height_at(*EYE, on=g) + 1.7); cam.rotation_euler.x = math.radians(86.5); cam.data.lens = 32; bpy.context.view_layer.update()
    scene.scale_figure((-1.0, -52.0), on=g); line = _smooth_line(PATH)

    # 2. the ground in detail
    patch = scene.foreground_patch(cam, g, seed=seed)
    for o in (g, patch): paint_path(o, line, seed=seed)
    names = ('soil', 'grass', 'rock', 'path'); C = s['colors']
    scene.layered_ground([g, patch], [dict(name='soil', color=C['soil']), dict(name='grass', color=C['grass'], grain=.18), dict(name='rock', color=C['rock'], grain=1.2, bump=.2),
                                      dict(name='path', color=C['path'], grain=.07, bump=.012)],
                         {'grass': dict(slope=(0, 30), noise=(11, s['meadow'])), 'rock': dict(slope=(16, 90)), 'path': dict(paint='path', slope=(0, 40))}, seed=seed)
    if cel:
        drawn_ground = _toon_ground('drawn land', names, C, patches=C['patches'])
        for o in (g, patch): o.data.materials.clear(); o.data.materials.append(drawn_ground)

    # 3. detail, largest first; each keeps clear of what came before
    lane = [(*a, *b, 2.6) for a, b in zip(line[::3], line[3::3])]
    if cel:
        toon.light(studio.direction(s['sun'][1], s['sun'][0]), cast=True); bark = toon.toon('bark', '#73553d', shadow='#3e302c', cast=True)
        leaves = [toon.toon(f'leaf {i}', c, at=.12) for i, c in enumerate(('#5f9e42', '#7cb83f', '#4a8c56', '#9cc444'))]
    else:
        far_leaf = _pbr('far leaves', '#2f4220')

    def grow(species, height, sd, at=None, collection=None, i=0, dark=False):
        where = collection or bpy.context.scene.collection
        if not cel: return tree.grow(species, seed=sd, height=height, detail=detail, collection=where, at=at or (0, 0, 0))
        t = tree.grow('beech' if species == 'birch' else species, seed=sd, height=height, detail=detail, collection=where, at=at or (0, 0, 0), materials=(bark, leaves[i % 4]))
        m = leaves[i % 4] if not dark else toon.toon(f'near leaf {i}', ('#2f6b34', '#457f30')[i % 2], shadow=('#17392b', '#234a2c')[i % 2], at=.15)
        drawn.crown(t, m, seed=sd); t.wood.data.materials.clear(); t.wood.data.materials.append(bark); return t

    def on_ground(x, y): return (x, y, scene.height_at(x, y, on=g) - .05)
    hero = [grow('oak', 11, seed + 3, at=on_ground(-12.5, -46.0), i=0, dark=True), grow('birch', 7.5, seed + 5, at=on_ground(-8.0, -41.0), i=1, dark=True)]      # the trees that frame are the dark of the picture
    kinds = bpy.data.collections.new('tree kinds')
    for i, (sp, h) in enumerate((('oak', 11), ('beech', 12), ('birch', 10), ('maple', 9))):
        c = bpy.data.collections.new(f'kind {i}'); kinds.children.link(c); grow(sp, h, seed + 11 + i, collection=c, i=i)
    near_trees = [(EYE[0], EYE[1], 24), (-12.5, -46.0, 9), (2.0, -30.0, 12)]
    grove = scene.scatter(kinds, g, count=s['trees'], slope=(0, 28), patches=(28, .45), keep_clear_of=lane + near_trees, margin=2, seen_by=cam, seed=seed, name='grove', size=(.75, 1.15), spacing=6)

    if cel: stone = toon.toon('stone', C['rock'], at=.25)
    else: stone = procedural.stone('boulder', color=C['rock'], dark='#4a463f', size=.6, moss=.3)
    rocks = [_boulder(f'rock{i}', seed * 10 + i, stone) for i in range(4)]
    if cel:
        for r in rocks: toon.ink(r, toon.px(1.5, (0, -50, 0)), color='#3b3340')
    placed = []                                                              # one group on the right third: large, middle, small, never in a row
    for i, (x, y, k, turn) in enumerate(((5.6, -56.5, 2.1, .4), (7.4, -55.2, 1.15, 2.3), (4.6, -58.2, .55, 4.0), (-6.0, -36.0, 1.3, 1.1))):
        o = bpy.data.objects.new(f'boulder {i}', rocks[i].data); sc.collection.objects.link(o); o.scale = (k, k, k); o.rotation_euler.z = turn
        P = rocks[i].data.vertices; top = max(v.co.z for v in P); o.location = (x, y, scene.height_at(x, y, on=g) - .22 * top * k); placed.append(o)
        if cel: bpy.context.view_layer.update(); toon.ink(o, toon.px(2.5, o) / k, color='#3b3340')      # the update first: px measures where the object stands
    small = scene.scatter(rocks, [g, patch], count=70, size=(.15, .7), spacing=1, patches=(14, .25), keep_clear_of=lane + placed + [grove, (EYE[0], EYE[1], 7)], seen_by=cam, bury=.3, seed=seed, name='stones')

    # grass at the feet, thinner rings farther off, none on the path; flowers in company
    P = _along(line, 1.1); feet = [(x, y, 1.0) for x, y in P.tolist()] + [(o.location.x, o.location.y, o.scale.x * .6) for o in placed] + [(EYE[0], EYE[1], .6)]
    if cel:
        blade = [toon.flat('drawn blade', '#92bf50'), toon.flat('drawn dry', '#689d42')]
        tufts = [flora.clump('meadow', seed=i, materials=blade, blades=14) for i in range(4)]
    else: tufts = [flora.clump('meadow', seed=i) for i in range(4)]
    if s['grass']:
        flora.cover(patch, tufts, per_m2=s['grass'], patch=2.5, contrast=.75 if cel else .65, avoid=feet, seed=seed, name='grass near')
        for i, (reach, per_m2, grow_) in enumerate(((50, .24, 1.15), (90, .06, 1.5))):
            ring = scene.foreground_patch(cam, g, reach=reach, px=14, relief=0, lift=0, name=f'far{i}'); ring.hide_render = True
            more = [flora.clump('meadow', seed=10 + j, **(dict(materials=blade, blades=14) if cel else {})) for j in range(3)]
            flora.cover(ring, more, per_m2=per_m2 * s['grass'], patch=4 + 3 * i, contrast=.85, size=(.7 * grow_, 1.1 * grow_), avoid=feet, seed=seed + 5 + i, name=f'grass far {i}')
    if s['flowers']:
        H = s['flower_height']; heads = [flora.flower('oxeye', seed=i, height=H) for i in range(3)] + [flora.flower('poppy', seed=5, height=H * 1.1)]
        if cel:
            white, gold, red, stem = toon.flat('petal white', '#fff7ea'), toon.flat('petal gold', '#ffcf3f'), toon.flat('petal red', '#ee5b45'), toon.flat('stem', '#5f9440')
            for o in heads:
                for slot in o.material_slots:
                    n = slot.material.name.lower(); slot.material = red if 'poppy' in o.name and 'petal' in n else white if 'petal' in n or 'ray' in n else gold if 'disc' in n or 'floret' in n else stem
        flora.cover(patch, heads, per_m2=s['flowers'], patch=3, contrast=.95, avoid=feet, size=(.9, 1.4), seed=seed + 9, name='flowers')

    # 4. the backdrop: ridges, then woods on the nearest and along the far crest of the ground
    behind = scene.ridges(cam, g, color=s['ridges'], above=s['above'], seed=seed)
    woods = bpy.data.collections.new('far kinds')
    for i, (sp, h) in enumerate((('spruce', 10), ('spruce', 13), ('beech', 9), ('oak', 8))):           # far off a tree is its outline: bare crown masses, a few thousand faces
        c = bpy.data.collections.new(f'far kind {i}'); woods.children.link(c); t = tree.grow(sp, seed=seed + 30 + i, height=h, detail=.02, collection=c)
        m = toon.toon(f'far crown {i}', ('#3f6f55', '#527f5c', '#5c8a4e', '#6a8f4a')[i], at=.15) if cel else far_leaf
        drawn.crown(t, m, edge=0.0); t.wood.data.materials.clear(); t.wood.data.materials.append(m)
    scene.scatter(woods, behind[0], count=500, patches=(90, .45), spacing=5, size=(.6, 1.2), seen_by=cam, seed=seed, name='far woods')
    scene.scatter(woods, g, count=70, slope=(0, 35), patches=(22, .25), keep_clear_of=[(0, -40, 100), grove], seen_by=cam, seed=seed + 1, size=(.3, .8), spacing=3, name='crest wood')
    if cel:
        for i, (o, c) in enumerate(zip(behind, s['ridges'])):
            m = toon.toon(f'drawn ridge {i}', c, shadow=toon.shadow_of(c, .9), at=.3); o.data.materials.clear(); o.data.materials.append(m)

    # 5. light last
    elevation, azimuth = s['sun']
    if cel:
        toon.setup(size); sc.eevee.taa_render_samples = s['samples']
        toon.sky('#4f9fe0', '#e9f5f2', middle='#a6d4ee', low=.6, high=.95)
        for i, (x, z, k) in enumerate(((-620, 300, 120), (420, 370, 150), (900, 390, 90), (60, 500, 80))):
            toon.cloud(f'cloud {i}', (x, 2300, z), k, haze='#dcecf4', seed=seed + i).visible_shadow = False
        cam.data.clip_end = max(cam.data.clip_end, 6000)
    else:
        studio.daylight(elevation=elevation, azimuth=azimuth, expose=s['expose']); sc.render.engine = 'CYCLES'; sc.cycles.samples = s['samples']; sc.cycles.use_denoising = True
    if s['visibility']: air.fog(visibility=s['visibility'])
    bpy.context.view_layer.update()
    return {'camera': cam, 'ground': g, 'patch': patch, 'ridges': behind, 'look': look, 'settings': s}


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in LOOKS: sys.exit(f'python valley.py {"|".join(LOOKS)} out.png')
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    v = build(sys.argv[1], **({'samples': int(os.environ['SPP'])} if 'SPP' in os.environ else {}))
    sc = bpy.context.scene; sc.render.resolution_percentage = int(os.environ.get('PCT', 100)); sc.render.filepath = os.path.abspath(sys.argv[2]); bpy.ops.render.render(write_still=True)
