"""Lights, camera and render settings that fit the subject whatever its size. Everything measures the objects first, so the same call works
for a ring and for a castle.

    import studio as s
    s.window(objs, side=-60)                      # or three_point, softbox, golden_hour, moonlight, overcast, night_lamp
    cam = s.camera(objs, azimuth=25, elevation=12, lens=70, margin=1.25, thirds=(0.1, 0))
    s.render('out.png', quality='final', size=(1600, 1200))
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'studio.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector


def _lin(c):
    if not isinstance(c, str): return tuple(c)[:3]
    h = c.lstrip('#'); h = ''.join(x * 2 for x in h) if len(h) == 3 else h
    try: v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError: raise ValueError(f'"{c}" is no colour. Write "#rrggbb", "#rgb" or (r, g, b)') from None
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)


def _is_backdrop(o):
    """What blender-environments marks as far behind: its ridges and pictures, and what is scattered on one of them."""
    on = o.get('ground') if o.get('environment') == 'scatter' else None
    return o.get('environment') == 'backdrop' or on is not None and on.get('environment') == 'backdrop'


def _subject(objs):
    """The objects given, or all of the scene but what is marked as a backdrop (scene.ridges and scene.picture of blender-environments): hills and pictures far
    behind are no part of what is photographed, and their hidden feet are no floor. A scene of nothing else keeps them."""
    if objs: return list(objs)
    every = [o for o in bpy.context.scene.objects if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'} and not o.hide_render and not o.get('studio')]
    return [o for o in every if not _is_backdrop(o)] or every


def _behind():
    """The corners of what is marked as a backdrop: a camera has to reach them and a sun disc stands beyond them."""
    return [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.get('environment') == 'backdrop' and not o.hide_render for c in o.bound_box]


def points(objs=None):
    bpy.context.view_layer.update()
    objs = [o for o in _subject(objs) if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'} and not o.hide_render and not o.get('studio')]
    return [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]


def surface(objs=None):
    """Points on the real surface of the meshes (modifiers applied), where the corners of the boxes around them are not exact enough."""
    objs = [o for o in _subject(objs) if o.type == 'MESH' and not o.hide_render and not o.get('studio')]
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P = []
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); step = max(1, len(me.vertices) // 3000)
        P += [o.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; ev.to_mesh_clear()
    return P or points(objs)


def bounds(objs=None):
    """Centre and radius of what is being photographed."""
    p = points(objs)
    lo, hi = (Vector(f(q[i] for q in p) for i in range(3)) for f in (min, max))
    return (lo + hi) / 2, (hi - lo).length / 2


def direction(azimuth, elevation):
    """Azimuth 0 is in front of the subject (toward -Y), 90 is its left (+X), 180 behind. Elevation in degrees above the horizon."""
    a, e = math.radians(azimuth), math.radians(elevation)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


# ------------------------------------------------------------------ lights
def clear():
    """Take away the lights that this module made (leaves from foreground() stay). A lamp that was in the scene before, like the one in Blender's start-up file, is yours and stays on: it is named."""
    if any(o.get('air') for o in bpy.context.scene.objects): print('studio: the fog, mist or shafts go with the old light, whose colour they have. Call them again after this one')
    _drop([o for o in bpy.context.scene.objects if o.get('studio') and not o.get('foreground')])           # of this scene: another scene in the file keeps its light
    other = lamps()
    if other: print(f'studio: {len(other)} lamp{"s" * (len(other) > 1)} that stood in the scene stay{"s" * (len(other) == 1)} on and shine{"s" * (len(other) == 1)} into this light ({", ".join(o.name for o in other[:4])}): delete or hide what you do not want')


def _drop(objs):
    """Remove objects with their data and materials, as far as nothing else uses those."""
    for o in list(objs):
        data = o.data; mats = [m for m in getattr(data, 'materials', ()) if m]; bpy.data.objects.remove(o)
        if data and not data.users: (bpy.data.lights if isinstance(data, bpy.types.Light) else bpy.data.meshes).remove(data)
        for m in mats:
            if m.name in bpy.data.materials and not m.users: bpy.data.materials.remove(m)
    _sweep()


def _sweep():
    """Take away the lists of rooms.only, spare and past that no lamp uses any more. They carry a mark, so that a collection of yours is never touched."""
    for c in [c for c in bpy.data.collections if c.get('for') and not c.users]: bpy.data.collections.remove(c)


def shown():
    """The names of the objects that a render shows: not hidden themselves, nor in a collection that is switched off for renders or left out of the view layer."""
    names = set(); todo = [bpy.context.view_layer.layer_collection]
    while todo:
        c = todo.pop()
        if c.exclude or c.collection.hide_render: continue
        names.update(o.name for o in c.collection.objects if not o.hide_render); todo.extend(c.children)
    return names


def lamps():
    """The lamps that shine in a render."""
    on = shown(); return [o for o in bpy.context.scene.objects if o.type == 'LIGHT' and o.name in on and o.data.energy > 0]


def _world():
    """A world of this module's own to write into. The one that was set (an HDRI, a sky made by hand) is not touched: it stays in the file under its name."""
    sc = bpy.context.scene; w = sc.world
    if not (w and w.get('studio')):
        if w: w.use_fake_user = True
        w = bpy.data.worlds.new('studio world'); w['studio'] = 1; sc.world = w
    if hasattr(w, 'use_nodes') and not w.use_nodes: w.use_nodes = True
    w.pop('room', None); return w              # a new world is no room any more: rooms.windows marks its own


def area(name, target, radius, azimuth, elevation, strength=1.0, color='#ffffff', size=1.2, distance=3.0, shape='RECTANGLE', aspect=1.0):
    """A soft light. strength 1 exposes a pale surface to about middle-bright whatever the distance, so ratios between lights are easy to
    read: key 1, fill 0.3. size is relative to the subject: 0.3 crisp, 1 soft, 2 or more wraps round."""
    d = radius * distance
    L = bpy.data.lights.new(name, 'AREA')
    L.shape, L.size, L.size_y = shape, radius * size, radius * size * aspect
    L.energy, L.color = 7.5 * d * d * strength, _lin(color)
    o = bpy.data.objects.new(name, L); o['studio'] = 1
    bpy.context.scene.collection.objects.link(o)
    o.location = target + direction(azimuth, elevation) * d
    o.rotation_euler = (target - o.location).to_track_quat('-Z', 'Y').to_euler()
    return o


def sun(azimuth, elevation, strength=3.0, color='#ffffff', softness=1.0):
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy, L.color, L.angle = strength, _lin(color), math.radians(softness)
    o = bpy.data.objects.new('sun', L); o['studio'] = 1
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-direction(azimuth, elevation)).to_track_quat('-Z', 'Y').to_euler()
    return o


def world(top='#8fb4d8', horizon='#f2e6d4', ground='#8a7a68', strength=0.4, show=None):
    """A sky from three colours: soft light from everywhere, cool from above and warm from below. show= puts a plain backdrop colour
    behind the picture without changing the light."""
    w = _world(); nt = w.node_tree; nt.nodes.clear()
    N = nt.nodes.new
    co, sep, ramp, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeValToRGB'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    m = N('ShaderNodeMath'); m.operation, m.inputs[1].default_value, m.inputs[2].default_value = 'MULTIPLY_ADD', 0.5, 0.5
    nt.links.new(co.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], m.inputs[0]); nt.links.new(m.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.42, (*_lin(ground), 1); e[1].position, e[1].color = 0.95, (*_lin(top), 1)
    x = e.new(0.52); x.color = (*_lin(horizon), 1)
    nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs[0])
    return sky_override(show) if show else w


