"""A modular kit: pieces that meet on a grid, wear one trim sheet and are placed as instances.

    import kit
    kit.trim()                                       # the one sheet and its one material, 'kit trim'
    p = kit.make('wall_window')                      # a piece's mesh object, its origin at the centre of its cell's floor
    made = kit.place('''
    house a at 0,0
    level 0
      ###
      ###
      south .D.  north .W.  west .W  east W.
    roof 0..2 0..1 at 1 ridge x
    ''')                                             # instances that share their meshes; made.list is what a script or Godot needs

A cell is 2 by 2 m and a storey 3 m. A piece's origin is the middle of its cell at the level of that storey's floor, so that a quarter turn
keeps it in its cell; the cell's corners are on the grid. Level 0's floor is BASE (0.3 m) above the ground. Every wall piece is cut at the
same heights and at the same places along it, whether it has an opening there or not: that is why any two can meet without a T join. Faces
that touch a neighbour are left out, and the sides with open edges are written on the piece (obj['kit seams']). Numbers, and why:
research_notes/Modular kits in the repository."""
import math, random, re, types
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'kit.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import bmesh
import numpy as np
from mathutils import Matrix, Vector
import house

CELL, STOREY, BASE = 2.0, 3.0, 0.3
HALF = CELL / 2
THICK, PROUD = 0.30, 0.06                  # the wall, and how far its face stands back from the cell's line: plinth, band, sill and quoins fit in it
IN = PROUD + THICK                         # the inner face, measured from the cell's line
OPEN = 1.0                                 # every opening is this wide, centred on its two metres
SILL, HEAD = 0.9, 2.1
ALONG = (-HALF, -OPEN / 2, OPEN / 2, HALF)
# (height over the storey's floor, how far the outer face stands back there, the strip of the face from here up)
GROUND = [(-BASE, 0.0, 'stone'), (0.0, 0.0, 'stone'), (0.10, 0.0, 'trim'), (0.16, PROUD, 'plaster'), (SILL, PROUD, 'plaster'), (1.5, PROUD, 'plaster'),
          (HEAD, PROUD, 'plaster'), (2.82, PROUD, 'trim'), (2.86, 0.0, 'trim'), (2.94, 0.0, 'trim'), (2.98, PROUD, 'plaster'), (STOREY, PROUD, None)]
UPPER = [(0.0, PROUD, 'plaster')] + GROUND[4:]
PITCH, SLAB, EAVE, VERGE = 45.0, 0.14, 0.40, 0.30          # of the roof: degrees, thickness measured upright, and how far it oversails
TURNS = (0, 90, 180, 270)

# ---------------------------------------------------------------- the trim sheet
PIXELS, SHEET = 256, (512, 4096)           # pixels a metre; the sheet is one cell wide, so every strip repeats from piece to piece
GUTTER = 6
STRIPS = [  # name, height in metres, colour, pattern, and the colour it turns in toon shade: change them here, or hand kit.trim() a list of your own
    ('plaster', 1.5, '#efe2c4', 'plaster', '#bdb4c0'), ('plaster_b', 1.5, '#d9a48a', 'plaster', '#a98488'), ('tile', 1.75, '#b4533f', 'tiles', '#87454a'),
    ('tile_b', 1.75, '#55708a', 'tiles', '#43516c'), ('timber', 1.75, '#7a5236', 'boards', '#58414a'), ('stone', 0.5, '#a59c8c', 'blocks', '#7d7884'),
    ('trim', 0.25, '#cbbfa6', 'plain', '#9f97a2'), ('paint', 1.0, '#3f7270', 'boards', '#31535d'), ('paint_b', 1.0, '#9a4f47', 'boards', '#713c46'),
    ('glass', 1.0, '#7fa8c4', 'glass', '#566a7f'), ('metal', 0.25, '#4a505a', 'plain', '#373b48')]
SHADE = (.76, .73, .80)                    # the shade of a strip that names none: this share of its red, green and blue
FITTINGS = {'wood': 'timber', 'stone': 'trim', 'door': 'paint', 'glass': 'glass', 'metal': 'metal', 'cloth': 'trim'}     # house.py's names on our sheet


def _rgb(c): return np.array([int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def _noise(h, w, cells_x, cells_y, rng):
    """Soft noise that repeats across the width."""
    g = rng.random((cells_y + 1, cells_x))
    x = np.arange(w) / w * cells_x; y = np.arange(h) / h * cells_y
    ix, iy = x.astype(int), y.astype(int); fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = g[iy][:, ix % cells_x], g[iy][:, (ix + 1) % cells_x]; c, d = g[iy + 1][:, ix % cells_x], g[iy + 1][:, (ix + 1) % cells_x]
    return (a * (1 - fx) + b * fx) * (1 - fy[:, None]) + (c * (1 - fx) + d * fx) * fy[:, None]


def _paint(pattern, colour, metres, rng):
    """One strip, bottom row first: flat colour and a few drawn lines, as a painted town has them. No light is in it."""
    h, w = round(metres * PIXELS), SHEET[0]; base = _rgb(colour); px = np.ones((h, w, 3)) * base
    z = (np.arange(h) / PIXELS)[:, None] * np.ones((1, w)); x = np.ones((h, 1)) * (np.arange(w) / PIXELS)[None, :]
    if pattern == 'plaster':
        soft = _noise(h, w, 5, max(2, round(metres * 2.5)), rng) - .5
        soft *= np.clip((np.minimum(x, CELL - x) - .08) / .12, 0, 1)       # flat at the sides, so that any plaster strip meets any other
        px *= 1 + np.where(soft > .26, .025, 0)[..., None] - np.where(soft < -.28, .03, 0)[..., None]
    elif pattern == 'tiles':
        course, wide = .25, .2; row = (z / course).astype(int); u = x / wide + (row % 2) * .5; col = u.astype(int) % 10; up = z / course % 1
        px *= 1 + (rng.random((row.max() + 1, 10))[row, col] - .5)[..., None] * .22
        round_ = .22 * (2 * (u % 1) - 1) ** 2                                   # each tile ends in a low curve
        px[up < round_ + .09] *= .62
        px[(up >= round_ + .09) & (up < round_ + .2)] *= 1.12
        px[(u % 1 < .06) & (up < .6)] *= .75
    elif pattern == 'blocks':
        course = metres / 2; row = (z / course).astype(int); u = x / .5 + (row % 2) * .5; col = u.astype(int) % 4
        px *= 1 + (rng.random((row.max() + 1, 4))[row, col] - .5)[..., None] * .18
        px[(z % course < .018) | (u % 1 * .5 < .018)] *= .7
    elif pattern == 'boards':
        u = x / .125; col = u.astype(int) % 16
        px *= 1 + (rng.random(16)[col] - .5)[..., None] * .16
        px[u % 1 < .06] *= .68
    elif pattern == 'glass':
        k = (x * 1.0 + z * .8) % 2.0
        px *= (.82 + .3 * (z / metres))[..., None]
        px[((k > .55) & (k < .75)) | ((k > .86) & (k < .93))] = base * .25 + .75          # the two strokes of light of a drawn window
    elif pattern != 'plain': raise ValueError(f'there is no pattern {pattern!r}: plain, plaster, tiles, blocks, boards, glass')
    return np.clip(px, 0, 1)


def _baked(material, metres):
    """A strip from one of our procedural materials (blender-textures), baked without light. It is baked on a drum one cell round, so that a
    pattern made from the place in space repeats where the next piece begins."""
    w, h = SHEET[0], round(metres * PIXELS); sc = bpy.context.scene; n = 96; r = CELL / math.tau
    pts = [(r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n), z) for z in (0, metres) for i in range(n)]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new('kit drum'); me.from_pydata(pts, [], faces); uv = me.uv_layers.new(name='UVMap')
    uv.data.foreach_set('uv', np.array([c for i in range(n) for c in ((i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1))], float).ravel())
    drum = bpy.data.objects.new('kit drum', me); sc.collection.objects.link(drum)
    m = material.copy(); me.materials.append(m); img = bpy.data.images.new('kit strip', w, h, alpha=True)
    node = m.node_tree.nodes.new('ShaderNodeTexImage'); node.image = img; m.node_tree.nodes.active = node
    was = (sc.render.engine, sc.cycles.samples, bpy.context.view_layer.objects.active, list(bpy.context.selected_objects))
    try:
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 4
        for o in was[3]: o.select_set(False)
        drum.select_set(True); bpy.context.view_layer.objects.active = drum
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=0, use_clear=True)
        px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px)
    finally:
        sc.render.engine, sc.cycles.samples = was[0], was[1]
        bpy.data.objects.remove(drum); bpy.data.meshes.remove(me); bpy.data.materials.remove(m); bpy.data.images.remove(img)
        for o in was[3]: o.select_set(True)
        bpy.context.view_layer.objects.active = was[2]
    return px.reshape(h, w, 4)[..., :3]


def _picture(name, rgb):
    img = bpy.data.images.get(name) or bpy.data.images.new(name, SHEET[0], SHEET[1], alpha=True)
    if tuple(img.size) != SHEET: raise ValueError(f'there is a picture named {name!r} of {img.size[0]} by {img.size[1]} that is not the kit\'s: rename it')
    img.pixels.foreach_set(np.dstack([rgb, np.ones(rgb.shape[:2])]).astype(np.float32).ravel()); img.pack()
    img.use_fake_user = True                       # no material uses the shade picture: without this a save drops it
    return img


