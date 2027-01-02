"""The road of a drawn meadow into a game. The paint of land.py is worked out inside Blender's nodes, and a file cannot hold nodes, so the
unlit paint is baked (no sun, no shadow: the sun moves in a game), the two tints and the step are written beside it for the engine's
shader, and the grass goes as a few tufts and a list of places. The scene in Blender is left as it was.

    import game
    game.export('out/meadow.glb')                                   # every drawn thing of the scene: .glb, .meadow.json, .grass.glb, .places.json
    for f in game.check('out/meadow.glb'): print(f.severity, f)      # reads the files, not the scene

The shader of the engine: meadow.gdshader (Godot 4), and references/engine-shader.md for any other."""
import ast, base64, json, math, os, struct
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'game.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Matrix, Vector
import drawn, land, finding
from finding import must, should, note
from nodes import Nodes, lin

FORMAT = 'blender-art-skills/meadow'
STEP = (.05, .075)                         # the edge of the shade: smoothstep of (cosine to the sun) x (1 in the sun, 0 in a cast shadow)
ROCK_FULL = (.075, 1.41)                   # stone only: from here to here the light grows from half tone to full
PER_LIGHT = 31.8                           # what Blender's ShaderToRGB reads from a white face that looks at the sun of land.sun
LEAF = dict(open_gain=1.1, half=(-.32, .16), full=(.22, .78), between=.42, deep=.8, highlight=.8)      # land.painted('leaf'), its numbers
DRY = .87                                  # the share of tufts above which a tuft is dry: land.painted('grass')
GRASS_FAR = (30.0, 40.0)                   # metres from the camera: tufts thin out from the first and are gone at the second; the ground colour carries the grass
FAR_GROUND = (.72, .77, .87)               # where the tufts are gone, the ground under them is this much darker (linear), so that it has the tone of the grass it stood for
GRASS_LOW = (.25, .1, .5)                  # blades shade each other under a low sun: lit grass keeps this share at a sun (height of its unit vector) of the second number, all of it from the third
TEXELS = {'turf': (64, 1024), 'rock': (96, 512)}      # pixels to a metre and the largest picture; everything else is painted on the points
TEXTURED = ('turf', 'rock')
GRASS_SHADE = dict(foot=.55, tip=1.0, ground=.3, full=40.0)       # blades do not shade each other in the recipe, so it is painted: a tuft's colour from foot to tip, and the
                                                              # ground under it darker by up to `ground`, fully so from `full` tufts to a square metre
MASKS = {                                  # COLOR_0.a, TEXCOORD_1.x and TEXCOORD_1.y, by kind of paint
    'turf': ('grass cover: 1 where tufts stand thick (with grass only)', '0 (the ground does not move)', 'soil: 1 on the path'), 'rock': ('1', '0', 'moss'), 'bark': ('1', 'wind', '0'),
    'leaf': ("open: 0.5 + open / 2; open is 0 under a ball, 1 on top, lower inside", 'wind', 'mass: the ball, (number + 0.5) / 64'),
    'grass': ('1', 'wind', 'along: 0 at the foot, 1 at the tip'), 'moss': ('1', '0', 'along')}


# --------------------------------------------------------------------------------------------------------------------------------- reading paint
def recipe(mat):
    """What land.painted made this material from: -> (kind, colours, sun tint, shade tint, weather), or None for any other material."""
    key = mat.get('nature recipe') if mat else None
    if not key or 'land' not in mat: return None
    got = ast.literal_eval(key[key.index('|(') + 1:]); kind, colours = got[0], got[1]
    return kind, colours, got[2], got[3], dict(zip(land.WEATHER, got[4:4 + len(land.WEATHER)])) if kind == 'rock' else None


def _values(me, name, default=0.0):
    a = me.attributes.get(name); n = len(me.vertices)
    if a is None: return np.full(n, default, np.float32)
    v = np.empty(len(a.data), np.float32); a.data.foreach_get('value', v)
    if a.domain == 'POINT': return v
    tot = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', tot); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); out = np.zeros(n, np.float32)
    out[lv] = np.repeat(v, tot) if a.domain == 'FACE' else v
    return out


def _wind(o, V, foot, top):
    """The weight of the wind: 0 where the plant meets the ground, 1 at its top, the square of the height between."""
    z = V @ np.array(o.matrix_world)[2, :3] + o.matrix_world.translation.z
    return np.clip((z - foot) / max(top - foot, 1e-6), 0, 1) ** 2


def _masks(o, kind, plant):
    """(alpha of the colour, mask 1, mask 2) for every point of the object's mesh."""
    me = o.data; n = len(me.vertices); one = np.ones(n, np.float32); none = np.zeros(n, np.float32)
    V = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    if kind == 'leaf':
        m = me.attributes.get('mass'); mass = np.zeros(n, np.int32)
        if m is not None: m.data.foreach_get('value', mass)
        return np.clip(.5 + _values(me, 'open') / 2, 0, 1), _wind(o, V, *plant) if plant else none, (mass + .5) / 64
    if kind == 'bark': return one, _wind(o, V, *plant) if plant else none, none
    if kind == 'grass': along = _values(me, 'along'); return one, along ** 2, along
    if kind == 'moss': return one, none, _values(me, 'along')
    return one, none, _values(me, 'soil' if kind == 'turf' else 'moss')


# ----------------------------------------------------------------------------------------------------------------------------------------- baking
def _only(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o


def _unwrap(o, kind):
    me = o.data; uv = me.uv_layers.new(name='picture')
    if kind == 'turf':                                            # seen from above: one piece, no seam
        P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)[:, :2]; lo = P.min(0); size = np.maximum(np.ptp(P, axis=0), 1e-6)
        lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); uv.data.foreach_set('uv', ((P[lv] - lo) / size).astype(np.float32).ravel()); return
    _only(o); bpy.ops.object.mode_set(mode='EDIT')
    try: bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=.006)
    finally: bpy.ops.object.mode_set(mode='OBJECT')


def _picture_size(o, kind):
    per_m, most = TEXELS[kind]; area = sum(p.area for p in o.data.polygons) * max(o.matrix_world.to_scale()) ** 2
    return int(min(most, max(64, 2 ** math.ceil(math.log2(math.sqrt(area) * per_m)))))


