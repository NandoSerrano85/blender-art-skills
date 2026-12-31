"""Ready materials built from noise, with no image files: they tile for ever, need no UVs, and work offline. Sizes are real (metres),
so model at real scale or pass size= to stretch the pattern. Every one varies in colour AND roughness, because an even surface is what
makes a render look like plastic. Glass and liquid are the two exceptions: clean glass and still liquid really are even.

    import procedural as p;  obj.data.materials.append(p.wood('oak', '#a9713f', '#6d4324'))

    p.age(p.wood(), 0.5)                 # any of them with years on it: dirt in the gaps, rubbed edges, stains

    ceramic clay wood varnished_wood painted_metal metal fabric knit stone plaster leather leaf skin glass liquid cream sponge paper plastic ground
"""
import finding
from nodes import Nodes, lin


def ceramic(name='ceramic', color='#e9e2d3', speckle='#6b5a48', size=1.0, speckles=1.0):
    n = Nodes(name)
    tone = n.noise(9 / size, 3)
    dots = n.ramp(n.cells(420 / size), 0.16, 0.10)
    keep = n.ramp(n.noise(60 / size, 2), 0.52, 0.60)
    spots = n.math('MULTIPLY', n.math('MULTIPLY', dots, keep), 0.75 * speckles)
    base = n.mix(spots, n.mix(n.ramp(tone, 0.35, 0.7), color, _shade(color, 0.90)), speckle)
    return n.bsdf(base, rough=n.ramp(tone, 0.3, 0.7, 0.16, 0.30), bump=[(n.noise(26 / size, 2), 0.0006 * size)], coat=0.5, coat_rough=0.06)


def clay(name='clay', color='#b9683f', size=1.0):
    n = Nodes(name)
    big, fine = n.noise(7 / size, 5), n.noise(320 / size, 3, 0.7)
    dust = n.ramp(big, 0.45, 0.75)
    rings = n.wave(95 / size, 1.2, 2, 1, 'Z')
    return n.bsdf(n.mix(n.math('MULTIPLY', dust, 0.45), color, _shade(color, 1.35, 0.7)), rough=n.ramp(fine, 0.3, 0.7, 0.72, 0.92), bump=[(rings, 0.0005 * size), (fine, 0.0004 * size)])


def wood(name='wood', light='#b98350', dark='#6f4526', size=1.0, along='X', gloss=0.45, contrast=0.6):
    """A board cut from a tree: growth rings round a centre that lies somewhere below the board, which gives the long arches of real planks.
    Grain runs along the given axis of the object. Every object gets its own piece of the tree and its own tone."""
    n = Nodes(name)
    rnd = n.add('ObjectInfo').outputs['Random']
    r2 = n.math('FRACT', n.math('MULTIPLY', rnd, 17.31))
    rot = {'X': (0, 0, 0), 'Y': (0, 0, 1.5708), 'Z': (0, 1.5708, 0)}[along]
    shift = n.add('VectorMath', operation='ADD'); n.put(shift, 0, n.scaled(rot=rot))
    n.put(shift, 1, n.add('CombineXYZ', {'X': n.math('MULTIPLY', rnd, 40.0 * size), 'Y': n.math('MULTIPLY', n.math('SUBTRACT', r2, 0.5), 0.10 * size), 'Z': n.math('ADD', n.math('MULTIPLY', rnd, 0.05 * size), 0.035 * size)}))
    co = shift.outputs[0]
    slow = n.noise(1.0 / size, 2, co=n.scaled(1.6, 7, 7, co=co))                     # the trunk is not straight
    sep = n.add('SeparateXYZ', {'Vector': co})
    y, z = (n.math('ADD', sep.outputs[k], n.math('MULTIPLY', n.math('SUBTRACT', slow, 0.5), a * size)) for k, a in (('Y', 0.07), ('Z', 0.05)))
    r = n.math('SQRT', n.math('ADD', n.math('MULTIPLY', y, y), n.math('MULTIPLY', z, z)))
    r = n.math('ADD', r, n.math('MULTIPLY', n.noise(60 / size, 3, co=n.scaled(0.06, 1, 1, co=co)), 0.0035 * size))
    f = n.math('FRACT', n.math('MULTIPLY', r, 105 / size))                            # rings about a centimetre apart: pale early wood, dark late wood
    rings = n.math('MULTIPLY', n.ramp(f, 0.15, 0.86), n.ramp(f, 1.0, 0.90))
    fibre = n.noise(420 / size, 3, 0.65, co=n.scaled(0.025, 1, 1, co=co))
    patch = n.noise(5 / size, 3, co=n.scaled(0.35, 1, 1, co=co))
    tone = n.math('ADD', n.math('MULTIPLY', rings, contrast), n.math('MULTIPLY', n.math('SUBTRACT', patch, 0.35), 0.5), clamp=True)
    base = n.mix(tone, light, dark)
    base = n.mix(n.ramp(fibre, 0.52, 0.72, 0, 0.45), base, _shade(dark, 0.72))
    base = n.mix(n.math('MULTIPLY', r2, 0.30), base, _shade(dark, 1.15))
    return n.bsdf(base, rough=n.ramp(fibre, 0.3, 0.75, gloss - 0.06, gloss + 0.16), bump=[(rings, 0.00012 * size), (fibre, -0.00022 * size)])