def hdri(path, strength=1.0, rotate=0):
    """Light the scene with a photographed panorama: the quickest believable daylight or studio, and good reflections on metal and glass."""
    w = _world(); nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new
    co, mp, tex, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeMapping'), N('ShaderNodeTexEnvironment'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    tex.image = bpy.data.images.load(path, check_existing=True)
    mp.inputs['Rotation'].default_value[2] = math.radians(rotate)
    bg.inputs[1].default_value = strength
    for a, b in ((co.outputs['Generated'], mp.inputs[0]), (mp.outputs[0], tex.inputs[0]), (tex.outputs[0], bg.inputs[0]), (bg.outputs[0], out.inputs[0])): nt.links.new(a, b)


def three_point(objs=None, key=-40, warm=0.5, contrast=0.6):
    """The dependable portrait set: key from one side, weak fill from the other, a rim behind to cut the subject out of the background."""
    clear(); c, r = bounds(objs)
    area('key', c, r, key, 38, 1.0, _mix('#ffffff', '#ffd9b0', warm), 1.0)
    area('fill', c, r, key + 95, 12, 0.42 * (1 - contrast) + 0.06, _mix('#ffffff', '#bcd4ff', warm), 2.4)
    area('rim', c, r, key + 200, 42, 1.3, '#ffffff', 0.7)
    world('#8f9fb5', '#a8a4a0', '#6a625c', 0.18)


# ------------------------------------------------------------------ a face
PARTS = ('hair', 'wig', 'fringe', 'bang', 'ponytail', 'bun', 'braid', 'beard', 'hat', 'cap', 'helmet', 'hood', 'glasses', 'spectacles', 'visor', 'mask', 'eye', 'pupil', 'iris', 'lash', 'brow', 'mouth', 'teeth', 'tongue')


def _part(o):
    """Is this object something on a head and not the head itself, by its name?"""
    import re
    own = re.findall('[a-z]+', re.sub('([a-z])([A-Z])', r'\1 \2', o.name).lower()); return any(w in own or w + 's' in own or w + 'es' in own for w in PARTS)


def _mesh(o):
    """Every point of the evaluated mesh in the world, and its triangles as point numbers."""
    import numpy as np
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); me.calc_loop_triangles(); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', T); ev.to_mesh_clear()
    m = np.array(o.matrix_world); return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3], T.reshape(-1, 3)


def _skin(objs, up, head):
    """(the object, its points, its triangles) for the one that carries the face: the one with the most volume (inside the top `head` metres of a figure), hair, hats and eyes left out by their names.
    A name can mislead (a head called Mask, or Cap_Head): what is left has to reach the upper half and not be a trifle beside the largest thing, or the names are not used."""
    import numpy as np
    size = {}; span = {}; up = np.array(up); some = [(o, *_mesh(o)) for o in objs]; some = [s for s in some if len(s[1])]
    if not some: raise ValueError('face: the meshes are empty')
    high = {o.name: co @ up for o, co, _ in some}; top = max(float(h.max()) for h in high.values()); low = top - head if head else min(float(h.min()) for h in high.values())
    for o, co, T in some:
        T = co[T]; T = T[T.mean(1) @ up > low] if head else T; span[o.name] = (float(high[o.name].min()), float(high[o.name].max())); size[o.name] = 0.0
        if len(T): T = T - T.reshape(-1, 3).mean(0); size[o.name] = abs(float(np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2])).sum())) / 6
    most = max(size.values()); plain = [o for o, _, _ in some if not _part(o) and span[o.name][1] > (low + top) / 2 and size[o.name] >= .05 * most]
    best = max(plain or [o for o, _, _ in some], key=lambda o: size[o.name])
    over = [o.name for o, _, _ in some if not head and not _part(o) and o != best and sum(span[o.name]) / 2 > span[best.name][1] and size[o.name] > .03 * size[best.name] and best.dimensions.x > 1.15 * best.dimensions.y]          # a chest is wider than deep; a head under a crown is not
    if over: raise ValueError(f'face: {over[0]} stands on top of {best.name}: a bust or a figure in parts. Pass the head alone, or head= its height from chin to crown')
    return next(s for s in some if s[0] == best)


def _bust(P, edges):
    """Is there a neck in this outline, and shoulders under it? P: points in the axes of the face. Shoulders are wider than deep, which tells them from a head under a knot of hair."""
    import numpy as np
    z = P[:, 2]; lo, hi = float(z.min()), float(z.max()); a, b = P[edges[:, 0]], P[edges[:, 1]]; wide = []
    for h in np.linspace(hi, lo, 34)[1:-1]:
        cross = (a[:, 2] > h) != (b[:, 2] > h); p, q = a[cross], b[cross]
        if not len(p): wide.append((0.0, 0.0)); continue
        at = p + (q - p) * ((h - p[:, 2]) / (q[:, 2] - p[:, 2]))[:, None]; wide.append((float(np.ptp(at[:, 0])), float(np.ptp(at[:, 1]))))
    w = np.array(wide)
    for k in range(4, len(w) - 2):
        under = w[k:]; m = int(np.argmax(under[:, 0]))
        if w[k, 0] < .8 * w[:k, 0].max() and under[m, 0] > max(1.35 * w[k, 0], 1.1 * w[:k, 0].max()) and under[m, 0] > 1.15 * under[m, 1]: return True
    return False