def _bake(o, painted, made, picture=None):
    """The unlit paint of o into a picture, or into the colour attribute that is active. painted: {slot: (kind, colours, weather)}."""
    me = o.data
    for i, (kind, colours, weather) in painted.items():
        m = land.painted(kind, colours, name=f'bake {kind}', unlit=True, weather=weather); me.materials[i] = m; made['materials'].append(m.name)      # on the list at once, so that a failed bake leaves nothing
        if picture:
            node = m.node_tree.nodes.new('ShaderNodeTexImage'); node.image = picture; m.node_tree.nodes.active = node
    _only(o); bpy.context.scene.render.bake.target = 'IMAGE_TEXTURES' if picture else 'VERTEX_COLORS'
    bpy.ops.object.bake(type='EMIT', margin=8, use_clear=True)


def _thickness(places, cell=.25):
    """How many tufts stand on a square metre, as a grid over where they are: -> (grid, its lowest corner, cell), each cell the mean of the nine round it."""
    lo = places.min(0) - cell; n = np.ceil((places.max(0) - lo) / cell).astype(int) + 2; G = np.zeros((n[1], n[0])); at = ((places - lo) / cell).astype(int); np.add.at(G, (at[:, 1], at[:, 0]), 1.0 / cell ** 2)
    P = np.pad(G, 1); return sum(P[i:i + n[1], j:j + n[0]] for i in range(3) for j in range(3)) / 9, lo, cell


def _under(o, picture, thick, how):
    """Paints the shade the grass throws on its ground into the ground's picture: darker where the tufts stand thick. The picture is laid from above."""
    G, lo, cell = thick; px = picture.size[0]; me = o.data; P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)[:, :2]; a = P.min(0); size = np.maximum(np.ptp(P, axis=0), 1e-6); M = np.array(o.matrix_world)
    U, V = np.meshgrid((np.arange(px) + .5) / px, (np.arange(px) + .5) / px); local = np.stack([a[0] + U * size[0], a[1] + V * size[1]], -1); world = local @ M[:2, :2].T + M[:2, 3]
    f = np.clip((world - lo) / cell - .5, 0, None); i = np.clip(f.astype(int), 0, np.array((G.shape[1] - 2, G.shape[0] - 2))); t = np.clip(f - i, 0, 1); x, y = i[..., 0], i[..., 1]
    d = _at(G, x, y, t)
    k = 1 - how['ground'] * np.clip(d / how['full'], 0, 1); c = np.empty(px * px * 4, np.float32); picture.pixels.foreach_get(c); c = c.reshape(px, px, 4); c[..., :3] *= (k ** (1 / 2.2))[..., None]; picture.pixels.foreach_set(c.ravel()); picture.update()


def _at(G, x, y, t):
    return (G[y, x] * (1 - t[..., 0]) + G[y, x + 1] * t[..., 0]) * (1 - t[..., 1]) + (G[y + 1, x] * (1 - t[..., 0]) + G[y + 1, x + 1] * t[..., 0]) * t[..., 1]


def _cover(o, thick, how):
    """For every point of the ground: 0 where it is bare, 1 where tufts stand thick. An engine darkens it by this where the tufts are no longer drawn."""
    G, lo, cell = thick; me = o.data; P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', P); M = np.array(o.matrix_world); world = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    f = np.clip((world[:, :2] - lo) / cell - .5, 0, None); i = np.clip(f.astype(int), 0, np.array((G.shape[1] - 2, G.shape[0] - 2))); t = np.clip(f - i, 0, 1)
    return np.clip(_at(G, i[:, 0], i[:, 1], t) / (how['full'] * .5), 0, 1).astype(np.float32)


def _foot(x, how):
    """Paints a tuft darker at the foot than at the tip, by 'along'."""
    me = x.data; along = _values(me, 'along'); a = me.color_attributes['paint']; c = np.empty(len(a.data) * 4, np.float32); a.data.foreach_get('color', c); c = c.reshape(-1, 4)
    c[:, :3] *= (how['foot'] + (how['tip'] - how['foot']) * np.clip(along / .8, 0, 1))[:, None]; a.data.foreach_set('color', c.ravel())