def varnished_wood(name=None, light='#c98a3c', dark='#4a1d0d', size=1.0, along='X', streaks=0.7, figure=0.3, gloss=0.30, coat=1.0, flaws=0.3, cross=0.0):
    """Old furniture wood under varnish: long streaks from pale to nearly black along the grain, and a clear coat over it that stays smooth where the wood is not.
    streaks: how strong they are (0.4 a quiet panel, 0.9 a wild board). figure: the clouds and curls of burl and crotch veneer across the grain (0 none, 0.9 a dark
    mottled rail). cross: stains and pores across the grain, as in a panel that has a weave to it (0.5 plain to see). flaws: small dark knots and pin holes. gloss: the roughness of the wood under the coat. Grain runs along the given axis of the object; give each
    direction its own material and its own name: a second call with the same name repaints the first (without a name it is 'varnished wood X', 'Y' or 'Z').
    streaks, figure, coat, flaws, cross and gloss go from 0 to 1. Every object is a board of its own (by Blender's random number for it, which hangs on its name: rename before you bake, not after).
    So is every loose piece in it, in Cycles and in bakes only: Eevee gives them all one number, and a frame joined from rails looks sawn from one block there."""
    if along not in ('X', 'Y', 'Z') or not size > 0: raise ValueError(f'varnished_wood: along is X, Y or Z and size is above 0 (got {along}, {size})')
    if off := {k: v for k, v in dict(streaks=streaks, figure=figure, gloss=gloss, coat=coat, flaws=flaws, cross=cross).items() if not 0 <= v <= 1}: raise ValueError(f'varnished_wood: {off} is outside 0 to 1')
    n = Nodes(name or f'varnished wood {along}'); light, dark = _hex(light), _hex(dark)
    rot = {'X': (0, 0, 0), 'Y': (0, 0, 1.5708), 'Z': (0, 1.5708, 0)}[along]
    rnd = n.math('FRACT', n.math('ADD', n.math('MULTIPLY', n.add('NewGeometry').outputs['Random Per Island'], 7.13), n.math('MULTIPLY', n.add('ObjectInfo').outputs['Random'], 3.71)))
    def moved(co, *by): a = n.add('VectorMath', operation='ADD'); n.put(a, 0, co); n.put(a, 1, n.add('CombineXYZ', dict(zip('XYZ', by)))); return a.outputs[0]
    co = moved(n.scaled(rot=rot), *(n.math('MULTIPLY', rnd, k * size) for k in (31.0, 17.0, 23.0)))
    bend = n.scaled(0.45, 1, 1, co=co)                                                # no grain is ruled with a ruler
    co = moved(co, 0.0, *(n.math('MULTIPLY', n.math('SUBTRACT', n.noise(k / size, 2, co=bend), 0.5), 0.07 * size) for k in (5, 6)))
    broad, fine = n.noise(15 / size, 5, 0.62, co=n.scaled(0.055, 1, 1, co=co)), n.noise(80 / size, 5, 0.7, co=n.scaled(0.016, 1, 1, co=co))
    pores = n.noise(520 / size, 3, 0.65, co=n.scaled(0.03, 1, 1, co=co))
    cloud = n.noise(24 / size, 5, 0.66, 1.6, co=n.scaled(0.62, 1, 1, co=co)); curl = n.noise(38 / size, 4, 0.6, 2.6, co=n.scaled(0.8, 0.7, 0.7, co=co))      # both are bent by their own noise: ruled along two axes they look like plaid cloth
    line = n.ramp(n.math('ADD', n.math('MULTIPLY', broad, 0.5), n.math('MULTIPLY', fine, 0.5)), 0.36, 0.66)
    burl = n.ramp(n.math('ADD', n.math('MULTIPLY', cloud, 0.75), n.math('MULTIPLY', curl, 0.25)), 0.33, 0.67)
    tone = n.math('ADD', n.math('MULTIPLY', line, streaks), n.math('MULTIPLY', burl, figure), clamp=True)
    tone = n.math('ADD', tone, n.math('MULTIPLY', n.math('SUBTRACT', rnd, 0.5), 0.16), clamp=True)
    if cross: weft = n.scaled(1, 0.10, 0.10, co=co); tone = n.math('ADD', tone, n.math('MULTIPLY', n.math('SUBTRACT', n.math('ADD', n.math('MULTIPLY', n.noise(30 / size, 4, 0.6, co=weft), 0.55), n.math('MULTIPLY', n.noise(190 / size, 3, 0.7, co=weft), 0.45)), 0.5), 2.2 * cross), clamp=True)
    middle = _between(light, dark, 0.45, 1.06)                                        # half way the stain is redder, not greyer
    base = n.mix(n.ramp(tone, 0.45, 1.0), n.mix(n.ramp(tone, 0.0, 0.55), light, middle), dark)
    base = n.mix(n.ramp(pores, 0.50, 0.68, 0, 0.55), base, n.mix(1.0, base, (0.55, 0.42, 0.34, 1), 'MULTIPLY'))
    base = n.mix(n.ramp(curl, 0.52, 0.72, 0, 0.22), base, n.mix(1.0, base, (1.5, 1.45, 1.3, 1), 'MULTIPLY'))
    if flaws:
        spot = n.math('MULTIPLY', n.ramp(n.cells(26 / size, co=n.scaled(0.5, 1, 1, co=co)), 0.20, 0.10), n.ramp(n.noise(5 / size, 2, co=co), 0.56, 0.66))      # in a few clusters, as worms leave them
        base = n.mix(n.math('MULTIPLY', spot, flaws, clamp=True), base, _shade(dark, 0.5))
    worn = n.noise(11 / size, 4, 0.6, co=co)                                          # hands and cloths leave the varnish duller in patches
    rough = n.math('ADD', n.ramp(worn, 0.35, 0.70, gloss - 0.06, gloss + 0.08), n.ramp(pores, 0.45, 0.72, 0, 0.12), clamp=True)
    return n.bsdf(base, rough=rough, bump=[(n.noise(14 / size, 2, co=co), 0.0016 * size), (pores, -0.00016 * size)], coat=coat, coat_rough=0.09, specular=0.5 - 0.35 * coat)      # under varnish the wood itself hardly shines: two white films over a dark stain turn it grey


