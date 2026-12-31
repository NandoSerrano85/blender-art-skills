"""Rooms and the lamps one sees in them: daylight through windows, a bulb or a screen that shows and really lights, light for one object only, flicker, dusk.

    import studio as s, rooms
    rooms.windows([pane1, pane2], [table], sun=(75, 32))      # or [((x, y, z), width, height, (nx, ny, nz)), ...]
    rooms.practical(bulb, 'bulb', [table])                    # it glows, and a lamp in it does the lighting
    rooms.only(key, [vase]);  rooms.flicker(flame_lamp, 'candle', 96)
    rooms.dusk(house, 240, lamps=[...])                       # outdoors, from low sun to night, the lamps come on
"""
import json, math, random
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


def _pane(o):
    """The same for something flat, read from its faces and not from its axes: it may have been turned and the turn applied."""
    import numpy as np
    from mathutils.geometry import box_fit_2d
    P, T = studio._mesh(o); A = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); size = np.linalg.norm(A, axis=1); D = A / np.maximum(size, 1e-12)[:, None]; first = D[size.argmax()]
    n = max((D[i] for i in np.argsort(-size)[:12]), key=lambda d: size[np.abs(D @ d) > .999].sum()) if len(T) else first; n = Vector(n).normalized(); x = n.orthogonal().normalized(); y = n.cross(x)
    flat = np.stack([P @ np.array(x), P @ np.array(y)], 1); turn = box_fit_2d([Vector(p) for p in flat.tolist()]); axes = [(x * math.cos(turn) - y * math.sin(turn)), (x * math.sin(turn) + y * math.cos(turn)), n]; lo = [float((P @ np.array(a)).min()) for a in axes]; hi = [float((P @ np.array(a)).max()) for a in axes]
    half = [a * ((h - l) / 2) for a, l, h in zip(axes, lo, hi)]; return sum((a * ((l + h) / 2) for a, l, h in zip(axes, lo, hi)), Vector()), sorted(half[:2], key=lambda a: -a.length) + [half[2]]


def windows(openings, objs=None, strength=1.0, sun=None, color='#dbe8ff', outside=2.0, view='#cfe0f5'):
    """Light a room through its windows and doorways. openings: the panes, as objects (flat ones: a sheet of glass, a plane), or (centre, width, height, direction into the room). objs: what
    the room is lit for; strength 1 brings the light of all the openings together there to that of a normal key, and what the walls send back comes on top. sun: (azimuth, elevation) lets the sun in as well.
    outside: how many stops the view through the window is brighter than a white card in the room: 1 to 3 looks right, a real one is 4 to 6 and burns out. view: its colour; for a picture call studio.sky_override
    after this. A soft lamp stands in each opening, which gives a sixth of the noise of light from the sky, and works in Eevee, where the sky does not light a room as it should. Returns the lamps."""
    if not openings: raise ValueError('windows: no openings. Pass the panes, or (centre, width, height, direction into the room) for each')
    bpy.context.view_layer.update(); c, r = studio.bounds(objs); holes = []
    for x in openings:
        if isinstance(x, bpy.types.Object):
            at, (a, b, n) = _pane(x); w, h, thin = a.length * 2, b.length * 2, n.length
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
    """Make an object glow, this one only: neither what shares its mesh nor what shares its material. A picture that its material shows as its colour glows as it is."""
    import numpy as np
    if not o.material_slots: o.data.materials.append(None)
    i = 0
    if len(o.material_slots) > 1:
        lit = [k for k, x in enumerate(o.material_slots) if x.material and any(n.type == 'EMISSION' or n.type == 'BSDF_PRINCIPLED' and (value('Emission Strength') or 0) > 0 for n, _, value in studio.shaders(x.material))]
        n = len(o.data.polygons); A, M = np.zeros(n, np.float32), np.zeros(n, np.int32); o.data.polygons.foreach_get('area', A); o.data.polygons.foreach_get('material_index', M); i = lit[0] if len(lit) == 1 else int(np.bincount(M, A, len(o.material_slots)).argmax())
    slot = o.material_slots[i]; m = slot.material
    if not m or m.get('practical') != o.name: m = m.copy() if m else bpy.data.materials.new(f'{o.name} lit')
    m['practical'] = o.name; m.pop("full", None); nt = m.node_tree; nt.animation_data_clear(); b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not b:
        nt.nodes.clear(); b, out = nt.nodes.new('ShaderNodeBsdfPrincipled'), nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(b.outputs[0], out.inputs[0])
    src = b.inputs['Base Color'].links[0].from_socket if picture and b.inputs['Base Color'].links else None
    for l in list(b.inputs['Emission Color'].links): nt.links.remove(l)
    if src: nt.links.new(src, b.inputs['Emission Color'])
    b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = shown
    if not src: b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    slot.link = 'OBJECT'; slot.material = m


