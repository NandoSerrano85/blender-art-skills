"""Air that can be seen: fog that is set by how far one can see, banks of mist, and shafts of light. Set the light and the camera first.

    import studio as s, air
    s.daylight(objs, elevation=12); s.camera(objs)
    air.fog(objs, visibility=300)                # metres; or clear=.8: the subject keeps 80 % of its contrast
    air.mist((0, 40, 0), (60, 10, 6), thick=.6)  # a bank of it between two things
    air.shafts(room)                             # beams from the sun through the windows of a room

Fog and mist here dim what the camera sees and leave the light in the scene alone, so they cost little, give hardly any noise and look the same in Cycles and
Eevee. Low fog is the dear one: about five times the render time in Cycles. Fog that really scatters light takes it away from the ground in Cycles and not in Eevee."""
import json, math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'air.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import studio

SEEN = .02          # contrast that an eye can just make out (Koschmieder): visibility in metres = 3.912 / density


def clear():
    """Take away the fog, mist and shafts of this scene, and give the render settings back that they changed."""
    sc = bpy.context.scene; studio._drop([o for o in sc.objects if o.get('air')])
    if sc.get('before the air'):
        was = json.loads(sc['before the air']); cam = bpy.data.objects.get(was.pop('camera', None) or ''); end = was.pop('clip_end', None)
        for k, v in was.items(): setattr(sc.cycles if k in ('volume_biased', 'volume_max_steps') else sc.eevee, k, v)
        if cam and cam.type == 'CAMERA' and end:
            reach = max([end] + [(o.matrix_world @ Vector(c) - cam.matrix_world.translation).length * 1.05 for o in sc.objects if o.get('environment') == 'backdrop' and not o.hide_render for c in o.bound_box]); cam.data.clip_end = reach      # what stands far behind stays in reach
            if reach > end * 1.001: print(f'air: the clip end of {cam.name} was {end:.4g} before the air and is left at {reach:.4g}, for a backdrop stands that far')
        del sc['before the air']


def _keep():
    """Remember the settings that air changes, as they were before the first of it."""
    sc = bpy.context.scene
    if not sc.get('before the air'): sc['before the air'] = json.dumps({'camera': sc.camera.name if sc.camera else None, 'clip_end': sc.camera.data.clip_end if sc.camera else None, 'volume_biased': sc.cycles.volume_biased, 'volume_max_steps': sc.cycles.volume_max_steps, **{k: getattr(sc.eevee, k) for k in ('use_volume_custom_range', 'volumetric_start', 'volumetric_end', 'use_volumetric_shadows', 'volumetric_samples', 'volumetric_sample_distribution')}})


def _plain(**given):
    """Numbers and colours as plain Python has them, whether they came from numpy, from mathutils or from a node: checked before anything in the scene is touched."""
    out = {}
    for k, v in given.items():
        if v is None or isinstance(v, str): out[k] = v
        elif hasattr(v, '__len__'): out[k] = [float(x) for x in v][:3]
        else: out[k] = float(v)
        if any(not math.isfinite(x) for x in (out[k] if isinstance(out[k], list) else [out[k]] if isinstance(out[k], float) else [])): raise ValueError(f'{k} is {v}, and that is no number to work with')
        if k == 'color' and v is not None and (len(studio._lin(out[k])) != 3): raise ValueError(f'{v} is no colour. Write "#rrggbb" or (r, g, b)')
    return out.values()


def _indoors(at):
    """In a room lit by rooms.windows the view outside is far brighter than the room, and air in the room has the light of the room: (r, g, b) of the light that dust at this place sends to the eye, or None when the sky lights the scene."""
    w = bpy.context.scene.world
    if not w or not w.get('room'): return None               # the mark that rooms.windows leaves; a new light set-up takes it away
    import shot_check
    got = Vector((0, 0, 0)); grey = lambda c: sum(a * b for a, b in zip(c, (.2126, .7152, .0722)))
    for o in studio.lamps():
        if o.data.type != 'SUN' and not o.get('air'): got += Vector(o.data.color) * shot_check._arrives(o, at, None, None, 0) / max(grey(o.data.color), 1e-6)
    return tuple(got / (4 * math.pi))


def _camera(name):
    cam = bpy.context.scene.camera
    if not cam: raise ValueError(f'{name}: there is no camera to look through the air. Call studio.camera(objects) first')
    bpy.context.view_layer.update(); return cam