def _plain(name, colour_attribute=None, picture=None, extras=None, card=None):
    """The material that goes into the file: the baked paint as the base colour, dull, so that a plain viewer shows the paint lit its own way."""
    m = bpy.data.materials.new(name); nt = m.node_tree; b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'); b.inputs['Roughness'].default_value = 1.0; b.inputs['Metallic'].default_value = 0.0; b.inputs['Specular IOR Level'].default_value = 0.0
    if card:                                                      # leaf cards: the cluster's colour times the grey picture of the leaves, which also cuts them out
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = card; c = nt.nodes.new('ShaderNodeVertexColor'); c.layer_name = colour_attribute; x = nt.nodes.new('ShaderNodeMix'); x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'; x.inputs[0].default_value = 1.0
        nt.links.new(c.outputs['Color'], x.inputs[6]); nt.links.new(t.outputs['Color'], x.inputs[7]); nt.links.new(x.outputs[2], b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    elif picture: t = nt.nodes.new('ShaderNodeTexImage'); t.image = picture; nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    else: t = nt.nodes.new('ShaderNodeVertexColor'); t.layer_name = colour_attribute; nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    m['meadow'] = extras or {}; return m


def _entry(kind, colours, tints):
    e = {'format': FORMAT, 'kind': kind, 'sun': tints[0], 'shade': tints[1], 'step': list(STEP)}
    if kind == 'leaf': e['highlight'] = colours[2]
    if kind == 'grass': e['dry'] = colours[2]
    return e


def _stand(o, me, made):
    x = bpy.data.objects.new(f'{o.name}_game', me); made['objects'].append(x); bpy.context.scene.collection.objects.link(x); x.matrix_world = o.matrix_world.copy()
    for k in ('land', 'nature', 'species', 'level', 'seed', 'count'):
        if k in o: x[k] = o[k]
    return x


def _copy(o, made, plant=None, painted=None, thick=None, blade=False):
    """A stand-in for o that carries the baked paint and the masks, of the mesh as its modifiers leave it. Everything made is put into
    `made`, to be taken away again. Trees that share their mesh in Blender share it in the file."""
    key = None
    if o.get('nature') in ('wood', 'crown') and not o.modifiers:
        key = (o.data.name, tuple(m.name if m else '' for m in o.data.materials), tuple(round(v, 4) for v in o.matrix_world.to_scale()), plant and (round(o.matrix_world.translation.z - plant[0], 3), round(plant[1] - plant[0], 3)))
        if key in made['shared']: return _stand(o, made['shared'][key], made)
    if o.modifiers: dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    else: me = o.data.copy()
    made['meshes'].append(me); x = _stand(o, me, made)
    if key: made['shared'][key] = me
    slots = painted or {i: (r[0], r[1], r[4]) for i, m in enumerate(me.materials) if (r := recipe(m))}
    for i, m in enumerate(me.materials):
        if i not in slots and m: made['left'].append((o.name, m.name))
    if not slots: return x
    tints = {i: (r[2], r[3]) if (r := recipe(m)) else (land.SUN, land.SHADE) for i, m in enumerate(me.materials)}
    made['tints'] |= {tints[i] for i in slots if i in tints}
    kinds = [s[0] for s in slots.values()]; kind = kinds[0]
    alpha, first, second = (np.empty(len(me.vertices), np.float32) for _ in range(3))
    for k, want, what in (('turf', 'soil', 'no path in the paint, and none for the engine'), ('leaf', 'mass', 'one mass for the whole crown')):
        if k in kinds and want not in me.attributes: bare = made['unmasked']; bare.append(f'{o.name} has no attribute {want!r} ({what})')
    masks = [_masks(x, k, plant) for k in kinds]
    alpha, first, second = (m.copy() for m in masks[0])
    if len(kinds) > 1:                                             # two paints in one mesh: each point takes the masks of its own
        tot = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', tot); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        at = np.repeat(mi, tot)
        for i, mk in zip(slots, masks):
            of = lv[at == i]
            for dst, src in zip((alpha, first, second), mk): dst[of] = src[of]
    picture = None; card = land.card_picture() if kind == 'leaf' and 'picture' in me.uv_layers and any(m and m.get('card') for m in me.materials) else None
    cover = None
    if kind in TEXTURED and len(slots) == 1:
        _unwrap(x, kind); px = made['pixels'].get(kind) or _picture_size(o, kind); picture = bpy.data.images.new(f'{o.name} paint', px, px, alpha=False); made['images'].append(picture)
    else:
        if not card: me.uv_layers.new(name='picture')              # empty, so that the masks arrive as the second set
        c = me.color_attributes.new('paint', 'BYTE_COLOR', 'CORNER' if kind == 'rock' else 'POINT'); me.color_attributes.active_color = c
    _bake(x, slots, made, picture)
    if picture:
        if thick and kind == 'turf': _under(x, picture, thick, GRASS_SHADE); cover = _cover(x, thick, GRASS_SHADE)
        picture.pack()
    elif not card:
        lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
        me.uv_layers['picture'].data.foreach_set('uv', np.column_stack([alpha[lv], np.ones(len(lv))]).astype(np.float32).ravel())      # out of Blender as u; _pack moves it into the colour's fourth number
    if blade and kind == 'grass': _foot(x, GRASS_SHADE)
    uv = me.uv_layers.new(name='masks'); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
    uv.data.foreach_set('uv', np.column_stack([first[lv], 1 - second[lv]]).astype(np.float32).ravel())       # the exporter turns v over
    fourth = alpha if card else cover
    if fourth is not None:                                         # a third set that only carries 'open' (or the grass cover) out of Blender: _pack moves it into the colour's fourth number
        uv = me.uv_layers.new(name='open'); uv.data.foreach_set('uv', np.column_stack([fourth[lv], np.ones(len(lv))]).astype(np.float32).ravel())
    for i, (k, colours, _) in slots.items():
        m = _plain(f'{o.name} {k}', None if picture else 'paint', picture, {**_entry(k, colours, tints.get(i, (land.SUN, land.SHADE))), **({'card': 1, 'level': o.get('level', 'picture')} if card else {})}, card); made['materials'].append(m.name); me.materials[i] = m
    return x


# ------------------------------------------------------------------------------------------------------------------------------------------ export
def _pack(path):
    """Rewrites a .glb as Blender wrote it, smaller and with names: colours as four normalized shorts, the fourth one the leaves' 'open'
    (carried out of Blender in the unused first UV set), UV sets as normalized numbers, which glTF allows, and no '_game' on the names."""
    j, get = read(path)
    with open(path, 'rb') as f: raw = f.read()
    data = raw[28 + struct.unpack('<I', raw[12:16])[0]:]; views, blob = [], bytearray()
    def view(bytes_, target=None, step=None):
        blob.extend(bytes(-len(blob) % 4)); v = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(bytes_)}; blob.extend(bytes_)
        if target: v['target'] = target
        if step: v['byteStride'] = step
        views.append(v); return len(views) - 1
    new = {}
    for mesh in j.get('meshes', []):
        for p in mesh['primitives']:
            a = p['attributes']; textured = 'baseColorTexture' in j['materials'][p['material']].get('pbrMetallicRoughness', {}) if 'material' in p else True
            mat = j['materials'][p['material']] if 'material' in p else {}; card = mat.get('extras', {}).get('meadow', {}).get('card')
            if card: mat['alphaMode'], mat['alphaCutoff'], mat['doubleSided'] = 'MASK', .5, True
            if 'COLOR_0' not in a and 'TEXCOORD_2' in a:
                cover = get(a['TEXCOORD_2'])[:, :1]; i = a.pop('TEXCOORD_2'); a['COLOR_0'] = i; new[i] = ('VEC4', 5123, np.round(np.clip(np.column_stack([np.ones((len(cover), 3)), cover]), 0, 1) * 65535).astype('<u2'))
            elif 'COLOR_0' in a:
                c = get(a['COLOR_0'])
                if card: alpha = get(a['TEXCOORD_2'])[:, :1]; new[a.pop('TEXCOORD_2')] = ('VEC2', 5121, np.zeros((1, 2), 'u1'))
                else: alpha = get(a['TEXCOORD_0'])[:, :1] if not textured else np.ones((len(c), 1))
                new[a['COLOR_0']] = ('VEC4', 5123, np.round(np.clip(np.column_stack([c[:, :3], alpha]), 0, 1) * 65535).astype('<u2'))
            for name in ('TEXCOORD_0', 'TEXCOORD_1'):
                if name not in a: continue
                uv = get(a[name])
                if name == 'TEXCOORD_0' and not textured: new[a[name]] = ('VEC2', 5121, np.zeros((len(uv), 2), 'u1'))
                elif uv.min() >= 0 and uv.max() <= 1: new[a[name]] = ('VEC2', 5123, np.round(uv * 65535).astype('<u2'))
    index = {p['indices'] for m in j.get('meshes', []) for p in m['primitives']}
    for i, a in enumerate(j.get('accessors', [])):
        if i in new:
            kind, comp, values = new[i]; wide = values.shape[1] * values.dtype.itemsize; step = wide + -wide % 4
            out = np.zeros((len(values), step), 'u1'); out[:, :wide] = values.view('u1').reshape(len(values), wide)
            a.update(type=kind, componentType=comp, normalized=True, count=len(values), bufferView=view(out.tobytes(), 34962, step)); a.pop('byteOffset', None); a.pop('min', None); a.pop('max', None)
        else:
            old = j['bufferViews'][a['bufferView']]; wide = np.dtype(_TYPES[a['componentType']]).itemsize * _SIZES[a['type']]; at = old.get('byteOffset', 0) + a.get('byteOffset', 0); step = old.get('byteStride') or wide
            block = np.frombuffer(data, 'u1', step * (a['count'] - 1) + wide, at)[np.arange(a['count'])[:, None] * step + np.arange(wide)]
            a['bufferView'] = view(block.tobytes(), 34963 if i in index else 34962, None if i in index or wide % 4 == 0 else wide + -wide % 4) if i in index or wide % 4 == 0 else view(np.pad(block, ((0, 0), (0, -wide % 4))).tobytes(), 34962, wide + -wide % 4); a.pop('byteOffset', None)
    for im in j.get('images', []):
        old = j['bufferViews'][im['bufferView']]; im['bufferView'] = view(data[old.get('byteOffset', 0):old.get('byteOffset', 0) + old['byteLength']])
    for n in j.get('nodes', []):
        if n.get('name', '').endswith('_game'):
            n['name'] = n['name'][:-5]
            if 'mesh' in n: j['meshes'][n['mesh']]['name'] = n['name']
    for n in j.get('nodes', []):
        if n.get('name', '').startswith('tuft_'): j['meshes'][n['mesh']]['name'] = n['name']
    j['bufferViews'] = views; j['buffers'] = [{'byteLength': len(blob)}]; text = json.dumps(j, separators=(',', ':')).encode(); text += b' ' * (-len(text) % 4); blob.extend(bytes(-len(blob) % 4))
    with open(path, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(blob), b'BIN\0') + blob)

C = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)      # Blender's axes to glTF's: x, z, -y


def _yup(M):
    """A Blender placement as glTF has it."""
    return C @ np.array(M) @ C.T


def _covers(covers):
    """Every tuft of the covers as (source object name, world matrix)."""
    names = {o.name for o in covers}; dg = bpy.context.evaluated_depsgraph_get()
    return [(i.parent.original.name, i.object.original.name, np.array(i.matrix_world)) for i in dg.object_instances if i.is_instance and i.parent and i.parent.original.name in names]


def _gltf(path, objects):
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in objects: o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_extras=True, export_apply=False,
                              export_animations=False, export_lights=False, export_cameras=False, export_vertex_color='MATERIAL', export_image_format='AUTO')
    _pack(path)


def _path(path):
    """'//meadow.glb' beside the .blend, and any other path whole."""
    path = os.fspath(path)
    if path.startswith('//') and not bpy.data.filepath: raise ValueError(f'{path!r}: // is the folder of the .blend, which was never saved: save it first, or give a whole path')
    return os.path.abspath(bpy.path.abspath(path))


def _crowns(j, out, name):
    """Every drawn crown of a written .glb against its level: cards that lost their paint, and a picture tree on its way into a game."""
    for n in j.get('nodes', []):
        e = n.get('extras', {})
        if 'mesh' not in n or e.get('nature') != 'crown': continue
        level = e.get('level'); mats = [j['materials'][p['material']] for p in j['meshes'][n['mesh']]['primitives'] if 'material' in p]; tris = _triangles(j, n['mesh']); who = f'{name}: {n["name"]}'
        if level in drawn.LEVELS and level != 'picture' and not all(m.get('extras', {}).get('meadow', {}).get('card') for m in mats):
            out.append(must(f'{who} is a {level} tree whose leaf cards have lost their paint or their UV map: solid squares in a game', "paint it with land.painted('leaf', card=True), or grow it again and call drawn.foliage"))
        elif level in (None, 'picture') and tris > drawn.LEVELS['near']:
            out.append(should(f'{who} is a picture tree, {tris:,} triangles of leaves: a game cannot draw many of these', "grow it again and call drawn.foliage(t, material, level='near')"))


def _shown(layer):
    """The objects that a render draws: those of collections that are neither switched off for it nor left out of the view layer."""
    if layer.exclude or layer.collection.hide_render: return set()
    return set(layer.collection.objects).union(*(_shown(c) for c in layer.children))


def _show(objects):
    """Shows in the viewport, for the time of an export, what is hidden there and drawn by the render: a hidden scatter has no instances and
    a hidden mesh no modifiers. -> the steps that put it back, to be run last first"""
    back = []; top = bpy.context.scene.collection
    def put(x, name, value): old = getattr(x, name); setattr(x, name, value); back.append(lambda: setattr(x, name, old))
    for o in objects:
        for m in o.modifiers:
            if m.show_viewport != m.show_render: put(m, 'show_viewport', m.show_render)
        if o.visible_get(): continue
        if o.name not in top.objects: top.objects.link(o); back.append(lambda o=o: top.objects.unlink(o))      # a collection may be the one hidden
        if o.hide_viewport: put(o, 'hide_viewport', False)
        if o.hide_get(): o.hide_set(False); back.append(lambda o=o: o.hide_set(True))
    return back


