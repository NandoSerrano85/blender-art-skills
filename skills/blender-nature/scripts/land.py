"""A drawn meadow for anime backgrounds: painted ground with a worn path, boulders cut to a few flat faces, and grass in broad blades.
Every surface is paint in two flat tones, and the whole picture shares one tint for what the sun reaches and one for what lies in shade.
That one pair is what makes separate things read as one painting. Eevee only: a real sun casts the shadows, and the material turns its
light into a clean edge. Units are metres.

    import land, drawn, flora, tree
    land.sun((-.6, -.4, .7)); g = land.ground((30, 30), path=[(-15, -2), (-3, 1), (4, -1), (15, 3)])
    land.rock((1.6, 1.2, .9), at=(-4, 3, 0), moss=.5, on=g); land.pebbles(g)
    land.verge(g); flora.cover(g, [land.tuft(seed=i) for i in range(4)], per_m2=90, contrast=.3, avoid=land.keep_off(g))
    t = tree.grow('oak', detail=.15, at=(7, 10, 0)); drawn.foliage(t, land.painted('leaf')); drawn.trunk(t); t.wood.data.materials[0] = land.painted('bark')
"""
import ast, math
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'land.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import green, parts, tree
from parts import unit
from nodes import Nodes, lin

SUN, SHADE = '#fff3dc', '#8a98bb'                           # what the lit and the shaded paint are multiplied by, everywhere in one picture
PAINT = {'turf': ('#6cad42', '#aad152', '#bf9f68', '#dac388', '#ecdaa2'),            # two greens; damp, plain and bleached earth
         'rock': ('#9b9f9f', '#cdc3ad', '#4b8033', '#88b64c'),                       # shaded and lit stone, two mosses
         'grass': ('#4f8f33', '#b9dc5c', '#e3d25a'),                                 # foot, tip, and the tip of the few dry blades
         'leaf': ('#3f8f38', '#5fae3e', '#b4d95a'),                                  # two greens that clusters vary between, and the leaves the sun is full on
         'bark': ('#4b3a30', '#7b5f49', '#a98a68'),
         'moss': ('#3f7a30', '#6ea53f', '#a6cf58')}                                  # the shaded side, the cushion, and its crown                                  # furrow, plate and the edge of a plate
# What weathers the stone of painted('rock'), each from 0 to 1. line_vary: how unevenly wide the pale worn line is. line_break: how much of it
# is rubbed out. line_shade: how much of it is left where the stone is in shade. patches: brush patches, soft edged here and hard there, each
# ending with its plane. tear: how ragged the edge of the shade is on the round skin (a flat face is lit evenly, so it has none). blots: three large washes, each with a darker rim. lichen: pale spots.
WEATHER = {'line_vary': .7, 'line_break': .45, 'line_shade': .15, 'patches': .3, 'tear': .25, 'blots': 0.0, 'lichen': .3}
SHORT = .15                                                  # a worn strip shorter than this share of the stone's smallest side gets no line: a chip of line reads as a scratch
FLAKES = (.11, .035)                                        # how deep the two kinds of second cut of a boulder go, as shares of a block's smallest side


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


def _number(what, v, least=None, most=None, whole=False):
    """v as a number, or a ValueError that says in words what was wanted."""
    ok = isinstance(v, (int, float, np.integer, np.floating)) and math.isfinite(v) and (not whole or float(v) == int(v))
    if ok and (least is None or v >= least) and (most is None or v <= most): return int(v) if whole else float(v)
    span = f' from {least} to {most}' if most is not None else f' of {least} or more' if least is not None else ''
    raise ValueError(f'{what}={v!r}: {"a whole number" if whole else "a number"}{span} is wanted')


def _numbers(what, v, n):
    try: a = np.asarray(v, float)
    except (TypeError, ValueError): a = None
    if a is None or a.shape != (n,) or not np.isfinite(a).all(): raise ValueError(f'{what}={v!r}: {n} numbers are wanted')
    return a


def _lin(c):
    """nodes.lin, but a colour that is not one is refused in words."""
    if isinstance(c, str):
        h = c.lstrip('#'); h = ''.join(x * 2 for x in h) if len(h) == 3 else h
        if len(h) == 6 and all(x in '0123456789abcdefABCDEF' for x in h): return lin('#' + h)
    elif hasattr(c, '__len__') and len(c) in (3, 4) and all(isinstance(x, (int, float)) and 0 <= x for x in c): return lin(c)
    raise ValueError(f"{c!r} is not a colour: '#rrggbb' or '#rgb', or three linear numbers of 0 or more")


def _value(me, name, values, domain='POINT'):
    a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', domain); a.data.foreach_set('value', np.asarray(values, np.float32)); return a


def _hex(c): return '#' + ''.join(f'{round(255 * (12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055)):02x}' for x in (min(1.0, y) for y in c[:3]))


def tones(paint, sun=SUN, shade=SHADE):
    """(lit, shaded) of one paint under the two tints of the picture, as '#rrggbb'. For a material from elsewhere that takes its two colours
    itself, such as a crown: toon.toon('crown', *land.tones('#569e40'))."""
    p = _lin(paint); return _hex([a * b for a, b in zip(p, _lin(sun))]), _hex([a * b for a, b in zip(p, _lin(shade))])


def sun(direction=(-.6, -.4, .7), name='land sun'):
    """The one sun of the picture, shining FROM direction. Turn it to move every shadow. It is made in the scene you are in, and found there
    again by a mark, so an object of yours that has the name is left alone. Its light is only read to tell lit from shaded, so it is far
    brighter than a sun for photographs: other materials need their own light. -> object"""
    d = Vector(_numbers('direction', direction, 3))
    if d.length < 1e-6 or d.z <= 0: raise ValueError(f'direction={direction}: where the sun stands, above the ground')
    sc = bpy.context.scene; o = next((x for x in sc.objects if x.get('land sun') == name and x.type == 'LIGHT' and x.data.type == 'SUN'), None)
    if o is None: o = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN')); o['land sun'] = name; sc.collection.objects.link(o)
    o.data.energy, o.data.angle = 100.0, 0.0; o.rotation_mode = 'QUATERNION'; q = Vector((0, 0, 1)).rotation_difference(d.normalized()); o.rotation_quaternion = q
    if o.parent:                                             # under a turned parent the direction is still the one in the world
        bpy.context.view_layer.update(); o.matrix_world = Matrix.LocRotScale(o.matrix_world.translation, q, (1, 1, 1))
    return o


def _material(m):
    if m is not None and not isinstance(m, bpy.types.Material): raise ValueError(f'material={m!r} is not a material: give one, or None for the paint')


def _lamp():
    """The sun the leaves read: the land.sun of the scene in hand, whatever its name, else a sun of the user's strong enough to light the
    paint, else a new one. A second sun beside the user's own would fill the shadows."""
    suns = [x for x in bpy.context.scene.objects if x.type == 'LIGHT' and x.data.type == 'SUN' and not x.hide_render]
    return next((x for x in suns if x.get('land sun') == 'land sun'), None) or next((x for x in suns if x.get('land sun')), None) or next((x for x in suns if x.data.energy >= 50), None) or sun()


CARD_SOLID = (6 / 512, 6 / 512)                              # a place in the leaf cards' picture that is never cut out: for what is no card


