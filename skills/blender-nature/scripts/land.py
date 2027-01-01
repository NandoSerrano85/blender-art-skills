"""A drawn meadow for anime backgrounds: painted ground with a worn path, boulders cut to a few flat faces, and grass in broad blades.
Every surface is paint in two flat tones, and the whole picture shares one tint for what the sun reaches and one for what lies in shade.
That one pair is what makes separate things read as one painting. Eevee only: a real sun casts the shadows, and the material turns its
light into a clean edge. Units are metres.

    import land, flora
    land.sun((-.6, -.4, .7)); g = land.ground((30, 30), path=[(-15, -2), (-3, 1), (4, -1), (15, 3)])
    land.rock((1.6, 1.2, .9), at=(-4, 3, 0), moss=.5); land.pebbles(g)
    flora.cover(g, [land.tuft(seed=i) for i in range(4)], per_m2=40, contrast=.3, avoid=land.keep_off(g))
    t = tree.grow('oak', detail=.15); drawn.foliage(t, land.painted('leaf')); t.wood.data.materials[0] = land.painted('bark')      # with: import tree, drawn
"""
import math
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'land.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import green, parts, tree
from parts import unit
from nodes import Nodes, lin

SUN, SHADE = '#fff3dc', '#8a98bb'                           # what the lit and the shaded paint are multiplied by, everywhere in one picture
PAINT = {'turf': ('#6cad42', '#aad152', '#bf9f68', '#dac388', '#ecdaa2'),            # two greens; damp, plain and bleached earth
         'rock': ('#9b9f9f', '#cdc3ad', '#4b8033', '#88b64c'),                       # shaded and lit stone, two mosses
         'grass': ('#4f8f33', '#b9dc5c', '#e3d25a'),                                 # foot, tip, and the tip of the few dry blades
         'leaf': ('#3f8f38', '#5fae3e', '#b4d95a'),                                  # two greens that clusters vary between, and the leaves the sun is full on
         'bark': ('#4b3a30', '#7b5f49', '#a98a68')}                                  # furrow, plate and the edge of a plate


def _hash(i, j, seed):
    h = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xffffffff; h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff; return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def _noise(P, seed=0):
    """Soft noise from 0 to 1 at points (n, 2), one cell to a unit. The same on every computer."""
    i = np.floor(P).astype(np.int64); u = P - i; u = u * u * (3 - 2 * u); x, y = i[:, 0], i[:, 1]
    return (_hash(x, y, seed) * (1 - u[:, 0]) + _hash(x + 1, y, seed) * u[:, 0]) * (1 - u[:, 1]) + (_hash(x, y + 1, seed) * (1 - u[:, 0]) + _hash(x + 1, y + 1, seed) * u[:, 0]) * u[:, 1]


def _curve(pts, steps=8):
    """A smooth line through the points of a path."""
    p = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]]); out = []
    for k in range(1, len(p) - 2):
        for t in np.arange(steps) / steps: out.append(.5 * (2 * p[k] + (p[k + 1] - p[k - 1]) * t + (2 * p[k - 1] - 5 * p[k] + 4 * p[k + 1] - p[k + 2]) * t * t + (3 * p[k] - p[k - 1] - 3 * p[k + 1] + p[k + 2]) * t ** 3))
    return np.array(out + [pts[-1]])


def _to_line(P, line):
    d = np.full(len(P), np.inf)
    for a, b in zip(line[:-1], line[1:]): ab = b - a; t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1); d = np.minimum(d, np.linalg.norm(P - a - t[:, None] * ab, axis=1))
    return d


def _value(me, name, values, domain='POINT'):
    a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', domain); a.data.foreach_set('value', np.asarray(values, np.float32)); return a


def _hex(c): return '#' + ''.join(f'{round(255 * (12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055)):02x}' for x in c[:3])


