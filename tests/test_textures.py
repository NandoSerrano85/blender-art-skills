"""blender-textures: materials are wired correctly, downloaded sets are recognised whatever the site calls its files, unwraps and bakes
hold up - and material_check and uv_bake.report catch each texturing fault they claim to catch.
"""
SECONDS = 220
import contextlib, inspect, io, math, os, random, time
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels
use('blender-modeling', 'blender-textures', 'blender-lighting-render')
import bpy
import bmesh
import numpy as np
import build as b, channels, procedural as p, pbr, uv_bake as u, material_check as mc, studio as s
from mathutils import Euler, Vector
from nodes import Nodes

MATERIALS = [n for n, fn in inspect.getmembers(p, inspect.isfunction) if fn.__module__ == 'procedural' and not n.startswith('_') and n not in ('age', 'portable_sheen')]      # these two work on materials made before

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


# ------------------------------------------------------------------ a model made of many small parts
def small_parts(n=2000, seed=1):
    """n bent strips of one to four quads, each of its own size and turned its own way, in a block: what a generated or a much reduced
    model looks like to an unwrap."""
    r = random.Random(seed); V, F, of = [], [], []; side = math.ceil(n ** (1 / 3))
    for i in range(n):
        c = Vector((i % side, i // side % side, i // side // side)) * .1; s = r.uniform(.008, .04)
        q = Euler((r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6))).to_matrix(); k = r.randint(1, 4); at = len(V)
        for j in range(k + 1):
            for y in (0, 1): V.append(tuple(c + q @ Vector((math.sin(j * .25) * s * 2, y * s * r.uniform(.8, 1.2), (1 - math.cos(j * .25)) * s * 2))))
        F += [(at + 2 * j, at + 2 * j + 2, at + 2 * j + 3, at + 2 * j + 1) for j in range(k)]; of += [i] * k
    o = b.add('parts', V, F); o['part of face'] = of
    return o


def crumpled(n=100, noise=.12, seed=1):
    """A ball of triangles with every point moved in or out: one skin that an unwrap by angle tears into thousands of scraps."""
    r = random.Random(seed); rows = n // 2; V, F = [(0, 0, 1)], []
    for j in range(1, rows):
        for i in range(n):
            t, q, k = math.pi * j / rows, math.tau * i / n, 1 + r.uniform(-noise, noise); V.append((k * math.sin(t) * math.cos(q), k * math.sin(t) * math.sin(q), k * math.cos(t)))
    V.append((0, 0, -1)); at = lambda j, i: 1 + (j - 1) * n + i % n
    for i in range(n): F += [(0, at(1, i), at(1, i + 1)), (len(V) - 1, at(rows - 1, i + 1), at(rows - 1, i))]
    for j in range(1, rows - 1):
        for i in range(n): F += [(at(j, i), at(j + 1, i), at(j + 1, i + 1)), (at(j, i), at(j + 1, i + 1), at(j, i + 1))]
    return b.add('crumpled', V, F)


def loose_uv(o, each=.9):
    """Every face an island of its own, on a square grid: its shape seen from above, shrunk into its cell."""
    lay = (o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap')).data; n = math.ceil(len(o.data.polygons) ** .5)
    big = max(max(f.area for f in o.data.polygons) ** .5, 1e-9) * 2
    for f in o.data.polygons:
        x, y = f.index % n, f.index // n
        for li in f.loop_indices:
            d = o.data.vertices[o.data.loops[li].vertex_index].co - f.center
            lay[li].uv = ((x + .5 + d.x / big * each) / n, (y + .5 + d.y / big * each) / n)


def uvs(o):
    a = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers.active.data.foreach_get('uv', a); return a


def said(call):
    """What a call prints."""
    import contextlib, io
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        try: call()
        except Stopped: pass
    return text.getvalue()


class Stopped(Exception): pass


def stop(*a, **k): raise Stopped


def closer(o, share, size=2048):
    """Does any island lie nearer to another than this share of the picture?"""
    return bool(u._near([o], size, share * size / .95))


@case('2,000 small parts use at least 30 % of the picture, and their tiny islands do not lie on each other')
def _():
    o = small_parts(); o.scale = (3, 3, 3); o.rotation_euler = (.4, .7, .2); t = time.time(); u.unwrap(o); t = time.time() - t
    r = u.report(o, quiet=True, bake=True, size=1024)
    expect(r["used"] >= .45, f'only {r["used"]:.1%} of the picture is used'); expect(r["islands"] >= 2000 and r['small'] >= 2000, f'{r["islands"]} islands, {r["small"]} small')
    expect(not [n for n in r['notes'] if n.severity != 'note'], f'{r["notes"]}'); between(r['squash'], 1, 1.6, 'squash')
    metric('unwrap 2,000 parts: picture used', r['used'], better='higher'); metric('unwrap 2,000 parts: islands', r['islands'], better='lower'); metric('unwrap 2,000 parts: islands under ten faces', r['small'], better='lower'); metric('unwrap 2,000 parts: seconds', t, unit='s')
    u.unwrap(o); expect(not closer(o, .004), 'less space between 2,000 islands than their number asks for')


@case('a margin that is given is the space round every island, and one worked out is never under two pixels at the baked size')
def _():
    o = small_parts(); u.unwrap(o, margin=.008); r = u.report(o, quiet=True)
    expect(r['used'] < .15, f'.008 round 2,000 islands still leaves {r["used"]:.0%}: the margin asked for was not used')
    expect(any(n.severity == 'should fix' and 'picture is used' in n and 'under ten faces' in n for n in r['notes']), f'{r["notes"]}')
    for margin in (.001, .0025):
        u.unwrap(o, margin=margin); expect(not closer(o, 1.8 * margin) and closer(o, 2.2 * margin), f'with margin={margin} the nearest islands are not {2 * margin} apart')
    q = b.add('squares', [(x + 2 * i, y, 0) for i in range(4) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))], [tuple(range(4 * i, 4 * i + 4)) for i in range(4)])
    u.unwrap(q, margin=.01); expect(not closer(q, .018) and closer(q, .022), 'with margin=.01 four squares are not .02 apart')
    for size in (512, 1024, 2048):
        u.unwrap(o, size=size)
        expect(not closer(o, 3.9 / size, size), f'islands are under four pixels apart at {size}: less than two pixels of margin round each')


@case('a simple crate comes out of unwrap as Smart UV Project alone makes it')
def _():
    o = b.box('crate', (1, .6, .4), round=.03); b.bake(o); u.unwrap(o); got = uvs(o)
    u._only(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.008); bpy.ops.object.mode_set(mode='OBJECT')
    expect(float(np.abs(uvs(o) - got).max()) < 1e-6, 'the unwrap of a crate changed')
    c = b.box('cube', (1, 1, 1), round=0); u.unwrap(c); expect(u.report(c, quiet=True)['islands'] == 6, 'a cube has six sides, and they do not join round a corner')


@case('a picture of another shape on the model does not squash the unwrap')
def _():
    img = bpy.data.images.new('wide', 2048, 1024)
    for name, make in (('crate', lambda: b.box('crate', (1, .6, .4), round=.03)), ('parts', small_parts)):
        o = make(); b.bake(o); u.unwrap(o); bare = uvs(o)
        o = make(); b.bake(o); m = _flat(name + ' wide', (1, 1, 1)); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.links.new(t.outputs[0], principled(m).inputs['Base Color']); m.node_tree.nodes.active = t
        o.data.materials.append(m); u.unwrap(o); r = u.report(o, quiet=True, bake=True, size=1024)
        expect(r['squash'] < 1.6, f'{name}: squares are squashed {r["squash"]:.1f} to 1'); expect(np.abs(uvs(o) - bare).max() < 1e-6, f'{name}: the picture changed the unwrap')
        expect([s.material for s in o.material_slots] == [m], f'{name}: the material did not come back')
        u.unwrap_together([o]); r = u.report(o, quiet=True)
        expect(r['squash'] < 1.6, f'{name}, unwrapped as a part of a hero: squashed {r["squash"]:.1f} to 1'); expect([s.material for s in o.material_slots] == [m], f'{name}: the material did not come back')


@case('tiny islands join a neighbour where that costs little stretch')
def _():
    o = crumpled(); join = u._join; u._join = lambda *a: 0
    try: u.unwrap(o); was = u.report(o, quiet=True)
    finally: u._join = join
    u.unwrap(o); r = u.report(o, quiet=True)
    expect(r['small'] < was['small'] - 300, f'{was["small"]} scraps became {r["small"]}'); expect(r['collapsed'] == 0, f'{r["collapsed"]} faces collapsed')
    expect(r['squash'] <= max(was['squash'], 1.5) + .02 and r['stretch'] <= was['stretch'] + .05, f'squash {was["squash"]:.2f} to {r["squash"]:.2f}, density {was["stretch"]:.2f} to {r["stretch"]:.2f}')
    expect(r['overlap'] <= was['overlap'] + .002, f'overlap {was["overlap"]:.4f} to {r["overlap"]:.4f}')
    expect(r['used'] >= .30, f'only {r["used"]:.0%} used')
    metric('unwrap crumpled: picture used', r['used'], better='higher'); metric('unwrap crumpled: islands', r['islands'], better='lower'); metric('unwrap crumpled: islands under ten faces', r['small'], better='lower')
    metric('unwrap crumpled: squash before joining', was['squash']); metric('unwrap crumpled: squash', r['squash'], better='lower')


@case('islands join on a flat sheet, and not round a corner, across a seam or a sharp edge, over each other or where faces are hidden')
def _():
    sheet = lambda name: b.add(name, [(x * .1, y * .1, 0) for y in range(5) for x in range(5)], [(j * 5 + i, j * 5 + i + 1, j * 5 + i + 6, j * 5 + i + 5) for j in range(4) for i in range(4)])
    def joined(o):
        k = u._join(o); u._pack(o, .01); return k
    o = sheet('flat'); loose_uv(o); joined(o); r = u.report(o, quiet=True)
    expect(r['islands'] == 1 and r['stretch'] < 1.01 and r['squash'] < 1.01 and r['overlap'] < .01, f'{r}')
    for name, mark in (('seam', 'use_seam'), ('sharp', 'use_edge_sharp')):
        o = sheet(name); loose_uv(o)
        for e in o.data.edges:
            if all(abs(o.data.vertices[i].co.x - .2) < 1e-6 for i in e.vertices): setattr(e, mark, True)
        joined(o); expect(u.report(o, quiet=True)['islands'] == 2, f'the {name} was joined over')
    o = sheet('hidden'); loose_uv(o); o.data.polygons[0].hide = True; was = uvs(o)[:8].copy(); u._join(o)
    expect(np.array_equal(uvs(o)[:8], was) and u._islands(o)[1] == 2, 'a hidden face was laid out anew')
    o = b.box('corner', (1, 1, 1), round=0); loose_uv(o); expect(u._join(o) == 0, 'faces of a cube were folded flat')
    V, F, n = [], [], 14                                    # a ramp of one and a half turns: every face nearly level, and the top turn over the bottom one
    for i in range(n + 1):
        a = i / n * 3 * math.pi
        V += [(math.cos(a) * s, math.sin(a) * s, i * .004) for s in (1, 1.5)]
    o = b.add('ramp', V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]); loose_uv(o); joined(o); r = u.report(o, quiet=True)
    expect(r['islands'] > 1 and r['overlap'] < .01, f'the ramp was laid over itself: {r["islands"]} islands, overlap {r["overlap"]:.1%}')


@case('fault: a margin under two pixels at the baked size is reported, and islands that share on purpose are not')
def _():
    o = b.add('two', [(x, y, 0) for x in (0, 1, 2) for y in (0, 1)] + [(x, y, 1) for x in (0, 1) for y in (0, 1)], [(0, 2, 3, 1), (6, 8, 9, 7)]); lay = o.data.uv_layers.new(name='UVMap').data
    def put(gap_):
        for f, x0 in zip(o.data.polygons, (.05, .45 + gap_)):
            for li, (x, y) in zip(f.loop_indices, ((0, 0), (.4, 0), (.4, .4), (0, .4))): lay[li].uv = (x0 + x, .05 + y)
    said_of = lambda size=1024: [(n.severity, str(n)) for n in u.report(o, quiet=True, size=size)['notes'] if 'pixels apart' in n or 'margin under' in n]
    put(1.5 / 1024); got = said_of()
    expect(len(got) == 1 and got[0][0] == 'should fix' and 'under two pixels apart' in got[0][1] and '1024' in got[0][1], f'one and a half pixels apart went unnoticed: {got}')
    expect(not said_of(None), 'no size was given, so nothing can be said of pixels')
    got = [str(n) for n in u._crowded([o], 1024, shared=True) if 'apart' in n]; expect(got and 'unwrap' not in got[0].lower(), f'a part of a hero cannot be unwrapped by itself: {got}')
    put(3 / 1024); got = said_of(); expect(len(got) == 1 and got[0][0] == 'note' and '2 of 2 islands have a margin under two pixels' in got[0][1], f'three pixels apart is a note, not a fault to fix: {got}')
    put(5 / 1024); expect(not said_of(), 'five pixels apart is enough')
    got = said_of(256); expect(got and got[0][0] == 'should fix', f'and just over one pixel at 256 is a should fix: {got}')
    put(-.4); expect(not said_of(), 'two faces on the same spot are an overlap, and are reported as that')


@case('fault: under 15 % of the picture used is a should fix with the number of islands, except on a part of a hero asset')
def _():
    o = small_parts(200); loose_uv(o, .2); r = u.report(o, quiet=True)
    expect(r['islands'] == len(o.data.polygons) == r['small'], f'{r["islands"]} islands of {len(o.data.polygons)} faces')
    expect(any(n.severity == 'should fix' and f'{r["islands"]} islands' in n for n in r['notes']), f'{r["used"]:.1%}: {r["notes"]}')
    o['hero files'] = 'shared'; expect(not flagged(u.report(o, quiet=True)['notes'], 'picture is used', 'islands'), 'a part of a hero uses its share of the pictures and no more')


@case('bake_set and bake_hero_asset say that the picture is nearly empty before they bake')
def _():
    o = b.box('thin', (1, 1, 1), round=0, material=p.plastic()); loose_uv(o, .2); shot = u._shot; u._shot = stop
    try: text = said(lambda: u.bake_set(o, None, out('bake/empty'), 512, maps=('color',)))
    finally: u._shot = shot
    expect('SHOULD FIX' in text and 'picture is used' in text, f'nothing was said before the bake: {text!r}')
    parts = [b.box('crate', (1, 1, 1), round=.05, material=p.plastic())]; b.bake(parts[0]); together, pictures = u.unwrap_together, u._pictures
    gaps = []
    def shrunk(lows, **how):
        gaps.append(how.get('gap', 1 / 128)); together(lows, **how)
        for l in lows:
            for x in l.data.uv_layers.active.data: x.uv = (x.uv[0] * .2, x.uv[1] * .2)
    u.unwrap_together, u._pictures = shrunk, stop
    try: text = said(lambda: u.bake_hero_asset(parts, out('bake/empty_hero'), faces=300, size=256))
    finally: u.unwrap_together, u._pictures = together, pictures
    expect('SHOULD FIX' in text and 'picture is used' in text, f'nothing was said before the bake: {text!r}')
    expect(gaps[0] >= 2 / 256, f'a hero baked at 256 got parts {gaps[0] * 256:.1f} pixels apart')


def raised(call):
    try: call()
    except ValueError as e: return str(e)
    return ''


def cylinder(sides=32):
    at = [(math.cos(math.tau * i / sides) * .4, math.sin(math.tau * i / sides) * .4) for i in range(sides)]
    F = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
    return b.add('cylinder', [(x, y, z) for z in (0, 1) for x, y in at], F + [tuple(range(sides))[::-1], tuple(range(sides, 2 * sides))])


def cone(sides=32):
    at = [(math.cos(math.tau * i / sides), math.sin(math.tau * i / sides), 0) for i in range(sides)]
    return b.add('cone', at + [(0, 0, 2)], [(i, (i + 1) % sides, sides) for i in range(sides)] + [tuple(range(sides))[::-1]])