def painted_metal(name='painted metal', color='#3f7f86', bare='#b9b4aa', size=1.0, wear=0.5):
    """Paint that has chipped along the edges (Cycles) with a little rust-free bare metal under it, and grime in the corners."""
    n = Nodes(name)
    patch = n.noise(30 / size, 6, 0.65)
    chip = n.ramp(n.math('MULTIPLY', n.edges(), n.ramp(patch, 0.62 - 0.35 * wear, 0.70 - 0.3 * wear)), 0.35, 0.5)
    grime = n.math('MULTIPLY', n.crevices(0.03 * size), 0.55)
    tone = n.noise(4 / size, 4)
    paint = n.mix(n.ramp(tone, 0.35, 0.7), color, _shade(color, 0.86))
    base = n.mix(chip, n.mix(grime, paint, '#2b2620'), bare)
    orange = n.noise(240 / size, 2)
    return n.bsdf(base, rough=n.math('ADD', n.ramp(tone, 0.3, 0.75, 0.30, 0.46), n.math('MULTIPLY', grime, 0.4)), metal=chip, bump=[(chip, -0.0004 * size), (orange, 0.00012 * size)], coat=0.25, coat_rough=0.12)


# measured reflection colours (physicallybased.info, CC0). A metal's base colour is bright: 70 to 100 % - darker and it reads as painted plastic
METALS = {'gold': '#ffe496', 'brass': '#f5e4ae', 'copper': '#f7cfbf', 'silver': '#fefdfc', 'steel': '#d6d1cb', 'iron': '#c0bebb', 'aluminium': '#f5f6f6',
          'chrome': '#d3d8da', 'nickel': '#d9d1c6', 'titanium': '#b1aaa2'}


