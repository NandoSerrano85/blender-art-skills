"""blender-textures: materials are wired correctly, downloaded sets are recognised whatever the site calls its files, unwraps and bakes
hold up - and material_check and uv_bake.report catch each texturing fault they claim to catch.
"""
import inspect, math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels
use('blender-modeling', 'blender-textures', 'blender-lighting-render')
import bpy
import numpy as np
import build as b, procedural as p, pbr, uv_bake as u, material_check as mc, studio as s
from nodes import Nodes

MATERIALS = [n for n, fn in inspect.getmembers(p, inspect.isfunction) if fn.__module__ == 'procedural' and not n.startswith('_')]

# what each site calls its files; the asset names are chosen to contain map words, which is where naive matching breaks
SITES = {
    'Poly Haven': {'rough_plaster_brick_diff_2k.jpg': 'color', 'rough_plaster_brick_nor_gl_2k.exr': 'normal', 'rough_plaster_brick_nor_dx_2k.exr': 'normal_dx',
                   'rough_plaster_brick_rough_2k.jpg': 'rough', 'rough_plaster_brick_arm_2k.jpg': 'arm', 'rough_plaster_brick_disp_2k.png': 'height',
                   'rough_plaster_brick_ao_2k.jpg': 'ao', 'rough_plaster_brick_metal_2k.jpg': 'metal'},
    'ambientCG': {'Metal032_2K-JPG_Color.jpg': 'color', 'Metal032_2K-JPG_NormalGL.jpg': 'normal', 'Metal032_2K-JPG_NormalDX.jpg': 'normal_dx',
                  'Metal032_2K-JPG_Roughness.jpg': 'rough', 'Metal032_2K-JPG_Metalness.jpg': 'metal', 'Metal032_2K-JPG_Displacement.jpg': 'height',
                  'Metal032_2K-JPG_AmbientOcclusion.jpg': 'ao', 'Metal032_2K-JPG_Opacity.jpg': 'alpha', 'Metal032_2K-JPG_Emission.jpg': 'emit', 'Metal032.png': None},
    'TextureCan': {'bumpy_road_0007_color_2k.jpg': 'color', 'bumpy_road_0007_normal_opengl_2k.png': 'normal', 'bumpy_road_0007_normal_directx_2k.png': 'normal_dx',
                   'bumpy_road_0007_roughness_2k.jpg': 'rough', 'bumpy_road_0007_height_2k.png': 'height', 'bumpy_road_0007_ao_2k.jpg': 'ao', 'bumpy_road_0007_metallic_2k.jpg': 'metal'},
    '3DTextures.me': {'Metal_Plate_047_basecolor.jpg': 'color', 'Metal_Plate_047_normal.jpg': 'normal', 'Metal_Plate_047_roughness.jpg': 'rough',
                      'Metal_Plate_047_height.png': 'height', 'Metal_Plate_047_ambientOcclusion.jpg': 'ao', 'Metal_Plate_047_metallic.jpg': 'metal', 'Metal_Plate_047_opacity.jpg': 'alpha'},
    'cgbookcase': {'Rough Wood 03_2K_Base_Color.png': 'color', 'Rough Wood 03_2K_Normal.png': 'normal', 'Rough Wood 03_2K_Roughness.png': 'rough', 'Rough Wood 03_2K_AO.png': 'ao', 'Rough Wood 03_2K_Height.png': 'height'},
    'a painting program': {'crate_BaseColor.png': 'color', 'crate_Normal.png': 'normal', 'crate_OcclusionRoughnessMetallic.png': 'orm', 'crate_Emissive.png': 'emit', 'crate_Height.png': 'height'},
    'FreePBR': {'rusty-metal_albedo.png': 'color', 'rusty-metal_normal-ogl.png': 'normal', 'rusty-metal_normal-dx.png': 'normal_dx', 'rusty-metal_metallic.png': 'metal', 'rusty-metal_roughness.png': 'rough', 'rusty-metal_ao.png': 'ao'},
    'scans with gloss': {'wall_2K_Albedo.jpg': 'color', 'wall_2K_Gloss.jpg': 'gloss', 'wall_2K_Normal.jpg': 'normal', 'wall_2K_Displacement.exr': 'height', 'wall_2K_AO.jpg': 'ao'},
    'bare names': {'color.png': 'color', 'normal.png': 'normal', 'roughness.png': 'rough', 'metallic.png': 'metal', 'oak.jpg': None, 'colour_chart.png': None, 'preview.jpg': None},
}