def posts(n=40):
    V, F = [], []
    for i in range(n):
        o = len(V); x, y = i % 8 * .2, i // 8 * .2
        V += [(x + dx, y + dy, z) for z in (0, 2) for dx, dy in ((0, 0), (.05, 0), (.05, .03), (0, .03))]
        F += [tuple(o + k for k in f) for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
    return b.add('posts', V, F)


def smart(o):
    """The unwrap as Smart UV Project alone makes it: the share of the picture it uses."""
    o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap'); u._only(o)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.008); bpy.ops.object.mode_set(mode='OBJECT')
    return u._uv_area(o)


def rects(n):
    """n flat rectangles of different sizes side by side: n islands exactly."""
    r = random.Random(5); side = math.ceil(n ** .5); V, F = [], []
    for i in range(n):
        x, y, w, h = i % side * 2, i // side * 2, r.uniform(.3, 1.5), r.uniform(.2, 1.5)
        F.append(tuple(range(len(V), len(V) + 4))); V += [(x, y, 0), (x + w, y, 0), (x + w, y + h, 0), (x, y + h, 0)]
    return b.add('rects', V, F)


def boxes(name, specs):
    V, F = [], []
    for (sx, sy, sz), (x, y, z) in specs:
        at = len(V); V += [(x + i * sx / 2, y + j * sy / 2, z + k * sz / 2) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        F += [tuple(at + q for q in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    return b.add(name, V, F)


def lidded(): return boxes('lid', [((2, 1.4, .8), (0, 0, 0)), ((2.04, 1.44, .1), (0, 0, .5))])
def book(): return boxes('book', [((1.4, 2, .06), (0, 0, .17)), ((1.4, 2, .06), (0, 0, -.17)), ((.08, 2, .4), (-.74, 0, 0)), ((1.3, 1.9, .28), (0, 0, 0))])


@case('from 1 to 400 islands, no size and no margin takes long, and little of the picture is lost against Smart UV Project')
def _():
    makers = [(f'{n} rectangles', lambda n=n: rects(n)) for n in (1, 2, 5, 9, 12, 20, 40, 100, 400)] + [('box with a lid', lidded), ('book', book), ('cylinder', cylinder), ('cone', cone)]
    for name, make in makers:
        o = make(); first = smart(o); had = {size: not u._near([o], size) for size in (256, 1024)}
        for margin in (None, .008):
            for size in (256, 1024):
                o = make(); t = time.time(); u.unwrap(o, margin=margin, size=size); t = time.time() - t; used = u._uv_area(o); what = f'{name}, margin={margin}, size={size}'
                expect(t < 5, f'{what}: {t:.0f} s')
                least = first * (.999 if margin is None and had[size] else .85)      # where the islands lay nearer than they may, the space costs a little
                expect(used >= least, f'{what}: {used:.1%} of the picture used, where Smart UV Project has {first:.1%}')


@case('merge bakes a prop of a few large parts without a long wait', slow=True)
def _():
    for name, make in (('lid', lidded), ('book', book)):
        o = make()
        for c in ((1, 0, 0), (0, 1, 0)): o.data.materials.append(_flat(f'{name} {c}', c))
        for f in o.data.polygons: f.material_index = f.index % 2
        t = time.time(); mc.merge([o], bake=out(f'bake/merge_{name}'), size=1024, maps=('color',), quiet=True); t = time.time() - t
        expect('atlas' in o.data.uv_layers and t < 12, f'{name}: {t:.0f} s')


@case('a margin that is asked for is the margin on a plain prop, and where only space is missing it is two pixels and no more')
def _():
    for make in (lambda: b.box('cube', (1, 1, 1), round=0), cylinder, cone, book):
        o = make(); u.unwrap(o, margin=.004); expect(not closer(o, .0076) and closer(o, .0095), f'{o.name}: margin=.004 did not leave .008 between the islands')
    o = lidded(); u.unwrap(o, size=512); expect(not closer(o, 3.9 / 512, 512) and closer(o, 5 / 512, 512), 'more than the two pixels of margin that were missing')
    o = cone(); u.unwrap(o, margin=.008); expect(u._uv_area(o) > .44, f'{u._uv_area(o):.1%}: only one way of laying the boxes was tried')
    o = cylinder(); u.unwrap(o, margin=.008); expect(u._uv_area(o) > .7, f'{u._uv_area(o):.1%} of the picture used by a cylinder: only one way of laying the boxes was tried')


@case('a second layout that uses less of the picture than the first is not kept')
def _():
    o = posts(); o.scale = (2, 2, 2); first = smart(o)
    expect(first < u.ENOUGH, f'the fixture uses {first:.0%}: it does not get as far as a second layout'); u.unwrap(o)
    expect(u._uv_area(o) >= first * .999, f'{u._uv_area(o):.1%} used, where the first layout had {first:.1%}')


@case('scraps join in a model that is under half used with a hundred of them, or under 35 % used with any')
def _():
    def calls(o):
        got, join = [], u._join; u._join = lambda *a: got.append(1) or join(*a)
        try: u.unwrap(o)
        finally: u._join = join
        return len(got)
    o = crumpled(40, .06); expect(calls(o) == 1, f'under two hundred scraps in a picture used {u._uv_area(o):.0%} were left as they were')
    o = crumpled(60, .03); expect(calls(o) == 1, f'about 300 scraps in a picture used {u._uv_area(o):.0%} were left as they were')
    o = crumpled(20, .2)                                     # with a long thin blade, which leaves most of the picture empty: under a hundred scraps
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.new([bm.verts.new(v) for v in ((3, 0, 0), (3.05, 0, 0), (3.05, 0, 5), (3, 0, 5))]); bm.to_mesh(o.data); bm.free()
    expect(calls(o) == 1, f'under 35 % used and the scraps were not looked at')


@case('a joined island has a rim of some hundreds of edges at most, one rim, and a direction')
def _():
    strip = b.add('strip', [(i * .01, y, 0) for i in range(1001) for y in (0, .01)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(1000)]); loose_uv(strip)
    t = time.time(); u._join(strip); t = time.time() - t
    expect(u._islands(strip)[1] >= 3 and t < 15, f'{u._islands(strip)[1]} islands in {t:.0f} s')
    ring = b.add('ring', [(x, y, 0) for y in range(4) for x in range(4)], [(j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4) for j in range(3) for i in range(3) if (i, j) != (1, 1)])
    loose_uv(ring); u._join(ring); expect(u._islands(ring)[1] >= 2, 'a ring became one island, with a rim inside and a rim outside')
    folded = b.add('folded', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3), (1, 0, 5, 4)]); loose_uv(folded)
    expect(u._join(folded) == 0 and np.isfinite(uvs(folded)).all(), 'two faces folded onto each other were joined')


@case('an unwrap along seams keeps its islands as the seams cut them')
def _():
    o = crumpled(40); join = u._join; u._join = stop
    try:
        for how in ({}, {'margin': .004}): u.unwrap(o, seams=True, **how)
    except Stopped: expect(False, 'scraps were joined in an unwrap along seams')
    finally: u._join = join


@case('the margin has no room left for the islands when there are thousands in a small picture, so it gives way to their size')
def _():
    o = small_parts(); u.unwrap(o, size=256); expect(u._uv_area(o) > .30, f'only {u._uv_area(o):.0%} used')
    got = [str(n) for n in u.report(o, quiet=True, size=256)['notes'] if 'margin under' in n or 'pixels apart' in n]
    expect(got and 'join loose parts' in got[0] and 'unwrap it with' not in got[0].lower(), f'{got}')
    got = [str(n) for n in u._crowded([o], 256, shared=True)]
    expect(got and not any('unwrap(' in n for n in got), f'a part of a hero cannot be unwrapped by itself: {got}')
    u.unwrap(o, margin=.008); got = [str(n) for n in u.report(o, quiet=True)['notes'] if 'picture is used' in n]
    expect(got and not any('smaller margin' in n for n in got), f'{got}')


@case('a margin or a size that cannot be is refused')
def _():
    o = b.box('cube', (1, 1, 1), round=0)
    for how in ({'margin': .2}, {'margin': -.1}, {'size': 0}, {'size': None}):
        said_ = raised(lambda: u.unwrap(o, **how)); expect(next(iter(how)) in said_, f'{how}: {said_!r}')


@case('fault: a tenth of the picture is too little, and a sixth is not a thing to fix')
def _():
    o = b.box('cube', (1, 1, 1), round=0); u.unwrap(o); first = uvs(o)
    for k, want in ((.4, True), (.52, False)):
        o.data.uv_layers.active.data.foreach_set('uv', first * k); got = [n for n in u.report(o, quiet=True)['notes'] if n.severity == 'should fix' and 'picture is used' in n]
        expect(bool(got) == want, f'{u._uv_area(o):.1%} used: {got}')


@case('bake_set unwraps and checks for the size it is about to bake')
def _():
    o = b.box('bare', (1, 1, 1), round=0, material=p.plastic()); sizes, unwrap_, shot = [], u.unwrap, u._shot
    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])
    u.unwrap = lambda obj, **how: sizes.append(how.get('size')) or unwrap_(obj, **how); u._shot = stop
    try: said(lambda: u.bake_set(o, None, out('bake/sized'), 128, maps=('color',)))
    finally: u.unwrap, u._shot = unwrap_, shot
    expect(sizes == [128], f'unwrapped for {sizes}')
    def two(shift):
        lay = o.data.uv_layers.active.data
        for f in o.data.polygons:
            for li, (x, y) in zip(f.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))): lay[li].uv = (.02 + f.index % 3 * (.3 + 1 / 256) + x * .3 + shift, .02 + f.index // 3 * .34 + y * .3)
    u._shot = stop
    try:
        two(0); text = said(lambda: u.bake_set(o, None, out('bake/sized'), 256, maps=('color',)))
        two(.5); outside = said(lambda: u.bake_set(o, None, out('bake/sized'), 256, maps=('color',)))
    finally: u._shot = shot
    expect('under two pixels apart' in text, f'islands one pixel apart at 256 and nothing was said: {text!r}')
    expect('apart' not in outside, f'an unwrap that leaves the picture was measured as if it did not: {outside!r}')


@case('what bake_hero_asset found before the bake is in its notes, once', slow=True)
def _():
    parts = [b.box('crate', (1, 1, 1), round=.05, material=p.plastic())]; b.bake(parts[0]); together = u.unwrap_together
    def shrunk(lows, **how):
        together(lows, **how)
        for l in lows:
            for x in l.data.uv_layers.active.data: x.uv = (x.uv[0] * .2, x.uv[1] * .2)
    u.unwrap_together = shrunk
    try: notes = u.bake_hero_asset(parts, out('hero/shrunk'), faces=300, size=128, ao_samples=1, quiet=True)['notes']
    finally: u.unwrap_together = together
    got = [(getattr(n, 'severity', None), str(n)) for n in notes if 'picture is used' in str(n) or 'pictures is used' in str(n)]
    expect(len(got) == 1 and got[0][0] == 'should fix', f'{got or notes}')


@case('long thin shapes that leave the picture empty are a note, and islands that were laid out small a should fix')
def _():
    said_of = lambda o: [(n.severity, str(n)) for n in u.report(o, quiet=True)['notes'] if 'picture is used' in n]
    pole = b.add('pole', [(0, 0, 0), (.06, 0, 0), (.06, 0, 2), (0, 0, 2)], [(0, 1, 2, 3)]); u.unwrap(pole); got = said_of(pole)
    expect(len(got) == 1 and got[0][0] == 'note' and 'long' in str(u.report(pole, quiet=True)['notes']), f'one long island cannot be packed better, so there is nothing to fix: {got}')
    o = b.box('cube', (1, 1, 1), round=0); u.unwrap(o); o.data.uv_layers.active.data.foreach_set('uv', uvs(o) * .3); got = said_of(o)
    expect(len(got) == 1 and got[0][0] == 'should fix', f'six squares in a corner of the picture: {got}')


@case('one big island with a long rim is turned down at once by every scrap beside it')
def _():
    n = 300; V = [(x / n, y / n, 0) for y in range(n + 1) for x in range(n + 1)]; F = [(j * (n + 1) + i, j * (n + 1) + i + 1, j * (n + 1) + i + n + 2, j * (n + 1) + i + n + 1) for j in range(n) for i in range(n)]
    for i in range(n):                                      # a flap on every edge of one side
        at = len(V); V += [(i / n, -1 / n, 0), ((i + 1) / n, -1 / n, 0)]; F.append((at, at + 1, i + 1, i))
    o = b.add('flaps', V, F); lay = o.data.uv_layers.new(name='UVMap').data
    for f in o.data.polygons:
        for li in f.loop_indices:
            co = o.data.vertices[o.data.loops[li].vertex_index].co
            lay[li].uv = (co.x * .5, co.y * .5 + .2) if f.index < n * n else ((f.index - n * n + (co.x * n - (f.index - n * n)) * .8) / n * .9, .05 + (co.y * n + 1) * .002)
    t = time.time(); joined = u._join(o); t = time.time() - t
    expect(joined == 0 and t < 2.5, f'{joined} joined in {t:.1f} s')


@case('an unwrap that has nothing wrong with it is not drawn pixel by pixel before a bake')
def _():
    o = b.box('cube', (1, 1, 1), round=0, material=p.plastic()); u.unwrap(o, size=256); drawn, cover, shot = [], u._cover, u._shot
    u._cover = lambda *a, **k: drawn.append(1) or cover(*a, **k); u._shot = stop
    try: said(lambda: u.bake_set(o, None, out('bake/plain'), 256, maps=('color',)))
    finally: u._cover, u._shot = cover, shot
    expect(not drawn, 'the whole unwrap was drawn to find nothing')


@case('a margin that cannot be kept round so many islands is said')
def _():
    o = rects(60); got = said(lambda: u.unwrap(o, margin=.1)); expect('margin=0.1' in got and 'SHOULD FIX' in got, f'{got!r}')
    got = said(lambda: u.unwrap(rects(6), margin=.008)); expect('SHOULD FIX' not in got, f'{got!r}')


@case('a size may be any whole number, however it is written')
def _():
    o = b.box('cube', (1, 1, 1), round=0)
    for size in (np.int64(512), 512.0, np.float32(1024)): expect(not raised(lambda: u.unwrap(o, size=size)), f'{size!r} was refused')
    expect('size' in raised(lambda: u.unwrap(o, size=512.5)), 'half a pixel is no size')


@case('the parts of a hero get two pixels between them at the size that is baked, and no more than at 2048 when that is enough')
def _():
    got, together = [], u.unwrap_together
    def seen(lows, **how): got.append(how.get('gap')); raise Stopped
    u.unwrap_together = seen
    try:
        for size in (128, 256, 2048):
            parts = [b.box('crate', (1, 1, 1), round=.05, material=p.plastic())]; b.bake(parts[0])
            try: u.bake_hero_asset(parts, out('hero/gap'), faces=300, size=size, quiet=True)
            except Stopped: pass
    finally: u.unwrap_together = together
    expect(got == [1 / 64, 1 / 128, 1 / 128], f'{got}')


@case('islands two pixels short of each other corner to corner are found, wherever they lie')
def _():
    o = b.add('corners', [(x, y, 0) for x in range(4) for y in (0, 1)], [(0, 2, 3, 1), (4, 6, 7, 5)]); lay = o.data.uv_layers.new(name='UVMap').data
    for k in range(12):
        at = .1 + k * .7 / 1024
        for f, corner in zip(o.data.polygons, (at, at + .2 + 2 / 1024)):
            for li, (x, y) in zip(f.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))): lay[li].uv = (corner + x * .2, corner + y * .2)
        expect(u._near([o], 1024) == {0, 1}, f'corner to corner at {at:.4f}: 2.8 pixels apart and not found')