def tones(paint, sun=SUN, shade=SHADE):
    """(lit, shaded) of one paint under the two tints of the picture, as '#rrggbb'. For a material from elsewhere that takes its two colours
    itself, such as a crown: toon.toon('crown', *land.tones('#569e40'))."""
    p = lin(paint); return _hex([a * b for a, b in zip(p, lin(sun))]), _hex([a * b for a, b in zip(p, lin(shade))])


def sun(direction=(-.6, -.4, .7), name='land sun'):
    """The one sun of the picture, shining FROM direction. Turn it to move every shadow. Its light is only read to tell lit from shaded, so
    it is far brighter than a sun for photographs: other materials need their own light. -> object"""
    if Vector(direction).length < 1e-6 or direction[2] <= 0: raise ValueError(f'direction={direction}: where the sun stands, above the ground')
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
    if not o.users_collection: bpy.context.scene.collection.objects.link(o)
    o.data.energy, o.data.angle = 100.0, 0.0; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized()); return o


def painted(kind='turf', colors=None, sun=SUN, shade=SHADE, name=None):
    """The paint of one kind of surface, lit in two flat tones. kind: 'turf' is ground, two greens in brushed patches and two earths where
    the attribute 'soil' says path: blotched, streaked and speckled earth, darker where 'damp' says the ground lies low; 'rock' has one
    tone to a face, from 'tone', and moss where 'moss' says so; 'grass' runs from foot to tip along 'along', and a few tufts are dry;
    'bark' is furrowed; 'leaf' is for drawn.foliage, in three tones from the sun's direction alone, so that leaves throw no crumbs of
    shadow on each other. colors: the kind's own, in the order of land.PAINT. sun, shade: the two tints; keep one pair for a whole
    picture. It needs land.sun() (made if there is none) and Eevee. -> material"""
    if kind not in PAINT: raise ValueError(f'no paint {kind!r}; there are {", ".join(sorted(PAINT))}')
    c = tuple(colors or PAINT[kind])
    if len(c) != len(PAINT[kind]): raise ValueError(f'{kind} takes {len(PAINT[kind])} colours, in the order of land.PAINT[{kind!r}]; got {len(c)}')
    m, new = green._own(name or f'painted {kind}', str((kind, c, sun, shade)))
    if not new: return m
    n = Nodes(m.name); attr = lambda a: n.add('Attribute', attribute_name=a).outputs['Fac']; brush = lambda s, turn, lo=.44, hi=.56: n.ramp(n.noise(1, 1.5, co=n.scaled(s, s * .3, s, rot=(0, 0, turn))), lo, hi)
    off = lambda v, k: n.math('MULTIPLY', n.math('SUBTRACT', v, .5), k); lamp = bpy.data.objects.get('land sun') or globals()['sun']()
    if kind == 'leaf':                                      # lit by where the sun stands and by the ball a cluster sits on, never by the shadow of the leaf beside it
        way = n.add('CombineXYZ')
        for i in range(3):
            d = way.inputs[i].driver_add('default_value').driver; d.type, d.expression = 'SCRIPTED', 'v'; v = d.variables.new(); v.name, v.type = 'v', 'SINGLE_PROP'; v.targets[0].id, v.targets[0].data_path = lamp, f'matrix_world[2][{i}]'
        facing = n.add('VectorMath', {0: n.add('NewGeometry').outputs['Normal'], 1: way.outputs[0]}, operation='DOT_PRODUCT').outputs['Value']; l = n.math('ADD', facing, off(attr('open'), 1.1))
        half, full = n.ramp(l, -.32, .16), n.ramp(l, .22, .78); between = _hex([.42 * a + .58 * b for a, b in zip(lin(shade), lin(sun))]); deep = _hex([.8 * a for a in lin(shade)])
        paint = n.mix(n.math('MULTIPLY', full, .8), n.mix(attr('tint'), c[0], c[1]), c[2]); col = n.mix(1.0, paint, n.mix(half, deep, n.mix(full, between, sun)), 'MULTIPLY')
        out = n.add('Emission', {'Color': col}); n.nt.links.new(out.outputs[0], n.out.inputs['Surface']); m.diffuse_color = lin(c[1]); m['plain'] = lin(c[1])[:3]; m['land'] = kind; return m
    if kind == 'turf':
        soil = n.math('ADD', n.math('ADD', attr('soil'), off(n.noise(2.3, 4), .22)), off(n.noise(8, 2), .12)); path = n.ramp(soil, .47, .53)      # the border is torn at two sizes, and leaves islands
        grass = n.mix(n.math('ADD', n.math('MULTIPLY', n.ramp(n.noise(.22, 2), .35, .65), .65), n.math('MULTIPLY', brush(.55, .6, .40, .60), .35)), c[0], c[1])      # large soft blotches with brush strokes across them
        grass = n.mix(n.math('MULTIPLY', n.ramp(n.noise(42, 1), .70, .76), .45), grass, '#d4e67c')                                                   # specks of light on the turf
        earth = n.mix(n.ramp(n.noise(.45, 3), .30, .70), c[3], c[4]); earth = n.mix(n.math('MULTIPLY', brush(.9, 1.1, .56, .64), .6), earth, c[4])   # blotches, then bleached streaks
        earth = n.mix(n.math('MULTIPLY', n.ramp(n.math('ADD', attr('damp'), off(n.noise(1.3, 3), .6)), .42, .72), .6), earth, c[2])               # darker where it lies low: the ruts read as ruts
        earth = n.mix(n.math('MULTIPLY', n.ramp(n.noise(70, 1), .62, .80), .30), earth, c[2]); earth = n.mix(n.math('MULTIPLY', n.ramp(n.cells(1.1), .075, .06), .8), earth, '#cfc8b6')      # grit, and a few pale pebbles
        grass = n.mix(n.math('MULTIPLY', n.ramp(soil, .10, .44), .85), grass, '#5c963a')                                                         # toward the path the turf is the dark foot of the grass: the verge stands on it
        rim = n.math('MULTIPLY', path, n.math('SUBTRACT', 1.0, n.ramp(soil, .56, .72))); paint = n.mix(path, grass, n.mix(n.math('MULTIPLY', rim, .35), earth, '#9a9552'))      # a little damp right under its edge
    elif kind == 'rock':
        stone = n.mix(n.ramp(n.math('ADD', attr('tone'), off(n.noise(1.1, 3), .55)), .15, .85), c[0], c[1]); stone = n.mix(n.math('MULTIPLY', brush(1.6, .5, .55, .75), .30), stone, '#e2d9c2')      # one tone to a face, washed over with blotches and pale strokes
        stone = n.mix(n.math('MULTIPLY', n.ramp(n.noise(.8, 2), .46, .64), .6), stone, '#8b97a6')                                                    # cool grey where the stone is weathered
        stone = n.mix(n.math('MULTIPLY', n.ramp(n.add('SeparateXYZ', {'Vector': n.co}).outputs['Z'], .22, .0), .55), stone, '#7b8390')                # and darker toward the ground it stands in
        warp = n.add('VectorMath', {0: n.co, 1: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': n.co, 'Scale': 2.5, 'Detail': 2.0}).outputs[1], 'Scale': .35}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
        crack = n.math('MULTIPLY', n.ramp(n.cells(1.5, 'DISTANCE_TO_EDGE', co=warp), .013, .005), n.ramp(n.noise(1.3, 2), .50, .58)); stone = n.mix(n.math('MULTIPLY', crack, .85), stone, '#463d37')      # a few cracks, each drawn for a stretch and then lost
        m0 = n.math('ADD', attr('moss'), off(n.noise(2.4, 3), 1.0)); moss = n.ramp(m0, .50, .60); paint = n.mix(moss, stone, n.mix(n.ramp(m0, .55, 1.0), c[2], n.mix(brush(3, .4), c[3], '#a6cf58')))      # moss in soft patches, darker at their rim
    elif kind == 'bark':                                    # plates that run along the branch, from the attribute 'grain' of tree.py
        g = n.add('Attribute', attribute_name='grain').outputs['Vector']; strip = n.noise(1, 2, .5, co=n.scaled(16, 16, .55, co=g)); paint = n.mix(n.ramp(strip, .40, .45), c[0], n.mix(n.ramp(strip, .60, .64), c[1], c[2]))
    else:
        dry = n.ramp(n.add('ObjectInfo').outputs['Random'], .86, .88); paint = n.mix(n.ramp(attr('along'), .05, .85), c[0], n.mix(dry, c[1], c[2]))
    seen = n.add('ShaderToRGB', {'Shader': n.add('BsdfDiffuse', {'Color': (1, 1, 1, 1)})}); lit = n.ramp(n.add('RGBToBW', {'Color': seen.outputs[0]}).outputs[0], 1.6, 2.4)      # a sun of 100 against a sky of 1: only shade falls below
    out = n.add('Emission', {'Color': n.mix(1.0, paint, n.mix(lit, shade, sun), 'MULTIPLY')}); n.nt.links.new(out.outputs[0], n.out.inputs['Surface'])
    m.diffuse_color = lin(c[1]); m['plain'] = lin(c[1])[:3]; m['land'] = kind; return m


def ground(size=(30, 30), path=None, width=2.4, relief=.4, seed=1, cell=.2, at=(0, 0, 0), name='ground', material=None):
    """A field with gentle rises and, if asked for, a worn path. size: metres in x and y. path: (x, y) points the path runs through, as
    seen from above; width: how wide it is trodden. relief: metres from the lowest to the highest place, roughly. cell: the size of one
    face. The path is trodden in: a bed below the turf with a bank, two ruts and lumps. The attribute 'soil' is 1 on the path and 0 in
    the grass, with a torn border, and 'damp' is high where the earth lies low; keep_off(ground) gives the path to flora.cover. -> object"""
    if min(size) <= 0 or cell <= 0 or width <= 0 or relief < 0: raise ValueError(f'size={size}, cell={cell}, width={width}, relief={relief}: metres, more than 0 (relief may be 0)')
    nx, ny = max(2, round(size[0] / cell)), max(2, round(size[1] / cell))
    if nx * ny > 1_000_000: raise ValueError(f'{nx * ny:,} faces is more than a ground needs: raise cell= (it is {cell} m)')
    X, Y = np.meshgrid((np.arange(nx + 1) / nx - .5) * size[0], (np.arange(ny + 1) / ny - .5) * size[1]); P = np.stack([X.ravel(), Y.ravel()], 1)
    big = relief * (_noise(P / 11, seed) - .5) * 1.5; small = relief * (_noise(P / 3.7, seed + 1) - .5) * .3; soil = np.zeros(len(P)); bed = np.zeros(len(P)); damp = np.zeros(len(P))
    if path is not None:
        line = np.asarray(path, float)
        if line.ndim != 2 or line.shape[0] < 2 or line.shape[1] != 2: raise ValueError('path is two or more (x, y) points')
        d = _to_line(P, _curve(line)) + ((_noise(P / 1.7, seed + 2) - .5) * .6 + (_noise(P / .45, seed + 3) - .5) * .2) * min(width, 3.0)      # torn at two sizes, and never torn through
        t = np.clip((d - (width / 2 - .35)) / .7, 0, 1); soil = 1 - t * t * (3 - 2 * t); mid = _to_line(P, _curve(line)); track = min(.45, width * .2)
        rut = np.exp(-((mid - track) / .17) ** 2) * (.55 + .9 * _noise(P / 2.3, seed + 4)); lump = _noise(P / .7, seed + 5) - .5      # two ruts beside a middle that stands, and lumps
        bed = -.07 * soil - .035 * rut * soil + .03 * lump * soil; damp = np.clip(.25 + .6 * rut - .9 * lump, 0, 1) * soil
    i, j = np.meshgrid(np.arange(nx), np.arange(ny)); a = (j * (nx + 1) + i).ravel(); F = np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1)
    me = bpy.data.meshes.new(name); me.from_pydata(np.column_stack([P, big + small * (1 - soil) + bed]).tolist(), [], F.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); _value(me, 'soil', soil); _value(me, 'damp', damp)
    me.materials.append(material or painted('turf')); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at; o['land'] = 'ground'; o['cell'] = float(max(size[0] / nx, size[1] / ny)); return o


def keep_off(ground, more=0.0):
    """Where the path of a ground is, as (x, y, radius) circles for flora.cover(avoid=...), so that no grass stands on the earth.
    more: metres of bare ground beside the path."""
    a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    me = ground.data; s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); bpy.context.view_layer.update()
    W = np.array(ground.matrix_world); P = P.reshape(-1, 3)[s > .5] @ W[:3, :3].T + W[:3, 3]; r = float(ground.get('cell', .25)) * .75 + more; return [(float(x), float(y), r) for x, y, _ in P]