def export(path, objects=None, pixels=None, far=GRASS_FAR):
    """Writes a drawn meadow for a game. path: the .glb of ground, stones, wood and crowns; beside it name.meadow.json (tints, step, sun,
    masks, grass), name.grass.glb (one mesh for each kind of tuft) and name.places.json (a row for each tuft). objects: else every drawn
    thing that the render shows. pixels: {'turf': n, 'rock': n} in place of TEXELS. far: (from, gone) in metres for the grass.
    What is hidden in the viewport alone is written too. The paint is baked with Cycles, on the device the user has set, whatever the
    scene renders with. -> dict: files, notes (findings), seconds of each part."""
    path = _path(path)
    if not path.lower().endswith('.glb'): raise ValueError(f'{path!r}: give a name that ends in .glb')
    if bpy.context.mode != 'OBJECT': raise ValueError('leave Edit Mode (or the mode you are in) first: the export bakes copies, which needs Object Mode')
    sc = bpy.context.scene; bpy.context.view_layer.update()
    shown = _shown(bpy.context.view_layer.layer_collection) if objects is None else None
    def rendered(o): return not o.hide_render and (shown is None or o in shown)
    mine = [o for o in (sc.objects if objects is None else objects) if o.type == 'MESH' and (o.get('land') or o.get('nature')) and rendered(o) and not o.get('meadow loaded')]
    for o in mine:                                                  # a wood brings its crown, a stone its moss
        mine += [c for c in o.children if c.type == 'MESH' and (c.get('land') or c.get('nature') in ('crown', 'leaves', 'twigs')) and rendered(c) and c not in mine]
    unwritten = [o.name for o in sc.objects if o.type == 'MESH' and o not in mine and not o.get('meadow loaded') and rendered(o) and o.visible_get()]
    back = []
    try:
        back = _show(mine); bpy.context.view_layer.update()
        return _write(path, mine, unwritten, pixels, far)
    finally:
        for step in reversed(back): step()