def metal(name='metal', kind='steel', rough=0.28, size=1.0, brushed=0.0, tarnish=0.25):
    n = Nodes(name)
    color = METALS.get(kind, kind)
    smudge = n.noise(6 / size, 5, 0.6)
    lines = n.noise(300 / size, 2, co=n.scaled(1, 1, 0.01)) if brushed else None
    base = n.mix(n.math('MULTIPLY', n.math('MAXIMUM', n.crevices(0.02 * size), n.ramp(smudge, 0.55, 0.8)), tarnish), color, _shade(color, 0.45))
    r = n.ramp(smudge, 0.3, 0.75, rough * 0.75, min(1, rough * 1.5))
    return n.bsdf(base, rough=r, metal=1.0, bump=[(lines, 0.00008 * size * brushed)] if brushed else None, aniso=0.6 * brushed)


def fabric(name='fabric', color='#7a8fb0', size=1.0, threads=900, fuzz=0.5, second=None):
    """threads: how many a metre: 500 coarse linen, 900 cotton, 1500 fine. Needs UVs in metres (build.cloth and pbr.box_uv make them).
    The weave fades out by itself once a thread is smaller than the picture can show."""
    n = Nodes(name)
    uv = n.add('TexCoord').outputs['UV']
    wob = n.add('VectorMath', operation='ADD'); n.put(wob, 0, uv)
    n.put(wob, 1, n.add('VectorMath', {0: n.add('VectorMath', {0: n.add('TexNoise', {'Vector': uv, 'Scale': 45 / size, 'Detail': 2.0}).outputs[1], 1: (0.5, 0.5, 0.5)}, operation='SUBTRACT').outputs[0], 'Scale': 0.0035 * size}, operation='SCALE').outputs[0])
    sep = n.add('SeparateXYZ', {'Vector': wob.outputs[0]})
    k = 3.14159 * threads / size
    u, v = (n.math('MULTIPLY', sep.outputs[i], k) for i in (0, 1))
    over = n.math('MULTIPLY', n.math('SINE', u), n.math('SINE', v))                    # over one, under one
    weave = n.math('ADD', n.math('MULTIPLY', over, 0.5), 0.5)
    see = n.visible(size / threads)
    slub = n.noise(1 / size, 3, 0.7, co=n.scaled(700, 9, 1, co=uv)); slub2 = n.noise(1 / size, 3, 0.7, co=n.scaled(9, 700, 1, co=uv))
    thick = n.math('MULTIPLY', n.math('ADD', slub, slub2), 0.5)                        # some threads are thicker: what makes linen look like linen
    fade = n.noise(6 / size, 4)
    base = n.mix(n.math('MULTIPLY', n.ramp(weave, 0.7, 0.1), see), color, _shade(color, 0.66))
    base = n.mix(n.ramp(thick, 0.45, 0.66, 0, 0.30), base, _shade(color, 0.78))
    base = n.mix(n.ramp(fade, 0.4, 0.75, 0, 0.25), base, second or _shade(color, 1.12, 0.9))
    rough = n.math('SUBTRACT', n.ramp(thick, 0.4, 0.68, 0.84, 0.97), n.ramp(fade, 0.4, 0.75, 0, 0.06))      # thick threads are rougher, faded (rubbed) cloth a little smoother
    return n.bsdf(base, rough=rough, bump=[(thick, 0.0005 * size), (n.math('MULTIPLY', weave, see), 0.35 * size / threads)], sheen=fuzz, sheen_rough=0.45, sheen_tint=_shade(color, 1.4, 0.8))