def _posed(o):
    """How the bone that carries the top of this mesh has turned it away from the rest pose (a rotation), or None."""
    mod = next((m for m in o.modifiers if m.type == 'ARMATURE' and m.object and m.show_render), None)
    if not mod or not o.vertex_groups or not o.data.vertices: return None
    import numpy as np
    co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', co); z = co[2::3]; crown = np.nonzero(z >= z.max() - .1 * (z.max() - z.min()))[0]; share = {}
    for i in crown[::max(1, len(crown) // 1000)]:           # a thousand points tell which bone it is
        for g in o.data.vertices[int(i)].groups: share[g.group] = share.get(g.group, 0) + g.weight
    bones = mod.object.pose.bones; held = [(w, o.vertex_groups[g].name) for g, w in share.items() if o.vertex_groups[g].name in bones]
    if not held: return None
    b = bones[max(held)[1]]; m = mod.object.matrix_world; return (m @ b.matrix @ b.bone.matrix_local.inverted() @ m.inverted()).to_3x3().normalized()


def face(objs=None, front=None, head=None):
    """Where the face is and how it is turned: {'centre', 'width', 'depth', 'height', 'forward', 'left', 'up', 'skin'}. The axes are those of the head's own mesh (the object with the most
    volume; hair, hats and eyes are told by their names): it looks along its own -Y and its crown is at its own +Z, so a head that was turned or tilted, by its object or by a bone, takes its light with it.
    Pass the head alone if another object is taken for it.
    front: the direction it looks in instead, in degrees as in direction() (0 is -Y, 90 is +X), for a head whose turn was applied to the mesh.
    head: chin to crown in metres, when the objects are a figure or a bust: the head is then the top of them."""
    on = shown(); objs = [o for o in (objs or bpy.context.scene.objects) if o.type == 'MESH' and o.name in on and not o.get('studio')]
    if not objs: raise ValueError('face: no mesh to look at')
    bpy.context.view_layer.update(); skin, P, T = _skin(objs, Vector((0, 0, 1)), head)
    if front is None:
        m = skin.matrix_world.to_3x3().normalized(); turn = _posed(skin); m = turn @ m if turn else m; fwd, up = (m @ Vector((0, -1, 0))).normalized(), (m @ Vector((0, 0, 1))).normalized()
        if up.z < .5: raise ValueError(f'face: the crown of {skin.name} (its own +Z) points {math.degrees(up.angle(Vector((0, 0, 1)))):.0f} degrees away from up. Imported heads are often stored on their back: say where the face looks with front= (0 is toward -Y)')
    else: fwd, up = direction(front, 0), Vector((0, 0, 1))
    import numpy as np
    left = up.cross(fwd).normalized(); P = P @ np.array([left, fwd, up]).T           # in the axes of the face, every point: a sample can miss the shoulders
    if head: P = P[P[:, 2] >= P[:, 2].max() - head]
    lo, hi = P.min(0).tolist(), P.max(0).tolist(); size = [b - a for a, b in zip(lo, hi)]
    if size[2] > 2.2 * max(size[0], size[1]) or size[0] > 1.5 * size[1] or not head and _bust(P, np.concatenate([T[:, :2], T[:, 1:]])): raise ValueError(f'face: {skin.name} is {size[2]:.2f} m tall, {size[0]:.2f} wide and {size[1]:.2f} deep, which is more than a head: ' + (f'with head={head:g} the shoulders are still in it, or it has no head. Pass the head alone, or a smaller head=' if head else 'a figure, or a bust with its shoulders. Pass the head alone, or head= its height from chin to crown'))
    c = sum((a * (l + h) / 2 for a, l, h in zip((left, fwd, up), lo, hi)), Vector())
    return {'centre': c, 'width': size[0], 'depth': size[1], 'height': size[2], 'forward': fwd, 'left': left, 'up': up, 'skin': skin}


# pattern: (key round the face from the nose, key above the eyes, fill in shares of the key). Angles from the note in research_notes/Portrait and daylight lighting,
# then moved to the middle of the range in which shot_check.pattern finds the pattern on an adult head
PATTERNS = {'loop': (25, 25, .25), 'butterfly': (0, 45, .12), 'clamshell': (0, 45, .25), 'rembrandt': (45, 45, .12), 'split': (90, 5, .04), 'back': (150, 35, .10)}


def portrait(objs=None, pattern='rembrandt', side=-1, fill=None, soft=1.0, warm=0.4, front=None, head=None, rim=0.0, strength=1.0):
    """Light a head in one of the named patterns of portrait photography, placed from the head's own axes (face()), so it follows a turned
    head: loop (a small nose shadow that stops on the cheek), rembrandt (it meets the shadow of the cheek and leaves a triangle of light), butterfly
    (a shadow straight under the nose), clamshell (the same, opened by a light from below), split (half the face), back (the rim only).
    side: -1 lights the face from the left of the picture, 1 from the right. fill: the share of the key that reaches the shadows; each pattern
    has its own. soft: the size of the key; over 2 the shadows that make the pattern melt.
    rim: a light from behind on the dark side, in shares of the key: .5 cuts dark skin or dark hair out of a dark backdrop. strength: all lamps together, for skin that sends back
    little light (4 for dark skin): the backdrop stays as it is. Is the pattern really there? shot_check.portrait(objs, pattern)."""
    if pattern not in PATTERNS: raise ValueError(f'portrait: no pattern "{pattern}". There are: {", ".join(PATTERNS)}')
    if not side: raise ValueError('portrait: side is -1 (light from the left of the picture) or 1 (from the right)')
    side = 1 if side > 0 else -1; f = face(objs, front, head); clear(); c, r = f['centre'], f['height'] * .6; az, el, share = PATTERNS[pattern]; fill = share if fill is None else fill
    way = lambda a, e: (f['forward'] * math.cos(math.radians(a)) + f['left'] * math.sin(math.radians(a))) * math.cos(math.radians(e)) + f['up'] * math.sin(math.radians(e))
    def lamp(name, a, e, level, color, size):
        d = way(a, e); return area(name, c, r, math.degrees(math.atan2(d.x, -d.y)), math.degrees(math.asin(max(-1, min(1, d.z)))), level * strength, color, size * soft, 8.0)
    key, cool = _mix('#ffffff', '#ffd9b0', warm), _mix('#ffffff', '#bcd4ff', warm)
    if pattern == 'back': lamp('rim', side * az, el, 1.6, '#ffffff', 1.6); lamp('rim 2', -side * az, el, 1.0, '#ffffff', 1.6)
    else: lamp('key', side * az, el, 1.0, key, 2.0)
    if pattern == 'clamshell': lamp('fill', 0, -45, fill, '#ffffff', 2.6)
    elif fill: lamp('fill', -side * 20, 0, fill, cool, 4.0)
    if rim and pattern != 'back': lamp('rim', -side * 150, 35, rim, '#ffffff', 1.6)
    world('#8f9fb5', '#a8a4a0', '#6a625c', 0.05)
    return f


def softbox(objs=None, backdrop='#e9e4dc'):
    """Clean catalogue light: a large overhead box, strips at both sides for long highlights, an even background."""
    clear(); c, r = bounds(objs)
    area('top', c, r, 170, 72, 0.85, '#fffaf2', 2.0); area('left strip', c, r, -75, 18, 0.55, '#ffffff', 0.5, aspect=4); area('right strip', c, r, 70, 14, 0.32, '#f3f7ff', 0.4, aspect=4)
    world('#ffffff', '#f4f2ee', '#d8d2c8', 0.35, show=backdrop)


def window(objs=None, side=-70, warm=0.6, contrast=0.55):
    """Daylight through a window to one side and a little behind: the light of food photographs and still lifes."""
    clear(); c, r = bounds(objs)
    sign = 1 if side > 0 else -1
    area('window', c, r, side + 20 * sign, 36, 1.7, _mix('#ffffff', '#ffe0b8', warm), 1.3, 3.2)
    area('bounce', c, r, -side, 14, 0.7 * (1 - contrast) + 0.08, '#ffe9d2', 2.8)
    world('#a9c3e6', '#efe4d4', '#c9ae92', 0.5)


def panes(objs=None, azimuth=-60, elevation=30, strength=2.2, color='#ffdca8', across=2, up=3, opening=1.6, bar=0.10, softness=1.2):
    """Sun through a window frame: patches of light with the shadows of the bars. Add it to window() to give a plain wall and table a story.
    opening: height of the whole window compared with the subject."""
    c, r = bounds(objs); d = direction(azimuth, elevation)
    sun(azimuth, elevation, strength, color, softness)
    H, big = r * opening * 2, r * 30; W = H * across / up * 1.1
    cw, ch, b = W / across, H / up, H * bar / 2
    xs = [-big] + [x for i in range(across) for x in (-W / 2 + i * cw + b, -W / 2 + (i + 1) * cw - b)] + [big]
    ys = [-big] + [y for i in range(up) for y in (-H / 2 + i * ch + b, -H / 2 + (i + 1) * ch - b)] + [big]
    v = [(x, y, 0) for y in ys for x in xs]; n = len(xs)
    f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1) if not (i % 2 and j % 2)]
    me = bpy.data.meshes.new('window frame'); me.from_pydata(v, [], f)
    o = bpy.data.objects.new('window frame', me); o['studio'] = o['through'] = 1; bpy.context.scene.collection.objects.link(o)
    o.location = c + d * r * 6; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    for k in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter'): setattr(o, 'visible_' + k, False)
    return o


def golden_hour(objs=None, azimuth=-125, elevation=11):
    clear(); sun(azimuth, elevation, 5.0, '#ffb066', 1.5); world('#6d8fc4', '#ffcf9a', '#6b5a4c', 0.42)


def overcast(objs=None):
    clear(); sun(-30, 60, 0.8, '#f3f6ff', 60); world('#dfe7f0', '#e9ebec', '#8c8a80', 0.95)


def moonlight(objs=None, azimuth=140):
    clear(); sun(azimuth, 42, 0.9, '#9fbcff', 2); world('#0f1b3a', '#223358', '#0a0f1c', 0.5)


# ------------------------------------------------------------------ daylight
def sun_height(hour, latitude=45, day=172):
    """How high the sun stands, in degrees: by solar time (12 is when it is highest), latitude and day of the year (172 midsummer, 80 spring, 355 midwinter)."""
    dec = math.radians(-23.44 * math.cos(2 * math.pi * (day + 10) / 365)); lat, h = math.radians(latitude), math.radians(15 * (hour - 12))
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(h)))