def trim(strips=None, seed=3):
    """The one sheet of the whole set, and its material 'kit trim'. strips: [(name, metres, colour, pattern)] and, if wanted, the colour of
    its toon shade after those; or (name, metres, material) to bake one of blender-textures' procedural materials into the strip. The material
    holds where each strip lies (mat['strips']). A second picture, 'kit trim shade', holds the sheet as it looks in toon shade."""
    strips = list(STRIPS if strips is None else strips); rng = np.random.default_rng(seed)
    named = {s[0] for s in strips}                   # a second set of blotches for each plaster, in its colour, unless the list holds one
    again = [(s[0] + '_2', *s[1:]) for s in strips if s[0] in ('plaster', 'plaster_b') and s[0] + '_2' not in named]
    old = bpy.data.materials.get('kit trim')
    if old and 'strips' not in old: raise ValueError("there is a material named 'kit trim' that the kit did not make: rename it")
    laid = {m.name for m in bpy.data.materials if 'strips' in m}           # the toon material shows the same picture
    if any(me.users and laid & {m.name for m in me.materials if m} for me in bpy.data.meshes):
        raise ValueError('pieces are laid on the sheet already, and a new one would show them other strips: call kit.trim before the first piece (after a town is deleted: bpy.ops.outliner.orphans_purge(do_recursive=True))')
    sheet = np.ones((SHEET[1], SHEET[0], 3)) * .5; shade = sheet.copy(); table = {}; y = GUTTER
    for s in strips + again:
        name, metres = s[0], s[1]; h = round(metres * PIXELS)
        if y + h + GUTTER > SHEET[1] and s in again: continue           # no room: that plaster has one set of blotches
        if y + h + GUTTER > SHEET[1]: raise ValueError(f'the strips are taller than the sheet of {SHEET[1]} pixels at {name!r}: take one out or make it lower')
        px = _baked(s[2], metres) if isinstance(s[2], bpy.types.Material) else _paint(s[3], s[2], metres, rng)
        turn = _rgb(s[4]) / np.maximum(_rgb(s[2]), 1e-3) if len(s) > 4 else np.array(SHADE)
        flat = np.median(px[:h].reshape(-1, 3), axis=0); calm = .4 if len(s) > 3 and s[3] == 'plaster' else 1.0      # blotches read as wallpaper in shade
        for picture, rows in ((sheet, px[:h]), (shade, np.clip((flat + (px[:h] - flat) * calm) * turn, 0, 1))):
            picture[y:y + h] = rows; picture[y - GUTTER:y] = rows[0]; picture[y + h:y + h + GUTTER] = rows[h - 1]      # the edge rows again, so that no neighbour bleeds in
        table[name] = (y / SHEET[1], metres); y += h + 2 * GUTTER
    img = _picture('kit trim', sheet); _picture('kit trim shade', shade)
    m = bpy.data.materials.get('kit trim') or bpy.data.materials.new('kit trim'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.inputs['Roughness'].default_value = .9
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
    dirt = nt.nodes.new('ShaderNodeVertexColor'); dirt.layer_name = 'dirt'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mix.inputs[6]); nt.links.new(dirt.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs['Base Color']); nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    m['strips'] = {k: list(v) for k, v in table.items()}; m.diffuse_color = (.6, .5, .4, 1)
    m.use_backface_culling = True                  # the pieces are closed: a phone need not draw their insides
    return m


def toon(t, name='kit toon', cast=True):
    """The sheet as a toon material. t: the toon module of blender-cel-shading (import toon; kit.toon(toon)). Here each strip turns its own shade colour, dirt stays, and with cast=True other
    things throw their shadows on it (Eevee, and toon.light(direction, cast=True)). A file holds none of this: export the 'kit trim'
    material and shade in the engine (the shade picture is 'kit trim shade')."""
    sheet()
    img, dark = bpy.data.images['kit trim'], bpy.data.images['kit trim shade']
    mat = t.toon(name, '#d9c9a8', shadow='#a99fae', picture=img, soft=.02, cast=cast); nt = mat.node_tree
    mat['strips'] = sheet()['strips'].to_dict()                       # so that the checker still knows what the faces lie on
    paint = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == img)
    turned = next(n for n in nt.nodes if n.type == 'MIX' and n.blend_type == 'MULTIPLY' and n.inputs[6].is_linked and n.inputs[6].links[0].from_node == paint)
    shade = nt.nodes.new('ShaderNodeTexImage'); shade.image = dark
    for link in list(turned.outputs[2].links): nt.links.new(shade.outputs['Color'], link.to_socket)
    emit = next(n for n in nt.nodes if n.type == 'EMISSION'); col = emit.inputs['Color'].links[0].from_socket
    dirt = nt.nodes.new('ShaderNodeVertexColor'); dirt.layer_name = 'dirt'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
    nt.links.new(col, mix.inputs[6]); nt.links.new(dirt.outputs['Color'], mix.inputs[7]); nt.links.new(mix.outputs[2], emit.inputs['Color'])
    return mat


def lines(t, made, width=.013, color='#4a3a44'):
    """Ink along the folds inside each piece (plinth, band, openings, eaves, roof edges) and none on a seam: an edge where two pieces meet is
    open on both, and a pen line is drawn only where two faces of one piece fold. Made once a piece and instanced. made: what place returned.
    t: the toon module of blender-cel-shading. -> the line objects. Blender only; a file does not carry them."""
    drawn = {}; out = []; sc = bpy.context.scene
    for name, source in made.pieces.items():
        # not the upright fold of an inner corner's post: below it the walls meet on a seam, where no pen goes, and a line that stops short shows
        fold = name.startswith('corner_in')
        got = re.match(r'corner_out-(.)(.)', name); arched = (name.startswith('wall_arch') or bool(got and got.group(1) == 'a'), bool(got and got.group(2) == 'a'))
        wall_of = {'w': 0, 's': 1}.get(source.get('kit party'))                  # a party joint is a seam too: no line down it
        keep = lambda p: p.z > -BASE + .01 and not (fold and abs(p.x + HALF - PROUD) < 1e-3 and abs(p.y + HALF - PROUD) < 1e-3) and not (wall_of is not None and p[wall_of] < -HALF + 2e-3)
        src = bpy.data.objects.new('kit ink of', source.data); sc.collection.objects.link(src)      # a bare copy, wherever the source itself is
        o = t.creases(src, width, 40, color, material_edges=False, only=keep); drawn[name] = o.data; bpy.data.objects.remove(o); bpy.data.objects.remove(src)
        for point in (p for sp in drawn[name].splines for p in sp.points):        # no thin end at a seam, where the next piece's stroke goes on
            jamb = point.co.z < 1.51 and any(arched[k] and abs(abs(point.co[k]) - OPEN / 2) < .008 and abs(point.co[1 - k] + HALF - PROUD) < .008 for k in (0, 1))
            if jamb or max(abs(point.co.x), abs(point.co.y)) > HALF - .02: point.radius = 1.0     # nor under an arch, where the jamb's stroke stops
    for o in made.values():
        for old in [c for c in o.children if c.get('kit ink')]: bpy.data.objects.remove(old)      # drawn again, not twice
        curve = drawn[o['kit piece']]
        if not curve.splines: continue
        line = bpy.data.objects.new(f'{o.name} lines', curve); (o.users_collection[0]).objects.link(line); line.parent = o; line['kit ink'] = True; out.append(line)
    return out


def sheet():
    """The kit's material, made with the default strips if there is none yet."""
    m = bpy.data.materials.get('kit trim')
    return m if m and 'strips' in m else trim()


def on_trim(obj, faces=None, strip='plaster', base=None):
    """Lay faces of a mesh on a strip of the sheet at true size: u along the face, 2 m to the sheet's width; v up it, in metres inside the
    strip. faces: indices or polygons, all without. base: the height (along the face, in the object's own metres) at which the strip starts;
    without it each face takes the band of the strip's height that holds it. A face too tall for the strip but not too wide lies the other
    way round; one too big both ways is refused: cut it."""
    m = sheet(); table = m['strips']
    if strip not in table: raise ValueError(f'the sheet has no strip {strip!r}: {", ".join(table.keys())}')
    v0, high = table[strip]; me = obj.data
    if m.name not in [s.name for s in me.materials if s]: me.materials.append(m)
    slot = next(i for i, s in enumerate(me.materials) if s == m)
    if 'dirt' not in me.color_attributes:                   # the material multiplies by it: without the layer the piece is black
        clean = me.color_attributes.new('dirt', 'BYTE_COLOR', 'CORNER'); clean.data.foreach_set('color_srgb', [1.0] * (4 * len(me.loops)))
    layer = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap'); up = Vector((0, 0, 1))
    polys = me.polygons if faces is None else [me.polygons[f] if isinstance(f, (int, np.integer)) else f for f in faces]
    for f in polys:
        n = f.normal; t = up.cross(n); t = Vector((1, 0, 0)) if t.length < 1e-3 else t.normalized(); b = n.cross(t)
        co = [me.vertices[i].co for i in f.vertices]
        u = [p.dot(t) for p in co]; v = [p.dot(b) for p in co]
        if max(v) - min(v) > high + 1e-4:
            if max(u) - min(u) > high + 1e-4: raise ValueError(f'{obj.name}: a face of {max(u) - min(u):.2f} by {max(v) - min(v):.2f} m does not fit the strip {strip!r} of {high} m either way: cut it')
            u, v = v, u
            anchor = min(v)
        elif base is not None and base - 1e-4 <= min(v) and max(v) <= base + high + 1e-4: anchor = base
        else:
            anchor = math.floor(min(v) / high + 1e-4) * high
            if max(v) - anchor > high + 1e-4: anchor = min(v)
        for li, a, c in zip(f.loop_indices, u, v): layer.data[li].uv = (a / CELL, v0 + (c - anchor) * PIXELS / SHEET[1])
        f.material_index = slot


# ---------------------------------------------------------------- the shapes, as faces with a strip

def _solid(m, low, high, strips, top=None, bottom=None):
    """A six-sided cell between two quads that go counterclockwise seen from above. A face two cells share is dropped (house._Mesh).
    strips: one name, or four for the sides (0-1, 1-2, 2-3, 3-0)."""
    s = (strips,) * 4 if isinstance(strips, str) else strips
    for i, j, mat in zip((0, 1, 2, 3), (1, 2, 3, 0), s): m.face([low[i], low[j], high[j], high[i]], mat)
    m.face(list(high), top or s[0]); m.face(list(low)[::-1], bottom or s[0])


def _box(m, x0, x1, y0, y1, z0, z1, strip):
    low = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
    _solid(m, low, [(x, y, z1) for x, y, _ in low], strip)


def _leg(m, levels, opening, turn=0, mitre_start=False, mitre_end=False, plaster='plaster'):
    """A wall along the cell's south side (turned a quarter at a time for the others), cut at the kit's heights and places. mitre_start: its
    west end is cut on the diagonal, where another leg meets it; mitre_end: its east end."""
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    def at(x, d, z): px, py = x, -HALF + d; return (c * px - s * py, s * px + c * py, z)
    def along(i, d):
        x = ALONG[i]
        if i == 0 and mitre_start: x = -HALF + d
        if i == len(ALONG) - 1 and mitre_end: x = HALF - d
        return x
    for (z0, d0, strip), (z1, d1, _) in zip(levels, levels[1:]):
        strip = plaster if strip == 'plaster' else strip
        for i in range(len(ALONG) - 1):
            mid = (ALONG[i] + ALONG[i + 1]) / 2
            if opening and abs(mid) < OPEN / 2 and (0 if opening == 'd' else SILL) - 1e-6 < z0 and z1 < HEAD + 1e-6: continue
            low = [at(along(i, d0), d0, z0), at(along(i + 1, d0), d0, z0), at(along(i + 1, IN), IN, z0), at(along(i, IN), IN, z0)]
            high = [at(along(i, d1), d1, z1), at(along(i + 1, d1), d1, z1), at(along(i + 1, IN), IN, z1), at(along(i, IN), IN, z1)]
            inner = plaster                                             # reveals and the inner face
            _solid(m, low, high, (strip, inner, inner, inner), top=inner, bottom=inner)