def knit(name='knit', color='#d98b7a', size=1.0, rows=180):
    """rows: a metre. Two leaning halves to every stitch. Needs UVs in metres, v along the garment."""
    n = Nodes(name)
    sep = n.add('SeparateXYZ', {'Vector': n.add('TexCoord').outputs['UV']})
    u = n.math('MULTIPLY', sep.outputs[0], rows * 0.72 / size)
    side = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', u), 0.5))             # 0 at the middle of a stitch, 0.5 at its edge
    v = n.math('FRACT', n.math('ADD', n.math('MULTIPLY', sep.outputs[1], rows / size), n.math('MULTIPLY', side, 1.5)))
    row = n.math('SINE', n.math('MULTIPLY', v, 3.14159))
    col = n.math('SINE', n.math('MULTIPLY', side, 6.28318))
    h = n.math('POWER', n.math('MULTIPLY', row, col), 0.6)
    fuzz = n.noise(1500 / size, 2, 0.8)
    wear = n.noise(5 / size, 3)                                                       # where the garment rubs, the yarn is pressed flatter
    rough = n.math('SUBTRACT', n.ramp(h, 0.05, 0.75, 0.98, 0.88), n.ramp(wear, 0.45, 0.75, 0, 0.08))     # the valleys between stitches are the roughest
    return n.bsdf(n.mix(n.ramp(h, 0.05, 0.75), _shade(color, 0.5), color), rough=rough, bump=[(h, 0.35 * size / rows), (fuzz, 0.0003 * size)], sheen=0.7, sheen_rough=0.5, sheen_tint=_shade(color, 1.3, 0.85))


def stone(name='stone', color='#8d8a83', dark='#5c5a55', size=1.0, moss=0.0, moss_color='#6f8443'):
    n = Nodes(name)
    big, mid, fine = n.noise(2.2 / size, 6, 0.6), n.noise(14 / size, 6, 0.65), n.noise(180 / size, 3, 0.75)
    cracks = n.ramp(n.cells(3.5 / size, 'DISTANCE_TO_EDGE', co=None), 0.02, 0.0)
    base = n.mix(n.ramp(mid, 0.3, 0.72), dark, color)
    base = n.mix(n.ramp(big, 0.45, 0.8, 0, 0.5), base, _shade(color, 1.25, 0.8))
    base = n.mix(n.math('MULTIPLY', cracks, 0.35), base, _shade(dark, 0.5))
    if moss:
        up = n.add('SeparateXYZ', {'Vector': n.add('NewGeometry').outputs['Normal']}).outputs['Z']
        grow = n.ramp(n.math('ADD', up, n.math('MULTIPLY', n.math('SUBTRACT', mid, 0.5), 1.6)), 1.05 - 0.9 * moss, 1.25 - 0.9 * moss)
        base = n.mix(grow, base, n.mix(n.ramp(fine, 0.3, 0.7), _shade(moss_color, 0.7), moss_color))
    return n.bsdf(base, rough=n.ramp(fine, 0.3, 0.75, 0.72, 0.95), bump=[(mid, 0.010 * size), (cracks, -0.003 * size), (fine, 0.0012 * size)])