def practical(obj, kind='bulb', objs=None, strength=1.0, color=None, shown=None, reach=None, shade=None, facing=None):
    """A lamp that is seen in the picture and lights it too: kind is bulb, candle, fire, tube, neon or screen. obj: the mesh that glows (the bulb, the flame, the pane of the screen, the neon pipe).
    Something that glows just enough to keep its colour gives a fiftieth of the light a scene needs, and in Eevee none; so the mesh is for the eye and a lamp in it does the work, which the mesh does not stop.
    strength 1 lights objs, or what is reach metres away, like a normal key. shown: how bright it looks itself: 1 to 4 keeps the colour, over 8 is flat white. shade: a lampshade, which
    glows dimly and stops the light, so that it goes up and down (a closed globe lets it out all round). Of several materials the one with the largest surface glows, or the one that glows already. facing: the way a screen looks, when it is not toward objs. The lamp hangs on the mesh and moves with it. Survives a new light set-up; calling it again replaces it. Returns the lamps."""
    if kind not in KINDS: raise ValueError(f'practical: no kind "{kind}". There are: {", ".join(KINDS)}')
    if obj.type != 'MESH': raise ValueError(f'practical: {obj.name} is a {obj.type.lower()}. Turn it into a mesh first (Object, Convert)')
    if objs is None and not reach: raise ValueError('practical: for whom? Pass the objects it should light, or reach= in metres')
    see, tint, much = KINDS[kind]; see = see if shown is None else shown; col = studio._lin(color or tint); sc = bpy.context.scene; bpy.context.view_layer.update()
    studio._drop([o for o in obj.children if o.get('practical')]); _glow(obj, col, see, kind == 'screen' and not color); mid, (a, b, n) = _pane(obj) if kind == 'screen' else _box(obj)
    goal = studio.bounds(objs)[0] if objs else None; away = reach or max((goal - mid).length, a.length * 1.5, 1e-3); made = []; E = WARD * strength * much
    def lamp(type_, at, watts):
        L = bpy.data.lights.new(f'{obj.name} light', type_); L.energy, L.color = watts, col; o = bpy.data.objects.new(f'{obj.name} light', L); o['practical'] = obj.name; sc.collection.objects.link(o); o.parent = obj; o.matrix_parent_inverse = obj.matrix_world.inverted(); o.location = at; o.visible_camera = o.visible_glossy = False; made.append(o); return o
    if kind == 'screen':
        thin = n.length; n = a.cross(b).normalized(); to = Vector(facing) if facing else (goal - mid if goal else -Vector((0, 1, 0))); n = n if n.dot(to) >= 0 else -n; cos = max(n.dot(to.normalized()), .2) if to.length else 1
        o = lamp('AREA', mid + n * (b.length * .02 + thin + 1e-4), E * math.pi * away ** 2 / cos); o.data.shape, o.data.size, o.data.size_y = 'RECTANGLE', a.length * 2, b.length * 2; o.rotation_euler = _facing(n, a)
    else:
        spots = _along(obj, 1 if a.length < 3 * b.length and kind not in ('neon', 'tube') else 8); R = max(n.length, 1e-4)
        for p in spots: lamp('POINT', p, E * 4 * math.pi * away ** 2 / len(spots)).data.shadow_soft_size = R if len(spots) > 1 else max(b.length, 1e-4)
    obj.visible_diffuse = False                                            # its own light would come on top, as noise
    for o in made: past(o, [obj])
    if shade:
        _glow(shade, col, see * .25, False); shade.visible_diffuse = False; bpy.context.view_layer.update(); import shot_check; shot_check._look()
        if any(shot_check._shut_in(o, [mid + Vector((0, 0, 1e4))]) == shade.name for o in made): [past(o, [shade]) for o in made]          # a closed globe of paper or milk glass lets its light out all round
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


def _link(lamp, objs, which, state, name, new=False):
    """A collection of this lamp's own: one that it shares with another lamp (a copy shares it) is copied first."""
    at = lamp.light_linking; old = getattr(at, which); mine = f'{name} {lamp.name}'
    keep = {} if new or not old else {o: l.light_linking.link_state for o, l in zip(old.objects, old.collection_objects)}
    if new or not old or old.get('for') != lamp.name:
        c = bpy.data.collections.new(mine); c['for'] = lamp.name; setattr(at, which, c)
        for sub in (old.children if old and not new else ()): c.children.link(sub)
    c = getattr(at, which); keep.update({o: state for o in objs})
    for o, s in keep.items():
        if o.name not in c.objects: c.objects.link(o)
        next(l for x, l in zip(c.objects, c.collection_objects) if x == o).light_linking.link_state = s
    bpy.context.view_layer.update(); return lamp