def _box(name, lo, hi, what):
    """A box that holds air: nothing but the camera sees it, and it stops no light."""
    me = bpy.data.meshes.new(name); v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]; c = (Vector(lo) + Vector(hi)) / 2
    me.from_pydata([Vector(p) - c for p in v], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(name, me); o.location = c; o['studio'] = 1; o['air'] = what; o['through'] = 1; bpy.context.scene.collection.objects.link(o); o.display_type = 'WIRE'; o.visible_shadow = False
    m = bpy.data.materials.new(name); m.node_tree.nodes.clear(); me.materials.append(m); return o, m.node_tree


def _maths(nt):
    def do(op, a, b=None, c=None):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((a, b, c)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: nt.links.new(x, n.inputs[i])
        return n.outputs[0]
    return do


def _veil(nt, density, color, light=None):
    """Air that hides what lies behind it and shows its own colour instead, for the camera and in mirrors and glass; light on its way to a surface passes as if it were not there.
    light: (direction to the sun, its colour times strength): the air then glows toward it, as strongly as air that scatters forward (Henyey-Greenstein, .6) would."""
    N, L, do = nt.nodes.new, nt.links.new, _maths(nt)
    path = N('ShaderNodeLightPath'); seen = do('SUBTRACT', 1.0, do('MAXIMUM', path.outputs['Is Diffuse Ray'], path.outputs['Is Shadow Ray'])); k = do('MULTIPLY', seen, density)
    hide, glow, both, out = N('ShaderNodeVolumeAbsorption'), N('ShaderNodeEmission'), N('ShaderNodeAddShader'), N('ShaderNodeOutputMaterial')
    glow.name = 'air'; hide.inputs['Color'].default_value = (0, 0, 0, 1); glow.inputs['Color'].default_value = (*color, 1); L(k, hide.inputs['Density']); L(k, glow.inputs['Strength'])
    if light:
        way, beam = light; g = .6; geo, dot, add = N('ShaderNodeNewGeometry'), N('ShaderNodeVectorMath'), N('ShaderNodeVectorMath'); dot.operation, add.operation = 'DOT_PRODUCT', 'MULTIPLY_ADD'
        L(geo.outputs['Incoming'], dot.inputs[0]); dot.inputs[1].default_value = -way; dot.name, add.name = 'to the sun', 'sun'
        much = do('MULTIPLY', do('POWER', do('SUBTRACT', 1 + g * g, do('MULTIPLY', dot.outputs['Value'], 2 * g)), -1.5), (1 - g * g) / (4 * math.pi)); all3 = N('ShaderNodeCombineXYZ')
        for i in range(3): L(much, all3.inputs[i])
        L(all3.outputs[0], add.inputs[0]); add.inputs[1].default_value = beam; add.inputs[2].default_value = color; L(add.outputs[0], glow.inputs['Color'])
    L(hide.outputs[0], both.inputs[0]); L(glow.outputs[0], both.inputs[1]); L(both.outputs[0], out.inputs['Volume'])


def _patches(nt, size, seed=1):
    """Thin and thick places, 0 to 2 and 1 in the mean."""
    geo, move, noise, ramp = [nt.nodes.new('ShaderNode' + k) for k in ('NewGeometry', 'Mapping', 'TexNoise', 'MapRange')]; move.inputs['Location'].default_value = (seed * 17.3, seed * 9.1, seed * 3.7)
    noise.inputs['Scale'].default_value = 1 / size; noise.inputs['Detail'].default_value = 3; ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value, ramp.inputs['To Max'].default_value = .35, .65, 2
    for a, b in ((geo.outputs['Position'], move.inputs[0]), (move.outputs[0], noise.inputs['Vector']), (noise.outputs[0], ramp.inputs[0])): nt.links.new(a, b)
    return ramp.outputs[0]


def horizon(cam=None):
    """The colour of the sky at the horizon in the middle of the picture, as the camera sees it: rendered, 8 by 8 pixels of the world alone, in a scene of its own."""
    import os, tempfile
    import numpy as np
    cam = cam or _camera('horizon'); d = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1)); d.z = 0; d = d.normalized() if d.length > 1e-3 else Vector((0, 1, 0))
    if not bpy.context.scene.world: return (0, 0, 0)
    sc = bpy.data.scenes.new('measure'); sc.world = bpy.context.scene.world; data = bpy.data.cameras.new('measure'); o = bpy.data.objects.new('measure', data); img = None
    try:
        sc.collection.objects.link(o); sc.camera = o; data.angle = math.radians(3); o.rotation_euler = (d + Vector((0, 0, .04))).to_track_quat('-Z', 'Y').to_euler(); r = sc.render; r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = 8; r.resolution_percentage = 100
        r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'; sc.cycles.samples, sc.cycles.use_denoising = 16, False
        with tempfile.TemporaryDirectory() as tmp:
            r.filepath = os.path.join(tmp, 'sky.exr'); bpy.ops.render.render(write_still=True, scene=sc.name); img = bpy.data.images.load(r.filepath); a = np.empty(256, np.float32); img.pixels.foreach_get(a)
        return tuple(float(x) for x in a.reshape(-1, 4)[:, :3].mean(0))
    finally:
        bpy.data.scenes.remove(sc); bpy.data.objects.remove(o); bpy.data.cameras.remove(data)
        if img: bpy.data.images.remove(img)