def _stone(bm, layers, rng, half, cuts, chips, detail, at=(0, 0), tall=None, number=0):
    """Adds one block with rounded edges to a bmesh and cuts it with planes, as a mason would: every cut leaves one flat face with crisp edges."""
    import bmesh
    cut, stone = layers; D, F = parts.ball(detail); D = unit(D); a = np.asarray(half, float); reach = lambda d: (np.abs(d / a) ** 3.4).sum(-1) ** (-1 / 3.4); low = .55 * a[2]; c = np.array([at[0], at[1], low])
    vs = [bm.verts.new(p) for p in D * reach(D)[:, None] + c]
    for f in F: bm.faces.new([vs[i] for i in f])[stone] = number
    planes = [((0, 0, -1.0), low), (unit((rng.normal(0, .12), rng.normal(0, .12), 1)), a[2] * rng.uniform(.72, .9))]      # flat where it stands, nearly flat on top
    for _ in range(cuts):
        n = unit(rng.normal(size=3) * (1, 1, .55)); n[2] = abs(n[2]) if n[2] < -.3 else n[2]; planes.append((n, reach(n) * rng.uniform(.62, .9)))
    for _ in range(round(chips * 16)):                       # flakes broken off: shallow cuts that only take a corner or an edge
        n = unit(rng.normal(size=3)); n[2] = abs(n[2]); planes.append((n, reach(n) * rng.uniform(.88, .97)))
    for k, (n, h) in enumerate(planes):
        mine = [f for f in bm.faces if f[stone] == number]; geom = list(dict.fromkeys(v for f in mine for v in f.verts)) + list(dict.fromkeys(e for f in mine for e in f.edges)) + mine      # in the order of the mesh: a set would give another rock each time
        got = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=tuple(c + np.asarray(n) * h), plane_no=tuple(n), clear_outer=True); rim = [e for e in got['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        for f in bmesh.ops.edgeloop_fill(bm, edges=rim)['faces'] if len(rim) > 2 else (): f[cut] = k + 1; f[stone] = number
    mine = [f for f in bm.faces if f[stone] == number]
    if tall:
        top = max(v.co.z for f in mine for v in f.verts)
        for v in {v for f in mine for v in f.verts}: v.co.z *= tall / top


def rock(size=(1.5, 1.2, .9), cuts=10, chips=.5, feet=2, moss=.4, seed=1, at=(0, 0, 0), turn=0.0, name='rock', material=None, detail=4, soft=1.0, tufts=True):
    """A boulder as a painter blocks it in: a rounded block cut by planes into a few flat faces, some flakes broken off, smaller stones at
    its foot. size: width, depth and height in metres. cuts: how many planes; chips: 0 none, 1 many flakes. moss: 0 none, 1 thick, on
    what looks up, with small blades of grass in it (tufts=False leaves them out). soft: how worn the edges are, 0 crisp. turn: degrees about the upright. It stands on z = 0 of `at` with a flat base. Attributes: 'tone' (how light the stone
    of each face is, one value to a cut face) and 'moss'. -> object"""
    import bmesh
    if min(size) <= 0 or cuts < 0 or feet < 0 or not 0 <= chips <= 1 or not 0 <= moss <= 1 or not 1 <= detail <= 6: raise ValueError(f'size={size} in metres above 0, cuts={cuts} and feet={feet} 0 or more, chips={chips} and moss={moss} from 0 to 1, detail={detail} from 1 to 6')
    rng = np.random.default_rng(seed * 811 + 3); a = np.array([size[0] / 2, size[1] / 2, size[2] / 1.36]); bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone')
    _stone(bm, layers, rng, a, cuts, chips, detail, tall=size[2])
    for i in range(feet):
        f = rng.uniform(.28, .45); q = rng.uniform(0, 2 * math.pi); _stone(bm, layers, rng, a * f * rng.uniform(.85, 1.25, 3) * (1, 1, .8), max(3, cuts // 2), chips, max(1, detail - 1), (math.cos(q) * a[0] * .88, math.sin(q) * a[1] * .88), number=i + 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); hard = list(dict.fromkeys(e for f in bm.faces if f[layers[0]] for e in f.edges))
    for f in bm.faces: f.smooth = True
    if soft > 0:                                            # worn edges and faces that are not quite flat: a stone that has lain there for an age
        bmesh.ops.bevel(bm, geom=hard, offset=soft * min(size) * .06, segments=2, profile=.5, affect='EDGES'); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        for v in bm.verts:
            if v.co.z > 1e-4: v.co += v.normal * (soft * min(size) * .03) * float(_noise(np.array([[v.co.x + v.co.z, v.co.y - v.co.z]]) * 2.2 / max(size[:2]), seed + 9)[0] - .5)
            v.co.z = max(v.co.z, 0.0)                       # whatever is rounded or pushed, it still stands flat on the ground
    else:
        for e in hard: e.smooth = False                     # a cut face is flat, and its edge is an edge
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); m = len(me.polygons); me.update()
    if soft > 0:                                            # the large faces decide the shading: flat faces stay flat, and their edges turn softly
        area = np.empty(m, np.float32); me.polygons.foreach_get('area', area); fn = np.empty(m * 3, np.float32); me.polygons.foreach_get('normal', fn); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); tot = np.empty(m, np.int32); me.polygons.foreach_get('loop_total', tot)
        acc = np.zeros((len(me.vertices), 3)); np.add.at(acc, lv, np.repeat(fn.reshape(-1, 3) * area[:, None], tot, 0)); me.normals_split_custom_set_from_vertices(unit(acc).tolist())
    own, which = np.empty(m, np.int32), np.empty(m, np.int32); me.attributes['cut'].data.foreach_get('value', own); me.attributes['stone'].data.foreach_get('value', which)
    N = np.empty(m * 3, np.float32); me.polygons.foreach_get('normal', N); key = own + 1000 * which; light = _hash(key.astype(np.int64), key.astype(np.int64) * 7 + 1, seed)
    _value(me, 'tone', np.where(own > 0, np.clip(.5 + (light - .5) + .25 * N.reshape(-1, 3)[:, 2], 0, 1), .6), 'FACE')      # one tone to a cut face, as if each had been painted in one stroke
    for k in ('cut', 'stone'): me.attributes.remove(me.attributes[k])
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3); vn = np.empty(len(V) * 3, np.float32); me.vertices.foreach_get('normal', vn); up = vn.reshape(-1, 3)[:, 2] + (_noise(V[:, :2] * 3.0, seed) - .5) * .35
    _value(me, 'moss', np.clip((up - .72) / .25, 0, 1) * (.45 + .55 * moss) if moss else np.zeros(len(V)))      # the paint breaks this into patches: at moss=1 the top is covered, at .5 about half of it
    me.materials.append(material or painted('rock')); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler[2] = math.radians(turn); o['land'] = 'rock'
    mv = np.empty(len(V), np.float32); me.attributes['moss'].data.foreach_get('value', mv); grown = np.where((mv > .9 * (.45 + .55 * moss)) & (vn.reshape(-1, 3)[:, 2] > .9))[0]
    if tufts and len(grown):
        k = parts.Kit(); up = []
        for i in grown[rng.permutation(len(grown))[:max(4, round(size[0] * size[1] * 14))]]: _blades(k, up, rng, V[i] - (0, 0, .01), rng.uniform(.05, .11), 5, .035, .012)
        g = k.object(f'{name} moss', [painted('grass', colors=(PAINT['rock'][2], PAINT['rock'][3], '#c9dc6a'))]); g.data.normals_split_custom_set_from_vertices(np.concatenate(up).tolist()); g.parent = o; g['land'] = 'moss'
    return o


def pebbles(ground, count=70, size=(.05, .17), seed=1, name='pebbles', material=None):
    """Small stones lying on the path of a ground, as one object: real shapes, so that each throws its own little shadow. size: the
    smallest and the largest, in metres. -> object"""
    import bmesh
    a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    if count < 1 or min(size) <= 0: raise ValueError(f'count={count} one or more, size={size} in metres above 0')
    me = ground.data; s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)[s > .8]
    if not len(P): raise ValueError(f'{ground.name} has no path for pebbles to lie on')
    rng = np.random.default_rng(seed * 409 + 7); cell = float(ground.get('cell', .2)); bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone')
    for i in range(count):
        p = P[rng.integers(len(P))] + (*rng.uniform(-cell / 2, cell / 2, 2), 0); w = size[0] + (size[1] - size[0]) * rng.random() ** 2                                     # many small ones and a few large
        _stone(bm, layers, rng, np.array([w, w * rng.uniform(.6, .95), w * rng.uniform(.35, .6)]) / 2, 3, 0, 2, at=p[:2], number=i)
    bm.faces.ensure_lookup_table(); lift = {}
    for f in bm.faces:
        f.smooth = True; k = f[layers[1]]
        if k not in lift: q = P[np.argmin(np.hypot(P[:, 0] - f.verts[0].co.x, P[:, 1] - f.verts[0].co.y))]; lift[k] = (q[2] - .004, rng.uniform(.25, 1))
    for v in bm.verts: v.co.z += lift[v.link_faces[0][layers[1]]][0]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); new = bpy.data.meshes.new(name); tone = [lift[f[layers[1]]][1] for f in bm.faces]; bm.to_mesh(new); bm.free()
    _value(new, 'tone', tone, 'FACE'); _value(new, 'moss', np.zeros(len(new.vertices)))
    for k in ('cut', 'stone'): new.attributes.remove(new.attributes[k])
    new.materials.append(material or painted('rock')); o = bpy.data.objects.new(name, new); bpy.context.scene.collection.objects.link(o); o.matrix_world = ground.matrix_world.copy(); o['land'] = 'pebbles'; o['count'] = count; return o


