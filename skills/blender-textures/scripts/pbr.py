"""Turn a folder of downloaded maps into a correct material, whatever the site called the files.

    import pbr
    mat = pbr.material('textures/wood_table_001', size=1.2)      # the photo covers 1.2 m
    pbr.box_uv(obj, 1.0)                                         # UVs in metres, so size= is true on every object
    obj.data.materials.append(mat)
"""
import os, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'pbr.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from nodes import Nodes

EXT = ('.png', '.jpg', '.jpeg', '.exr', '.tif', '.tiff', '.webp')
NOISE = r'(\d+k|\d+|jpg|jpeg|png|exr|tif|tiff|webp|gl|ogl|opengl)'
KINDS = [                                            # matched against whole words at the END of the file name, pairs of words first
    ('normal_dx', r'((nor|normal|nrm|norm) (dx|directx)|normaldx)'), ('normal', r'((nor|normal|nrm|norm) (gl|ogl|opengl)|normalgl|normal|nor|nrm|norm|nmap)'),
    ('arm', r'arm'), ('orm', r'(orm|occlusion ?roughness ?metal(lic|ness)?)'),
    ('ao', r'(ambient ?occlusion|ao|occ|occlusion)'), ('rough', r'(rough|roughness|rgh)'), ('gloss', r'(gloss|glossiness|smoothness)'),
    ('metal', r'(metal|metallic|metalness|mtl)'), ('height', r'(disp|displacement|height|bump|dsp)'), ('alpha', r'(opacity|alpha|mask)'),
    ('emit', r'(emission|emissive|emit)'), ('color', r'(base ?colou?r|albedo|diff|diffuse|colou?r|col|base)')]

UNREAL = {'d': 'color', 'bc': 'color', 'c': 'color', 'n': 'normal', 'r': 'rough', 'm': 'metal', 'h': 'height', 'e': 'emit', 'o': 'ao', 'orm': 'orm', 'arm': 'arm'}