def picture(path, rgb=(.5, .5, .5), size=8):
    """A small flat picture on disk."""
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.pixels.foreach_set(np.tile(np.array([*rgb, 1], np.float32), size * size))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.filepath_raw, img.file_format = path, 'PNG'; img.save(); bpy.data.images.remove(img)
    return path


def texture_set(name, files):
    d = out(name); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    tone = {'color': (.6, .4, .3), 'normal': (.5, .5, 1), 'normal_dx': (.5, .5, 1), 'rough': (.5, .5, .5), 'metal': (0, 0, 0), 'ao': (.9, .9, .9), 'arm': (.9, .5, 0), 'orm': (.9, .5, 0), 'height': (.5, .5, .5)}
    for f in files: picture(os.path.join(d, f + '.png'), tone.get(pbr.kind(f + '.png'), (.5, .5, .5)))
    return d


def principled(mat): return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def source(sock):
    """The picture nodes that feed a socket, at any depth."""
    found = []
    for l in sock.links:
        n = l.from_node
        if n.type == 'TEX_IMAGE': found.append(n)
        else:
            for i in n.inputs:
                if i.name != 'Vector': found += source(i)
    return found


def plain(color=(.5, .5, .5, 1), metallic=0.0, rough=0.5):
    m = bpy.data.materials.new('plain')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    n = principled(m); n.inputs['Base Color'].default_value = color; n.inputs['Metallic'].default_value = metallic; n.inputs['Roughness'].default_value = rough
    return m


def image_node(mat, path, space, into=None):
    n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path); n.image.colorspace_settings.name = space
    if into: mat.node_tree.links.new(n.outputs['Color'], principled(mat).inputs[into])
    return n


def notes_of(mat, **kw): return mc.material_notes(mat, **kw)


# ------------------------------------------------------------------ procedural materials
@case('every procedural material is wired to the output and passes the checker')
def _():
    for name in MATERIALS:
        m = getattr(p, name)()
        expect(any(n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links for n in m.node_tree.nodes), f'{name}: nothing reaches the output')
        expect(not notes_of(m), f'{name}: {notes_of(m)}')
        for l in m.node_tree.links: expect(l.is_valid, f'{name}: a link from {l.from_node.name} to {l.to_node.name} is not valid')
    metric('procedural materials', len(MATERIALS), better='higher')


@case('procedural materials vary: roughness is driven by a pattern in all but glass and liquid, as the skill promises')
def _():
    even = []
    for name in MATERIALS:
        n = principled(getattr(p, name)())
        if not (n.inputs['Roughness'].links or n.inputs['Base Color'].links): even.append(name)
    expect(set(even) <= {'glass', 'liquid'}, f'these have one flat colour and one flat roughness: {even}')
    def pattern(node, seen=()):                             # is there a texture somewhere upstream of this node?
        return node.type.startswith('TEX_') or any(pattern(l.from_node, seen + (node,)) for i in node.inputs for l in i.links if l.from_node not in seen)

    def spread(sock):                                       # how far a pattern moves the roughness: the widest Map Range that feeds it and is itself fed by a texture
        widest = 0.0
        for l in sock.links:
            n = l.from_node
            if n.type == 'MAP_RANGE' and pattern(n): widest = max(widest, abs(n.inputs['To Max'].default_value - n.inputs['To Min'].default_value))
            elif n.type == 'MATH': widest = max([widest] + [spread(i) for i in n.inputs])
        return widest
    spreads = {name: spread(principled(getattr(p, name)()).inputs['Roughness']) for name in MATERIALS}
    plain_rough = sorted(name for name, s in spreads.items() if s < .08)
    # Clean glass and still liquid really are even. Every other material here stands for a used surface: a new one with one flat roughness fails.
    expect(plain_rough == ['glass', 'liquid'], f'only glass and liquid may have an even roughness; a pattern must move it by 0.08 or more. Even or nearly even: { {n: round(spreads[n], 3) for n in plain_rough} }')
    metric('procedural materials with a single even roughness', len(plain_rough), better='lower')
    metric('procedural materials: smallest roughness spread among those that vary', min(s for n, s in spreads.items() if n not in ('glass', 'liquid')), better='higher')


