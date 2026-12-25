"""Turn a folder of downloaded maps into a correct material, whatever the site called the files.

    import pbr
    mat = pbr.material('textures/wood_table_001', size=1.2)      # the photo covers 1.2 m
    pbr.box_uv(obj, 1.0)                                         # UVs in metres, so size= is true on every object
    obj.data.materials.append(mat)
"""
import os, re
import bpy
from nodes import Nodes

EXT = ('.png', '.jpg', '.jpeg', '.exr', '.tif', '.tiff', '.webp')
KINDS = [                                            # first match wins, so the specific names come first
    ('normal_dx', r'(nor(mal)?[_-]?dx|normaldx|directx)'), ('normal', r'(nor(mal)?[_-]?(gl|ogl)|normalgl|normal|(^|[_-])nor([_-]|$)|(^|[_-])nrm)'),
    ('arm', r'(^|[_-])arm([_-]|$)'), ('orm', r'(^|[_-])orm([_-]|$)'),
    ('ao', r'(ambient[_-]?occlusion|(^|[_-])ao([_-]|$)|(^|[_-])occ)'), ('rough', r'(rough)'), ('gloss', r'(gloss|smoothness)'),
    ('metal', r'(metal)'), ('height', r'(disp|height|bump)'), ('alpha', r'(opacity|alpha|mask)'), ('emit', r'(emiss|emit)'),
    ('color', r'(base[_-]?colou?r|albedo|diff|colou?r|(^|[_-])col([_-]|$))')]


def find_maps(folder):
    maps = {}
    for f in sorted(os.listdir(folder)):
        stem, ext = os.path.splitext(f.lower())
        if ext not in EXT or 'preview' in stem or 'thumb' in stem: continue
        for kind, pat in KINDS:
            if re.search(pat, stem):
                maps.setdefault(kind, os.path.join(folder, f)); break
    return maps


def material(folder, name=None, size=1.0, mapping='UV', tint=None, tint_amount=0.5, rough=(0.0, 1.0), normal=1.0, height=0.01, ao=0.6, displace=False, rotate=0.0):
    """size: how many metres one repeat covers. mapping 'UV' (use box_uv first) or 'BOX' (no UVs needed; blends three projections, and uses
    the height map for relief because a normal map is only right with UVs). rough=(lo, hi) stretches the roughness map.
    height: relief in metres, for bump or, with displace=True, real displacement in Cycles on a finely subdivided mesh."""
    maps = find_maps(folder)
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
    """Texture pixels per metre on this object. Aim for about 1.5 to 2 x the pixels per metre the final render shows; keep props within 2 x of each other."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(obj.data); uv = bm.loops.layers.uv.active
    a3 = a2 = 0
    for f in bm.faces:
        a3 += f.calc_area(); l = [x[uv].uv for x in f.loops]
        a2 += abs(sum(l[i].x * l[(i + 1) % len(l)].y - l[(i + 1) % len(l)].x * l[i].y for i in range(len(l)))) / 2
    bm.free()
    return (a2 / a3) ** 0.5 * pixels / size if a3 else 0