def card_picture(size=512):
    """The picture of the leaf cards: four clumps of small leaves of our own shape, each in a quarter, the leaves in slightly different
    tones with the rib showing, cut out by alpha. It is grey: the colour is the paint's. Made once in a .blend. -> image"""
    had = bpy.data.images.get('leaf cards')
    if had is not None and had.get('nature') == 'leaf cards': return had
    rng = np.random.default_rng(7); big = size * 2; val = np.full((big, big), .9, np.float32); alpha = np.zeros((big, big), np.float32); cell = big // 2
    u = np.linspace(0, 1, 14); wide = np.array([parts.OUTLINE['ovate'](min(max(x, 1e-6), 1 - 1e-9)) for x in u]) * .5
    for k in range(4):
        x0, y0 = k % 2 * cell, k // 2 * cell
        for j in range(26):                                       # many small leaves that point every way: leaves that all point outward read as one big flower
            turn = 2.39996 * j + rng.uniform(0, .7); far = .3 * math.sqrt((j + .5) / 26) * rng.uniform(.8, 1.15); at = np.array((math.cos(turn), math.sin(turn))) * far; way = turn + rng.uniform(-1.9, 1.9)
            d = np.array((math.cos(way), math.sin(way))); side = np.array((-d[1], d[0])); long = rng.uniform(.17, .27); start = at - d * long * .45; tone = rng.uniform(.84, 1.06)
            pts = (np.array([start + d * long * a + side * long * .62 * w for a, w in zip(u, wide)] + [start + d * long * a - side * long * .62 * w for a, w in zip(u[::-1], wide[::-1])]) + .5) * cell
            lo = np.clip(np.floor(pts.min(0)).astype(int), 0, cell - 1); hi = np.clip(np.ceil(pts.max(0)).astype(int) + 1, 1, cell)
            if (hi <= lo).any(): continue
            X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5); inside = np.zeros(X.shape, bool)
            for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, axis=0)):
                if ay != by: inside ^= ((ay > Y) != (by > Y)) & (X < ax + (bx - ax) * (Y - ay) / (by - ay))
            half = ((X - (start[0] + .5) * cell) * side[0] + (Y - (start[1] + .5) * cell) * side[1]) > 0
            val[y0 + lo[1]:y0 + hi[1], x0 + lo[0]:x0 + hi[0]][inside] = (tone * np.where(half, 1.0, .88))[inside]; alpha[y0 + lo[1]:y0 + hi[1], x0 + lo[0]:x0 + hi[0]][inside] = 1.0
    for k in range(4):                                            # one clump to a quarter: a leaf that touches no other would show as a speck beside the crown
        a = alpha[k // 2 * cell:k // 2 * cell + cell, k % 2 * cell:k % 2 * cell + cell]; keep = np.zeros(a.shape, bool); c = cell // 2; r = cell // 10; keep[c - r:c + r, c - r:c + r] = a[c - r:c + r, c - r:c + r] > .5
        while True:
            more = keep.copy(); more[1:] |= keep[:-1]; more[:-1] |= keep[1:]; more[:, 1:] |= keep[:, :-1]; more[:, :-1] |= keep[:, 1:]; more &= a > .5
            if (more == keep).all(): break
            keep = more
        a[~keep] = 0.0
        yy, xx = np.mgrid[:cell, :cell]; a[((yy - c) / cell) ** 2 + ((xx - c) / cell) ** 2 < .17 ** 2] = 1.0        # a full middle holds the leaves together when the picture is small on screen
        v = val[k // 2 * cell:k // 2 * cell + cell, k % 2 * cell:k % 2 * cell + cell]; v[v == 0] = .8
    alpha[:24, :24] = 1.0; val[:24, :24] = .9
    small = lambda a: a.reshape(size, 2, size, 2).mean((1, 3))
    v, a = small(val), small(alpha); v = np.clip(v, 0, 1); srgb = np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
    img = bpy.data.images.new('leaf cards', size, size, alpha=True); img.pixels.foreach_set(np.dstack([srgb, srgb, srgb, a]).astype(np.float32).ravel()); img.pack(); img['nature'] = 'leaf cards'
    return img


def card_of(material):
    """The leaf cards' kind of a leaf paint: the same colours and tints, with the cards' picture on them."""
    colours, sun, shade = ast.literal_eval(material['made'])
    return painted('leaf', colours, sun, shade, card=True)


def painted(kind='turf', colors=None, sun=SUN, shade=SHADE, name=None, weather=None, unlit=False, card=False):
    """The paint of one kind of surface, lit in two flat tones. kind: 'turf' is ground, two greens in brushed patches and two earths where
    the attribute 'soil' says path: blotched, streaked and speckled earth, darker where 'damp' says the ground lies low; 'rock' has one
    tone to a face, from 'tone', and moss where 'moss' says so; 'grass' runs from foot to tip along 'along', and a few tufts are dry;
    'bark' is furrowed along the 'grain' of a tree's wood; 'leaf' is for drawn.foliage, in three tones from the sun's direction alone, so
    that leaves throw no crumbs of shadow on each other. colors: the kind's own, in the order of land.PAINT. sun, shade: the two tints;
    keep one pair for a whole picture. weather: for 'rock', values of land.WEATHER to change, as {'lichen': .8}; land.rock and land.boulder
    share this paint, so that they read as one set. It needs Eevee, land.sun() (or one sun of 50 or more) and a sky no brighter than 1.
    unlit: the paint alone, as if everything were lit and both tints white: no light is read, no sun is needed, and it can be baked
    (game.bake). The leaves' highlight and the dry tufts of the grass are left to whoever lights it. card: for 'leaf', the paint of the leaf
    cards of a game tree: card_picture() cuts it out, and both sides of a card are lit as one. -> material"""
    if kind not in PAINT: raise ValueError(f'no paint {kind!r}; there are {", ".join(sorted(PAINT))}')
    c = tuple(colors or PAINT[kind])
    if len(c) != len(PAINT[kind]): raise ValueError(f'{kind} takes {len(PAINT[kind])} colours, in the order of land.PAINT[{kind!r}]; got {len(c)}')
    if unlit: sun = shade = '#ffffff'
    c = tuple(_hex(_lin(x)) for x in c); sun, shade = _hex(_lin(sun)), _hex(_lin(shade))      # every colour in full, so that nothing fails half way through a material
    if weather is not None and (kind != 'rock' or not isinstance(weather, dict) or set(weather) - set(WEATHER)): raise ValueError(f"weather={weather!r}: for 'rock', a dict with any of {', '.join(WEATHER)}")
    worn_by = {k: _number(f'weather[{k!r}]', v, 0, 1) for k, v in {**WEATHER, **(weather or {})}.items()} if kind == 'rock' else None
    lamp = _lamp() if kind == 'leaf' and not unlit else None           # the leaves read where this very sun stands, so each sun has a leaf paint of its own
    if card and (kind != 'leaf' or unlit): raise ValueError("card=True is the leaf paint of a game tree's cards: painted('leaf', card=True)")
    m, new = green._own(name or f"{'unlit' if unlit else 'painted'} {kind}{' card' if card else ''}", str((kind, c, sun, shade, *(('card',) if card else ()), *(worn_by.values() if worn_by else ()), *((lamp.name,) if lamp else ()), *(('unlit',) if unlit else ()))))
    if not new:
        if lamp is not None:                                 # a sun that was deleted and made again keeps its name: point at the new one
            for d in m.node_tree.animation_data.drivers: d.driver.variables[0].targets[0].id = lamp
        return m
    n = Nodes(m.name); attr = lambda a: n.add('Attribute', attribute_name=a).outputs['Fac']; brush = lambda s, turn, lo=.44, hi=.56, co=None: n.ramp(n.noise(1, 1.5, co=n.scaled(s, s * .3, s, co=n.scaled(rot=(0, 0, turn), **({} if co is None else {'co': co})))), lo, hi)      # turned first, then stretched: a Mapping node on its own stretches first
    off = lambda v, k: n.math('MULTIPLY', n.math('SUBTRACT', v, .5), k)
    clusters = lambda: n.mix(attr('tint'), c[0], c[1])       # one colour to a cluster of leaves, between the two greens
    if kind == 'leaf' and unlit:
        out = n.add('Emission', {'Color': clusters()}); n.nt.links.new(out.outputs[0], n.out.inputs['Surface']); m.diffuse_color = lin(c[1]); m['plain'] = lin(c[1])[:3]; m['land'] = kind; return m
    if kind == 'leaf':                                      # lit by where the sun stands and by the ball a cluster sits on, never by the shadow of the leaf beside it
        way = n.add('CombineXYZ')
        for i in range(3):
            d = way.inputs[i].driver_add('default_value').driver; d.type, d.expression = 'SCRIPTED', 'v'; v = d.variables.new(); v.name, v.type = 'v', 'SINGLE_PROP'; v.targets[0].id, v.targets[0].data_path = lamp, f'matrix_world[2][{i}]'
        unit_way = n.add('VectorMath', {0: way.outputs[0]}, operation='NORMALIZE').outputs['Vector']; geo = n.add('NewGeometry'); facing = n.add('VectorMath', {0: geo.outputs['Normal'], 1: unit_way}, operation='DOT_PRODUCT').outputs['Value']
        if card: facing = n.math('MULTIPLY', facing, n.math('SUBTRACT', 1.0, n.math('MULTIPLY', geo.outputs['Backfacing'], 2.0)))      # the back of a card has the mass's normal too
        l = n.math('ADD', facing, off(attr('open'), 1.1))
        half, full = n.ramp(l, -.32, .16), n.ramp(l, .22, .78); between = _hex([.42 * a + .58 * b for a, b in zip(lin(shade), lin(sun))]); deep = _hex([.8 * a for a in lin(shade)])
        paint = n.mix(n.math('MULTIPLY', full, .8), clusters(), c[2]); col = n.mix(1.0, paint, n.mix(half, deep, n.mix(full, between, sun)), 'MULTIPLY')
        m['made'] = str((list(c), sun, shade))
        if card:
            t = n.add('TexImage'); t.image = card_picture(); col = n.mix(1.0, col, t.outputs['Color'], 'MULTIPLY'); out = n.add('Emission', {'Color': col})
            cut = n.add('MixShader', {0: n.math('GREATER_THAN', t.outputs['Alpha'], .5), 1: n.add('BsdfTransparent').outputs[0], 2: out.outputs[0]}); n.nt.links.new(cut.outputs[0], n.out.inputs['Surface']); m.surface_render_method = 'DITHERED'; m['card'] = 1
        else: out = n.add('Emission', {'Color': col}); n.nt.links.new(out.outputs[0], n.out.inputs['Surface'])
        m.diffuse_color = lin(c[1]); m['plain'] = lin(c[1])[:3]; m['land'] = kind; return m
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
        w = worn_by; xyz = n.add('SeparateXYZ', {'Vector': n.co}).outputs['Z']
        k = attr('grain_k'); far_ = n.add('VectorMath', {0: n.co, 'Scale': n.math('ADD', k, n.math('LESS_THAN', k, 1e-6))}, operation='SCALE').outputs[0]      # a large rock shows more marks than a small one, and larger ones: as the square root of its size
        torn = n.add('VectorMath', {0: far_, 1: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': far_, 'Scale': 3.2, 'Detail': 3.0}).outputs[1], 'Scale': .45}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
        soft_ = n.ramp(n.noise(1.7, 1, co=n.scaled(rot=(1.1, .4, .7), co=far_)), .42, .62, .004, .13)      # the edge of a patch is hard in one place and soft in the next
        lot = attr('lot'); own_ = n.add('VectorMath', {0: torn, 1: n.add('VectorMath', {0: n.add('CombineXYZ', {k_: n.math('MULTIPLY', lot, v) for k_, v in (('X', 23.1), ('Y', 31.7), ('Z', 17.3))}).outputs[0], 'Scale': 1.0}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]      # every plane has patches of its own: a patch ends where its plane ends
        dabs = n.math('ADD', n.math('DIVIDE', n.math('SUBTRACT', n.noise(1.9, 2, co=own_), .53), soft_), .5, clamp=True)      # brush patches
        low = n.math('ADD', n.math('DIVIDE', n.math('SUBTRACT', n.noise(2.6, 2, co=n.scaled(rot=(.6, 1.9, .3), co=own_)), .56), soft_), .5, clamp=True)
        stone = n.mix(n.ramp(n.math('ADD', attr('tone'), off(n.noise(1.1, 3, co=far_), .25)), .15, .85), c[0], c[1]); stone = n.mix(n.math('MULTIPLY', brush(1.6, .5, .55, .75, co=far_), .18), stone, '#e2d9c2')      # one tone to a face, washed over with blotches and pale strokes
        stone = n.mix(n.math('MULTIPLY', dabs, w['patches']), stone, '#2e2a1f', 'ADD'); stone = n.mix(n.math('MULTIPLY', low, w['patches']), stone, '#dadde7', 'MULTIPLY')      # lighter and darker, whatever the tone under it
        stone = n.mix(n.math('MULTIPLY', n.ramp(n.noise(.8, 2, co=far_), .46, .64), .6), stone, '#8b97a6')                                                   # cool grey where the stone is weathered
        where = attr('wash'); gen = n.add('VectorMath', {0: n.add('TexCoord').outputs['Generated'], 1: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': n.co, 'Scale': 2.1, 'Detail': 3.0}).outputs[1], 'Scale': .34}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
        for i, wash in enumerate(('#9c86ad', '#869f78', '#7e9bc6')):      # three large washes, as watercolour dries: pale inside, darker at the rim; every stone has them elsewhere
            spot = n.add('CombineXYZ', {k: n.math('ADD', n.math('FRACT', n.math('MULTIPLY', where, 7.31 * (i + 1) + 3.17 * j)), .17) for j, k in enumerate(('X', 'Y', 'Z'))}).outputs[0]
            d = n.add('VectorMath', {0: gen, 1: spot}, operation='DISTANCE').outputs['Value']; rim = n.math('MULTIPLY', n.ramp(d, .27, .30), n.ramp(d, .36, .33))
            stone = n.mix(n.math('MULTIPLY', n.ramp(d, .35, .33), .45 * w['blots']), stone, wash); stone = n.mix(n.math('MULTIPLY', rim, .8 * w['blots']), stone, _hex([.6 * x for x in lin(wash)]))
        stone = n.mix(n.math('MULTIPLY', n.ramp(xyz, .22, .0), .55), stone, '#7b8390')                                                               # and darker toward the ground it stands in
        warp = n.add('VectorMath', {0: far_, 1: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': far_, 'Scale': 2.5, 'Detail': 2.0}).outputs[1], 'Scale': .35}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
        crack = n.math('MULTIPLY', n.math('MULTIPLY', n.ramp(n.cells(1.5, 'DISTANCE_TO_EDGE', co=warp), .013, .005), n.ramp(n.noise(1.3, 2, co=far_), .50, .58)), n.ramp(attr('tone'), .30, .36))      # cracked facets and whole ones: a crack ends where its facet ends
        stone = n.mix(n.math('MULTIPLY', crack, .85), stone, '#463d37')      # a few cracks, each drawn for a stretch and then lost
        up = n.add('SeparateXYZ', {'Vector': n.add('NewGeometry').outputs['Normal']}).outputs['Z']
        clumps = n.math('MULTIPLY', n.ramp(n.noise(2.2, 2, co=n.scaled(rot=(.3, .8, 1.4), co=far_)), .62 - .18 * w['lichen'], .68 - .18 * w['lichen']), n.ramp(up, -.1, .3))      # lichen: round spots in colonies, never underneath
        hub = attr('hub'); middle = n.math('DIVIDE', n.add('VectorMath', {0: n.co, 1: n.add('Attribute', attribute_name='mid').outputs['Vector']}, operation='DISTANCE').outputs['Value'], hub)
        clumps = n.math('MULTIPLY', clumps, n.math('MAXIMUM', n.math('LESS_THAN', hub, 1e-6), n.ramp(middle, .7, 1.0)))      # and not in the middle of the broadest plane: by its edges, on the other faces
        flecks = n.add('VectorMath', {0: far_, 1: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': far_, 'Scale': 2.5, 'Detail': 2.0}).outputs[1], 'Scale': .35}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
        grain = off(n.noise(40, 2, co=far_), .5); spots = n.math('MAXIMUM', n.ramp(n.math('ADD', n.cells(8, co=flecks), grain), .34, .28), n.ramp(n.math('ADD', n.cells(21, co=flecks), grain), .32, .26)); pale = n.mix(n.ramp(n.noise(1.5, 1, co=far_), .50, .56), '#c6ceb0', '#c4b684')
        stone = n.mix(n.math('MULTIPLY', n.math('MULTIPLY', clumps, spots), min(1.0, 2.5 * w['lichen'])), stone, pale)
        stone = n.mix(n.math('MULTIPLY', n.ramp(attr('seam'), .4, .6), .85), stone, '#4a4340')      # a boulder: a dark line in the crevice where two blocks meet
        stone = n.mix(n.math('MULTIPLY', n.ramp(n.noise(1, 2, co=n.scaled(1.2, 1.2, 11, rot=(.22, .12, 0))), .60, .66), .22), stone, '#84878a'); stone = n.mix(n.math('MULTIPLY', n.ramp(n.noise(55, 1), .58, .80), .16), stone, '#6f6a64')      # beds of the stone, and grain
        m0 = n.math('ADD', attr('moss'), off(n.noise(2.4, 3), 1.0)); moss = n.ramp(m0, .50, .60)
    elif kind == 'moss': paint = n.mix(n.ramp(n.noise(14, 2), .35, .65), n.mix(n.ramp(attr('along'), .25, .8), c[0], c[1]), c[2])      # real cushions: darker at the rim where they meet the stone, lighter on their crowns
    elif kind == 'bark':                                    # plates that run along the branch, from the attribute 'grain' of tree.py
        g = n.add('Attribute', attribute_name='grain').outputs['Vector']; strip = n.noise(1, 2, .5, co=n.scaled(16, 16, .55, co=g))
        strip = n.math('ADD', strip, n.math('MULTIPLY', attr('barked'), n.math('SUBTRACT', n.math('SUBTRACT', .82, n.math('MULTIPLY', attr('furrow'), .6)), strip)))      # where drawn.trunk modelled the bark, the plates and furrows of the mesh are what is painted
        paint = n.mix(n.ramp(strip, .40, .45), c[0], n.mix(n.ramp(strip, .60, .64), c[1], c[2]))
    else:
        dry = 0.0 if unlit else n.ramp(n.add('ObjectInfo').outputs['Random'], .86, .88); paint = n.mix(n.ramp(attr('along'), .05, .85), c[0], n.mix(dry, c[1], c[2]))
    normal = None
    if kind == 'rock' and worn_by['tear']:                  # the patches lean the face toward the sun and away from it, so the edge of the shade follows them
        normal = n.add('VectorMath', {0: n.add('VectorMath', {0: n.add('NewGeometry').outputs['Normal'], 1: n.add('VectorMath', {0: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': torn, 'Scale': 2.4, 'Detail': 2.0}).outputs[1], 1: (.5, .5, .5)}, operation='SUBTRACT').outputs[0], 'Scale': n.math('MULTIPLY', n.math('LESS_THAN', attr('lot'), 1e-6), 2.2 * worn_by['tear'])}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]}, operation='NORMALIZE').outputs['Vector']
    if unlit: light, lit = None, 1.0
    else: seen = n.add('ShaderToRGB', {'Shader': n.add('BsdfDiffuse', {'Color': (1, 1, 1, 1), 'Normal': normal})}); light = n.add('RGBToBW', {'Color': seen.outputs[0]}).outputs[0]; lit = n.ramp(light, 1.6, 2.4)      # a sun of 100 against a sky of 1: only shade falls below
    tint = n.mix(lit, shade, sun)
    if kind == 'rock':
        full = 1.0 if unlit else n.ramp(light, 2.4, 45.0); tint = n.mix(lit, shade, n.mix(full, _hex([.5 * a + .5 * b for a, b in zip(lin(shade), lin(sun))]), sun))      # a third tone on the faces the light only grazes
        # the worn outer edges are pale, where they look up or out: wide here and thin there, rubbed out in places, and faint or gone in shade
        wide = n.math('MULTIPLY', n.ramp(n.noise(4.5, 1, co=n.scaled(rot=(2.0, .5, 1.0), co=far_)), .38, .62), w['line_vary']); half = n.math('SUBTRACT', 1.0, n.math('MULTIPLY', wide, .85))
        line = n.ramp(n.math('SUBTRACT', n.math('ABSOLUTE', attr('across')), half), .12, -.12)
        kept = n.ramp(n.math('ADD', n.noise(2.6, 2, co=n.scaled(rot=(.9, 2.2, .2), co=far_)), off(n.noise(.9, 1, co=n.scaled(rot=(1.7, .3, .8), co=far_)), .35)), .24 + .5 * w['line_break'] - .03, .24 + .5 * w['line_break'] + .03)
        seen_by = n.math('MULTIPLY', lit, n.math('ADD', .5, n.math('MULTIPLY', full, .5))); strength = n.math('ADD', w['line_shade'], n.math('MULTIPLY', seen_by, 1.0 - w['line_shade']))
        line = n.math('MULTIPLY', n.math('MULTIPLY', n.math('MULTIPLY', n.math('MULTIPLY', attr('worn'), n.ramp(up, -.2, .5)), line), kept if w['line_break'] else 1.0), strength)
        stone = n.mix(n.math('MULTIPLY', line, .8), stone, '#f1e9d6')
        paint = n.mix(moss, stone, n.mix(n.ramp(m0, .55, 1.0), c[2], n.mix(brush(3, .4), c[3], '#a6cf58')))      # moss in soft patches, darker at their rim
    out = n.add('Emission', {'Color': n.mix(1.0, paint, tint, 'MULTIPLY')}); n.nt.links.new(out.outputs[0], n.out.inputs['Surface'])
    m.diffuse_color = lin(c[1]); m['plain'] = lin(c[1])[:3]; m['land'] = kind; return m


def ground(size=(30, 30), path=None, width=2.4, relief=.4, seed=1, cell=.2, at=(0, 0, 0), name='ground', material=None):
    """A field with gentle rises and, if asked for, a worn path. size: metres in x and y. path: (x, y) points the path runs through, as
    seen from above, measured from the middle of the field; width: how wide it is trodden, four cells or more. relief: metres, how high the
    rises are made; what a field gets depends on its size, about half of it on 8 m and 1.3 times it on 30 m. cell: the size of one face.
    The path is trodden in: a bed below the turf with a bank, two ruts and lumps. The attribute 'soil' is 1 on the path and 0 in the grass,
    with a torn border, and 'damp' is high where the earth lies low; keep_off(ground) gives the path to flora.cover. -> object"""
    _material(material)
    size = _numbers('size (metres in x and y)', size, 2); cell = _number('cell', cell); width = _number('width', width); relief = _number('relief', relief, 0); seed = _number('seed', seed, whole=True); at = _numbers('at', at, 3)
    if min(size) <= 0 or cell <= 0 or width <= 0: raise ValueError(f'size={tuple(size)}, cell={cell}, width={width}: metres, more than 0')
    nx, ny = max(2, round(size[0] / cell)), max(2, round(size[1] / cell))
    if nx * ny > 1_000_000: raise ValueError(f'{nx * ny:,} faces is more than a ground needs: raise cell= (it is {cell} m)')
    X, Y = np.meshgrid((np.arange(nx + 1) / nx - .5) * size[0], (np.arange(ny + 1) / ny - .5) * size[1]); P = np.stack([X.ravel(), Y.ravel()], 1)
    big = relief * (_noise(P / 11, seed) - .5) * 1.5; small = relief * (_noise(P / 3.7, seed + 1) - .5) * .3; soil = np.zeros(len(P)); bed = np.zeros(len(P)); damp = np.zeros(len(P))
    if path is not None:
        line = np.asarray(path, float)
        if line.ndim != 2 or line.shape[0] < 2 or line.shape[1] != 2 or not np.isfinite(line).all(): raise ValueError('path is two or more (x, y) points')
        if width < 4 * cell: raise ValueError(f'a path {width} m wide on faces of {cell} m breaks into pieces: make it {4 * cell:g} m or wider, or give cell={width / 4:g}')
        d = _to_line(P, _curve(line)) + ((_noise(P / 1.7, seed + 2) - .5) * .6 + (_noise(P / .45, seed + 3) - .5) * .2) * min(width, 3.0)      # torn at two sizes, and never torn through
        t = np.clip((d - (width / 2 - .35)) / .7, 0, 1); soil = 1 - t * t * (3 - 2 * t)
        if soil.max() < .5: raise ValueError(f'the path does not cross the field: its points are measured from the middle of it, and it is {size[0]:g} by {size[1]:g} m')
        mid = _to_line(P, _curve(line)); track = min(.45, width * .2)
        rut = np.exp(-((mid - track) / .17) ** 2) * (.55 + .9 * _noise(P / 2.3, seed + 4)); lump = _noise(P / .7, seed + 5) - .5      # two ruts beside a middle that stands, and lumps
        bed = -.07 * soil - .035 * rut * soil + .03 * lump * soil; damp = np.clip(.25 + .6 * rut - .9 * lump, 0, 1) * soil
    i, j = np.meshgrid(np.arange(nx), np.arange(ny)); a = (j * (nx + 1) + i).ravel(); F = np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1)
    me = bpy.data.meshes.new(name); me.from_pydata(np.column_stack([P, big + small * (1 - soil) + bed]).tolist(), [], F.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); _value(me, 'soil', soil); _value(me, 'damp', damp)
    me.materials.append(material or painted('turf')); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at; o['land'] = 'ground'; o['cell'] = float(max(size[0] / nx, size[1] / ny)); return o


def height(ground, x, y, missing=None):
    """The z of the ground under the world places x, y (numbers, or arrays of one length), as the ground is now: moved, turned, scaled or
    sculpted. Any mesh object will do. -> a number or an array. A place that is not over it is refused, unless missing says what to
    take there (a number, or one for each place)."""
    bpy.context.view_layer.update(); e = ground.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh(); W = ground.matrix_world
    V = [W @ v.co for v in me.vertices]; bvh = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in me.polygons]); e.to_mesh_clear(); top = max(v.z for v in V) + 1.0
    xs, ys = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); out = []
    other = None if missing is None else np.broadcast_to(np.asarray(missing, float), xs.shape).ravel()
    for i, (a, b) in enumerate(zip(xs.ravel(), ys.ravel())):
        hit = bvh.ray_cast(Vector((a, b, top)), Vector((0, 0, -1)))[0]
        if hit is None and other is None: raise ValueError(f'({a:.2f}, {b:.2f}) is not over {ground.name}')
        out.append(other[i] if hit is None else hit.z)
    return out[0] if xs.ndim == 0 else np.array(out).reshape(xs.shape)


def keep_off(ground, more=0.0):
    """Where the path of a ground is, as (x, y, radius) circles for flora.cover(avoid=...), so that no grass stands on the earth.
    more: metres of bare ground beside the path. One circle to a point of the path: flora.cover takes seconds over a field of 100 m."""
    a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    me = ground.data; s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); bpy.context.view_layer.update()
    W = np.array(ground.matrix_world); P = P.reshape(-1, 3)[s > .5] @ W[:3, :3].T + W[:3, 3]
    wide = np.linalg.norm(W[:2, :2], axis=0).max()          # a scaled ground has its points farther apart, so its circles are larger
    r = float(float(ground.get('cell', .25)) * .75 * wide + _number('more', more, 0)); return [(float(x), float(y), r) for x, y, _ in P]


def _weld(bm, short):
    """Draws the two ends of every edge shorter than `short` together, where that leaves one closed skin. Merging points by distance alone
    also welds two sheets that pass close by, or two stones, and then three faces share an edge."""
    import bmesh
    near = lambda v: {e.other_vert(v) for e in v.link_edges}
    for _ in range(12):                                      # one round can make room for the next
        into, taken = {}, set()                              # welds of one round stand clear of each other, so they can be made at once: one at a time each costs the whole mesh
        for e in bm.edges:
            if e.calc_length() >= short or len(e.link_faces) != 2: continue
            a, b = e.verts
            if a in taken or b in taken: continue
            third = {v for f in e.link_faces if len(f.verts) == 3 for v in f.verts} - {a, b}
            if near(a) & near(b) != third or any(b in f.verts for f in a.link_faces if f not in e.link_faces): continue
            into[b] = a; taken |= near(a) | near(b) | {a, b}
        if not into: return
        bmesh.ops.weld_verts(bm, targetmap=into)


def _width(f):
    """How wide a face is across its longest edge."""
    return 2 * f.calc_area() / max(max(e.calc_length() for e in f.edges), 1e-12)


def _clean(bm, tol):
    """Takes out what is narrower than `tol` and leaves the skin closed: a short edge is drawn together, and a face of almost no width is
    given to the neighbour on its longest edge. The shape moves by less than tol."""
    import bmesh
    for _ in range(8):
        _weld(bm, tol); done = 0
        for f in [f for f in bm.faces if _width(f) < tol]:
            if not f.is_valid or _width(f) >= tol: continue
            for e in sorted(f.edges, key=lambda e: -e.calc_length()):
                if len(e.link_faces) != 2: continue
                g = next(x for x in e.link_faces if x != f)
                if len(set(f.edges) & set(g.edges)) != 1 or len(set(f.verts) & set(g.verts)) != 2: continue      # they would close a hole between them
                try: bmesh.utils.face_join((g, f))
                except ValueError: continue
                done += 1; break
        loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context='VERTS')
        middle = [v for v in bm.verts if len(v.link_edges) == 2 and v.calc_edge_angle(0) < .02]      # a point in the middle of a straight edge
        if middle: bmesh.ops.dissolve_verts(bm, verts=middle)
        if not done and not loose and not middle: break
    bm.normal_update()


def flaws(me, small):
    """What is wrong with the skin of a stone, counted by place, so that a seam of doubled points is not a hole: -> {'open': edges that
    do not have two faces, loose ones too; 'parts': connected pieces; 'thin': faces narrower than a 2,000th of `small`; 'back': the share
    of the skin whose triangles face against their own face}. small: the smallest side of the stone, in metres."""
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    at = np.unique(np.round(V / (small * 2e-5)).astype(np.int64), axis=0, return_inverse=True)[1].ravel().tolist()
    uses = {}; head = list(range(len(V)))
    def root(i):
        while head[i] != i: head[i] = head[head[i]]; i = head[i]
        return i
    def pair(a, b): return (a, b) if a < b else (b, a)
    for e in me.edges:
        a, b = at[e.vertices[0]], at[e.vertices[1]]
        if a != b: uses.setdefault(pair(a, b), 0); head[root(a)] = root(b)
    thin = 0
    for f in me.polygons:
        ids = list(f.vertices); w = [at[i] for i in ids]
        for a, b in zip(w, w[1:] + w[:1]):
            if a != b: uses[pair(a, b)] = uses.get(pair(a, b), 0) + 1; head[root(a)] = root(b)
        q = V[ids]; thin += 2 * f.area / max(float(np.linalg.norm(q - np.roll(q, 1, 0), axis=1).max()), 1e-12) < small * 5e-4
    me.calc_loop_triangles(); whole = max(sum(f.area for f in me.polygons), 1e-12)
    back = sum(t.area for t in me.loop_triangles if t.normal.dot(me.polygons[t.polygon_index].normal) < 0) / whole
    return {'open': sum(n != 2 for n in uses.values()), 'parts': len({root(i) for pair_ in uses for i in pair_}), 'thin': int(thin), 'back': float(back)}


def _flawed(bm, small, parts_):
    me = bpy.data.meshes.new('probe'); bm.to_mesh(me); got = flaws(me, small); bpy.data.meshes.remove(me)
    return {k: v for k, v in got.items() if (k == 'parts' and v > parts_) or (k == 'back' and v > .003) or (k in ('open', 'thin') and v)}


def _steep(bm):
    """An edge that turns by more than about 60 degrees is a sharp edge. The stones carry normals of their own, so nothing is lit otherwise."""
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > 1.04: e.smooth = False


def _inset(face, sharp, off):
    """The corners of a convex face, cut back by `off` from each of its sharp edges. Nothing is left of a face narrower than that."""
    poly = [v.co.copy() for v in face.verts]; mid = face.calc_center_median()
    for e in face.edges:
        if e not in sharp: continue
        a, b = (v.co for v in e.verts); inward = face.normal.cross(b - a).normalized()
        if inward.dot(mid - a) < 0: inward.negate()
        far = [(p - a).dot(inward) - off for p in poly]; got = []
        for k, p in enumerate(poly):
            q, x, y = poly[k - 1], far[k - 1], far[k]
            if (x < 0) != (y < 0): got.append(q.lerp(p, x / (x - y)))
            if y >= 0: got.append(p)
        poly = got
        if not poly: break
    return poly


def _worn(bm, layers, off, least, mark=False):
    """The same stones with their edges worn: every face is drawn back from its cut edges, and a skin is stretched over what is left, so
    that each edge becomes a narrow flat face. A stone is convex, so the hull of those points is the stone with its edges taken off; a
    bevel folds back on itself where two cuts all but meet. mark: the faces that the wear made get 2 in a third layer, 'strip'.
    -> a new mesh and its layers 'cut' and 'stone'"""
    import bmesh
    bm.normal_update(); out = bmesh.new(); new = out.faces.layers.int.new('cut'), out.faces.layers.int.new('stone'); strip = out.faces.layers.int.new('strip') if mark else None
    for number in sorted({f[layers[1]] for f in bm.faces}):
        faces = [f for f in bm.faces if f[layers[1]] == number]
        sharp = {e for f in faces for e in f.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .26 and any(g[layers[0]] for g in e.link_faces)}
        points = [p for f in faces for p in _inset(f, sharp, off)]
        hull = bmesh.new()
        for p in points: hull.verts.new(p)
        bmesh.ops.remove_doubles(hull, verts=hull.verts[:], dist=least * 6e-3)      # loose points, so nothing can tear
        got = bmesh.ops.convex_hull(hull, input=hull.verts[:])
        bmesh.ops.delete(hull, geom=[v for v in dict.fromkeys(got['geom_interior']) if isinstance(v, bmesh.types.BMVert) and v.is_valid and not v.link_faces], context='VERTS')
        bmesh.ops.delete(hull, geom=[v for v in hull.verts if not v.link_faces], context='VERTS'); bmesh.ops.recalc_face_normals(hull, faces=hull.faces[:])
        _weld(hull, least * 4e-3); bmesh.ops.dissolve_limit(hull, angle_limit=math.radians(.5), verts=hull.verts[:], edges=hull.edges[:]); hull.normal_update()
        was = np.array([f.normal for f in faces]); mid = np.array([f.calc_center_median() for f in faces]); cut = [f[layers[0]] for f in faces]; made = {}
        for f in hull.faces:
            n, c = np.array(f.normal), np.array(f.calc_center_median()); k = int(np.argmax(was @ n - np.abs(((c - mid) * was).sum(1)) / least))      # the face it was part of
            for v in f.verts:
                if v not in made: made[v] = out.verts.new(v.co)
            g = out.faces.new([made[v] for v in f.verts]); g[new[0]], g[new[1]] = cut[k], number; g.smooth = True
            if mark and float(was[k] @ n) < .999: g[out.faces.layers.int['strip']] = 2
        hull.free()
    bm.free(); out.normal_update(); return out, new


def _stone(bm, layers, rng, half, cuts, chips, detail, at=(0, 0), full=None, number=0, square=3.4, flakes=0.0, second=None):
    """Adds one block with rounded edges to a bmesh and cuts it with planes, as a mason would: every cut leaves one flat face with crisp edges."""
    import bmesh
    one = bmesh.new(); own = one.faces.layers.int.new('cut'), one.faces.layers.int.new('stone'); _cut_stone(one, own, rng, half, cuts, chips, detail, at, full, number, square, flakes, second)
    me = bpy.data.meshes.new('stone'); one.to_mesh(me); one.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    return bm.faces.layers.int['cut'], bm.faces.layers.int['stone']      # the handles from before are no longer good


def _cut_stone(bm, layers, rng, half, cuts, chips, detail, at, full, number, square, flakes, second):
    import bmesh
    cut, stone = layers; D, F = parts.ball(detail); D = unit(D); a = np.asarray(half, float); reach = lambda d: (np.abs(d / a) ** square).sum(-1) ** (-1 / square); low = .55 * a[2]; c = np.array([at[0], at[1], low])      # square: 2 is an egg, 3.4 a block with round edges
    skin = D * reach(D)[:, None]; far = lambda d: (skin @ d).max()      # how far the block goes in a direction: on a long block far more than the skin is away that way
    vs = [bm.verts.new(p) for p in skin + c]
    for f in F: bm.faces.new([vs[i] for i in f])[stone] = number
    planes = [((0, 0, -1.0), low), (unit((rng.normal(0, .3), rng.normal(0, .3), 1)), a[2] * rng.uniform(.8, .96))]      # flat where it stands, a top that leans
    for _ in range(cuts):
        n = unit(rng.normal(size=3) * (1, 1, .55)); n[2] = abs(n[2]) if n[2] < -.3 else n[2]; planes.append((n, far(n) * rng.uniform(.62, .9)))
    if full is not None and cuts:                            # a boulder has shoulders: without them a wide flat top makes a box of it
        first = rng.uniform(0, 2 * math.pi)
        for k in range(4):
            q = first + k * math.pi / 2 + rng.uniform(-.4, .4); n = unit((math.cos(q), math.sin(q), rng.uniform(.6, 1.3))); planes.append((n, far(n) * rng.uniform(.72, .9)))
    for _ in range(round(chips * 16)):                       # flakes broken off: shallow cuts that only take a corner or an edge
        n = unit(rng.normal(size=3)); n[2] = abs(n[2]); planes.append((n, far(n) * rng.uniform(.88, .97)))
    flat = planes[2:]
    def cut_by(k, n, h):
        mine = [f for f in bm.faces if f[stone] == number]; geom = list(dict.fromkeys(v for f in mine for v in f.verts)) + list(dict.fromkeys(e for f in mine for e in f.edges)) + mine      # in the order of the mesh: a set would give another rock each time
        got = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=tuple(c + np.asarray(n) * h), plane_no=tuple(n), clear_outer=True); rim = [e for e in got['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        for f in bmesh.ops.edgeloop_fill(bm, edges=rim)['faces'] if len(rim) > 2 else (): f[cut] = k + 1; f[stone] = number
    for k, (n, h) in enumerate(planes): cut_by(k, n, h)
    for k in range(round(flakes * 8) if flat else 0):        # flakes: second cuts, shallow ones, each tilted a little off a first cut, at two depths
        n = unit(flat[second.integers(len(flat))][0] + second.normal(0, .45, 3)); n[2] = abs(n[2])
        reach_ = max((np.array(v.co) - c) @ n for f in bm.faces if f[stone] == number for v in f.verts)
        cut_by(len(planes) + k, n, reach_ - FLAKES[k % 2] * 2 * float(a.min()) * second.uniform(.8, 1.2))


def _across(me, small, kind, cut, fn, V, lv, start, tot):
    """Where every corner of a worn strip lies across it: the strip runs between two facets, and a point of it is on the one (+) or on
    the other (-), as far from the middle as half the gap between them there, in half widths of a boulder's worn strip. Taken from the
    facets and not from each face of the strip, so that the triangles of one strip agree. Where three strips meet there is no line (99)."""
    m = len(me.polygons); corners = [lv[start[i]:start[i] + tot[i]].tolist() for i in range(m)]
    head = list(range(m))                                    # which facet a face belongs to: the joining can leave one flat face in pieces, and what no plane cut is round and in many
    def root(i):
        while head[i] != i: head[i] = head[head[i]]; i = head[i]
        return i
    sides = {}
    for i in np.flatnonzero(kind != 2):
        for a, b in zip(corners[i], corners[i][1:] + corners[i][:1]): sides.setdefault((min(a, b), max(a, b)), []).append(i)
    for f in sides.values():
        if len(f) == 2 and kind[f[0]] == kind[f[1]] and cut[f[0]] == cut[f[1]] and (cut[f[0]] == 0 or fn[f[0]] @ fn[f[1]] > .999): head[root(f[0])] = root(f[1])
    at, rim = {}, {}                                         # the facets that a point lies on, and the outline of each
    for i in np.flatnonzero(kind != 2):
        for v in corners[i]: at.setdefault(v, set()).add(root(i))
    for (a, b), f in sides.items():
        for g in {root(i) for i in f}:
            if sum(root(i) == g for i in f) == 1: rim.setdefault(g, []).append((a, b))
    rim = {g: (V[[a for a, _ in e]], V[[b for _, b in e]] - V[[a for a, _ in e]]) for g, e in rim.items()}
    across = np.zeros(len(lv)); ends = {}
    for i in np.flatnonzero(kind == 2):                      # how far each strip runs: the points of it that lie between the same two facets
        two = set().union(*(at.get(v, set()) for v in corners[i]))
        if len(two) == 2: ends.setdefault(frozenset(two), set()).update(corners[i])
    short = {k for k, v in ends.items() if np.linalg.norm(np.ptp(V[list(v)], axis=0)) < small * SHORT}
    for i in np.flatnonzero(kind == 2):
        two = set().union(*(at.get(v, set()) for v in corners[i]))
        if len(two) != 2 or frozenset(two) in short: across[start[i]:start[i] + tot[i]] = 99; continue
        low = min(two)
        for k, v in enumerate(corners[i]):
            if len(at.get(v, ())) != 1: continue                 # on both, where the strip closes, or on neither: the middle
            g = next(iter(at[v])); other = max(two) if g == low else low; p, along = rim[other]
            gap = np.linalg.norm(V[v] - p - along * np.clip(((V[v] - p) * along).sum(1) / np.maximum((along * along).sum(1), 1e-18), 0, 1)[:, None], axis=1).min()
            across[start[i] + k] = (1 if g == low else -1) * gap / 2 / (small * .022)
    return across


def _skin(me, small, kind, cut):
    """What the paint and the light read on the finished skin of a stone, alike for land.rock and land.boulder. kind: 1 a strip in a
    crevice, 2 a strip on a worn edge, 0 neither; cut: above 0 on a face that a plane cut. -> (facet faces, vertex normals that leave them
    flat). The attribute 'across' says how far a point of a strip is from its middle, in half widths of a boulder's worn strip."""
    m, n = len(me.polygons), len(me.vertices); area = np.empty(m, np.float32); me.polygons.foreach_get('area', area); fn = np.empty(m * 3, np.float32); me.polygons.foreach_get('normal', fn); fn = fn.reshape(-1, 3)
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); tot = np.empty(m, np.int32); me.polygons.foreach_get('loop_total', tot); start = np.empty(m, np.int32); me.polygons.foreach_get('loop_start', start)
    V = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float); across = _across(me, small, kind, cut, fn, V, lv, start, tot)
    me.attributes.new('across', 'FLOAT', 'CORNER').data.foreach_set('value', across.astype(np.float32))
    fc = np.empty(m * 3, np.float32); me.polygons.foreach_get('center', fc); fc = fc.reshape(-1, 3); mid = np.zeros((m, 3)); hub = np.zeros(m)
    flat = np.flatnonzero((kind == 0) & (cut > 0) & (fn[:, 2] > -.99))
    if len(flat):                                            # the broadest planes of the stone, whose middles the paint leaves bare of lichen
        group = np.unique(np.column_stack([np.round(fn[flat] * 20), np.round((fn[flat] * fc[flat]).sum(1) * 20 / small)]), axis=0, return_inverse=True)[1].ravel(); size_ = np.bincount(group, area[flat])
        for g in np.flatnonzero(size_ >= .6 * size_.max()):
            of = flat[group == g]; mid[of] = (fc[of] * area[of, None]).sum(0) / size_[g]; hub[of] = math.sqrt(size_[g] / math.pi)
    me.attributes.new('mid', 'FLOAT_VECTOR', 'FACE').data.foreach_set('vector', mid.astype(np.float32).ravel()); me.attributes.new('hub', 'FLOAT', 'FACE').data.foreach_set('value', hub.astype(np.float32))
    # no facet is the base, on whose many corners 5.0 cannot hold a normal, nor a face of no area
    facet = (kind == 0) & (cut > 0) & (area > 1e-6 * small * small) & (fn[:, 2] > -.99); acc = np.zeros((n, 3)); np.add.at(acc, lv, np.repeat(fn * (area * facet)[:, None] + fn * (area * 1e-6 + 1e-12)[:, None], tot, 0))
    return facet, unit(acc)


def _marks(me, size, seed):
    """What the paint reads of the whole stone: 'grain_k', how much finer than on a rock of 2.6 m its marks are drawn, and 'wash', where
    its blots are, from the seed and not from its name."""
    m = len(me.polygons); _value(me, 'grain_k', np.full(m, np.clip(math.sqrt(2.6 / float(max(size))), .35, 3.0)), 'FACE'); _value(me, 'wash', np.full(m, np.random.default_rng((seed * 859 + 41) % 2**63).random()), 'FACE')


def _stand(o, on, me, V, height_, main=None):
    """Stands a stone on a ground: it leans with the slope under it, and is sunk until no point of its base is in the air. V: its points as
    built, level, on z = 0; height_: how high it is."""
    base = V[V[:, 2] < height_[0] * 1e-3]; base = np.concatenate([base, (base + np.roll(base, 1, 0)) / 2]); turn = Quaternion((0, 0, 1), o.rotation_euler.z); at = np.array(o.location)
    R = np.array(turn.to_matrix()); P = base @ R.T; h = height(on, at[0] + P[:, 0], at[1] + P[:, 1]); a = np.linalg.lstsq(np.column_stack([P[:, :2], np.ones(len(P))]), h, rcond=None)[0][:2]      # the slope: a plane through the ground under its base
    slope = math.atan(float(np.hypot(*a))); lean = min(slope, math.radians(45)) * height_[1]
    if slope > math.radians(45): print(f'note: {o.name}: the ground here falls {math.degrees(slope):.0f} degrees; a stone leans 45 at most, so it is sunk deeper there')
    if slope > 1e-4:                                          # no further than its own weight allows: the middle of it stays over its base
        me.calc_loop_triangles(); T = np.array([t.vertices[:] for t in me.loop_triangles]); main = np.ones(len(V), bool) if main is None else main; tri = V[T[main[T].all(1)]]; vol = np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])); mid = (tri.sum(1) * vol[:, None]).sum(0) / (4 * vol.sum())
        down = -(R[:2, :2].T @ a) / math.hypot(*a); foot = V[main & (V[:, 2] < height_[0] * 1e-3)]; reach = float(((foot[:, :2] - mid[:2]) @ down).max()); most = math.atan(.8 * max(reach, 0) / max(float(mid[2]), 1e-9))
        if most < lean - 1e-3: print(f'note: {o.name}: so tall a stone would tip over; it leans {math.degrees(most):.0f} degrees and not {math.degrees(lean):.0f}')
        lean = min(lean, most)
    if lean > 1e-4: turn = Quaternion(Vector((a[1], -a[0], 0)), lean) @ turn
    o.rotation_euler = turn.to_euler(); P = base @ np.array(turn.to_matrix()).T
    o.location.z = float(np.min(height(on, at[0] + P[:, 0], at[1] + P[:, 1]) - P[:, 2])) - .02 * height_[0]; o['on'] = on.name


def _beds(me, moss, seed, rng, Z, count):
    """Places for moss on the tops of a rock, chosen by area, so that the middle of a wide face gets its share: -> up to `count` of
    (point, normal of the face, way to the nearest edge of the face, smallest side of the stone it is on)."""
    me.calc_loop_triangles(); V = np.array([v.co[:] for v in me.vertices]); T = np.array([t.vertices[:] for t in me.loop_triangles]); a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a); area = np.linalg.norm(n, axis=1); n = unit(n); top = np.flatnonzero((n @ Z > .9) & (area > 1e-9))
    if not len(top): return []
    head = np.arange(len(V))                                 # which stone a point belongs to
    def root(i):
        while head[i] != i: head[i] = head[head[i]]; i = head[i]
        return i
    for e in me.edges: head[root(e.vertices[0])] = root(e.vertices[1])
    stone = np.array([root(i) for i in range(len(V))]); across = {s: float(np.ptp(V[stone == s], axis=0).min()) for s in set(stone.tolist())}
    sides = {}
    for p in me.polygons:
        for key in p.edge_keys: sides.setdefault(key, []).append(np.array(p.normal[:]))
    rim = np.array([key for key, f in sides.items() if len(f) != 2 or float(f[0] @ f[1]) < .985]); from_, along = V[rim[:, 0]], V[rim[:, 1]] - V[rim[:, 0]]; long_ = np.maximum((along * along).sum(1), 1e-12)
    i = rng.choice(top, count * 30, p=area[top] / area[top].sum()); s, t = np.sqrt(rng.random(len(i))), rng.random(len(i)); P = a[i] * (1 - s)[:, None] + b[i] * (s * (1 - t))[:, None] + c[i] * (s * t)[:, None]
    up = n[i] @ Z + (_noise(P[:, :2] * 3.0, seed) - .5) * .35; patch = np.clip(.5 + (_noise(P[:, :2] * 2.6, seed + 3) - .5) * 2.6, 0, 1); grows = np.clip((up - .5) / .3, 0, 1) * np.minimum((.45 + .55 * moss) * (.5 + .9 * patch), 1) > .5      # where the paint is moss too
    out = []
    for point, face in zip(P[grows], i[grows]):
        room = float(np.linalg.norm(point - from_ - along * np.clip(((point - from_) * along).sum(1) / long_, 0, 1)[:, None], axis=1).min()); size = across[stone[T[face, 0]]]
        if room < .02 * size: continue                       # on the very rim there is no room for a cushion
        out.append((point, n[face], room, size))
        if len(out) == count: break
    return out


def rock(size=(1.5, 1.2, .9), cuts=10, chips=.5, feet=2, moss=.4, seed=1, at=(0, 0, 0), turn=0.0, name='rock', material=None, detail=4, on=None, soft=1.0, tufts=True, tilt=1.0):
    """A boulder as a painter blocks it in: a rounded block cut by planes into a few flat faces, some flakes broken off, smaller stones at
    its foot. size: width, depth and height of the boulder in metres (the stones at its foot stand out beyond it). cuts: how many planes; chips: 0 none, 1 many flakes. moss: 0 none, 1 thick, on
    what looks up, with small blades of grass in it (tufts=False leaves them out). soft: how worn the edges are, 0 crisp. turn: degrees about the upright. It stands on z = 0 of `at` with a flat base; on: a ground to stand on instead, then
    only x and y of `at` count, it leans with the slope (tilt: a share, 1 all the way, 0 upright; at most 45 degrees, and a tall stone less,
    so that it does not tip over) and is sunk until no edge of its base is in the air. The paint, its attributes and the worn edges are those of land.boulder. -> object"""
    import bmesh
    _material(material)
    if on is not None and getattr(on, 'type', None) != 'MESH': raise ValueError(f'on={on!r} is no mesh object to stand on')
    size = _numbers('size (width, depth, height)', size, 3); at = _numbers('at', at, 3); turn = _number('turn', turn)
    if min(size) <= 0: raise ValueError(f'size={tuple(size)}: metres above 0')
    soft = _number('soft', soft, 0, 5); tilt = _number('tilt', tilt, 0, 1); cuts = _number('cuts', cuts, 0, whole=True); feet = _number('feet', feet, 0, whole=True); detail = _number('detail', detail, 1, 6, whole=True); seed = _number('seed', seed, whole=True); chips = _number('chips', chips, 0, 1); moss = _number('moss', moss, 0, 1)
    rng = np.random.default_rng((seed * 811 + 3) % 2**63); a = np.array([size[0] / 2, size[1] / 2, size[2] / 1.36]); bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone')
    layers = _stone(bm, layers, rng, a, cuts, chips, detail, full=size)
    for i in range(feet):
        f = rng.uniform(.28, .45); q = rng.uniform(0, 2 * math.pi); layers = _stone(bm, layers, rng, a * f * rng.uniform(.85, 1.25, 3) * (1, 1, .8), max(3, cuts // 2), chips, max(1, detail - 1), (math.cos(q) * a[0] * .88, math.sin(q) * a[1] * .88), number=i + 1)
    _weld(bm, float(min(size)) * 2e-2)      # where two cuts all but meet
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); hard = list(dict.fromkeys(e for f in bm.faces if f[layers[0]] for e in f.edges))
    for f in bm.faces: f.smooth = True
    if soft > 0:                                            # worn edges: a stone that has lain there for an age
        bm, layers = _worn(bm, layers, soft * min(size) * .06, float(min(size)), mark=True)
    else:
        bm.faces.layers.int.new('strip'); layers = bm.faces.layers.int['cut'], bm.faces.layers.int['stone']
        for e in hard: e.smooth = False                     # a cut face is flat, and its edge is an edge
    main = list(dict.fromkeys(v for f in bm.faces if f[layers[1]] == 0 for v in f.verts)); lo = np.min([v.co[:] for v in main], 0); hi = np.max([v.co[:] for v in main], 0); k = np.asarray(size) / np.maximum(hi - lo, 1e-9); mid = (lo + hi) / 2
    for v in bm.verts: v.co = ((v.co.x - mid[0]) * k[0], (v.co.y - mid[1]) * k[1], max(v.co.z - lo[2], 0.0) * k[2])      # merging and wearing take a little off: the boulder is brought back to exactly its size, in the middle of its place
    _clean(bm, float(min(size)) * 1.5e-3); bad = _flawed(bm, float(min(size)), feet + 1)
    if bad: bm.free(); raise ValueError(f'rock(size={tuple(float(x) for x in size)}, seed={seed}, soft={soft}) did not close ({bad}): take another seed')
    _steep(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); m = len(me.polygons); me.update()
    own, which, kind = (np.empty(m, np.int32) for _ in range(3)); me.attributes['cut'].data.foreach_get('value', own); me.attributes['stone'].data.foreach_get('value', which); me.attributes['strip'].data.foreach_get('value', kind)
    facet, level = _skin(me, float(min(size)), kind, own)
    if soft > 0: me.normals_split_custom_set_from_vertices(level.tolist())      # the large faces are lit flat, and only the strips turn from one to the next
    N = np.empty(m * 3, np.float32); me.polygons.foreach_get('normal', N); key = own + 1000 * which; light = _hash(key.astype(np.int64), key.astype(np.int64) * 7 + 1, seed)
    _value(me, 'tone', np.where(own > 0, np.clip(.5 + (light - .5) + .25 * N.reshape(-1, 3)[:, 2], 0, 1), .6), 'FACE')      # one tone to a cut face, as if each had been painted in one stroke
    _value(me, 'worn', kind == 2, 'FACE'); _value(me, 'seam', kind == 1, 'FACE'); _marks(me, size, seed)
    _value(me, 'lot', np.where(facet, .01 + .99 * _hash(key.astype(np.int64), key.astype(np.int64) * 3 + 2, seed + 7), 0), 'FACE')
    main = np.zeros(len(me.vertices), bool)
    for p in me.polygons:
        if which[p.index] == 0: main[list(p.vertices)] = True      # the boulder itself, not the stones at its foot: they hold none of its weight
    for k in ('cut', 'stone', 'strip'): me.attributes.remove(me.attributes[k])
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3); vn = np.empty(len(V) * 3, np.float32); me.vertices.foreach_get('normal', vn)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler[2] = math.radians(turn); o['land'] = 'rock'; o['stones'] = feet + 1
    if on is not None:                                      # first it stands and leans, then it is said what looks up
        try: _stand(o, on, me, V, (size[2], tilt), main)
        except ValueError: bpy.data.objects.remove(o); bpy.data.meshes.remove(me); raise
    Z = np.array(o.rotation_euler.to_matrix())[2]; up = vn.reshape(-1, 3) @ Z + (_noise(V[:, :2] * 3.0, seed) - .5) * .35; patch = np.clip(.5 + (_noise(V[:, :2] * 2.6, seed + 3) - .5) * 2.6, 0, 1)
    _value(me, 'moss', np.clip((up - .5) / .3, 0, 1) * np.minimum((.45 + .55 * moss) * (.5 + .9 * patch), 1) if moss else np.zeros(len(V)))      # in patches, on whatever leans less than about 50 degrees: about half of that at moss=1, a third at .4
    me.materials.append(material or painted('rock'))
    if tufts and moss:
        k = parts.Kit(); up = []
        for point, lift, room, across in _beds(me, moss, seed, rng, Z, max(4, round(size[0] * size[1] * 14))): _blades(k, up, rng, point - (0, 0, .01), rng.uniform(.05, .11), 5, .035, .012)
        for point, lift, room, across in _beds(me, moss, seed, rng, Z, max(5, round(size[0] * size[1] * 34 * moss))):      # and cushions of real shape on the painted moss, so that a stone is not mossy by colour alone
            r = min(across * rng.uniform(.07, .13), room / 1.2); _cushion(k, up, rng, point, lift, r, r * rng.uniform(.35, .6), 1)      # as large as its stone, and no wider than its face
        if up:
            g = k.object(f'{name} moss', [painted('grass', colors=(PAINT['rock'][2], PAINT['rock'][3], '#c9dc6a')), painted('moss')]); g.data.normals_split_custom_set_from_vertices(np.concatenate(up).tolist()); g.parent = o; g['land'] = 'moss'
    return o


def _blocks(size, blocks, cuts, chisel, detail, soft, seed, pull, attempt, crevices, flakes=0.0, lean=0.0, way=0.0):
    """The skin of a boulder, worn, joined, repaired and scaled to its size. -> (a BMesh with 'cut', 'stone' and 'strip', the random
    numbers as they stand after it)"""
    import bmesh
    small = float(min(size))
    rng = np.random.default_rng((seed * 613 + 11) % 2**63); shake = np.random.default_rng((seed * 131 + attempt) % 2**63); a = np.array([size[0] * .36, size[1] * .40, size[2] / 1.36]); small = float(min(size)); level = 3 if detail < .75 else 4 if detail < 1.5 else 5; turn0 = rng.uniform(0, 6.28); made = []
    for i in range(blocks):                                 # a main block, and lower and smaller ones round it, each turned its own way: steps, ledges and a broken outline
        bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone'); q = turn0 + 2 * math.pi * (i + rng.uniform(-.3, .3)) / max(1, blocks - 1); f = rng.uniform(.45, .8)
        spot = (rng.uniform(-.1, .1) * size[0], rng.uniform(-.08, .08) * size[1]) if i == 0 else (math.cos(q) * a[0] * rng.uniform(.55, .9), math.sin(q) * a[1] * rng.uniform(.55, .9))
        if i: spot = (spot[0] * pull + shake.uniform(-1, 1) * small * .004 * attempt, spot[1] * pull + shake.uniform(-1, 1) * small * .004 * attempt)      # a loose block is drawn in; a second try shakes the side blocks a little
        layers = _stone(bm, layers, rng, a if i == 0 else a * (f * rng.uniform(.8, 1.25), f * rng.uniform(.8, 1.25), rng.uniform(.35, .85)), cuts if i == 0 else max(3, cuts - 3), chisel, level if i == 0 else max(2, level - 1), at=spot, square=2.8, number=i, flakes=flakes if attempt < 6 else 0, second=np.random.default_rng((seed * 389 + 101 * i + 7 + 7919 * attempt) % 2**63))      # rounder than a stone of land.rock, so the cuts decide its shape and not the sides of a box
        if i: bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(spot[0], spot[1], 0), matrix=Matrix.Rotation(rng.uniform(0, 3.14), 3, 'Z'))
        _weld(bm, small * 4e-3); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if soft > 0: bm, layers = _worn(bm, layers, soft * small * .022, small, mark=True)      # a block is convex, so its edges are worn off it before the joining: a bevel of the joined rock folds
        else: bm.faces.layers.int.new('strip')
        bmesh.ops.translate(bm, vec=(0, 0, -small * .004), verts=bm.verts[:])      # a little into the ground: the bases are cut off after the joining, which tears where they lie in one plane
        tmp = bpy.data.meshes.new('boulder block'); bm.to_mesh(tmp); bm.free(); part = bpy.data.objects.new(tmp.name, tmp); bpy.context.scene.collection.objects.link(part); made.append(part)
    if lean:                                                # the whole stack has settled to one side, so that no bed of it lies level
        R = Matrix.Rotation(math.radians(lean), 4, (-math.sin(way), math.cos(way), 0))      # toward `way`: that side overhangs
        foot = [[v.index for v in part.data.vertices if v.co.z < small * .002] for part in made]
        for part in made: part.data.transform(R)
        drop = max(part.data.vertices[i].co.z for part, low in zip(made, foot) for i in low) + small * .004
        for part in made: part.data.transform(Matrix.Translation((0, 0, -drop)))      # down until the side that rose is in the ground again: the base is cut flat after the joining
    for part in made[1:]: m = made[0].modifiers.new('one', 'BOOLEAN'); m.operation, m.object, m.solver = 'UNION', part, 'MANIFOLD' if bpy.app.version >= (4, 5) else 'EXACT'      # one closed solid: where two blocks meet there is a real edge (the exact solver left holes and folds)
    bpy.context.view_layer.update(); whole = bpy.data.meshes.new_from_object(made[0].evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for part in made: d = part.data; bpy.data.objects.remove(part); bpy.data.meshes.remove(d)
    bm = bmesh.new(); bm.from_mesh(whole); bpy.data.meshes.remove(whole); cutl = bm.faces.layers.int.get('cut')
    if cutl is None: bm.free(); raise RuntimeError('this Blender lost the marks of the cut faces when it joined the blocks: land.boulder cannot tell its facets')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(.3), verts=bm.verts[:], edges=bm.edges[:], delimit={'NORMAL'})      # the pieces of one cut that the joining left are one facet again
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=small * 1e-4, plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)      # cut off flat where it stands
    base = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)['faces']
    for f in base: f[bm.faces.layers.int['cut']] = 1; f[bm.faces.layers.int['strip']] = 0      # a cut face like any other, not the strip it was filled from
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); _clean(bm, small * 1.5e-3); cutl = bm.faces.layers.int['cut']; strip = bm.faces.layers.int['strip']
    for outward, mark, wide, steps, bend in ((False, 1, .03, 1, 32),):      # the crevices become narrow strips of their own, which is what the paint draws the dark line on; their width is a share of the faces beside them, so none overshoots
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(bend) and e.is_convex == outward and not any(f[strip] for f in e.link_faces) and any(f[cutl] > 0 for f in e.link_faces) and max(v.co.z for v in e.verts) > small * .01 and e.calc_length() > 3 * soft * small * wide]      # not the rim it stands on, and no edge too short to carry a strip
        if edges and soft > 0 and crevices:
            for f in bmesh.ops.bevel(bm, geom=edges, offset=min(6 * soft, 30), offset_type='PERCENT', segments=steps, profile=.5, affect='EDGES')['faces']: f[strip] = mark
    P = np.array([v.co[:] for v in bm.verts]); lo, hi = P.min(0), P.max(0); k = size / np.maximum(hi - (lo[0], lo[1], 0), 1e-9)
    for v in bm.verts: v.co = ((v.co.x - (lo[0] + hi[0]) / 2) * k[0], (v.co.y - (lo[1] + hi[1]) / 2) * k[1], max(v.co.z, 0.0) * k[2])      # flat where it stands, and exactly as large as asked
    _clean(bm, small * 1.5e-3); _steep(bm)
    return bm, rng


def boulder(size=(2.6, 1.9, 1.2), blocks=3, cuts=11, chisel=.6, moss=.4, seed=1, at=(0, 0, 0), turn=0.0, name='boulder', material=None, detail=1.0, on=None, tufts=True, soft=1.0, flakes=.5, lean=2.0, tilt=1.0, lean_to=None):
    """A large rock: a few cut blocks of different heights joined into one solid, as the film builds its rocks. Every facet is one
    flat face of the mesh and every edge a real edge, so light, shadow and paint all fall where the shape is: a facet has one tone and
    one shading, the crevice where two blocks meet is a dark line, and the worn outer edges are pale. Use it for what stands over knee
    height; land.rock is for stones. size: width, depth and height in metres. blocks: how many are joined. cuts: planes through each.
    chisel: 0 none, 1 many corners and edges broken off. tufts: the moss is real cushions with grass in them; False paints it on. soft: how worn the edges are, 0 leaves them sharp and unmarked. detail: how
    round the uncut parts are (.5, 1 or 2). moss: 0 none, 1 thick. flakes: 0 none, 1 many: shallow second cuts at two depths. lean:
    degrees (0 to 20) the whole stack has settled, so that nothing in it is level. lean_to: the way it settles, as a direction in the
    scene, such as the sun's (the foot then stays in shade); None: a way from the seed, turned with the boulder. on, tilt: a ground to stand on, as for rock.
    Attributes for the paint: 'tone' (one to a facet), 'seam' (1 on a crevice), 'worn' (1 on a worn edge), 'across', 'moss'. A few hundred faces. The skin is one closed
    solid without slivers: a build that is not (a loose block, a tear) is built again with the blocks drawn closer, and one that never
    closes raises by its seed. Slabs thinner than about a sixth of their length are not promised: a few raise, and a few come out with
    open edges, which nature_check.meadow reports. One seed gives one shape, but Blender 5.0 and 5.3 can cut its flat faces into different points.
    -> object"""
    import bmesh
    _material(material)
    if on is not None and getattr(on, 'type', None) != 'MESH': raise ValueError(f'on={on!r} is no mesh object to stand on')
    size = _numbers('size (width, depth, height)', size, 3); at = _numbers('at', at, 3); turn = _number('turn', turn)
    if min(size) <= 0: raise ValueError(f'size={tuple(size)}: metres above 0')
    blocks = _number('blocks', blocks, 1, 12, whole=True); cuts = _number('cuts', cuts, 0, whole=True); seed = _number('seed', seed, whole=True); chisel = _number('chisel', chisel, 0, 1); moss = _number('moss', moss, 0, 1); detail = _number('detail', detail, .2, 3); soft = _number('soft', soft, 0, 5); flakes = _number('flakes', flakes, 0, 1); lean = _number('lean', lean, 0, 20); tilt = _number('tilt', tilt, 0, 1)
    small = float(min(size)); pull = 1.0; crevices = True
    if lean_to is None: way = np.random.default_rng((seed * 977 + 5) % 2**63).uniform(0, 2 * math.pi)      # from the seed, in the boulder's own frame: neither the light nor turn= changes the stone
    else:
        to = _numbers('lean_to (a direction in the scene)', tuple(lean_to)[:2], 2)
        if math.hypot(*to) < 1e-6: raise ValueError(f'lean_to={lean_to!r}: a direction with an x or a y')
        way = math.atan2(to[1], to[0]) - math.radians(turn)
    for attempt in range(16):                                # almost every seed is sound at once; the rest are built again, never handed out torn
        bm, rng = _blocks(size, blocks, cuts, chisel, detail, soft * (1 - .04 * max(attempt - 3, 0)), seed, pull, attempt, crevices, flakes, lean, way); bad = _flawed(bm, small, 1)
        if not bad: break
        bm.free()
        if 'parts' in bad: pull *= .85
        crevices = attempt < 6                               # at last without the strips in the crevices, whose bevel is what tears
    else: raise ValueError(f'boulder(size={tuple(float(x) for x in size)}, seed={seed}, soft={soft}) did not close ({bad}): take another seed')
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update(); m = len(me.polygons); n = len(me.vertices); kind = np.empty(m, np.int32); me.attributes['strip'].data.foreach_get('value', kind); was = np.empty(m, np.int32); me.attributes['cut'].data.foreach_get('value', was)
    which = np.empty(m, np.int32); me.attributes['stone'].data.foreach_get('value', which)
    for key in ('strip', 'cut', 'stone'): me.attributes.remove(me.attributes[key])
    area = np.empty(m, np.float32); me.polygons.foreach_get('area', area); fn = np.empty(m * 3, np.float32); me.polygons.foreach_get('normal', fn); fn = fn.reshape(-1, 3); fc = np.empty(m * 3, np.float32); me.polygons.foreach_get('center', fc); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); tot = np.empty(m, np.int32); me.polygons.foreach_get('loop_total', tot)
    facet, vn = _skin(me, small, kind, was); own = np.repeat(np.arange(m), tot)
    rnd = np.zeros((n, 3)); np.add.at(rnd, lv, np.repeat(fn * area[:, None], tot, 0)); rnd = unit(rnd)      # what no cut touched stays round, and is lit as round
    rim = {k for i in np.flatnonzero(facet) for k in me.polygons[int(i)].edge_keys}; had = [e.use_edge_sharp for e in me.edges]; (me.attributes.get('sharp_edge') or me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')).data.foreach_set('value', [h or e.key in rim for h, e in zip(had, me.edges)])      # a facet's corners are its own, or a sliver of one cannot hold its normal
    me.normals_split_custom_set(np.where(facet[own][:, None], fn[own], np.where((kind[own] == 0)[:, None], rnd[lv], vn[lv])).tolist())      # a facet is lit as exactly the flat face it is; only the narrow strips turn from one facet to the next
    number, block = was.astype(np.int64), which.astype(np.int64); light = _hash(number, block, seed)      # by the number of the cut, never by where the lean has turned it
    level = fn @ np.array(Matrix.Rotation(math.radians(lean), 3, (-math.sin(way), math.cos(way), 0)))      # as it faced before the stack leaned
    _marks(me, size, seed); _value(me, 'lot', np.where(facet, .01 + .99 * _hash(number, block, seed + 7), 0), 'FACE')
    _value(me, 'tone', np.where(facet, np.clip(.5 + (light - .5) + .38 * level[:, 2], 0, 1), .6), 'FACE'); _value(me, 'seam', kind == 1, 'FACE'); _value(me, 'worn', kind == 2, 'FACE')      # one tone to a facet; slivers share one
    V = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = Vector(at); o.rotation_euler.z = math.radians(turn); o['land'] = 'boulder'
    if on is not None:                                      # first it stands and leans, then it is said what looks up
        try: _stand(o, on, me, V, (size[2], tilt))
        except ValueError: bpy.data.objects.remove(o); bpy.data.meshes.remove(me); raise
    Z = np.array(o.rotation_euler.to_matrix())[2]; up = vn @ Z + (_noise(V[:, :2] * 3.0, seed) - .5) * .35
    _value(me, 'moss', np.clip((up - .72) * 4, 0, 1) * (.32 + .5 * moss) * (V[:, 2] > .05 * size[2]) if moss and not tufts else np.zeros(n))      # painted on only where it is not modelled
    me.materials.append(material or painted('rock'))
    tops = [p for p in me.polygons if facet[p.index] and np.array(p.normal) @ Z > .72 and p.center.z > .25 * size[2] and p.area > .007 * size[0] * size[1]]
    if len(tops) and tufts and moss:                        # moss as it grows: cushions of real shape in a patch or two on each face that looks up, grass standing in them
        k = parts.Kit(); top = []; thick = .035 + .03 * small
        from mathutils.bvhtree import BVHTree
        skin = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(p.vertices) for p in me.polygons])
        for p in tops:
            ring = np.array([V[i] for i in p.vertices]); mid = ring.mean(0); fn_ = unit(np.array(p.normal[:])); u = unit(np.cross(fn_, (1.0, .3, .2))); w = np.cross(fn_, u); reach = np.linalg.norm(ring - mid, axis=1).mean()
            for _ in range(1 + (p.area * moss > .35)):
                heart = mid + (ring[rng.integers(len(ring))] - mid) * rng.uniform(.1, .6); many = max(6, round(31 * moss * min(1.0, p.area / .25))); wide = min(.42, reach * .5) * (.6 + .5 * moss)
                for i in range(many):                       # many small cushions pressed together, higher toward the heart of the patch: a lumpy mat, not a disc
                    off = (u * rng.normal() + w * rng.normal()) * wide * .45; q = heart + off; q = mid + (q - mid) * min(1.0, .9 * reach / max(np.linalg.norm(q - mid), 1e-9)); near = math.exp(-(np.linalg.norm(off) / wide) ** 2 * 2); tall = thick * rng.uniform(.8, 1.3) * (.55 + .9 * near)
                    q = np.array(skin.find_nearest(Vector(q))[0])      # on the rock: a patch that runs past the edge of its face would hang in the air
                    r = rng.uniform(.045, .085) * (.7 + .6 * near); tall = min(tall, .8 * r)      # a cushion is wider than it is high, however large the boulder
                    _cushion(k, top, rng, q, fn_, r, tall, 0, near)
                    if rng.random() < .22 * moss + .05: _blades(k, top, rng, q + fn_ * tall * .5, rng.uniform(.06, .13), 5, .04, .013, mat=1)
        g = k.object(f'{name} moss', [painted('moss'), painted('grass', colors=(PAINT['rock'][2], PAINT['rock'][3], '#c9dc6a'))]); g.data.normals_split_custom_set_from_vertices(np.concatenate(top).tolist()); g.parent = o; g['land'] = 'moss'
    return o