def _fittings(m, opening, turn, coll, kinds=('frame', 'glass', 'sill', 'lintel'), origin=(0.0, 0.0, 0.0)):
    """Frame, glass, sill and lintel, made by house.py for a wall on the cell's south side and brought onto the sheet's strips. kinds: which of
    house.py's parts to take ('leaf' and 'handle' make the door piece). origin is taken from every point. -> the leaf's hinge, or None."""
    door = opening == 'd'; z0, z1 = (0.0 if door else SILL), HEAD
    wall = house.Wall(0, Vector((-HALF, -HALF + PROUD)), Vector((HALF, -HALF + PROUD)), THICK, Vector((0, -1)))
    plan = types.SimpleNamespace(openings=[dict(kind='door' if door else 'window', wall=0, x0=HALF - OPEN / 2, x1=HALF + OPEN / 2, z0=z0, z1=z1, storey=0)],
                                 wall=lambda _: wall, plinth=0.0, storey=STOREY, curtains=False, seed=1, turn=1)
    mats = {}; made = []
    for name in FITTINGS: mats[name] = bpy.data.materials.new(f'kit tmp {name}')
    names = {v.name: k for k, v in mats.items()}
    def part(label, kind, mesh, origin=None, bevel=0.0):
        o = house._object(f'kit tmp {label}', mesh, coll, None, kind, mats, origin, bevel)
        made.append(o); return o
    house._fittings(plan, part)
    bpy.context.view_layer.update()
    turned = Matrix.Rotation(math.radians(turn), 4, 'Z'); hinge = None; origin = Vector(origin)
    for o in made:
        me = o.data; world = turned @ o.matrix_world
        if o['house'] == 'leaf': hinge = world.translation.copy()
        if o['house'] not in kinds: continue
        for f in me.polygons: m.face([tuple(world @ me.vertices[i].co - origin) for i in f.vertices], FITTINGS[names[me.materials[f.material_index].name]], False)
    for o in made:
        me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    for v in mats.values(): bpy.data.materials.remove(v)
    return hinge


def _door(coll, paint):
    """The door leaf with its handle, its own piece: -> (mesh, the hinge's place in the cell). Its origin is the hinge, so that a game turns it."""
    hinge = _fittings(house._Mesh(), 'd', 0, coll, kinds=())
    m = house._Mesh(); _fittings(m, 'd', 0, coll, kinds=('leaf', 'handle'), origin=hinge)
    if paint != 'paint': m.faces = {k: (ids, paint if mat == 'paint' else mat) for k, (ids, mat) in m.faces.items()}
    return m, hinge


def _bar(m, x0, x1, y0, y1, z0, z1, strip, c=.012):
    """A box with its front edges chamfered, so that they catch a line of light. The front is toward -y."""
    ring = lambda y, g: [(x0 + g, y, z0 + g), (x1 - g, y, z0 + g), (x1 - g, y, z1 - g), (x0 + g, y, z1 - g)]
    rings = [ring(y1, 0), ring(y0 + c, 0), ring(y0, c)]
    for a, b in zip(rings, rings[1:]):
        for i in range(4): m.face([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]], strip, False)
    m.face(rings[-1], strip, False); m.face(rings[0][::-1], strip, False)


def _arch(m, turn, plaster='plaster'):
    """Plaster in the two upper corners of an opening, round underneath: an arched window in the same cut of wall."""
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    def at(x, d, z): px, py = x, -HALF + d; return (c * px - s * py, s * px + c * py, z)
    r = OPEN / 2; n = 6
    for side in (-1, 1):
        arc = [(side * r * math.cos(math.pi / 2 * i / n), 1.5 + (HEAD - 1.5) * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]   # it springs where the wall is cut
        for a, b in zip(arc, arc[1:]):
            (x0, z0), (x1, z1) = sorted((a, b))
            front = [at(x0, PROUD, z0), at(x1, PROUD, z1)] + ([at(x1, PROUD, HEAD)] if HEAD - z1 > 1e-6 else []) + ([at(x0, PROUD, HEAD)] if HEAD - z0 > 1e-6 else [])
            m.face(front, plaster, False)
            m.face([at(x0, PROUD, z0), at(x0, PROUD + .09, z0), at(x1, PROUD + .09, z1), at(x1, PROUD, z1)], plaster, False)


def _addon(kind, second, up=False):
    """A small piece that hangs on a wall on the cell's south side, or, the chimney, stands on the south slope of a roof."""
    m = house._Mesh(); face = -HALF + PROUD; paint = 'paint_b' if second else 'paint'
    if kind == 'shutters':                                     # a pair, thrown open beside the window
        for a, b in ((-.92, -.53), (.53, .92)):
            _bar(m, a, b, face - .035, face, SILL + .03, HEAD - .02, paint)
            for z in (SILL + .17, HEAD - .2): _bar(m, a + .03, b - .03, face - .05, face - .035, z, z + .07, 'timber', .006)
    elif kind == 'windowbox':
        _bar(m, -.48, .48, face - .21, face - .07, SILL - .22, SILL - .03, 'timber')
        for x in (-.34, .3): _bar(m, x - .03, x + .03, face - .07, face, SILL - .16, SILL - .08, 'metal', .006)
        for i, x in enumerate((-.36, -.18, 0.0, .18, .36)):
            h = (.13, .1, .15, .11, .12)[i]
            _bar(m, x - .085, x + .085, face - .2, face - .08, SILL - .03, SILL - .03 + h * .6, 'paint', .03)
            _bar(m, x - .045, x + .045, face - .22, face - .15, SILL - .01 + h * .3, SILL - .01 + h * .3 + .08, 'tile' if i % 2 == 0 else 'plaster_b', .025)
    elif kind == 'lamp':                                       # over a door
        _bar(m, -.05, .05, face - .02, face, HEAD + .27, HEAD + .45, 'metal', .006)
        _bar(m, -.02, .02, face - .22, face - .02, HEAD + .4, HEAD + .43, 'metal', .006)
        _bar(m, -.08, .08, face - .29, face - .13, HEAD + .19, HEAD + .36, 'glass', .03)
        _bar(m, -.1, .1, face - .31, face - .11, HEAD + .36, HEAD + .4, 'metal', .015)
    elif kind == 'sign':                                       # a board on an arm, hanging out over the street
        _bar(m, .88, .92, face - .66, face, 2.9, 2.94, 'metal', .006)                       # above an awning
        for y in (face - .6, face - .22): _bar(m, .89, .91, y - .01, y + .01, 2.8, 2.9, 'metal', .004)
        _bar(m, .875, .925, face - .66, face - .16, 2.42, 2.8, 'timber', .012)
        _bar(m, .86, .94, face - .52, face - .30, 2.5, 2.72, 'trim', .012)
    elif kind == 'shopfront':                                  # a wide window standing out from a plain wall, with an awning
        y = -HALF - .12
        _bar(m, -.86, .86, y, face, -BASE, .5, paint)
        for x in (-.86, -.3, .24, .78): _bar(m, x, x + .08, y, face, .5, 2.0, paint, .008)
        _bar(m, -.86, .86, y - .02, face, .5, .56, 'trim'); _bar(m, -.86, .86, y, face, 2.0, 2.2, paint)
        for z0, z1 in ((.56, 1.5), (1.5, 2.0)): _bar(m, -.78, .78, face - .05, face, z0, z1, 'glass', .002)
        for k in range(6):                                     # the awning, striped
            a, b = -.9 + .3 * k, -.9 + .3 * (k + 1); strip = 'plaster' if k % 2 else ('tile_b' if second else 'tile')
            low = [(a, y - .42, 2.06), (b, y - .42, 2.06), (b, face, 2.42), (a, face, 2.42)]
            _solid(m, low, [(px, py, pz + .04) for px, py, pz in low], strip)
    elif kind in ('vent', 'vent_high'):                        # a small loft window in a gable to the east, astride the ridge line
        x = HALF - PROUD; y = HALF; z = .55 if kind == 'vent' else 2.3
        _box(m, x, x + .03, y - .2, y + .2, z + .06, z + .52, 'glass')
        for a, b, c, d in ((-.28, -.2, z, z + .6), (.2, .28, z, z + .6), (-.2, .2, z, z + .06), (-.2, .2, z + .52, z + .6), (-.025, .025, z + .06, z + .52)):
            _box(m, x, x + .055, y + a, y + b, c, d, 'timber')
        _box(m, x, x + .06, y - .34, y + .34, z - .07, z, 'trim')
    elif kind == 'pipe':                                       # a rain pipe down a blank wall, storey on storey
        _bar(m, .74, .82, face - .13, face - .065, 0.0 if up else -BASE + .02, STOREY, 'metal', .012)
        for z in (1.1, 2.4): _bar(m, .73, .83, face - .065, face, z, z + .05, 'metal', .006)
    elif kind in ('chimney', 'chimney_high'):
        lift = CELL * math.tan(math.radians(PITCH)) if kind == 'chimney_high' else 0.0
        x, y = .45, HALF - .42; z = _under(y - .22) + .02 + lift; top = _under(HALF) + SLAB + .55 + lift
        _bar(m, x - .22, x + .22, y - .2, y + .2, z, top, 'stone', .02)
        _bar(m, x - .25, x + .25, y - .23, y + .23, top, top + .09, 'stone', .02)
        for dx in (-.1, .1): _bar(m, x + dx - .065, x + dx + .065, y - .065, y + .065, top + .09, top + .3, 'tile', .025)
    return m


def _quoins(m, levels):
    """Corner stones on an outer corner, long and short in turn: they cover the mitre and catch a line down the whole corner."""
    foot = next(z for z, d, _ in levels if abs(d - PROUD) < 1e-9); top = 2.82; n = round((top - foot) / .33); step = (top - foot) / n
    for k in range(n):
        a, b = (.30, .18) if k % 2 == 0 else (.18, .30)
        z0, z1, o, c = foot + k * step + .012, foot + (k + 1) * step - .012, -HALF + .028, .012       # o: how far they stand out; c: the chamfer
        # an L round the corner, its outer edges chamfered
        def ring(grow, z):
            x = o + grow; ex, ey = -HALF + PROUD + a - grow, -HALF + PROUD + b - grow
            return [(x, x, z), (ex, x, z), (ex, -HALF + PROUD + .004, z), (-HALF + PROUD + .004, -HALF + PROUD + .004, z), (-HALF + PROUD + .004, ey, z), (x, ey, z)]
        rings = [ring(c, z0), ring(0, z0 + c), ring(0, z1 - c), ring(c, z1)]
        for lo, hi in zip(rings, rings[1:]):
            for i in range(6): m.face([lo[i], lo[(i + 1) % 6], hi[(i + 1) % 6], hi[i]], 'stone', False)
        m.face(rings[-1], 'stone', False); m.face(rings[0][::-1], 'stone', False)


def _party(m, levels, plaster='plaster', past=0.0):
    """What turns a corner's west side into a party wall: the south wall carried on to the cell's line, and half a column of corner stones
    up against it, the other half being the neighbour's. Laid over the diagonal (_clipped, mirror=True) it serves the south side."""
    for (z0, d0, strip), (z1, d1, _) in zip(levels, levels[1:]):
        if max(d0, d1) < 1e-9: continue                          # the plinth and the bands reach the line already
        z0, z1 = max(z0, levels[0][0] + .001), min(z1, STOREY - .001)      # a millimetre short, so that its ends are no seam of their own
        edge = -HALF - past
        low = [(edge, -HALF + d0, z0), (-HALF + d0, -HALF + d0, z0), (-HALF + d0, -HALF + IN, z0), (edge, -HALF + IN, z0)]
        high = [(edge, -HALF + d1, z1), (-HALF + d1, -HALF + d1, z1), (-HALF + d1, -HALF + IN, z1), (edge, -HALF + IN, z1)]
        _solid(m, low, high, plaster if strip == 'plaster' else strip)
    foot = next(z for z, d, _ in levels if abs(d - PROUD) < 1e-9); top = 2.82; n = round((top - foot) / .33); step = (top - foot) / n
    for k in range(n):
        z0, z1, o, c, w = foot + k * step + .012, foot + (k + 1) * step - .012, -HALF + .028, .012, (.18 if k % 2 == 0 else .12)
        ring = lambda y, g, z0=z0, z1=z1, w=w: [(-HALF, y, z0 + g), (-HALF + w - g, y, z0 + g), (-HALF + w - g, y, z1 - g), (-HALF, y, z1 - g)]
        rings = [ring(-HALF + PROUD + .004, 0), ring(o + c, 0), ring(o, c)]
        for a, b in zip(rings, rings[1:]):
            for i in range(4): m.face([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]], 'stone', False)
        m.face(rings[-1], 'stone', False)