def _blades(k, up, rng, at, height, blades, spread, width, rows=4):
    """Adds one tuft to a Kit: blades a golden angle apart, each a strip that ends in a point and bends outward with the square of its height."""
    for x, y in parts.spiral(blades, spread / math.sqrt(blades)):
        rad = math.hypot(x, y); out = parts.turned(np.array([x, y, 0]) / (rad or 1), (0, 0, 1), math.degrees(rng.normal(0, .5))); side = np.cross((0, 0, 1.0), out)
        h = height * rng.uniform(.6, 1.1) * (1 - .3 * rad / spread); lean = h * rng.uniform(.18, .6); w = width * rng.uniform(.8, 1.2); V, tag = [], []
        for i in range(rows + 1):
            t = i / rows; c = np.asarray(at, float) + (x, y, h * t * (1 - .12 * t)) + out * lean * t * t; b = w * (.55 + 1.5 * min(t, .3)) * (1 - t) ** .75      # widest a third of the way up
            V += [c] if i == rows else [c - side * b / 2, c + side * b / 2]; tag += [t] * (1 if i == rows else 2)
        k.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(rows - 1)] + [(2 * rows - 2, 2 * rows - 1, 2 * rows)], tag=np.array(tag)); up.append(np.tile(unit(np.array([0, 0, 1.0]) + out * .2), (len(V), 1)))