def pebbles(ground, count=70, size=(.05, .17), seed=1, name='pebbles', material=None):
    """Small stones lying on the path of a ground, as one object: real shapes, so that each throws its own little shadow. size: the
    smallest and the largest, in metres, whatever the scale of the ground. They are laid where the ground is now. Every call adds a layer
    of its own. -> object"""
    import bmesh
    _material(material)
    a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    count = _number('count', count, 1, whole=True); size = _numbers('size (smallest, largest)', size, 2); seed = _number('seed', seed, whole=True)
    if not 0 < size[0] <= size[1]: raise ValueError(f'size={tuple(size)}: the smallest and the largest pebble in metres above 0')
    bpy.context.view_layer.update(); W = np.array(ground.matrix_world); me = ground.data
    s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = (P.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3])[s > .8]      # in the world: a pebble keeps its size on a scaled ground
    if not len(P): raise ValueError(f'{ground.name} has no path for pebbles to lie on')
    rng = np.random.default_rng((seed * 409 + 7) % 2**63); reach = float(ground.get('cell', .2)) / 2 * np.linalg.norm(W[:2, :2], axis=0).max(); bm = bmesh.new(); layers = bm.faces.layers.int.new('cut'), bm.faces.layers.int.new('stone')
    chosen = P[rng.integers(0, len(P), count)]; at = chosen[:, :2] + rng.uniform(-reach, reach, (count, 2)); under = height(ground, at[:, 0], at[:, 1], missing=chosen[:, 2])
    for i in range(count):
        w = size[0] + (size[1] - size[0]) * rng.random() ** 2                                     # many small ones and a few large
        layers = _stone(bm, layers, rng, np.array([w, w * rng.uniform(.6, .95), w * rng.uniform(.35, .6)]) / 2, 3, 0, 2, at=at[i], full=None, number=i)
    _weld(bm, float(size[0]) * .02)
    bm.faces.ensure_lookup_table(); tones_ = rng.uniform(.25, 1, count)
    for f in bm.faces: f.smooth = True
    for v in bm.verts: v.co.z += under[v.link_faces[0][layers[1]]] - .004
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); new = bpy.data.meshes.new(name); tone = [tones_[f[layers[1]]] for f in bm.faces]; bm.to_mesh(new); bm.free()
    _value(new, 'tone', tone, 'FACE'); _value(new, 'moss', np.zeros(len(new.vertices)))
    for k in ('cut', 'stone'): new.attributes.remove(new.attributes[k])
    new.materials.append(material or painted('rock')); o = bpy.data.objects.new(name, new); bpy.context.scene.collection.objects.link(o); o['land'] = 'pebbles'; o['count'] = count; return o