@case('hex colours arrive as the linear values Blender expects')
def _():
    m = Nodes('grey').bsdf('#808080'); c = principled(m).inputs['Base Color'].default_value
    near(c[0], 0.2158, 0.002, 'linear value of #808080')


@case('the materials render: no pink, none black, none burnt out', slow=True)
def _():
    balls = []
    for i, name in enumerate(MATERIALS):
        o = b.lathe('ball' + name, [(0, -.05)] + [(.05 * math.cos(a), .05 * math.sin(a)) for a in [-1.57 + 3.14 * k / 16 for k in range(1, 16)]] + [(0, .05)], segments=32, material=getattr(p, name)())
        o.location = ((i % 5) * .12, 0, (i // 5) * .12); balls.append(o)
    s.softbox(balls); s.camera(balls, azimuth=0, elevation=5, size=(500, 400), margin=1.05)
    path = out('materials.png'); s.render(path, 'draft', percent=100)
    a = pixels(path); rgb = a[..., :3]
    pink = float(((rgb[..., 0] > .9) & (rgb[..., 1] < .15) & (rgb[..., 2] > .9)).mean())
    expect(pink < .001, f'{pink:.1%} of the sheet is pink: a picture or a link is missing')
    lum = rgb @ np.array([.2126, .7152, .0722], np.float32)
    between(float(lum.mean()), .15, .9, 'mean brightness of the material sheet')
    metric('material sheet: brightness', float(lum.mean()))


# ------------------------------------------------------------------ downloaded sets
@case('map files are recognised by the end of their name, on every site')
def _():
    wrong = [(site, f, pbr.kind(f), want) for site, files in SITES.items() for f, want in files.items() if pbr.kind(f) != want]
    expect(not wrong, 'misread: ' + '; '.join(f'{site} {f} read as {got}, is {want}' for site, f, got, want in wrong))
    metric('file names recognised', sum(len(f) for f in SITES.values()), better='higher')


@case('an asset called metal, rough or bumpy still gets its colour map')
def _():
    for site in ('Poly Haven', 'ambientCG', 'TextureCan'):
        d = texture_set('names ' + site, [os.path.splitext(f)[0] for f in SITES[site]])
        maps = pbr.find_maps(d)
        expect('color' in maps and pbr.kind(maps['color']) == 'color', f'{site}: colour map not found, got {sorted(maps)}')
        expect(pbr.material(d, name='named ' + site) is not None, f'{site}: no material')


@case('a downloaded set becomes a correct material: colour spaces, normal map node, real scale')
def _():
    d = texture_set('set gl', ['oak_diff_2k', 'oak_nor_gl_2k', 'oak_rough_2k', 'oak_ao_2k', 'oak_disp_2k'])
    m = pbr.material(d, size=2.0); n = principled(m)
    for sock, data in (('Base Color', False), ('Roughness', True), ('Normal', True)):
        imgs = [t.image for t in source(n.inputs[sock]) if pbr.kind(t.image.filepath) != 'ao']
        expect(imgs, f'no picture feeds {sock}')
        for im in imgs: expect(im.colorspace_settings.is_data == data, f'{im.name} feeds {sock} as {im.colorspace_settings.name}')
    expect(n.inputs['Normal'].links[0].from_node.type == 'NORMAL_MAP', 'the normal map does not pass through a Normal Map node')
    scale = next(x for x in m.node_tree.nodes if x.type == 'MAPPING').inputs['Scale'].default_value
    near(scale[0], 0.5, 1e-6, 'mapping scale for size=2 m')
    expect(not notes_of(m), f'the checker objects to a material made by pbr.material: {notes_of(m)}')


@case('a DirectX normal map has its green channel turned over')
def _():
    d = texture_set('set dx', ['oak_diff_2k', 'oak_nor_dx_2k', 'oak_rough_2k'])
    m = pbr.material(d); n = principled(m)
    nm = n.inputs['Normal'].links[0].from_node
    expect(nm.type == 'NORMAL_MAP' and nm.inputs['Color'].links[0].from_node.type == 'COMBINE_COLOR', 'the DirectX map goes into the Normal Map node unflipped')
    expect(not notes_of(m), f'{notes_of(m)}')


@case('a packed occlusion-roughness-metal picture is taken apart by channel')
def _():
    d = texture_set('set arm', ['plate_diff_2k', 'plate_arm_2k', 'plate_nor_gl_2k'])
    m = pbr.material(d); n = principled(m)
    for sock, channel in (('Roughness', 1), ('Metallic', 2)):
        l = n.inputs[sock].links[0]
        expect(l.from_node.type == 'SEPARATE_COLOR' and list(l.from_node.outputs).index(l.from_socket) == channel, f'{sock} does not read channel {channel} of the packed picture')
        expect(source(n.inputs[sock])[0].image.colorspace_settings.is_data, 'the packed picture is read as colour')


@case('box_uv gives every object the same texture density')
def _():
    small = b.add('small', [(x * .2, y * .2, z * .2) for x, y, z in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    big = b.add('big', [(v.co.x * 9, v.co.y * 4, v.co.z * 2) for v in small.data.vertices], [tuple(q.vertices) for q in small.data.polygons])
    da, db = (pbr.texel_density(pbr.box_uv(o, 1.0), 1024) for o in (small, big))
    near(da, 1024, 2, 'pixels per metre on the small box'); near(db, 1024, 2, 'pixels per metre on the big box')


# ------------------------------------------------------------------ fault injection: materials
@case('fault: a roughness map read as colour is reported')
def _():
    d = texture_set('fault rough', ['wall_rough_2k']); m = plain()
    image_node(m, os.path.join(d, 'wall_rough_2k.png'), 'sRGB', 'Roughness')
    expect(flagged(notes_of(m), 'non-color'), 'a data map left as sRGB went unnoticed')


@case('fault: a data map with a name that says nothing is still reported, from where it is plugged in')
def _():
    m = plain(); image_node(m, picture(out('fault anon/texture_07.png')), 'sRGB', 'Metallic')
    expect(flagged(notes_of(m), 'non-color'), 'an sRGB picture feeding Metallic went unnoticed')


@case('fault: a colour map read as data is reported')
def _():
    d = texture_set('fault colour', ['wall_diff_2k']); m = plain()
    image_node(m, os.path.join(d, 'wall_diff_2k.png'), 'Non-Color', 'Base Color')
    expect(flagged(notes_of(m), 'srgb'), 'a colour map left as Non-Color went unnoticed')


@case('fault: a normal map plugged straight into Normal is reported')
def _():
    d = texture_set('fault direct', ['wall_nor_gl_2k']); m = plain()
    image_node(m, os.path.join(d, 'wall_nor_gl_2k.png'), 'Non-Color', 'Normal')
    expect(flagged(notes_of(m), 'straight into normal'), 'a normal map without a Normal Map node went unnoticed')


@case('fault: a normal map plugged into the colour is reported, by name and by its lilac look')
def _():
    d = texture_set('fault lilac', ['wall_nor_gl_2k']); m = plain()
    image_node(m, os.path.join(d, 'wall_nor_gl_2k.png'), 'sRGB', 'Base Color')
    expect(flagged(notes_of(m), 'lilac'), 'a normal map in Base Color went unnoticed')
    m2 = plain(); image_node(m2, picture(out('fault lilac/texture_12.png'), (.5, .5, 1)), 'sRGB', 'Base Color')
    expect(flagged(notes_of(m2), 'lilac'), 'a lilac picture with a plain name in Base Color went unnoticed')


@case('fault: a normal map read as colour is reported')
def _():
    d = texture_set('fault normal srgb', ['wall_nor_gl_2k']); m = plain()
    t = image_node(m, os.path.join(d, 'wall_nor_gl_2k.png'), 'sRGB'); nm = m.node_tree.nodes.new('ShaderNodeNormalMap')
    m.node_tree.links.new(t.outputs['Color'], nm.inputs['Color']); m.node_tree.links.new(nm.outputs[0], principled(m).inputs['Normal'])
    expect(flagged(notes_of(m), 'normal map', 'non-color'), 'an sRGB normal map went unnoticed')


@case('fault: a DirectX normal map used unflipped is reported')
def _():
    d = texture_set('fault dx', ['wall_nor_dx_2k']); m = plain()
    t = image_node(m, os.path.join(d, 'wall_nor_dx_2k.png'), 'Non-Color'); nm = m.node_tree.nodes.new('ShaderNodeNormalMap')
    m.node_tree.links.new(t.outputs['Color'], nm.inputs['Color']); m.node_tree.links.new(nm.outputs[0], principled(m).inputs['Normal'])
    expect(flagged(notes_of(m), 'directx'), 'an unflipped DirectX normal map went unnoticed')


@case('fault: a missing picture file is reported')
def _():
    m = plain(); n = m.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.new('gone.png', 4, 4); n.image.source = 'FILE'; n.image.filepath = '/nowhere/gone.png'
    m.node_tree.links.new(n.outputs['Color'], principled(m).inputs['Base Color'])
    expect(flagged(notes_of(m), 'pink'), 'a picture whose file is gone went unnoticed')
    m2 = plain(); n2 = m2.node_tree.nodes.new('ShaderNodeTexImage'); m2.node_tree.links.new(n2.outputs['Color'], principled(m2).inputs['Base Color'])
    expect(flagged(notes_of(m2), 'pink'), 'a picture node with no picture went unnoticed')


@case('fault: nothing connected to the output is reported')
def _():
    m = plain(); m.node_tree.links.clear()
    expect(flagged(notes_of(m), 'output'), 'an unconnected material went unnoticed')


@case('fault: a colour map that is nearly white or black, and a grey metal map, are reported')
def _():
    for tone, word in (((.99, .99, .99), 'brighter'), ((.02, .02, .02), 'darker')):
        m = plain(); image_node(m, picture(out('fault range/wall_diff_%s.png' % word, ), tone), 'sRGB', 'Base Color')
        expect(flagged(notes_of(m), word), f'a colour map that is {word} than anything real went unnoticed')
    m = plain(); image_node(m, picture(out('fault range/wall_metal.png'), (.5, .5, .5)), 'Non-Color', 'Metallic')
    expect(flagged(notes_of(m), 'metal map is grey'), 'a metal map of even grey went unnoticed')
    ok = plain(); image_node(ok, picture(out('fault range/ok_diff.png'), (.6, .4, .3)), 'sRGB', 'Base Color')
    expect(not notes_of(ok), f'an ordinary colour map was reported: {notes_of(ok)}')


@case('fault: a picture placed by box projection is reported for export')
def _():
    d = texture_set('fault box', ['oak_diff_2k', 'oak_rough_2k']); m = pbr.material(d, mapping='BOX')
    expect(not notes_of(m), f'{notes_of(m)}')
    expect(flagged(notes_of(m, export=True), 'box projection'), 'a box-mapped material bound for a game engine went unnoticed')


@case('the measured metals are bright enough to read as metal')
def _():
    for kind in p.METALS:
        notes = notes_of(p.metal('m ' + kind, kind))
        expect(not notes, f'{kind}: {notes}')
        c = [int(p.METALS[kind][i:i + 2], 16) for i in (1, 3, 5)]
        expect(max(c) >= 177, f'{kind} is {c}: darker than any measured metal')


@case('fault: half-metal, pure white, pure black and dark metal are reported')
def _():
    expect(flagged(notes_of(plain(metallic=.5)), 'metallic'), 'metallic 0.5 went unnoticed')
    expect(flagged(notes_of(plain((1, 1, 1, 1))), 'white'), 'pure white went unnoticed')
    expect(flagged(notes_of(plain((0, 0, 0, 1))), 'black'), 'pure black went unnoticed')
    expect(flagged(notes_of(plain((.02, .02, .02, 1), metallic=1)), 'metal', 'dark'), 'a nearly black metal went unnoticed')
    expect(not notes_of(plain((.5, .5, .5, 1))), 'a mid grey was reported')
    expect(not notes_of(plain((.9, .6, .3, 1), metallic=1)), 'a copper was reported')


@case('fault: a flat even surface is reported only when asked for strictness')
def _():
    expect(not notes_of(plain()), 'a plain material was reported without strict')
    expect(flagged(notes_of(plain(), strict=True), 'plastic'), 'a plain material went unnoticed with strict')


@case('fault: a picture placed by UVs on an object without UVs is reported')
def _():
    d = texture_set('fault uv', ['wall_diff_2k']); m = plain(); image_node(m, os.path.join(d, 'wall_diff_2k.png'), 'sRGB', 'Base Color')
    o = b.box('box', (1, 1, 1), material=m)
    expect(not o.data.uv_layers, 'the test box already has UVs')
    expect(any(flagged(r[1], 'uvs') for r in mc.check([o], quiet=True)), 'a UV-mapped picture on an object without UVs went unnoticed')
    pbr.box_uv(o)
    expect(not any(flagged(r[1], 'uvs') for r in mc.check([o], quiet=True)), 'still reported after the object got UVs')


@case('fault: procedural nodes are reported when the material is meant for export')
def _():
    m = p.wood()
    expect(not notes_of(m), 'wood is reported without export')
    expect(flagged(notes_of(m, export=True), 'bake'), 'a procedural material bound for a game engine went unnoticed')


# ------------------------------------------------------------------ unwrapping
@case('a hard object unwraps without stretch, overlap or faces outside the square')
def _():
    o = b.box('crate', (1, .6, .4), round=.03); b.bake(o)
    r = u.unwrap(o); rep = u.report(o, quiet=True)
    expect(not rep['notes'], f'{rep["notes"]}')
    between(rep['stretch'], 1, 1.5, 'stretch of a box'); between(rep['used'], .35, 1, 'share of the picture used')
    metric('unwrap box: stretch', rep['stretch'], better='lower'); metric('unwrap box: picture used', rep['used'], better='higher')


@case('unwrap applies an unapplied scale first')
def _():
    o = b.box('plank', (1, 1, 1), round=0); o.scale = (4, 1, .2)
    u.unwrap(o)
    expect(tuple(round(x, 6) for x in o.scale) == (1, 1, 1), 'the scale is still on the object')
    near(o.dimensions.x, 4, 1e-4, 'length after applying the scale')
    between(u.report(o, quiet=True)['stretch'], 1, 1.3, 'stretch of a scaled plank')


@case('fault: no UV layer is reported')
def _():
    expect(flagged(u.report(b.box('bare', (1, 1, 1)), quiet=True)['notes'], 'no uv'), 'an object without UVs went unnoticed')


@case('fault: overlapping UVs are reported')
def _():
    o = b.box('stacked', (1, 1, 1), round=0); uv = o.data.uv_layers.new(name='UVMap')
    for poly in o.data.polygons:
        for li, c in zip(poly.loop_indices, ((.1, .1), (.9, .1), (.9, .9), (.1, .9))): uv.data[li].uv = c
    r = u.report(o, quiet=True)
    expect(flagged(r['notes'], 'more than one face'), f'six faces on one square went unnoticed: {r}')


@case('fault: UVs outside the square are reported')
def _():
    o = b.box('wide', (1, 1, 1), round=0); pbr.box_uv(o, .25)
    expect(flagged(u.report(o, quiet=True)['notes'], '0 to 1'), 'UVs four tiles wide went unnoticed')


@case('fault: a stretched unwrap is reported')
def _():
    o = b.box('long', (1, 1, 1), round=0); u.unwrap(o)
    uv = o.data.uv_layers.active.data
    for li in o.data.polygons[0].loop_indices: uv[li].uv = (uv[li].uv[0] * .1, uv[li].uv[1] * .1)
    expect(flagged(u.report(o, quiet=True)['notes'], 'density'), 'a face squeezed to a tenth went unnoticed')


@case('fault: an unwrap squashed evenly in one direction is reported')
def _():
    o = b.box('squashed', (1, 1, 1), round=0); u.unwrap(o); uv = o.data.uv_layers.active.data
    for l in uv: l.uv = (l.uv[0] * .25, l.uv[1])
    r = u.report(o, quiet=True)
    near(r['squash'], 4, .2, 'squash of a 4 to 1 squeeze'); expect(flagged(r['notes'], 'squashed'), 'a 4 to 1 squeeze went unnoticed')
    expect(u.stretch(o) > 3, 'stretch() still calls a 4 to 1 squeeze perfect')


@case('texture density counts the object\'s scale')
def _():
    v, f = [(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [(0, 1, 2, 3)]
    o = b.add('plane', v, f); uv = o.data.uv_layers.new(name='UVMap')
    for li, c in zip(o.data.polygons[0].loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[li].uv = c
    near(pbr.texel_density(o, 1024), 1024, 1, 'pixels per metre on a 1 m plane')
    o.scale = (4, 4, 1); bpy.context.view_layer.update()
    near(pbr.texel_density(o, 1024), 256, 1, 'pixels per metre once the plane is scaled to 4 m')


@case('fault: a face collapsed to a point in the unwrap is reported')
def _():
    o = b.box('point', (1, 1, 1), round=0); u.unwrap(o); uv = o.data.uv_layers.active.data
    for li in o.data.polygons[0].loop_indices: uv[li].uv = (.5, .5)
    expect(flagged(u.report(o, quiet=True)['notes'], 'no area'), 'a face with no area in the unwrap went unnoticed')


# ------------------------------------------------------------------ baking
@case('a bake from a detailed model gives a level normal map and a lit-free colour map', slow=True)
def _():
    hi = b.box('hi', (1, 1, 1), round=.08, material=p.stone('st')); b.subdivide(hi, 3, 3); b.bake(hi); b.roughen(hi, .03, 6)
    lo = b.box('lo', (1.02, 1.02, 1.02), round=.08); b.bake(lo)
    u.unwrap(lo); files = u.bake_set(lo, hi, out('bake/crate'), 256)
    for k in ('color', 'normal', 'roughness', 'ao'): expect(os.path.exists(files[k]) and os.path.getsize(files[k]) > 500, f'{k} map was not written')
    n = pixels(files['normal'])[..., :3].reshape(-1, 3).mean(0); c = pixels(files['color'])[..., :3].reshape(-1, 3).mean(0)
    near(n[0], .5, .03, 'normal map red'); near(n[1], .5, .03, 'normal map green'); expect(n[2] > .9, f'normal map blue is {n[2]:.2f}: the surface does not face outward')
    between(float(c.mean()), .1, .7, 'colour map brightness')
    empty = float((pixels(files['color'])[..., :3].max(-1) < .01).mean())
    expect(empty < .5, f'{empty:.0%} of the colour map is black: the bake missed the detailed model')
    baked = lo.data.materials[0]; rows = mc.check([lo], quiet=True, export=True)
    expect(not any(r[1] for r in rows), f'the baked material is not ready for export: {rows}')
    expect(principled(baked).inputs['Normal'].links[0].from_node.type == 'NORMAL_MAP', 'the baked normal map has no Normal Map node')
    img = bpy.data.images.load(files['normal']); expect(img.is_float or img.depth >= 48, f'the normal map has {img.depth} bits a pixel: 8 a channel shows as steps'); bpy.data.images.remove(img)
    metric('bake: normal map blue', float(n[2]), better='higher'); metric('bake: black share of the colour map', empty, better='lower')


@case('an object bakes its own procedural material, and a metal keeps its colour and its metal map', slow=True)
def _():
    o = b.lathe('own', [(0, 0), (.1, 0), (.1, .2), (0, .2)], material=p.metal('mm'))
    files = u.bake_set(o, None, out('bake/own'), 128, maps=('color', 'roughness'))
    c = pixels(files['color'])[..., :3]
    expect(float(c.max(-1).mean()) > .2, 'the colour of a metal baked black')
    expect('metallic' in files, 'no metallic map was baked for a metal')
    covered = pixels(files['metallic'])[..., 0]; expect(float((covered > .9).mean()) > .3, f'the metallic map is not white where the metal is ({float((covered > .9).mean()):.0%})')
    n = principled(o.data.materials[0])
    expect(n.inputs['Metallic'].links, 'the baked material lost its metal')
    expect(not any(x.type == 'EMISSION' for m in bpy.data.materials if m.node_tree for x in m.node_tree.nodes), 'the bake left its helper node behind')
    orm = u.pack_orm(files); px = pixels(orm)
    expect(os.path.exists(orm) and float((px[..., 2] > .9).mean()) > .3, 'the packed picture does not carry metal in blue')


@case('a plain object bakes no metallic map', slow=True)
def _():
    o = b.lathe('plain', [(0, 0), (.1, 0), (.1, .2), (0, .2)], material=p.plastic())
    files = u.bake_set(o, None, out('bake/plain'), 64, maps=('color',))
    expect('metallic' not in files, 'a metallic map was baked for plastic')


main()
