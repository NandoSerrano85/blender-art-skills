"""Dust in a beam of light, snow, rain and falling leaves. Set the camera, the light and the frame range first.

    import particles as p
    p.dust()                                  # motes, seen only where the lamp reaches them; air.shafts (blender-lighting-render) draws the beam
    p.snow(wind=.5, loop=True)                # loop: the last frame runs into the first
    p.rain()
    p.leaves(oak)                             # a Tree of blender-nature: its own leaves fall from its crown
    p.snow(drawn=True)                        # flat shapes for a cel picture (view transform Standard)

Every piece's place is worked out from the frame number by geometry nodes. Nothing is cached or baked: any frame renders alone, frame 1 is
already full, and a seed gives one result. Snow, rain and leaves fill a box that goes with the camera, so it may move and turn; each piece
keeps its own path through the world. Dust, and the leaves of a tree, stay in their place. area=((x, y, z), (x, y, z)) gives a fixed box.
"""
import contextlib, json, math, random, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'particles.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import bmesh
import numpy as np
from mathutils import Matrix, Vector

LINES = 720                                    # falling things are sized as for a picture at least this high
MOST = 200000                                  # pieces in one effect
MARK, PIECE = 'blender_particles', 'blender_particle_piece'      # only what carries these is ever taken away


def clear(kind=None):
    """Take away the effects of this scene, or those of one kind: 'dust', 'snow', 'rain', 'leaves'."""
    for o in list(bpy.context.scene.objects):
        if o.get(MARK) and (kind is None or o[MARK] == kind): _remove(o)


def _remove(o):
    sc = bpy.context.scene
    if any(x != sc for x in o.users_scene):                                        # another scene holds it too: leave it to that one
        for col in [sc.collection, *sc.collection.children_recursive]:
            if o.name in col.objects and not any(x != sc and (col == x.collection or col in x.collection.children_recursive) for x in bpy.data.scenes): col.objects.unlink(o)
        if o.name in sc.objects: print(f'{o.name} lies in a collection that another scene shares: it stays in both')
        return
    me, groups = o.data, [m.node_group for m in o.modifiers if m.type == 'NODES' and m.node_group]
    bpy.data.objects.remove(o)
    if not me.users: bpy.data.meshes.remove(me)
    mine = set()
    for g in groups:
        if g.users: continue                                                    # a copy of the effect still uses the tree, and so its pieces
        mine |= {n.inputs['Object'].default_value for n in g.nodes if n.bl_idname == 'GeometryNodeObjectInfo' and n.inputs['Object'].default_value}
        bpy.data.node_groups.remove(g)
    for x in mine:                                                              # only what a builder made, and only once nothing else holds it
        if not x.get(PIECE) or x.users_scene or x.users > 1: continue
        mesh = x.data; paints = [m for m in mesh.materials if m]; bpy.data.objects.remove(x)
        if not mesh.users: bpy.data.meshes.remove(mesh)
        for m in set(paints):
            if m.get(PIECE) and not m.users: bpy.data.materials.remove(m)


def notes():
    """In words, for each effect of the scene, what of it leaves Blender in a file."""
    return [f'{o.name}: nothing of its motion leaves in a .glb or .fbx (no piece at all unless made real, then one still pose); for a game, make the effect in the engine. '
            'A .usd or .abc holds it only after a Realize Instances node at the end of its node tree.' for o in bpy.context.scene.objects if o.get(MARK)]


# --- what the camera sees

def _frames(frames=None, every=False):
    sc = bpy.context.scene; a, b = frames or (sc.frame_start, sc.frame_end)
    n = min(int(b - a), 240) if every else 8
    return sorted({int(round(a + (b - a) * i / max(n, 1))) for i in range(n + 1)})


def _moves(o):
    """Is the object somewhere else, or of another shape, at another frame?"""
    while o:
        if o.animation_data or getattr(o, 'constraints', None): return True
        body = getattr(o, 'rigid_body', None)
        if body and (body.type == 'ACTIVE' or body.kinematic): return True
        if getattr(o, 'type', None) == 'MESH' and o.data.shape_keys and o.data.shape_keys.animation_data: return True
        for m in getattr(o, 'modifiers', ()):
            if m.type in ('ARMATURE', 'CLOTH', 'SOFT_BODY', 'OCEAN', 'WAVE', 'HOOK', 'MESH_SEQUENCE_CACHE', 'MESH_CACHE'): return True
            if m.type == 'NODES' and m.node_group and any(n.bl_idname in ('GeometryNodeInputSceneTime', 'GeometryNodeSimulationOutput') for n in m.node_group.nodes): return True
        o = getattr(o, 'parent', None)
    return False


def _keyed():
    """[(thing, path to the owner, property, index or None, value)] of all that has keys: a change of frame puts the keyed value back, also where
    it was changed by hand and not keyed yet. As export.py does it; the owner is kept as a path and looked up again when it is written."""
    out = []
    owners = [x for kind in ('objects', 'lights', 'cameras', 'meshes', 'materials', 'worlds', 'scenes', 'shape_keys', 'curves', 'node_groups') for x in getattr(bpy.data, kind)]
    owners += [x.node_tree for kind in ('materials', 'worlds', 'lights') for x in getattr(bpy.data, kind) if getattr(x, 'node_tree', None)]
    for x in owners:
        ad = getattr(x, 'animation_data', None)
        if not ad: continue
        actions = [(ad.action, getattr(ad, 'action_slot', None))] + [(s.action, getattr(s, 'action_slot', None)) for t in ad.nla_tracks for s in t.strips]
        for action, slot in actions:
            if not action or slot is None: continue
            for c in [c for layer in action.layers for strip in layer.strips if strip.channelbag(slot) for c in strip.channelbag(slot).fcurves]:
                path = c.data_path; cut = path.rfind('["') if path.endswith('"]') else path.rfind('.') + 1
                head, prop = path[:cut].rstrip('.'), path[cut:]
                try:
                    owner = x.path_resolve(head) if head else x
                    value = owner[json.loads(prop[1:-1])] if prop[0] == '[' else getattr(owner, prop)
                    index = c.array_index if hasattr(value, '__len__') and not isinstance(value, str) else None
                    out.append((x, head, prop, index, value[index] if index is not None else value))
                except (AttributeError, TypeError, ValueError, KeyError, IndexError): continue
    return out


@contextlib.contextmanager
def _kept():
    """Whatever frames are looked at inside, the scene stands afterwards as it stood, also what was set by hand and not keyed."""
    sc = bpy.context.scene; frame = (sc.frame_current, sc.frame_subframe); keyed = _keyed()
    try: yield
    finally:
        sc.frame_set(frame[0], subframe=frame[1])
        for thing, head, prop, index, value in keyed:
            try:
                owner = thing.path_resolve(head) if head else thing
                if index is None: setattr(owner, prop, value) if prop[0] != '[' else owner.__setitem__(json.loads(prop[1:-1]), value)
                else: (getattr(owner, prop) if prop[0] != '[' else owner[json.loads(prop[1:-1])])[index] = value
            except (AttributeError, TypeError, ValueError, KeyError, IndexError): continue
        bpy.context.view_layer.update()


def _places(names):
    """{name: the corners of the box round all that the named object puts into the scene at this frame, and how many things that is}."""
    got = {}
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        top = (i.parent if i.is_instance else i.object).original.name
        if top not in names: continue
        M = np.array(i.matrix_world); B = np.array([c[:] for c in i.object.bound_box]) @ M[:3, :3].T + M[:3, 3]
        was = got.get(top); got[top] = [B.min(0), B.max(0), 1] if was is None else [np.minimum(was[0], B.min(0)), np.maximum(was[1], B.max(0)), was[2] + 1]
    return {n: [*map(float, a), *map(float, b), k] for n, (a, b, k) in got.items()}


def _differ(a, b): return a is None or b is None or max(abs(x - y) for x, y in zip(a, b)) > 1e-3


def _changing(names):
    """Of the named objects, those that are elsewhere or of another size at some of a few frames of the shot, whatever moves them."""
    sc = bpy.context.scene; out = set()
    with _kept():
        first = None
        for f in _frames():
            sc.frame_set(f); now = _places(names)
            if first is None: first = now
            else: out |= {n for n in names if _differ(first.get(n), now.get(n)) and (n in first or n in now)}
    return out


def _marked():
    """The cameras that markers of the timeline switch between, within the shot."""
    sc = bpy.context.scene; marks = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    before = [m for m in marks if m.frame <= sc.frame_start]
    return {m.camera for m in marks if sc.frame_start < m.frame <= sc.frame_end} | ({before[-1].camera} if before else {sc.camera} if marks else set())