def _cushion(k, top, rng, at, up, r, tall, mat=0, near=1.0):
    """Adds one cushion of moss to a Kit: a flattened ball lying on a face that looks `up`, sunk a little into it."""
    B, BF = parts.ball(2); u = unit(np.cross(up, (1.0, .3, .2))); w = np.cross(up, u)
    k.add(np.asarray(at, float) + (B[:, :1] * u + B[:, 1:2] * w) * r * rng.uniform(.85, 1.2) + B[:, 2:3] * up * tall - up * tall * .3, BF, mat=mat, tag=np.clip(B[:, 2] * .6 + .4 * near, 0, 1)); top.append(unit(B * (.7, .7, 1.0) @ np.array([u, w, up]) + up * .35))


def _blades(k, up, rng, at, height, blades, spread, width, rows=4, mat=0):
    """Adds one tuft to a Kit: blades a golden angle apart, each a strip that ends in a point and bends outward with the square of its height."""
    for x, y in parts.spiral(blades, spread / math.sqrt(blades)):
        x, y = (x, y) + rng.uniform(-.35, .35, 2) * spread / math.sqrt(blades)      # or every tuft would stand on the same feet
        rad = math.hypot(x, y); out = parts.turned(np.array([x, y, 0]) / (rad or 1), (0, 0, 1), math.degrees(rng.normal(0, .5))); side = np.cross((0, 0, 1.0), out)
        h = height * rng.uniform(.6, 1.1) * (1 - .3 * rad / spread); lean = h * rng.uniform(.18, .6); w = width * rng.uniform(.8, 1.2); V, tag = [], []
        for i in range(rows + 1):
            t = i / rows; c = np.asarray(at, float) + (x, y, h * t * (1 - .12 * t)) + out * lean * t * t; b = w * (.55 + 1.5 * min(t, .3)) * (1 - t) ** .75      # widest a third of the way up
            V += [c] if i == rows else [c - side * b / 2, c + side * b / 2]; tag += [t] * (1 if i == rows else 2)
        k.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(rows - 1)] + [(2 * rows - 2, 2 * rows - 1, 2 * rows)], mat=mat, tag=np.array(tag)); up.append(np.tile(unit(np.array([0, 0, 1.0]) + out * .2), (len(V), 1)))