_skies = {}         # skies that were measured: the same one, whatever side the sun stands on, need not be rendered again


def _measured(model, azimuth, elevation):
    """What Blender's sky, set as in model, gives a white card that faces the sun: ((r, g, b) from the sky, the same from the sun), measured by rendering 8 by 8 pixels of it twice, in a scene of its own (render handlers in the file run for these too)."""
    import os, tempfile
    import numpy as np
    key = elevation, *(x for k, x in model.items() if k != 'sun_rotation')
    if key in _skies: return _skies[key]
    sc = bpy.data.scenes.new('measure'); made = [w := bpy.data.worlds.new('measure')]; sc.world = w; nt = w.node_tree
    try:
        s = nt.nodes.new('ShaderNodeTexSky'); bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); nt.links.new(s.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1
        for k, x in model.items(): setattr(s, k, x)
        me = bpy.data.meshes.new('measure'); me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('measure', me); sc.collection.objects.link(o)
        m = bpy.data.materials.new('measure'); m.node_tree.nodes.clear(); d, u = m.node_tree.nodes.new('ShaderNodeBsdfDiffuse'), m.node_tree.nodes.new('ShaderNodeOutputMaterial'); d.inputs[0].default_value = (1, 1, 1, 1); m.node_tree.links.new(d.outputs[0], u.inputs[0]); me.materials.append(m)
        q = direction(azimuth, max(elevation, 0)).to_track_quat('Z', 'Y'); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = q
        data = bpy.data.cameras.new('measure'); cam = bpy.data.objects.new('measure', data); sc.collection.objects.link(cam); sc.camera = cam; data.type, data.ortho_scale = 'ORTHO', .02
        cam.location = q @ Vector((0, 0, .5)); cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q
        r = sc.render; r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = 8; r.resolution_percentage = 100; r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling, sc.cycles.max_bounces = 256, False, False, 0; got = []
        with tempfile.TemporaryDirectory() as tmp:
            for disc in (False, True):
                s.sun_disc = disc; r.filepath = os.path.join(tmp, f'{disc}.exr'); bpy.ops.render.render(write_still=True, scene=sc.name)
                img = bpy.data.images.load(r.filepath); a = np.empty(256, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); got.append(np.nanmean(a.reshape(-1, 4)[:, :3], 0))      # nanmean: Blender 5.0 gives a broken pixel now and then with the disc on
        _skies[key] = got[0], np.maximum(got[1] - got[0], 0); return _skies[key]
    finally:                                                # a render that fails leaves nothing behind either
        for x in list(sc.objects): made.append(x.data); bpy.data.objects.remove(x)
        bpy.data.scenes.remove(sc); made += [m for x in made if hasattr(x, 'materials') for m in x.materials if m]
        for x in made: getattr(bpy.data, {'World': 'worlds', 'Material': 'materials', 'Mesh': 'meshes', 'Camera': 'cameras'}[type(x).__name__]).remove(x)


def daylight(objs=None, hour=16, azimuth=-50, altitude=0, ozone=1.0, haze=1.0, air=1.0, latitude=45, day=172, elevation=None, expose=0.0):
    """Real daylight: Blender's sky model for the blue and the shadows, and a sun lamp of the strength and colour that the same model gives its sun, so that it works in
    Eevee too and shot_check can see what stands in its way. hour is solar time (12 noon) and only sets the height; or give elevation, in degrees: 26 to 28 is a late
    afternoon. azimuth: where the sun stands round the subject; turn it until the shadows are worth looking at, before anything else. altitude in metres: 2000 is clear mountain air with
    bluer shadows. ozone: 3 for a deeper blue sky, up to 8. haze: 0 clean, 4 a milky day with a pale sky.
    The model is as bright as the real sky, some twenty times too bright for a render, so the light on a card that faces the sun is measured (two small renders) and brought to one level at every hour that has a sun.
    Below the horizon it falls as the real light does: about a fifth at -2 degrees, a twentieth at -4; under -6 it is night, and refused: use moonlight(). expose: stops brighter or darker than that.
    Eevee differs on the shaded side of things near the ground, which there neither hides the sky nor throws sunlight back: right at 30 degrees, a quarter darker at 60, up to 2.5 times redder at sunset. Take Cycles where that side matters. Returns {'sun', 'elevation', 'strength'}."""
    el = sun_height(hour, latitude, day) if elevation is None else elevation
    if el < -6: raise ValueError(f'daylight: the sun stands {-el:.0f} degrees below the horizon: that is night, and the sky gives no light to work with. Use moonlight(objects), or an hour between sunrise and sunset')
    if el > 90 or elevation is None and not 0 <= hour <= 24: raise ValueError(f'daylight: {f"an elevation of {el:g} degrees is past the zenith, 90" if el > 90 else f"there is no hour {hour:g}: it runs from 0 to 24"}')
    model = {'sky_type': 'MULTIPLE_SCATTERING', 'sun_elevation': math.radians(max(0, min(el, 89))), 'sun_rotation': math.radians(180 - azimuth), 'altitude': altitude, 'air_density': air, 'aerosol_density': haze, 'ozone_density': ozone}
    blue, beam = _measured(model, azimuth, el); clear()     # measured before anything in the scene is changed
    w = _world(); nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new; sky, bg, out = N('ShaderNodeTexSky'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])
    for a, x in model.items(): setattr(sky, a, x)
    sky.sun_elevation = math.radians(min(el, 89)); sky.sun_disc = False                           # the disc is for Cycles only: the lamp takes its place
    # below the horizon the model is black, which shows as a line where the ground ends. What is seen and mirrored gets the colour of the horizon there; what is lit does not, or a thing without a ground under it burns out
    co, high, path, any_, any2, floor, deep = N('ShaderNodeTexCoord'), N('ShaderNodeVectorMath'), N('ShaderNodeLightPath'), N('ShaderNodeMath'), N('ShaderNodeMath'), N('ShaderNodeMapRange'), N('ShaderNodeCombineXYZ')
    high.operation = any_.operation = any2.operation = 'MAXIMUM'; deep.inputs[0].default_value = deep.inputs[1].default_value = -1; floor.inputs['To Min'].default_value, floor.inputs['To Max'].default_value = -1, .002
    for a, b in ((path.outputs['Is Camera Ray'], any_.inputs[0]), (path.outputs['Is Glossy Ray'], any_.inputs[1]), (any_.outputs[0], any2.inputs[0]), (path.outputs['Is Transmission Ray'], any2.inputs[1]), (any2.outputs[0], floor.inputs[0]), (floor.outputs[0], deep.inputs[2]),
                 (co.outputs['Generated'], high.inputs[0]), (deep.outputs[0], high.inputs[1]), (high.outputs[0], sky.inputs[0])): nt.links.new(a, b)
    k = 1.5 / max(float((blue + beam) @ (.2126, .7152, .0722)), 1e-6) * 2 ** expose; bg.inputs[1].default_value = k            # below the horizon: the strength of sunset, under a darker sky
    lamp = None
    if el >= 0 and beam.max() * k > 1e-3:
        lamp = sun(azimuth, el, float(beam.max()) * k * math.pi, tuple(float(x) for x in beam / beam.max()), math.degrees(sky.sun_size))
    return {'sun': lamp, 'elevation': el, 'strength': k}


