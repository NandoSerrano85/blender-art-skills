"""Rooms and the lamps one sees in them: daylight through windows, a bulb or a screen that shows and really lights, light for one object only, flicker, dusk.

    import studio as s, rooms
    rooms.windows([pane1, pane2], [table], sun=(75, 32))      # or [((x, y, z), width, height, (nx, ny, nz)), ...]
    rooms.practical(bulb, 'bulb', [table])                    # it glows, and a lamp in it does the lighting
    rooms.only(key, [vase]);  rooms.flicker(flame_lamp, 'candle', 96)
    rooms.dusk(house, 240, lamps=[...])                       # outdoors, from low sun to night, the lamps come on
"""
import math, random
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'rooms.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
import studio

# what the camera sees of it (above 8 any colour burns out to white in AgX), its colour, and how strong its light is beside a key of 1
KINDS = {'candle': (4.0, '#ff9d3f', .5), 'fire': (3.0, '#ff8a2e', 1.0), 'bulb': (3.0, '#ffc88a', 1.0), 'tube': (3.0, '#eef4ff', 1.0), 'screen': (1.2, '#bcd4ff', .5), 'neon': (2.5, '#ff2f6e', .5)}
WARD = 7.5 / math.pi            # watts per square metre that studio.area gives at strength 1


def _box(o):
    """(centre, the three half axes in the world, longest first) of an object."""
    m = o.matrix_world; C = [Vector(c) for c in o.bound_box]; lo, hi = C[0], C[6]
    return m @ ((lo + hi) / 2), sorted((m.to_3x3() @ Vector([(hi[i] - lo[i]) / 2 if i == k else 0 for i in range(3)]) for k in range(3)), key=lambda a: -a.length)


def windows(openings, objs=None, strength=1.0, sun=None, color='#dbe8ff', outside=2.0, view='#cfe0f5'):
    """Light a room through its windows and doorways. openings: the panes, as objects (flat ones: a sheet of glass, a plane), or (centre, width, height, direction into the room). objs: what
    the room is lit for; strength 1 brings the light of all the openings together there to that of a normal key, and what the walls send back comes on top. sun: (azimuth, elevation) lets the sun in as well.
    outside: how many stops the view through the window is brighter than a white card in the room: 1 to 3 looks right, a real one is 4 to 6 and burns out. view: its colour; for a picture call studio.sky_override
    after this. A soft lamp stands in each opening, which gives half the noise of light from the sky, and works in Eevee, where the sky does not light a room as it should. Returns the lamps."""
    if not openings: raise ValueError('windows: no openings. Pass the panes, or (centre, width, height, direction into the room) for each')
    bpy.context.view_layer.update(); c, r = studio.bounds(objs); holes = []
    for x in openings:
        if isinstance(x, bpy.types.Object):
            at, (a, b, n) = _box(x); w, h, thin = a.length * 2, b.length * 2, n.length
            if thin > .4 * b.length: raise ValueError(f'windows: {x.name} is a block, {w:.2g} by {h:.2g} by {2 * thin:.2g} m, and not a flat pane. Pass the pane, or (centre, width, height, direction into the room)')
            n = a.cross(b).normalized(); n = n if n.dot(c - at) > 0 else -n; up = a.normalized(); x.visible_shadow = False; at = at + n * thin           # the pane would stop the sun in Eevee, and half of it in Cycles
        else: at, w, h, n = Vector(x[0]), x[1], x[2], Vector(x[3]).normalized(); up = None
        holes.append((at, w, h, n, up))
    if sun and not any(studio.direction(*sun).dot(n) < 0 for *_, n, _ in holes): raise ValueError(f'windows: a sun at azimuth {sun[0]:g} shines on the outside of no window. The openings face azimuth ' + ', '.join(f'{math.degrees(math.atan2(-n.x, n.y)):.0f}' for *_, n, _ in holes))
    give = [w * h * max((c - at).normalized().dot(n), .05) / max((c - at).length_squared, w * h / 2) for at, w, h, n, _ in holes]; shine = WARD * strength / sum(give); studio.clear(); made = []          # radiance of the openings
    for i, (at, w, h, n, up) in enumerate(holes):
        L = bpy.data.lights.new('window', 'AREA'); L.shape, L.size, L.size_y = 'RECTANGLE', w * .96, h * .96; L.energy, L.color = shine * math.pi * w * h, studio._lin(color); o = bpy.data.objects.new('window', L); o['studio'] = 1; bpy.context.scene.collection.objects.link(o)
        o.rotation_euler = _facing(n, up); o.location = at + n * max(min(w, h) * .01, .002); o.visible_camera = False; made.append(o)
    studio.world(view, view, view, 0.0); studio.sky_override(view, WARD / math.pi * strength * 2 ** outside); bpy.context.scene.cycles.diffuse_bounces = max(bpy.context.scene.cycles.diffuse_bounces, 8)          # at 4 a corner far from the window is 8 % too dark
    if sun: made.append(studio.sun(*sun, 8.0 * strength, '#ffe2b8', .6))
    bpy.context.view_layer.update(); return made