@case('three faces on one edge are never made one piece with a scrap')
def _():
    V = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, .94, .34), (1, .94, .34), (0, .94, -.34), (1, .94, -.34), (0, 2, 0), (1, 2, 0)]
    o = b.add('pages', V, [(0, 1, 3, 2), (1, 0, 4, 5), (0, 1, 7, 6), (2, 3, 9, 8)]); o.data.polygons[1].flip(); o.data.update()
    lay = o.data.uv_layers.new(name='UVMap').data
    for f in o.data.polygons:
        for li in f.loop_indices:
            v = o.data.vertices[o.data.loops[li].vertex_index].co
            lay[li].uv = (v.x * .3, v.y * .3 + .1) if f.index < 3 else (v.x * .3 + .5, v.y * .3)
    expect(u._islands(o)[1] == 2, f'the fixture is {u._islands(o)[1]} islands')
    expect(u._join(o) == 0, 'a scrap joined a piece that has three faces on one edge')


@case('a scrap joins the neighbour it shares the longest edge with, and under ten faces is a scrap')
def _():
    def grid(x0, y0, nx, ny, dx, dy, at):
        V = [(x0 + i * dx, y0 + j * dy, 0) for j in range(ny + 1) for i in range(nx + 1)]
        return V, [(at + j * (nx + 1) + i, at + j * (nx + 1) + i + 1, at + j * (nx + 1) + i + nx + 2, at + j * (nx + 1) + i + nx + 1) for j in range(ny) for i in range(nx)]
    def sheets(*rows):
        """Rectangles of faces, welded where they touch, each an island of its own in the unwrap."""
        V, F, of = [], [], []
        for k, row in enumerate(rows):
            v, f = grid(*row, at=len(V)); V += v; F += f; of += [k] * len(f)
        o = b.add('sheets', V, F); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(o.data); bm.free()
        lay = o.data.uv_layers.new(name='UVMap').data
        for f, k in zip(o.data.polygons, of):
            for li in f.loop_indices:
                co = o.data.vertices[o.data.loops[li].vertex_index].co; lay[li].uv = (co.x * .05 + k * .3, co.y * .05)
        return o, of
    # a scrap of one face, a short edge to the sheet on its left and a long one to the sheet under it
    o, of = sheets((0, 3, 4, 3, .25, .5), (1, 2, 3, 4, 1, .25), (1, 3, 3, 1, 1, .5))
    u._join(o); own = u._islands(o)[0]
    expect(own[-1] == own[of.index(1)] != own[0], 'it joined along the short edge')
    o, _ = sheets((0, 0, 4, 3, .25, .25), (1, 0, 3, 3, .25, .25))
    expect(u._join(o) == 1, 'a piece of nine faces is under ten, and it stayed by itself')


@case('what is wrong is said once, with the right count, and a part of a hero is never told to unwrap itself')
def _():
    o = b.add('two', [(x, y, 0) for x in (0, 1, 2) for y in (0, 1)] + [(x, y, 1) for x in (0, 1) for y in (0, 1)], [(0, 2, 3, 1), (6, 8, 9, 7)]); lay = o.data.uv_layers.new(name='UVMap').data
    for f, x0 in zip(o.data.polygons, (.05, .45 + 1.5 / 1024)):
        for li, (x, y) in zip(f.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))): lay[li].uv = (x0 + x * .4, .05 + y * .1)
    notes = u.report(o, quiet=True, size=1024)['notes']
    expect(any('2 of 2 islands' in n for n in notes), f'{notes}')
    expect(sum('picture is used' in n for n in notes) == 1, f'how much is used was said twice: {notes}')
    o['hero files'] = 'shared'; notes = u.report(o, quiet=True, size=1024)['notes']
    expect(not any('unwrap(' in n.fix for n in notes if 'apart' in n), f'{[n.fix for n in notes]}')


@case('between a tenth and a sixth: 13 % used by six islands laid small is a should fix')
def _():
    o = b.box('cube', (1, 1, 1), round=0); u.unwrap(o); o.data.uv_layers.active.data.foreach_set('uv', uvs(o) * .45)
    expect(.11 < u._uv_area(o) < .15, f'the fixture uses {u._uv_area(o):.1%}')
    expect(any(n.severity == 'should fix' and 'picture is used' in n for n in u.report(o, quiet=True)['notes']), 'under 15 % and no should fix')


@case('an unwrap gives the materials back when it breaks, and leaves a mesh that others share alone')
def _():
    m = _flat('kept', (1, 0, 0)); o = b.box('cube', (1, 1, 1), round=0, material=m); lay = u._lay
    u._lay = stop
    try: u.unwrap(o)
    except Stopped: pass
    finally: u._lay = lay
    expect([s.material for s in o.material_slots] == [m], 'the material stayed away')
    twin = o.copy(); bpy.context.scene.collection.objects.link(twin); mesh = o.data; was = len(mesh.uv_layers), [l.name for l in mesh.uv_layers]
    u.unwrap_together([o]); expect(twin.data == mesh and o.data != mesh and (len(mesh.uv_layers), [l.name for l in mesh.uv_layers]) == was, 'the mesh of the other object was written to')


@case('bake_hero_asset looks at pixels for the size it bakes, and prints what it found once', slow=True)
def _():
    parts = [b.box('crate', (1, 1, 1), round=.05, material=p.plastic())]; b.bake(parts[0]); together, got = u.unwrap_together, []
    u.unwrap_together = lambda lows, **how: together(lows, gap=1 / 512)
    try: text = said(lambda: got.append(u.bake_hero_asset(parts, out('hero/tight'), faces=300, size=128, ao_samples=1)['notes']))
    finally: u.unwrap_together = together
    expect(any(getattr(n, 'severity', '') == 'should fix' and 'pixels apart' in n for n in got[0]), f'{got[0]}')
    expect(text.count('pixels apart in a picture of 128') == 1, f'printed {text.count("pixels apart in a picture of 128")} times')


@case('a bake keeps every island\'s own colour right up to its edge and one pixel past it', slow=True)
def _():
    o = small_parts(); colours = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for c in colours: o.data.materials.append(_flat(str(c), c))
    for f, part in zip(o.data.polygons, o['part of face']): f.material_index = part % 3       # a colour for each part, so that neighbours in the picture differ
    mats = [s.material for s in o.material_slots]; u.unwrap(o, size=1024)
    cover = [u._cover([o], 1024, materials=[m]) > 0 for m in mats]
    files = u.bake_set(o, None, out('bake/parts'), 1024, maps=('color',), samples=1); got = pixels(files['color'])[::-1, :, :3]
    taken = cover[0] | cover[1] | cover[2]
    for c, own in zip(colours, cover):
        grown = own.copy()
        for axis in (0, 1):
            for step in (1, -1): grown |= np.roll(own, step, axis)
        rim = grown & ~taken; wrong = float((np.abs(got[rim] - c).max(1) > .1).mean()); inside = float((np.abs(got[own] - c).max(1) > .1).mean())
        expect(inside < .005 and wrong < .005, f'{inside:.1%} inside the islands and {wrong:.1%} just past them have another colour than {c}')


@case('merge bakes its atlas with two pixels of margin at the size it bakes', slow=True)
def _():
    o = small_parts(1500)
    for c in ((1, 0, 0), (0, 1, 0)): o.data.materials.append(_flat(str(c), c))
    for f, part in zip(o.data.polygons, o['part of face']): f.material_index = part % 2
    mc.merge([o], bake=out('bake/merged'), size=512, maps=('color',), quiet=True)
    expect('atlas' in o.data.uv_layers, 'nothing was baked'); expect(not closer(o, 3.9 / 512, 512), 'islands of the atlas are under four pixels apart at 512: less than two pixels of margin round each')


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


@case('a sliver too small to see may collapse in the unwrap without a word')
def _():
    V = [(x, y, 0) for y in range(3) for x in range(3)] + [(1, -1e-5, 0)]; o = b.add('sheet', V, [(j * 3 + i, j * 3 + i + 1, j * 3 + i + 4, j * 3 + i + 3) for j in range(2) for i in range(2)] + [(0, 9, 2)])
    lay = o.data.uv_layers.new(name='UVMap').data
    for l in o.data.loops: lay[l.index].uv = (.1 + .4 * V[l.vertex_index][0], .1 + .4 * max(0, V[l.vertex_index][1]))
    r = u.report(o, quiet=True); expect(r['collapsed'] == 0, f'{r["collapsed"]} faces reported')
    for i in o.data.polygons[0].loop_indices: lay[i].uv = (.5, .5)
    expect(u.report(o, quiet=True)['collapsed'] == 2, 'a real face that collapsed went unnoticed')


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


def _flat(name, colour, rough=.5):
    m = bpy.data.materials.new(name); n = m.node_tree.nodes['Principled BSDF']; n.inputs['Base Color'].default_value = (*colour, 1); n.inputs['Roughness'].default_value = rough; return m


def _faces_look(objs): return [mc.look(o.material_slots[f.material_index].material) for o in objs for f in o.data.polygons]