def _one_camera(kind, camera, area):
    cams = _marked() - {None}
    if len(cams) < 2 or area: return
    names = ', '.join(sorted(c.name for c in cams))
    if camera: print(f'{kind}: markers switch between {names}, and the effect fills the view of {camera.name} alone'); return
    raise ValueError(f'{kind}: markers switch between the cameras {names}, and one effect follows one camera. Give area= round all that they see, or camera= and render each shot by itself')


def _camera(camera, name):
    cam = camera or bpy.context.scene.camera
    if not cam or cam.type != 'CAMERA': raise ValueError(f'{name}: there is no camera to fill the view of. Set the camera first, or give area=((x, y, z), (x, y, z))')
    return cam


def views(camera, frames=None, every=False):
    """[(inverse turn and place of the camera, half width and half height of the view at one metre, shift x, shift y, orthographic)] at nine frames of the shot;
    every: at each frame of it."""
    sc = bpy.context.scene; out = []
    with _kept():
        for f in _frames(frames, every):
            sc.frame_set(f); c = camera.data; corners = c.view_frame(scene=sc); ortho = c.type == 'ORTHO'
            xs, ys = [v.x / (1 if ortho else -v.z) for v in corners], [v.y / (1 if ortho else -v.z) for v in corners]
            M = camera.matrix_world.normalized()
            out.append((np.array(M.inverted()), np.array(M), (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, ortho))
    return out


def in_view(P, view, near, far, margin=0.0):
    """Which of the points (n, 3) a view of views() holds, between near and far metres before the camera; margin: a share of the frame past its edges."""
    inv, _, w, h, sx, sy, ortho = view
    q = P @ inv[:3, :3].T + inv[:3, 3]; d = -q[:, 2]; k = np.ones_like(d) if ortho else np.maximum(d, 1e-9)
    return (d >= near) & (d <= far) & (np.abs(q[:, 0] / k - sx) <= w * (1 + margin)) & (np.abs(q[:, 1] / k - sy) <= h * (1 + margin))


def pixel(camera, frames=None, least=LINES):
    """The angle (radians) that one pixel of the render spans, up and down, counting at least `least` lines; for an orthographic camera the metres."""
    sc = bpy.context.scene; return 2 * views(camera, frames)[0][3] / max(sc.render.resolution_y, least)


def _corners(view, near, far):
    """The eight corners of what one view of views() holds."""
    _, M, w, h, sx, sy, ortho = view; out = []
    for d in (near, far):
        k = 1 if ortho else d
        out += [M[:3, :3] @ ((sx + a * w) * k, (sy + b * h) * k, -d) + M[:3, 3] for a in (-1, 1) for b in (-1, 1)]
    return out


def _around(seen, near, far):
    """The box that goes with the camera. -> (its size, its middle in each view). As wide as the widest turn of the view about its middle,
    so that a camera may turn any way round and never meet an edge; as high as the views of the shot need."""
    mid = [v[1][:3, 3] - v[1][:3, 2] * (near + far) / 2 for v in seen]
    rel = np.concatenate([np.array(_corners(v, near, far)) - c for v, c in zip(seen, mid)])
    wide = 2.1 * float(np.hypot(rel[:, 0], rel[:, 1]).max())
    return np.array([wide, wide, 2 * float(np.abs(rel[:, 2]).max()) + 2.0]), mid


def _box(seen, near, far, within=None):
    """The box round all that the views hold between near and far; within: (lo, hi) that it must stay inside."""
    pts = [p for v in seen for p in _corners(v, near, far)]
    lo, hi = np.min(pts, 0), np.max(pts, 0)
    if within:
        a, b = np.maximum(lo, within[0]), np.minimum(hi, within[1])
        if (b - a > .05).all(): lo, hi = a, b
    return lo, hi


def _in_one(lo, hi, seen, near, far):
    """The share of the box that one view holds, as a mean over the views."""
    P = lo + np.random.default_rng(0).random((20000, 3)) * (hi - lo)
    return float(np.mean([in_view(P, v, near, far).mean() for v in seen]))


def _rendered():
    """The objects that a render shows: not hidden, and in no collection that is hidden or left out."""
    out = set()

    def walk(layer):
        if layer.exclude or layer.collection.hide_render: return
        out.update(o for o in layer.collection.objects if not o.hide_render)
        for c in layer.children: walk(c)

    walk(bpy.context.view_layer.layer_collection); return out


def _hollow(o):
    """Is it a volume and nothing else, as a box of fog is?"""
    paints = [s.material for s in o.material_slots if s.material]

    def surface(m):
        out = m.node_tree and next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
        return not out or out.inputs['Surface'].is_linked or not out.inputs['Volume'].is_linked

    return bool(paints) and not any(surface(m) for m in paints)


def _sky(o, box):
    """Is it a shell or a layer that spans the whole box and comes nowhere near it: a sky, not a roof."""
    B = np.array([o.matrix_world @ Vector(c) for c in o.bound_box]); a, b = B.min(0), B.max(0)
    if not ((a[:2] <= box[0][:2]).all() and (b[:2] >= box[1][:2]).all()): return False
    mid = (box[0] + box[1]) / 2; far = float(np.linalg.norm(box[1] - box[0]))
    try:
        ok, at, _, _ = o.closest_point_on_mesh(o.matrix_world.inverted() @ Vector(mid))
        return bool(ok) and (o.matrix_world @ at - Vector(mid)).length > far
    except RuntimeError:                                                        # hidden in the viewport: by its box then
        out = np.maximum(np.maximum(a - mid, mid - b), 0)
        return float(np.linalg.norm(out) if out.any() else min((mid - a).min(), (b - mid).min())) > far


def _scene_box(box=None):
    """The corners of the meshes that a render shows, effects, air and fog left out, and with a box also the sky round it."""
    P = []
    for o in _rendered():
        if o.type == 'MESH' and not o.get(MARK) and not o.get('air') and o.visible_camera and not _hollow(o) and not (box is not None and _sky(o, box)):
            P += [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (np.min(P, 0), np.max(P, 0)) if P else None


def _stops(o, shadows):
    """Does a mesh stop the light of a lamp (shadows) or what falls? The one answer for the node tree and for the builder's own rays."""
    if o.get(MARK) or o.get('air') or _hollow(o) or not (o.visible_shadow if shadows else o.visible_shadow or o.visible_camera): return False
    return not (any(m.type == 'PARTICLE_SYSTEM' for m in o.modifiers) and not o.show_instancer_for_render)


def _occluders(shadows=False, box=None, skip=()):
    """What lies in the way: of the light of a lamp (shadows: what casts one), else of what falls. A collection instance counts. Fog does not,
    and with a box (its two corners) nor does the sky round it."""
    out = []
    for o in sorted(_rendered(), key=lambda x: x.name):
        if o in skip or o.get(MARK): continue
        if o.type == 'EMPTY' and o.instance_type == 'COLLECTION' and o.instance_collection and not o.get('air'): out.append(o); continue
        if o.type != 'MESH' or not _stops(o, shadows): continue
        if not o.data.polygons and not o.modifiers: continue
        if box is not None and _sky(o, box): continue
        out.append(o)
    return out


def _names(objects):
    """The names of the objects, and of all that their collection instances hold."""
    out = set()
    for o in objects:
        out.add(o.name)
        if o.instance_type == 'COLLECTION' and o.instance_collection: out |= _names(o.instance_collection.all_objects)
    return out


@contextlib.contextmanager
def _without_effects():
    """Rays must not wade through a hundred thousand pieces: the effects leave the viewport while they are cast."""
    hidden = [o for o in bpy.context.scene.objects if o.get(MARK) and not o.hide_viewport]
    for o in hidden: o.hide_viewport = True
    bpy.context.view_layer.update()
    try: yield
    finally:
        for o in hidden: o.hide_viewport = False
        bpy.context.view_layer.update()


def _stopped(p, way, length, names):
    """The first of the named objects that a ray from p meets, or None."""
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene; p = Vector(p); way = Vector(way)
    for _ in range(12):
        hit, at, _, _, ob, _ = sc.ray_cast(dg, p, way, distance=length)
        if not hit: return None
        if ob.name in names: return ob.name
        length -= (at - p).length + 1e-3; p = at + way * 1e-3
    return None


# --- materials and shapes

def _lin(c):
    if isinstance(c, str): c = tuple(int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c[:3])


def _flat(name, color, strength=1.0, alpha=1.0):
    """A flat colour that no light changes."""
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    e, out = N('ShaderNodeEmission'), N('ShaderNodeOutputMaterial'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength; top = e.outputs[0]
    if alpha < 1:
        mix, t = N('ShaderNodeMixShader'), N('ShaderNodeBsdfTransparent'); mix.inputs[0].default_value = alpha; L(t.outputs[0], mix.inputs[1]); L(top, mix.inputs[2]); top = mix.outputs[0]
    L(top, out.inputs['Surface']); m.diffuse_color = (*color, 1); m[PIECE] = 1; return m


def _lit(name, color, through=.5, glow=0.0, alpha=1.0, gloss=0.0):
    """A surface that takes light from before and from behind, as a flake, a drop or a leaf does."""
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    d, t, mix, out = N('ShaderNodeBsdfDiffuse'), N('ShaderNodeBsdfTranslucent'), N('ShaderNodeMixShader'), N('ShaderNodeOutputMaterial')
    d.inputs['Color'].default_value = t.inputs['Color'].default_value = (*color, 1); mix.inputs[0].default_value = through; L(d.outputs[0], mix.inputs[1]); L(t.outputs[0], mix.inputs[2]); top = mix.outputs[0]
    if glow:
        e, add = N('ShaderNodeEmission'), N('ShaderNodeAddShader'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = glow; L(top, add.inputs[0]); L(e.outputs[0], add.inputs[1]); top = add.outputs[0]
    if alpha < 1:
        a, clear_ = N('ShaderNodeMixShader'), N('ShaderNodeBsdfTransparent'); a.inputs[0].default_value = alpha; L(clear_.outputs[0], a.inputs[1]); L(top, a.inputs[2]); top = a.outputs[0]
    L(top, out.inputs['Surface']); m.diffuse_color = (*color, 1); m[PIECE] = 1; return m


def _soft(material, near=0.0, far=0.0, least=.45, edge=.75):
    """A soft shape: see-through toward its rim (edge: how far), and through all of it near the lens: at `near` metres `least` of it, from `far` on all."""
    nt = material.node_tree; N, L = nt.nodes.new, nt.links.new; out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    top = out.inputs['Surface'].links[0].from_socket; see, mix, rim, keep = N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader'), N('ShaderNodeLayerWeight'), N('ShaderNodeMapRange')
    rim.inputs['Blend'].default_value = .5
    for name, value in (('From Min', .2), ('From Max', 1.0), ('To Min', 1.0), ('To Max', 1.0 - edge)): keep.inputs[name].default_value = value
    L(rim.outputs['Facing'], keep.inputs['Value']); amount = keep.outputs[0]
    if far > near:
        away, how, times = N('ShaderNodeCameraData'), N('ShaderNodeMapRange'), N('ShaderNodeMath'); times.operation = 'MULTIPLY'
        for name, value in (('From Min', near), ('From Max', far), ('To Min', least), ('To Max', 1.0)): how.inputs[name].default_value = value
        L(away.outputs['View Distance'], how.inputs['Value']); L(how.outputs[0], times.inputs[0]); L(amount, times.inputs[1]); amount = times.outputs[0]
    L(amount, mix.inputs[0]); L(see.outputs[0], mix.inputs[1]); L(top, mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
    return material


def _piece(name, verts, faces, material, smooth=False):
    """An object that is in no scene: only the nodes see it."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.materials.append(material)
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); o[PIECE] = 1; return o


def _lump(name, material, seed, rough=.35):
    """A small uneven ball, radius 1."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); rng = random.Random(seed)
    for v in bm.verts: v.co *= 1 + rng.uniform(-rough, rough)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(material); me.shade_smooth()
    o = bpy.data.objects.new(name, me); o[PIECE] = 1; return o


def _disc(name, material, corners=6, notch=1.0):
    """A flat shape in the XY plane, radius 1; notch under 1 draws every second corner in: a star."""
    n = corners if notch == 1 else corners * 2
    V = [(math.cos(math.tau * i / n) * (notch if i % 2 and notch < 1 else 1), math.sin(math.tau * i / n) * (notch if i % 2 and notch < 1 else 1), 0) for i in range(n)]
    return _piece(name, V, [list(range(n))], material)


def _streak(name, material, taper=False):
    """A drop drawn out along Z: length 1, half width 1, pointed at both ends; taper: a drawn line, thick near its head and thin up its tail."""
    if taper: return _piece(name, [(0, 0, -.5), (1, 0, -.34), (0, 0, .5), (-1, 0, -.34)], [(0, 1, 2, 3)], material)
    return _piece(name, [(0, 0, -.5), (1, 0, -.18), (1, 0, .3), (0, 0, .5), (-1, 0, .3), (-1, 0, -.18)], [(0, 1, 2, 3, 4, 5)], material)


def _leaf_shape(name, material, seed):
    """A leaf of length 1 in the XY plane, folded a little along its middle."""
    rng = random.Random(seed); n = 7; V, F = [], []
    for i in range(n):
        t = i / (n - 1); w = .32 * math.sin(math.pi * min(1, t * .92 + .04)) ** .8 * (1 - .35 * t); bend = .1 * (t - .5) ** 2 * rng.uniform(-1, 2)
        V += [(-w, t - .5, .09 * w / .32 + bend), (0, t - .5, bend), (w, t - .5, .09 * w / .32 + bend)]
    for i in range(n - 1): a = i * 3; F += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
    return _piece(name, V, F, material, smooth=True)


def leaves_of(tree):
    """A few single leaves cut out of the twigs of a tree of blender-nature: objects of their own, middle at the origin, longest along Y,
    each as long as the leaves on the crown are. tree: a Tree or its wood object."""
    wood = getattr(tree, 'wood', tree); lv = next((c for c in wood.children if c.get('nature') == 'leaves'), None)
    if lv is None: raise ValueError(f'leaves: {wood.name} bears no leaves (bare in winter, or not a tree from tree.grow). Give a tree in leaf, or leave tree out')
    m = lv.modifiers.get('place'); g = m and m.node_group
    if g is None: raise ValueError(f'leaves: the leaves of {wood.name} were made real. Make the falling leaves before tree.realize or tree.plain')
    ident = next(i.identifier for i in g.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT' and i.name == 'Sprays')
    p = getattr(getattr(m, 'properties', None), 'inputs', None); sprays = getattr(p, ident).value if p is not None and hasattr(p, ident) else m[ident]
    found = []
    for s in sorted(sprays.objects, key=lambda o: o.name):
        bm = bmesh.new(); bm.from_mesh(s.data); bm.faces.ensure_lookup_table(); done = set()
        for f in bm.faces:
            if f.material_index != 1 or f in done: continue
            part, todo = [], [f]; done.add(f)
            while todo:
                x = todo.pop(); part.append(x)
                for e in x.edges:
                    for y in e.link_faces:
                        if y not in done and y.material_index == 1: done.add(y); todo.append(y)
            found.append((sum(x.calc_area() for x in part), len(part), [[v.co.copy() for v in x.verts] for x in part], s.data.materials[1]))
            if len(found) > 400: break
        bm.free()
        if len(found) > 400: break
    if not found: raise ValueError(f'leaves: no leaf was found on the twigs of {wood.name}. Needles of a pine or a spruce are often too fine to be cut out')
    found.sort(key=lambda x: x[0]); picks = [found[len(found) * i // 10] for i in (5, 6, 7, 8)]
    species = wood.get('species'); dg = bpy.context.evaluated_depsgraph_get()
    scales = [float(np.linalg.norm(np.array(i.matrix_world)[:3, :3], axis=0).mean()) for i in dg.object_instances if i.is_instance and i.parent.original == lv]
    size = float(np.median(scales)) if scales else 1.0                          # a crown of few twigs wears them larger
    out = []
    for k, (_, _, faces, mat) in enumerate(picks):
        P = np.array([v for f in faces for v in f]); mid = P.mean(0); _, _, axes = np.linalg.svd(P - mid, full_matrices=False)      # longest, across, thinnest
        turn = np.stack([axes[1], axes[0], np.cross(axes[1], axes[0])]); Q = (P - mid) @ turn.T * size
        index = {}; V, F = [], []; i = 0
        for f in faces:
            face = []
            for _ in f:
                key = tuple(np.round(Q[i], 5))
                if key not in index: index[key] = len(V); V.append(key)
                if index[key] not in face: face.append(index[key])
                i += 1
            if len(face) > 2: F.append(face)
        out.append(_piece(f'falling {species or "tree"} leaf {k}', V, F, mat))
    return out


# --- the nodes

class _Tree:
    """A geometry node group written a line at a time."""
    def __init__(self, name):
        self.t = bpy.data.node_groups.new(name, 'GeometryNodeTree'); self.t.is_modifier = True; self.still = {}
        for side in ('INPUT', 'OUTPUT'): self.t.interface.new_socket('Geometry', in_out=side, socket_type='NodeSocketGeometry')

    def node(self, kind, _label=None, **inputs):
        n = self.t.nodes.new(kind)
        if _label: n.label = _label
        for k, v in inputs.items(): self.put(n.inputs[k.replace('_', ' ')], v)
        return n

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket): self.t.links.new(v, socket)
        else: socket.default_value = v

    def math(self, op, *a):
        n = self.node('ShaderNodeMath'); n.operation = op
        for i, x in enumerate(a): self.put(n.inputs[i], x)
        return n.outputs[0]

    def vec(self, op, *a, out=0):
        n = self.node('ShaderNodeVectorMath'); n.operation = op
        for i, x in enumerate(a): self.put(n.inputs['Scale'] if op == 'SCALE' and i else n.inputs[i], x)
        return n.outputs[out]

    def xyz(self, x=0.0, y=0.0, z=0.0): return self.node('ShaderNodeCombineXYZ', X=x, Y=y, Z=z).outputs[0]

    def random(self, ID, seed, lo=0.0, hi=1.0):
        kind = 'FLOAT_VECTOR' if hasattr(lo, '__len__') else 'FLOAT'; n = self.node('FunctionNodeRandomValue'); n.data_type = kind
        ins = [s for s in n.inputs if s.enabled and s.name in ('Min', 'Max')]; self.put(ins[0], lo); self.put(ins[1], hi); self.put(n.inputs['ID'], ID); n.inputs['Seed'].default_value = seed
        return next(s for s in n.outputs if s.enabled)

    def time(self, twos=False):
        """Seconds since the first frame of the shot; on twos, every drawing is held for two frames."""
        sc = bpy.context.scene; f = self.node('GeometryNodeInputSceneTime').outputs['Frame']
        n = self.math('SUBTRACT', f, float(sc.frame_start))
        if twos: n = self.math('MULTIPLY', self.math('FLOOR', self.math('MULTIPLY', n, .5)), 2.0)
        return self.math('DIVIDE', n, sc.render.fps / sc.render.fps_base)

    def split(self, vector): return self.node('ShaderNodeSeparateXYZ', Vector=vector).outputs

    def solid(self, occluders, label):
        """The geometry of the occluders. What stands still is joined once, here and now, so that no frame has to join it again."""
        names = {o.name for o in occluders}; changing = _changing(names)
        live = [o for o in occluders if o.name in changing or _moves(o)]; still = [o for o in occluders if o not in live]
        self.still = _places({o.name for o in still})                              # where they stood, so that a later move can be told
        join = self.node('GeometryNodeJoinGeometry')

        def joined(tree, into, objects):
            for o in objects:
                n = tree.node('GeometryNodeObjectInfo', _label=label); n.inputs['Object'].default_value = o; n.transform_space = 'RELATIVE'; tree.t.links.new(n.outputs['Geometry'], into.inputs[0])
            return tree.node('GeometryNodeRealizeInstances', Geometry=into.outputs[0]).outputs[0]

        if still:
            once = _Tree('particle shelter'); inner = once.node('GeometryNodeJoinGeometry'); end = once.node('NodeGroupOutput'); once.put(end.inputs[0], joined(once, inner, still))
            hold = bpy.data.objects.new('particle shelter', bpy.data.meshes.new('particle shelter')); bpy.context.scene.collection.objects.link(hold); hold.modifiers.new('m', 'NODES').node_group = once.t
            me = bpy.data.meshes.new_from_object(hold.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            empty = hold.data; bpy.data.objects.remove(hold); bpy.data.meshes.remove(empty); bpy.data.node_groups.remove(once.t)
            me[PIECE] = 1; kept = bpy.data.objects.new('particle shelter', me); kept[PIECE] = 1
            n = self.node('GeometryNodeObjectInfo', _label=label); n.inputs['Object'].default_value = kept; self.t.links.new(n.outputs['Geometry'], join.inputs[0])
        if live:
            inner = self.node('GeometryNodeJoinGeometry'); self.t.links.new(joined(self, inner, live), join.inputs[0])
        return join.outputs[0]

    def below(self, x, y, z, top, occluders):
        """1 where something lies over the point (x, y, z): a ray down from the height `top` meets it higher up."""
        ray = self.node('GeometryNodeRaycast', Target_Geometry=self.solid(occluders, 'shelter'), Source_Position=self.xyz(x, y, top), Ray_Direction=(0, 0, -1), Ray_Length=1e5)
        return self.math('MULTIPLY', ray.outputs['Is Hit'], self.math('LESS_THAN', z, self.split(ray.outputs['Hit Position'])[2]))

    def camera_place(self, camera):
        n = self.node('GeometryNodeObjectInfo'); n.inputs['Object'].default_value = camera; return n.outputs['Location']

    def facing(self, direction, along=None):
        """A turn that shows the flat of a shape (its Z) to `direction`; with `along`, its Z lies along that and its flat (Y) turns to `direction`."""
        a = self.node('FunctionNodeAlignRotationToVector'); a.axis = 'Z'
        if along is None: self.put(a.inputs['Vector'], direction); return a.outputs[0]
        self.put(a.inputs['Vector'], along); b = self.node('FunctionNodeAlignRotationToVector'); b.axis = 'Y'; b.pivot_axis = 'Z'; self.put(b.inputs['Rotation'], a.outputs[0]); self.put(b.inputs['Vector'], direction); return b.outputs[0]

    def place(self, sources, position, turn, size, pick, count_points):
        """Instances of the sources on the points, and the end of the tree."""
        points = self.node('GeometryNodeSetPosition', Geometry=count_points, Position=position).outputs[0]
        join = self.node('GeometryNodeGeometryToInstance')
        infos = []
        for s in sources:
            n = self.node('GeometryNodeObjectInfo', _label='piece'); n.inputs['Object'].default_value = s; n.inputs['As Instance'].default_value = False; infos.append(n)
        for n in reversed(infos): self.t.links.new(n.outputs['Geometry'], join.inputs[0])
        put = self.node('GeometryNodeInstanceOnPoints', Points=points, Instance=join.outputs[0], Pick_Instance=True, Instance_Index=pick, Scale=size)
        if turn is not None: self.put(put.inputs['Rotation'], turn)
        out = self.node('NodeGroupOutput'); self.put(out.inputs[0], put.outputs[0])


def _object(kind, name, tree, facts):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name)); bpy.context.scene.collection.objects.link(o)
    o.modifiers.new('fall', 'NODES').node_group = tree.t; o[MARK] = kind; o['fps'] = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    for k, v in facts.items(): o[k] = v
    o.visible_shadow = False; o.lineart.usage = 'EXCLUDE'          # no ink round a flake or a drop
    bpy.context.view_layer.update(); return o


def _loop_frames(loop):
    sc = bpy.context.scene
    if not loop: return 0
    n = sc.frame_end - sc.frame_start + 1 if loop is True else int(loop)
    if n < 2: raise ValueError(f'loop: a loop of {n} frames is no loop')
    shot = sc.frame_end - sc.frame_start + 1
    if shot % n:
        near = min((d for d in range(2, shot + 1) if shot % d == 0), key=lambda d: abs(d - n), default=shot)
        print(f'loop: a shot of {shot} frames holds no whole number of loops of {n}; the nearest length that it does is {near}')
    return n


def _wind(wind):
    w = (float(wind), 0.0) if not hasattr(wind, '__len__') else (float(wind[0]), float(wind[1]))
    if not all(math.isfinite(x) for x in w): raise ValueError(f'wind is {wind}, and that is no number to work with')
    return w


def _reach(camera, kind, size, px_far, px_near, clip, nearest, least):
    """-> (near, far, the angle or metres of a pixel, how much larger than life): where pieces of a size can be seen, over every frame of the shot.
    size: of a piece; gone under px_far pixels, never over px_near; least: for an orthographic camera, the pixels that a piece spans at the least."""
    if not camera: return max(nearest, size / (.0006 * px_near)), min(size / (.0006 * px_far), clip), .0006, 1.0
    seen = views(camera, every=_moves(camera) or _moves(camera.data)); lines = max(bpy.context.scene.render.resolution_y, LINES)
    a = [2 * v[3] / lines for v in seen]
    if seen[0][6]:                                                              # orthographic: nothing grows smaller with distance
        g = _scene_box(); deep = 20.0
        if g:
            corners = np.array([(x, y, z) for x in (g[0][0], g[1][0]) for y in (g[0][1], g[1][1]) for z in (g[0][2], g[1][2])])
            deep = max(float(((corners - v[1][:3, 3]) @ -v[1][:3, 2]).max()) for v in seen)
        return .5, float(min(max(deep, 5.0), clip)), max(a), max(1.0, least * max(a) / size) if least else 1.0
    if max(a) > 2.5 * min(a): print(f'{kind}: the lens zooms {max(a) / min(a):.1f} times in the shot, and one fall cannot be right for both ends: split the shot there and build each part by itself')
    near = max(nearest, size / (max(a) * px_near)); return near, max(min(size / (min(a) * px_far), clip), near + 2.0), a[len(a) // 2], 1.0


def _capped(kind, count):
    if count > MOST: print(f'{kind}: {count:.0f} pieces asked and {MOST} made: lower amount, or give a smaller area')
    return min(count, MOST)


def _say_cover(kind, P, way, occluders, does, cure='if it should not shelter: hide it from render, or give ground= the height where the fall ends'):
    """Says which object keeps most of the points out."""
    names = _names(occluders)
    with _without_effects(): met = [m for m in (_stopped(p, way, 1e5, names) for p in P[:250]) if m]
    if len(met) > .5 * len(P[:250]):
        worst = max(set(met), key=met.count)
        print(f'{kind}: {worst} {does} {len(met) / len(P[:250]):.0%} of the space that the camera sees' + (f' ({cure})' if met.count(worst) > .9 * len(met) else ''))


def _front(camera, area):
    """A small box a few metres before the camera, on the way to the tree: what has blown that far stands out from the crown. Its top is above
    the picture at every frame, so that nothing begins in sight. None when there is no such place: a camera too near, or one that comes close."""
    seen = views(camera, every=_moves(camera) or _moves(camera.data))
    if seen[0][6]: return None
    eye = seen[len(seen) // 2][1][:3, 3]; to = (np.array(area[0]) + np.array(area[1])) / 2 - eye; to[2] = 0; far = float(np.linalg.norm(to))
    if far < 5: return None
    mid = eye + to / far * max(3.0, far * .45); half = 1.3; top = float(area[0][2]) + 2.0
    for v in seen:
        there = float(np.hypot(*(mid - v[1][:3, 3])[:2]))
        if there < 2.5: return None
        deep = there + half * 1.5
        top = max(top, max(float(c[2]) for c in _corners(v, there - half, deep)) + .4)
    return np.array([mid[0] - half, mid[1] - half, area[0][2]]), np.array([mid[0] + half, mid[1] + half, top])


def _fall(kind, sources, camera, area, near, far, per_view, amount, speed, wind, loop, seed, drawn, size, sway, tumble, facts, ground=None, total=None, twos=False, skip=(), front=None, twigs=None):
    """The one node tree of all that falls. speed, size, sway: (least, most); per_view: pieces that one still shows at amount 1; total: that many in all, whatever the view.
    Without an area the box goes with the camera and wraps in world places: each piece keeps its own path through the world, and the copy of it
    nearest the camera is the one shown. skip: objects that shelter nothing. front: a second box, that one piece in twelve falls through.
    twigs: the leaves object of a tree, on whose twigs the pieces start."""
    if not amount > 0: raise ValueError(f'{kind}: amount is {amount}; 1 is the usual fall, .3 a thin one, 3 a heavy one')
    wind, frames = _wind(wind), _loop_frames(loop); sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base
    floor = ground
    if area:
        lo, hi = np.array(area[0], float), np.array(area[1], float)
        if not (hi > lo).all(): raise ValueError(f'{kind}: area is ((x, y, z) low corner, (x, y, z) high corner)')
        cam = camera or sc.camera
        if drawn and not cam: raise ValueError(f'{kind}: drawn shapes are flat and turn to a camera; set one')
        share = _in_one(lo, hi, views(cam), near, far) if cam else 0
        count = total * amount if total else per_view * amount / share if share > .02 else per_view * amount * 4
        span = hi - lo; box = (lo, hi); within = _scene_box(box)
    else:
        cam = _camera(camera, kind); seen = views(cam, every=_moves(cam) or _moves(cam.data)); span, mids = _around(seen, near, far)
        lo, hi = mids[0] - span / 2, mids[0] + span / 2; box = (lo, hi); within = _scene_box(box)
        if floor is None and within: floor = float(within[0][2])
        P = (np.random.default_rng(0).random((20000, 3)) - .5) * span
        shares = [float((in_view(P + c, v, near, far) & (floor is None or (P + c)[:, 2] > floor)).mean()) for v, c in zip(seen, mids)]
        wide = [v[3] for v in seen]                                              # a zoom: the count is for its widest end
        share = shares[int(np.argmax(wide))] if max(wide) > 1.1 * min(wide) else float(np.mean(shares))
        count = per_view * amount / max(share, .02)
    v0, v1 = speed; T = frames / fps if frames else 0
    top = None                                                                  # a loop starts anew at one height above all views of the shot, not with the camera
    if T and not area:
        pts = np.array([c for v in seen for c in _corners(v, near, far)]); top = float(pts[:, 2].max()) + 1.0
        low = float(pts[:, 2].min()) if floor is None else max(float(pts[:, 2].min()), floor)
    H = float(span[2]); fall = H if top is None else max(top - low, 1.0)
    if twos and frames % 2: print(f'{kind}: a loop of {frames} frames drawn on twos holds its last drawing for one frame only; {frames + 1} closes evenly')

    def spread(n):
        """A loop's pieces are spread over their whole fall, which is longer than the box: (pieces in a column, times as many pieces)."""
        column = max(1, math.ceil(fall / (v0 * n / fps))); return column, column * n / fps * (v0 + v1) / 2 / H

    if T:
        if count * spread(frames)[1] > MOST:                                    # a shorter loop, played several times over, loops as well
            fits = [d for d in range(2, frames) if not frames % d and count * spread(d)[1] <= MOST and d >= 2 * fps]
            if fits: print(f'{kind}: a loop of {frames} frames would take more than {MOST} pieces; one of {fits[-1]} frames, {frames // fits[-1]} times over, is as thick'); frames = fits[-1]; T = frames / fps
        column, more = spread(frames); count *= more
    else: column = 1
    slant = (wind[0] / ((v0 + v1) / 2), wind[1] / ((v0 + v1) / 2))
    if area and not twigs:
        pad = [abs(k) * H / 2 for k in slant]; count *= float((1 + 2 * pad[0] / span[0]) * (1 + 2 * pad[1] / span[1]))
    columns = max(1, int(math.ceil(_capped(kind, count) / column))); total = columns * column
    shelter = _occluders(box=None if area else box, skip=set(skip)) if ground is None else []       # a height that was given is the only floor
    if shelter and not twigs:
        P = lo + np.random.default_rng(1).random((600, 3)) * (hi - lo)
        if floor is not None: P = P[P[:, 2] > floor + .3]
        _say_cover(kind, P, (0, 0, 1), shelter, 'shelters')
    t = _Tree(f'{kind} fall'); M, K = t.math, seed * 101
    index = t.node('GeometryNodeInputIndex').outputs[0]
    train = M('FLOORED_MODULO', index, float(columns)); j = M('FLOOR', M('DIVIDE', M('ADD', index, .5), float(columns)))
    now = t.time(twos)
    v = t.random(train, K + 1, v0, v1)
    full = H; where = None
    if twigs:                                                                  # each train of leaves starts on one twig of the crown
        crown = t.node('GeometryNodeObjectInfo', _label='twigs'); crown.inputs['Object'].default_value = twigs; crown.transform_space = 'RELATIVE'
        points = t.node('GeometryNodeInstancesToPoints', Instances=crown.outputs['Geometry']).outputs[0]
        how_many = t.node('GeometryNodeAttributeDomainSize'); how_many.component = 'POINTCLOUD'; t.put(how_many.inputs[0], points)
        pick_ = t.node('GeometryNodeSampleIndex'); pick_.data_type = 'FLOAT_VECTOR'; pick_.domain = 'POINT'; t.put(pick_.inputs['Geometry'], points)
        t.put(pick_.inputs['Value'], t.node('GeometryNodeInputPosition').outputs[0]); t.put(pick_.inputs['Index'], M('FLOOR', M('MULTIPLY', t.random(train, K + 40), how_many.outputs['Point Count'])))
        where = t.split(t.vec('ADD', pick_.outputs[0], t.random(train, K + 41, (-.12, -.12, -.12), (.12, .12, .04))))
        full = M('MAXIMUM', M('SUBTRACT', where[2], float(lo[2]) - .05), .3)    # from the twig to the ground
    if T: h = M('MULTIPLY', v, T); long = M('MULTIPLY', h, float(column)); start = M('ADD', M('MULTIPLY', t.random(train, K + 2), h), M('MULTIPLY', j, h))
    else: long = full; start = M('MULTIPLY', t.random(train, K + 2), full)
    fallen = M('ADD', start, M('MULTIPLY', now, v))                                # metres fallen since the beginning
    u = M('FLOORED_MODULO', fallen, long)                                          # and since it last came in at the top

    def wave(k, f0, f1):
        """A sine with its own pace and start; in a loop it comes round a whole number of times."""
        f = t.random(train, K + k, f0, f1)
        if T: f = M('DIVIDE', M('MAXIMUM', M('ROUND', M('MULTIPLY', f, T)), 1.0), T)
        return M('ADD', M('MULTIPLY', M('MULTIPLY', now, f), math.tau), t.random(train, K + k + 1, 0.0, math.tau))

    amp = t.random(train, K + 8, sway[0], sway[1])
    if tumble:                                                                     # a leaf flutters: to and fro one way, its tilt tied to the swing
        w1 = wave(4, .45, 1.0); heading = t.random(train, K + 9, 0.0, math.tau); dx, dy = M('COSINE', heading), M('SINE', heading)
        to_fro = M('MULTIPLY', M('SINE', w1), amp)
        if twigs: to_fro = M('MULTIPLY', to_fro, M('MINIMUM', M('DIVIDE', u, .6), 1.0))      # it leaves its twig before it swings
        swing_x, swing_y = M('MULTIPLY', to_fro, dx), M('MULTIPLY', to_fro, dy)
    else:
        w1, w2 = wave(4, .15, .45), wave(6, .15, .45)
        swing_x, swing_y = M('MULTIPLY', M('SINE', w1), amp), M('MULTIPLY', M('COSINE', w2), amp)
        if kind == 'snow':                                                         # a flake wanders
            swing_x = M('ADD', swing_x, M('MULTIPLY', M('SINE', M('MULTIPLY', w2, 2.0)), M('MULTIPLY', amp, .4)))
    sx, sy = slant
    if kind == 'rain':                                                             # no two drops lean quite alike
        sx = M('ADD', slant[0], t.random(train, K + 13, -.035, .035)); sy = M('ADD', slant[1], t.random(train, K + 14, -.025, .025))
    if area:
        if twigs:
            x = M('ADD', where[0], M('ADD', M('MULTIPLY', u, sx), swing_x)); y = M('ADD', where[1], M('ADD', M('MULTIPLY', u, sy), swing_y))
            z = M('SUBTRACT', where[2], u)
        else:
            x = M('ADD', t.random(train, K + 3, float(lo[0] - pad[0]), float(hi[0] + pad[0])), M('ADD', M('MULTIPLY', M('SUBTRACT', u, H / 2), sx), swing_x))
            y = M('ADD', t.random(train, K + 12, float(lo[1] - pad[1]), float(hi[1] + pad[1])), M('ADD', M('MULTIPLY', M('SUBTRACT', u, H / 2), sy), swing_y))
            z = M('SUBTRACT', float(hi[2]), u)
        deep = u
        if front:
            near_ = M('LESS_THAN', t.random(train, K + 30), 1 / 12)

            def either(a, b): return M('ADD', a, M('MULTIPLY', near_, M('SUBTRACT', b, a)))
            fx = M('ADD', t.random(train, K + 31, float(front[0][0]), float(front[1][0])), swing_x); fy = M('ADD', t.random(train, K + 32, float(front[0][1]), float(front[1][1])), swing_y)
            drop = float(front[1][2] - front[0][2]); low_u = M('FLOORED_MODULO', fallen, drop)      # its own shorter fall, several in the time of one long one
            if T: low_u = M('FLOORED_MODULO', u, drop)
            x, y, z = either(x, fx), either(y, fy), either(z, M('SUBTRACT', float(front[1][2]), low_u))
    else:
        info = t.node('GeometryNodeObjectInfo', _label='camera'); info.inputs['Object'].default_value = cam
        fwd = t.node('FunctionNodeRotateVector', Vector=(0, 0, -1), Rotation=info.outputs['Rotation']).outputs[0]
        mid = t.split(t.vec('ADD', info.outputs['Location'], t.vec('SCALE', fwd, float((near + far) / 2))))

        def wrap(world, axis, width):
            """The copy of a world place that lies in the box round the camera."""
            low = M('SUBTRACT', mid[axis], M('MULTIPLY', width, .5))
            return low, M('ADD', low, M('FLOORED_MODULO', M('SUBTRACT', world, low), width))

        if T:                                                                  # from one height for the whole shot: the camera's tilt and climb move nothing
            z = M('SUBTRACT', top, u); deep = u
        else:
            low_, z = wrap(M('MULTIPLY', fallen, -1.0), 2, long)
            deep = M('SUBTRACT', M('ADD', low_, long), z)                          # how far under the top of the box
        along = deep if T else fallen                                              # what the wind has carried it: in a loop it starts anew at that height, out of sight
        x = wrap(M('ADD', t.random(train, K + 3, 0.0, float(span[0])), M('ADD', M('MULTIPLY', along, sx), swing_x)), 0, float(span[0]))[1]
        y = wrap(M('ADD', t.random(train, K + 12, 0.0, float(span[1])), M('ADD', M('MULTIPLY', along, sy), swing_y)), 1, float(span[1]))[1]
    position = t.xyz(x, y, z)
    edge = M('MULTIPLY', v, .6 / fps)                                          # no size just where a piece leaves one end for the other: motion blur would draw the jump
    alive = M('MULTIPLY', M('GREATER_THAN', deep, edge), M('LESS_THAN', deep, M('SUBTRACT', long, edge)))
    if area:
        if twigs:
            if front: alive = M('MAXIMUM', alive, near_)
        else:                                                                  # a box that was given holds all that shows
            for axis, value in ((0, x), (1, y)): alive = M('MULTIPLY', alive, M('MULTIPLY', M('GREATER_THAN', value, float(lo[axis])), M('LESS_THAN', value, float(hi[axis]))))
            alive = M('MULTIPLY', alive, M('GREATER_THAN', z, float(lo[2])))
        if front:                                                              # no size where the short fall starts over
            fits = M('MAXIMUM', M('SUBTRACT', 1.0, near_), M('MULTIPLY', M('GREATER_THAN', low_u, edge), M('LESS_THAN', low_u, M('SUBTRACT', drop, edge))))
            alive = M('MULTIPLY', alive, fits)
        if twigs and floor is None: alive = M('MULTIPLY', alive, M('GREATER_THAN', z, float(lo[2])))
        if ground is not None: alive = M('MULTIPLY', alive, M('GREATER_THAN', z, float(ground)))
    else:
        if floor is not None: alive = M('MULTIPLY', alive, M('GREATER_THAN', z, float(floor)))
        away = t.vec('LENGTH', t.vec('SUBTRACT', position, info.outputs['Location']), out='Value')      # none against the lens
        alive = M('MULTIPLY', alive, M('MINIMUM', M('MAXIMUM', M('DIVIDE', M('SUBTRACT', away, near * .6), near * .4), 0.0), 1.0))
    if shelter:
        sky = max(float(within[1][2]) if within else 0.0, float(hi[2]), top or 0.0) + 1.0
        alive = M('MULTIPLY', alive, M('SUBTRACT', 1.0, t.below(x, y, z, sky, shelter)))
    if drawn and kind != 'rain':                                               # two or three sizes, as an animator draws them
        step = M('DIVIDE', M('ADD', M('FLOOR', t.random(train, K + 10, 0.0, 2.999)), .5), 3.0)
        grown = M('MULTIPLY', M('ADD', size[0], M('MULTIPLY', step, size[1] - size[0])), alive)
    else: grown = M('MULTIPLY', t.random(train, K + 10, size[0], size[1]), alive)
    pick = M('FLOOR', t.random(train, K + 11, 0.0, len(sources) - .001))
    turn = None
    if kind == 'rain':
        scale = t.xyz(M('MULTIPLY', grown, facts['width'] / 2), grown, M('MULTIPLY', M('MULTIPLY', v, facts['shutter'] / fps), alive))
        turn = t.facing(t.vec('SUBTRACT', t.camera_place(cam), position) if cam else (0, -1, 0), along=t.vec('NORMALIZE', t.xyz(M('MULTIPLY', sx, -1.0), M('MULTIPLY', sy, -1.0), 1.0)))
        grown = scale
    elif drawn and not tumble:
        turn = t.facing(t.vec('SUBTRACT', t.camera_place(cam), position))
    elif tumble:
        yaw_rate = t.random(train, K + 20, -tumble[1] / 3, tumble[1] / 3); flips = M('GREATER_THAN', t.random(train, K + 21), .82)      # a few go right over
        flip_rate = t.random(train, K + 22, tumble[1] * .5, tumble[1])
        if T: yaw_rate, flip_rate = (M('DIVIDE', M('ROUND', M('MULTIPLY', yaw_rate, T)), T), M('DIVIDE', M('MAXIMUM', M('ROUND', M('MULTIPLY', flip_rate, T)), 1.0), T))
        yaw = M('ADD', t.random(train, K + 23, 0.0, math.tau), M('MULTIPLY', M('MULTIPLY', now, yaw_rate), math.tau))
        lie = t.node('FunctionNodeEulerToRotation', Euler=t.xyz(t.random(train, K + 24, -tumble[0] / 3, tumble[0] / 3), t.random(train, K + 25, -tumble[0] / 3, tumble[0] / 3), yaw)).outputs[0]
        tilt = M('ADD', M('MULTIPLY', M('MULTIPLY', M('COSINE', w1), tumble[0]), M('SUBTRACT', 1.0, flips)), M('MULTIPLY', M('MULTIPLY', M('MULTIPLY', now, flip_rate), math.tau), flips))
        over = t.node('FunctionNodeAxisAngleToRotation', Axis=t.xyz(M('MULTIPLY', dy, -1.0), dx, 0.0), Angle=tilt).outputs[0]
        both = t.node('FunctionNodeRotateRotation'); both.rotation_space = 'GLOBAL'; t.put(both.inputs['Rotation'], lie); t.put(both.inputs['Rotate By'], over); turn = both.outputs[0]
    else:
        turn = t.node('FunctionNodeEulerToRotation', Euler=t.xyz(*[t.random(train, K + 23 + k, -math.pi, math.pi) for k in range(3)])).outputs[0]
    cloud = t.node('GeometryNodePoints', Count=total).outputs[0]
    t.place(sources, position, turn, grown, pick, cloud)
    stored = dict(facts, count=total, drawn=bool(drawn), seed=seed, loop=frames, frames=[sc.frame_start, sc.frame_end], near=float(near), far=float(far), lo=[float(x) for x in lo], hi=[float(x) for x in hi], given=bool(area), twos=bool(twos), still=json.dumps(t.still))
    clear(kind); return _object(kind, 'falling leaves' if kind == 'leaves' else kind, t, stored)


# --- the effects

def snow(amount=1.0, wind=.3, loop=False, seed=1, drawn=False, camera=None, area=None, ground=None, twos=False):
    """Falling snow. amount: 1 an even fall, .3 a few flakes, 3 thick. wind: metres a second along +X, or (x, y). loop: True for the scene's
    frame range, or a number of frames. drawn: flat round flakes in three sizes and two tones for a cel picture; twos: drawn on twos. Nothing
    falls through a roof or a floor: a ray down from above ends each piece at what it meets, of every mesh that a render shows. ground: a height that
    ends the fall instead, and then no ray is cast. Without area the fall goes wherever the camera goes. A second call replaces the first."""
    _one_camera('snow', camera, area)
    cam = camera or bpy.context.scene.camera
    if not cam and not area: _camera(cam, 'snow')
    near, far, a, grow = _reach(cam, 'snow', .009, .7, 10.0, 60.0, .8, 1.5)             # gone into the air under .7 pixel; no flake over 22 pixels
    if drawn:
        white = _flat('drawn snow', (1, 1, 1)); shade = _flat('drawn snow shade', _lin('#cfdcf4')); sources = [_disc('drawn flake', white, 10), _disc('drawn flake star', white, 6, .38), _disc('drawn flake round', shade, 10)]
        size, n = (.01, .032), 650
    else:
        white = _soft(_lit('snow flake', (.93, .95, 1), through=.6, glow=.32), near, near * 4); sources = [_lump(f'flake {i}', white, seed * 10 + i) for i in range(4)]; size, n = (.0035, .012), 3600
    size = tuple(k * grow for k in size)
    return _fall('snow', sources, cam, area, near, far, n, amount, (.7, 1.3), wind, loop, seed, drawn, size, (.03, .18), None, dict(size=sum(size)), ground, twos=twos)


def rain(amount=1.0, wind=.6, loop=False, seed=1, drawn=False, camera=None, area=None, ground=None, shutter=.5, twos=False):
    """Rain as streaks along the fall, so that it looks the same in Cycles and Eevee with motion blur off. shutter: the share of a frame's
    fall that one streak spans. drawn: fewer, longer tapered lines in one flat colour, each 4.5 times as long as shutter says, as a drawn line
    of rain is. The rest as for snow."""
    _one_camera('rain', camera, area)
    cam = camera or bpy.context.scene.camera
    if not cam and not area: _camera(cam, 'rain')
    near, far, a, grow = _reach(cam, 'rain', .0045, .25, 5.0, 35.0, 1.2, .8)
    width = .0045 * grow
    if drawn:
        sources = [_streak('drawn drop', _flat('drawn rain', _lin('#eef5ff'), alpha=.9), taper=True)]; n, shutter, width, size = 220, shutter * 4.5, width * 2.0, (.8, 1.2)
    else:
        sources = [_streak('drop', _lit('rain drop', (.75, .8, .88), through=.6, glow=.35, alpha=.45))]; n, size = 2600, (.7, 1.3)
    return _fall('rain', sources, cam, area, near, far, n, amount, (7.0, 9.5), wind, loop, seed, drawn, size, (0.0, .01), None, dict(width=width, shutter=shutter, size=width), ground, twos=twos)


def leaves(tree=None, amount=1.0, wind=.35, loop=False, seed=1, drawn=False, camera=None, area=None, ground=None, color=None, shapes=None, twos=False):
    """Falling leaves that flutter to and fro, tilting as they swing; a few go right over. tree: a Tree of blender-nature or its wood: its own leaves fall from under its crown. Without one
    they fall through what the camera sees. color: one colour or a list (default autumn), not for a tree's own leaves. shapes: objects of your
    own to fall, flat in XY. drawn: flat colour. The rest as for snow."""
    _one_camera('leaves', camera, area)
    cam = camera or bpy.context.scene.camera
    if not cam and not area and tree is None: _camera(cam, 'leaves')
    colors = [_lin(c) for c in ([color] if isinstance(color, str) else color or ['#c8641e', '#d89a2b', '#9c3f1c', '#8f8a2e'])]
    wood = getattr(tree, 'wood', tree)
    if shapes: sources = list(shapes); length = max(max(s.dimensions[:2]) for s in sources)
    elif wood is not None and color is None:
        sources = leaves_of(wood); length = max(max(max(v.co[i] for v in s.data.vertices) - min(v.co[i] for v in s.data.vertices) for i in (0, 1)) for s in sources)
        if drawn:
            for i, s in enumerate(sources):
                c = s.data.materials[0].get('plain'); s.data.materials[0] = _flat(f'drawn fallen leaf {i}', tuple(min(1.0, x * k) for x, k in zip(tuple(c)[:3], ((1.0, 1.0, 1.0), (1.4, 2.1, .7), (.6, .35, .8), (1.15, 1.4, .9))[i % 4])) if c else colors[i % len(colors)])      # blender-nature keeps the leaf's one colour there
    else:
        length = .09
        sources = [_leaf_shape(f'fallen leaf {i}', _flat(f'drawn leaf {i}', c) if drawn else _lit(f'fallen leaf {i}', c, through=.45, glow=.04), seed * 10 + i) for i, c in enumerate(colors)]
    unit = shapes or (wood is not None and color is None)                  # these are the size they are; the made ones are 1 long
    size = (.95, 1.3) if unit else (length, length * 1.5)              # a tree's own as they are on it, and a little over
    near, far, a, grow = _reach(cam, 'leaves', length, 3.0, 70.0, 45.0, .8, 0.0)
    if wood is not None and area is None:
        bpy.context.view_layer.update(); B = np.array([wood.matrix_world @ Vector(c) for c in wood.bound_box]); lo, hi = B.min(0), B.max(0)
        base = float(lo[2]) if ground is None else ground; tall = float(hi[2]) - base; W = _wind(wind); drift = [x / .9 * tall * .5 for x in W]
        area = ((float(lo[0]) + min(drift[0], 0), float(lo[1]) + min(drift[1], 0), base), (float(hi[0]) + max(drift[0], 0), float(hi[1]) + max(drift[1], 0), base + tall * .8))
        volume = float(np.prod(np.array(area[1]) - np.array(area[0])))
        crown = next((c for c in wood.children if c.get('nature') == 'leaves'), None)          # the leaves start on its twigs
        return _fall('leaves', sources, cam, area, .1, 1e4, 0, amount, (.55, 1.1), wind, loop, seed, drawn, size, (.12, .45), (1.1, .5), dict(size=length, tree=wood.name), ground,
                     total=max(60.0, min(volume * 1.0, 1500.0)), twos=twos, skip={wood, *wood.children}, front=_front(cam, area) if cam else None, twigs=crown)
    return _fall('leaves', sources, cam, area, near, far, 70, amount, (.55, 1.1), wind, loop, seed, drawn, size, (.12, .45), (1.1, .5), dict(size=length), ground, twos=twos)


# --- dust

def _beam_lamp(light):
    sc = bpy.context.scene
    if light:
        if light.type != 'LIGHT' or light.data.type not in ('SUN', 'SPOT'): raise ValueError(f'dust: {light.name} is no sun and no spot; those make a beam')
        return light
    on = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render and o.data.energy > 0 and o.data.type in ('SUN', 'SPOT') and not o.get('air')]
    if not on: raise ValueError('dust: there is no sun and no spot to light the motes. Set the light first; motes are seen only in a beam')
    suns = [o for o in on if o.data.type == 'SUN']
    return max(suns or on, key=lambda o: o.data.energy)


def _lit_share(P, lamp):
    """Which of the points the lamp reaches, by rays in Python: what casts no shadow lets the ray through."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene; out = np.zeros(len(P), bool)
    M = lamp.matrix_world; back = (M.to_3x3() @ Vector((0, 0, 1))).normalized(); sun = lamp.data.type == 'SUN'
    shown = _rendered(); through = {o.name for o in sc.objects if o not in shown or o.get(MARK) or o.get('air') or o.type == 'MESH' and not _stops(o, True)}
    for i, p in enumerate(P):
        p = Vector(p)
        if sun: way, left = back, 1e4
        else:
            to = M.translation - p; left = to.length; way = to.normalized()
            if way.dot(back) < math.cos(lamp.data.spot_size / 2): continue
        lit = True
        for _ in range(8):
            hit, at, _, _, ob, _ = sc.ray_cast(dg, p, way, distance=left)
            if not hit: break
            if ob.name not in through: lit = False; break
            left -= (at - p).length + 1e-3; p = at + way * 1e-3
        out[i] = lit
    return out


def dust(amount=1.0, light=None, area=None, loop=False, seed=1, drawn=False, camera=None, color=None, gain=1.0, twos=False):
    """Motes that drift and are seen only where the lamp reaches them: through a window, between leaves, in a spot's cone. light: a sun or a
    spot (default the sun). area: the box of air to fill (default: what the camera sees, inside the walls). amount: 1 gives some 1600 motes in
    the beam in one picture of 400 lines or more. drawn: fewer flat dots for a cel picture. gain: brighter or dimmer motes. The beam itself is air:
    blender-lighting-render's air.shafts(room). A bright wall behind the beam swallows the motes."""
    if not amount > 0: raise ValueError(f'dust: amount is {amount}; 1 is a room that has not been swept lately')
    sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; frames = _loop_frames(loop); cam = camera or sc.camera
    lamp = _beam_lamp(light); bpy.context.view_layer.update()
    if not cam: _camera(cam, 'dust')
    _one_camera('dust', camera, area); a = pixel(cam, least=1); seen = views(cam, every=_moves(cam) or _moves(cam.data)); ortho = seen[0][6]
    within = _scene_box()
    deep = 6.0
    if within:
        eye = np.array(cam.matrix_world.translation); deep = float(np.linalg.norm(np.maximum(np.abs(within[0] - eye), np.abs(within[1] - eye))))
    far = max(2.0, min(deep, 40.0 if ortho else 12.0)); near = .5 if ortho else .8
    if area:
        lo, hi = np.array(area[0], float), np.array(area[1], float)
        if not (hi > lo).all(): raise ValueError('dust: area is ((x, y, z) low corner, (x, y, z) high corner)')
    else: lo, hi = _box(seen, near, far, within=(within[0] + .12, within[1] - .12) if within else None)      # a little inside the walls, or the drift carries motes out into the sun
    share = _in_one(lo, hi, seen, near, far)
    rng = np.random.default_rng(seed); P = lo + rng.random((20000, 3)) * (hi - lo)
    P = P[in_view(P, seen[len(seen) // 2], near, far)][:600]
    with _without_effects(): lit = float(_lit_share(P, lamp).mean()) if len(P) else 0.0
    if lit == 0: print(f'dust: no place that the camera sees is reached by {lamp.name}; the motes will not show. Turn the lamp, or open what stands in its way')
    n = (260 if drawn else 1600) * amount * min(1.0, sc.render.resolution_y / 400) ** 1.5      # a small picture holds fewer dots
    count = int(_capped('dust', n / max(share, .02) / max(lit, .04)))
    occluders = _occluders(shadows=True)
    if lit < .02 and len(P): _say_cover('dust', P, (lamp.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(), occluders, f'hides {lamp.name} from', 'open a way for its light, or turn the lamp')     # a room in shade with one window is as it should be
    if drawn:
        warm = _lin(color) if color else tuple(min(1, x * .5 + .5) for x in lamp.data.color)
        ink = _flat('drawn dust', warm, 1.0 * gain)
        sources = [_disc('drawn mote', ink, 10), _disc('drawn mote small', ink, 8), _disc('drawn mote speck', ink, 6), _disc('drawn glint', ink, 4, .22)]
        pixels = (1.0, 2.5)                                                      # radius in pixels at the middle of the room
    else:
        tint = _lin(color) if color else tuple(lamp.data.color)
        strength = gain * (lamp.data.energy if lamp.data.type == 'SUN' else min(3.0, lamp.data.energy / 40))
        mats = [_soft(_flat(f'dust {i}', tint, strength * k), edge=.85) for i, k in enumerate((.05, .11, .26, .8))]
        sources = [_lump(f'mote {i}', m, seed * 10 + i) for i, m in enumerate(mats)]
        pixels = (.45, 1.7)
    size = tuple(float(k * max(pixel(cam), .8 * a) * (1.0 if ortho else min((near + far) / 2, 4.0))) for k in pixels)      # sized by the pixel, as on 720 lines and never under it on fewer: a real mote would be lost
    t = _Tree('dust drift'); M, K = t.math, seed * 101; index = t.node('GeometryNodeInputIndex').outputs[0]; now = t.time(twos); T = frames / fps if frames else 0
    position = t.random(index, K + 1, tuple(float(x) for x in lo), tuple(float(x) for x in hi))
    for octave, (reach, period) in enumerate(((.07, 11.0), (.018, 3.5))):
        axes = []
        for axis in range(3):
            k = K + 10 + octave * 10 + axis * 2
            rate = t.random(index, k, 1 / (period * 1.6), 1 / (period * .6))
            if T: rate = M('DIVIDE', M('MAXIMUM', M('ROUND', M('MULTIPLY', rate, T)), 1.0), T)
            w = M('ADD', M('MULTIPLY', M('MULTIPLY', now, rate), math.tau), t.random(index, k + 1, 0.0, math.tau))
            away = reach * (min(1.0, T / period) if T else 1.0)                  # a short loop must not race the motes round
            axes.append(M('MULTIPLY', M('SINE', w), away * (.6 if axis == 2 else 1)))
        position = t.vec('ADD', position, t.xyz(*axes))
    # the beam: a ray from each mote to the lamp, against all that throws shadows
    back = (lamp.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(); ln = t.node('GeometryNodeObjectInfo', _label='lamp'); ln.inputs['Object'].default_value = lamp; ln.transform_space = 'RELATIVE'
    spin = t.node('FunctionNodeRotateVector', Vector=(0, 0, 1), Rotation=ln.outputs['Rotation']).outputs[0]
    if lamp.data.type == 'SUN': way, length, cone = spin, 1000.0, 1.0
    else:
        to = t.vec('SUBTRACT', ln.outputs['Location'], position); way = t.vec('NORMALIZE', to); length = t.vec('LENGTH', to, out='Value')
        cone = M('GREATER_THAN', t.vec('DOT_PRODUCT', way, spin, out='Value'), math.cos(lamp.data.spot_size / 2))
    lit_ = cone
    if occluders:
        solid = t.solid(occluders, 'shadow')
        ray = t.node('GeometryNodeRaycast', Target_Geometry=solid, Source_Position=position, Ray_Direction=way, Ray_Length=length)
        dark = t.node('FunctionNodeBooleanMath'); dark.operation = 'NOT'; t.put(dark.inputs[0], ray.outputs['Is Hit'])
        lit_ = M('MULTIPLY', cone, dark.outputs[0])
    big = t.math('POWER', t.random(index, K + 40), 2.5)
    grown = M('MULTIPLY', M('ADD', size[0], M('MULTIPLY', big, size[1] - size[0])), lit_)
    turn = t.facing(t.vec('SUBTRACT', t.camera_place(cam), position)) if drawn else None
    pick = M('FLOOR', t.random(index, K + 41, 0.0, len(sources) - .001))
    points = t.node('GeometryNodePoints', Count=count).outputs[0]
    t.place(sources, position, turn, grown, pick, points)
    clear('dust')
    return _object('dust', 'dust motes', t, dict(count=count, drawn=bool(drawn), seed=seed, loop=frames, frames=[sc.frame_start, sc.frame_end], near=near, far=far, lo=[float(x) for x in lo], hi=[float(x) for x in hi], given=bool(area), lamp=lamp.name, lit=lit, size=sum(size), twos=bool(twos), still=json.dumps(t.still)))