def tuft(height=.32, blades=9, spread=.10, width=.024, seed=1, name=None, material=None, collection=None, link=True):
    """One tuft of drawn grass for flora.cover: a few broad blades that end in a point and bend outward, each blade a strip of four rows.
    They stand a golden angle apart, so none hides another. Every blade is shaded as if it looked straight up: a whole field then takes one
    tone and does not flicker, and only cast shadows divide it. Make four or more with different seeds. -> object"""
    if height <= 0 or blades < 1 or spread <= 0 or width <= 0: raise ValueError(f'height={height}, spread={spread} and width={width} in metres above 0, blades={blades} one or more')
    rng = np.random.default_rng(seed * 57 + 5); k = parts.Kit(); up = []; _blades(k, up, rng, (0, 0, 0), height, blades, spread, width)
    o = k.object(name or f'tuft {seed}', [material or painted('grass')], collection, link); o.data.normals_split_custom_set_from_vertices(np.concatenate(up).tolist()); o['nature'] = 'tuft'; return o


def verge(ground, per_m2=110, height=.22, seed=1, name='verge', material=None):
    """Where grass meets a path it does not stop on a line: it gets shorter, thinner and paler, and a few tufts stand out on the earth.
    This is that strip for a ground from land.ground: short tufts, many and tall by the turf, few and low on the path. Use it with
    flora.cover(avoid=land.keep_off(ground)), which ends the tall grass at the border. per_m2: tufts on a square metre
    where they stand thickest. -> object; o['count'] says how many."""
    a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    if per_m2 <= 0 or height <= 0: raise ValueError(f'per_m2={per_m2} and height={height} must both be more than 0')
    me = ground.data; s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3); cell = float(ground.get('cell', .2))
    rng = np.random.default_rng(seed * 263 + 11); band = np.where((s > .02) & (s < .97))[0]
    if not len(band): raise ValueError(f'{ground.name} has no path, so no verge')
    want = np.clip(1.1 - s[band], 0, 1) ** 1.6 * (.35 + .65 * _noise(P[band, :2] / .6, seed + 6)); n = rng.poisson(per_m2 * cell * cell * want); i = np.repeat(band, n)      # thinner toward the path, and in patches
    if not len(i): raise ValueError('no tuft grew: raise per_m2')
    Q = P[i] + np.column_stack([rng.uniform(-cell / 2, cell / 2, (len(i), 2)), np.full(len(i), -.008)]); q = rng.uniform(0, 2 * math.pi, len(i)); M = [parts.frame((0, 0, 0), (math.cos(x), math.sin(x), 0), (0, 0, 1))[:3, :3] for x in q]
    pale = material or painted('grass', colors=('#69a83b', '#c4de63', '#e3d25a'), name='painted verge'); src = [tuft(height, 7, .07, .02, seed * 10 + j, f'{name} tuft {j}', pale, link=False) for j in range(4)]
    o = tree._points(name, Q, M, rng.uniform(.75, 1.15, len(i)) * (1 - .6 * s[i]), rng.integers(0, 4, len(i)), {'limb': rng.random(len(i)), 'reach': np.zeros(len(i))}, src); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = ground.matrix_world.copy(); o['nature'] = 'cover'; o['count'] = len(i); o['faces'] = len(i) * len(src[0].data.polygons); return o