def _facing(n, long=None):
    """The turn of an area lamp that shines along n, its X along long (level when not given)."""
    from mathutils import Matrix
    z = -n.normalized(); x = long.normalized() if long else (Vector((0, 0, 1)).cross(z) if abs(z.z) < .99 else Vector((1, 0, 0))).normalized(); y = z.cross(x); return Matrix((x, y, z)).transposed().to_euler()


def _glow(o, color, shown, picture):
    """Make an object glow. A picture that its material shows as its colour glows as it is."""
    for i in range(max(len(o.material_slots), 1)):
        m = o.material_slots[i].material if o.material_slots else None
        if m and not m.get('practical'): m = m.copy()                     # another object with this material does not light up
        m = m or bpy.data.materials.new(f'{o.name} lit'); m['practical'] = 1; nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not b:
            nt.nodes.clear(); b, out = nt.nodes.new('ShaderNodeBsdfPrincipled'), nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(b.outputs[0], out.inputs[0])
        src = b.inputs['Base Color'].links[0].from_socket if picture and b.inputs['Base Color'].links else None
        for l in list(b.inputs['Emission Color'].links): nt.links.remove(l)
        if src: nt.links.new(src, b.inputs['Emission Color'])
        b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = shown
        if not src: b.inputs['Base Color'].default_value = (0, 0, 0, 1)
        if o.material_slots: o.material_slots[i].material = m
        else: o.data.materials.append(m)


def practical(obj, kind='bulb', objs=None, strength=1.0, color=None, shown=None, reach=None, shade=None, facing=None):
    """A lamp that is seen in the picture and lights it too: kind is bulb, candle, fire, tube, neon or screen. obj: the mesh that glows (the bulb, the flame, the pane of the screen, the neon pipe).
    Something that glows just enough to keep its colour gives a fiftieth of the light a scene needs, and in Eevee none; so the mesh is for the eye and a lamp in it does the work, which the mesh does not stop.
    strength 1 lights objs, or what is reach metres away, like a normal key. shown: how bright it looks itself: 1 to 4 keeps the colour, over 8 is flat white. shade: a lampshade, which
    glows dimly and stops the light, so that it goes up and down. facing: the way a screen looks, when it is not toward objs. Survives a new light set-up; calling it again replaces it. Returns the lamps."""
    if kind not in KINDS: raise ValueError(f'practical: no kind "{kind}". There are: {", ".join(KINDS)}')
    if obj.type != 'MESH': raise ValueError(f'practical: {obj.name} is a {obj.type.lower()}. Turn it into a mesh first (Object, Convert)')
    if objs is None and not reach: raise ValueError('practical: for whom? Pass the objects it should light, or reach= in metres')
    see, tint, much = KINDS[kind]; see = see if shown is None else shown; col = studio._lin(color or tint); sc = bpy.context.scene; bpy.context.view_layer.update()
    studio._drop([o for o in sc.objects if o.get('practical') == obj.name]); _glow(obj, col, see, kind == 'screen' and not color); mid, (a, b, n) = _box(obj)
    goal = studio.bounds(objs)[0] if objs else None; away = reach or max((goal - mid).length, a.length * 1.5, 1e-3); made = []; E = WARD * strength * much
    def lamp(type_, at, watts):
        L = bpy.data.lights.new(f'{obj.name} light', type_); L.energy, L.color = watts, col; o = bpy.data.objects.new(f'{obj.name} light', L); o['practical'] = obj.name; sc.collection.objects.link(o); o.location = at; o.visible_camera = o.visible_glossy = False; made.append(o); return o
    if kind == 'screen':
        n = a.cross(b).normalized(); to = Vector(facing) if facing else (goal - mid if goal else -Vector((0, 1, 0))); n = n if n.dot(to) >= 0 else -n; cos = max(n.dot(to.normalized()), .2) if to.length else 1
        o = lamp('AREA', mid + n * (b.length * .02 + abs(n.dot(_box(obj)[1][2])) + 1e-4), E * math.pi * away ** 2 / cos); o.data.shape, o.data.size, o.data.size_y = 'RECTANGLE', a.length * 2, b.length * 2; o.rotation_euler = _facing(n, a)
    else:
        spots = _along(obj, 1 if a.length < 3 * b.length and kind not in ('neon', 'tube') else 8); R = max(n.length, 1e-4)
        for p in spots: lamp('POINT', p, E * 4 * math.pi * away ** 2 / len(spots)).data.shadow_soft_size = R if len(spots) > 1 else max(b.length, 1e-4)
    obj.visible_diffuse = False                                            # its own light would come on top, as noise
    for o in made: past(o, [obj])
    if shade: _glow(shade, col, see * .25, False); shade.visible_diffuse = False
    bpy.context.view_layer.update(); return made