@case('copies of one material become one across all the objects, and what differs in colour, picture, wiring or a switch is kept apart')
def _():
    import intake
    objs = intake.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'intake_house.obj')); before = _faces_look(objs)
    expect(len({s.material.name for o in objs for s in o.material_slots}) == 12, 'the house arrives with twelve materials')
    done = mc.merge(objs, quiet=True); house, roof = (bpy.data.objects[n] for n in ('house', 'roof'))
    expect([s.material.name for s in house.material_slots] == ['plaster', 'plaster.001'] and [s.material.name for s in roof.material_slots] == ['plaster.001'], f'eleven plain copies become one, shared by both objects; the one with a picture stays: {[[s.material.name for s in o.material_slots] for o in objs]}')
    expect(_faces_look(objs) == before, 'every face must keep the look it had'); expect(any('11 materials were copies' in d and '"plaster.001"' in d for d in done) and any(d.startswith('roof: 6 material slots became 1') for d in done), f'each change is listed: {done}')
    expect(mc.merge(objs, quiet=True) == [], 'a second merge has nothing to do')
    # what must stay apart
    a = _flat('a', (.8, .1, .1)); same = _flat('a copy', (.8, .1, .1)); colour = _flat('other colour', (.8, .1, .2)); rough = _flat('other roughness', (.8, .1, .1), .7)
    wired = _flat('wired', (.8, .1, .1)); n = wired.node_tree.nodes.new('ShaderNodeTexNoise'); wired.node_tree.links.new(n.outputs['Fac'], wired.node_tree.nodes['Principled BSDF'].inputs['Roughness'])
    unwired = _flat('unwired', (.8, .1, .1)); unwired.node_tree.nodes.new('ShaderNodeTexNoise')
    switch = _flat('switch', (.8, .1, .1)); switch.node_tree.nodes['Principled BSDF'].distribution = 'GGX' if a.node_tree.nodes['Principled BSDF'].distribution != 'GGX' else 'MULTI_GGX'
    def pic(name, image): m = _flat(name, (.8, .1, .1)); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = image; m.node_tree.links.new(t.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color']); return m
    i1, i2 = bpy.data.images.new('one', 8, 8), bpy.data.images.new('two', 8, 8); p1, p1b, p2 = pic('pic', i1), pic('pic again', i1), pic('other pic', i2)
    expect(mc.look(a) == mc.look(same) and mc.look(p1) == mc.look(p1b), 'the same nodes, values and picture under another name are the same look')
    for other, why in ((colour, 'colour'), (rough, 'roughness'), (wired, 'wiring'), (switch, 'a switch on the shader'), (p1, 'a picture')): expect(mc.look(a) != mc.look(other), f'a material that differs in {why} must not be taken for a copy')
    expect(mc.look(p1) != mc.look(p2), 'two pictures are two looks'); expect(mc.look(wired) != mc.look(unwired), 'the same nodes wired another way are another look')
    o = b.box('nine', (1, 1, 1), round=0); o.data.materials.clear()
    for m in (a, same, colour, rough, wired, switch, p1, p1b, p2): o.data.materials.append(m)
    for k, f in enumerate(o.data.polygons): f.material_index = k % 9
    twin = bpy.data.objects.new('twin', o.data); bpy.context.scene.collection.objects.link(twin); before = _faces_look([o])
    done = mc.merge([o, twin], quiet=True); expect([s.material.name for s in o.material_slots] == ['a', 'other colour', 'other roughness', 'wired', 'switch', 'pic', 'other pic'], f'{[s.material.name for s in o.material_slots]}')
    expect(_faces_look([o]) == before and sum('material slots became' in d for d in done) == 1, f'a mesh shared by two objects is changed once, and its faces keep their look: {done}')


def _two_faced(name, *mats):
    o = b.box(name, (1, 1, 1), round=0); o.data.materials.clear()
    for m in mats: o.data.materials.append(m)
    for f in o.data.polygons: f.material_index = f.index % len(mats)
    return o


@case('fault: a bake to one texture set is refused for a missing picture and for what pictures cannot hold, and a linked mesh or object-level material is left alone', slow=True)
def _():
    import tempfile
    tmp = tempfile.mkdtemp(); p = os.path.join(tmp, 'gone.png'); im = bpy.data.images.new('tmp', 8, 8); im.filepath_raw = p; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    lost = _flat('lost', (1, 1, 1), .5); t = lost.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(p); os.remove(p); lost.node_tree.links.new(t.outputs['Color'], lost.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    pink = _two_faced('pink', _flat('paint', (1, 0, 0), .4), lost); done = mc.merge([pink], bake=out('pink'), size=64, quiet=True)
    expect(len(pink.material_slots) == 2 and not os.path.exists(out('pink_pink_color.png')) and any('pink: not baked' in d and '"gone.png" of lost' in d and 'would bake pink' in d for d in done), f'a missing picture must stop the bake: {done}')
    expect('atlas' not in pink.data.uv_layers, 'and nothing is unwrapped for a bake that does not happen')
    fog = _flat('fog', (1, 1, 1), .5); nt = fog.node_tree; nt.links.new(nt.nodes.new('ShaderNodeVolumeScatter').outputs[0], nt.nodes['Material Output'].inputs['Volume'])
    fur = _flat('fur', (1, 1, 1), .5); nt = fur.node_tree; nt.links.new(nt.nodes.new('ShaderNodeBsdfHairPrincipled').outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    expect(mc.unbakeable(_flat('plain', (1, 0, 0), .4)) == ([], []), 'a plain painted material loses nothing'); dark = _flat('dark', (0, 0, 0), .5); dark.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 1; dark.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (0, 0, 0, 1); expect(u._extra({dark}) == {}, 'emission strength over a black emission colour is no glow')
    odd = _two_faced('odd', _flat('frame', (0, 0, 1), .4), fog, fur); done = mc.merge([odd], bake=out('odd'), size=64, quiet=True)
    expect(len(odd.material_slots) == 3 and any('odd: not baked' in d and 'fog: it is filled with Volume Scatter' in d and 'fur: it uses Principled Hair' in d and 'lossy=True' in d for d in done), f'{done}')
    done = mc.merge([odd], bake=out('odd'), size=64, maps=('color',), lossy=True, quiet=True)
    expect(len(odd.material_slots) == 1 and any('3 materials baked' in d and 'Lost in the bake: fog: it is filled with' in d for d in done), f'with lossy=True it is baked and the loss is listed: {done}')
    glass = _flat('pane', (1, 1, 1), .05); glass.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1
    veil = _flat('veil', (1, 1, 1), .5); veil.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .4
    lamp = _flat('lamp', (1, 1, 1), .5); pb = lamp.node_tree.nodes['Principled BSDF']; pb.inputs['Emission Strength'].default_value = 5; pb.inputs['Emission Color'].default_value = (1, .8, .5, 1)
    win = _two_faced('window', _flat('frame', (0, 0, 1), .4), glass, veil, lamp); done = mc.merge([win], bake=out('window'), size=64, maps=('color',), quiet=True)
    expect(len(win.material_slots) == 1 and any('see-through now (alpha, transmission)' in d for d in done) and all(os.path.exists(out(f'window_window_{k}.png')) for k in ('alpha', 'transmission', 'emission')), f'glass, a veil and a lamp keep what they are, in pictures of their own: {done}')
    own = _two_faced('own', _flat('one', (1, 0, 0), .4), _flat('one.001', (1, 0, 0), .4)); own.material_slots[1].link = 'OBJECT'; own.material_slots[1].material = bpy.data.materials['one.001']
    done = mc.merge([own], quiet=True); expect(done == ['own: left alone, its materials are tied to the object, not the mesh'] and own.material_slots[1].material.name == 'one.001', f'{done}')
    lib = os.path.join(tmp, 'library.blend'); far = _two_faced('far', _flat('two', (0, 1, 0), .4), _flat('two.001', (0, 1, 0), .4)); bpy.data.libraries.write(lib, {far.data}); bpy.data.objects.remove(far)
    with bpy.data.libraries.load(lib, link=True) as (src, dst): dst.meshes = list(src.meshes)
    here = bpy.data.objects.new('here', dst.meshes[0]); bpy.context.scene.collection.objects.link(here); done = mc.merge([here], quiet=True)
    expect(done == ['here: left alone, its mesh is linked from another file'] and len(here.material_slots) == 2, f'a linked mesh cannot be edited here: {done}')


@case('many materials on one object bake to one texture set on a new UV map, and each face keeps its colour and roughness', slow=True)
def _():
    o = b.box('kiosk', (1, 1, 1), round=0); o.data.materials.clear(); me = o.data
    half = bpy.data.images.new('stripes', 64, 64); px = np.zeros((64, 64, 4), np.float32); px[:, (np.arange(64) // 4) % 2 == 1, :3] = 1; px[..., 3] = 1; half.pixels.foreach_set(px.ravel()); half.pack()     # 16 stripes across
    striped = _flat('striped', (0, 0, 0), .5); t = striped.node_tree.nodes.new('ShaderNodeTexImage'); t.image = half; striped.node_tree.links.new(t.outputs['Color'], striped.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    for m in (_flat('red', (1, 0, 0), .2), _flat('blue', (0, 0, 1), .9), striped): me.materials.append(m)
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    old = me.uv_layers.new(name='from the file')                    # as an import leaves it: every face fills the whole square, so all faces overlap
    for f in me.polygons:
        f.material_index = f.index % 3
        for k, li in enumerate(f.loop_indices): old.data[li].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[k]
    was = [f.material_index for f in me.polygons]
    done = mc.merge([o], bake=out('kiosk'), size=256, maps=('color', 'roughness'), quiet=True)
    expect(len(o.material_slots) == 1 and [l.name for l in me.uv_layers] == ['atlas'] and me.uv_layers['atlas'].active_render, f'one material and one UV map are left: {[s.material.name for s in o.material_slots]}, {[l.name for l in me.uv_layers]}')
    expect(any('3 materials baked to one texture set' in d and 'removed the UV maps from the file' in d and 'kiosk_kiosk_color.png' in d for d in done), f'the bake and the removed UV map are listed: {done}')
    files = {k: out(f'kiosk_kiosk_{k}.png') for k in ('color', 'roughness')}; expect(all(os.path.exists(f) for f in files.values()), 'the files are written')
    spaces = {os.path.basename(n.image.filepath).split('_')[-1][:-4]: n.image.colorspace_settings.name for n in o.material_slots[0].material.node_tree.nodes if n.type == 'TEX_IMAGE'}
    expect(spaces == {'color': 'sRGB', 'roughness': 'Non-Color'}, f'colour is read as sRGB and roughness as plain numbers in the new material: {spaces}')
    def read(path): img = bpy.data.images.load(path, check_existing=False); a = np.empty(256 * 256 * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); return a.reshape(256, 256, 4)
    col, rough = read(files['color']), read(files['roughness']); uv = me.uv_layers['atlas'].data; seen = []
    for f in me.polygons:
        us = [uv[li].uv for li in f.loop_indices]; u0, u1 = min(p.x for p in us), max(p.x for p in us); v0, v1 = min(p.y for p in us), max(p.y for p in us)
        patch = col[int((v0 + .2 * (v1 - v0)) * 256):int((v1 - .2 * (v1 - v0)) * 256), int((u0 + .2 * (u1 - u0)) * 256):int((u1 - .2 * (u1 - u0)) * 256), 0] > .5; box = col[int((v0 + .2 * (v1 - v0)) * 256):int((v1 - .2 * (v1 - v0)) * 256), int((u0 + .2 * (u1 - u0)) * 256):int((u1 - .2 * (u1 - u0)) * 256), :3].reshape(-1, 3)
        steps = max(int(np.abs(np.diff(patch[patch.shape[0] // 2].astype(int))).sum()), int(np.abs(np.diff(patch[:, patch.shape[1] // 2].astype(int))).sum()))
        r = float(rough[int((v0 + v1) / 2 * 256), int((u0 + u1) / 2 * 256), 0]); mean = box.mean(0); kind = was[f.index]; seen.append((kind, [round(float(x), 2) for x in mean], round(r, 2)))
        if kind == 0: expect(mean[0] > .9 and mean[2] < .1 and abs(r - .2) < .04, f'a red, smooth face must stay red and smooth in the baked set: colour {mean}, roughness {r:.2f}')
        if kind == 1: expect(mean[2] > .9 and mean[0] < .1 and abs(r - .9) < .04, f'a blue, rough face must stay blue and rough: colour {mean}, roughness {r:.2f}')
        if kind == 2: expect(steps >= 7, f'a face that showed all 16 stripes of its picture must still show them (the middle 60 % holds 9): the old material has to read its old UV map while the new one is baked. Read through the new map a face would show a third of the picture, 3 stripes. Counted {steps} changes of colour'); metric('merge: stripe changes across a baked face', steps, better='higher')
    islands = sorted((round(min(uv[li].uv.x for li in f.loop_indices), 3), round(min(uv[li].uv.y for li in f.loop_indices), 3)) for f in me.polygons)
    expect(len(set(islands)) == len(me.polygons), 'no two faces share a place on the new UV map')
    tex = [n for n in o.material_slots[0].material.node_tree.nodes if n.type == 'TEX_IMAGE']; expect(len(tex) == 2 and not any(mc.material_notes(o.material_slots[0].material)), f'the new material reads the two files and passes the material check: {mc.material_notes(o.material_slots[0].material)}')


# ------------------------------------------------------------------ hero assets: from the detailed model to five pictures
def hero_parts():
    x = b.box('crate', (.5, .5, .5), at=(0, 0, .25), round=.03); b.subdivide(x, 3, 3); b.bake(x); b.roughen(x, .006, 9); x.data.materials.append(p.wood())
    k = b.box('trim', (.56, .1, .56), at=(0, 0, .27), round=.02); k.data.materials.append(p.gold() if hasattr(p, 'gold') else p.painted_metal()); return [x, k]


@case('bake_hero_asset: two detailed parts become light quads with one unwrap, five pictures and two materials, and pass the check')
def _():
    import quads; parts = hero_parts(); r = u.bake_hero_asset(parts, out('hero/crate'), faces=3000, size=256, ao_samples=4, quiet=True); low = r['parts']
    expect(len(low) == 2 and r['faces'] <= 3000 and sum(quads.quad_share(o.data) * len(o.data.polygons) for o in low) >= .95 * r['faces'], f'{r["faces"]} faces of 3000, or under 95% quads')
    expect(sorted(r['files']) == sorted(u.HERO_MAPS) and all(os.path.getsize(v) > 500 for v in r['files'].values()), f'{r["files"]}')
    expect(u.overlap(low) < .01, f'{u.overlap(low):.1%} of the picture claimed twice'); expect(len({s.material.name for o in low for s in o.material_slots}) == 2, 'the two materials did not survive')
    n = mc.hero(low, size=256, quiet=True); expect(not n['notes'], f'its own check refuses it: {n["notes"]}'); expect(all(o['hero'] == 'pbr_ultra' for o in low) and all(o.hide_render for o in parts), 'the light parts are not marked, or the detailed ones still render')
    on = u._where(low[0], 256); nor = pixels(r['files']['normal']).reshape(-1, 4)[::1]; expect(np.abs(nor[:, :2] - .5).max() > .05, 'the normal picture is flat'); near(float(np.median(nor[:, 2])), 1, .15, 'the normal picture points out of the surface')
    metric('hero.bake_picture_used', float(sum(len(u._where(o, 256)) for o in low)) / 256 ** 2, 'higher')


@case('unwrap says beforehand that a dense mesh takes long, and does not draw the picture only to give its number')
def _():
    o = b.box('crate', (1, 1, 1), round=.05); drawn, was, dense = [], u._cover, u.DENSE
    u._cover = lambda *a, **k: drawn.append(1) or was(*a, **k)
    try:
        text = said(lambda: u.unwrap(o)); expect(not drawn, 'the picture was drawn pixel by pixel'); expect('take some time' not in text, text)
        u.DENSE = 10; text = said(lambda: u.unwrap(o)); expect('take some time' in text and 'quads.remesh' in text and text.index('take some time') < text.index('squares are squashed'), text)
    finally: u._cover, u.DENSE = was, dense


@case('fault: weights are kept for their own unwrap only, pixels adds up two slots of one material, and a slip or a starved part is said')
def _():
    def ball():
        o = b.blob('ball', [((0, 0, 0), (.3, .3, .3))], voxel=.03); b.bake(o)
        for n in 'ab': o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
        for f in o.data.polygons: f.material_index = int(f.center.x > 0)
        return o
    def uneven(o): return flagged(u.report(o, quiet=True)['notes'], 'density')
    def smart(o):
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(); bpy.ops.object.mode_set(mode='OBJECT')
    o = ball(); u.unwrap(o, weight={'a': 16}); u.unwrap(o, layer='light'); o.data.uv_layers.active = o.data.uv_layers['UVMap']
    expect(not uneven(o), 'an unwrap in another layer took the weights of the first away')
    for face in o.data.uv_layers['UVMap'].data: face.uv *= .5
    expect(not uneven(o), 'the same unwrap, half the size, is taken for a new one')
    smart(o); expect(not uneven(o) and not np.ptp(u._weight_of(o.data)), "weights of the unwrap before are held against Blender's own")
    u.unwrap(o, weight={'a': 16}); u.unwrap_together([o]); expect(not [a for a in o.data.attributes if a.name.startswith('uv weight')], 'unwrap_together leaves the old weights on the mesh')
    o = ball(); o.data.materials[1] = o.data.materials[0]; u.unwrap(o); r = u.pixels([o]); near(sum(x['pixels'] for x in r.values()), u._uv_area(o) * 2048 ** 2, 2000, 'pixels of two slots that hold one material')
    near(sum(x['m2'] for x in u.pixels([o], 512).values()), sum(x['m2'] for x in r.values()), 1e-9, 'surface'); near(sum(x['pixels'] for x in u.pixels([o], 512).values()) * 16 / sum(x['pixels'] for x in r.values()), 1, .001, 'pixels at a quarter of the size')
    o.scale = (2, 2, 2); bpy.context.view_layer.update(); near(sum(x['m2'] for x in u.pixels([o]).values()) / sum(x['m2'] for x in r.values()), 4, .01, "the object's scale counts")
    o = ball()
    def refused(words, **k):
        try: u.unwrap(o, **k)
        except ValueError as e: expect(words in str(e), str(e)); return
        raise AssertionError(f'accepted: {k}')
    refused('weight is a dict', weight=4); refused('weight is a dict', weight=['a']); refused('no part and no material', weight={bpy.data.objects.new('a', None): 2})
    refused('multiply to 4096', weight={o: 64, 'a': 64}); refused('multiply to 0.000244', weight={o: 1 / 64, 'a': 1 / 64})
    for f in o.data.polygons: f.material_index = 7 * f.material_index                      # a face that names a slot past the last one goes by the last one
    near(float(u._factors([o], u._weighed({'b': 2}, [o]))[0].max()), 2, 0, 'past the last slot')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): u.unwrap(o, weight={o: 8})
    expect('one object alone has nothing to weigh against' in said.getvalue() and 'what each part got' in said.getvalue(), said.getvalue())
    o = ball(); o.data.materials[0] = bpy.data.materials.get(o.name) or bpy.data.materials.new(o.name); near(float(u._factors([o], u._weighed({o.name: 2}, [o]))[0].max()), 2, 0, 'a name that the object and its material both carry counts once')
    o = ball(); o.data.materials[0] = bpy.data.materials.new('crumb')
    for f in o.data.polygons: f.material_index = 1
    o.data.polygons[0].material_index = 0; said = io.StringIO()
    with contextlib.redirect_stdout(said): u.unwrap(o, weight={'crumb': 1 / 64}, size=256)
    expect('crumb: only' in said.getvalue(), f'a part with a few pixels is not named: {said.getvalue()}')
    bare = b.add('bare', [], []); u.unwrap_together([ball(), bare], weight={'a': 4})


@case('fault: a weight cuts an island where it changes, follows the material of a hero part and stays on scraps joined with a margin given')
def _():
    def board():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=20, size=1); o = bpy.context.object
        for n in 'ab': o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
        for f in o.data.polygons: f.material_index = int(f.center.x > 0)
        return o
    o = board(); u.unwrap(o, weight={'b': 4}); r = u.pixels([o]); a, b_ = r[f'{o.name} / a'], r[f'{o.name} / b']
    near(b_['per metre'] / a['per metre'], 2, .05, 'one flat island of two weights'); expect(u.overlap([o]) < .001, 'its halves lie over each other')
    o = board(); r = u.bake_hero_asset(o, out('hero/weigh2'), faces=400, size=64, ao_samples=1, quiet=True, weight={'b': 16}); got = r['pixels']
    dense = {k.split(' / ')[-1]: v['per metre'] for k, v in got.items()}
    near(dense['b'] / dense['a'], 4, .5, f'pixels along a metre of b over those of a: {got}')
    expect(u.DENSE < 500_000, 'half a million triangles are unwrapped without a word about the time')


@case('fault: a weighted unwrap stays sound when the mesh is joined, cut or thinned out, and what has few pixels is said wherever it is shared out')
def _():
    def fig():
        o = b.lathe('fig', [(0, 0), (.25, .1), (.22, .7), (.1, 1.15), (0, 1.2)])
        for n in ('c', 'f'): o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
        for p in o.data.polygons: p.material_index = int(p.center.z > .8 and p.center.y < 0)
        u.unwrap(o, weight={'f': 8}); return o
    def sound(o, what): expect(np.ptp(u._weight_of(o.data)) > 6 and not flagged(u.report(o, quiet=True)['notes'], 'density'), f'{what}: {u.report(o, quiet=True)["stretch"]:.2f}')
    for what, cut in (('triangulated', lambda bm: bmesh.ops.triangulate(bm, faces=bm.faces[:])), ('subdivided', lambda bm: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)),
                      ('cut by a plane', lambda bm: bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, .5), plane_no=(0, 0, 1)))):
        o = fig(); bm = bmesh.new(); bm.from_mesh(o.data); cut(bm); bm.to_mesh(o.data); bm.free(); sound(o, what)
    o = fig(); o.data.uv_layers.active.name = 'other'; sound(o, 'the layer renamed')
    o = fig(); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .6; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d'); sound(o, 'decimated')
    p, q = b.box('p', (1, 1, 1)), b.box('q', (1, 1, 1), at=(2, 0, 0)); b.bake(p); b.bake(q)
    for n in 'ab': p.data.materials.append(bpy.data.materials.new(n))
    for x in p.data.polygons: x.material_index = int(x.center.z > .4)
    u.unwrap_together([p, q], weight={'b': 9}); bpy.ops.object.select_all(action='DESELECT'); p.select_set(True); q.select_set(True); bpy.context.view_layer.objects.active = p; bpy.ops.object.join()
    expect(not flagged(u.report(p, quiet=True)['notes'], 'density') and u.report(p, quiet=True)['stretch'] < 2, f'joined: {u.report(p, quiet=True)["stretch"]}')
    def two(): big, small = b.box('big', (1, 1, 1)), b.box('screw', (.012, .012, .012), at=(2, 0, 0)); b.bake(big); b.bake(small); return [big, small]
    said = io.StringIO()
    with contextlib.redirect_stdout(said): u.unwrap_together(two(), size=512)
    expect('screw' in said.getvalue() and 'of the 512 x 512' in said.getvalue(), f'a screw nobody weighed, with a handful of pixels at 512: {said.getvalue()}')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): u.unwrap_together(objs := two(), weight={objs[0]: 1}, size=512)
    expect('what each part got' in said.getvalue(), said.getvalue())
    o = two()[0]
    for bad, words in ((lambda: u.unwrap(o, weight={3: 2}), 'by object, material or name'), (lambda: u.unwrap(o, weight={None: 2}), 'by object, material or name'), (lambda: u.pixels([b.add('bare uv', [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)])]), 'no UV layer')):
        try: bad(); expect(False, words)
        except ValueError as e: expect(words in str(e), str(e))


@case('a weight per material gives a face more of the picture, and the unwrap is still sound')
def _():
    def figure():
        o = b.lathe('fig', [(0, 0), (.25, .1), (.22, .7), (.1, 1.15), (0, 1.2)])
        for name in ('cloth', 'face'): o.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        for f in o.data.polygons: f.material_index = int(f.center.z > .8 and f.center.y < 0)
        return o
    def got(o): r = u.pixels([o]); return r[f'{o.name} / cloth'], r[f'{o.name} / face']
    plain_ = figure(); u.unwrap(plain_); used = u._uv_area(plain_); cloth, face = got(plain_); near(face['per metre'] / cloth['per metre'], 1, .03, 'without weights the face is as dense as the cloth')
    for weight, seams in (({'face': 4}, False), ({bpy.data.materials['face']: 4}, False), ({'face': .25}, False), ({'face': 4}, True)):
        o = figure()
        if seams: u.seams_by_angle(o)
        u.unwrap(o, weight=weight, seams=seams); cloth, face = got(o); w = list(weight.values())[0]; r = u.report(o, quiet=True, size=2048)
        if seams: expect(face['per metre'] / cloth['per metre'] > 1.4, f'along seams the weighted face is no denser: {face}, {cloth}'); continue
        near(face['per metre'] / cloth['per metre'], math.sqrt(w), .03 * math.sqrt(w), f'pixels along a metre of the face over those of the cloth at weight {w}')
        expect(r['stretch'] < 1.5 and not flagged(r['notes'], 'density'), f'the weight is taken for an uneven unwrap: {r["stretch"]:.2f}, {r["notes"]}')
        expect(not r['overlap'] > .001 and not u._near([o], 2048) and u._uv_area(o) > used - .12, f'weight {w}: overlap {r["overlap"]:.3f}, {u._uv_area(o):.2f} used against {used:.2f}')
    u.unwrap(o); expect(not [a for a in o.data.attributes if a.name.startswith('uv weight')], 'the weights of the last unwrap are left on the mesh')
    for weight, words in (({'nose': 2}, 'no part and no material'), ({'face': 0}, 'a number from'), ({'face': '2'}, 'a number from'), ({'face': 100}, 'a number from')):
        try: u.unwrap(figure(), weight=weight)
        except ValueError as e: expect(words in str(e), str(e)); continue
        raise AssertionError(f'accepted: {weight}')


@case('unwrap_together: a weight per object or material, and what each part got in pixels')
def _():
    def parts():
        head = b.blob('head', [((0, 0, 1.4), (.2, .2, .2))], voxel=.014, material=bpy.data.materials.new('skin'))
        body = b.lathe('body', [(0, 0), (.25, .1), (.22, .7), (.1, 1.15), (0, 1.2)], material=bpy.data.materials.new('cloth'))
        eye = b.blob('eye', [((0, -.2, 1.42), (.03, .03, .03))], voxel=.004, material=bpy.data.materials.new('iris'))
        return [head, body, eye]
    o = parts(); u.unwrap_together(o); was = u.pixels(o, 1024); used = sum(u._uv_area(x) for x in o)
    for weight in ({o[2]: 8, 'body': .5}, {'iris': 8, 'cloth': .5}, {'eye': 4, 'iris': 2, 'body': .5}):
        u.unwrap_together(o, weight=weight); got = u.pixels(o, 1024); rel = lambda n: got[n]['per metre'] / got['head']['per metre']
        near(rel('eye'), math.sqrt(8), .05, f'{weight}: the eye'); near(rel('body'), math.sqrt(.5), .02, f'{weight}: the body')
        expect(got['eye']['pixels'] > 5 * was['eye']['pixels'], f'the eye got {got["eye"]["pixels"]} pixels, {was["eye"]["pixels"]} without weights')
        expect(u.overlap(o) < .001 and not u._near(o, 1024) and sum(u._uv_area(x) for x in o) > used - .08, f'{weight}: overlap {u.overlap(o):.3f}, {sum(u._uv_area(x) for x in o):.2f} used against {used:.2f}')
        expect(u.report(o[2], quiet=True)['stretch'] < 1.3, 'the weighted eye is reported as uneven')
    near(was['head']['m2'], got['head']['m2'], 1e-9, 'the surface is the surface, weights or not')
    metric('weights: eye pixels at weight 8', got['eye']['pixels'], 'higher')


@case('scraps that join keep to their own weight')
def _():
    o = b.blob('ball', [((0, 0, 0), (.5, .5, .5))], voxel=.035, smooth=0, material=bpy.data.materials.new('a')); b.bake(o); b.roughen(o, .03, 25)
    o.data.materials.append(bpy.data.materials.new('z'))
    for f in o.data.polygons: f.material_index = int(f.center.x > 0)
    joined = []; join = u._join
    u._join = lambda *a: joined.append(join(*a)) or joined[-1]
    try: u.unwrap(o, weight={'z': 4}, size=512)
    finally: u._join = join
    expect(joined and joined[0] > 20, f'nothing was joined, so the case tries nothing: {joined}')
    def told(o):
        own = u._islands(o)[0]; w = u._weight_of(o.data); mixed = sum(1 for i in range(own.max() + 1) if np.ptp(w[own == i]) > 0)
        me = o.data; uv, face, after = u._loops(me); flat = np.zeros(len(me.polygons)); np.add.at(flat, face, uv[:, 0] * uv[after, 1] - uv[after, 0] * uv[:, 1]); flat = np.abs(flat) / 2
        given = np.array([4.0 if f.material_index else 1.0 for f in me.polygons])          # by the material, not by what the mesh says of it
        real = np.array([f.area for f in me.polygons]); n = own.max() + 1; dense = np.sqrt(np.bincount(own, flat, n) / np.bincount(own, real * given, n)); off = dense / np.median(dense)
        return off, mixed, np.ptp(w)
    off, mixed, spread = told(o)
    expect(spread == 3 and off.min() > .7 and off.max() < 1.3, f'an island is {off.min():.2f} to {off.max():.2f} times as dense as its weight says')
    metric('weights: densest island over its weight', off.max(), 'lower')
    expect(not mixed, f'{mixed} islands hold faces of two weights'); r = u.pixels([o]); near(r[f'{o.name} / z']['per metre'] / r[f'{o.name} / a']['per metre'], 2, .15, 'pixels along a metre, z over a, at weight 4')
    o.data = o.data.copy(); del joined[:]; u._join = lambda *a: joined.append(join(*a)) or joined[-1]
    try: u.unwrap(o, weight={'z': 4}, size=512, margin=.008)
    finally: u._join = join
    off, mixed, spread = told(o); expect(joined and joined[0] > 20, f'nothing was joined with a margin given: {joined}')
    expect(spread == 3 and not mixed and off.min() > .7 and off.max() < 1.3, f'with margin= given: weights {spread} apart, {mixed} islands of two, {off.min():.2f} to {off.max():.2f} times as dense as asked')


@case('bake_hero_asset and hero.build: a weighted part gets more of the five pictures, and it is said what each got')
def _():
    use('blender-art-director'); import hero
    r = u.bake_hero_asset(hero_parts(), out('hero/weigh0'), faces=1500, size=128, ao_samples=1, quiet=True); was = r['pixels']
    expect(sorted(was) == ['crate', 'trim'] and abs(was['trim']['per metre'] / was['crate']['per metre'] - 1) < .05, f'{was}')
    def again():
        for x in list(bpy.data.objects): bpy.data.objects.remove(x)
        for x in list(bpy.data.materials): bpy.data.materials.remove(x)
        return hero_parts()
    parts = again()
    r = []; text = said(lambda: r.append(hero.build(parts, out('hero/weigh1'), faces=1500, size=128, ao_samples=1, weight={'trim': 4}))); got = r[0]['pixels']
    near(got['trim']['per metre'] / got['crate']['per metre'], 2, .1, 'trim over crate at weight 4'); expect('what each part got' in text and f'trim: {got["trim"]["pixels"]:,} pixels' in text, text[-600:])
    got = u.bake_hero_asset(again(), out('hero/weigh2'), faces=1500, size=128, ao_samples=1, quiet=True, weight={'wood': .25})['pixels']
    near(got['crate']['per metre'] / got['trim']['per metre'], .5, .05, 'a weight given to the material of the crate')
    r = u.bake_hero_asset(again(), out('hero/weigh4'), faces=1500, size=64, ao_samples=1, quiet=True, weight={'trim': 1 / 64})
    expect(any('trim: only' in n and 'of the 64 x 64' in n for n in r['notes']) and r['pixels']['crate']['pixels'] <= 64 ** 2, f'a starved part of a hero, counted at its size: {r["pixels"]}, {[str(n)[:80] for n in r["notes"]]}')
    try: u.bake_hero_asset(again(), out('hero/weigh3'), quiet=True, weight={'lid': 2})
    except ValueError as e: expect("'lid'" in str(e) and 'trim' in str(e), str(e)); return
    raise AssertionError('a weight for a part that is not there was accepted')


@case('bake_hero_asset refuses what cannot work, and says so')
def _():
    x = b.box('x', (1, 1, 1)); empty = bpy.data.objects.new('e', None); bpy.context.scene.collection.objects.link(empty)
    for words, kw in (('not meshes', dict(high=[x, empty])), ('no parts', dict(high=[])), ('mode is', dict(high=x, mode='shiny')), ('raise faces', dict(high=x, low=b.blob('l', [((0, 0, 0), .5)]), faces=50))):
        try: u.bake_hero_asset(out=out('hero/no'), quiet=True, **kw); expect(False, f'accepted: {words}')
        except ValueError as e: expect(words in str(e), f'{words}: {e}')


def drawing(name, a, data=False):
    h, w = a.shape[:2]; i = bpy.data.images.new(name, w, h); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; q = np.ones((h, w, 4), np.float32); q[..., :3] = a if a.ndim == 3 else a[..., None]; i.pixels.foreach_set(q.ravel()); return i


def finished(o, rough=None, colour=None, **leave):
    """A finished pbr_ultra material made of small pictures, so that one thing at a time can be broken."""
    g = np.random.default_rng(1).random((64, 64)).astype(np.float32); i = lambda k, a, d=True: None if leave.get(k) is False else drawing(k, a, d)
    files = {'color': i('color', np.full((64, 64, 3), .5, np.float32) if colour is None else colour, False), 'normal': i('normal', np.full((64, 64, 3), (.5, .5, 1), np.float32)), 'roughness': i('roughness', .3 + .4 * g if rough is None else rough), 'ao': i('ao', .5 + .5 * g)}
    m = bpy.data.materials.new('done'); nt = m.node_tree; bs = nt.nodes['Principled BSDF']; t = {}
    for k, im in files.items():
        if im: t[k] = nt.nodes.new('ShaderNodeTexImage'); t[k].image = im
    if 'ao' in t and 'color' in t: x = nt.nodes.new('ShaderNodeMix'); x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'; nt.links.new(t['color'].outputs[0], x.inputs[6]); nt.links.new(t['ao'].outputs[0], x.inputs[7]); nt.links.new(x.outputs[2], bs.inputs['Base Color'])
    elif 'color' in t: nt.links.new(t['color'].outputs[0], bs.inputs['Base Color'])
    if 'roughness' in t: nt.links.new(t['roughness'].outputs[0], bs.inputs['Roughness'])
    if 'normal' in t: n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t['normal'].outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], bs.inputs['Normal'])
    o.data.materials.clear(); o.data.materials.append(m); return m


def round_one():
    o = b.lathe('vase', [(0, 0), (.1, 0), (.14, .1), (.12, .2), (.06, .3), (0, .3)], segments=32); b.subdivide(o, 1, 1); b.bake(o); u.unwrap(o); return o


@case('fault: a hero material that is still procedural, or lacks a picture, or its occlusion, is refused')
def _():
    o = round_one(); h = lambda **k: mc.hero([o], size=64, quiet=True, **k)['notes']
    finished(o); expect(not h(), f'a finished asset was refused: {h()}')
    o.data.materials.clear(); o.data.materials.append(p.wood()); n = h(); expect(flagged(n, 'still computes its surface', 'noise') and flagged(n, 'no picture for color, normal, roughness'), f'a procedural hero passed: {n}')
    for k, words in (('normal', 'no picture for normal'), ('roughness', 'no picture for roughness'), ('color', 'no picture for color'), ('ao', 'no occlusion')): finished(o, **{k: False}); expect(flagged(h(), words), f'without {k}: {h()}')
    finished(o); expect(flagged(mc.hero([o], quiet=True)['notes'], 'under the 2048'), 'pictures of 64 pixels went unnoticed')


@case('fault: hero UVs that overlap by more than 1%, lie outside the picture or are missing are refused, also between two parts')
def _():
    o, q = round_one(), round_one(); m = finished(o); q.data.materials.clear(); q.data.materials.append(m); q.location.x = 1; h = lambda objs: mc.hero(objs, size=64, quiet=True)
    r = h([o, q]); expect(flagged(r['notes'], 'claimed by more than one face') and r['overlap'] > .5, f'two parts on the same place of one picture: {r}')
    expect(not h([o])['notes'], f'alone it is sound: {h([o])["notes"]}'); u.unwrap_together([o, q]); expect(h([o, q])['overlap'] < .01, 'unwrap_together left them on top of each other')
    for l in o.data.uv_layers.active.data: l.uv.x += 1
    expect(flagged(h([o])['notes'], 'outside the picture'), 'UVs outside the picture went unnoticed'); o.data.uv_layers.remove(o.data.uv_layers.active); expect(flagged(h([o])['notes'], 'no UVs'), 'missing UVs went unnoticed')


@case('fault: a hero roughness that is one grey is refused, and material_check.check reads the mark on the object')
def _():
    o = round_one(); finished(o, rough=np.full((64, 64), .5, np.float32)); expect(flagged(mc.hero([o], size=64, quiet=True)['notes'], 'hardly varies'), 'an even roughness passed as pbr_ultra')
    expect(not any(r[0] == 'hero asset' for r in mc.check([o], quiet=True)), 'an unmarked object was held to the hero list'); o['hero'] = 'pbr_ultra'
    row = [r for r in mc.check([o], quiet=True) if r[0] == 'hero asset']; expect(row and flagged(row[0][1], 'hardly varies'), f'the mark was not read: {row}')


def painted_ball(light):
    """Colour picture of a ball: speckled paint, times how much light each place gets."""
    o = b.lathe('ball', [(0, -.5)] + [(.5 * math.cos(a), .5 * math.sin(a)) for a in [-1.5 + 3 * k / 24 for k in range(25)]] + [(0, .5)], segments=48); u.unwrap(o); n = 256; a = np.full((n, n, 3), .2, np.float32); rng = np.random.default_rng(3); uv = o.data.uv_layers.active.data
    for q in o.data.polygons:
        c = [uv[i].uv for i in q.loop_indices]; x0, x1 = (int(f_(v.x for v in c) * n) for f_ in (min, max)); y0, y1 = (int(f_(v.y for v in c) * n) for f_ in (min, max)); a[y0:y1 + 1, x0:x1 + 1] = np.array((.55, .35, .2)) * light(q.normal) * (.85 + .3 * rng.random())
    return o, drawing('painted', np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055))


@case('light baked into a colour picture is found, clean and speckled paint is not')
def _():
    o, clean = painted_ball(lambda n: 1); r = u.baked_light(o, clean); expect(not r['lit'], f'clean paint was called lit: {r}')
    o, sunny = painted_ball(lambda n: .25 + .75 * max(0, n.dot((.4, -.5, .77)))); r = u.baked_light(o, sunny); expect(r['lit'] and r['ratio'] > 2, f'sunlight in the paint went unnoticed: {r}')
    finished(o); o.data.materials[0].node_tree.nodes['Image Texture'].image = sunny; expect(flagged(mc.hero([o], size=64, quiet=True)['notes'], 'is light baked into it'), 'material_check.hero did not say it')
    sheet = b.box('sheet', (1, 1, .01)); u.unwrap(sheet); expect(u.baked_light(sheet, sunny) is None, 'six faces cannot tell light from paint')


@case('light_in takes light out again: what is left is the paint', slow=False)
def _():
    rng = np.random.default_rng(0); N = rng.normal(size=(20000, 3)); N /= np.linalg.norm(N, axis=1, keepdims=True); paint = np.where(rng.random((20000, 1)) > .5, (.6, .3, .1), (.1, .3, .5)) * (.9 + .2 * rng.random((20000, 1))); lit = paint * (.3 + .7 * np.maximum(0, N @ np.array((.4, -.5, .77))))[:, None]
    r = u.light_in(lit, N); back = lit / r['light'][:, None]; err = lambda a: float(np.median(np.abs(a / np.median(a.mean(1)) * np.median(paint.mean(1)) - paint).mean(1) / paint.mean(1)))
    expect(err(back) < .5 * err(lit), f'error {err(lit):.2f} before, {err(back):.2f} after'); metric('hero.paint_error_after_light_removed', err(back), 'lower'); expect(u.light_in(paint, N)['ratio'] < 1.1, 'two clean paints were given a light')
    belly = np.where(N[:, 2:] < 0, (.9, .85, .7), (.3, .14, .06)) * (.9 + .2 * rng.random((20000, 1))); r = u.light_in(belly, N); expect(r['ratio'] < 1.25, f'a pale belly under a dark back was called light: {r["ratio"]:.2f}')


@case('fault: a bake whose rays find nothing says so, and one that covers the model does not')
def _():
    import contextlib, io
    low = b.box('low', (1, 1, 1), round=0); high = b.box('high', (1, 1, 1), round=0); expect(u.missed(low, high, .05) < .02, f'{u.missed(low, high, .05):.0%} missed on the same box')
    import bmesh
    bm = bmesh.new(); bm.from_mesh(high.data); bmesh.ops.delete(bm, geom=[f_ for f_ in bm.faces if f_.normal.z > .9], context='FACES'); bm.to_mesh(high.data); bm.free(); near(u.missed(low, high, .05), 1 / 6, .03, 'the share that finds nothing where one side of six is gone')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): u.bake_set(low, high, out('miss'), size=32, maps=('normal',))
    expect('found nothing of high' in said.getvalue(), f'bake_set kept silent: {said.getvalue()[-200:]}')