def only(lamp, objs):
    """This lamp lights these objects and nothing else, in Cycles and in Eevee. What stands in between still throws its shadow on them. For a glint on one thing, or a key that must not touch the wall. A second call replaces the first."""
    return _link(lamp, objs, 'receiver_collection', 'INCLUDE', 'lit by', True)


def spare(lamp, objs):
    """This lamp lights everything but these objects."""
    return _link(lamp, objs, 'receiver_collection', 'EXCLUDE', 'lit by')


def past(lamp, objs):
    """These objects throw no shadow in the light of this lamp: a bulb round it, a card, a wall that the camera looks through."""
    return _link(lamp, objs, 'blocker_collection', 'EXCLUDE', 'shines past')


FLICKER = {'candle': (.12, .25), 'fire': (.30, .45), 'neon': (.03, .9)}           # how far it wavers, and how deep it dips now and then


def flicker(lamps, kind='candle', frames=96, start=1, amount=1.0, seed=1):
    """Let lamps waver: candle (slow, with a dip now and then), fire (stronger, faster), neon (steady, and out for a moment now and then). It ends as it began, for a loop of so many frames. Pass the lamps
    that practical() gave: what glows wavers with them. After dusk(), or before it, a lamp both waits for the evening and wavers. A second call replaces the first. No kind goes dark more than twice in a second:
    over three such flashes can set off a seizure, and shot_check.check reports them."""
    if kind not in FLICKER: raise ValueError(f'flicker: no kind "{kind}". There are: {", ".join(FLICKER)}')
    lamps = [lamps] if isinstance(lamps, bpy.types.Object) else list(lamps)
    if not lamps or any(o.type != 'LIGHT' for o in lamps): raise ValueError('flicker: pass lamps, such as those that practical() returns')
    if frames < 2: raise ValueError('flicker: a loop needs at least 2 frames')
    for o in lamps: _remember(o); o.data['flicker'] = json.dumps([kind, frames, start, amount, seed])
    _play(lamps); return lamps


def _wave(kind, frames, start, amount, seed):
    """How bright a wavering lamp is at a frame, 1 in the mean."""
    sc = bpy.context.scene; rnd = random.Random(seed); secs = frames * sc.render.fps_base / sc.render.fps; far, deep = FLICKER[kind]
    top = {'candle': 5, 'fire': 7, 'neon': 1}[kind]; waves = [(k, rnd.random() * 2 * math.pi, 1 / math.sqrt(k)) for k in sorted({max(1, round(secs * f * (.8 + .4 * rnd.random()))) for f in (.4, .7, 1.1, 1.9, 3.1, top)})]; whole = math.sqrt(sum(w * w for *_, w in waves) / 2)          # whole turns only, so that the end meets the start
    dips = []; t = rnd.uniform(.2, .8)
    while t < secs - .35: dips.append((t, rnd.uniform(.6, 1) * deep, rnd.uniform(.05, .12) if kind == 'neon' else rnd.uniform(.12, .25))); t += rnd.uniform(.6, 2.2)
    def level(f):
        s = ((f - start) / frames % 1) * secs; v = 1 + far * sum(w * math.sin(2 * math.pi * k * s / secs + p) for k, p, w in waves) / whole * .7
        for at, d, w in dips: v *= 1 - d * (1.0 if kind == 'neon' and abs(s - at) < w else 0.0 if kind == 'neon' else math.exp(-((s - at) / w) ** 2))
        return max(1 + (v - 1) * amount, .02)
    return level


