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
import math, re, types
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
GUTTER = 8
STRIPS = [  # name, height in metres, colour, pattern: change a colour or a pattern here, or hand kit.trim() a list of your own
    ('plaster', 1.5, '#efe2c4', 'plaster'), ('plaster_b', 1.5, '#d9a48a', 'plaster'), ('tile', 1.75, '#b4533f', 'tiles'), ('tile_b', 1.75, '#55708a', 'tiles'),
    ('timber', 1.75, '#7a5236', 'boards'), ('stone', 0.5, '#a59c8c', 'blocks'), ('trim', 0.25, '#cbbfa6', 'plain'),
    ('paint', 1.0, '#3f7270', 'boards'), ('glass', 1.0, '#7fa8c4', 'glass'), ('metal', 0.125, '#4a505a', 'plain')]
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


def trim(strips=None, seed=3):
    """The one sheet of the whole set, and its material 'kit trim'. strips: [(name, metres, colour, pattern)], or (name, metres, material) to
    bake one of blender-textures' procedural materials into the strip. The material holds where each strip lies (mat['strips'])."""
    strips = STRIPS if strips is None else strips; rng = np.random.default_rng(seed)
    sheet = np.ones((SHEET[1], SHEET[0], 3)) * .5; table = {}; y = GUTTER
    for s in strips:
        name, metres = s[0], s[1]; h = round(metres * PIXELS)
        if y + h + GUTTER > SHEET[1]: raise ValueError(f'the strips are taller than the sheet of {SHEET[1]} pixels at {name!r}: take one out or make it lower')
        px = _baked(s[2], metres) if isinstance(s[2], bpy.types.Material) else _paint(s[3], s[2], metres, rng)
        sheet[y:y + h] = px[:h]; sheet[y - GUTTER:y] = px[0]; sheet[y + h:y + h + GUTTER] = px[h - 1]      # the edge rows again, so that no neighbour bleeds in
        table[name] = (y / SHEET[1], metres); y += h + 2 * GUTTER
    img = bpy.data.images.get('kit trim') or bpy.data.images.new('kit trim', SHEET[0], SHEET[1], alpha=True)
    img.pixels.foreach_set(np.dstack([sheet, np.ones(sheet.shape[:2])]).astype(np.float32).ravel()); img.pack()
    m = bpy.data.materials.get('kit trim') or bpy.data.materials.new('kit trim'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.inputs['Roughness'].default_value = .9
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
    dirt = nt.nodes.new('ShaderNodeVertexColor'); dirt.layer_name = 'dirt'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
    nt.links.new(tex.outputs['Color'], mix.inputs[6]); nt.links.new(dirt.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs['Base Color']); nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    m['strips'] = {k: list(v) for k, v in table.items()}; m.diffuse_color = (.6, .5, .4, 1)
    return m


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
    layer = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap'); up = Vector((0, 0, 1))
    polys = me.polygons if faces is None else [me.polygons[f] if isinstance(f, int) else f for f in faces]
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


def _fittings(m, opening, turn, coll):
    """Frame, glass, door leaf, sill and lintel, made by house.py for a wall on the cell's south side and brought onto the sheet's strips."""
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
    turned = Matrix.Rotation(math.radians(turn), 4, 'Z')
    for o in made:
        me = o.data; world = turned @ o.matrix_world
        for f in me.polygons: m.face([tuple(world @ me.vertices[i].co) for i in f.vertices], FITTINGS[names[me.materials[f.material_index].name]], False)
    for o in made:
        me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    for v in mats.values(): bpy.data.materials.remove(v)


def _quoins(m, levels):
    """Corner stones on an outer corner, long and short in turn: they cover the mitre and catch a line down the whole corner."""
    foot = next(z for z, d, _ in levels if abs(d - PROUD) < 1e-9); top = 2.82; n = round((top - foot) / .33); step = (top - foot) / n
    for k in range(n):
        a, b = (.30, .18) if k % 2 == 0 else (.18, .30)
        z0, z1, o, c = foot + k * step + .012, foot + (k + 1) * step - .012, -HALF + .012, .018       # c: the chamfer
        # an L round the corner, its outer edges chamfered
        def ring(grow, z):
            x = o + grow; ex, ey = -HALF + PROUD + a - grow, -HALF + PROUD + b - grow
            return [(x, x, z), (ex, x, z), (ex, -HALF + PROUD + .004, z), (-HALF + PROUD + .004, -HALF + PROUD + .004, z), (-HALF + PROUD + .004, ey, z), (x, ey, z)]
        rings = [ring(c, z0), ring(0, z0 + c), ring(0, z1 - c), ring(c, z1)]
        for lo, hi in zip(rings, rings[1:]):
            for i in range(6): m.face([lo[i], lo[(i + 1) % 6], hi[(i + 1) % 6], hi[i]], 'stone', False)
        m.face(rings[-1], 'stone', False); m.face(rings[0][::-1], 'stone', False)


def _wall_piece(kind, legs, levels, plaster, coll):
    m = house._Mesh()
    if kind == 'wall': _leg(m, levels, legs, plaster=plaster)
    else:
        _leg(m, levels, legs[0], mitre_start=True, plaster=plaster)
        _leg(m, levels, legs[1], turn=270, mitre_end=True, plaster=plaster)
        _quoins(m, levels)
    for opening, turn in zip((legs,) if kind == 'wall' else legs, (0, 270)):
        if opening: _fittings(m, opening, turn, coll)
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


def _roof(end, tile, plaster, abut=0):
    """One cell of a gable roof two cells deep, the slope that falls to the south: eave, gutter, rafter ends, half the ridge cap and half the
    ridge beam. end: -1, 0 or 1, a gable wall and a verge on that side. abut: -1 or 1, it runs 10 cm on that way, into a wall that rises
    beside it."""
    m = house._Mesh(); t = math.tan(math.radians(PITCH)); y0 = -HALF + PROUD - EAVE; mid = (y0 + HALF) / 2; cap = HALF - .08
    top = lambda y: _under(y) + SLAB; beam = _under(HALF) - .14; ridge = top(HALF) + .07
    xa = -HALF - (VERGE if end < 0 else 0) - (.1 if abut < 0 else 0); xb = HALF + (VERGE if end > 0 else 0) + (.1 if abut > 0 else 0)
    # the slab, as cells so that each face fits its strip: eave to the middle, the middle to the ridge
    quads = [  # (points of the profile, strip) going round
        ((y0, _under(y0) - .03), (mid, _under(mid)), 'timber'), ((mid, _under(mid)), (cap, _under(cap)), 'timber'),
        ((cap, _under(cap)), (cap, beam), 'timber'), ((cap, beam), (HALF, beam), 'timber'), ((HALF, beam), (HALF, ridge), None),
        ((HALF, ridge), (cap, ridge), tile), ((cap, ridge), (cap, top(cap)), tile), ((cap, top(cap)), (mid, top(mid)), tile), ((mid, top(mid)), (y0, top(y0)), tile), ((y0, top(y0)), (y0, _under(y0) - .03), 'timber')]
    profile = [q[0] for q in quads]; strips = [q[2] or 'timber' for q in quads]
    _extrude(m, profile, strips, xa, xb, caps=(end < 0, end > 0), parts=[(0, 1, 8, 9), (1, 2, 3, 4, 5, 6, 7, 8)])
    gutter = [(y0 - .11, _under(y0) + .05), (y0 - .10, _under(y0) - .03), (y0 - .06, _under(y0) - .07), (y0 - .02, _under(y0) - .03), (y0 - .004, _under(y0) + .05),
              (y0 - .025, _under(y0) + .05), (y0 - .04, _under(y0) - .015), (y0 - .06, _under(y0) - .035), (y0 - .08, _under(y0) - .015), (y0 - .09, _under(y0) + .05)]
    _extrude(m, gutter, 'metal', xa, xb, caps=(end != 0 and end < 0, end > 0))
    for x in (-.75, -.25, .25, .75):                                     # rafter ends under the eave, half a metre apart across every seam
        a, b = y0 + .05, -HALF + PROUD - .01
        low = [(x - .04, a, _under(a) - .10), (x + .04, a, _under(a) - .10), (x + .04, b, _under(b) - .10), (x - .04, b, _under(b) - .10)]
        _solid(m, low, [(px, py, pz + .105) for px, py, pz in low], 'timber')
    if end:
        side = lambda d: end * (HALF - d)
        ys = [-HALF + PROUD, -HALF + IN, -OPEN / 2, OPEN / 2, 1.5 / t - HALF + PROUD, HALF]
        for d, ya in ((PROUD, ys[0]), (IN, ys[1])):                       # the outer and the inner face of the gable
            for a, b in zip(ys, ys[1:]):
                if b <= ya + 1e-6: continue
                for lo, hi in ((0.0, 1.5), (1.5, 9.0)):
                    pts = [(side(d), a, min(max(lo, 0), _under(a))), (side(d), b, min(lo, _under(b))), (side(d), b, min(hi, _under(b))), (side(d), a, min(hi, _under(a)))]
                    if pts[2][2] - pts[1][2] < 1e-6 and pts[3][2] - pts[0][2] < 1e-6: continue
                    face = pts if (end > 0) == (d == PROUD) else pts[::-1]
                    m.face(face, plaster, False)
        # a barge board along the verge
        x = HALF + VERGE if end > 0 else -HALF - VERGE; bx = (x - .005, x + .035) if end > 0 else (x - .035, x + .005)
        for a, b in ((y0 - .02, mid), (mid, HALF - .015)):                     # short of the ridge: the cap covers the apex
            low = [(bx[0], a, _under(a) - .08), (bx[1], a, _under(a) - .08), (bx[1], b, _under(b) - .08), (bx[0], b, _under(b) - .08)]
            _solid(m, low, [(px, py, pz + SLAB + .11) for px, py, pz in low], 'timber')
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


def piece(obj, cell=(CELL, CELL, STOREY), over=None, base=0.0, meets=('-x', '+x', '-y', '+y', '-z', '+z')):
    """Make a mesh a piece of the kit. Its own coordinates are read with the cell's floor centre at (0, 0, 0): the cell is cell[0] by cell[1]
    metres and cell[2] high, from `base` below the floor (the plinth of a ground piece). Refused: a size that is no whole number of cells, and
    geometry that leaves the cell on a side not named in over= ({'-y': .5}: how far it may oversail there). meets: the sides a neighbour
    stands against; faces that lie on one of them are removed (a wall's plinth on the street side is a face on a side too, and stays), and
    the sides among them that have open edges are written on the object as obj['kit seams']."""
    over = over or {}
    for k, (given, unit) in enumerate(zip(cell, (CELL, CELL, STOREY))):
        if abs(given / unit - round(given / unit)) > 1e-6 or round(given / unit) < 1: raise ValueError(f'a cell of {given} m along {"xyz"[k]}: a whole number of {unit} m')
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
    return obj


NAME = re.compile(r'^(wall|wall_window|wall_door|corner_out|corner_in|floor|roof_end_m|roof_end|roof_abut_m|roof_abut|roof|step)(?:-([nwd]{2}))?(_abut)?(_up)?(_b)?$')


def make(name, collection=None):
    """The mesh object of the piece of that name, at the origin. Names: wall, wall_window, wall_door, corner_out, corner_in, floor, roof,
    floor_up lies inside the wall below it. roof_end (gable to the east), roof_end_m (mirrored, gable to the west), roof_abut and roof_abut_m (run on into a wall that rises to the
    east or west), step. corner_out-wn: openings on its two walls (n none, w window,
    d door; the south wall first, then the west). _up: a storey that stands on another, without plinth. _b: the second strip (other plaster,
    other tiles). roof_end_abut: runs on into a wall on the side away from its gable."""
    got = NAME.match(name)
    if not got: raise ValueError(f'there is no piece {name!r}: see kit.make')
    kind, legs, abut, up, second = got.groups()
    if legs and kind != 'corner_out': raise ValueError(f'{name!r}: only corner_out takes letters for its two walls')
    if abut and kind not in ('roof_end', 'roof_end_m'): raise ValueError(f'{name!r}: only a roof_end takes _abut; a plain slope that abuts is roof_abut or roof_abut_m')
    if up and kind not in ('wall', 'wall_window', 'corner_out', 'corner_in', 'floor'): raise ValueError(f'{name!r}: {kind} has no upper form' + (' (an outer door upstairs would open on nothing)' if kind == 'wall_door' else ''))
    legs = (legs or 'nn') if kind == 'corner_out' else None
    if up and legs and 'd' in legs: raise ValueError(f'{name!r}: an outer door upstairs would open on nothing')
    sheet(); coll = collection or bpy.context.collection
    plaster, tile = ('plaster_b', 'tile_b') if second else ('plaster', 'tile')
    levels = UPPER if up else GROUND; walls = kind.startswith(('wall', 'corner'))
    base = 0.0 if up else BASE; over = {}; cell = (CELL, CELL, STOREY)
    if kind.startswith('wall'): m = _wall_piece('wall', {'wall': '', 'wall_window': 'w', 'wall_door': 'd'}[kind], levels, plaster, coll)
    elif kind == 'corner_out': m = _wall_piece('corner', tuple('' if c == 'n' else c for c in legs), levels, plaster, coll)
    elif kind == 'corner_in': m = _post(levels, plaster)
    elif kind == 'floor': m, base = _floor(bool(up)), .13
    elif kind == 'step': m, over = _step(), {'-y': .6}
    else:
        end = {'roof': 0, 'roof_end': 1, 'roof_end_m': -1, 'roof_abut': 0, 'roof_abut_m': 0}[kind]
        on = {'roof_abut': 1, 'roof_abut_m': -1}.get(kind, -end if abut else 0)       # the side on which it runs into a wall
        m = _roof(end, tile, plaster, on); base = 0.0
        over = {'-y': EAVE + .12 - PROUD, '-z': .5}
        for side, way in (('+x', 1), ('-x', -1)):
            if end == way: over[side] = VERGE + .04
            if on == way: over[side] = .1
    o = _to_object(name, m, coll, dirty=(walls and not up) or kind == 'step')
    meets = {'wall': '-x +x -z +z', 'corner_out': '+x +y -z +z', 'corner_in': '-x -y -z +z', 'floor': '-x +x -y +y', 'step': ''}.get(
        'wall' if kind.startswith('wall') else kind, '-x +x +y')
    piece(o, cell, over, base=base, meets=meets.split())
    o['kit piece'] = name; o['kit layer'] = 'walls' if kind.startswith(('wall', 'corner_out')) else 'posts' if kind == 'corner_in' else 'roofs' if kind.startswith('roof') else kind + 's'
    return o


# ---------------------------------------------------------------- a plan of text, and the instances

class Placed(dict):
    """{object name: object} of everything place made, with .list [(piece, x, y, level, turn)], .root and .pieces {name: mesh object}."""
    list, root, pieces = (), None, None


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
                if ch not in '.WD': raise ValueError(f'house {spec["name"]}: {ch!r} is no wall: . plain, W window, D door')
                if ch == 'D' and lv: raise ValueError(f'house {spec["name"]}, level {lv}: an outer door upstairs would open on nothing')
                edges[(c, side)] = ch
        for c in sorted(cells):
            x, y = c; mine = [s for s in SIDES if (c, s) in edges]
            out.append(('floor' + up, x, y, lv, 0))
            if len(mine) == 1:
                ch = edges[(c, mine[0])]; turn = SIDES[mine[0]][2]
                out.append(({'.': 'wall', 'W': 'wall_window', 'D': 'wall_door'}[ch] + up + second, x, y, lv, turn))
            elif len(mine) == 2:
                for a, b, turn in (('south', 'west', 0), ('east', 'south', 90), ('north', 'east', 180), ('west', 'north', 270)):
                    if set(mine) == {a, b}:
                        code = ''.join({'.': 'n', 'W': 'w', 'D': 'd'}[edges[(c, s)]] for s in (a, b))
                        out.append(('corner_out' + ('' if code == 'nn' else '-' + code) + up + second, x, y, lv, turn)); break
                else: raise ValueError(f'house {spec["name"]}: the cell {c} is one cell wide; the kit builds walls from two cells of width up')
            elif mine: raise ValueError(f'house {spec["name"]}: the cell {c} sticks out alone; the kit builds from two cells of width up')
            for dx, dy, turn in ((-1, -1, 0), (1, -1, 90), (1, 1, 180), (-1, 1, 270)):          # an inner corner: both neighbours there, the one across not
                if (x + dx, y) in cells and (x, y + dy) in cells and (x + dx, y + dy) not in cells: out.append(('corner_in' + up + second, x, y, lv, turn))
            if lv == 0:
                for s in mine:
                    if edges[(c, s)] == 'D': out.append(('step', x, y, lv, SIDES[s][2]))
    for xs, ys, lv, ridge, abut in spec['roofs']:
        across = ys if ridge == 'x' else xs; along = xs if ridge == 'x' else ys
        if len(across) != 2: raise ValueError(f'house {spec["name"]}: a gable here is two cells deep across its ridge, not {len(across)}; split it, or turn the ridge')
        for i, a in enumerate(along):
            for k, b in enumerate(across):
                x, y = (a, b) if ridge == 'x' else (b, a)
                turn = (0, 180)[k] if ridge == 'x' else (270, 90)[k]
                # the ends of the house that lie at the start and the finish of the ridge, as the piece sees them: +x of a turned piece points elsewhere
                first, last = ('west', 'east') if ridge == 'x' else ('south', 'north')
                plus = {0: 'east', 180: 'west', 90: 'north', 270: 'south'}[turn]
                here = ([first] if i == 0 else []) + ([last] if i == len(along) - 1 else [])
                free = [e for e in here if e != abut]; wall = abut in here
                if len(free) > 1: raise ValueError(f'house {spec["name"]}: a roof with two free ends is two cells long at the least')
                if free: name = ('roof_end' if free[0] == plus else 'roof_end_m') + ('_abut' if wall else '')
                else: name = ('roof_abut' if abut == plus else 'roof_abut_m') if wall else 'roof'
                out.append((name + tiles, x, y, lv, turn))
    return out


def read(plan):
    """A plan of text as [house]. Lines:
        house NAME at X,Y [turn 90] [walls b] [tiles b]      the south-west cell of its box; turned about that cell's corner
        level N                                              then rows of # and . (the north row first) and letters for the walls:
        south .D.  north ...  west W.  east .W               . plain, W window, D door; south and north from west to east, east and west from south to north
        roof 0..2 0..1 at 2 ridge x [abut north]             cells across and up, the level it stands on, and an end that runs into a taller wall
    """
    houses = []; h = None; level = None
    for number, line in enumerate(plan.splitlines(), 1):
        words = line.split('#!')[0].split()
        if not words: continue
        bad = lambda why: ValueError(f'line {number} of the plan ({line.strip()!r}): {why}')
        if words[0] == 'house':
            if len(words) < 4 or words[2] != 'at' or len(words) % 2: raise bad('write: house NAME at X,Y [turn 90] [walls b] [tiles b]')
            opts = dict(zip(words[4::2], words[5::2]))
            if set(opts) - {'turn', 'walls', 'tiles'}: raise bad(f'unknown word {", ".join(set(opts) - {"turn", "walls", "tiles"})}')
            turn = int(opts.get('turn', 0))
            if turn not in TURNS: raise bad('turn is 0, 90, 180 or 270')
            h = dict(name=words[1], at=tuple(int(v) for v in words[3].split(',')), turn=turn, walls=opts.get('walls', 'a'), tiles=opts.get('tiles', 'a'), levels={}, roofs=[]); houses.append(h); level = None
        elif h is None: raise bad('a plan starts with a house')
        elif words[0] == 'level': level = int(words[1]); h['levels'][level] = ([], {})
        elif words[0] == 'roof':
            span = lambda s: list(range(int(s.split('..')[0]), int(s.split('..')[-1]) + 1))
            if len(words) not in (7, 9) or words[3] != 'at' or words[5] != 'ridge' or words[6] not in ('x', 'y'): raise bad('write: roof 0..2 0..1 at 1 ridge x [abut north]')
            h['roofs'].append((span(words[1]), span(words[2]), int(words[4]), words[6], words[8] if len(words) == 9 else None))
        elif level is None: raise bad('cells and walls come after a level')
        elif words[0] in SIDES:
            if len(words) % 2: raise bad('each side is followed by its letters')
            h['levels'][level][1].update(zip(words[::2], words[1::2]))
        elif len(words) == 1 and set(words[0]) <= {'#', '.'}: h['levels'][level][0].append(words[0])
        else: raise bad('neither a row of cells nor a side')
    return houses


def _join_roofs(out):
    """A gable that would stand against the next house: where the roof goes on at the same height with the same fall, both ends become
    plain slopes; where a taller wall stands there, the end runs into it. The verges of two houses never lie in each other."""
    roofs = {(x, y, lv): (name, turn) for name, x, y, lv, turn in out if name.startswith('roof')}
    walls = {(x, y, lv) for name, x, y, lv, _ in out if name.startswith(('wall', 'corner_out'))}
    done = []
    for name, x, y, lv, turn in out:
        got = re.match(r'roof_end(_m)?(_abut)?(_b)?$', name)
        if got:
            mirrored, abut, second = got.groups()
            way = -1 if mirrored else 1
            c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
            there = (x + way * c, y + way * s, lv)
            if there in roofs and roofs[there][1] == turn: name = ('roof_abut' + ('' if mirrored else '_m') if abut else 'roof') + (second or '')
            elif there in walls and not abut: name = 'roof_abut' + ('_m' if mirrored else '') + (second or '')
        done.append((name, x, y, lv, turn))
    return done


def cells(plan):
    """[(piece, x, y, level, turn)] of a plan in the town's cells: what a script, or Godot's GridMap, needs to place the pieces again."""
    out = []
    for h in read(plan):
        c, s = round(math.cos(math.radians(h['turn']))), round(math.sin(math.radians(h['turn']))); X, Y = h['at']
        for name, x, y, lv, turn in _house(h):
            cx, cy = x + .5, y + .5                                      # the cell's centre, turned about the house's origin corner
            out.append((name, X + math.floor(c * cx - s * cy), Y + math.floor(s * cx + c * cy), lv, (turn + h['turn']) % 360))
    out = _join_roofs(out)
    taken = {}
    for name, x, y, lv, turn in out:
        layer = 'walls' if name.startswith(('wall', 'corner_out')) else name.split('-')[0].split('_')[0]
        key = (layer, x, y, lv, turn if layer == 'corner' else 0)
        if key in taken: raise ValueError(f'two {layer} pieces in the cell ({x}, {y}) on level {lv}: {taken[key]} and {name}; two houses overlap there')
        taken[key] = name
    return out


def place(plan, collection=None, pieces=None, name='town'):
    """Build a plan of text (see kit.read), or a list of (piece, x, y, level, turn). Every piece is made once and its instances share the
    mesh. -> Placed: {name: object}, with .list, .root and .pieces (the mesh objects, kept out of the scene)."""
    listed = cells(plan) if isinstance(plan, str) else list(plan)
    coll = collection or bpy.context.collection; made = Placed(); pieces = {} if pieces is None else pieces
    for n, *_ in listed:
        if n not in pieces:
            o = make(n, coll); coll.objects.unlink(o); pieces[n] = o
    root = bpy.data.objects.new(name, None); coll.objects.link(root)
    for i, (n, x, y, lv, turn) in enumerate(listed):
        src = pieces[n]; o = bpy.data.objects.new(f'{n}.{x}.{y}.{lv}', src.data)
        for k, v in src.items(): o[k] = v
        o['kit at'] = [x, y, lv]; coll.objects.link(o); o.parent = root
        o.location = position(x, y, lv); o.rotation_euler.z = math.radians(turn)
        made[o.name] = o
    bpy.context.view_layer.update()
    made.list, made.root, made.pieces = listed, root, pieces
    return made


def triangles(objs):
    return sum(len(f.vertices) - 2 for o in objs if o.type == 'MESH' for f in o.data.polygons)
