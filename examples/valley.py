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
    'real': dict(sun=(12, -75), visibility=7000, expose=1.2, samples=64, meadow=.88, flower_height=.5, grass=32.0, flowers=1.4, trees=14,
                 colors={'soil': '#5a5038', 'grass': '#536427', 'rock': '#77726a', 'path': '#8d7a58'},
                 ridges=('#33422c', '#3a4838', '#425047'), above=(1.8, 3.0, 4.2)),
    'cel': dict(sun=(38, -38), visibility=0, expose=0.0, samples=16, meadow=1.0, flower_height=.3, grass=6.0, flowers=2.0, trees=14,
                colors={'soil': '#9c8a55', 'grass': '#7fae45', 'patches': '#71a23e', 'rock': '#a49c94', 'path': '#e2c98c'},
                ridges=('#6f9c74', '#86aeb2', '#aac7da'), above=(1.8, 3.0, 4.2)),
}
PATH = ((2.0, -74.0), (.5, -62.0), (4.5, -48.0), (-1.5, -33.0), (1.0, -16.0), (-7.0, 4.0), (-4.0, 24.0))          # the way the eye is led, from the feet into the distance
EYE = (0.0, -70.0)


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


def _sky_picture(seed):
    """A clear sky with thin high cloud, as a panorama: the cloud is drawn on a flat layer overhead, so it thins and closes up toward the horizon as real
    cirrus does. For studio.sky_override: the light stays that of the sky model."""
    w, h = 4096, 2048; el = (np.arange(h) + .5) / h * math.pi - math.pi / 2; az = (np.arange(w) + .5) / w * 2 * math.pi
    rise = np.maximum(np.sin(el), 0.0)[:, None]; flat = (np.cos(el)[:, None] / (rise + .07)); x, y = flat * np.cos(az)[None], flat * np.sin(az)[None]
    table = np.random.default_rng(seed).random((256, 256))
    def value(a, b):
        i, j = np.floor(a).astype(int), np.floor(b).astype(int); u, v = a - i, b - j; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        at = lambda p, q: table[p % 256, q % 256]
        return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v
    def fbm(a, b): return sum(value(a * 2 ** k + 17 * k, b * 2 ** k + 31 * k) * .5 ** k for k in range(6)) / 1.97
    bend = fbm(x * .35, y * .35) - .5; a, b = x * .8 + y * .6, y * .8 - x * .6                  # long streaks, lying across the view, and bent
    streak = fbm(a * .45 + bend * 2.5, b * 2.4 + bend * 5.0); wide = fbm(x * .3 + 9.0, y * .3 + 4.0)
    ease = lambda v, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((v - lo) / (hi - lo), 0, 1))
    cloud = ease(streak, .47, .74) * ease(wide, .36, .62) * ease(rise, .015, .09)
    t = np.clip(el / math.radians(28), 0, 1)[:, None, None] ** .7
    blue = np.array((.80, .84, .87)) * (1 - t) + np.array((.28, .49, .81)) * t
    rgb = blue + (np.array((.99, .96, .92)) - blue) * (cloud[:, :, None] * .85)
    img = bpy.data.images.new('valley sky', w, h, alpha=True); img.pixels.foreach_set(np.dstack([rgb, np.ones((h, w))]).astype(np.float32).ravel()); img.pack(); return img