def _write(path, mine, unwritten, pixels, far):
    import time
    sc = bpy.context.scene
    covers = [o for o in mine if o.get('nature') == 'cover' and 'place' in o.modifiers]
    dg = bpy.context.evaluated_depsgraph_get()                   # a scatter that is made real has faces of its own; one of instances has none
    real = [o for o in mine if o.get('nature') == 'cover' and ('place' not in o.modifiers or len(o.evaluated_get(dg).data.polygons))]
    if real: raise ValueError(f'{real[0].name} is a field of grass made real ({len(real[0].evaluated_get(dg).data.polygons):,} faces): a game takes tufts and places; keep the cover as it was made (no tree.plain, no tree.realize)')
    solid = [o for o in mine if o not in covers and len(o.data.polygons)]
    if not solid and not covers: raise ValueError('nothing drawn to export: land.ground, land.boulder, drawn.foliage or flora.cover of tufts')
    made = dict(meshes=[], objects=[], materials=[], images=[], left=[], tints=set(), unmasked=[], shared={}, pixels=dict(pixels or {})); notes = []; seconds = {}
    engine, selected, active = sc.render.engine, [o.name for o in bpy.context.selected_objects], bpy.context.view_layer.objects.active
    bake = [(s, k, getattr(s, k)) for s, k in ((sc.render.bake, 'target'), (sc.render.bake, 'use_selected_to_active'), (sc.render.bake, 'use_cage'), (sc.render.bake, 'use_multires'), (sc.render, 'use_bake_multires')) if hasattr(s, k)]      # the user's own settings, which would stop the bake
    skipped = [o.name for o in mine if o not in covers and o not in solid]
    samples = sc.cycles.samples; stem = path[:-4]; files = [path]; grass = None
    try:
        t0 = time.time(); sc.render.engine = 'CYCLES'; sc.cycles.samples = 4
        for s, k, _ in bake[1:]: setattr(s, k, False)
        plants = {}
        for o in solid:
            if o.get('nature') in ('wood', 'crown'):
                w = o if o.get('nature') == 'wood' else o.parent; base = w.matrix_world.translation.z
                plants[o.name] = (base, base + float(w.get('height', max(w.dimensions.z, 1.0))) * w.matrix_world.to_scale().z)
        rows = _covers(covers) if covers else []
        found = {o.name: sum(r[0] == o.name for r in rows) for o in covers}
        none = [o.name for o in covers if not found[o.name] and o.get('count', 1)]
        if none: raise ValueError(f'{", ".join(none)}: no tuft is found, though the scatter was made with some; see that its modifier is on')
        short = [f'{o.name}: {found[o.name]:,} of {o["count"]:,}' for o in covers if found[o.name] != o.get('count', found[o.name])]
        if short: notes.append(should(f'not every tuft of the scatter is there: {"; ".join(short)}', 'see that nothing hides part of it, or scatter again with flora.cover'))
        thick = _thickness(np.array([M[:2, 3] for _, _, M in rows])) if rows else None
        copies = [_copy(o, made, plants.get(o.name), thick=thick) for o in solid]; seconds['bake'] = time.time() - t0
        t0 = time.time()
        if copies: _gltf(path, copies)
        if covers:
            sources = list(dict.fromkeys(r[1] for r in rows)); tufts = []
            for name in sources:
                o = bpy.data.objects[name]; x = _copy(o, made, blade=True); x.matrix_world.identity(); want = f'tuft_{len(tufts):02d}'
                while want in bpy.data.objects: want += '_'                  # the user's own object of that name keeps it
                x.name = want; tufts.append(x)
            named = [x.name for x in tufts]; _gltf(stem + '.grass.glb', tufts); files.append(stem + '.grass.glb')
            rng = np.random.default_rng(1); table = np.empty((len(rows), 14), np.float32); cells = set()
            for k, (_, name, M) in enumerate(rows):
                G = _yup(M); table[k, :12] = G[:3].ravel(); table[k, 12] = sources.index(name); table[k, 13] = float(rng.random() > DRY); cells.add((round(M[0, 3] * 2), round(M[1, 3] * 2)))
            table = table[np.argsort(rng.random(len(rows)))]                  # in no order, so that the first share of the rows is an even thinning
            with open(stem + '.places.json', 'w', encoding='utf-8') as f: json.dump({'format': FORMAT, 'count': len(rows), 'float32': base64.b64encode(table.tobytes()).decode('ascii')}, f)      # a .json, which an engine packs by itself
            files.append(stem + '.places.json')
            grass = {'meshes': named, 'glb': os.path.basename(stem + '.grass.glb'), 'places': os.path.basename(stem + '.places.json'), 'count': len(rows),
                     'row': '3 x 4 placement, row by row (metres, y up); tuft number; 1 if dry: 14 float32', 'per_m2': round(len(rows) / max(len(cells) * .25, .25), 1), 'far': list(far),
                     'triangles': sum(len(p.vertices) - 2 for n in sources for p in bpy.data.objects[n].data.polygons) // len(sources)}
        seconds['write'] = time.time() - t0
    finally:
        for o in made['objects']: bpy.data.objects.remove(o)
        for me in made['meshes']: bpy.data.meshes.remove(me)
        for name in dict.fromkeys(made['materials']):
            m = bpy.data.materials.get(name)
            if m and not m.users: bpy.data.materials.remove(m)
        for i in made['images']: bpy.data.images.remove(i)
        sc.render.engine, sc.cycles.samples = engine, samples
        for s, k, v in bake: setattr(s, k, v)
        for x in bpy.context.selected_objects: x.select_set(False)
        for n in selected:
            if n in bpy.data.objects: bpy.data.objects[n].select_set(True)
        bpy.context.view_layer.objects.active = active
    if solid: _crowns(read(path)[0], notes, os.path.basename(path))
    pair = next(iter(made['tints'])) if len(made['tints']) == 1 else (land.SUN, land.SHADE)
    lamp = land.found_lamp() or max((o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render), key=lambda o: o.data.energy, default=None)
    way = Vector(lamp.matrix_world.col[2][:3]).normalized() if lamp else Vector((-.6, -.4, .7)).normalized()
    if lamp is None: notes.append(should('the scene has no sun: the one written down is the default, which may stand on the other side', 'land.sun(direction) records yours'))
    data = {'format': FORMAT, 'version': '1.0', 'glb': os.path.basename(path) if solid else None, 'sun_direction': [round(way.x, 4), round(way.z, 4), round(-way.y, 4)], 'sun': pair[0], 'shade': pair[1],
            'far_ground': list(FAR_GROUND), 'grass_low': list(GRASS_LOW),
            'step': list(STEP), 'rock_full': list(ROCK_FULL), 'leaf': LEAF, 'masks': {k: dict(zip(('COLOR_0.a', 'TEXCOORD_1.x', 'TEXCOORD_1.y'), v)) for k, v in MASKS.items()},
            'levels': {f'{a}>{b}': d for (a, b), d in drawn.SWAP.items()}, 'grass': grass}
    with open(stem + '.meadow.json', 'w', encoding='utf-8') as f: json.dump(data, f, indent=1)
    files.append(stem + '.meadow.json')
    if made['left']: notes.append(should(f'not painted by land.painted, so written as they are: {", ".join(f"{a}: {b}" for a, b in made["left"][:5])}', 'paint them with land.painted, or bake them with blender-textures'))
    if len(made['tints']) > 1: notes.append(should(f'this picture has several pairs of tints {sorted(made["tints"])}; the meadow.json says {pair[0]} and {pair[1]}, each material its own', 'keep one pair for a whole picture'))
    if made['unmasked']: notes.append(should(f'a mask is missing: {"; ".join(made["unmasked"][:4])}', 'make the ground with land.ground and the crown with drawn.foliage'))
    if skipped: notes.append(should(f'not written, having no faces of their own (leaves as instances, as tree.grow makes them): {", ".join(skipped[:8])}', "for a game grow the tree again and call drawn.foliage(t, material, level='near'); else blender-export"))
    stale = [os.path.basename(f) for f in (stem + '.grass.glb', stem + '.places.json') if not grass and os.path.exists(f)]
    if stale: notes.append(should(f'left from an earlier export and no part of this one: {", ".join(stale)}', 'delete them'))
    if unwritten: notes.append(note(f'not written, being neither of land.py nor of a plant: {", ".join(unwritten[:8])}{" ..." if len(unwritten) > 8 else ""}', 'export them with blender-export'))
    return {'files': files, 'notes': finding.done(notes, '', 'game.export', True), 'seconds': seconds}


# ----------------------------------------------------------------------------------------------------------------------------------------- reading
_TYPES = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
_SIZES = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def places(path):
    """The rows of a name.places.json: -> array of (count, 14)."""
    with open(path, encoding='utf-8') as f: data = base64.b64decode(json.load(f)['float32'])
    return np.frombuffer(data, '<f4', len(data) // 56 * 14).reshape(-1, 14)


def read(path):
    """A .glb as it is: -> (its JSON, a function that gives the numbers of an accessor as floats)."""
    with open(path, 'rb') as f: raw = f.read()
    if len(raw) < 20 or raw[:4] != b'glTF': raise ValueError(f'{path} is not a .glb')
    n = struct.unpack('<I', raw[12:16])[0]; j = json.loads(raw[20:20 + n]); data = raw[28 + n:]
    def get(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = _SIZES[a['type']]; kind = np.dtype(_TYPES[a['componentType']]); wide = kind.itemsize * k
        step = v.get('byteStride') or wide; at = v.get('byteOffset', 0) + a.get('byteOffset', 0); block = np.frombuffer(data, 'u1', step * (a['count'] - 1) + wide, at)
        out = block[(np.arange(a['count'])[:, None] * step + np.arange(wide))].view(kind).reshape(a['count'], k)
        return out.astype(float) / np.iinfo(kind).max if a.get('normalized') else out.astype(float)
    return j, get


def _triangles(j, mesh): return sum(j['accessors'][p['indices']]['count'] // 3 for p in j['meshes'][mesh]['primitives'])


def _file(path, out, tufts=None):
    j, get = read(path); name = os.path.basename(path); levels = {n['mesh']: n.get('extras', {}).get('level') for n in j.get('nodes', []) if 'mesh' in n}
    for i, mesh in enumerate(j.get('meshes', [])):
        for p in mesh['primitives']:
            mat = j['materials'][p['material']] if 'material' in p else {}; e = mat.get('extras', {}).get('meadow'); pbr = mat.get('pbrMetallicRoughness', {}); who = f'{name}: {mesh["name"]}'
            if not e or not e.get('kind'): out.append(should(f'{who}: material {mat.get("name", "none")} says nothing for the shader (no extras.meadow)', 'paint it with land.painted and write it with game.export')); continue
            textured = 'baseColorTexture' in pbr; card = bool(e.get('card')); need = ['NORMAL', 'TEXCOORD_1'] + (['TEXCOORD_0'] if textured else []) + (['COLOR_0'] if card or not textured else []); lost = [a for a in need if a not in p['attributes']]
            if lost: out.append(must(f'{who}: {", ".join(lost)} is missing, which the shader of {e["kind"]} reads', 'write the file with game.export, and let nothing repack it that drops attributes')); continue
            glow = mat.get('emissiveFactor', [0, 0, 0]); base = pbr.get('baseColorFactor', [1, 1, 1, 1])
            if max(glow) > .5 and max(base[:3]) < .1: out.append(must(f'{who}: material {mat["name"]} is a white glow: the paint did not arrive', 'write the file with game.export'))
            if card and not textured: out.append(must(f'{who}: material {mat["name"]} has lost the picture that cuts its leaf cards out', 'write the file with game.export'))
            if card or not textured:
                c = get(p['attributes']['COLOR_0'])
                if c[:, :3].min() > .98: out.append(must(f'{who}: every vertex colour is white: the paint did not arrive', 'bake again with game.export'))
                if e['kind'] == 'leaf' and (c.shape[1] < 4 or np.ptp(c[:, 3]) < .05): out.append(must(f'{who}: the leaves have no "open" in the alpha of their colours, so no mass turns from light to dark', 'write the file with game.export'))
            m = get(p['attributes']['TEXCOORD_1'])
            if e['kind'] in ('leaf', 'bark', 'grass') and not (e['kind'] == 'bark' and levels.get(i) == 'far') and np.ptp(m[:, 0]) < .05: out.append(should(f'{who}: the wind mask is the same everywhere', 'the plant stands at the height it was grown with'))      # the wood of a far tree is a stump
            if e['kind'] == 'turf' and m[:, 1].max() < .5 and 'path' in mesh['name']: out.append(note(f'{who}: no point of the ground is path', 'land.ground(path=[...])'))
        if tufts is None and any(j['materials'][p['material']].get('extras', {}).get('meadow', {}).get('kind') == 'grass' for p in mesh['primitives'] if 'material' in p):
            moss = 'moss' in mesh['name']
            if not moss and _triangles(j, i) > 2_000: out.append(must(f'{name}: {mesh["name"]} is a field of real grass, {_triangles(j, i):,} triangles', 'keep the cover as flora.cover made it: game.export writes the tufts once and a list of places'))
        if tufts is not None and _triangles(j, i) > tufts: out.append(must(f'{name}: {mesh["name"]} is no tuft, it has {_triangles(j, i):,} triangles (a tuft under {tufts})', 'a field of real grass: keep the cover as flora.cover made it'))
    return j


def check(path, quiet=False):
    """Reads what game.export wrote, from the files alone: paint and masks that the shader needs, no white glow, no field of real grass,
    tufts and places that belong together. -> findings"""
    path = _path(path); out = []; stem = path[:-4]
    again = 'write all the files with one game.export, and keep them together'
    try:
        with open(stem + '.meadow.json', encoding='utf-8') as f: data = json.load(f)
    except (OSError, ValueError):
        out.append(must(f'{os.path.basename(stem)}.meadow.json is missing or cannot be read', again)); return finding.done(out, '', 'game.check', quiet)
    if data.get('format') != FORMAT: out.append(must(f'{stem}.meadow.json is not a meadow file of this skill', 'write it with game.export'))
    if data.get('glb'):
        if os.path.exists(path): _crowns(_file(path, out), out, os.path.basename(path))
        else: out.append(must(f'{os.path.basename(path)} is missing', 'write all the files with one game.export, and keep them together'))
    g = data.get('grass')
    if g:
        folder = os.path.dirname(path); lost = [g[k] for k in ('glb', 'places') if not os.path.exists(os.path.join(folder, g.get(k, '?')))]
        if lost:
            out.append(must(f'the grass needs {", ".join(lost)}, which is missing', 'write all the files with one game.export, and keep them together'))
            return finding.done(out, '', 'game.check', quiet)
        j = _file(os.path.join(folder, g['glb']), out, tufts=500)
        have = {n['name'] for n in j.get('nodes', []) if 'mesh' in n}
        if set(g['meshes']) - have: out.append(must(f'the grass list names {sorted(set(g["meshes"]) - have)} which {g["glb"]} does not have', 'write both with one game.export'))
        try: table = places(os.path.join(folder, g['places']))
        except (ValueError, KeyError, TypeError): out.append(must(f'{g["places"]} cannot be read', again)); return finding.done(out, '', 'game.check', quiet)
        size = len(table)
        if size and not np.abs(table[:, [0, 1, 2, 4, 5, 6, 8, 9, 10]]).max(1).min(): out.append(must(f'{g["places"]} holds tufts of no size', again))
        if size != g['count']: out.append(must(f'{g["places"]} holds {size:,} places, the list says {g["count"]:,}', 'write both with one game.export'))
    return finding.done(out, '', 'game.check', quiet, f'{os.path.basename(path)} reads as a meadow for a game')


# ------------------------------------------------------------------------------------------------------------------- the engine's shader, in Blender
def _look(mat, sun):
    """The recipe of references/engine-shader.md as a Blender material, from nothing but what an imported file holds."""
    e = mat['meadow']; kind = e['kind']; old = mat.node_tree
    tex = next((n.image for n in old.nodes if n.type == 'TEX_IMAGE' and n.image), None)
    n = Nodes(f'engine {mat.name}'); m = n.mat; nt = n.nt
    mix, ramp, math_ = n.mix, n.ramp, n.math
    card = bool(e.get('card'))
    if card:
        t = n.add('TexImage'); t.image = tex; c = n.add('VertexColor', layer_name=e['colours']); paint, alpha = mix(1.0, c.outputs['Color'], t.outputs['Color'], 'MULTIPLY'), c.outputs['Alpha']
    elif tex: t = n.add('TexImage'); t.image = tex; paint, alpha = t.outputs['Color'], 1.0
    else: c = n.add('VertexColor', layer_name=e['colours']); paint, alpha = c.outputs['Color'], c.outputs['Alpha']
    masks = n.add('SeparateXYZ', {'Vector': n.add('UVMap', uv_map=e['uv']).outputs['UV']})
    rgb = lambda h: _lin3(h)
    if kind == 'leaf':
        way = n.add('CombineXYZ', {k: float(v) for k, v in zip('XYZ', sun)}).outputs[0]
        geo = n.add('NewGeometry'); facing = n.add('VectorMath', {0: geo.outputs['Normal'], 1: way}, operation='DOT_PRODUCT').outputs['Value']
        if card: facing = math_('MULTIPLY', facing, math_('SUBTRACT', 1.0, math_('MULTIPLY', geo.outputs['Backfacing'], 2.0)))
        opened = math_('SUBTRACT', math_('MULTIPLY', alpha, 2.0), 1.0); l = math_('ADD', facing, math_('MULTIPLY', math_('SUBTRACT', opened, .5), LEAF['open_gain']))
        half, full = ramp(l, *LEAF['half']), ramp(l, *LEAF['full']); a = LEAF['between']
        between = _hex([a * x + (1 - a) * y for x, y in zip(rgb(e['shade']), rgb(e['sun']))]); deep = _hex([LEAF['deep'] * x for x in rgb(e['shade'])])
        paint = mix(math_('MULTIPLY', full, LEAF['highlight']), paint, e['highlight']); tint = mix(half, deep, mix(full, between, e['sun']))
    else:
        if kind == 'grass':                                       # a few tufts are dry: the engine's list says which, here each object does
            dry = n.add('SeparateXYZ', {'Vector': n.add('ObjectInfo').outputs['Color']}).outputs['X']      # load() sets it from the list
            along = math_('SUBTRACT', 1.0, masks.outputs['Y'])          # the importer turns v back over
            paint = mix(math_('MULTIPLY', dry, ramp(along, .05, .85)), paint, e['dry'])
        seen = n.add('ShaderToRGB', {'Shader': n.add('BsdfDiffuse', {'Color': (1, 1, 1, 1)})}); light = n.add('RGBToBW', {'Color': seen.outputs[0]}).outputs[0]
        s = math_('DIVIDE', light, PER_LIGHT); lit = ramp(s, *e['step'])
        if kind == 'grass':                                       # blades shade each other under a low sun
            t = min(max((sun[2] - GRASS_LOW[1]) / (GRASS_LOW[2] - GRASS_LOW[1]), 0.0), 1.0); lit = math_('MULTIPLY', lit, GRASS_LOW[0] + (1 - GRASS_LOW[0]) * t * t * (3 - 2 * t))
        tint = mix(lit, e['shade'], e['sun'])
        if kind == 'rock':
            full = ramp(s, *ROCK_FULL); half = _hex([.5 * x + .5 * y for x, y in zip(rgb(e['shade']), rgb(e['sun']))]); tint = mix(lit, e['shade'], mix(full, half, e['sun']))
    out = n.add('Emission', {'Color': mix(1.0, paint, tint, 'MULTIPLY')}).outputs[0]
    if card: out = n.add('MixShader', {0: math_('GREATER_THAN', t.outputs['Alpha'], .5), 1: n.add('BsdfTransparent').outputs[0], 2: out}).outputs[0]; m.surface_render_method = 'DITHERED'
    nt.links.new(out, n.out.inputs['Surface']); return m


def _lin3(h): return lin(h)[:3]


def _hex(c): return land._hex(c)


def engine_look(objects, sun=(-.6, -.4, .7)):
    """Gives imported meadow objects the material of the engine's shader, in Blender and for Eevee, so that an exported meadow can be held
    beside the original. sun: where it stands, as for land.sun. -> how many materials were made"""
    way = Vector(sun).normalized(); done = {}
    for o in objects:
        if o.type != 'MESH': continue
        me = o.data
        for i, mat in enumerate(me.materials):
            if not mat or 'meadow' not in mat: continue
            if mat.name not in done:
                e = dict(mat['meadow'].to_dict() if hasattr(mat['meadow'], 'to_dict') else mat['meadow'])
                if len(me.uv_layers) < 2: raise ValueError(f'{o.name}: no second UV set, which holds the masks')
                e['uv'] = me.uv_layers[1].name; e['colours'] = me.color_attributes[0].name if len(me.color_attributes) else ''
                mat['meadow'] = e; done[mat.name] = _look(mat, way)
            me.materials[i] = done[mat.name]
    return len(done)


def load(path, sun=(-.6, -.4, .7)):
    """An exported meadow read back into the scene in hand, grass in its places, with the engine's recipe as its material: what a game
    should show, for a picture beside the original. The scene needs what a drawn meadow needs: Eevee, Standard, a sun (land.sun) and a
    sky no brighter than 1. -> the objects"""
    path = _path(path); stem = path[:-4]; sc = bpy.context.scene
    with open(stem + '.meadow.json', encoding='utf-8') as f: data = json.load(f)
    def bring(file):
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=file); return [o for o in bpy.data.objects if o not in before]
    got = bring(path) if data.get('glb') else []; g = data.get('grass')
    if g:
        folder = os.path.dirname(os.path.abspath(path)); parts_ = {o.name.split('.')[0]: o for o in bring(os.path.join(folder, g['glb']))}
        tufts = [parts_[n] for n in g['meshes']]; rows = places(os.path.join(folder, g['places']))
        engine_look(tufts, sun)
        for row in rows:
            G = np.eye(4); G[:3] = row[:12].reshape(3, 4); o = tufts[int(row[12])].copy(); sc.collection.objects.link(o); o.matrix_world = Matrix((C.T @ G @ C).tolist()); o.color = (float(row[13]), 0, 0, 1); o.visible_shadow = False; got.append(o)      # grass throws no shadow in the recipe: its shade is in the paint
        for o in tufts: bpy.data.objects.remove(o)
    engine_look(got, sun)
    for o in got: o['meadow loaded'] = True                       # a picture to compare with: the next export leaves it out
    return got