def _along(obj, n):
    """n points spread over a mesh, each the middle of what lies nearest to it: where the lamps in a bent neon pipe belong."""
    import numpy as np
    P = np.array(studio.surface([obj])); lo, hi = P.min(0), P.max(0)
    if n == 1: return [Vector((lo + hi) / 2)]
    C = [P[0]]
    while len(C) < n: C.append(P[np.min([((P - c) ** 2).sum(1) for c in C], 0).argmax()])
    for _ in range(12): near = np.argmin([((P - c) ** 2).sum(1) for c in C], 0); C = [P[near == i].mean(0) if (near == i).any() else C[i] for i in range(n)]
    return [Vector(c) for c in C]


def _link(lamp, objs, which, state, name):
    at = lamp.light_linking; c = getattr(at, which)
    if c is None: c = bpy.data.collections.new(f'{name} {lamp.name}'); setattr(at, which, c)
    for o in objs:
        if o.name not in c.objects: c.objects.link(o)
        next(l for x, l in zip(c.objects, c.collection_objects) if x == o).light_linking.link_state = state
    bpy.context.view_layer.update(); return lamp


def only(lamp, objs):
    """This lamp lights these objects and nothing else, in Cycles and in Eevee. What stands in between still throws its shadow on them. For a glint on one thing, or a key that must not touch the wall."""
    return _link(lamp, objs, 'receiver_collection', 'INCLUDE', 'lit by')


def spare(lamp, objs):
    """This lamp lights everything but these objects."""
    return _link(lamp, objs, 'receiver_collection', 'EXCLUDE', 'lit by')


def past(lamp, objs):
    """These objects throw no shadow in the light of this lamp: a bulb round it, a card, a wall that the camera looks through."""
    return _link(lamp, objs, 'blocker_collection', 'EXCLUDE', 'shines past')


FLICKER = {'candle': (.12, .25), 'fire': (.30, .45), 'neon': (.03, .9)}           # how far it wavers, and how deep it dips now and then