def _settings(look, changes):
    """The settings of a look with the changes, all of them checked before anything is built."""
    import scene as sc_
    if look not in LOOKS: raise ValueError(f'look={look!r}: there are {", ".join(LOOKS)}')
    unknown = set(changes) - set(LOOKS[look])
    if unknown: raise ValueError(f'the valley has no setting {", ".join(sorted(unknown))}; there are {", ".join(sorted(LOOKS[look]))}')
    s = {**LOOKS[look], **changes}
    odd = set(changes.get('colors', {})) - set(LOOKS[look]['colors'])
    if odd: raise ValueError(f'colors has no {", ".join(sorted(odd))}; there are {", ".join(sorted(LOOKS[look]["colors"]))}')
    s['colors'] = {**LOOKS[look]['colors'], **changes.get('colors', {})}
    if isinstance(s['ridges'], str): s['ridges'] = (s['ridges'],) * 3
    for c in list(s['colors'].values()) + list(s['ridges']): sc_._colour(c)
    if len(s['ridges']) != 3 or len(s['above']) != 3: raise ValueError(f'ridges and above: three of each, or one colour for ridges; got {len(s["ridges"])} and {len(s["above"])}')
    if any(b <= a for a, b in zip(s['above'], s['above'][1:])) or s['above'][0] <= 0: raise ValueError(f'above={s["above"]}: each farther ridge higher than the one before')
    if not hasattr(s['sun'], '__len__') or len(s['sun']) != 2: raise ValueError(f'sun={s["sun"]!r}: (elevation, azimuth) in degrees')
    sc_._number('the elevation of the sun', s['sun'][0], 0, 90); sc_._number('the azimuth of the sun', s['sun'][1])
    if int(sc_._number('trees', s['trees'], 0)) != s['trees']: raise ValueError(f'trees={s["trees"]!r}: a whole number, 1 or more')
    for k in ('grass', 'flowers', 'visibility'): sc_._number(k, s[k], -1e-9)
    sc_._number('meadow', s['meadow'], 0, 1.001); sc_._number('samples', s['samples'], 0); sc_._number('flower_height', s['flower_height'], 0); sc_._number('expose', s['expose'])
    return s