def _wall_piece(kind, legs, levels, plaster, coll, party=None):
    m = house._Mesh()
    if kind == 'wall': _leg(m, levels, legs, plaster=plaster)
    else:
        _leg(m, levels, legs[0], mitre_start=True, plaster=plaster)
        _leg(m, levels, legs[1], turn=270, mitre_end=True, plaster=plaster)
        if not party: _quoins(m, levels)
        elif party[1] == 'w': _party(m, levels, plaster, PROUD if party[0] == 't' else 0.0)
        else:
            side = house._Mesh(); _party(side, levels, plaster, PROUD if party[0] == 't' else 0.0); _clipped(side, lambda p: 1.0, into=m, mirror=True)
    for opening, turn in zip((legs,) if kind == 'wall' else legs, (0, 270)):
        if opening: _fittings(m, opening, turn, coll)                          # the door's leaf is a piece of its own
        if opening == 'a': _arch(m, turn, plaster)
    return m


def _post(levels, plaster):
    """The inner corner: what is left of the two walls of the neighbours to the south and the west, in the corner of the cell between them."""
    m = house._Mesh(); o = -HALF
    for (z0, d0, strip), (z1, d1, _) in zip(levels, levels[1:]):
        strip = plaster if strip == 'plaster' else strip
        def quad(xa, xb, ya, yb, z, d):
            X = {'0': o, 'd': o + d, 'i': o + IN}
            return [(X[xa], X[ya], z), (X[xb], X[ya], z), (X[xb], X[yb], z), (X[xa], X[yb], z)]
        for xa, xb, ya, yb, sides in (('d', 'i', '0', 'd', (plaster, plaster, plaster, strip)), ('d', 'i', 'd', 'i', plaster), ('0', 'd', 'd', 'i', (strip, plaster, plaster, plaster))):
            _solid(m, quad(xa, xb, ya, yb, z0, d0), quad(xa, xb, ya, yb, z1, d1), sides, top=plaster, bottom=plaster)
    return m


def _floor(up):
    m = house._Mesh(); top = -.07 if up else -.01      # upstairs the slab's edge stays inside the band of the wall below
    for x0, x1 in ((-HALF, 0), (0, HALF)):          # four squares: every side has its middle point, whichever way the floor is turned
        for y0, y1 in ((-HALF, 0), (0, HALF)): _box(m, x0, x1, y0, y1, top - (.05 if up else .12), top, 'timber')
    return m


def _step():
    """Two stone steps up to a door in the south wall of the cell, standing before it."""
    m = house._Mesh(); w = .66
    for y0, y1, z1 in ((-HALF - .6, -HALF - .3, -BASE / 2), (-HALF - .3, -HALF - .002, -.004)):
        c = .025; z0 = -BASE
        ring = lambda g, z: [(-w + g, y0 + g, z), (w - g, y0 + g, z), (w - g, y1, z), (-w + g, y1, z)]
        rings = [ring(0, z0), ring(0, z1 - c), ring(c, z1)]
        for lo, hi in zip(rings, rings[1:]):
            for i in range(4): m.face([lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]], 'stone', False)
        m.face(rings[-1], 'stone', False)
    return m


def _under(y): return (y - (-HALF + PROUD)) * math.tan(math.radians(PITCH))      # the roof's underside passes through the head of the wall


def _extrude(m, profile, strips, x0, x1, caps=(True, True), parts=None):
    """A closed profile [(y, z)] going counterclockwise seen from +x, carried from x0 to x1. parts: the cap cut into polygons, as
    lists of the profile's point numbers."""
    a = [(x0, y, z) for y, z in profile]; b = [(x1, y, z) for y, z in profile]; n = len(profile)
    for i in range(n): m.face([a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]][::-1], strips[i] if isinstance(strips, list) else strips, False)
    for ids in parts or [range(n)]:
        if caps[0]: m.face([a[i] for i in ids][::-1], 'timber', False)
        if caps[1]: m.face([b[i] for i in ids], 'timber', False)


def _roof(row, ridge, end, tile, plaster, abut=0, span=None):
    """One cell of the slope of a gable roof that falls to the south. row 0 sits on the wall, with eave, gutter and rafter ends; row 1 is the
    slope above it, one cell further in, for a house four cells deep. ridge: this is the last row, with half the ridge cap and half the ridge
    beam. end: -1, 0 or 1, a gable wall and a verge on that side. abut: -1 or 1, it runs 10 cm on that way, into a wall that rises beside it."""
    m = house._Mesh(); t = math.tan(math.radians(PITCH)); eave = row == 0; lift = row * CELL * t
    y0 = -HALF + PROUD - EAVE if eave else -HALF; mid = (y0 + HALF) / 2 if eave else 0.0; cap = HALF - .08
    under = lambda y: _under(y) + lift; top = lambda y: under(y) + SLAB; drop = .03 if eave else 0.0
    beam = under(HALF) - .14; peak = top(HALF) + .07
    xa, xb = span or (-HALF - (VERGE if end < 0 else 0) - (.1 if abut < 0 else 0), HALF + (VERGE if end > 0 else 0) + (.1 if abut > 0 else 0))
    # the slab as a profile going round, each side with its strip; cut at the middle so that each face fits the height of its strip
    if ridge:
        profile = [(y0, under(y0) - drop), (mid, under(mid)), (cap, under(cap)), (cap, beam), (HALF, beam), (HALF, peak), (cap, peak), (cap, top(cap)), (mid, top(mid)), (y0, top(y0))]
        strips = ['timber', 'timber', 'timber', 'timber', 'timber', tile, tile, tile, tile, 'timber']
        parts = [(0, 1, 8, 9), (1, 2, 3, 4, 5, 6, 7, 8)]
    else:
        profile = [(y0, under(y0) - drop), (mid, under(mid)), (HALF, under(HALF)), (HALF, top(HALF)), (mid, top(mid)), (y0, top(y0))]
        strips = ['timber', 'timber', 'timber', tile, tile, 'timber']
        parts = [(0, 1, 4, 5), (1, 2, 3, 4)]
    _extrude(m, profile, strips, xa, xb, caps=(end < 0 or abut < 0, end > 0 or abut > 0), parts=parts)
    if eave:
        gutter = [(y0 - .11, under(y0) + .05), (y0 - .10, under(y0) - .03), (y0 - .06, under(y0) - .07), (y0 - .02, under(y0) - .03), (y0 - .004, under(y0) + .05),
                  (y0 - .025, under(y0) + .05), (y0 - .04, under(y0) - .015), (y0 - .06, under(y0) - .035), (y0 - .08, under(y0) - .015), (y0 - .09, under(y0) + .05)]
        _extrude(m, gutter, 'metal', xa, xb, caps=(end < 0 or abut < 0, end > 0 or abut > 0))
        for x in (-1.25, -.75, -.25, .25, .75):                         # rafter ends under the eave, half a metre apart across every seam
            if not xa + .05 < x < xb - .05: continue
            a, b = y0 + .05, -HALF + PROUD - .01
            low = [(x - .04, a, under(a) - .10), (x + .04, a, under(a) - .10), (x + .04, b, under(b) - .10), (x - .04, b, under(b) - .10)]
            _solid(m, low, [(px, py, pz + .105) for px, py, pz in low], 'timber')
    if end:
        side = lambda d: end * (HALF - d)
        ys = [-HALF + PROUD, -HALF + IN] if eave else [-HALF]
        ys += [-OPEN / 2, OPEN / 2, HALF] + [(z - lift) / t - HALF + PROUD for z in (1.5, 3.0)]        # where the slope crosses a strip's height
        ys = sorted({round(y, 6) for y in ys if -HALF <= y <= HALF})
        for d, ya in ((PROUD, -HALF + PROUD), (IN, -HALF + IN)):        # the outer and the inner face of the gable
            mine = [y for y in ys if not eave or y >= ya - 1e-6]
            for a, b in zip(mine, mine[1:]):
                for lo, hi in ((0.0, 1.5), (1.5, 3.0), (3.0, 9.0)):
                    pts = [(side(d), a, min(lo, under(a))), (side(d), b, min(lo, under(b))), (side(d), b, min(hi, under(b))), (side(d), a, min(hi, under(a)))]
                    if pts[2][2] - pts[1][2] < 1e-6 and pts[3][2] - pts[0][2] < 1e-6: continue
                    m.face(pts if (end > 0) == (d == PROUD) else pts[::-1], plaster, False)
        # a barge board along the verge
        x = HALF + VERGE if end > 0 else -HALF - VERGE; bx = (x - .005, x + .035) if end > 0 else (x - .035, x + .005)
        last = HALF - .015 if ridge else HALF                                # short of the ridge: the cap covers the apex
        for a, b in ((y0 - .02 if eave else y0, mid), (mid, last)):
            low = [(bx[0], a, under(a) - .08), (bx[1], a, under(a) - .08), (bx[1], b, under(b) - .08), (bx[0], b, under(b) - .08)]
            _solid(m, low, [(px, py, pz + SLAB + .11) for px, py, pz in low], 'timber')
    return m