def plaster(name='plaster', color='#e7dccb', size=1.0, stains=0.4):
    n = Nodes(name)
    big, mid, fine = n.noise(1.3 / size, 5), n.noise(9 / size, 5, 0.6), n.noise(140 / size, 3, 0.7)
    base = n.mix(n.ramp(big, 0.4, 0.75, 0, 0.6 * stains + 0.15), color, _shade(color, 0.82, 1.1))
    base = n.mix(n.math('MULTIPLY', n.crevices(0.15 * size), 0.35 * stains), base, _shade(color, 0.45))
    return n.bsdf(base, rough=n.ramp(mid, 0.3, 0.7, 0.8, 0.95), bump=[(mid, 0.0035 * size), (fine, 0.0006 * size)])


def leather(name='leather', color='#7b4a2c', size=1.0, worn=0.4):
    n = Nodes(name)
    pebble, tone = n.cells(230 / size), n.noise(8 / size, 5)
    base = n.mix(n.ramp(tone, 0.35, 0.75), color, _shade(color, 0.72))
    base = n.mix(n.math('MULTIPLY', n.edges(), worn), base, _shade(color, 1.6, 0.8))
    return n.bsdf(base, rough=n.ramp(tone, 0.3, 0.7, 0.34, 0.58), bump=[(pebble, 0.0010 * size), (tone, 0.0015 * size)], coat=0.1)


def leaf(name='leaf', color='#5f8f3e', back='#8fb35c', size=1.0, waxy=0.4):
    """Light glows through it, which is what makes foliage look alive when it is lit from behind."""
    n = Nodes(name)
    rnd = n.add('ObjectInfo').outputs['Random']
    tone = n.noise(40 / size, 3)
    base = n.mix(n.ramp(tone, 0.3, 0.7), color, _shade(color, 0.75))
    base = n.mix(n.math('MULTIPLY', rnd, 0.55), base, back)
    r = 0.62 - 0.3 * waxy                                                             # the wax is thin in patches and thick in others
    n.bsdf(base, rough=n.ramp(tone, 0.3, 0.7, r - 0.08, r + 0.12), bump=[(tone, 0.0006 * size)], specular=0.4)
    glow = n.add('BsdfTranslucent', {'Color': n.mix(0.5, base, '#c8d95a')})
    m = n.add('MixShader', {'Fac': 0.32}); n.nt.links.new(n.shader.outputs[0], m.inputs[1]); n.nt.links.new(glow.outputs[0], m.inputs[2])
    n.nt.links.new(m.outputs[0], n.out.inputs['Surface'])
    return n.mat


def skin(name='skin', color='#efb795', size=1.0, stylized=True):
    n = Nodes(name)
    pores, tone = n.cells(700 / size), n.noise(12 / size, 4)
    base = n.mix(n.ramp(tone, 0.4, 0.75, 0, 0.35), color, _shade(color, 0.9, 1.25))
    return n.bsdf(base, rough=n.ramp(tone, 0.3, 0.7, 0.42, 0.56), bump=None if stylized else [(pores, 0.00015 * size)], sss=0.35 if stylized else 0.15, sss_radius=(1.0, 0.35, 0.2), sss_scale=0.02 * size, sheen=0.15)


def glass(name='glass', color='#ffffff', rough=0.0, ior=1.45):
    n = Nodes(name)
    m = n.bsdf(color, rough=rough, transmission=1.0, ior=ior)
    m.use_raytrace_refraction = True
    return m


def liquid(name='liquid', color='#7a3b12', ior=1.33, depth=1.0):
    n = Nodes(name)
    m = n.bsdf(color, rough=0.02, transmission=0.6 * depth, ior=ior, coat=0.3)
    return m


def cream(name='cream', color='#f6ead8', size=1.0):
    n = Nodes(name)
    t = n.noise(30 / size, 3)
    return n.bsdf(color, rough=n.ramp(t, 0.3, 0.7, 0.32, 0.48), bump=[(t, 0.0008 * size)], sss=0.6, sss_radius=(1.0, 0.8, 0.55), sss_scale=0.012 * size)


