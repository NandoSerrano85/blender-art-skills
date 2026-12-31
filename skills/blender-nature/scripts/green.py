"""Materials for plants, built from noise, with no picture files: bark by species, leaves that let light through, petals. They need no UVs.
A leaf is a sheet: light comes through it, and that is what makes a crown glow against the sun. Nothing here uses transparency: every leaf
is cut to its outline in the mesh, so shadows are right in Cycles and Eevee without a blend mode."""
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'green.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from nodes import Nodes, lin

# (light, dark, kind): the colour of the plates and of the cracks between them
BARK = {'oak': ('#7c7061', '#2f2820', 'plates'), 'beech': ('#8f8f88', '#6b6c66', 'smooth'), 'maple': ('#7b7065', '#40372e', 'plates'), 'cherry': ('#6d4a3c', '#3c251e', 'bands'),
        'pine': ('#b0663a', '#54331f', 'plates'), 'birch': ('#cfcabd', '#26231f', 'birch'), 'poplar': ('#7d776a', '#38332b', 'plates'), 'willow': ('#75695a', '#332b22', 'plates'),
        'spruce': ('#76594a', '#3d2b22', 'plates'), 'palm': ('#97897a', '#655a4e', 'rings')}


def _own(name, key):
    """(material, is it new) for this recipe. One made here before is given back as it is, with whatever was changed on it since. A material of
    the user that happens to have the name is left alone: the new one gets another."""
    key = f'{name}|{key}'; m = next((m for m in bpy.data.materials if m.get('nature recipe') == key), None)
    if m: return m, False
    m = bpy.data.materials.new(name); m['nature recipe'] = key; return m, True


def bark(kind='oak', name=None, size=1.0, moss=0.0):
    """Plates and cracks stretched along the trunk (oak, pine), smooth skin (beech), level bands (cherry), white with dark scars (birch), rings
    (palm). It reads 'grain' from the points (x and y across the branch, z along it), which tree.py and parts.Kit store: so the pattern follows the
    branch and stays on it in the wind. size: 1 for a grown tree, smaller for a small one. moss: 0 to 1, green on the sides that face up and in broad patches."""
    light, dark, how = BARK[kind]; m, new = _own(name or f'bark {kind}', f'{kind} {size:g} {moss:g}')
    if not new: return m
    n = Nodes(m.name); n._co = n.add('Attribute', attribute_name='grain').outputs['Vector']; broad = n.noise(.9 / size, 4); fine = n.noise(38 / size, 5, .65)
    if how == 'plates':
        warp = n.add('VectorMath', operation='ADD'); n.put(warp, 0, n.scaled(1, 1, .22)); soft = n.add('VectorMath', {0: n.add('TexNoise', {'Vector': n.co, 'Scale': 6 / size, 'Detail': 3.0}).outputs[1], 'Scale': .05 * size}, operation='SCALE'); n.put(warp, 1, soft.outputs[0])
        crack = n.ramp(n.cells(15 / size, 'DISTANCE_TO_EDGE', co=warp.outputs[0]), .02, .22); h = [(crack, .018 * size), (fine, .004 * size)]
        base = n.mix(crack, dark, n.mix(n.ramp(fine, .3, .7), light, n.mix(.45, light, dark))); rough = n.ramp(fine, .3, .7, .80, .97)
    elif how == 'smooth':
        band = n.noise(5 / size, 4, co=n.scaled(1, 1, 3.5)); base = n.mix(n.ramp(band, .35, .7), light, dark); h = [(band, .003 * size), (fine, .0006 * size)]; rough = n.ramp(band, .3, .7, .55, .75)
    elif how == 'birch':
        scar = n.ramp(n.noise(3.2 / size, 3, co=n.scaled(1, 1, 6)), .57, .62); foot = n.ramp(n.math('ADD', n.add('SeparateXYZ', {'Vector': n.co}).outputs['Z'], n.math('MULTIPLY', n.noise(3 / size, 4), 1.6)), .7, 1.7, 1, 0)
        thin = n.ramp(n.add('Attribute', attribute_name='radius').outputs['Fac'], .010, .035, 1, 0)       # twigs are brown, only the trunk and limbs are white
        mark = n.math('MAXIMUM', n.math('MAXIMUM', scar, n.math('MULTIPLY', foot, n.ramp(fine, .3, .55))), thin)
        base = n.mix(mark, n.mix(n.ramp(broad, .4, .7), light, '#c9bfb0'), n.mix(thin, dark, '#5b3f33')); h = [(scar, -.003 * size), (fine, .0008 * size)]; rough = n.ramp(fine, .3, .7, .5, .75)
    else:
        z = n.scaled(.25, .25, 1); band = n.wave(9 / size if how == 'rings' else 14 / size, 1.2, 3, 1.5, 'Z', co=z); base = n.mix(n.ramp(band, .55, .85), light, dark); h = [(band, -.006 * size if how == 'rings' else .002 * size), (fine, .001 * size)]; rough = n.ramp(fine, .3, .7, .62, .86)
    if kind == 'pine': base = n.mix(n.ramp(n.math('ADD', n.add('Attribute', attribute_name='level').outputs['Fac'], n.math('MULTIPLY', n.math('SUBTRACT', broad, .5), .3)), .28, .55, 1, 0), base, n.mix(crack, '#2f2822', n.mix(n.ramp(fine, .3, .7), '#7d6a5b', '#54473d')))      # grey-brown below, orange only high up
    base = n.mix(n.ramp(broad, .5, .8, 0, .35), base, dark)
    if moss:
        up = n.add('SeparateXYZ', {'Vector': n.add('NewGeometry').outputs['Normal']}).outputs['Z']; m = n.ramp(n.math('ADD', n.math('MULTIPLY', up, .5), n.noise(2.2 / size, 5)), 1 - .75 * moss, 1.12 - .75 * moss)
        base = n.mix(m, base, n.mix(n.ramp(fine, .3, .7), '#3f5320', '#7d8b36')); h.append((m, .006 * size))
    n.mat['plain'] = _mean((light, .7), (dark, .3)) if kind != 'pine' else _mean(('#7d6a5b', .7), ('#2f2822', .3)); return n.bsdf(base, rough=rough, bump=h)