def _clipped(m, keep, into=None, mirror=False):
    """The faces of a mesh on the side of a plane where keep(point) is not negative. mirror: laid over the cell's diagonal (x and y swapped)."""
    out = into or house._Mesh()
    for ids, mat in m.faces.values():
        pts = [m.co[i] for i in ids]; new = []
        for p, q in zip(pts, pts[1:] + pts[:1]):
            a, b = keep(p), keep(q)
            if a >= -1e-7: new.append(p)
            if a * b < 0 and min(abs(a), abs(b)) > 1e-7: new.append(tuple(u + (v - u) * a / (a - b) for u, v in zip(p, q)))
        if len(new) < 3: continue
        out.face([(y, x, z) for x, y, z in new][::-1] if mirror else new, mat, False)
    return out


def _diagonal(m, d0, d1, height, wide, below, above, strip, sides):
    """A bar along the cell's diagonal from (d0, d0) to (d1, d1), lying on a surface whose height there is height(d). In short lengths, so
    that the upright sides fit their strip."""
    k = wide / math.sqrt(2); n = math.ceil((d1 - d0) / .5)
    for i in range(n):
        a, b = d0 + (d1 - d0) * i / n, d0 + (d1 - d0) * (i + 1) / n
        low = [(a + k, a - k, height(a) - below), (b + k, b - k, height(b) - below), (b - k, b + k, height(b) - below), (a - k, a + k, height(a) - below)]
        _solid(m, low, [(x, y, z + below + above) for x, y, z in low], sides, top=strip, bottom=sides)


def _corner_roof(valley, tile, plaster):
    """Where two roofs two cells deep meet at a right angle. The hip (the outer corner) falls to the south and the west; the valley (the inner
    corner) falls to the north and the east. Each is one slope, cut on the cell's diagonal and laid over it, so its sides are those of the
    plain slopes beside it. The valley has no eave of its own: the two slopes beside it are mitred there ('_cut')."""
    y0 = -HALF + PROUD - EAVE
    if not valley:
        slope = _roof(0, True, 0, tile, plaster, span=(y0 - .6, HALF))
        keep = lambda p: p[0] - p[1]                                     # the south slope's own side of the diagonal
        m = _clipped(slope, keep); _clipped(slope, keep, into=m, mirror=True)
        _diagonal(m, y0 + .03, HALF - .08, lambda d: _under(d) + SLAB, .08, .06, .07, tile, tile)
        return m
    slope = _roof(0, True, 0, tile, plaster, span=(-HALF, HALF))
    turned = house._Mesh()                                               # the north slope: the south one turned half round
    for ids, mat in slope.faces.values(): turned.face([(-slope.co[i][0], -slope.co[i][1], slope.co[i][2]) for i in ids], mat, False)
    keep = lambda p: p[0] - p[1]
    m = _clipped(turned, keep); _clipped(turned, keep, into=m, mirror=True)
    _diagonal(m, -HALF + .08, HALF - .04, lambda d: _under(-d) + SLAB, .05, .02, .015, 'metal', 'timber')
    return m


# ---------------------------------------------------------------- a mesh as a piece

def _dirt(z):
    """How the base of a town wall looks: darker at the ground, clean from half a metre up. One function of the height, so that two pieces agree."""
    k = min(max((z + BASE) / .55, 0.0), 1.0)
    return (.70 + .30 * k, .66 + .34 * k, .60 + .40 * k, 1.0)


def _to_object(name, m, coll, dirty):
    used = sorted({i for ids, _ in m.faces.values() for i in ids}); back = {i: k for k, i in enumerate(used)}
    faces = list(m.faces.values())
    me = bpy.data.meshes.new(name); me.from_pydata([m.co[i] for i in used], [], [[back[i] for i in ids] for ids, _ in faces]); me.update()
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    colour = me.color_attributes.new('dirt', 'BYTE_COLOR', 'CORNER')
    data = [c for f in me.polygons for i in f.vertices for c in (_dirt(me.vertices[i].co.z) if dirty else (1.0, 1.0, 1.0, 1.0))]
    colour.data.foreach_set('color_srgb', data); me.color_attributes.active_color = colour
    names = sorted({s for _, s in faces}); strip = me.attributes.new('strip', 'INT', 'FACE')
    strip.data.foreach_set('value', [names.index(s) for _, s in faces]); o['kit strips'] = names
    for k, s in enumerate(names):
        on_trim(o, [f for f, (_, mine) in zip(me.polygons, faces) if mine == s], s)
    return o


def _seam_planes(cell, base=0.0):
    x, y, z = cell
    return {'-x': (0, -x / 2), '+x': (0, x / 2), '-y': (1, -y / 2), '+y': (1, y / 2), '-z': (2, -base), '+z': (2, z)}


def piece(obj, cell=(CELL, CELL, STOREY), over=None, base=0.0, meets=('-x', '+x', '-y', '+y', '-z', '+z'), name=None, layer='walls'):
    """Make a mesh a piece of the kit. Its own coordinates are read with the cell's floor centre at (0, 0, 0): the cell is cell[0] by cell[1]
    metres and cell[2] high, from `base` below the floor (the plinth of a ground piece). Refused: a size that is no whole number of cells, and
    geometry that leaves the cell on a side not named in over= ({'-y': .5}: how far it may oversail there). meets: the sides a neighbour
    stands against; faces that lie on one of them are removed (a wall's plinth on the street side is a face on a side too, and stays), and
    the sides among them that have open edges are written on the object as obj['kit seams'].

    For a piece of your own give name=: it is taken out of the scene and goes to kit.place([(name, x, y, level, turn)], pieces={name: obj}).
    layer: 'walls', 'roofs' or 'floors' are held against their neighbours by kit_check; any other word is not."""
    over = over or {}
    if name and NAME.match(name): raise ValueError(f'{name!r} is the name of a piece of the kit itself: give yours another')
    for k, (given, unit) in enumerate(zip(cell, (CELL, CELL, STOREY))):
        if abs(given / unit - round(given / unit)) > 1e-6 or round(given / unit) < 1: raise ValueError(f'a cell of {given} m along {"xyz"[k]}: a whole number of {unit} m')
    bpy.context.view_layer.update()
    loose = any(abs(m[i][j] - (i == j)) > 1e-4 for m in (obj.matrix_basis, obj.matrix_world) for i in range(3) for j in range(3))
    if loose or len(obj.modifiers): raise ValueError(f'{obj.name} has a scale, a turn or a modifier that its mesh does not hold: apply them first (Ctrl+A, All Transforms; Apply on each modifier)')
    if name and any(o.get('kit piece') == name and o.type == 'MESH' and o.data != obj.data for o in bpy.data.objects):
        raise ValueError(f'there is a piece named {name!r} in this file already: give the new one another name')
    obj.data.update(); me = obj.data
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    planes = _seam_planes(cell, base)
    for side, (axis, at) in planes.items():
        beyond = float((co[:, axis] - at).max()) if side[0] == '+' else float((at - co[:, axis]).max())
        if beyond > over.get(side, 0.0) + 1e-4:
            raise ValueError(f'{obj.name} reaches {beyond * 1000:.1f} mm past the side {side} of its cell: keep it inside, or say over={{"{side}": {math.ceil(beyond * 100) / 100}}}')
    bm = bmesh.new(); bm.from_mesh(me)
    on = []
    for f in bm.faces:
        for side, (axis, at) in planes.items():
            if side in meets and all(abs(v.co[axis] - at) < 1e-4 for v in f.verts): on.append(f); break
    bmesh.ops.delete(bm, geom=on, context='FACES')
    seams = [side for side, (axis, at) in planes.items() if side in meets and any(e.is_boundary and all(abs(v.co[axis] - at) < 1e-4 for v in e.verts) for e in bm.edges)]
    bm.to_mesh(me); bm.free(); me.update()
    obj['kit seams'] = seams; obj['kit cell'] = list(cell); obj['kit base'] = float(base); obj['kit over'] = {k: float(v) for k, v in over.items()}
    if name:
        obj['kit piece'] = name; obj['kit layer'] = layer
        for coll in list(obj.users_collection): coll.objects.unlink(obj)
    return obj


NAME = re.compile(r'^(wall|wall_window|wall_arch|wall_door|corner_out|corner_in|floor|roof_hip|roof_valley|roof(?:_low|_high)?(?:_end_m|_end|_abut_m|_abut)?|step|door|shutters|windowbox|lamp|sign|shopfront|chimney_high|chimney|pipe|vent_high|vent)(?:-([nwda]{2}))?(_pw|_ps|_tw|_ts)?(_abut)?(_cut_m|_cut)?(_up)?(_b)?(_x)?$')
ADDONS = ('shutters', 'windowbox', 'lamp', 'sign', 'shopfront', 'chimney', 'chimney_high', 'pipe', 'vent', 'vent_high')
ROOF = re.compile(r'^roof(_low|_high)?(_end|_abut)?(_m)?$')