def build(look='real', size=(1280, 720), detail=.05, seed=1, **changes):
    """The valley: ground rising behind, a path that leads the eye, a tree at the left edge and groups beyond, rocks on a third, grass and flowers at the feet,
    three ridges with woods behind, light last. look: 'real' or 'cel'; any key of LOOKS[look] can be changed. detail: of the trees' leaves.
    The drawn look sets the view transform to Standard and the camera's clip end to 6000 m or more.
    -> {'camera', 'ground', 'patch', 'ridges', 'look', 'settings'}"""
    if len(size) != 2 or not all(int(x) == x and x >= 16 for x in size): raise ValueError(f'size={size!r}: (width, height) in pixels, 16 or more')
    s = _settings(look, changes); cel = look == 'cel'; sc = bpy.context.scene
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
    scene.scale_figure((-1.0, -52.0), on=g); line = scene.smooth_line(PATH)

    # 2. the ground in detail
    patch = scene.foreground_patch(cam, g, seed=seed)
    scene.paint_path([g, patch], line, seed=seed)
    if cel: scene.paint_path([g, patch], line, width=.55, rough=.05, name='middle', seed=seed + 1)          # a second tone down the middle, where fewer feet go
    C = s['colors']
    drawn_patches = [dict(name='patches', color=C['patches'])] if cel else []                      # painted patches: a drawn field is never one green
    scene.layered_ground([g, patch], [dict(name='soil', color=C['soil']), dict(name='grass', color=C['grass'], grain=.18), *drawn_patches, dict(name='rock', color=C['rock'], grain=1.2, bump=.2),
                                      dict(name='path', color=C['path'], grain=.07, bump=.012)],
                         {'grass': dict(slope=(0, 30), noise=(11, s['meadow'])), 'rock': dict(slope=(16, 90)), 'path': dict(paint='path', slope=(0, 40)), **({'patches': dict(slope=(0, 30), noise=(6, .42))} if cel else {})}, seed=seed)
    if cel:
        import toon
        drawn_ground = toon.toon('drawn land', C['soil'], layers=[('mask.' + n, C[n], toon.shadow_of(C[n], .64 if n in ('grass', 'patches') else .74)) for n in ('grass', 'patches', 'rock', 'path')] + [('middle', '#d3b577')], cast=True, at=.1)
        for o in (g, patch): o.data.materials.clear(); o.data.materials.append(drawn_ground)

    # 3. detail, largest first; each keeps clear of what came before
    lane = [(*a, *b, 2.6) for a, b in zip(line[::3], line[3::3])]
    if cel:
        toon.light(studio.direction(s['sun'][1], s['sun'][0]), cast=True); bark = toon.toon('bark', '#73553d', shadow='#3e302c', cast=True)
        leaves = [toon.toon(f'leaf {i}', c, at=.12) for i, c in enumerate(('#5f9e42', '#7cb83f', '#4a8c56', '#9cc444'))]
    else:
        far_leaf = _pbr('far leaves', '#2f4220')

    def grow(species, height, sd, at=None, collection=None, i=0, dark=False, detail=detail):
        where = collection or bpy.context.scene.collection
        if not cel: return tree.grow(species, seed=sd, height=height, detail=detail, collection=where, at=at or (0, 0, 0))
        t = tree.grow('beech' if species == 'birch' else species, seed=sd, height=height, detail=detail, collection=where, at=at or (0, 0, 0), materials=(bark, leaves[i % 4]))
        m = leaves[i % 4] if not dark else toon.toon(f'near leaf {i}', ('#2f6b34', '#457f30')[i % 2], shadow=('#21493a', '#2f5a38')[i % 2], at=.15)
        drawn.crown(t, m, seed=sd); t.wood.data.materials.clear(); t.wood.data.materials.append(bark); return t

    def on_ground(x, y): return (x, y, scene.height_at(x, y, on=g) - .05)
    hero = [grow('oak', 11, seed + 3, at=on_ground(-12.5, -46.0), i=0, dark=True, detail=max(detail, .3)), grow('birch', 7.5, seed + 5, at=on_ground(-8.0, -41.0), i=1, dark=True, detail=max(detail, .3))]      # the trees that frame are the dark of the picture
    if cel:
        bpy.context.view_layer.update()
        for t in hero: toon.ink(t.wood, toon.px(2.0, t.wood), color='#3b3340')                # one rule for lines: what is near has them, the framing trunks as the boulders
    to_sun = studio.direction(s['sun'][1], s['sun'][0]); flat_ = math.hypot(to_sun.x, to_sun.y); back = min(19.0, 5.5 * flat_ / max(to_sun.z, .05))       # where a crown stands 7.5 m up, so far its shadow reaches
    at = (-4.5 + to_sun.x / flat_ * back, -61.0 + to_sun.y / flat_ * back)
    shade = grow('birch', 8.5, seed + 7, at=on_ground(*at), i=2, detail=.1)                       # outside the frame: its shadow breaks up the wide near ground
    kinds = bpy.data.collections.new('tree kinds')
    for i, (sp, h) in enumerate((('oak', 11), ('beech', 12), ('birch', 10), ('maple', 9))):
        c = bpy.data.collections.new(f'kind {i}'); kinds.children.link(c); grow(sp, h, seed + 11 + i, collection=c, i=i)
    near_trees = [(EYE[0], EYE[1], 24), (-12.5, -46.0, 9), (2.0, -30.0, 12), (*at, 7)]
    grove = scene.scatter(kinds, g, count=s['trees'], slope=(0, 28), patches=(28, .45), keep_clear_of=lane + near_trees, margin=2, seen_by=cam, seed=seed, name='grove', size=(.75, 1.15), spacing=6)

    if cel: stone = toon.toon('stone', C['rock'], at=.6, shadow=toon.shadow_of(C['rock'], .62))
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
    feet = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 1.0) for a, b in zip(line, line[1:]) for n in [max(1, int(math.dist(a, b) / 1.1))] for t in (i / n for i in range(n))]
    feet += [(line[-1][0], line[-1][1], 1.0)] + [(o.location.x, o.location.y, o.scale.x * .6) for o in placed] + [(EYE[0], EYE[1], .6)]
    if s['grass']:
        if cel:
            blade = [toon.flat('drawn blade', '#b4d06a'), toon.flat('drawn dry', '#4f8434')]
            tufts = [flora.clump('meadow', seed=i, materials=blade, blades=14) for i in range(4)]
        else: tufts = [flora.clump('meadow', seed=i) for i in range(4)]
        flora.cover(patch, tufts, per_m2=s['grass'], patch=2.5, contrast=.75 if cel else .65, avoid=feet, seed=seed, name='grass near')
        for i, (reach, per_m2, grow_) in enumerate(((50, .24, 1.15), (90, .06, 1.5), (130, .12, 1.6))):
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
    behind = scene.ridges(cam, g, color=s['ridges'], above=s['above'], seed=seed, peak=(.68, 1.45))
    woods = bpy.data.collections.new('far kinds')
    for i, (sp, h) in enumerate((('spruce', 10), ('spruce', 13), ('beech', 9), ('oak', 8))):           # far off a tree is its outline: bare crown masses, a few thousand faces
        c = bpy.data.collections.new(f'far kind {i}'); woods.children.link(c)
        t = tree.grow(sp, seed=seed + 30 + i, height=h, detail=.02, collection=c)
        m = toon.toon(f'far crown {i}', ('#3f6f55', '#527f5c', '#5c8a4e', '#6a8f4a')[i], at=.15) if cel else far_leaf
        drawn.crown(t, m, edge=0.0 if cel or sp == 'spruce' else .4, leaf=None if cel or sp == 'spruce' else .9, masses=None if cel or sp == 'spruce' else 26); t.wood.data.materials.clear(); t.wood.data.materials.append(m)      # real, a ragged edge: a bare mass is a ball
    scene.scatter(woods, behind[0], count=500, patches=(90, .45), spacing=5, size=(.6, 1.2), seen_by=cam, seed=seed, name='far woods')
    scene.scatter(woods, g, count=70, slope=(0, 35), patches=(22, .25), keep_clear_of=[(0, -40, 100), grove], seen_by=cam, seed=seed + 1, size=(.3, .8), spacing=3, name='crest wood')
    if cel:
        for i, (o, c) in enumerate(zip(behind, s['ridges'])):
            m = toon.toon(f'drawn ridge {i}', c, shadow=toon.shadow_of(c, .9), at=.3 if i < 2 else .6); o.data.materials.clear(); o.data.materials.append(m)

    # 5. light last
    elevation, azimuth = s['sun']
    if cel:
        toon.setup(size); sc.eevee.taa_render_samples = s['samples']
        toon.sky('#4f9fe0', '#e9f5f2', middle='#a6d4ee', low=.6, high=.95)
        for i, (x, z, k) in enumerate(((-620, 300, 120), (40, 400, 140), (1000, 420, 90), (-280, 520, 80))):
            toon.cloud(f'cloud {i}', (x, 2300, z), k, haze='#dcecf4', seed=seed + i).visible_shadow = False
        cam.data.clip_end = max(cam.data.clip_end, 6000)
    else:
        studio.daylight(elevation=elevation, azimuth=azimuth, expose=s['expose']); studio.sky_override(_sky_picture(seed), strength=.72); sc.render.engine = 'CYCLES'; sc.cycles.samples = s['samples']; sc.cycles.use_denoising = True
    if s['visibility']: air.fog(visibility=s['visibility'])
    bpy.context.view_layer.update()
    return {'camera': cam, 'ground': g, 'patch': patch, 'ridges': behind, 'look': look, 'settings': s}


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in LOOKS: sys.exit(f'python valley.py {"|".join(LOOKS)} out.png')
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    v = build(sys.argv[1], **({'samples': int(os.environ['SPP'])} if 'SPP' in os.environ else {}))
    sc = bpy.context.scene; sc.render.resolution_percentage = int(os.environ.get('PCT', 100)); sc.render.filepath = os.path.abspath(sys.argv[2]); bpy.ops.render.render(write_still=True)