def _mean(*parts): return [sum(lin(c)[i] * w for c, w in parts) for i in range(3)]


def flat(mat):
    """One plain colour in place of a material from here, for a file that leaves Blender. -> material"""
    tint = next((x.inputs['Color'] for x in mat.node_tree.nodes if x.type == 'HUE_SAT'), None); c = [*(tint.default_value if tint and not tint.is_linked else mat['plain'])][:3]      # a leaf painted by hand keeps that colour
    m, new = _own(f'{mat.name} plain', str([round(x, 4) for x in c]))
    if new: n = Nodes(m.name); n.bsdf((*c, 1.0), rough=.8); m.diffuse_color = (*c, 1.0)
    return m


def leaf(name, color, back=None, vary=.5, through=.38, gloss=.45, spot=None, veins=False):
    """Two things at once: a leaf that reflects, and light that passes. vary: how far single twigs differ (green, yellower, darker).
    spot: a colour at the foot of the blade (the black mark of a poppy), read from the attribute 'along'. veins: a mid rib and side ribs,
    from the attribute 'blade' (across and along one leaf, in its lengths), for leaves that are seen from near by."""
    m, new = _own(name, str((color, back, vary, through, gloss, spot, veins)))
    if not new: return m
    n = Nodes(m.name); rnd = n.add('ObjectInfo').outputs['Random']; tone = n.noise(1.1, 2, co=n.add('NewGeometry').outputs['Position'])
    r2 = n.math('FRACT', n.math('MULTIPLY', rnd, 7.31)); hue = n.add('HueSaturation', {'Hue': n.math('ADD', .5, n.math('MULTIPLY', n.math('SUBTRACT', rnd, .55), .07 * vary)), 'Saturation': n.math('ADD', .92 - .1 * vary, n.math('MULTIPLY', r2, .2 * vary)),
                                                                                         'Value': n.math('ADD', 1 - .32 * vary, n.math('MULTIPLY', n.math('ADD', r2, tone), .36 * vary)), 'Color': color}).outputs[0]
    if spot: hue = n.mix(n.ramp(n.add('Attribute', attribute_name='along').outputs['Fac'], .16, .30, 1, 0), hue, spot)
    if veins:
        xyz = n.add('SeparateXYZ', {0: n.add('Attribute', attribute_name='blade').outputs['Vector']}); x = n.math('ABSOLUTE', xyz.outputs[0]); rib = n.ramp(x, .006, .02, 1, 0); near = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', n.math('SUBTRACT', xyz.outputs[1], n.math('MULTIPLY', x, .9)), 9)), .5))
        hue = n.mix(n.math('MULTIPLY', n.noise(60, 3, co=n.add('NewGeometry').outputs['Position']), .5), hue, '#4a2c1a'); hue = n.mix(n.math('MULTIPLY', n.math('MAXIMUM', rib, n.ramp(near, .03, .10, .8, 0)), .6), hue, '#d9ad7c')      # dark blotches, as leaves rot; ribs over them
    n.bsdf(n.mix(n.math('MULTIPLY', n.add('NewGeometry').outputs['Backfacing'], .45), hue, back or '#a9bd84'), rough=n.math('ADD', gloss, n.math('MULTIPLY', r2, .15)), specular=.35)
    glow = n.add('BsdfTranslucent', {'Color': n.mix(.35, hue, '#c4d23a') if not spot and through > .3 else hue})
    m = n.add('MixShader', {'Fac': through}); n.nt.links.new(n.shader.outputs[0], m.inputs[1]); n.nt.links.new(glow.outputs[0], m.inputs[2]); n.nt.links.new(m.outputs[0], n.out.inputs['Surface'])
    n.mat['plain'] = _mean((color, 1.0)); return n.mat