def make(name, collection=None):
    """The mesh object of the piece of that name, at the origin. Names: wall, wall_window, wall_arch, wall_door, corner_out, corner_in,
    floor, roof, step, door and the add-ons (ADDONS). corner_out-wn_pw: its west side is a party wall (_ps: its south side). floor_up lies inside the wall below it. Roofs: roof is the slope of a house two cells deep; roof_low and roof_high
    are the two rows of one four cells deep; _end has a gable to the east, _end_m to the west; _abut and _abut_m run on into a wall that
    rises to the east or west; _cut and _cut_m are mitred on that side beside a valley. roof_hip and roof_valley turn a corner. corner_out-wn: openings on its two walls (n none, w window,
    a arched window, d door; the south wall first, then the west). _up: a storey that stands on another, without plinth. _b: the second strip (other plaster,
    other tiles). roof_end_abut: runs on into a wall on the side away from its gable."""
    got = NAME.match(name)
    if not got: raise ValueError(f'there is no piece {name!r}: see kit.make')
    kind, legs, party, abut, cut, up, second, crossed = got.groups()
    if (legs or party) and kind != 'corner_out': raise ValueError(f'{name!r}: only corner_out takes letters for its two walls')
    if (CELL, STOREY, BASE) != (2.0, 3.0, 0.3): raise ValueError("the kit's cell of 2 m, storey of 3 m and base of 0.3 m are fixed: its pieces are worked out from them")
    roof = ROOF.match(kind); row, side, mirrored = roof.groups() if roof else (None, None, None)
    if cut and not roof: raise ValueError(f'{name!r}: only a slope is cut beside a valley')
    if abut and side != '_end': raise ValueError(f'{name!r}: only a roof_end takes _abut; a plain slope that abuts is roof_abut or roof_abut_m')
    if up and kind not in ('wall', 'wall_window', 'wall_arch', 'corner_out', 'corner_in', 'floor', 'pipe'): raise ValueError(f'{name!r}: {kind} has no upper form' + (' (an outer door upstairs would open on nothing)' if kind == 'wall_door' else ''))
    legs = (legs or 'nn') if kind == 'corner_out' else None
    if up and legs and 'd' in legs: raise ValueError(f'{name!r}: an outer door upstairs would open on nothing')
    sheet(); coll = collection or bpy.context.collection
    plaster, tile = ('plaster_b', 'tile_b') if second else ('plaster', 'tile')
    if crossed: plaster = 'plaster' if second else 'plaster_b'                 # a gable wears its house's plaster, whatever its tiles
    if (kind in ('wall_window', 'wall_arch', 'corner_out')) != bool(up) and kind.startswith(('wall', 'corner')) and plaster + '_2' in sheet()['strips']:
        plaster += '_2'                                                # neighbours and storeys do not wear the same blotches
    levels = UPPER if up else GROUND; walls = kind.startswith(('wall', 'corner'))
    base = 0.0 if up else BASE; over = {}; cell = (CELL, CELL, STOREY); hinge = None
    if kind.startswith('wall'): m = _wall_piece('wall', {'wall': '', 'wall_window': 'w', 'wall_arch': 'a', 'wall_door': 'd'}[kind], levels, plaster, coll)
    elif kind == 'corner_out': m = _wall_piece('corner', tuple('' if c == 'n' else c for c in legs), levels, plaster, coll, party and party[1:]); over = {{'w': '-x', 's': '-y'}[party[2]]: PROUD} if party and party[1] == 't' else {}
    elif kind == 'corner_in': m = _post(levels, plaster)
    elif kind == 'floor': m, base = _floor(bool(up)), .13
    elif kind == 'step': m, over = _step(), {'-y': .6}
    elif kind == 'door': m, hinge = _door(coll, 'paint_b' if second else 'paint')
    elif kind in ADDONS:
        m = _addon(kind, second, bool(up)); base = BASE if kind == 'shopfront' or (kind == 'pipe' and not up) else 0.0
        over = {'pipe': {'-y': .1}, 'chimney_high': {'+z': 2.4}, 'windowbox': {'-y': .2}, 'lamp': {'-y': .3}, 'sign': {'-y': .6}, 'shopfront': {'-y': .6}, 'chimney': {'+z': .4}, 'vent': {'+y': .34}, 'vent_high': {'+y': .34}}.get(kind, {})
    elif kind in ('roof_hip', 'roof_valley'):
        m = _corner_roof(kind == 'roof_valley', tile, plaster); base = 0.0
        over = {'-z': .5} if kind == 'roof_valley' else {'-z': .5, '-x': EAVE + .12 - PROUD, '-y': EAVE + .12 - PROUD}
    else:
        way = -1 if mirrored else 1
        end = way if side == '_end' else 0
        on = way if side == '_abut' else -end if abut else 0           # the side on which it runs into a wall
        m = _roof(1 if row == '_high' else 0, row != '_low', end, tile, plaster, on); base = 0.0
        if cut:
            k = -1 if cut == '_cut_m' else 1
            m = _clipped(m, lambda p: p[1] - k * p[0] + CELL)           # the corner of the eave that the slope round the valley has
        over = {'-y': EAVE + .12 - PROUD, '-z': .5, '+z': 1.2} if row != '_high' else {'+z': 1.2}
        for at, w in (('+x', 1), ('-x', -1)):
            if end == w: over[at] = VERGE + .04
            if on == w: over[at] = .1
    o = _to_object(name, m, coll, dirty=(walls and not up) or kind == 'step')
    if kind == 'door':                                              # measured from its hinge: it has no cell of its own and no seams
        o['kit offset'] = list(hinge); o['kit opens'] = 1; o['kit seams'] = []; o['kit cell'] = [CELL, CELL, STOREY]; o['kit base'] = 0.0; o['kit over'] = {}
        o['kit piece'] = name; o['kit layer'] = 'doors'
        return o
    meets = {'wall': '-x +x -z +z', 'corner_out': '+x +y -z +z', 'corner_in': '-x -y -z +z', 'floor': '-x +x -y +y', 'step': '', 'roof_hip': '+x +y', 'roof_valley': '-x +x -y +y', **{k: '' for k in ADDONS}}.get(
        'wall' if kind.startswith('wall') else kind, '-x +x -y +y' if row == '_high' else '-x +x +y')
    piece(o, cell, over, base=base, meets=meets.split())
    if roof and on: o['kit abut'] = on
    if party and party[1] == 'p': o['kit party'] = party[2]                              # closed toward that side: the neighbour's closed side stands against it
    o['kit piece'] = name; o['kit layer'] = 'walls' if kind.startswith(('wall', 'corner_out')) else 'posts' if kind == 'corner_in' else 'roofs' if kind.startswith('roof') else kind if kind in ADDONS else kind + 's'
    return o


# ---------------------------------------------------------------- a plan of text, and the instances

class Placed(dict):
    """{object name: object} of everything place made, with .list [(piece, x, y, level, turn)], .root and .pieces {name: mesh object}."""
    list, root, pieces, notes = (), None, None, ()


def position(x, y, level):
    """Where a piece of the cell (x, y) on that level stands, in metres."""
    return Vector((x * CELL + HALF, y * CELL + HALF, BASE + level * STOREY))


SIDES = {'south': (0, -1, 0), 'east': (1, 0, 90), 'north': (0, 1, 180), 'west': (-1, 0, 270)}


def _house(spec):
    """The placements of one house, in its own cells: [(piece, x, y, level, turn)]."""
    out = []; second = '_b' if spec['walls'] == 'b' else ''; tiles = '_b' if spec['tiles'] == 'b' else ''
    levels = spec['levels']
    for lv, (rows, letters) in sorted(levels.items()):
        cells = {(x, len(rows) - 1 - r) for r, row in enumerate(rows) for x, ch in enumerate(row) if ch == '#'}
        if not cells: raise ValueError(f'house {spec["name"]}, level {lv}: no cells; draw them with # and .')
        up = '_up' if lv else ''
        edges = {}
        for side, (dx, dy, _) in SIDES.items():
            mine = sorted((c for c in cells if (c[0] + dx, c[1] + dy) not in cells), key=lambda c: (c[0], c[1]) if dy else (c[1], c[0]))
            given = letters.get(side, '.' * len(mine))
            if len(given) != len(mine): raise ValueError(f'house {spec["name"]}, level {lv}: {side}={given} names {len(given)} walls and {len(mine)} face {side}')
            for c, ch in zip(mine, given):
                if ch not in '.WADS': raise ValueError(f'house {spec["name"]}: {ch!r} is no wall: . plain, W window, A arched window, D door, S shop front')
                if ch == 'D' and lv: raise ValueError(f'house {spec["name"]}, level {lv}: an outer door upstairs would open on nothing')
                edges[(c, side)] = ch
        for c in sorted(cells):
            x, y = c; mine = [s for s in SIDES if (c, s) in edges]
            out.append(('floor' + up, x, y, lv, 0))
            if len(mine) == 1:
                ch = edges[(c, mine[0])]; turn = SIDES[mine[0]][2]
                out.append(({'.': 'wall', 'S': 'wall', 'W': 'wall_window', 'A': 'wall_arch', 'D': 'wall_door'}[ch] + up + second, x, y, lv, turn))
            elif len(mine) == 2:
                for a, b, turn in (('south', 'west', 0), ('east', 'south', 90), ('north', 'east', 180), ('west', 'north', 270)):
                    if set(mine) == {a, b}:
                        code = ''.join({'.': 'n', 'S': 'n', 'W': 'w', 'A': 'a', 'D': 'd'}[edges[(c, s)]] for s in (a, b))
                        out.append(('corner_out' + ('' if code == 'nn' else '-' + code) + up + second, x, y, lv, turn)); break
                else: raise ValueError(f'house {spec["name"]}: the cell {c} is one cell wide; the kit builds walls from two cells of width up')
            elif mine: raise ValueError(f'house {spec["name"]}: the cell {c} sticks out alone; the kit builds from two cells of width up')
            for dx, dy, turn in ((-1, -1, 0), (1, -1, 90), (1, 1, 180), (-1, 1, 270)):          # an inner corner: both neighbours there, the one across not
                if (x + dx, y) in cells and (x, y + dy) in cells and (x + dx, y + dy) not in cells: out.append(('corner_in' + up + second, x, y, lv, turn))
            if lv == 0:
                for s in mine:
                    if edges[(c, s)] == 'D': out += [('step', x, y, lv, SIDES[s][2]), ('door' + second, x, y, lv, SIDES[s][2])]
            for s in mine:
                if edges[(c, s)] == 'S':
                    if lv or len(mine) != 1: raise ValueError(f'house {spec["name"]}: a shop front (S) goes on a ground floor wall that is no corner')
                    out.append(('shopfront' + second, x, y, lv, SIDES[s][2]))
    out += _roofs(spec, tiles)
    return out


def _turned(dx, dy, turn):
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    return c * dx - s * dy, s * dx + c * dy