def sponge(name='sponge', color='#edc27c', crust='#b9743a', size=1.0):
    """Cake, bread, pumice: holes at three sizes."""
    n = Nodes(name)
    a, b, c = n.cells(170 / size), n.cells(430 / size), n.noise(900 / size, 3, 0.8)
    holes = n.math('MINIMUM', n.ramp(a, 0.12, 0.34), n.ramp(b, 0.10, 0.32, 0.35, 1))
    tone = n.noise(14 / size, 4)
    base = n.mix(holes, _shade(crust, 0.85), n.mix(n.ramp(tone, 0.35, 0.75), color, _shade(color, 0.88, 1.15)))
    rough = n.math('SUBTRACT', n.ramp(holes, 0.0, 1.0, 0.98, 0.84), n.ramp(tone, 0.35, 0.75, 0, 0.06))      # crumb in the holes is rougher than the cut face
    return n.bsdf(base, rough=rough, bump=[(holes, 0.0015 * size), (c, 0.0005 * size)], sss=0.2, sss_radius=(1, .6, .3), sss_scale=0.006 * size)


def paper(name='paper', color='#f6efe2', size=1.0):
    n = Nodes(name)
    f = n.noise(500 / size, 4, 0.7); big = n.noise(6 / size, 3)
    return n.bsdf(n.mix(n.ramp(big, 0.4, 0.8, 0, 0.5), color, _shade(color, 0.92, 1.2)), rough=n.math('SUBTRACT', n.ramp(f, 0.3, 0.7, 0.86, 0.97), n.ramp(big, 0.4, 0.8, 0, 0.07)), bump=[(f, 0.00025 * size)])      # fibres, and patches a hand has smoothed


def plastic(name='plastic', color='#e0574a', rough=0.32, size=1.0):
    n = Nodes(name)
    t, g = n.noise(7 / size, 5), n.noise(500 / size, 2)
    return n.bsdf(color, rough=n.ramp(t, 0.3, 0.75, rough * 0.85, rough * 1.35), bump=[(g, 0.00006 * size)], sss=0.08, sss_scale=0.004 * size)


def ground(name='ground', color='#7a5c3c', dark='#4b3725', size=1.0):
    n = Nodes(name)
    a, b, c = n.noise(1.6 / size, 6, 0.6), n.noise(22 / size, 6, 0.7), n.cells(60 / size)
    base = n.mix(n.ramp(b, 0.3, 0.7), dark, color)
    base = n.mix(n.ramp(a, 0.45, 0.8, 0, 0.5), base, _shade(color, 1.3, 0.8))
    return n.bsdf(base, rough=n.math('SUBTRACT', n.ramp(b, 0.3, 0.7, 0.84, 0.99), n.ramp(a, 0.45, 0.8, 0, 0.08)), bump=[(b, 0.02 * size), (c, 0.004 * size)])      # packed, paler earth is smoother than loose clods