def flicker(lamps, kind='candle', frames=96, start=1, amount=1.0, seed=1):
    """Let lamps waver: candle (slow, with a dip now and then), fire (stronger, faster), neon (steady, and out for a moment now and then). It ends as it began, for a loop of so many frames. Pass the lamps
    that practical() gave: what glows wavers with them. No kind goes dark more than twice in a second: over three such flashes can set off a seizure, and shot_check.check reports them."""
    if kind not in FLICKER: raise ValueError(f'flicker: no kind "{kind}". There are: {", ".join(FLICKER)}')
    lamps = [lamps] if isinstance(lamps, bpy.types.Object) else list(lamps); rnd = random.Random(seed); sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; secs = frames / fps; far, deep = FLICKER[kind]
    if not lamps or any(o.type != 'LIGHT' for o in lamps): raise ValueError('flicker: pass lamps, such as those that practical() returns')
    top = {'candle': 5, 'fire': 7, 'neon': 1}[kind]; waves = [(k, rnd.random() * 2 * math.pi, 1 / math.sqrt(k)) for k in sorted({max(1, round(secs * f * (.8 + .4 * rnd.random()))) for f in (.4, .7, 1.1, 1.9, 3.1, top)})]; whole = math.sqrt(sum(w * w for *_, w in waves) / 2)          # whole turns only, so that the end meets the start
    dips = []; t = rnd.uniform(.2, .8)
    while t < secs - .35: dips.append((t, rnd.uniform(.6, 1) * deep, rnd.uniform(.05, .12) if kind == 'neon' else rnd.uniform(.12, .25))); t += rnd.uniform(.6, 2.2)
    def level(f):
        s = (f / frames % 1) * secs; v = 1 + far * sum(w * math.sin(2 * math.pi * k * s / secs + p) for k, p, w in waves) / whole * .7
        for at, d, w in dips: v *= 1 - d * (1.0 if kind == 'neon' and abs(s - at) < w else 0.0 if kind == 'neon' else math.exp(-((s - at) / w) ** 2))
        return max(1 + (v - 1) * amount, .02)
    glows = {o.get('practical') for o in lamps} - {None}; keys = [(o.data, 'energy', o.data.energy) for o in lamps]
    for name in glows:
        g = sc.objects.get(name)
        for m in {s.material for s in g.material_slots} if g else (): keys += [(n.inputs['Emission Strength'], 'default_value', n.inputs['Emission Strength'].default_value) for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    for f in range(0, frames + 1):
        for thing, path, full in keys: setattr(thing, path, full * level(f)); thing.keyframe_insert(path, frame=start + f)
    sc.frame_set(sc.frame_current); return lamps


def curves(datablock):
    """The animation curves of a datablock, wherever Blender 5 keeps them (layers, strips, slots)."""
    a = datablock.animation_data
    if not a or not a.action: return []
    return [c for l in a.action.layers for s in l.strips for bag in s.channelbags if bag.slot == a.action_slot for c in bag.fcurves]


def dusk(objs=None, frames=240, start=1, high=8.0, low=-6.0, azimuth=-50, lamps=(), steps=9, **sky):
    """From day to night outdoors: the sun of studio.daylight sinks from high to low degrees, the light on everything falls and turns with it, and the lamps (of practical(), say) come on one after another while it stands
    between 1 and 4 degrees under the horizon, when street lamps do. sky: haze, ozone and the rest of studio.daylight. Run it backwards for a morning: high=-6, low=8. Returns the sun."""
    top = max(high, low)
    if min(high, low) < -6 or top <= 0: raise ValueError('dusk: one end must have the sun over the horizon and neither may be under -6 degrees, where daylight ends')
    if frames < 2 or steps < 3: raise ValueError('dusk: it needs at least 2 frames and 3 steps')
    sc = bpy.context.scene; at = sorted({high + (low - high) * i / (steps - 1) for i in range(steps)} | ({0.0} if min(high, low) < 0 else set()), reverse=high > low); seen = []
    for e in at: d = studio.daylight(objs, elevation=e, azimuth=azimuth, **sky); seen.append((e, d['strength'], d['sun'].data.energy if d['sun'] else 0.0, tuple(d['sun'].data.color) if d['sun'] else None))
    sun = studio.daylight(objs, elevation=top, azimuth=azimuth, **sky)['sun']; nt = sc.world.node_tree; tex, bg = [next(n for n in nt.nodes if n.type == k) for k in ('TEX_SKY', 'BACKGROUND')]; sun.rotation_mode = 'QUATERNION'
    red = min((x for x in seen if x[3]), key=lambda x: x[0])[3]
    for e, k, watts, col in seen:
        f = start + frames * (e - high) / (low - high); tex.sun_elevation = math.radians(e); bg.inputs[1].default_value = k; sun.data.energy, sun.data.color = watts, col or red; sun.rotation_quaternion = (-studio.direction(azimuth, e)).to_track_quat('-Z', 'Y')
        for thing, path in ((tex, 'sun_elevation'), (bg.inputs[1], 'default_value'), (sun.data, 'energy'), (sun.data, 'color'), (sun, 'rotation_quaternion')): thing.keyframe_insert(path, frame=f)
    for i, o in enumerate(lamps):
        on = -1 - 3 * (i + .5) / len(lamps); f = start + frames * (on - high) / (low - high); way = 1 if high > low else -1
        if not min(high, low) < on: continue
        glows = [(n.inputs['Emission Strength'], 'default_value') for s in (sc.objects[o['practical']].material_slots if o.get('practical') in sc.objects else ()) for n in s.material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
        for thing, path in [(o.data, 'energy')] + glows:
            full = getattr(thing, path)
            for g, v in ((f - way, 0.0), (f + way, full)): setattr(thing, path, v); thing.keyframe_insert(path, frame=g)
    for block in (nt, sun.data, sun):
        for c in curves(block):
            for k in c.keyframe_points: k.interpolation = 'LINEAR'
    sc.frame_start, sc.frame_end = start, start + frames; sc.frame_set(start); return sun