def tuft(height=.32, blades=9, spread=.10, width=.024, seed=1, name=None, material=None, collection=None, link=True):
    """One tuft of drawn grass for flora.cover: a few broad blades that end in a point and bend outward, each blade a strip of four rows.
    They stand a golden angle apart, so none hides another. Every blade is shaded as if it looked straight up: the light then adds no
    noise to a field (its colours still differ, foot to tip), and only cast shadows divide it. Make four or more with different seeds. -> object"""
    _material(material); height, spread, width = _number('height', height), _number('spread', spread), _number('width', width); blades = _number('blades', blades, whole=True); seed = _number('seed', seed, whole=True)
    if height <= 0 or blades < 1 or spread <= 0 or width <= 0: raise ValueError(f'height={height}, spread={spread} and width={width} in metres above 0, blades={blades} one or more')
    rng = np.random.default_rng((seed * 57 + 5) % 2**63); k = parts.Kit(); up = []; _blades(k, up, rng, (0, 0, 0), height, blades, spread, width)
    o = k.object(name or f'tuft {seed}', [material or painted('grass')], collection, link); o.data.normals_split_custom_set_from_vertices(np.concatenate(up).tolist()); o['nature'] = 'tuft'; return o


def verge(ground, per_m2=350, height=.26, seed=1, name='verge', material=None):
    """Where grass meets a path it does not stop on a line: it gets shorter, thinner and paler, and a few tufts stand out on the earth.
    This is that strip for a ground from land.ground: short tufts, many and tall by the turf, few and low on the path. Use it with
    flora.cover(avoid=land.keep_off(ground)), which ends the tall grass at the border. per_m2: tufts on a square metre
    where they stand thickest. Every call adds a layer of its own. -> object; o['count'] says how many."""
    _material(material); a = ground.data.attributes.get('soil')
    if a is None: raise ValueError(f'{ground.name} has no attribute "soil": it is not a ground from land.ground')
    per_m2 = _number('per_m2', per_m2); height = _number('height', height); seed = _number('seed', seed, whole=True)
    if per_m2 <= 0 or height <= 0: raise ValueError(f'per_m2={per_m2} and height={height} must both be more than 0')
    bpy.context.view_layer.update(); W = np.array(ground.matrix_world); me = ground.data; s = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', s); P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]      # in the world: the tufts keep their size on a scaled ground
    cell = float(ground.get('cell', .2)) * math.sqrt(abs(np.linalg.det(W[:2, :2])))      # the side of a face as it is now
    on = np.where(s > .5)[0]; beside = np.where(s <= .5)[0]
    if not len(on): raise ValueError(f'{ground.name} has no path, so no verge')
    path = KDTree(len(on))
    for k in on: path.insert((P[k, 0], P[k, 1], 0), int(k))
    path.balance(); want = np.clip(2.5 * (.95 - s), 0, 1) ** 1.3                  # on the earth: thick over the torn border, then fewer the farther out
    far = np.clip((np.array([path.find((P[k, 0], P[k, 1], 0))[2] for k in beside]) - .35) / .45, 0, 1); want[beside] = 1 - far * far * (3 - 2 * far)      # on the turf: thick up to the earth, so that no bare band shows, and gone where the tall grass has taken over
    rng = np.random.default_rng((seed * 263 + 11) % 2**63); band = np.where(want > .01)[0]
    want = want[band] * (.55 + .45 * _noise(P[band, :2] / .6, seed + 6)); many = per_m2 * cell * cell * want
    if many.sum() > 200_000: raise ValueError(f'{many.sum():,.0f} tufts is more than the limit of 200,000: lower per_m2')
    n = rng.poisson(many); i = np.repeat(band, n)      # thinner toward the path, and a little uneven
    if not len(i): raise ValueError('no tuft grew: raise per_m2')
    Q = P[i] + np.column_stack([rng.uniform(-.5, .5, (len(i), 2)) * cell, np.zeros(len(i))]); Q[:, 2] = globals()['height'](ground, Q[:, 0], Q[:, 1], missing=Q[:, 2]) - .008      # on the surface, not at the height of the nearest point
    q = rng.uniform(0, 2 * math.pi, len(i)); M = [parts.frame((0, 0, 0), (math.cos(x), math.sin(x), 0), (0, 0, 1))[:3, :3] for x in q]
    pale = material or painted('grass', colors=('#69a83b', '#c4de63', '#e3d25a'), name='painted verge'); src = [tuft(height, 9, .08, .03, seed * 10 + j, f'{name} tuft {j}', pale, link=False) for j in range(4)]
    o = tree._points(name, Q, M, rng.uniform(.75, 1.15, len(i)) * (1 - .6 * s[i]), rng.integers(0, 4, len(i)), {'limb': rng.random(len(i)), 'reach': np.zeros(len(i))}, src); bpy.context.scene.collection.objects.link(o)
    o['nature'] = 'cover'; o['count'] = len(i); o['faces'] = len(i) * len(src[0].data.polygons); return o