def kind(filename):
    """Which map a file is: 'color', 'normal', 'normal_dx', 'rough', 'metal', 'ao', 'arm', 'orm', 'gloss', 'height', 'alpha', 'emit' or None.
    Only the END of the name is read, word by word, because the asset's own name comes first and is often one of these words:
    metal_plate_diff_2k.jpg is a colour map, rough_plaster_nor_gl_2k.exr a normal map, and Metal032.png (ambientCG's preview) is neither."""
    stem = os.path.splitext(os.path.basename(filename))[0]
    words = re.sub(r'[^A-Za-z0-9]+', ' ', re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', stem)).lower().split()
    while len(words) > 1 and re.fullmatch(NOISE, words[-1]) and not (words[-1] in ('gl', 'ogl', 'opengl') and re.fullmatch(r'(nor|normal|nrm|norm)', words[-2])): words.pop()
    if len(words) > 2 and words[0] == 't' and words[-1] in UNREAL: return UNREAL[words[-1]]      # T_Crate_D, T_Crate_N, T_Crate_ORM
    for i in range(len(words) - 1, -1 if len(words) == 1 else 0, -1):       # never the first of several words: that is the asset's name
        for text in (' '.join(words[i - 2:i + 1]) if i > 2 else None, ' '.join(words[i - 1:i + 1]) if i > 1 else None, words[i]):
            for k, pat in KINDS:
                if text and re.fullmatch(pat, text): return k
        if not re.fullmatch(NOISE, words[i]): break       # only sizes and formats may stand after the map's name
    return None


def find_maps(folder):
    maps = {}
    for f in sorted(os.listdir(folder)):
        ext = os.path.splitext(f.lower())[1]
        if ext not in EXT or 'preview' in f.lower() or 'thumb' in f.lower(): continue
        k = kind(f)
        if k: maps.setdefault(k, os.path.join(folder, f))
    return maps


def material(folder, name=None, size=1.0, mapping='UV', tint=None, tint_amount=0.5, rough=(0.0, 1.0), normal=1.0, height=0.01, ao=None, displace=False, rotate=0.0):
    """size: how many metres one repeat covers. mapping 'UV' (use box_uv first) or 'BOX' (no UVs needed; blends three projections, and uses
    the height map for relief because a normal map is only right with UVs). rough=(lo, hi) stretches the roughness map.
    height: relief in metres, for bump or, with displace=True, real displacement in Cycles on a finely subdivided mesh.
    ao: how strongly the occlusion map darkens the colour. Left alone it is 0 in Cycles, which traces occlusion itself, and 0.6 in Eevee."""
    maps = find_maps(folder)
    if ao is None: ao = 0.0 if bpy.context.scene.render.engine == 'CYCLES' else 0.6      # Cycles works occlusion out itself; a map on top darkens twice
    if 'color' not in maps: raise ValueError(f'no colour map found in {folder}: {sorted(os.listdir(folder))}')
    n = Nodes(name or os.path.basename(os.path.normpath(folder)))
    co = n.add('TexCoord').outputs['UV' if mapping == 'UV' else 'Object']
    k = 1.0 / size
    co = n.scaled(k, k, k, (0, 0, rotate), co)

    def image(kind, color=False):
        img = bpy.data.images.load(maps[kind], check_existing=True)
        img.colorspace_settings.name = 'sRGB' if color else 'Non-Color'          # the most common mistake: data maps read as colours
        t = n.add('TexImage', {'Vector': co}, image=img)
        if mapping == 'BOX': t.projection, t.projection_blend = 'BOX', 0.25
        return t.outputs['Color']

    def channel(sock, i): return n.add('SeparateColor', {'Color': sock}).outputs[i]
    base, r, metal, occ, nrm, alpha = image('color', True), 0.6, 0.0, None, None, None
    for pack in ('arm', 'orm'):                      # both store occlusion, roughness, metalness in red, green, blue
        if pack in maps:
            s = image(pack); occ, r, metal = channel(s, 0), channel(s, 1), channel(s, 2)
    if 'rough' in maps: r = image('rough')
    elif 'gloss' in maps: r = n.math('SUBTRACT', 1.0, image('gloss'))
    if 'metal' in maps: metal = image('metal')
    if 'ao' in maps: occ = image('ao')
    if tint: base = n.mix(tint_amount, base, tint, 'COLOR')
    if occ is not None and ao: base = n.mix(ao, base, n.mix(occ, '#000000', '#ffffff'), 'MULTIPLY')
    if rough != (0.0, 1.0) and not isinstance(r, float): r = n.math('ADD', n.math('MULTIPLY', r, rough[1] - rough[0]), rough[0])
    bump = None
    if mapping == 'UV' and ('normal' in maps or 'normal_dx' in maps):
        s = image('normal' if 'normal' in maps else 'normal_dx')
        if 'normal' not in maps:                     # DirectX maps have green upside down
            sep = n.add('SeparateColor', {'Color': s})
            s = n.add('CombineColor', {0: sep.outputs[0], 1: n.math('SUBTRACT', 1.0, sep.outputs[1]), 2: sep.outputs[2]}).outputs[0]
        nrm = n.add('NormalMap', {'Color': s, 'Strength': normal}).outputs[0]
    elif 'height' in maps and not displace:
        bump = (image('height'), height)
    if 'alpha' in maps: alpha = image('alpha')
    more = {}
    if alpha is not None: more['alpha'] = alpha
    if 'emit' in maps: more.update(emission=image('emit', True), glow=1.0)
    m = n.bsdf(base, rough=r, metal=metal, normal=nrm, bump=bump, **more)
    if displace and 'height' in maps:
        d = n.add('Displacement', {'Height': image('height'), 'Midlevel': 0.5, 'Scale': height})
        n.nt.links.new(d.outputs[0], n.out.inputs['Displacement'])
        m.displacement_method = 'BOTH'
    return m


def box_uv(obj, metres=1.0, layer='UVMap'):
    """Project UVs from the six sides in real units: one UV unit = `metres`. Gives every object the same texture density. Seams land on hard
    edges, which suits furniture, buildings, rocks and props; faces and cloth need a proper unwrap."""
    mesh = obj.data
    uv = mesh.uv_layers.get(layer) or mesh.uv_layers.new(name=layer)
    mesh.uv_layers.active = uv
    s = obj.matrix_world.to_scale()
    for p in mesh.polygons:
        a = max(range(3), key=lambda i: abs(p.normal[i]))
        u, v = ((1, 2), (0, 2), (0, 1))[a]
        flip = -1 if (p.normal[a] < 0) != (a == 1) else 1
        for li in p.loop_indices:
            c = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = (flip * c[u] * s[u] / metres, c[v] * s[v] / metres)
    return obj


def texel_density(obj, pixels, size=1.0):
    """Texture pixels per metre on this object, at its real size (the object's scale is counted). Common targets for games: 256 seen from
    above, 512 third person, 1024 first person. For a render, aim for 1.5 to 2 x the pixels per metre the picture shows. Keep neighbours
    within 2 x of each other."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.transform(obj.matrix_world.to_3x3().to_4x4()); uv = bm.loops.layers.uv.active
    if uv is None: bm.free(); return 0
    a3 = a2 = 0
    for f in bm.faces:
        a3 += f.calc_area(); l = [x[uv].uv for x in f.loops]
        a2 += abs(sum(l[i].x * l[(i + 1) % len(l)].y - l[(i + 1) % len(l)].x * l[i].y for i in range(len(l)))) / 2
    bm.free()
    return (a2 / a3) ** 0.5 * pixels / size if a3 else 0