@case('a baked colour is the colour of the material, whatever lies over it: gloss, coat, sheen, metal, glass')
def _():
    for name in ('Specular IOR Level', 'Coat Weight', 'Sheen Weight', 'Metallic', 'Transmission Weight'):
        o = b.box(name, (1, 1, 1)); m = bpy.data.materials.new(name); bs = m.node_tree.nodes['Principled BSDF']; bs.inputs['Base Color'].default_value = (.8, .4, .2, 1); bs.inputs[name].default_value = 1; o.data.materials.append(m)
        f = u.bake_set(o, None, out('exact/' + name.replace(' ', '_')), size=32, maps=('color',)); a = pixels(f['color']).reshape(-1, 4)[:, :3]; c = np.median(a[a.max(1) > .05], 0) if (a.max(1) > .05).any() else a[0]; c = ((c + .055) / 1.055) ** 2.4
        near(float(np.abs(c - (.8, .4, .2)).max()), 0, .01, f'the baked colour under full {name}'); near(bs.inputs[name].default_value, 1, 1e-6, f'{name} after the bake')


@case('age puts dirt in the hollows and rubs the edges, more with a higher amount, and leaves the flat parts near their colour', slow=True)
def _():
    def look(amount):
        o = b.box('block', (.3, .3, .3), round=0); lid = b.box('lid', (.3, .3, .02), at=(0, 0, .175), round=0); o.data.materials.append(p.plastic(f'paint {amount}', '#8a9a70', rough=.4)); u.unwrap(o)
        if amount: p.age(o.data.materials[0], amount)
        fs = u.bake_set(o, None, out(f'age/{amount}'), size=96, maps=('color', 'roughness')); bpy.data.objects.remove(lid); bpy.data.objects.remove(o); c, q = (pixels(fs[k]).reshape(-1, 4)[:, :3].mean(1) for k in ('color', 'roughness')); on = c > .02; return c[on], q[on]
    (new, r0), (half, r1), (old, r2) = look(0), look(.5), look(1.0); spread = lambda a: float(np.percentile(a, 95) - np.percentile(a, 5)); expect(spread(new) < .02 < .05 < spread(half) < spread(old), f'spread of the colour: {spread(new):.3f}, {spread(half):.3f}, {spread(old):.3f}')
    expect(spread(r1) > spread(r0) + .03, f'the roughness did not follow: {spread(r0):.3f}, {spread(r1):.3f}'); near(float(np.median(half)), float(np.median(new)), .08, 'the middle colour of the aged block')