_known = {}         # horizons that were measured: a dusk has many, and every bank of mist needs the same


def _sky_now(w):
    """All that decides how a world looks, as text."""
    import rooms
    out = [str(w.as_pointer())]
    for n in w.node_tree.nodes:
        out += [n.name] + [str(getattr(n, p.identifier)) for p in n.bl_rna.properties if p.type in ('FLOAT', 'INT', 'ENUM', 'BOOLEAN') and not p.is_readonly and not getattr(p, 'is_array', False) and p.identifier not in ('select', 'width', 'height')]
        out += [str(tuple(i.default_value) if hasattr(i.default_value, '__len__') else i.default_value) for i in n.inputs if hasattr(i, 'default_value')] + ([n.image.name] if getattr(n, 'image', None) else []) + [f'{e.position}{tuple(e.color)}' for e in (n.color_ramp.elements if hasattr(n, 'color_ramp') else ())]
    return '|'.join(out + [f'{l.from_node.name}{l.from_socket.identifier}{l.to_node.name}{l.to_socket.identifier}' for l in w.node_tree.links])


def _follow(nt, color, glow):
    """Under a sky that changes over the shot the air changes too: its colour is set at every step of the sky. A colour of your own keeps its hue and gets darker with it."""
    import rooms
    sc = bpy.context.scene; w = sc.world; sun = _sun(); times = sorted({k.co[0] for c in rooms.curves(w.node_tree) for k in c.keyframe_points if k.type != 'BREAKDOWN'}) if w and w.node_tree else []
    if len(times) < 2: return
    now = sc.frame_current; own = studio._lin(color) if color else None; got = []
    if len(_known) > 500: _known.clear()
    for f in times:
        sc.frame_set(int(f), subframe=f - int(f)); d = sc.camera.matrix_world.to_quaternion() @ Vector((0, 0, -1)); d.z = 0; d = d.normalized(); key = _sky_now(w), round(d.x, 4), round(d.y, 4)
        if key not in _known: _known[key] = horizon()
        c = _known[key]; got.append((f, c, [x * sun.data.energy * glow for x in sun.data.color] if sun else None, (sun.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized() if sun else None))
    best = max(sum(c) for _, c, *_ in got) or 1; air, add, dot = (nt.nodes.get(n) for n in ('air', 'sun', 'to the sun'))
    for f, c, beam, way in got:
        c = [x * sum(c) / best for x in own] if own else c; keys = [(add.inputs[2], c), (add.inputs[1], beam), (dot.inputs[1], -way)] if add and beam else [(air.inputs['Color'], (*c, 1))]
        for at, x in keys: at.default_value = x; at.keyframe_insert('default_value', frame=f)
    for c in rooms.curves(nt):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'
    sc.frame_set(now)


def _moves(o):
    """Is an object, or what it hangs on, moved by keys, drivers or constraints?"""
    while o:
        a = o.animation_data
        if o.constraints or a and (a.action or a.drivers or a.nla_tracks): return True
        o = o.parent
    return False


def _reach(o, end, start=0.0, fine=None):
    """Eevee keeps its air between two distances, 0.1 and 100 m unless told otherwise, and thins out what is beyond; and in Cycles air that goes on past the clip end of the camera is missing before the sky.
    o: the box. start: where the air begins, for a camera that stands still. fine: (a distance, how long the slices of Eevee may be there)."""
    sc = bpy.context.scene; ev = sc.eevee; cam = sc.camera; have = [x for x in sc.objects if x.get('air') and x.type != 'LIGHT']; _keep(); eye = cam.matrix_world.translation; bpy.context.view_layer.update()
    deep = 1.05 * max((o.matrix_world @ Vector(c) - eye).length for c in o.bound_box)
    if cam.data.clip_end < deep: print(f'air: the clip end of {cam.name} goes from {cam.data.clip_end:.4g} to {deep:.4g}, for the air reaches that far'); cam.data.clip_end = deep
    sc.cycles.volume_biased = True                           # patchy air in equal steps: a tenth of the grain in a quarter of the time, and as bright
    alone = len(have) < 2; ev.use_volume_custom_range = True; ev.volumetric_end = max(end, 0 if alone else ev.volumetric_end); ev.volumetric_start = max(cam.data.clip_start, ev.volumetric_end / 20000, start if alone and not _moves(cam) else 0)
    if alone: ev.volumetric_sample_distribution = json.loads(sc['before the air']).get('volumetric_sample_distribution', .8)
    if fine: ev.volumetric_sample_distribution = 1 - .25 / max(math.log2(ev.volumetric_end / ev.volumetric_start), 1)                     # slices that grow with the distance, for a thin layer; the setting of Blender is nearly even, which suits a beam in a room
    if fine: ev.volumetric_samples = max(ev.volumetric_samples, min(256, math.ceil(math.log(ev.volumetric_end / ev.volumetric_start) * fine[0] / fine[1])))


def _sun():
    """The strongest sun, at its best over the whole shot: on a morning it has no strength yet at the first frame."""
    import rooms
    on = studio.shown(); best = lambda o: max([o.data.energy] + [k.co[1] for c in rooms.curves(o.data) if c.data_path == 'energy' for k in c.keyframe_points]); on = [o for o in bpy.context.scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and o.name in on and not o.get('air') and best(o) > 0]; return max(on, key=best, default=None)


def fog(objs=None, visibility=None, clear=None, color=None, height=None, patches=0, glow=1.0, seed=1):
    """Fog or haze over the whole scene. Metres are units of Blender: in a scene drawn in centimetres 100 is one metre. visibility: the distance at which things are just lost (2 % of their contrast left): under 1000 is fog, 2000 to 5000 haze. Or
    clear: the share of its contrast that the subject keeps, .8 when neither is given; .4 is moody. color: that of the sky at the horizon when not given, so that ground and sky run into
    each other, and in a room lit by rooms.windows that of the light in the room. height: the fog lies low and thins to about a third (1/e) at so many metres over the lowest point of the subject. Haze, from a visibility of 1000 on (or a clear that comes to as much), lies low by itself, at a thirtieth of the visibility, or it would wash out the blue of the sky; height=0 lets it reach up. patches: how large thin and thick places are, in metres (0: none).
    glow: how much the air lights up toward the sun. Under a sky that changes (rooms.dusk) it changes with it. Replaces the fog that was there. Returns the box, which must stay round the camera: for a camera that travels call it at the far end too, or scale the box."""
    visibility, clear, color, height, patches, glow = _plain(visibility=visibility, clear=clear, color=color, height=height, patches=patches, glow=glow)
    if height is not None and height < 0 or patches < 0: raise ValueError('fog: height and patches are lengths and cannot be under 0')
    cam = _camera('fog'); c, r = studio.bounds(objs); eye = cam.matrix_world.translation; far = max((c - eye).length, 1e-6)
    if visibility is not None and visibility <= 0 or clear is not None and not 0 < clear < 1: raise ValueError('fog: visibility is a distance in metres over 0, and clear a share between 0 and 1')
    density = -math.log(SEEN) / visibility if visibility else -math.log(clear or .8) / far
    low = min(p.z for p in studio.points(objs)); base = density; floor = min([low, eye.z] + [p.z for p in studio.points()])             # a valley under the subject is in the fog too
    if height is None and 3.912 / density >= 1000 and _mean(eye, c, low, 3.912 / density / 30) > .3: height = 3.912 / density / 30           # haze, unless the subject flies high over it
    if height and not visibility: base = density / max(_mean(eye, c, low, height), 1e-3)
    room = _indoors(c); col = tuple(studio._lin(color)) if color else room or horizon(cam); lamp = _sun(); light = None
    if lamp and glow > 0 and not room:
        way = (lamp.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(); look = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        if way.dot(look) > 0: light = way, [x * lamp.data.energy * glow for x in lamp.data.color]                     # behind the camera it would change nothing and cost time
    studio._drop([o for o in bpy.context.scene.objects if o.get('air') == 'fog'])
    wide = max([math.hypot(p.x - eye.x, p.y - eye.y) for p in studio.points(list(bpy.context.scene.objects))], default=0); full = 4.2 / (base * min(1, height / max(eye.z - low, 1e-6)) if height else density)          # as far as anything shows: from above one looks through a low layer on a slant
    half = max(r + far, min(full, wide if height and wide > 2 * (r + far) else max(30 * (r + far), wide))) * 1.05; top = low + 8 * height if height else max(eye.z, low) + half * .5; lo, hi = (eye.x - half, eye.y - half, floor - (height or half * .1)), (eye.x + half, eye.y + half, top)
    if room: lo, hi = [[f(p[i] for p in studio.points() + [eye]) for i in range(3)] for f in (min, max)]          # it ends at the walls, or it would hide the view outside
    o, nt = _box('fog', lo, hi, 'fog'); do = _maths(nt); k = base
    if height: xyz = nt.nodes.new('ShaderNodeSeparateXYZ'); geo = nt.nodes.new('ShaderNodeNewGeometry'); nt.links.new(geo.outputs['Position'], xyz.inputs[0]); k = do('MULTIPLY', do('EXPONENT', do('DIVIDE', do('MAXIMUM', do('SUBTRACT', xyz.outputs['Z'], low), 0.0), -height)), base)
    if patches: k = do('MULTIPLY', _patches(nt, patches, seed), k)
    _veil(nt, k, col, light); o['density'], o['low'], o['height'] = base, low, height or 0.0; o['light'] = sum(a * b for a, b in zip(col, (.2126, .7152, .0722))); o['asked'] = json.dumps(['fog', dict(objs=[x.name for x in objs] if objs else None, visibility=visibility, clear=clear, color=color, height=height, patches=patches, glow=glow, seed=seed)])
    if height:                                              # steps as long as the layer is high: Cycles goes by the size of the box and would step over it, and Eevee needs slices that are short beside the way through the layer
        o.material_slots[0].material.cycles.volume_step_rate = min(1.0, height / (sum(o.dimensions) / 30)); _keep(); bpy.context.scene.cycles.volume_max_steps = min(bpy.context.scene.cycles.volume_max_steps, 128)
        _reach(o, min(half * 1.5, max(.75 * full, 1.5 * (far + r))), .5 * (eye.z - top), (far, height * far / max(eye.z - c.z, height * .1) / 6))          # about one slice of air is lost at the ground
    else: _reach(o, half * 1.5)
    _follow(nt, color, glow); bpy.context.view_layer.update(); return o


def _mean(a, b, low, height, n=64):
    """The mean of the thinning with height along a straight line."""
    return sum(math.exp(-max(a.z + (b.z - a.z) * (i + .5) / n - low, 0) / height) for i in range(n)) / n


def mist(at, size, thick=.6, color=None, patches=None, seed=1):
    """A bank of mist with soft edges: before a row of hills, over a pond, across a path. at: the middle of its foot; size: (x, y, z) in metres. thick: how much it hides where one looks
    straight through its middle. patches: the size of its thin and thick places (default a fifth of its longest side, 0 for none). Banks add up; air.clear() takes them away."""
    at, size, thick, color, patches = _plain(at=at, size=size, thick=thick, color=color, patches=patches); cam = _camera('mist'); at, size = Vector(at), Vector(size)
    if not 0 < thick < 1: raise ValueError(f'mist: thick is the share that it hides, between 0 and 1, not {thick:g}')
    if min(size) <= 0: raise ValueError('mist: size is (x, y, z) in metres, each over 0')
    col = tuple(studio._lin(color)) if color else _indoors(at) or horizon(cam); lo = at - Vector((size.x / 2, size.y / 2, 0)); o, nt = _box('mist', lo, lo + size, 'mist'); do = _maths(nt)
    way = at + Vector((0, 0, size.z * .4)) - cam.matrix_world.translation; way.z = 0; way = way.normalized() if way.length > 1e-6 else Vector((0, 1, 0)); deep = min(size[i] / max(abs(way[i]), 1e-6) for i in (0, 1))
    co, xyz = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(co.outputs['Object'], xyz.inputs[0]); soft = 1.0
    for i in (0, 1): soft = do('MULTIPLY', soft, do('SMOOTH_MIN', do('MAXIMUM', do('MULTIPLY', do('SUBTRACT', 1.0, do('ABSOLUTE', do('DIVIDE', xyz.outputs[i], size[i] / 2))), 2.0), 0.0), 1.0, .3))
    soft = do('MULTIPLY', soft, do('MINIMUM', do('MAXIMUM', do('MULTIPLY', do('SUBTRACT', .5, do('DIVIDE', xyz.outputs[2], size.z)), 1.8), 0.0), 1.0)); mean = .75           # full in the middle, nothing at the sides and the top
    base = -math.log(1 - thick) / (deep * mean); k = do('MULTIPLY', soft, base); patches = max(size) / 5 if patches is None else patches
    if patches: k = do('MULTIPLY', _patches(nt, patches, seed), k)
    _veil(nt, k, col); _follow(nt, color, 0); o['asked'] = json.dumps(['mist', dict(at=list(at), size=list(size), thick=thick, color=color, patches=patches, seed=seed)]); o['density'] = base * mean; o['light'] = sum(a * b for a, b in zip(col, (.2126, .7152, .0722))); far = max((Vector((x, y, z)) - cam.matrix_world.translation).length for x in (lo.x, lo.x + size.x) for y in (lo.y, lo.y + size.y) for z in (lo.z, lo.z + size.z)); _reach(o, far); bpy.context.view_layer.update(); return o


def shafts(objs=None, light=None, strength=1.0, dust=.15, patches=0, seed=1):
    """Shafts of light: dust in the air of a room, a wood or a stage shows the way of a lamp. objs: what holds the air, such as the walls of the room (default everything). light: the lamp
    (default the sun, or else the strongest). strength: 1 is a beam that is plainly there, .4 a hint, 2 a cathedral. dust: how much the air dims what lies across the room.
    In real proportions a beam is hardly to be seen beside the patch of sun it ends in, so a second lamp of the same kind lights the air only. Beams need an opening or a leaf that cuts the
    light, a dark ground behind them, and show best when one looks toward the light. Eevee gets its shadows in air switched on, which it needs for this; in Cycles the beam also lights the walls near it. Returns (the box of air, the lamp for it)."""
    sc = bpy.context.scene; _camera('shafts'); on = [o for o in studio.lamps() if not o.get('air')]
    light = light or _sun() or max(on, key=lambda o: o.data.energy, default=None)
    if not light: raise ValueError('shafts: there is no lamp to show the way of. Set the light first: studio.sun(azimuth, elevation) or studio.daylight(objects)')
    if not 0 < dust < 1: raise ValueError(f'shafts: dust is the share that the air dims, between 0 and 1, not {dust:g}')
    studio._drop([o for o in sc.objects if o.get('air') in ('dust', 'beam')]); P = studio.points(objs); lo, hi = [Vector(f(p[i] for p in P) for i in range(3)) for f in (min, max)]; size = (hi - lo).length; o, nt = _box('dust', lo, hi, 'dust')
    n, out = nt.nodes.new('ShaderNodeVolumePrincipled'), nt.nodes.new('ShaderNodeOutputMaterial'); density = -math.log(1 - dust) / size; n.inputs['Color'].default_value = (1, 1, 1, 1); n.inputs['Density'].default_value, n.inputs['Anisotropy'].default_value = density, .3; nt.links.new(n.outputs[0], out.inputs['Volume'])
    if patches: nt.links.new(_maths(nt)('MULTIPLY', _patches(nt, patches, seed), density), n.inputs['Density'])
    beam = light.copy(); beam.data = light.data.copy(); beam.light_linking.receiver_collection = None; beam.name = f'{light.name} in the air'; beam.pop('practical', None); beam['studio'] = 1; beam['air'] = 'beam'; sc.collection.objects.link(beam); beam.matrix_world = light.matrix_world.copy(); L = beam.data; much = strength * 1.8 / -math.log(1 - dust); L.energy = light.data.energy * much
    if light.data.animation_data and light.data.animation_data.action:                      # the copy plays the same curve: it follows the lamp, that much stronger
        d = L.driver_add('energy').driver; v = d.variables.new(); v.name = 'lamp'; v.targets[0].id_type = 'LIGHT'; v.targets[0].id = light.data; v.targets[0].data_path = 'energy'; d.type = 'SCRIPTED'; d.expression = f'lamp * {much:.6g}'
    L.diffuse_factor = L.specular_factor = L.transmission_factor = 0                       # Eevee reads these, Cycles the switches of the object
    for k in ('camera', 'diffuse', 'glossy', 'transmission'): setattr(beam, 'visible_' + k, False)
    o['density'] = density; ev = sc.eevee; _keep(); ev.use_volumetric_shadows = True; cam = sc.camera.matrix_world.translation; _reach(o, max((p - cam).length for p in P)); bpy.context.view_layer.update(); return o, beam