def sky_override(what, strength=1.0, rotate=0):
    """Show one sky and light with another: the camera sees `what` (a colour, or the path of a picture), everything else still gets the light and the reflections of
    the world that is set now. A picture twice as wide as high is wrapped round as a panorama (rotate turns it, in degrees); any other is laid flat behind the frame.
    Call it after the light. A second call replaces the first. what=None takes it away."""
    w = bpy.context.scene.world
    if not w or not w.node_tree: raise ValueError('sky_override: there is no world to light with. Set the light first: daylight(), hdri() or world()')
    nt = w.node_tree; N = nt.nodes.new; out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD' and n.is_active_output), None) or next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    old = next((n for n in nt.nodes if n.name == 'sky override'), None)
    if old:
        src = old.inputs[1].links[0].from_socket; [nt.nodes.remove(n) for n in [n for n in nt.nodes if n.name.startswith('sky override')]]; nt.links.new(src, out.inputs[0])
    if what is None: return w
    if isinstance(what, str) and not what.startswith('#') and not __import__('os').path.exists(bpy.path.abspath(what)): raise ValueError(f'sky_override: "{what}" is neither a colour, "#rrggbb" or (r, g, b), nor the path of a picture that is there')
    if not out.inputs[0].links: raise ValueError('sky_override: the world has no light of its own to keep')
    src = out.inputs[0].links[0].from_socket; mix, path, seen = N('ShaderNodeMixShader'), N('ShaderNodeLightPath'), N('ShaderNodeBackground'); seen.inputs[1].default_value = strength
    mix.name, path.name, seen.name = 'sky override', 'sky override path', 'sky override seen'
    if isinstance(what, str) and not what.startswith('#') or hasattr(what, 'size'):
        img = bpy.data.images.load(what, check_existing=True) if isinstance(what, str) else what; co = N('ShaderNodeTexCoord'); co.name = 'sky override place'
        if abs(img.size[0] / max(img.size[1], 1) - 2) < .02:
            tex, turn = N('ShaderNodeTexEnvironment'), N('ShaderNodeMapping'); turn.name = 'sky override turn'; turn.inputs['Rotation'].default_value[2] = math.radians(rotate); nt.links.new(co.outputs['Generated'], turn.inputs[0]); nt.links.new(turn.outputs[0], tex.inputs[0])
        else: tex = N('ShaderNodeTexImage'); tex.extension = 'EXTEND'; nt.links.new(co.outputs['Window'], tex.inputs[0])
        tex.name, tex.image = 'sky override picture', img; nt.links.new(tex.outputs[0], seen.inputs[0])
    else: seen.inputs[0].default_value = (*_lin(what), 1)
    nt.links.new(path.outputs['Is Camera Ray'], mix.inputs[0]); nt.links.new(src, mix.inputs[1]); nt.links.new(seen.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return w


def sunset(objs=None, azimuth=165, elevation=2.5, haze=2.0, ozone=3.0, disc=2.5, glow=40.0, expose=-2.0):
    """The sun going down behind the subject: the sky model gives the gradient, a low sun lamp edges things with light, and a mottled glowing disc stands in the
    sky for the camera and for reflections on water. disc: how wide it looks, in degrees (the real sun is half a degree, which reads as a dot); 0 leaves it out. glow: how
    strongly the disc shines; it has to beat the sky round it, which is brightest there.
    expose: two stops under daylight, because at the exposure of the day the sky round the sun burns out to white and the disc is lost in it.
    To see the sun the camera has to look toward it, past the subject: camera(objs, azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=1.6) for the default azimuth of 165 (eye_height: .4 of its height for a small thing); shot_check.check says when the sun is out of the picture or hidden.
    The front of the subject is dark, as it is at dusk: point the camera so that the outline tells the story, or add a weak area light. Glow round the sun comes from finish.apply(glow=)."""
    d = daylight(objs, azimuth=azimuth, elevation=elevation, haze=haze, ozone=ozone, expose=expose)
    if not disc: return d
    c, r = bounds(objs); far = max([r * 60] + [(p - c).length * 1.1 for p in _behind()]); R = far * math.tan(math.radians(disc / 2)); n = 64; way = direction(azimuth, elevation)
    me = bpy.data.meshes.new('sun disc'); me.from_pydata([(R * math.cos(6.283185 * i / n), R * math.sin(6.283185 * i / n), 0) for i in range(n)], [], [tuple(range(n))])
    o = bpy.data.objects.new('sun disc', me); o['studio'] = 1; bpy.context.scene.collection.objects.link(o); o.location = c + way * far; o.rotation_euler = (-way).to_track_quat('Z', 'Y').to_euler()
    cam = bpy.context.scene.camera; reach = (o.location - cam.matrix_world.translation).length * 1.05 if cam else 0
    if cam and cam.data.clip_end < reach: print(f'sunset: the clip end of {cam.name} goes from {cam.data.clip_end:.4g} to {reach:.4g}, for the disc stands that far'); cam.data.clip_end = reach
    m = bpy.data.materials.new('sun disc'); nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; co, noise, mul, em, out = N('ShaderNodeTexCoord'), N('ShaderNodeTexNoise'), N('ShaderNodeMath'), N('ShaderNodeEmission'), N('ShaderNodeOutputMaterial')
    mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = glow * 2; noise.inputs['Scale'].default_value = 3.0 / R; noise.inputs['Detail'].default_value = 8; em.inputs[0].default_value = (1, .36, .07, 1)
    for a, b in ((co.outputs['Object'], noise.inputs['Vector']), (noise.outputs[0], mul.inputs[0]), (mul.outputs[0], em.inputs[1]), (em.outputs[0], out.inputs[0])): nt.links.new(a, b)
    me.materials.append(m)
    for k in ('diffuse', 'shadow', 'volume_scatter'): setattr(o, 'visible_' + k, False)
    o['sun disc'] = azimuth; d['disc'] = o; return d


def blocker(kind='leaves', objs=None, light=None, cover=.5, spare=None, offset=(0, 0), scale=1.0, seed=1):
    """Take light away on purpose. Something the camera never sees stands between the light and the scene:
    leaves: a sheet with a crushed noise for holes, which dapples ground and walls with sun and shade. cover: the share in shade. scale: the size of the patches.
    cloud: the same, large, high up and soft, so that part of a landscape lies in shade.
    card: a black card, for keeping light off a wall or a lap. Its edge runs through the middle of the subject and shades what is below; offset moves it (right, up) in subject radii as the light sees it.
    Only this lamp is kept off; the others that stand in the scene now shine past it (light linking, in Cycles and in Eevee). The sky is shaded a little too, as under a tree. Calling it again for the same lamp replaces the leaves or the cloud; cards add up.
    spare: radius round the middle of the subject, in subject radii, that stays in light (default: none for leaves, 1.5 for a cloud, which is there to shade the rest). light: the lamp to stand before (default the sun, or else the strongest)."""
    if kind not in ('leaves', 'cloud', 'card'): raise ValueError(f'blocker: no kind "{kind}". There are: leaves, cloud, card')
    if not 0 <= cover <= 1: raise ValueError(f'blocker: cover is the share in shade, from 0 to 1, not {cover:g}')
    sc = bpy.context.scene; c, r = bounds(objs); bpy.context.view_layer.update(); on = lamps()
    light = light or max(on, key=lambda o: (o.data.type == 'SUN', o.data.energy), default=None)
    if not light: raise ValueError('blocker: there is no light to block. Set the light first')
    spare = (1.5 if kind == 'cloud' else 0) if spare is None else spare
    if kind != 'card': _drop([o for o in sc.objects if o.get('blocks') == light.name and o.name.startswith('blocker ' + kind)])           # a second sheet over the first would shade more than cover says
    if light.data.type == 'SUN': way, d = (light.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(), r * {'cloud': 30, 'leaves': 5, 'card': 4}[kind]
    else: way = light.matrix_world.translation - c; d = way.length * .5; way.normalize()
    half = r * {'leaves': 12, 'cloud': 60, 'card': 1.5}[kind]; me = bpy.data.meshes.new(kind); me.from_pydata([(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new('blocker ' + kind, me); o['studio'] = 1; sc.collection.objects.link(o); q = way.to_track_quat('Z', 'Y'); o.rotation_euler = q.to_euler()
    x, y = offset if kind != 'card' else (offset[0], offset[1] - 1.5); o.location = c + way * d + q @ Vector((x * r, y * r, 0))
    o['blocks'] = light.name
    if kind != 'card': o['through'] = 1                      # some light passes, and that is meant: shot_check does not call it in the way
    m = bpy.data.materials.new('blocker ' + kind); nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; black, out = N('ShaderNodeBsdfDiffuse'), N('ShaderNodeOutputMaterial'); black.inputs[0].default_value = (0, 0, 0, 1)
    if kind == 'card': nt.links.new(black.outputs[0], out.inputs[0])
    else:
        co, move, noise, ramp, clear_, mix = N('ShaderNodeTexCoord'), N('ShaderNodeMapping'), N('ShaderNodeTexNoise'), N('ShaderNodeMapRange'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeMixShader')
        move.inputs['Location'].default_value = (seed * 17.3, seed * 9.1, 0); noise.inputs['Scale'].default_value = (2.2 if kind == 'leaves' else .16) / (r * scale); noise.inputs['Detail'].default_value = 3 if kind == 'leaves' else 5
        edge, width = _level(cover), .02 if kind == 'leaves' else .10; ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = edge - width / 2, edge + width / 2
        for a, b in ((co.outputs['Object'], move.inputs[0]), (move.outputs[0], noise.inputs['Vector']), (noise.outputs[0], ramp.inputs[0]), (black.outputs[0], mix.inputs[1]), (clear_.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs[0])): nt.links.new(a, b)
        fac = ramp.outputs[0]
        if spare:
            far, hole, top = N('ShaderNodeVectorMath'), N('ShaderNodeMapRange'), N('ShaderNodeMath'); far.operation = 'DISTANCE'; far.inputs[1].default_value = (-x * r, -y * r, 0); top.operation = 'ADD'
            hole.inputs['From Min'].default_value, hole.inputs['From Max'].default_value = spare * r * 2.6, 0; hole.inputs['To Max'].default_value = .55            # lifts the noise toward the middle, so that the opening has the ragged edge of the rest
            for a, b in ((co.outputs['Object'], far.inputs[0]), (far.outputs['Value'], hole.inputs[0]), (hole.outputs[0], top.inputs[0]), (noise.outputs[0], top.inputs[1]), (top.outputs[0], ramp.inputs[0])): nt.links.new(a, b)
        nt.links.new(fac, mix.inputs[0])
    me.materials.append(m)
    for k in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter'): setattr(o, 'visible_' + k, False)
    for other in on:
        if other == light: continue
        past = other.light_linking.blocker_collection
        if not past: past = bpy.data.collections.new('shines past'); past['for'] = other.name; other.light_linking.blocker_collection = past
        past.objects.link(o)
        next(l for x, l in zip(past.objects, past.collection_objects) if x == o).light_linking.link_state = 'EXCLUDE'
    bpy.context.view_layer.update(); return o


def _level(cover):
    """The value of the noise under which this share of it lies: measured on renders of the blockers' own noise, three seeds each, the same on Blender 5.0 and 5.3."""
    import numpy as np
    return float(np.interp(cover, (0, .04, .17, .28, .42, .57, .71, .91, 1), (.2, .38, .44, .47, .50, .53, .56, .62, .85)))


def night_lamp(at, objs=None, color='#ffb45e', strength=1.0, size=0.04):
    """A lit lamp inside the picture, over a dim blue room. at: where the bulb is."""
    clear(); c, r = bounds(objs)
    L = bpy.data.lights.new('lamp', 'POINT'); L.energy, L.color, L.shadow_soft_size = 7.5 * r * r * 3 * strength, _lin(color), size
    o = bpy.data.objects.new('lamp', L); o['studio'] = 1; o.location = at; bpy.context.scene.collection.objects.link(o)
    area('moon through window', c, r, 150, 40, 0.16, '#7ea0ff', 1.5); world('#1a2342', '#1e2540', '#141018', 0.22)
    return o


def _mix(a, b, t):
    x, y = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return '#%02x%02x%02x' % tuple(round(p + (q - p) * t) for p, q in zip(x, y))


# ------------------------------------------------------------------ camera
def camera(objs=None, azimuth=25, elevation=12, lens=70, margin=1.2, thirds=(0, 0), size=(1600, 1200), ortho=False, focus=None, fstop=None, roll=0, eye_height=None, keep_verticals=None, head=None):
    """Frame the subject exactly. margin 1.2 leaves a fifth of air. thirds moves the subject in the frame: (0.12, 0) puts it right of
    centre, by shifting the lens, so the perspective does not change. lens: 24 to 35 a place, 50 to 85 objects and people, 100+ flat and
    graphic; 'face' works it out so that the camera stands where a portrait photographer would (1.5 m from an adult head, 50 to 200 mm, so nearer than that in a tight crop, margin under .8; head: chin
    to crown when the subject is a whole figure). fstop turns on focus blur; focus is an object or a point (default the nearest face of the subject).
    eye_height: metres above the foot of the subject, 1.4 to 1.9 for a building seen by someone who stands there. keep_verticals: hold the camera level and
    frame by shifting the lens, so walls stay upright; on by default with eye_height. For stills: a shift that changes in a moving shot looks like sliding."""
    sc = bpy.context.scene; level = eye_height is not None if keep_verticals is None else keep_verticals
    if ortho and (eye_height is not None or keep_verticals): raise ValueError('camera: ortho has no vanishing point to correct: leave eye_height and keep_verticals out')
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
    if lens == 'face':                                      # the perspective of a face is a matter of distance (research_notes/Portrait and daylight lighting)
        f = face(objs, front=0, head=head); want = 6.5 * f['height']; trial = camera(objs, azimuth, elevation, 85, margin, thirds, size, eye_height=eye_height, keep_verticals=keep_verticals)
        lens = max(50, min(200, 85 * want / (trial.location - f['centre']).length)); data = trial.data; bpy.data.objects.remove(trial); bpy.data.cameras.remove(data)
    data = bpy.data.cameras.new('camera'); cam = bpy.data.objects.new('camera', data)
    sc.collection.objects.link(cam); sc.camera = cam
    c, r = bounds(objs); P = points(objs); foot = min(p.z for p in P)
    d = direction(azimuth, elevation)
    back = direction(azimuth, 0) if level else d            # the way the camera's back points
    q = (-back).to_track_quat('-Z', 'Y')
    right, up = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    asp = size[0] / size[1]; rise = 0.0
    data.lens, data.sensor_width = lens, 36
    if ortho:
        data.type = 'ORTHO'
        xs, ys = [(p - c).dot(right) for p in P], [(p - c).dot(up) for p in P]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        c = c + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
        data.ortho_scale = max(w, h * asp) * margin if asp >= 1 else max(w / asp, h) * margin
        dist = r * 6; eye = c + d * dist
    else:
        tx = 18 / lens * (1 if asp >= 1 else asp); ty = tx / asp
        dist = r * 4
        for _ in range(12 if eye_height is None else 40):   # settle distance and centring together
            eye = c + d * dist
            if eye_height is not None:
                eye.z = foot + eye_height
                if not level: back = (eye - c).normalized(); q = (-back).to_track_quat('-Z', 'Y'); right, up = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
            s = [((p - eye).dot(right) / -(p - eye).dot(back), (p - eye).dot(up) / -(p - eye).dot(back)) for p in P]
            x0, x1, y0, y1 = min(a for a, _ in s), max(a for a, _ in s), min(b for _, b in s), max(b for _, b in s)
            c = c + right * (x0 + x1) / 2 * dist
            if level: rise = (y0 + y1) / 2
            else: c = c + up * (y0 + y1) / 2 * dist
            dist *= max((x1 - x0) / 2 / tx, (y1 - y0) / 2 / ty) * margin
        eye = c + d * dist
        if eye_height is not None: eye.z = foot + eye_height
    cam.location = eye
    from mathutils import Quaternion
    cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q @ Quaternion((0, 0, 1), math.radians(roll))
    data.shift_x, data.shift_y = -thirds[0], rise * lens / 36 - thirds[1]
    data.clip_start, data.clip_end = max(dist / 1000, 1e-4), max([dist * 100 + r * 200] + [(p - eye).length * 1.05 for p in _behind()])
    if fstop:
        data.dof.use_dof, data.dof.aperture_fstop = True, fstop
        S = surface(objs); near, far = min((cam.location - p).dot(back) for p in S), max((cam.location - p).dot(back) for p in S)      # the surface itself: the box round a ball
        data.dof.focus_distance = near + (far - near) * 0.2 if focus is None else (cam.location - (focus.matrix_world.translation if hasattr(focus, 'matrix_world') else Vector(focus))).dot(back)
    bpy.context.view_layer.update()
    return cam


def foreground(cards, cam=None, count=22, clear=.45, blur=(.05, .18), size=.5, seed=1):
    """Soft shapes near the lens round the edge of the picture: copies of `cards` (leaves, grass, anything flat or small) stand between the camera and what it is
    focused on, and leave the middle open. Needs focus blur: camera(..., fstop=2). clear: the share of the frame, in width and height, that stays free.
    blur: how far they melt, from the least to the most, in shares of the frame's height: it sets how near the lens each one stands, so a ring and a house get the same look. size: how much of the frame's height one copy takes.
    They throw no shadow and take no light from the subject. A second call replaces the first; a new light leaves them. Returns the copies."""
    import random
    cards = list(cards); cam = cam or bpy.context.scene.camera
    if not cards: raise ValueError('foreground: no cards to copy. Pass one or more meshes, such as a leaf')
    if not cam: raise ValueError('foreground: no camera to hang them before. Call camera(objects, fstop=2) first')
    d = cam.data; rnd = random.Random(seed); bpy.context.view_layer.update()
    if not d.dof.use_dof: raise ValueError('foreground: the camera has no focus blur, so the cards would stand sharp in the way. Use camera(..., fstop=2)')
    far = d.dof.focus_distance if d.dof.focus_object is None else (cam.matrix_world.inverted() @ d.dof.focus_object.matrix_world.translation).length
    disc = d.lens ** 2 / d.dof.aperture_fstop / max(far * 1000 - d.lens, 1)      # what a point at the horizon spreads to, in mm on the sensor
    frame = d.view_frame(scene=bpy.context.scene); x0, x1, y0, y1 = (f(v[i] / -v.z for v in frame) for i in (0, 1) for f in (min, max)); made = []; _drop([o for o in bpy.context.scene.objects if o.get('foreground')]); dg = bpy.context.evaluated_depsgraph_get()
    shapes = [bpy.data.meshes.new_from_object(c.evaluated_get(dg), depsgraph=dg) for c in cards]             # with the modifiers of the source applied
    for i in range(count):
        src = cards[i % len(cards)]; shape = shapes[i % len(cards)]; z = far / (1 + rnd.uniform(*blur) * (y1 - y0) * d.lens / disc); big = max(src.dimensions) or 1.0; k = size * (y1 - y0) * z / big; half = .5 * size * (y1 - y0)
        o = bpy.data.objects.new('foreground', shape); bpy.context.scene.collection.objects.link(o); made.append(o); o['studio'] = o['foreground'] = 1; o.visible_shadow = o.visible_diffuse = False
        t = (i + rnd.random() * .6) / count * 2 * math.pi; u, v = math.cos(t), math.sin(t); m = max(abs(u), abs(v)); u, v = u / m, v / m         # round the edge of a square
        w, h = (x1 - x0) / 2, (y1 - y0) / 2; x = (x0 + x1) / 2 + u * (w * clear + half + rnd.random() * .1 * w); y = (y0 + y1) / 2 + v * (h * clear + half + rnd.random() * .1 * h)
        mid = sum((Vector(c) for c in src.bound_box), Vector()) / 8; turn = cam.matrix_world.to_quaternion().to_matrix().to_4x4()
        from mathutils import Euler, Matrix
        turn = turn @ Euler((rnd.uniform(.9, 1.9), rnd.uniform(-.6, .6), rnd.uniform(0, 6.28))).to_matrix().to_4x4()
        o.matrix_world = Matrix.Translation(cam.matrix_world @ Vector((x * z, y * z, -z))) @ turn @ Matrix.Scale(k, 4) @ Matrix.Translation(-mid)
        for s, m_ in enumerate(src.material_slots):
            if m_.link == 'OBJECT' and s < len(o.material_slots): o.material_slots[s].link = 'OBJECT'; o.material_slots[s].material = m_.material
    bpy.context.view_layer.update(); return made


def turntable(objs=None, frames=120, rig_lights=True):
    """Turn the camera once round the subject in `frames` frames, without a pause where the loop closes: the second key sits one frame after the last.
    rig_lights: the lights and the sweep turn with the camera, so the light on the picture stays the same (a presentation); False leaves them standing, and
    the light runs over the form. A lamp that hangs on the subject, like a headlight, stays with it. The world does not turn. Returns the empty that carries them."""
    sc = bpy.context.scene; c, _ = bounds(objs); keep = {o.name for o in objs or [o for o in sc.objects if o.type == 'MESH' and not o.get('studio') and o.name.split('.')[0] != 'sweep']}
    if not sc.camera: raise ValueError('turntable: no camera to turn. Call camera(objects) first')
    bpy.context.view_layer.update()
    for old in [o for o in sc.objects if o.get('turntable')]:           # a second call: let go of what the first one carried
        for o in list(old.children): at = o.matrix_world.copy(); o.parent = None; o.matrix_world = at
        bpy.data.objects.remove(old)
    bpy.context.view_layer.update(); e = bpy.data.objects.new('turntable', None); e['turntable'] = 1; sc.collection.objects.link(e); e.location = c; bpy.context.view_layer.update()
    def carries(o):
        """The rig that an object hangs on, up to the topmost that does not carry the subject too."""
        while o.parent and o.parent.name not in keep and not any(x.name in keep for x in o.parent.children_recursive): o = o.parent
        return o
    def own(o):
        """Is this lamp a part of the subject: does it hang on it, or on the same rig?"""
        while o.parent:
            o = o.parent
            if o.name in keep or any(x.name in keep for x in o.children_recursive): return True
        return False
    riders = {carries(o) for o in [sc.camera] + [o for o in sc.objects if rig_lights and o.name not in keep and (o.get('studio') or not own(o)) and (o.type == 'LIGHT' or o.get('studio') or o.name.split('.')[0] == 'sweep')]}
    for o in riders: at = o.matrix_world.copy(); o.parent = e; o.parent_type = 'OBJECT'; o.matrix_parent_inverse = e.matrix_world.inverted(); o.matrix_world = at
    sc.frame_start, sc.frame_end = 1, frames
    for f, a in ((1, 0.0), (frames + 1, -2 * math.pi)): e.rotation_euler.z = a; e.keyframe_insert('rotation_euler', index=2, frame=f)
    act = e.animation_data.action
    for bag in act.layers[0].strips[0].channelbags:
        for cu in bag.fcurves:
            for k in cu.keyframe_points: k.interpolation = 'LINEAR'
    sc.frame_set(1); return e


def sweep(objs=None, color='#e6ddd0', rough=0.9, scale=9.0):
    """A studio backdrop: a floor that curves up into a wall, so there is no horizon line."""
    c, r = bounds(objs); P = points(objs); z = min(p.z for p in P)
    w, y0, y1, R = r * scale, c.y - r * scale, c.y + r * 3.2, r * 1.6
    prof = [(y0, 0), (y1 - R, 0)] + [(y1 - R + R * math.sin(t * math.pi / 40), R - R * math.cos(t * math.pi / 40)) for t in range(1, 21)] + [(y1, r * scale)]
    v = [(c.x + sx * w, y, z + h) for y, h in prof for sx in (-1, 1)]
    me = bpy.data.meshes.new('sweep'); me.from_pydata(v, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new('sweep', me); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new('sweep')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*_lin(color), 1); b.inputs['Roughness'].default_value = rough
    me.materials.append(m)
    return o


# ------------------------------------------------------------------ rendering
def eevee():
    """The name of the Eevee engine: 'BLENDER_EEVEE' on Blender 5 (it was 'BLENDER_EEVEE_NEXT' on 4.2 to 4.5, which older scripts still write)."""
    return 'BLENDER_EEVEE'


def gpu():
    """Turn on the best GPU backend this computer has for Cycles. Returns its name, or None when there is only the processor."""
    try: prefs = bpy.context.preferences.addons['cycles'].preferences
    except (KeyError, AttributeError): return None
    for kind in ('OPTIX', 'METAL', 'CUDA', 'HIP', 'ONEAPI'):
        try: prefs.compute_device_type = kind
        except TypeError: continue
        prefs.get_devices_for_type(kind) if hasattr(prefs, 'get_devices_for_type') else prefs.get_devices()
        dev = [d for d in prefs.devices if d.type == kind]
        if dev:
            for d in prefs.devices: d.use = d.type == kind
            return kind
    return None


QUALITY = {'draft': (24, 0.1, 50), 'preview': (64, 0.05, 60), 'final': (256, 0.015, 100), 'hero': (1024, 0.006, 100)}


def shaders(m):
    """The shaders that reach the output of a material, through mixes, reroutes and node groups: [(node, alone, value)]. alone: nothing is mixed with it.
    value('Alpha') gives what that input is set to (from outside the group too), or None when a picture or a pattern decides."""
    found = []; seen = set()
    def source(sock, path):
        """What feeds an input: (output socket, path), through reroutes and in and out of groups, or (None, the input itself) when it is a plain number."""
        while sock.is_linked and sock.links and not sock.links[0].is_muted:
            l = sock.links[0]; n = l.from_node
            if n.type == 'REROUTE': sock = n.inputs[0]
            elif n.type == 'GROUP' and n.node_tree:
                end = next((x for x in n.node_tree.nodes if x.type == 'GROUP_OUTPUT' and x.is_active_output), None); inside = end and next((i for i in end.inputs if i.identifier == l.from_socket.identifier), None)
                if not inside: return l.from_socket, path
                sock, path = inside, path + (n,)
            elif n.type == 'GROUP_INPUT' and path:
                outer = next((i for i in path[-1].inputs if i.identifier == l.from_socket.identifier), None)
                if not outer: return l.from_socket, path
                sock, path = outer, path[:-1]
            else: return l.from_socket, path
        return None, sock
    def walk(sock, path, alone):
        out, path = source(sock, path)
        if out is None: return
        n = out.node; key = (n.as_pointer(), tuple(p.as_pointer() for p in path), alone)
        if key in seen: return
        seen.add(key)
        if n.type in ('MIX_SHADER', 'ADD_SHADER'):
            for i in n.inputs:
                if i.type == 'SHADER': walk(i, path, False)
            return
        def value(name):
            i = n.inputs.get(name)
            if i is None: return None
            o, end = source(i, path)
            if o is None: return end.default_value
            return o.default_value if o.node.type in ('VALUE', 'RGB') else None
        found.append((n, alone, value))
    if m and m.node_tree:
        ends = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL']; end = next((n for n in ends if n.is_active_output), ends[0] if ends else None)
        if end: walk(end.inputs['Surface'], (), True)
    return found


def see_through(sure=False):
    """The names of the objects with a material that lets light straight through (alpha cards: leaves, hair, fences), those in collection instances and geometry nodes included.
    sure=True: only those that are mostly clear all over. Where a picture sets the alpha, how much is clear is not known."""
    def alpha(m):
        """0 for a solid material, 1 when a picture or a mix decides, 2 when it is clear."""
        most = 0
        for n, alone, value in shaders(m):
            if n.type == 'BSDF_TRANSPARENT': most = max(most, 2 if alone else 1)
            elif n.type == 'BSDF_PRINCIPLED': a = value('Alpha'); most = max(most, 1 if a is None else 2 if a < .5 and alone else a < 1)
        return most
    on = shown(); found = {}; least = 2 if sure else 1; known = {}
    def look(o, name):
        if name in found or o.get('through'): return
        for s in o.material_slots:
            m = s.material
            if m and known.setdefault(m.name, alpha(m)) >= least: found[name] = 1; return
        for m in getattr(o.data, 'materials', None) or ():               # what geometry nodes put on
            if m and known.setdefault(m.name, alpha(m)) >= least: found[name] = 1; return
    for o in bpy.context.scene.objects:
        if o.name in on: look(o, o.name)
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        if i.is_instance or i.object.original.name in on: look(i.object, i.object.original.name)
    return list(found)


def settings(quality='preview', engine='CYCLES', transparent=False, look='AgX', contrast='Medium High Contrast', exposure=0.0, animation=False):
    """look 'AgX' for realistic light (bright areas roll off to white like film), 'Standard' for flat, cel and pixel-exact colours.
    animation=True gives every frame the same number of samples: a noise limit stops each pixel at another point from frame to frame."""
    sc = bpy.context.scene
    samples, noise, pct = QUALITY[quality]
    sc.render.resolution_percentage = pct
    sc.render.film_transparent = transparent
    if engine == 'CYCLES':
        sc.render.engine = 'CYCLES'; cy = sc.cycles
        cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = samples, not animation, noise; cy.use_animated_seed = animation
        cy.use_denoising = True
        try: cy.denoiser = 'OPENIMAGEDENOISE'
        except TypeError: pass
        cy.sample_clamp_indirect, cy.blur_glossy = 6.0, 0.5              # fewer fireflies
        cards = see_through(); cy.max_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 10, 10, max(old := cy.transparent_max_bounces, 64 if cards else 16)          # a higher number that you set stays
        if cards and old < 64: print(f'settings: transparent bounces raised to 64 for {len(cards)} object{"s" * (len(cards) > 1)} with alpha ({", ".join(cards[:3])}{" ..." * (len(cards) > 3)}): with fewer, stacked leaves and hair cards render black')
        cy.device = 'GPU' if gpu() else 'CPU'
    else:
        sc.render.engine = eevee(); ev = sc.eevee
        ev.taa_render_samples = {'draft': 16, 'preview': 32, 'final': 128, 'hero': 256}[quality]
        for k, v in (('light_threshold', 1e-5), ('use_raytracing', True), ('use_shadows', True), ('use_fast_gi', True)):               # the threshold as Blender sets it, 0.01, cuts off a weak fill; at 0 lamps shine through what blocks them
            if hasattr(ev, k): setattr(ev, k, v)
    v = sc.view_settings
    try: v.view_transform = look
    except TypeError: v.view_transform = 'Standard'                    # an older or cut-down colour setup
    v.exposure, v.gamma = exposure, 1.0
    v.look = 'None'
    if look == 'AgX' and contrast:
        for name in (f'AgX - {contrast}', contrast):
            try: v.look = name; break
            except TypeError: continue
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'
    sc.render.image_settings.color_depth = '16' if quality in ('final', 'hero') else '8'
    return sc


def render(path, quality='preview', size=None, percent=None, **kw):
    sc = settings(quality, **kw)
    if size: sc.render.resolution_x, sc.render.resolution_y = size
    if percent: sc.render.resolution_percentage = percent
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path