def age(mat, amount=0.5, dirt='#23170d', worn=None, size=1.0):
    """Put years on any material with a Principled BSDF, in place: dirt in corners and gaps, edges rubbed pale (or to the colour `worn`, such as bare
    wood under paint), stains some centimetres wide and small dark pits, and a roughness that follows all of them. amount 0 to 1: 0.3 cared for, 0.5 an antique,
    0.9 from a shipwreck. size: 1 for a thing about a metre large. It reads the shape, so it needs Cycles or a bake; in Eevee the edges stay as they are."""
    n = Nodes.on(mat); b = n.shader
    if b is None: raise ValueError(f'{mat.name} has no Principled BSDF to age')
    if 'aged' in mat: raise ValueError(f'{mat.name} is aged already: a second layer would only make it black')
    def now(name): s = b.inputs[name]; return s.links[0].from_socket if s.links else s.default_value if name == 'Roughness' else tuple(s.default_value)
    base, rough = now('Base Color'), now('Roughness'); a = max(0.0, min(1.0, amount))
    def times(v, k): return n.math('MULTIPLY', v, k, clamp=True)
    big, mid = n.noise(6 / size, 5, .65), n.noise(38 / size, 4, .7)
    stain = times(n.ramp(big, .42, .70), n.math('ADD', .35, mid)); pits = times(n.ramp(n.noise(150 / size, 2, .5), .66, .74), n.ramp(big, .40, .62))
    gap = times(n.crevices(.035 * size), n.ramp(mid, .25, .60, .45, 1)); rub = times(n.corners(.005 * size), n.ramp(n.noise(55 / size, 4, .7), .38, .62))
    pale = worn or n.add('HueSaturation', {'Saturation': .8, 'Value': 1.9, 'Color': base}).outputs[0]
    c = n.mix(times(stain, .9 * a), base, n.mix(1.0, base, (.42, .36, .32, 1), 'MULTIPLY')); c = n.mix(times(rub, min(1, 1.3 * a)), c, pale)
    c = n.mix(times(pits, .9 * a), c, dirt); c = n.mix(times(gap, min(1, 1.5 * a)), c, dirt)
    r = n.math('ADD', rough, n.math('ADD', n.math('MULTIPLY', stain, .30 * a), n.math('MULTIPLY', gap, .7 * a))); r = n.math('ADD', r, n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .35 * a), clamp=True)
    n.put(b, 'Base Color', c); n.put(b, 'Roughness', r); mat['aged'] = a; return mat


def _hex(c):
    """Any colour the kit takes, as '#rrggbb': tuples are linear, as in lin()."""
    if isinstance(c, str): c = c.lstrip('#'); return '#' + (''.join(x * 2 for x in c) if len(c) == 3 else c)
    return '#%02x%02x%02x' % tuple(round(255 * max(0, min(1, x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055))) for x in tuple(c)[:3])


def _between(a, b, t, sat=1.0):
    """The colour a share t of the way from a to b, as light mixes, more or less saturated (hex in, hex out)."""
    m = [x + (y - x) * t for x, y in zip(lin(a), lin(b))][:3]
    return _shade('#%02x%02x%02x' % tuple(round(255 * (x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055)) for x in m), 1.0, sat)


def _shade(c, value=1.0, sat=1.0):
    """The same colour lighter or darker, more or less saturated (hex in, hex out)."""
    import colorsys
    r, g, b = (int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb(h, min(1, s * sat), min(1, v * value))
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in (r, g, b))


def portable_sheen(objs):
    """Call before a glTF export, on the materials you export. Blender's exporter writes the tint of a sheen and forgets its weight, so a breath of 0.05 on
    fur or cloth arrives as a full white veil. This puts the strength into the tint, which is exported, and sets the weight to 1. A strength or tint that is
    wired to other nodes, or a shader inside a node group, cannot be moved: each such material is named on the screen. Returns the materials changed, each once."""
    done, left = [], []
    def shaders(tree, deep=False, seen=()):
        for n in tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': yield n, deep
            elif n.type == 'GROUP' and n.node_tree and n.node_tree not in seen: yield from shaders(n.node_tree, True, (*seen, n.node_tree))
    for m in dict.fromkeys(s.material for o in objs for s in o.material_slots if s.material and s.material.node_tree):
        for n, deep in shaders(m.node_tree):
            weight, tint = n.inputs['Sheen Weight'], n.inputs['Sheen Tint']; w = weight.default_value
            if not weight.is_linked and not 0 < w < 1: continue
            if deep or weight.is_linked or tint.is_linked: left.append(m.name); continue
            tint.default_value = [c * w for c in tint.default_value[:3]] + [1]; weight.default_value = 1; done.append(m)
    if left: finding.show([finding.should(f'the sheen of {", ".join(dict.fromkeys(left))} is wired to other nodes or sits in a node group: a glTF file would hold it at full strength', 'Bake the material (hero.build), or give the sheen one plain strength')])
    return list(dict.fromkeys(done))