@case('fault: age refuses to age twice and a material without a surface to age')
def _():
    m = p.age(p.wood('oak'), .4); near(m['aged'], .4, 1e-6, 'the mark'); glow = Nodes('glow'); glow.mat.node_tree.nodes.clear()
    for bad, word in ((m, 'already'), (glow.mat, 'no Principled')):
        try: p.age(bad)
        except ValueError as e: expect(word in str(e), f'{e}')
        else: raise AssertionError(f'{bad.name} was aged ({word})')


@case('varnished_wood: streaks run along the grain it is told, every loose board in a part is its own piece, and only the varnish shines', slow=True)
def _():
    def boards(along):                                      # two boards in one object, one a hair above the other, side by side in the same picture
        o = b.add('boards ' + along, [(x, y, .002 * k) if along != 'Z' else (.002 * k, y, x) for k in (0, 1) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))], [(0, 1, 2, 3), (4, 5, 6, 7)], material=p.varnished_wood('v' + along, along=along)); uv = o.data.uv_layers.new(name='UVMap')
        for i, l in enumerate(o.data.loops): x, y, z = o.data.vertices[l.vertex_index].co; x = z if along == 'Z' else x; uv.data[i].uv = (x / 2 + (l.vertex_index > 3) / 2, y)
        c = pixels(u.bake_set(o, None, out('varnish/' + along), size=256, maps=('color',))['color']).reshape(256, 256, -1)[:, :, :3].mean(2); bpy.data.objects.remove(o); return c
    for along, far in (('X', 1), ('Y', 0), ('Z', 1)):
        c = boards(along); one, two = c[8:-8, 8:120], c[8:-8, 136:248]; run, across = (float(np.abs(np.diff(one if a else one[::2], axis=a)).mean()) for a in (far, 1 - far))
        expect(across > 2 * run, f'along {along}: the colour changes {across:.4f} a step across the grain and {run:.4f} along it'); expect(one.std() > .02, f'along {along}: no streaks ({one.std():.3f})')
        same = float(np.corrcoef(one.ravel(), two.ravel())[0, 1]); expect(abs(same) < .6, f'along {along}: two loose boards show the same grain ({same:.2f})')
    def bake(name, **k):                                     # one board, always under the same name: its number, and so its grain, hangs on it
        o = b.box('board', (1, 1, .05), round=0); o.name = 'board'; o.data.materials.clear(); o.data.materials.append(p.varnished_wood(name, **k)); uv = o.data.uv_layers[0] if o.data.uv_layers else o.data.uv_layers.new(name='UVMap')
        for l in o.data.loops: v = o.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (v.x / 2 + .25, v.y + .5) if v.z > 0 and o.data.polygons[l.index // 4].normal.z > .5 else (.99, .99)
        c = pixels(u.bake_set(o, None, out('varnish/' + name), size=256, maps=('color',))['color']).reshape(256, 256, -1)[8:-8, 72:184, :3].mean(2); bpy.data.objects.remove(o); return c
    base = bake('quiet', figure=0, flaws=0); ways = {'figure': bake('figured', figure=.9, flaws=0), 'flaws': bake('flawed', figure=0, flaws=1), 'cross': bake('crossed', figure=0, flaws=0, cross=.6)}
    ways |= {'light': bake('pale', figure=0, flaws=0, light='#fff'), 'dark': bake('deep', figure=0, flaws=0, dark='#fff'), 'streaks': bake('calm', figure=0, flaws=0, streaks=.2)}
    for k, c in ways.items(): expect(np.abs(c - base).max() > .05, f'{k}= changes nothing')
    expect(ways['streaks'].mean() > base.mean() + .015, f'fewer streaks= leave the board as dark: {ways["streaks"].mean():.3f}, {base.mean():.3f}')
    coarse = lambda c: float(np.abs(c[8:] - c[:-8]).mean() / np.abs(c[1:] - c[:-1]).mean()); big = bake('big', figure=0, flaws=0, size=4); expect(coarse(big) > 1.08 * coarse(base), f'size= does not widen the streaks: {coarse(base):.2f}, {coarse(big):.2f}')
    ups = lambda m: sorted(s.default_value for n in m.node_tree.nodes if n.type == 'MAP_RANGE' for s in n.inputs[3:5] if s.type == 'VALUE'); scales = lambda m: sorted(round(n.inputs['Scale'].default_value, 3) for n in m.node_tree.nodes if n.type == 'TEX_NOISE'); one, two = p.varnished_wood('one', size=1), p.varnished_wood('two', size=2)
    expect(all(near_ < far * .51 for near_, far in zip(scales(two), scales(one))), f'some of the pattern does not follow size=: {scales(one)}, {scales(two)}')
    rough = lambda k: float(pixels(u.bake_set(board(k), None, out(f'varnish/gloss{k}'), size=64, maps=('roughness',))['roughness']).reshape(64, 64, -1)[8:-8, 20:44, 0].mean())
    def board(k): o = b.box('board', (1, 1, .05), round=0); o.data.materials.clear(); o.data.materials.append(p.varnished_wood(f'gloss {k}', gloss=k)); return o
    dull, bright = rough(.8), rough(.1); expect(dull > bright + .4, f'gloss= is not heard: {bright:.2f}, {dull:.2f}')
    names = [p.varnished_wood(along=a) for a in 'XYZ']; expect(len(set(names)) == 3, 'without a name, one grain direction repaints the other')
    lines = lambda c: float(np.abs(np.diff(c, axis=1)).mean() / np.abs(np.diff(c, axis=0)).mean()); expect(lines(ways['cross']) > 1.15 * lines(base), f'cross= lays no lines across the grain: {lines(base):.2f} before, {lines(ways["cross"]):.2f} after')
    seeds = [n for n in p.varnished_wood('seeds').node_tree.nodes if n.type == 'OBJECT_INFO']; expect(seeds and seeds[0].outputs['Random'].is_linked, 'two objects would show the same grain')
    tuples = p.varnished_wood('tuples', light=(.6, .3, .1), dark=(.1, .02, .01, 1)); expect(tuples, 'colours as tuples')
    for bad in (dict(size=0), dict(coat=2), dict(along='x'), dict(streaks=-3), dict(figure=5), dict(gloss=-1)):
        try: p.varnished_wood('bad', **bad); raise AssertionError(f'{bad} was accepted')
        except ValueError: pass
    m = principled(p.varnished_wood('new')); near(m.inputs['Coat Weight'].default_value, 1, 1e-6, 'the coat'); expect(m.inputs['Specular IOR Level'].default_value < .2, 'the wood under the varnish shines as well, which turns a dark stain grey')


@case('portable_sheen: the exported glTF holds a sheen as strong as the one in Blender, and changes nothing it should not')
def _():
    import json, struct
    def exported(o, name):                                  # the sheen colour as the file has it
        f = out(name + '.glb'); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.ops.export_scene.gltf(filepath=f, use_selection=True)
        with open(f, 'rb') as h: d = h.read()
        return json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]])['materials'][0].get('extensions', {}).get('KHR_materials_sheen', {}).get('sheenColorFactor')
    o = b.box('cloth', (1, 1, 1)); n = Nodes('faint sheen'); m = n.bsdf((.2, .2, .2, 1), sheen=.05, sheen_tint=(1, .5, .2, 1)); o.data.materials.clear(); o.data.materials.append(m)
    expect(p.portable_sheen([o, o]) == [m], 'the material was not changed once'); got = exported(o, 'sheen')
    expect(got and all(abs(g - w) < 1e-4 for g, w in zip(got, (.05, .025, .01))), f'the file says {got}'); expect(p.portable_sheen([o]) == [], 'a second call dims the sheen again')
    import contextlib, io
    wired = Nodes('wired'); w = wired.bsdf((.2, .2, .2, 1), sheen=wired.noise(5)); inside = bpy.data.node_groups.new('look', 'ShaderNodeTree'); inside.nodes.new('ShaderNodeBsdfPrincipled').inputs['Sheen Weight'].default_value = .05; g = bpy.data.materials.new('grouped'); g.node_tree.nodes.new('ShaderNodeGroup').node_tree = inside
    for mat, what in ((w, 'wired'), (g, 'grouped')):
        o.data.materials[0] = mat; before = tuple(principled(mat).inputs['Sheen Tint'].default_value) if mat is w else None; said = io.StringIO()
        with contextlib.redirect_stdout(said): got = p.portable_sheen([o])
        expect(got == [] and what in said.getvalue(), f'{what}: returned {got} and said {said.getvalue()!r}'); expect(mat is not w or before == tuple(principled(w).inputs['Sheen Tint'].default_value), 'the tint of a wired sheen was changed')
    two = Nodes('two shaders'); t = two.bsdf((.2, .2, .2, 1), sheen=.3); t.node_tree.nodes.new('ShaderNodeBsdfPrincipled').inputs['Sheen Weight'].default_value = .2; o.data.materials[0] = t; expect(p.portable_sheen([o]) == [t], 'a material with two shaders is not named once')
    bare = Nodes('no sheen').bsdf((.2, .2, .2, 1)); o.data.materials[0] = bare; expect(p.portable_sheen([o]) == [] and principled(bare).inputs['Sheen Weight'].default_value == 0, 'a material without sheen was changed')


@case('thin bars and plates come out of the hero unwrap unsquashed')
def _():
    import quads
    for size in ((.03, .46, .05), (1, .6, .02), (.06, .05, .5)):
        o = quads.remesh(b.box('bar', size, round=min(size) * .15), 98, quiet=True); o.name = 'bar low'; u.unwrap_together([o]); r = u.report(o, quiet=True)
        expect(r['squash'] < 1.7 and not r['collapsed'], f'a bar of {size}: squashed {r["squash"]:.1f} to 1, {r["collapsed"]} faces collapsed'); expect(u.overlap([o]) < .005, f'{u.overlap([o]):.1%} overlap')


# ------------------------------------------------------------------ what a bake must carry over, and what it must leave alone
def _green(name, **inputs):
    m = bpy.data.materials.new(name); q = principled(m); q.inputs['Base Color'].default_value = (.1, .5, .1, 1); q.inputs['Roughness'].default_value = .5
    for k, v in inputs.items(): q.inputs[k.replace('_', ' ')].default_value = v
    return m


def _mean(path, below=2.0):
    a = pixels(path).reshape(-1, 4)[:, :3]; return a[a.max(1) < below].mean(0)


@case('a hero bake carries glow, glass and holes over, and alpha leaves the other maps alone')
def _():
    solid, holed = b.box('solid', (1, 1, 1), round=.1, material=_green('solid')), b.box('holed', (1, 1, 1), round=.1, material=_green('holed', Alpha=.3)); holed.location.x = 3
    lamp = b.box('lamp', (1, 1, 1), round=.1, material=_green('lamp', Emission_Color=(1, .5, 0, 1), Emission_Strength=4)); lamp.location.x = 6; pane = b.box('pane', (1, 1, 1), round=.1, material=_green('pane', Transmission_Weight=1, IOR=1.33)); pane.location.x = 9
    r = u.bake_hero_asset([solid, holed, lamp, pane], out('carry/x'), faces=2000, size=128, micro=0, ao_samples=4, quiet=True); q = [principled(l.material_slots[0].material) for l in r['parts']]
    near(q[1].inputs['Alpha'].default_value, .3, .01, 'alpha of the holed part'); near(q[0].inputs['Alpha'].default_value, 1, .001, 'alpha of the solid part'); near(q[2].inputs['Emission Strength'].default_value, 4, .01, 'strength of the glow')
    near(q[3].inputs['Transmission Weight'].default_value, 1, .001, 'glass'); near(q[3].inputs['IOR'].default_value, 1.33, .001, 'refraction of the glass'); expect(q[0].inputs['Emission Strength'].default_value == 0, 'the solid part glows')
    size = 128; c, rough, ao = (pixels(r['files'][k]).reshape(-1, 4)[:, :3] for k in ('color', 'roughness', 'ao')); w = [u._where(l, size) for l in r['parts']]
    for i, name in ((1, 'holed'), (3, 'pane')):
        near(float(np.median(c[w[i]], 0)[1]), float(np.median(c[w[0]], 0)[1]), .01, f'green of the {name} part'); near(float(np.median(rough[w[i]])), .5, .01, f'roughness of the {name} part'); expect(np.median(ao[w[i]]) > .9, f'occlusion of the {name} part: {np.median(ao[w[i]]):.2f}')