def _strengths(o):
    """What shines with a lamp: [(its datablock, the thing that holds the strength, the name of it)], the glow of its practical included."""
    out = [(o.data, o.data, 'energy')]; hull = o.parent if o.get('practical') else None
    for s in hull.material_slots if hull else ():
        if s.material and s.material.get('practical') == hull.name: out += [(s.material, n.inputs['Emission Strength'], 'default_value') for n in s.material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    return out


def _remember(o):
    """Keep the full strength of a lamp, for its curves are worked out from it again and again; what someone has set since then counts anew."""
    for block, thing, path in _strengths(o):
        c = next((c for c in curves(block if path == 'energy' else block.node_tree) if c.data_path.endswith(path)), None)
        if not c: block['full'] = float(getattr(thing, path)); [block.pop(k) for k in ('flicker', 'on') if k in block]
        elif 'full' not in block: block['full'] = max(k.co[1] for k in c.keyframe_points)


def _play(lamps):
    """Set the curves of lamps from what was asked of them: to waver, to come on at a frame, or both."""
    sc = bpy.context.scene; now = sc.frame_current
    for o in lamps:
        wave = json.loads(o.data['flicker']) if o.data.get('flicker') else None; on = list(o.data['on']) if o.data.get('on') else None; level = _wave(*wave) if wave else lambda f: 1.0
        gate = (lambda f: float((f - on[0]) * on[1] > 0)) if on else (lambda f: 1.0); first, last = (wave[2], wave[2] + wave[1]) if wave else (int(on[0]), int(on[0]))
        if on: first, last = min(first, sc.frame_start), max(last, sc.frame_end)
        frames = range(first, last + 1) if wave else (math.floor(on[0]) - 1, math.floor(on[0]) + 2)
        for block, thing, path in _strengths(o):
            holder = thing if path == 'energy' else thing.id_data
            for c in [c for c in curves(holder) if c.data_path.endswith(path)]: _forget(holder, c)
            for f in frames: setattr(thing, path, block['full'] * level(f) * gate(f)); thing.keyframe_insert(path, frame=f)
    sc.frame_set(now)


def _forget(holder, curve):
    for l in holder.animation_data.action.layers:
        for s in l.strips:
            for bag in s.channelbags:
                if any(c == curve for c in bag.fcurves): bag.fcurves.remove(curve); return


def curves(datablock):
    """The animation curves of a datablock, wherever Blender 5 keeps them (layers, strips, slots)."""
    a = datablock.animation_data
    if not a or not a.action: return []
    return [c for l in a.action.layers for s in l.strips for bag in s.channelbags if bag.slot == a.action_slot for c in bag.fcurves]


def dusk(objs=None, frames=240, start=1, high=8.0, low=-6.0, azimuth=-50, lamps=(), steps=9, **sky):
    """From day to night outdoors: the sun of studio.daylight sinks from high to low degrees, the light on everything falls and turns with it, and the lamps (of practical(), say) come on one after another while it stands
    between 1 and 4 degrees under the horizon, when street lamps do, or toward the end when it does not get that low. Fog and mist stay and darken with the sky. sky: haze, ozone and the rest of studio.daylight.
    Run it backwards for a morning: high=-6, low=8. Returns the sun."""
    top, end = max(high, low), min(high, low)
    if end < -6 or top <= 0: raise ValueError('dusk: one end must have the sun over the horizon and neither may be under -6 degrees, where daylight ends')
    if top - end < .1: raise ValueError('dusk: the sun does not move. high is where it begins and low where it ends, in degrees')
    if frames < 2 or steps < 3: raise ValueError('dusk: it needs at least 2 frames and 3 steps')
    import air
    lamps = list(lamps); [_remember(o) for o in lamps]; sc = bpy.context.scene; banks = [json.loads(o['asked']) for o in sc.objects if o.get('asked')]
    if any(o.get('air') == 'beam' for o in sc.objects): print('dusk: the shafts of light go with the old sun. Call air.shafts again')
    at = sorted({high + (low - high) * i / (steps - 1) for i in range(steps)} | ({0.0} if end < 0 else set()), reverse=high > low); seen = []
    for e in at: d = studio.daylight(objs, elevation=e, azimuth=azimuth, **sky); seen.append((e, d['strength'], d['sun'].data.energy if d['sun'] else 0.0, tuple(d['sun'].data.color) if d['sun'] else None))
    sun = studio.daylight(objs, elevation=top, azimuth=azimuth, **sky)['sun']; nt = sc.world.node_tree; tex, bg = [next(n for n in nt.nodes if n.type == k) for k in ('TEX_SKY', 'BACKGROUND')]; sun.rotation_mode = 'QUATERNION'; nt.animation_data_clear()
    red = min((x for x in seen if x[3]), key=lambda x: x[0])[3]
    for e, k, watts, col in seen:
        f = start + frames * (e - high) / (low - high); tex.sun_elevation = math.radians(e); bg.inputs[1].default_value = k; sun.data.energy, sun.data.color = watts, col or red; sun.rotation_quaternion = (-studio.direction(azimuth, e)).to_track_quat('-Z', 'Y')
        for thing, path in ((tex, 'sun_elevation'), (bg.inputs[1], 'default_value'), (sun.data, 'energy'), (sun.data, 'color'), (sun, 'rotation_quaternion')): thing.keyframe_insert(path, frame=f)
    for block in (nt, sun.data, sun):
        for c in curves(block):
            for k in c.keyframe_points: k.interpolation = 'LINEAR'
    sc.frame_start, sc.frame_end = start, start + frames; last = max(-4.0, end + .02 * (top - end)); first = max(-1.0, last + .1 * (top - end)); groups = list(dict.fromkeys((o.parent or o).name if o.get('practical') else o.name for o in lamps))
    for o in lamps: i = groups.index((o.parent or o).name if o.get('practical') else o.name); on = first + (last - first) * (i + .5) / len(groups); o.data['on'] = [start + frames * (on - high) / (low - high), 1 if high > low else -1]
    _play(lamps); sc.frame_set(start)
    for name, k in banks: getattr(air, name)(**{**k, **({'objs': [sc.objects[n] for n in k['objs'] if n in sc.objects] or None} if 'objs' in k else {})})
    return sun