def _roofs(spec, tiles):
    """The roof pieces of one house. A roof of the plan is two or four cells deep across its ridge. Two of two cells, ridges at a right angle,
    that share a square of four cells turn a corner: a hip on the outside, a valley on the inside."""
    name = spec['name']; roofs = spec['roofs']; out = []; taken = set(); joined = [set() for _ in roofs]; cut = {}
    for xs, ys, lv, ridge, abut in roofs:
        if len(ys if ridge == 'x' else xs) not in (2, 4): raise ValueError(f'house {name}: a gable here is two or four cells deep across its ridge, not {len(ys if ridge == "x" else xs)}; split it, or turn the ridge')
    for i, (xs, ys, lv, ridge, _) in enumerate(roofs):
        for j, (us, vs, other, crossed, _) in enumerate(roofs):
            if ridge != 'x' or crossed != 'y' or lv != other: continue
            bx, by = sorted(set(xs) & set(us)), sorted(set(ys) & set(vs))
            if not bx or not by: continue
            if len(ys) != 2 or len(us) != 2 or len(bx) != 2 or len(by) != 2: raise ValueError(f'house {name}: roofs turn a corner where both are two cells deep and share a square of four cells')
            # which way each wing leaves the square
            east = bx[0] == xs[0] and xs[-1] > bx[-1]; west = bx[-1] == xs[-1] and xs[0] < bx[0]
            north = by[0] == vs[0] and vs[-1] > by[-1]; south = by[-1] == vs[-1] and vs[0] < by[0]
            if east + west != 1 or north + south != 1: raise ValueError(f'house {name}: a roof corner is an L, each wing leaving the shared square one way; a T or a cross is not built')
            turn = {(True, True): 0, (False, True): 90, (False, False): 180, (True, False): 270}[(east, north)]
            cx, cy = bx[0] + 1, by[0] + 1                             # the middle of the square
            at = lambda dx, dy: (math.floor(cx + _turned(dx, dy, turn)[0]), math.floor(cy + _turned(dx, dy, turn)[1]))
            for piece_, (dx, dy), t in (('roof_hip', (-.5, -.5), 0), ('roof', (.5, -.5), 0), ('roof', (-.5, .5), 270), ('roof_valley', (.5, .5), 0)):
                x, y = at(dx, dy); out.append((piece_ + tiles, x, y, lv, (turn + t) % 360))
            taken |= {(x, y, lv) for x in bx for y in by}; joined[i] |= set(bx); joined[j] |= set(by)
            for c_, mark in ((at(1.5, .5), '_cut'), (at(.5, 1.5), '_cut_m')):
                if (*c_, lv) in cut: raise ValueError(f'house {name}: a yard one cell wide between two roof corners is not built: make it two cells')
                cut[(*c_, lv)] = mark
    for xs, ys, lv, ridge, abut in roofs:
        across = ys if ridge == 'x' else xs; along = xs if ridge == 'x' else ys; deep = len(across)
        for i, a in enumerate(along):
            for k, b in enumerate(across):
                x, y = (a, b) if ridge == 'x' else (b, a)
                if (x, y, lv) in taken: continue
                far = k >= deep // 2                                  # the other side of the ridge
                turn = ((180 if far else 0) if ridge == 'x' else (90 if far else 270))
                row = '' if deep == 2 else ('_low' if k in (0, 3) else '_high')
                # the ends of the house that lie at the start and the finish of the ridge, as the piece sees them: +x of a turned piece points elsewhere
                first, last = ('west', 'east') if ridge == 'x' else ('south', 'north')
                plus = {0: 'east', 180: 'west', 90: 'north', 270: 'south'}[turn]
                here = ([first] if i == 0 else []) + ([last] if i == len(along) - 1 else [])
                free = [e for e in here if e != abut]; wall = abut in here
                if len(free) > 1: raise ValueError(f'house {name}: a roof with two free ends is two cells long at the least')
                if free: kind = 'roof' + row + ('_end' if free[0] == plus else '_end_m') + ('_abut' if wall else '')
                else: kind = 'roof' + row + (('_abut' if abut == plus else '_abut_m') if wall else '')
                out.append((kind + cut.get((x, y, lv), '') + tiles + ('_x' if '_end' in kind and spec['walls'] != spec['tiles'] else ''), x, y, lv, turn))
    return out


def _standing(there):
    """What kit.place put into a scene, or under one town's root, read back from the objects (after a file is opened again, say): Placed."""
    made = Placed(); pieces = {}; listed = []; root = None; objects = there.objects if isinstance(there, bpy.types.Scene) else there.children
    towns = sorted({o.parent.name for o in objects if o.type == 'MESH' and 'kit at' in o and o.parent})
    if len(towns) > 1: raise ValueError(f'the scene holds {len(towns)} towns ({", ".join(towns)}): read one at a time, kit.read(bpy.data.objects[{towns[0]!r}])')
    for o in objects:
        if o.type != 'MESH' or 'kit at' not in o: continue
        n = o['kit piece']; made[o.name] = o; root = root or o.parent
        if n not in pieces: pieces[n] = _source(n, o)
        listed.append((n, *o['kit at'], int(o['kit turn'])))
    if not made: raise ValueError('no piece placed by kit.place stands in this scene')
    made.list, made.root, made.pieces = listed, root, pieces
    return made


def _pair(text, bad):
    got = text.split(',')
    if len(got) != 2: raise bad('a place is two numbers: at 2,0')
    return tuple(int(v) for v in got)


def read(plan):
    """kit.read(scene), or kit.read(a town's root), gives back what stands there, as place does. A plan of text as [house]. Lines:
        house NAME at X,Y [turn 90] [walls b] [tiles b] [deco 3]    the south-west cell of its box; turned about that cell's corner;
                                                             deco: add-ons (shutters, window boxes, lamps, a chimney) by that seed
        level N                                              then rows of # and . (the north row first) and letters for the walls:
        south .D.  north ...  west W.  east .W               . plain, W window, D door; S shop front; A arched window; south and north from west to east, east and west from south to north
        roof 0..2 0..1 at 2 ridge x [abut north]             cells across and up, the level it stands on, and an end that runs into a taller wall
    """
    if isinstance(plan, (bpy.types.Scene, bpy.types.Object)): return _standing(plan)
    houses = []; h = None; level = None
    for number, line in enumerate(plan.splitlines(), 1):
        words = line.split('#!')[0].split()
        if not words: continue
        bad = lambda why: ValueError(f'line {number} of the plan ({line.strip()!r}): {why}')
        try:
            if words[0] == 'house':
                if len(words) < 4 or words[2] != 'at' or len(words) % 2: raise bad('write: house NAME at X,Y [turn 90] [walls b] [tiles b] [deco 3]')
                opts = dict(zip(words[4::2], words[5::2]))
                for key in ('walls', 'tiles'):
                    if opts.get(key, 'a') not in ('a', 'b'): raise bad(f'{key} is a or b')
                if not re.match(r'-?\d+$', opts.get('deco', '0')): raise bad('deco is a whole number')
                if any(other['name'] == words[1] for other in houses): raise bad(f'there is a house named {words[1]} already: give each its own name')
                if set(opts) - {'turn', 'walls', 'tiles', 'deco'}: raise bad(f'unknown word {", ".join(set(opts) - {"turn", "walls", "tiles", "deco"})}')
                turn = int(opts.get('turn', 0))
                if turn not in TURNS: raise bad('turn is 0, 90, 180 or 270')
                h = dict(name=words[1], at=_pair(words[3], bad), turn=turn, walls=opts.get('walls', 'a'), deco=int(opts['deco']) if 'deco' in opts else None, tiles=opts.get('tiles', 'a'), levels={}, roofs=[], lines={}); houses.append(h); level = None
            elif h is None: raise bad('a plan starts with a house')
            elif words[0] == 'level': level = int(words[1]); h['levels'][level] = ([], {})
            elif words[0] == 'roof':
                span = lambda s: list(range(int(s.split('..')[0]), int(s.split('..')[-1]) + 1))
                if len(words) not in (7, 9) or words[3] != 'at' or words[5] != 'ridge' or words[6] not in ('x', 'y'): raise bad('write: roof 0..2 0..1 at 1 ridge x [abut north]')
                if len(words) == 9 and (words[7] != 'abut' or words[8] not in SIDES): raise bad('write abut and then south, east, north or west')
                h['roofs'].append((span(words[1]), span(words[2]), int(words[4]), words[6], words[8] if len(words) == 9 else None))
            elif level is None: raise bad('cells and walls come after a level')
            elif words[0] in SIDES:
                if len(words) % 2: raise bad('each side is followed by its letters')
                h['levels'][level][1].update(zip(words[::2], words[1::2]))
                for side in words[::2]: h['lines'][(level, side)] = number
            elif len(words) == 1 and set(words[0]) <= {'#', '.'}: h['levels'][level][0].append(words[0])
            else: raise bad('neither a row of cells nor a side')
        except (ValueError, IndexError) as error:
            if str(error).startswith('line '): raise
            raise bad('a number or a pair of numbers is not written as one: at 2,0, turn 90, level 1, roof 0..2 0..1 at 1 ridge x') from error
    return houses


def _join_roofs(out):
    """A gable that would stand against the next house: where the roof goes on at the same height with the same fall, both ends become
    plain slopes; where a taller wall stands there, the end runs into it. The verges of two houses never lie in each other."""
    roofs = {(x, y, lv): (name, turn) for name, x, y, lv, turn in out if name.startswith('roof')}
    walls = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith(('wall', 'corner_out'))}
    done = []
    for name, x, y, lv, turn in out:
        got = re.match(r'roof(_low|_high)?_end(_m)?(_abut)?(_cut_m|_cut)?(_b)?(_x)?$', name)
        if got:
            row, mirrored, abut, cut, second, _ = got.groups(); row, tail = row or '', (cut or '') + (second or '')
            way = -1 if mirrored else 1
            c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
            there = (x + way * c, y + way * s, lv)
            if there in roofs and roofs[there][1] == turn and re.match(r'roof(_low|_high)?', roofs[there][0]).group(1) == (row or None): name = 'roof' + row + ('_abut' + ('' if mirrored else '_m') if abut else '') + tail
            elif there in walls and not abut: name = 'roof' + row + '_abut' + ('_m' if mirrored else '') + tail
        done.append((name, x, y, lv, turn))
    return done


LOOKS = ((), (), (), ('shutters',), ('shutters_b',), ('windowbox',), ('shutters', 'windowbox'), ('shutters_b',))
WINDOWS = ('wall_window', 'wall_arch')


def _dir(turn): return tuple(int(round(v)) for v in _turned(0, -1, turn))        # the way a wall's south face looks once turned