@case('a glow, holes and glass that vary over the surface get pictures of their own')
def _():
    m = _green('leaf'); nt = m.node_tree; q = principled(m); t = nt.nodes.new('ShaderNodeTexChecker'); t.inputs['Scale'].default_value = 3; t.inputs['Color1'].default_value = (1, 1, 1, 1); t.inputs['Color2'].default_value = (0, 0, 0, 1); co = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(co.outputs['Object'], t.inputs['Vector'])
    nt.links.new(t.outputs['Fac'], q.inputs['Alpha']); nt.links.new(t.outputs['Color'], q.inputs['Emission Color']); q.inputs['Emission Strength'].default_value = 3
    o = b.box('leaf', (1, 1, 1), round=.1, material=m); r = u.bake_hero_asset(o, out('vary/x'), faces=600, size=128, ao_samples=4, quiet=True); expect({'alpha', 'emission'} <= set(r['files']) and 'transmission' not in r['files'], f'{sorted(r["files"])}')
    a = pixels(r['files']['alpha']).reshape(-1, 4)[u._where(r['parts'][0], 128), 0]; expect(.2 < (a > .5).mean() < .8, f'{(a > .5).mean():.0%} of the leaf is solid'); q = principled(r['parts'][0].material_slots[0].material)
    near(q.inputs['Emission Strength'].default_value, 3, .05, 'strength'); expect(q.inputs['Alpha'].links and q.inputs['Emission Color'].links, 'the pictures are not wired')
    c = pixels(r['files']['color']).reshape(-1, 4)[u._where(r['parts'][0], 128), 1]; near(float(np.percentile(c, 5)), float(np.percentile(c, 95)), .02, 'green under the holes and beside them')


@case('metal in a node group in a node group is baked, and of two mixed shaders each counts by its share')
def _():
    g = bpy.data.node_groups.new('gold', 'ShaderNodeTree'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader'); e = g.nodes.new('NodeGroupOutput'); x = g.nodes.new('ShaderNodeBsdfPrincipled'); x.inputs['Metallic'].default_value = 1; x.inputs['Base Color'].default_value = (.8, .5, .1, 1); g.links.new(x.outputs[0], e.inputs[0])
    g2 = bpy.data.node_groups.new('gold plate', 'ShaderNodeTree'); g2.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader'); e = g2.nodes.new('NodeGroupOutput'); x = g2.nodes.new('ShaderNodeGroup'); x.node_tree = g; g2.links.new(x.outputs[0], e.inputs[0])
    m = bpy.data.materials.new('grouped'); nt = m.node_tree; x = nt.nodes.new('ShaderNodeGroup'); x.node_tree = g2; nt.links.new(x.outputs[0], nt.nodes['Material Output'].inputs[0]); o = b.box('grouped', (1, 1, 1), round=.1, material=m); groups = len(bpy.data.node_groups)
    f = u.bake_set(o, None, out('group'), size=64); expect('metallic' in f, 'no map of the metal'); expect(_mean(f['metallic']).max() > .5 and pixels(f['color']).reshape(-1, 4)[:, 0].max() > .85, 'gold came out black'); expect(len(bpy.data.node_groups) <= groups + 1, 'copies of node groups are left behind')
    m = _green('mixed', Metallic=1.0); nt = m.node_tree; q = principled(m); w = nt.nodes.new('ShaderNodeBsdfPrincipled'); s = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(q.outputs[0], s.inputs[1]); nt.links.new(w.outputs[0], s.inputs[2]); nt.links.new(s.outputs[0], nt.nodes['Material Output'].inputs[0])
    for part, want in ((1.0, 0.0), (0.0, 1.0), (.25, .75)): s.inputs[0].default_value = part; near(channels.read(m, 'metallic'), want, .001, f'metal at a share of {part}')
    h = nt.nodes.new('ShaderNodeHoldout'); nt.links.new(h.outputs[0], nt.nodes['Material Output'].inputs[0]); expect(channels.unread(m) == ['Holdout'], f'{channels.unread(m)}')
    o = b.box('held', (1, 1, 1), round=.1, material=m); expect(flagged(u.bake_hero_asset(o, out('held/x'), faces=600, size=32, ao_samples=2, quiet=True)['notes'], 'cannot be read'), 'a shader that cannot be read was dropped in silence')


def _scene_state():
    sc, vl = bpy.context.scene, bpy.context.view_layer
    return {'engine': sc.render.engine, 'samples': sc.cycles.samples, 'world': sc.world, 'active': vl.objects.active, 'chosen': sorted(o.name for o in vl.objects if o.select_get()),
            'hidden': {o.name: (o.hide_viewport, o.hide_render, o.hide_get()) for o in vl.objects}, 'slots': {o.name: [s.material and s.material.name for s in o.material_slots] for o in vl.objects},
            'data': [sorted(x.name for x in k) for k in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.worlds)]}


@case('fault: a bake that breaks half way leaves the scene as it was, and one that works gives selection and renderer back')
def _():
    one, two = b.box('one', (1, 1, 1), round=.1, material=_green('one')), b.box('two', (1, 1, 1), round=.1, material=_green('two')); two.location.x = 2; lamp = b.box('bystander', (1, 1, 1)); lamp.location.x = 5; sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sc.cycles.samples = 77
    for o in bpy.context.view_layer.objects: o.select_set(o is lamp)
    bpy.context.view_layer.objects.active = lamp; was = _scene_state(); keep = u._saved
    def broken(img, path): raise OSError('the disk is full')
    for work in (lambda: u.bake_hero_asset([one, two], out('broken/x'), faces=1000, size=32, ao_samples=2, quiet=True), lambda: u.bake_set(one, two, out('broken/y'), size=32)):
        u._saved = broken
        try: work(); expect(False, 'nothing was raised')
        except OSError: pass
        finally: u._saved = keep
        now = _scene_state(); expect(now == was, f'changed: {[(k, was[k], now[k]) for k in was if was[k] != now[k]]}')
    u.bake_hero_asset([one, two], out('whole/x'), faces=1000, size=32, ao_samples=2, quiet=True); now = _scene_state(); expect(all(now[k] == was[k] for k in ('engine', 'samples', 'world', 'active', 'chosen')), 'a bake that worked did not give the scene back')


@case('parts that cannot be baked are refused in one sentence before anything is made; hidden ones and empty slots are baked and put back')
def _():
    good = b.box('good', (1, 1, 1), round=.1, material=_green('good')); empty = bpy.data.objects.new('empty', bpy.data.meshes.new('empty')); bpy.context.scene.collection.objects.link(empty); away = b.box('away', (1, 1, 1)); col = bpy.data.collections.new('shut'); bpy.context.scene.collection.children.link(col)
    for c in list(away.users_collection): c.objects.unlink(away)
    col.objects.link(away); bpy.context.view_layer.layer_collection.children['shut'].exclude = True; bpy.context.view_layer.update(); was = _scene_state()
    for bad, word in ((empty, 'no faces'), (away, 'view layer')):
        try: u.bake_hero_asset([good, bad], out('no/x'), faces=1000, size=32, quiet=True); expect(False, f'{bad.name} was taken')
        except ValueError as e: expect(word in str(e) and bad.name in str(e), str(e))
        expect(_scene_state() == was, f'{bad.name}: something was left behind')
    hid = b.box('hid', (1, 1, 1), round=.1); hid.location.x = 3; hid.data.materials.clear(); hid.data.materials.append(None); s = hid.modifiers.new('s', 'SUBSURF'); s.levels = s.render_levels = 2; hid.hide_viewport = True
    r = u.bake_hero_asset([good, hid], out('hid/x'), faces=1500, size=64, ao_samples=2, quiet=True); expect(not flagged(r['notes'], 'found nothing'), f'{r["notes"]}'); expect(len(hid.material_slots) == 1 and hid.material_slots[0].material is None, 'the empty slot of the detailed part was changed'); expect(hid.hide_viewport, 'the hidden part was left shown')


@case('light in a picture is taken out unasked only where it cannot be paint; a painted gradient is left and said')
def _():
    def lit(o, value):
        a = o.data.color_attributes.new('c', 'FLOAT_COLOR', 'POINT')
        for v in o.data.vertices: x = value(v); a.data[v.index].color = (.6 * x, .4 * x, .3 * x, 1)
        m = bpy.data.materials.new('painted'); n = m.node_tree.nodes.new('ShaderNodeVertexColor'); n.layer_name = 'c'; m.node_tree.links.new(n.outputs[0], principled(m).inputs['Base Color']); o.data.materials.clear(); o.data.materials.append(m); return o
    def lump(name):
        o = b.box(name, (1, 1, 1), round=.2); b.subdivide(o, 2, 2); b.bake(o); b.roughen(o, .16, 2.5); b.bake(o); return o
    a = lit(lump('sunlit'), lambda v: .25 + .75 * max(0, v.normal.dot(Vector((.4, -.3, .85)).normalized()))); r = u.bake_hero_asset(a, out('sun/x'), faces=2500, size=256, ao_samples=8, quiet=True); expect(r['light']['removed'], f'baked light stayed in: {r["light"]}')
    g = lit(lump('dipped'), lambda v: .2 + .8 * (v.co.z + .6) / 1.2); r = u.bake_hero_asset(g, out('dip/x'), faces=2500, size=256, ao_samples=8, quiet=True); expect(not r['light']['removed'], f'paint was taken for light: {r["light"]}')


@case('fault: a hero with files that are gone, a bare part, a pattern two groups deep, pointiness, or a normal map as sRGB is refused')
def _():
    o = round_one(); h = lambda *objs: mc.hero(list(objs) or [o], size=64, quiet=True)['notes']; tree = lambda: o.data.materials[0].node_tree; q = lambda: tree().nodes['Principled BSDF']; pic = lambda name: principled(o.data.materials[0]).inputs[name].links[0].from_node.image
    finished(o); expect(not h(), f'{h()}'); bare = b.box('knob', (.1, .1, .1), round=.01); u.unwrap(bare); expect(flagged(h(o, bare), 'without a material', 'knob'), 'a bare part beside a good one passed')
    lost = bpy.data.images.new('lost', 8, 8); lost.source = 'FILE'; lost.filepath = '/nowhere/lost.png'; lost.reload(); q().inputs['Roughness'].links[0].from_node.image = lost; expect(not lost.size[0] and flagged(h(), 'lost', 'cannot be read'), f'a missing file passed: {h()}')
    inner = bpy.data.node_groups.new('inner', 'ShaderNodeTree'); inner.interface.new_socket('V', in_out='OUTPUT', socket_type='NodeSocketFloat'); e = inner.nodes.new('NodeGroupOutput'); x = inner.nodes.new('ShaderNodeTexNoise'); inner.links.new(x.outputs[0], e.inputs[0])
    outer = bpy.data.node_groups.new('outer', 'ShaderNodeTree'); outer.interface.new_socket('V', in_out='OUTPUT', socket_type='NodeSocketFloat'); e = outer.nodes.new('NodeGroupOutput'); x = outer.nodes.new('ShaderNodeGroup'); x.node_tree = inner; outer.links.new(x.outputs[0], e.inputs[0])
    finished(o); x = tree().nodes.new('ShaderNodeGroup'); x.node_tree = outer; tree().links.new(x.outputs[0], q().inputs['Metallic']); expect(flagged(h(), 'still computes', 'noise'), f'noise two groups deep: {h()}')
    finished(o); x = tree().nodes.new('ShaderNodeNewGeometry'); tree().links.new(x.outputs['Pointiness'], q().inputs['Metallic']); expect(flagged(h(), 'still computes', 'geometry'), f'pointiness: {h()}')
    finished(o); x = tree().nodes.new('ShaderNodeFresnel'); tree().links.new(x.outputs[0], q().inputs['Metallic']); expect(flagged(h(), 'still computes', 'fresnel'), f'fresnel: {h()}')
    finished(o); q().inputs['Metallic'].default_value = .5; expect(flagged(h(), 'metallic is 0.50'), 'half a metal passed')
    finished(o); n = q().inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image; n.name = 'vase_normal'; n.colorspace_settings.name = 'sRGB'; expect(flagged(h(), 'read as sRGB'), f'a normal map as sRGB: {h()}')


@case('one object with two full sets of pictures has no overlap; light in a small part is found beside a large clean one')
def _():
    o = b.box('two', (1, 1, 1), round=.1); u.unwrap(o); ms = [finished(o) for _ in 'ab']; o.data.materials.clear(); [o.data.materials.append(m_) for m_ in ms]
    for m_ in ms:
        for n in m_.node_tree.nodes:
            if n.type == 'TEX_IMAGE': n.image = n.image.copy()
    half = len(o.data.polygons) // 2; q = b.box('other', (1, 1, 1), round=.1); u.unwrap(q); both = []
    import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); n0 = len(bm.faces); bm.from_mesh(q.data); bm.faces.ensure_lookup_table()
    for i, f_ in enumerate(bm.faces): f_.material_index = i >= n0
    bm.to_mesh(o.data); bm.free(); r = mc.hero([o], size=64, quiet=True); expect(r['overlap'] < .01 and not flagged(r['notes'], 'claimed by more than one'), f'{r}')
    small, sunny = painted_ball(lambda n: .25 + .75 * max(0, n.dot((.4, -.5, .77)))); big, plain = painted_ball(lambda n: 1); m_ = bpy.data.materials.new('shared'); b.subdivide(big, 1, 1); b.bake(big); part, r = mc.worst_light(sunny, {m_: []}); expect(part is None, 'no wearer')
    for x in (small, big): x.data.materials.clear(); x.data.materials.append(m_)
    side = sunny.size[0]; mix = bpy.data.images.new('mix', 2 * side, side); a, c = (np.array(i.pixels[:], np.float32).reshape(side, side, 4) for i in (sunny, plain)); mix.pixels.foreach_set(np.concatenate([a, c], 1).ravel())
    for x, at in ((small, 0), (big, .5)):
        for l in x.data.uv_layers.active.data: l.uv.x = l.uv.x / 2 + at
    part, r = mc.worst_light(mix, {m_: [big, small]}); expect(part == small and r['lit'], f'{part}: {r}')
    small.scale = (.3,) * 3; bpy.context.view_layer.update(); part, r = mc.worst_light(mix, {m_: [big, small]}); expect(not r['lit'], f'a small part whose stains happen to lie on one side condemned the asset: {part}, {r}')
    big.scale = (.1,) * 3; bpy.context.view_layer.update(); part, r = mc.worst_light(mix, {m_: [big, small]}); expect(r['lit'], f'light over nearly the whole asset went unnoticed: {part}, {r}')


@case('a light mesh that was given comes back with its own points and its modifiers counted; a mirrored part and one with a parent bake whole')
def _():
    o = b.box('a', (1, 1, 1), round=.15, material=_green('g')); low = b.box('mine', (1, 1, 1), round=.12, segments=1); b.bake(low); n = len(low.data.vertices); s = low.modifiers.new('s', 'SUBSURF'); s.levels = s.render_levels = 3; count = len(low.data.polygons)
    try: u.bake_hero_asset(o, out('given/x'), faces=count * 4, low=low, size=32, quiet=True); expect(False, 'its modifiers were not counted')
    except ValueError as e: expect('the light meshes given have' in str(e), str(e))
    low.modifiers.clear(); r = u.bake_hero_asset(o, out('given/x'), faces=2000, low=low, size=64, ao_samples=2, quiet=True); expect(r['parts'] == [low] and len(low.data.vertices) == n and low.data.uv_layers and low.data.materials[0]['source'] == 'g', f'{r["parts"]}, {len(low.data.vertices)} of {n} points')
    p_ = bpy.data.objects.new('p', None); bpy.context.scene.collection.objects.link(p_); p_.scale = (1.5, 1, .7); m_ = b.box('mirrored', (1, .6, .4), round=.08, at=(3, 0, 0), material=_green('m')); m_.scale.x = -1; k = b.box('child', (.6, .5, .5), round=.08, material=_green('k')); k.parent = p_; k.location = (-2, 0, 0); k.rotation_euler = (.4, .5, .3)
    r = u.bake_hero_asset([m_, k], out('placed/x'), faces=2000, size=128, ao_samples=2, quiet=True); expect(not flagged(r['notes'], 'found nothing'), f'{r["notes"]}'); c = pixels(r['files']['color']).reshape(-1, 4)
    for l in r['parts']: a = c[u._where(l, 128), 1]; expect(np.percentile(a, 2) > .7, f'{l.name}: black in it ({np.percentile(a, 2):.2f})')


@case('unwrapping a plain rounded box packs it in seconds, with the gap that was asked for')
def _():
    import time, quads
    low = quads.remesh(b.box('leaf', (1, 1, 1), round=.1), 600, quiet=True); t = time.time(); u.unwrap_together([low]); t = time.time() - t; expect(t < 60, f'{t:.0f} seconds'); used = (u._cover([low], 512) > 0).mean(); expect(used > .4, f'only {used:.0%} of the picture is used')


@case('a polished eye with a little unevenness passes, one that is a single grey does not; light is measured over a whole model')
def _():
    g = np.random.default_rng(3).random((64, 64)).astype(np.float32); o = round_one(); h = lambda: mc.hero([o], size=64, quiet=True)['notes']
    finished(o, rough=.043 + .015 * g); expect(not flagged(h(), 'hardly varies'), f'a quarter of its value up and down: {h()}'); finished(o, rough=.05 + .001 * g); expect(flagged(h(), 'hardly varies'), 'one grey'); finished(o, rough=.6 + .015 * g); expect(flagged(h(), 'hardly varies'), 'a rough thing with the same spread shows nothing')
    sun = lambda n: .25 + .75 * max(0, n.dot((.4, -.5, .77))); small, lit = painted_ball(sun); small.scale = (.1,) * 3; bpy.context.view_layer.update(); large, clean = painted_ball(lambda n: 1); expect(u.baked_light(small, lit)['lit'], 'a sunlit ball')
    side = lit.size[0]; both = bpy.data.images.new('both', 2 * side, side); both.pixels.foreach_set(np.concatenate([np.array(i.pixels[:], np.float32).reshape(side, side, 4) for i in (lit, clean)], 1).ravel())
    for o, at in ((small, 0), (large, .5)):
        for l in o.data.uv_layers.active.data: l.uv.x = l.uv.x / 2 + at
    few = u.baked_light([small, large], both); expect(u.baked_light(small, both)['lit'] and few['share'] < .1, f'one hundredth of the surface decides over the whole: {few}'); small.scale = (1,) * 3; bpy.context.view_layer.update(); expect(u.baked_light([small, large], both)['ratio'] > 1.3, 'half the surface in sunlight counts')


@case('tufts that were smoothed away leave no normal lying almost flat, which would catch the light as a speck')
def _():
    import bmesh
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    balls = []
    for d in (4, 6): bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=d, radius=1); balls.append(bpy.data.meshes.new('ball')); bm.to_mesh(balls[-1]); bm.free()
    ends = [Vector(v.co) for v in balls[0].vertices]; k = KDTree(len(ends)); [k.insert(p, i) for i, p in enumerate(ends)]; k.balance(); o = bpy.data.objects.new('bobble', balls[1]); bpy.context.collection.objects.link(o); o.data.materials.append(_green('wool'))
    for v in o.data.vertices: v.co = v.co.normalized() * .07 * (1 + .22 * max(0, 1 - k.find(v.co.normalized())[2] / .05))
    o.data.update(); r = u.bake_hero_asset(o, out('tuft/x'), faces=600, size=512, ao_samples=2, quiet=True); l = r['parts'][0]; expect(l.get('smoothed'), 'the tufts were not smoothed away: the test shows nothing')
    a = pixels(r['files']['normal']).reshape(512, 512, 4)[::-1].reshape(-1, 4)[u._where(l, 512)][:, :3] * 2 - 1; lean = np.degrees(np.arccos(np.clip(a[:, 2] / np.linalg.norm(a, axis=1), -1, 1)))
    expect(lean.max() < 47 and np.percentile(lean, 90) > 25, f'normals lean {np.percentile(lean, 90):.0f} and at most {lean.max():.0f} degrees')
@case('fault: a bake that breaks gives a light mesh that was passed in back, with its materials; objects in an excluded collection keep their render switch')
def _():
    high = b.box('body', (1, 1, 1), round=.1, material=_green('skin')); light = b.box('cage', (1, 1, 1), round=.08, segments=1); b.bake(light); m_ = _green('own'); light.data.materials.append(None); light.material_slots[0].link = 'OBJECT'; light.material_slots[0].material = m_
    group = light.vertex_groups.new(name='bone'); group.add([0, 1], 1, 'REPLACE'); me = light.data; aside = bpy.data.collections.new('aside'); bpy.context.scene.collection.children.link(aside); far = b.box('far', (1, 1, 1)); far.users_collection[0].objects.unlink(far); aside.objects.link(far)
    bpy.context.view_layer.layer_collection.children['aside'].exclude = True; was = _scene_state(); keep = u._saved
    def broken(img, path): raise OSError('the disk is full')
    u._saved = broken
    try: u.bake_hero_asset([high], out('given/x'), low={high: light}, faces=1000, size=32, ao_samples=2, quiet=True); expect(False, 'nothing was raised')
    except OSError: pass
    finally: u._saved = keep
    expect('cage' in bpy.data.objects, 'the light mesh that was passed in is gone from the file'); now = _scene_state(); expect(light.data == me and now == was, f'changed: {[(k, was[k], now[k]) for k in was if was[k] != now[k]]}')
    expect(light.material_slots[0].link == 'OBJECT' and light.material_slots[0].material == m_ and len(light.vertex_groups) == 1, 'its material or its weights are gone'); expect(not far.hide_render, 'a bake that broke left an object in an excluded collection switched off')
    u.bake_hero_asset([high], out('given/x'), low={high: light}, faces=1000, size=32, ao_samples=2, quiet=True); expect(not far.hide_render, 'a bake that worked left an object in an excluded collection switched off')


@case('fault: a part in a hidden collection is refused by the name of the collection, before anything is made; one that is open another way is not')
def _():
    o = b.box('ball', (1, 1, 1), round=.1); o.users_collection[0].objects.unlink(o); c = bpy.data.collections.new('Details'); bpy.context.scene.collection.children.link(c); c.objects.link(o); layer = bpy.context.view_layer.layer_collection.children['Details']; was = _scene_state()
    for thing, switch in ((layer, 'hide_viewport'), (c, 'hide_viewport'), (c, 'hide_render')):
        setattr(thing, switch, True)
        try: u.bake_hero_asset([o], out('shut/x'), faces=500, size=32, quiet=True); expect(False, f'{switch}: nothing was raised')
        except ValueError as e: expect('Details' in str(e) and 'hidden' in str(e), f'{switch}: {e}')
        finally: setattr(thing, switch, False)
    expect(_scene_state() == was, 'the refusal left something behind'); c.hide_render = True; bpy.context.scene.collection.objects.link(o); expect(u._shut(o, bpy.context.view_layer.layer_collection) is None, 'an object that is also in an open collection was refused')


@case('built again to the same files: the old light parts step aside, the new pictures are shown; a build that breaks leaves the pictures of the one before')
def _():
    m_ = _green('stuff'); parts = [b.box('box', (1, 1, 1), round=.1, material=m_), b.box('lid', (1, 1, .2), round=.05, material=m_)]; parts[1].location.z = .7; at = out('again/x'); more = dict(faces=1000, size=32, ao_samples=2, quiet=True)
    one = u.bake_hero_asset(parts, at, **more); principled(m_).inputs['Base Color'].default_value = (.8, .05, .05, 1); two = u.bake_hero_asset(parts, at, **more)
    expect(all(o.hide_render and not o.get('hero') for o in one['parts']) and flagged(two['notes'], '2 light parts of the last build'), f"the old parts are still in the asset: {two['notes']}")
    marked = [o for o in bpy.context.scene.objects if o.get('hero')]; expect(sorted(o.name for o in marked) == sorted(o.name for o in two['parts']), f'{marked}')
    img = next(n.image for n in two['parts'][0].data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.filepath.endswith('_color.png')); px = np.array(img.pixels[:]).reshape(-1, 4).mean(0); expect(px[0] > 3 * px[1], f'the picture of the build before is still shown: {px}')
    open_ = bpy.data.images.load(two['files']['ao'], check_existing=True); first = open_.pixels[0]
    with u._new_pictures(at) as (draft, put):
        i = bpy.data.images.new('black', 8, 8); u._saved(i, draft + '_ao.png'); put({'ao': draft + '_ao.png'})
    expect(first > .3 and open_.pixels[0] < .01, f'a picture that was open still shows what it was: {first} and {open_.pixels[0]}')
    read_ = lambda: {f: open(f, 'rb').read() for f in two['files'].values()}; was = read_(); keep = u._saved; done = []
    def third(img, path):
        done.append(path)
        if len(done) == 3: raise OSError('the disk is full')
        return keep(img, path)
    u._saved = third; principled(m_).inputs['Roughness'].default_value = .1
    try: u.bake_hero_asset(parts, at, **more); expect(False, 'nothing was raised')
    except OSError: pass
    finally: u._saved = keep
    expect(read_() == was, 'a build that broke replaced pictures of the one before'); expect(sorted(f for f in os.listdir(out('again')) if f != 'sub') == sorted(os.path.basename(f) for f in two['files'].values()), f"left behind: {os.listdir(out('again'))}")
    q = b.box('urn', (1, 1, 1), round=.1); other = u.bake_hero_asset([q], out('again/sub/x'), **more); names = {o['hero asset'] for r_ in (two, other) for o in r_['parts']}; expect(len(names) == 2, f'two assets with the same file name count as one: {names}')
    q['hero'] = 'pbr_ultra'; q['hero asset'] = 'the urn'; third_ = u.bake_hero_asset([q], out('again/sub/y'), **more); expect(third_['parts'][0]['hero asset'] == 'the urn', third_['parts'][0]['hero asset'])


@case('light parts hang where the detailed ones hang: on a hinge, on a slanted parent, on the light part of their parent')
def _():
    body = b.box('body', (1, 1, 1), round=.1); lid = b.box('lid', (1, 1, .2), round=.05); knob = b.box('knob', (.2, .2, .2), round=.03); hinge = bpy.data.objects.new('hinge', None); bpy.context.scene.collection.objects.link(hinge)
    body.rotation_euler = (.2, .3, .1); body.scale = (1, 1.4, .8); hinge.parent = body; hinge.location = (0, .5, .5); hinge.rotation_euler.x = .4; lid.parent = hinge; lid.location = (0, -.5, .1); knob.parent = lid; knob.location = (0, 0, .2); bpy.context.view_layer.update()
    mids = lambda o: [sum((o.matrix_world @ v.co for v in o.data.vertices), o.location * 0) / len(o.data.vertices)][0]; was = [mids(o) for o in (body, lid, knob)]
    r = u.bake_hero_asset([body, lid, knob], out('hang/x'), faces=2000, size=32, ao_samples=2, quiet=True); bl, ll, kl = r['parts']; expect(bl.parent is None and ll.parent == hinge and kl.parent == ll, f'{[o.parent for o in r["parts"]]}')
    expect(max((mids(o) - w).length for o, w in zip(r['parts'], was)) < .02, f'a part moved: {[(mids(o) - w).length for o, w in zip(r["parts"], was)]}'); expect(flagged(r['notes'], 'hinge still hangs on the detailed body'), f"{r['notes']}")
    at = mids(kl); hinge.rotation_euler.x = 1.2; bpy.context.view_layer.update(); expect((mids(kl) - at).length > .2 and (mids(kl) - mids(knob)).length < .02, 'opening the lid leaves its knob behind')


@case('fault: tinted glass is named, glass keeps its own bending; a number that comes from a node is a number, whatever group or reroute it passes')
def _():
    m_ = _green('tinted'); nt = m_.node_tree; v = nt.nodes.new('ShaderNodeVolumeAbsorption'); nt.links.new(v.outputs[0], nt.get_output_node('CYCLES').inputs['Volume']); notes = []; u._left_out({m_}, notes); expect(flagged(notes, 'filled with', 'Absorption'), f'{notes}')
    g = bpy.data.materials.new('gem'); x = g.node_tree.nodes.new('ShaderNodeBsdfGlass'); x.inputs['IOR'].default_value = 2.4; g.node_tree.links.new(x.outputs[0], g.node_tree.get_output_node('CYCLES').inputs['Surface']); expect(abs(channels.read(g, 'IOR') - 2.4) < 1e-6, f"{channels.read(g, 'IOR')}")
    def fed(name, value, how):
        k = _green('fed'); nt = k.node_tree; s = principled(k).inputs[name]; n = nt.nodes.new('ShaderNodeValue'); n.outputs[0].default_value = value; src = n.outputs[0]
        if how == 'reroute': q = nt.nodes.new('NodeReroute'); nt.links.new(src, q.inputs[0]); src = q.outputs[0]
        if how == 'group':
            t = bpy.data.node_groups.new('kit', 'ShaderNodeTree'); t.interface.new_socket('in', in_out='INPUT', socket_type='NodeSocketFloat'); t.interface.new_socket('out', in_out='OUTPUT', socket_type='NodeSocketFloat'); a, z = t.nodes.new('NodeGroupInput'), t.nodes.new('NodeGroupOutput'); t.links.new(a.outputs[0], z.inputs[0])
            q = nt.nodes.new('ShaderNodeGroup'); q.node_tree = t; nt.links.new(src, q.inputs[0]); src = q.outputs[0]
        nt.links.new(src, s); return k
    for how in ('direct', 'reroute', 'group'):
        for name, kind, value in (('Alpha', 'alpha', 1.0), ('Coat Weight', 'Coat Weight', 0.0), ('Transmission Weight', 'transmission', .25)): got = channels.read(fed(name, value, how), kind); expect(got == value, f'{name} {value} {how}: read as {got}')
    k = _green('rgb'); n = k.node_tree.nodes.new('ShaderNodeRGB'); n.outputs[0].default_value = (.2, .4, .6, 1); k.node_tree.links.new(n.outputs[0], principled(k).inputs['Base Color']); expect(np.allclose(channels.read(k, 'color'), (.2, .4, .6)), f"{channels.read(k, 'color')}")
    k.node_tree.links.new(n.outputs[0], principled(k).inputs['Roughness']); expect(abs(channels.read(k, 'roughness') - .37196) < 1e-4, f"a colour as a number: {channels.read(k, 'roughness')}")
    k = _green('worked out'); x = k.node_tree.nodes.new('ShaderNodeMath'); x.operation = 'MAXIMUM'; x.inputs[0].default_value = 1; x.inputs[1].default_value = .3; k.node_tree.links.new(x.outputs[0], principled(k).inputs['Alpha']); expect(channels.read(k, 'alpha') == channels.VARIES, 'a Math node is a sum, not a number')
    r = u.bake_hero_asset([b.box('solid', (1, 1, 1), round=.1, material=k)], out('even/x'), faces=500, size=32, ao_samples=2, quiet=True); expect('alpha' not in r['files'], 'a picture that is white all over was kept'); expect(principled(r['parts'][0].data.materials[0]).inputs['Alpha'].default_value == 1 and not principled(r['parts'][0].data.materials[0]).inputs['Alpha'].is_linked, 'the solid thing is not solid')


main()