def _before(out, owner, houses, notes):
    """Look at the cell before each opening, once every house is laid out. A door or a shop front onto a building is refused with its line; a
    window onto a building or into a roof becomes plain wall, with a note."""
    floors = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('floor')}
    roofs = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('roof')}
    high = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('roof_high')}
    done = []
    for i, (name, x, y, lv, turn) in enumerate(out):
        h = houses[owner[i]]; got = re.match(r'(corner_out-)(.)(.)(.*)$', name)
        legs = [(got.group(2), 0), (got.group(3), 270)] if got else [({'wall_window': 'w', 'wall_arch': 'a', 'wall_door': 'd'}.get(re.sub(r'(_up)?(_b)?$', '', name), 'n'), 0)]
        if name.startswith('shopfront'): legs = [('s', 0)]
        letters = []
        for code, off in legs:
            if code != 'n':
                way = (turn + off) % 360; dx, dy = _dir(way); front = (x + dx, y + dy, lv)
                what = 'a building' if front in floors else 'a roof' if front in roofs or (front[0], front[1], lv - 1) in high else None
                if what:
                    local = (way - h['turn']) % 360; side = next(k for k, v in SIDES.items() if v[2] == local)
                    where = f'line {h["lines"].get((lv, side), "?")} of the plan, house {h["name"]}, level {lv}, {side}'
                    if code in 'ds': raise ValueError(f'{where}: the {"door" if code == "d" else "shop front"} opens onto {what}; move it or the house')
                    notes.append(f'{where}: a window faced {what}; it is plain wall now'); code = 'n'
            letters.append(code)
        if got: name = got.group(1)[:-1] + ('' if letters == ['n', 'n'] else '-' + ''.join(letters)) + got.group(4)
        elif letters == ['n'] and re.match(r'wall_(window|arch)', name): name = re.sub(r'^wall_(window|arch)', 'wall', name)
        done.append((name, x, y, lv, turn))
    return done


def _joins(out):
    """Where a corner's front runs on into the next house, its side toward that house becomes a party wall."""
    faces = {}; floors = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('floor')}
    for name, x, y, lv, turn in out:
        if name.startswith('wall'): faces.setdefault((x, y, lv), set()).add(_dir(turn))
        elif name.startswith('corner_out'): faces.setdefault((x, y, lv), set()).update((_dir(turn), _dir(turn + 270)))
    done = []
    for name, x, y, lv, turn in out:
        if name.startswith('corner_out'):
            south, west = _dir(turn), _dir(turn + 270)
            for side, front, mark in ((west, south, '_pw'), (south, west, '_ps')):
                if front in faces.get((x + side[0], y + side[1], lv), ()):
                    head = re.match(r'corner_out(-..)?', name).group(0); name = head + mark + name[len(head):]; break
                if (x + side[0], y + side[1], lv) in floors and (x + front[0], y + front[1], lv) not in floors:
                    head = re.match(r'corner_out(-..)?', name).group(0); name = head + mark.replace('p', 't') + name[len(head):]; break
        done.append((name, x, y, lv, turn))
    return done


def _decorate(out, owner, houses):
    """The add-ons of the houses that ask for them (deco). Windows side by side or over one another never get the same look, nor two doors in
    a row the same lamp; a house gets one chimney; blank backs and ends get a window or a rain pipe here and there."""
    extra = []; looks = {}; lamps = {}; chimneys = {}; walls = []; columns = set()
    floors = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('floor')}
    roofs = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith('roof')} | {(x, y, lv + 1) for name, x, y, lv, _ in out if name.startswith('roof_high')}
    for i, (name, x, y, lv, turn) in enumerate(out):
        h = houses[owner[i]]
        if h['deco'] is None: continue
        seed = f'{h["deco"]} {h["name"]}'                               # the name, so that a house keeps its look when another is put before it
        if re.match(r'wall(_up)?(_b)?$', name):                          # blank: is it a back or an end?
            local = (turn - h['turn']) % 360; side = next(k for k, v in SIDES.items() if v[2] == local)
            front = any(set('DS') & set(letters.get(side, '')) for _, letters in h['levels'].values())
            dx, dy = _dir(turn)
            if not front and (x + dx, y + dy, lv) not in floors | roofs:
                column = random.Random(f'{seed} pipe {x} {y} {turn}').random() < .12
                if column: extra.append(('pipe' + ('_up' if lv else ''), x, y, lv, turn))
                elif random.Random(f'{seed} back {x} {y} {lv} {turn}').random() < .35: name = name.replace('wall', 'wall_window', 1); out[i] = (name, x, y, lv, turn)
        got = re.match(r'corner_out-(.)(.)', name); plain = re.sub(r'(_up)?(_b)?$', '', name)
        if got:                                             # a window by a corner takes a box; shutters would cross the corner stones
            walls += [(lv, (turn + off) % 360, x, y, 'window', ((), (), ('windowbox',)), seed) for code, off in zip(got.groups(), (0, 270)) if code in 'wa']
        elif plain in WINDOWS: walls.append((lv, turn, x, y, 'window', LOOKS, seed))
        elif plain == 'wall_door': walls.append((lv, turn, x, y, 'door', None, seed))
        elif name.startswith('roof') and not re.match(r'roof_(hip|valley)', name) and '_cut' not in name:
            slope = re.match(r'roof(_low|_high)?(_end(_m)?|_abut(_m)?)?', name)
            chimneys.setdefault(seed, []).append((bool(slope.group(2)), x, y, lv, turn, '_high' if slope.group(1) == '_high' else ''))
            if re.match(r'roof(_high)?_end(_b)?(_x)?$', name) and random.Random(f'{seed} vent {x} {y} {turn}').random() < .7:
                extra.append(('vent_high' if '_high' in name else 'vent', x, y, lv, turn))                     # one to a gable: the half that is not mirrored
    pipes = {(x, y, lv, turn) for name, x, y, lv, turn in extra if name.startswith('pipe')}    # a pipe runs to the ground or is none
    extra = [e for e in extra if not e[0].startswith('pipe') or all((e[1], e[2], below, e[4]) in pipes for below in range(e[3]))]
    for lv, turn, x, y, kind, options, seed in sorted(walls, key=lambda w: w[:5]):
        rng = random.Random(f'{seed} {x} {y} {lv} {turn}')
        dx, dy = (int(v) for v in map(round, _turned(1, 0, turn)))
        beside = [(x - dx, y - dy, lv, turn), (x + dx, y + dy, lv, turn), (x, y, lv - 1, turn), (x, y, lv + 1, turn)]
        if kind == 'window':
            taken = {looks[k] for k in beside if k in looks}
            left = [v for v in options if v not in taken] or list(options)
            looks[(x, y, lv, turn)] = look = rng.choice(left)
            extra += [(piece_, x, y, lv, turn) for piece_ in look]
        else:
            lamps[(x, y, lv, turn)] = lit = not lamps.get(beside[0], lamps.get(beside[1], rng.random() < .5))
            if lit: extra.append(('lamp', x, y, lv, turn))
    for seed, here in chimneys.items():
        middle = [c for c in here if not c[0]] or here                  # a short house has only its two ends
        _, x, y, lv, turn, high = random.Random(f'{seed} chimney').choice(sorted(middle)); extra.append(('chimney' + high, x, y, lv, turn))
    extra += [('sign', x, y, lv, turn) for name, x, y, lv, turn in out if name.startswith('shopfront') and (x, y, lv + 1) in floors]    # under an eave there is no room
    return out + extra


def cells(plan, notes=None):
    """[(piece, x, y, level, turn)] of a plan in the town's cells: what a script, or Godot's GridMap, needs to place the pieces again.
    notes: a list to which what was changed is added."""
    out = []; owner = []; houses = read(plan); notes = [] if notes is None else notes
    for number, h in enumerate(houses):
        c, s = round(math.cos(math.radians(h['turn']))), round(math.sin(math.radians(h['turn']))); X, Y = h['at']
        for name, x, y, lv, turn in _house(h):
            cx, cy = x + .5, y + .5                                      # the cell's centre, turned about the house's origin corner
            owner.append(number); out.append((name, X + math.floor(c * cx - s * cy), Y + math.floor(s * cx + c * cy), lv, (turn + h['turn']) % 360))
    out = _decorate(_joins(_before(_join_roofs(out), owner, houses, notes)), owner, houses)
    taken = {}
    for name, x, y, lv, turn in out:
        layer = 'walls' if name.startswith(('wall', 'corner_out')) else name.split('-')[0].split('_')[0]
        key = (layer, x, y, lv, turn if layer == 'corner' or name.split('-')[0].split('_')[0] in ADDONS else 0)
        if key in taken: raise ValueError(f'two {layer} pieces in the cell ({x}, {y}) on level {lv}: {taken[key]} and {name}; two houses overlap there')
        taken[key] = name
    return out


def _source(name, old):
    """A mesh object out of the scene that stands for the piece `name`, sharing old's mesh."""
    src = bpy.data.objects.new(name, old.data)
    for k, v in old.items():
        if k not in ('kit at', 'kit turn'): src[k] = v
    return src


def place(plan, collection=None, pieces=None, name='town'):
    """Build a plan of text (see kit.read), or a list of (piece, x, y, level, turn). Every piece is made once and its instances share the
    mesh, also with what an earlier call placed in this file. -> Placed: {name: object}, with .list, .root, .pieces (the mesh objects, kept
    out of the scene) and .notes (what was changed in the plan)."""
    notes = []; listed = cells(plan, notes) if isinstance(plan, str) else list(plan)
    for line in notes: print('kit:', line)
    coll = collection or bpy.context.collection; made = Placed(); pieces = {} if pieces is None else pieces
    for n, *_ in listed:
        if n in pieces: continue
        old = next((o for o in bpy.data.objects if o.type == 'MESH' and o.get('kit piece') == n), None)
        if old: pieces[n] = _source(n, old)
        else:
            o = make(n, coll); coll.objects.unlink(o); pieces[n] = o
    root = bpy.data.objects.new(name, None); coll.objects.link(root); root['kit root'] = True
    for i, (n, x, y, lv, turn) in enumerate(listed):
        src = pieces[n]; o = bpy.data.objects.new(f'{n}.{x}.{y}.{lv}', src.data)
        for k, v in src.items(): o[k] = v
        o['kit at'] = [x, y, lv]; o['kit turn'] = turn; coll.objects.link(o); o.parent = root
        o.location = position(x, y, lv) + Matrix.Rotation(math.radians(turn), 3, 'Z') @ Vector(src.get('kit offset', (0, 0, 0))); o.rotation_euler.z = math.radians(turn)
        made[o.name] = o
    bpy.context.view_layer.update()
    made.list, made.root, made.pieces, made.notes = listed, root, pieces, notes
    return made


def listing(made):
    """What a script or an engine needs to place the pieces again, as data for JSON: [{name, piece, cell: [x, y, level], turn, offset}].
    offset: from the cell's floor centre to the piece's origin, in the piece's own directions (a door's hinge; nothing else has one)."""
    return [{'name': o.name, 'piece': o['kit piece'], 'cell': list(o['kit at']), 'turn': int(o['kit turn']), 'offset': [round(float(v), 5) for v in o.get('kit offset', (0, 0, 0))]}
            for o in made.values()]


def triangles(objs):
    return sum(len(f.vertices) - 2 for o in objs if o.type == 'MESH' for f in o.data.polygons)
