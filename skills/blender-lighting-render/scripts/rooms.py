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
MARKS = 'full', 'own', 'keys', 'at', 'flicker', 'on'          # what a lamp remembers of itself for flicker and dusk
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


def windows(openings, objs=None, strength=1.0, sun=None, color='#dbe8ff', outside=None, view=None, fill=None, add=False):
    """Light a room through its windows and doorways. openings: the panes, as objects (flat ones: a sheet of glass, a plane), or (centre, width, height, direction into the room). objs: what
    the room is lit for; strength 1 brings the light of all the openings together there to that of a normal key, and what the walls send back comes on top. sun: (azimuth, elevation) lets the sun in as well.
    outside: how many stops the view through the window is brighter than a white card in the room: 1 to 3 looks right, a real one is 4 to 6 and burns out (2 when not given). view: its colour; for a picture call studio.sky_override
    after this. A soft lamp stands in each opening, which gives a sixth of the noise of light from the sky, and works in Eevee, where the sky does not light a room as it should.
    Eevee sends less light back from the walls: since Blender 5.2 a room has some two thirds of the light it has in Cycles, and less than half in the darker half of the picture: fill=.15 lifts it there. In 5.0 and 5.1 it comes close by itself: leave fill at 0, as in Cycles. fill goes with strength. A pane of clear glass is hidden from the camera, or it would show black. add=True: a second room; the light of the first stays, and so do its view and fill when they are not given anew, and there is one sun for both. Returns the lamps."""
    if not openings: raise ValueError('windows: no openings. Pass the panes, or (centre, width, height, direction into the room) for each')
    if not strength > 0: raise ValueError(f'windows: a strength of {strength:g} gives no light. 1 is that of a normal key')
    bpy.context.view_layer.update(); c, r = studio.bounds(objs); holes = []
    for x in openings:
        if isinstance(x, bpy.types.Object):
            at, (a, b, n) = _pane(x); w, h, thin = a.length * 2, b.length * 2, n.length
            if thin > .4 * b.length: raise ValueError(f'windows: {x.name} is a block, {w:.2g} by {h:.2g} by {2 * thin:.2g} m, and not a flat pane. Pass the pane, or (centre, width, height, direction into the room)')
            n = a.cross(b).normalized(); n = n if n.dot(c - at) > 0 else -n; up = a.normalized(); at = at + n * thin
        else: at, w, h, n = Vector(x[0]), x[1], x[2], Vector(x[3]).normalized(); up = None
        if n.length < .5 or min(w, h) <= 0: raise ValueError(f'windows: an opening of {w:g} by {h:g} that faces {tuple(x[3])} is none. Give a width and a height over 0 and the direction into the room')
        holes.append((at, w, h, n, up))
    if sun and not any(studio.direction(*sun).dot(n) < 0 for *_, n, _ in holes): raise ValueError(f'windows: a sun at azimuth {sun[0]:g} shines on the outside of no window. The openings face azimuth ' + ', '.join(f'{math.degrees(math.atan2(-n.x, n.y)):.0f}' for *_, n, _ in holes))
    give = [w * h * max((c - at).normalized().dot(n), .05) / max((c - at).length_squared, w * h / 2) for at, w, h, n, _ in holes]; shine = WARD * strength / sum(give); made = []          # radiance of the openings
    for x in openings:
        if isinstance(x, bpy.types.Object):
            x.visible_shadow = False                        # the pane would stop the sun in Eevee, and half of it in Cycles
            if not any(s.material for s in x.material_slots) or all(s.material and _clear(s.material) for s in x.material_slots): x.visible_camera = False           # behind it the eye would meet the dark world that lights nothing
    if not add: studio.clear()
    elif sun: studio._drop([o for o in bpy.context.scene.objects if o.get('window sun')])
    for i, (at, w, h, n, up) in enumerate(holes):
        L = bpy.data.lights.new('window', 'AREA'); L.shape, L.size, L.size_y = 'RECTANGLE', w * .96, h * .96; L.energy, L.color = shine * math.pi * w * h, studio._lin(color); o = bpy.data.objects.new('window', L); o['studio'] = 1; bpy.context.scene.collection.objects.link(o)
        o.rotation_euler = _facing(n, up); o.location = at + n * max(min(w, h) * .01, .002); o.visible_camera = False; made.append(o)
    w = bpy.context.scene.world; was = json.loads(w['room']) if add and w and w.get('room') else None
    if not was or any(x is not None for x in (view, outside, fill)):
        was = was or {'view': '#cfe0f5', 'outside': 2.0, 'fill': 0.0, 'strength': strength}; was.update({k: v for k, v in (('view', view if view is None or isinstance(view, str) else [float(x) for x in view]), ('outside', outside), ('fill', fill)) if v is not None})
        studio.world(was['view'], was['view'], was['view'], was['fill'] * was['strength']); studio.sky_override(was['view'], WARD / math.pi * was['strength'] * 2 ** was['outside']); bpy.context.scene.world['room'] = json.dumps(was)
    bpy.context.scene.cycles.diffuse_bounces = max(bpy.context.scene.cycles.diffuse_bounces, 8)          # at 4 a corner far from the window is 8 % too dark
    if sun: made.append(studio.sun(*sun, 8.0 * strength, '#ffe2b8', .6)); made[-1]['window sun'] = 1
    bpy.context.view_layer.update(); return made


def _clear(m):
    """Is a material nothing but glass to look through?"""
    got = studio.shaders(m); return bool(got) and all(n.type in ('BSDF_GLASS', 'BSDF_REFRACTION', 'BSDF_TRANSPARENT', 'BSDF_GLOSSY') or n.type == 'BSDF_PRINCIPLED' and ((value('Transmission Weight') or 0) > .5 or (1 if value('Alpha') is None else value('Alpha')) < .5) for n, _, value in got) and any(n.type != 'BSDF_GLOSSY' for n, *_ in got)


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
    if not m or m.get('practical') != o:
        was, link = m, slot.link; m = m.copy() if m else bpy.data.materials.new(f'{o.name} lit'); m['practical'], m['link'] = o, link; m.pop('was', None)
        if was: m['was'] = was
    for k in MARKS: m.pop(k, None)
    nt = m.node_tree; nt.animation_data_clear(); found = [n for n, *_ in studio.shaders(m)]; here = {n.name for n in nt.nodes}; mine = [n for n in found if n.name in here and nt.nodes[n.name] == n]          # the shaders that reach the output, those inside a node group aside
    src = next((n.inputs[k].links[0].from_socket for k in ('Base Color', 'Emission Color', 'Color') for n in mine if k in n.inputs and n.inputs[k].links), None) if picture else None
    b = found[0] if len(found) == 1 and mine == found and found[0].type == 'BSDF_PRINCIPLED' else None
    if not b:
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value = (0, 0, 0, 1); ends = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL']; end = next((n for n in ends if n.is_active_output), ends[0] if ends else None) or nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(b.outputs[0], end.inputs['Surface'])
    for n in nt.nodes: n.pop('glow', None)
    b['glow'] = 1
    for k in ('Emission Color', 'Emission Strength'):
        for l in list(b.inputs[k].links): nt.links.remove(l)
    if src: nt.links.new(src, b.inputs['Emission Color'])
    b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = shown
    if not src: b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    slot.link = 'OBJECT'; slot.material = m


def _dark(o):
    """Give an object the material back that it had before _glow."""
    for s in o.material_slots:
        m = s.material
        if not m or m.get('practical') != o: continue
        s.material = m.get('was')
        if m.get('link') == 'DATA': s.link = 'DATA'
        if not m.users: bpy.data.materials.remove(m)
    o.visible_diffuse = True


def practical(obj, kind='bulb', objs=None, strength=1.0, color=None, shown=None, reach=None, shade=None, facing=None):
    """A lamp that is seen in the picture and lights it too: kind is bulb, candle, fire, tube, neon or screen. obj: the mesh that glows (the bulb, the flame, the pane of the screen, the neon pipe).
    Something that glows just enough to keep its colour gives a fiftieth of the light a scene needs, and in Eevee none; so the mesh is for the eye and a lamp in it does the work, which the mesh does not stop.
    strength 1 lights objs, or what is reach metres away, like a normal key. shown: how bright it looks itself: 1 to 4 keeps the colour, over 8 is flat white. shade: a lampshade, which
    glows dimly and stops the light, so that it goes up and down (a closed globe lets it out all round). Of several materials the one with the largest surface glows, or the one that glows already. facing: the way a screen looks, when it is not toward objs. The lamp hangs on the mesh and moves with it. Survives a new light set-up; calling it again replaces it. Returns the lamps."""
    if kind not in KINDS: raise ValueError(f'practical: no kind "{kind}". There are: {", ".join(KINDS)}')
    if obj.type != 'MESH': raise ValueError(f'practical: {obj.name} is a {obj.type.lower()}. Turn it into a mesh first (Object, Convert)')
    if objs is None and not reach: raise ValueError('practical: for whom? Pass the objects it should light, or reach= in metres')
    objs = [objs] if isinstance(objs, bpy.types.Object) else objs
    if objs is not None and not list(objs): raise ValueError('practical: the list of objects to light is empty')
    if not strength >= 0 or reach is not None and not reach > 0 or shown is not None and not shown >= 0: raise ValueError('practical: strength and shown cannot be under 0, and reach is a distance over 0')
    see, tint, much = KINDS[kind]; see = see if shown is None else shown; col = studio._lin(color or tint); sc = bpy.context.scene; bpy.context.view_layer.update()
    studio._drop([o for o in obj.children if o.get('practical')]); old = obj.get('shade'); home = next((x for x in obj.users_collection if x == sc.collection or x in sc.collection.children_recursive), sc.collection)
    if old and old != shade: _dark(old)
    obj.pop('shade', None); _glow(obj, col, see, kind == 'screen' and not color); mid, (a, b, n) = _pane(obj) if kind == 'screen' else _box(obj)
    goal = studio.bounds(objs)[0] if objs else None; away = reach or max((goal - mid).length, a.length * 1.5, 1e-3); made = []; E = WARD * strength * much
    def lamp(type_, at, watts):
        L = bpy.data.lights.new(f'{obj.name} light', type_); L.energy, L.color = watts, col; o = bpy.data.objects.new(f'{obj.name} light', L); o['practical'] = obj.name; home.objects.link(o); o.parent = obj; o.matrix_parent_inverse = obj.matrix_world.inverted(); o.location = at; o.visible_camera = o.visible_glossy = False; made.append(o); return o
    if kind == 'screen':
        thin = n.length; n = a.cross(b).normalized(); to = Vector(facing) if facing else (goal - mid if goal else -Vector((0, 1, 0))); n = n if n.dot(to) >= 0 else -n; cos = max(n.dot(to.normalized()), .2) if to.length else 1
        o = lamp('AREA', mid + n * (b.length * .02 + thin + 1e-4), E * math.pi * away ** 2 / cos); o.data.shape, o.data.size, o.data.size_y = 'RECTANGLE', a.length * 2, b.length * 2; o.rotation_euler = _facing(n, a)
    else:
        spots = _along(obj, 1 if a.length < 3 * b.length and kind not in ('neon', 'tube') else 8); R = max(n.length, 1e-4)
        for p in spots: lamp('POINT', p, E * 4 * math.pi * away ** 2 / len(spots)).data.shadow_soft_size = R if len(spots) > 1 else max(b.length, 1e-4)
    obj.visible_diffuse = False                                            # its own light would come on top, as noise
    for o in made: past(o, [obj])
    if shade:
        obj['shade'] = shade; _glow(shade, col, see * .25, False); shade.visible_diffuse = False; bpy.context.view_layer.update(); import shot_check; shot_check._look()
        if any(shade.name in (shot_check._shut_in(o, [mid + Vector((0, 0, 1e4))]) or '').split(', ') for o in made): [past(o, [shade]) for o in made]          # a closed globe of paper or milk glass lets its light out all round
    bpy.context.view_layer.update(); return made


def _along(obj, n):
    """n points spread over a mesh, each the middle of what lies nearest to it: where the lamps in a bent neon pipe belong."""
    import numpy as np
    P, T = studio._mesh(obj); lo, hi = P.min(0), P.max(0)
    if n == 1: return [Vector((lo + hi) / 2)]
    A, B, D = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; big = np.linalg.norm(np.cross(B - A, D - A), axis=1); rnd = np.random.default_rng(1); i = rnd.choice(len(T), 3000, p=big / big.sum()); u, v = rnd.random((2, 3000, 1)); flip = u + v > 1; u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v); P = A[i] + (B[i] - A[i]) * u + (D[i] - A[i]) * v          # all over the skin: a plain cylinder has corners at its ends only
    C = [P[0]]
    while len(C) < n: C.append(P[np.min([((P - c) ** 2).sum(1) for c in C], 0).argmax()])
    for _ in range(30): near = np.argmin([((P - c) ** 2).sum(1) for c in C], 0); C = [P[near == i].mean(0) if (near == i).any() else C[i] for i in range(n)]
    return [Vector(c) for c in C]


def _link(lamp, objs, which, state, name, new=False):
    """A collection of this lamp's own: one that it shares with another lamp (a copy shares it) is copied first."""
    objs = [objs] if isinstance(objs, bpy.types.Object) else list(objs)
    if not objs: raise ValueError(f'{lamp.name}: no objects were named, and an empty list would light everything')
    at = lamp.light_linking; old = getattr(at, which); mine = f'{name} {lamp.name}'; inner = [(c, l.light_linking.link_state) for c, l in zip(old.children, old.collection_children)] if old and not new else []
    keep = {} if new or not old else {o: l.light_linking.link_state for o, l in zip(old.objects, old.collection_objects)}
    if new or not old or old.get('for') != lamp.name:
        c = bpy.data.collections.new(mine); c['for'] = lamp.name; setattr(at, which, c)
        for sub, s in inner:
            c.children.link(sub); next(l for x, l in zip(c.children, c.collection_children) if x == sub).light_linking.link_state = s
    c = getattr(at, which); keep.update({o: state for o in objs})
    for o, s in keep.items():
        if o.name not in c.objects: c.objects.link(o)
        next(l for x, l in zip(c.objects, c.collection_objects) if x == o).light_linking.link_state = s
    studio._sweep(); bpy.context.view_layer.update(); return lamp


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
    """Let lamps waver: candle (slow, with a dip now and then), fire (stronger, faster), neon (steady, and out for a moment now and then). It ends as it began and goes round again after so many frames. Pass the lamps
    that practical() gave: what glows wavers with them, a lampshade too. After dusk(), or before it, a lamp both waits for the evening and wavers. Keys of your own, a fade say, stay and the lamp wavers on top of them.
    A second call replaces the first; a strength that you set in between counts anew. More than three flashes in a second can set off a seizure: where a kind would come to that, at an odd frame rate or in a very short loop,
    it wavers less deeply, and shot_check.check reports what flashes more."""
    if kind not in FLICKER: raise ValueError(f'flicker: no kind "{kind}". There are: {", ".join(FLICKER)}')
    lamps = [lamps] if isinstance(lamps, bpy.types.Object) else list(lamps)
    if not lamps or any(o.type != 'LIGHT' for o in lamps): raise ValueError('flicker: pass lamps, such as those that practical() returns')
    if frames < 2: raise ValueError('flicker: a loop needs at least 2 frames')
    for o in lamps: _remember(o); o.data['flicker'] = json.dumps([kind, int(frames), int(start), float(amount), int(seed)])
    _play(lamps); return lamps


def blinks(V, fps):
    """The most times in one second that a list of strengths, one for each frame, falls by a fifth of its best after having been up again."""
    top = max(V); dark, high, low = [], V[0], None
    if top <= 0: return 0
    for i, v in enumerate(V):
        if low is None:
            high = max(high, v)
            if high - v >= .2 * top: dark.append(i); low = v
        else:
            low = min(low, v)
            if v - low >= .2 * top: high = v; low = None
    return max((sum(0 <= y - x < fps for y in dark) for x in dark), default=0)


def _wave(kind, frames, start, amount, seed):
    """How bright a wavering lamp is at a frame, 1 in the mean."""
    sc = bpy.context.scene; rnd = random.Random(seed); secs = frames * sc.render.fps_base / sc.render.fps; far, deep = FLICKER[kind]
    top = {'candle': 5, 'fire': 7, 'neon': 1}[kind]; waves = [(k, rnd.random() * 2 * math.pi, 1 / math.sqrt(k)) for k in sorted({max(1, round(secs * f * (.8 + .4 * rnd.random()))) for f in (.4, .7, 1.1, 1.9, 3.1, top)})]; whole = math.sqrt(sum(w * w for *_, w in waves) / 2)          # whole turns only, so that the end meets the start
    dips = []; t = rnd.uniform(.2, .8)
    while t < secs - .35: dips.append((t, rnd.uniform(.6, 1) * deep, rnd.uniform(.05, .12) if kind == 'neon' else rnd.uniform(.12, .25))); t += rnd.uniform(.6, 2.2)
    def level(f):
        s = ((f - start) / frames % 1) * secs; v = 1 + far * sum(w * math.sin(2 * math.pi * k * s / secs + p) for k, p, w in waves) / whole * .7
        for at, d, w in dips: v *= 1 - d * (1.0 if kind == 'neon' and abs(s - at) < w else 0.0 if kind == 'neon' else math.exp(-((s - at) / w) ** 2))
        return max(1 + (v - 1) * deepness[0], .02)
    fps = sc.render.fps / sc.render.fps_base; deepness = [amount]
    while blinks([level(start + i) for i in range(frames)] * (2 + math.ceil(2 * fps / frames)), fps) > 3: deepness[0] *= .85
    mean = sum(level(start + i) for i in range(frames)) / frames; return lambda f: level(f) / mean


def _strengths(o):
    """What shines with a lamp: [(its datablock, the thing that holds the strength, the name of it)], the glow of its practical included."""
    out = [(o.data, o.data, 'energy')]; hull = o.parent if o.get('practical') else None
    for x in (hull, hull.get('shade')) if hull else ():
        for s in x.material_slots if x else ():
            if s.material and s.material.get('practical') == x: out += [(s.material, n.inputs['Emission Strength'], 'default_value') for n in s.material.node_tree.nodes if n.get('glow')]
    return out


def _curve(block, path): return next((c for c in curves(block if path == 'energy' else block.node_tree) if c.data_path.endswith(path)), None)


def _print(c): return f'{len(c.keyframe_points)} {sum(k.co[1] for k in c.keyframe_points):.5g}'


def _remember(o):
    """Keep the full strength of a lamp, for its curves are worked out from it again and again. A strength set since then counts anew, and a curve that is not from here is kept as the lamp's own, to waver on top of."""
    sc = bpy.context.scene; now = sc.frame_current
    for block, thing, path in _strengths(o):
        c = _curve(block, path); value = float(getattr(thing, path))
        if not c: [block.pop(k, None) for k in MARKS]; block['full'] = value
        elif block.get('keys') != _print(c):
            [block.pop(k, None) for k in MARKS]; a, b = (int(math.floor(x)) for x in c.range()); a, b = min(a, sc.frame_start), max(b + 1, sc.frame_end); block['full'] = 1.0; block['own'] = [float(a)] + [c.evaluate(f) for f in range(a, b + 1)]
        elif min([abs(value - c.evaluate(now)), abs(value - block['at'])] + [abs(value - k.co[1]) for k in c.keyframe_points]) > 1e-4 * max(abs(block['at']), abs(value)): block['full'] = value; block.pop('own', None)          # what it had at another frame is nothing new


def _play(lamps):
    """Set the curves of lamps from what was asked of them: to waver, to come on at a frame, or both."""
    sc = bpy.context.scene; now = sc.frame_current
    for o in lamps:
        wave = json.loads(o.data['flicker']) if o.data.get('flicker') else None; on = list(o.data['on']) if o.data.get('on') else None; level = _wave(*wave) if wave else lambda f: 1.0
        gate = (lambda f: float((f - on[0]) * on[1] > 0)) if on else (lambda f: 1.0); first, last = (wave[2], wave[2] + wave[1]) if wave else (math.floor(on[0]) - 1, math.floor(on[0]) + 1)
        for block, thing, path in _strengths(o):
            holder = thing if path == 'energy' else thing.id_data; own = list(block['own']) if block.get('own') else None; a, b = first, last
            if on and wave: a, b = min(a, sc.frame_start), max(b, sc.frame_end)
            if own: a, b = min(a, int(own[0])), max(b, int(own[0]) + len(own) - 2)
            for c in [c for c in curves(holder) if c.data_path.endswith(path)]: _forget(holder, c)
            for f in range(a, b + 1): setattr(thing, path, block['full'] * (own[1 + min(max(f - int(own[0]), 0), len(own) - 2)] if own else 1) * level(f) * gate(f)); thing.keyframe_insert(path, frame=f)
            c = _curve(block, path)
            if wave and not on and not own: c.modifiers.new('CYCLES')                      # round and round, for as long as the shot lasts
            block['keys'] = _print(c); block['at'] = c.evaluate(now); setattr(thing, path, block['at'])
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


def _dome(tex, kind):
    """The colours of a sky, as set in its node, over the whole dome: 16 rows from the horizon up, 64 columns, the sun in the middle."""
    import os, tempfile
    import numpy as np
    sc = bpy.data.scenes.new('measure'); w = bpy.data.worlds.new('measure'); data = bpy.data.cameras.new('measure'); o = bpy.data.objects.new('measure', data); img = None
    try:
        sc.world = w; nt = w.node_tree; t = nt.nodes.new('ShaderNodeTexSky'); bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); nt.links.new(t.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1
        for a in kind: setattr(t, a, getattr(tex, a))
        t.sun_disc = False; t.sun_rotation = math.pi; sc.collection.objects.link(o); sc.camera = o; data.type, data.panorama_type = 'PANO', 'EQUIRECTANGULAR'; o.rotation_euler.x = math.pi / 2; r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = 64, 32, 100
        r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'; sc.cycles.samples, sc.cycles.use_denoising = 16, False
        with tempfile.TemporaryDirectory() as tmp: r.filepath = os.path.join(tmp, 'sky.exr'); bpy.ops.render.render(write_still=True, scene=sc.name); img = bpy.data.images.load(r.filepath); a = np.empty(64 * 32 * 4, np.float32); img.pixels.foreach_get(a)
        return a.reshape(32, 64, 4)[16:, :, :3]
    finally:
        bpy.data.scenes.remove(sc); bpy.data.objects.remove(o); bpy.data.cameras.remove(data); bpy.data.worlds.remove(w)
        if img: bpy.data.images.remove(img)


def _falls(tex, sun, k):
    """How bright a sky, as set in its node, makes the ground, a card that faces the sun, the sky in quarters (its lower and its middle part, and the top), and the sky in patches of 22 by 11 degrees. With each of them falling, no part of the picture gets brighter but a wall that the sinking sun comes to face.
    sun, k: the sun lamp that studio.daylight made for it, and the strength of that world."""
    import numpy as np
    grey = np.array((.2126, .7152, .0722)); high = max(tex.sun_elevation, 0); beam = sun.data.energy / math.pi / k * float(np.array(sun.data.color) @ grey) if sun else 0.0
    kind = 'sky_type', 'sun_elevation', 'altitude', 'air_density', 'aerosol_density', 'ozone_density'; key = 'dome', *(getattr(tex, x) for x in kind)
    if key not in studio._skies: studio._skies[key] = _dome(tex, kind)
    L = studio._skies[key] @ grey; el = (np.arange(16) + .5) * math.pi / 32; part = (math.pi / 32) ** 2 * np.cos(el)[:, None]; whole = float((L * part).sum() / math.pi)
    return [float((L * part * np.sin(el)[:, None]).sum() / math.pi) + beam * math.sin(high), beam + whole / 2, whole] + [float(x[:, i:i + 16].mean()) for x in (np.roll(L[:5], 8, 1), np.roll(L[5:11], 8, 1)) for i in range(0, 64, 16)] + [float(L[11:].mean())] + [float(x) for x in np.roll(L, 2, 1).reshape(8, 2, 16, 4).mean((1, 3)).ravel()]


def dusk(objs=None, frames=240, start=1, high=8.0, low=-6.0, azimuth=-50, lamps=(), steps=24, **sky):
    """From day to night outdoors: the sun of studio.daylight sinks from high to low degrees, the light on everything falls and turns with it (studio.daylight alone brings every height of the sun to the same level;
    here the exposure is one for the shot, opened up slowly the way an eye gets used to the dark, and nothing gets brighter by more than some 6 % while the sun sinks, save a wall that it comes to face), and the lamps (of practical(), say) come on one after another while it stands
    between 1 and 4 degrees under the horizon, when street lamps do, or toward the end when it does not get that low. Fog and mist stay and darken with the sky. sky: haze, ozone and the rest of studio.daylight.
    Run it backwards for a morning: high=-6, low=8. The range of the scene becomes that of the dusk. A lamp of studio that you pass is yours from then on: a new light set-up leaves it where it is. Returns the sun."""
    top, end = max(high, low), min(high, low)
    if end < -6 or top <= 0: raise ValueError('dusk: one end must have the sun over the horizon and neither may be under -6 degrees, where daylight ends')
    if top - end < .1: raise ValueError('dusk: the sun does not move. high is where it begins and low where it ends, in degrees')
    if frames < 2 or steps < 3: raise ValueError('dusk: it needs at least 2 frames and 3 steps')
    import air
    lamps = [lamps] if isinstance(lamps, bpy.types.Object) else list(lamps); sc = bpy.context.scene; banks = [json.loads(o['asked']) for o in sc.objects if o.get('asked')]
    if any(o.get('air') == 'beam' for o in sc.objects): print('dusk: the shafts of light go with the old sun. Call air.shafts again')
    if any(o.type != 'LIGHT' for o in lamps): raise ValueError('dusk: lamps= takes lamps, such as those that practical() returns')
    for o in lamps: _remember(o); o.pop('studio', None)       # studio.daylight takes away what carries that mark
    ease = lambda e: e if e < 10 else 10 + (e - 10) / 4; back = lambda x: x if x < 10 else 10 + (x - 10) * 4                # close together where the light changes fast
    at = sorted({back(ease(high) + (ease(low) - ease(high)) * i / (steps - 1)) for i in range(steps)} | ({0.0} if end < 0 else set()), reverse=high > low); seen = []
    for e in at:
        d = studio.daylight(objs, elevation=e, azimuth=azimuth, **sky); x = d['sun']; seen.append([e, d['strength'], x.data.energy if x else 0.0, tuple(x.data.color) if x else None, _falls(next(n for n in sc.world.node_tree.nodes if n.type == 'TEX_SKY'), x, d['strength'])])
    seen.sort(key=lambda x: -x[0]); k0, dim0 = seen[0][1], seen[0][4][2]; k1, dim1 = seen[-1][1], seen[-1][4][2]; slow = max(math.log(min(k1 * dim1 / (k0 * dim0), 1)) / min(math.log(dim1 / dim0), -1e-6), .3); last = None          # the sky falls by this power of what it really does
    for x in seen:
        k = k0 * (x[4][2] / dim0) ** (slow - 1); k = k if last is None else min([k] + [last * p / max(q, 1e-9) for p, q in list(zip(before, x[4]))[:None if x[0] < 10 else 12]]); x[2] *= k / x[1]; x[1] = last = k; before = x[4]
    if high < low: seen.reverse()
    sun = studio.daylight(objs, elevation=top, azimuth=azimuth, **sky)['sun']; nt = sc.world.node_tree; tex, bg = [next(n for n in nt.nodes if n.type == k) for k in ('TEX_SKY', 'BACKGROUND')]; sun.rotation_mode = 'QUATERNION'; nt.animation_data_clear()
    red = min((x for x in seen if x[3]), key=lambda x: x[0])[3]
    for e, k, watts, col, _ in seen:
        f = start + frames * (e - high) / (low - high); tex.sun_elevation = math.radians(e); bg.inputs[1].default_value = k; sun.data.energy, sun.data.color = watts, col or red; sun.rotation_quaternion = (-studio.direction(azimuth, e)).to_track_quat('-Z', 'Y')
        for thing, path in ((tex, 'sun_elevation'), (bg.inputs[1], 'default_value'), (sun.data, 'energy'), (sun.data, 'color'), (sun, 'rotation_quaternion')): thing.keyframe_insert(path, frame=f)
    for block in (nt, sun.data, sun):
        for c in curves(block):
            if 'elevation' not in c.data_path and 'rotation' not in c.data_path and 'color' not in c.data_path:          # light falls by a share of itself: a straight line between two steps would lie above it
                P = [(k.co[0], k.co[1]) for k in c.keyframe_points]
                for (f, a), (g, d) in zip(P, P[1:]):
                    for i in (1, 2, 3):
                        if min(a, d) > 0: c.keyframe_points.insert(f + (g - f) * i / 4, a * (d / a) ** (i / 4), keyframe_type='BREAKDOWN')
            for k in c.keyframe_points: k.interpolation = 'LINEAR'
    sc.frame_start, sc.frame_end = start, start + frames; last = max(-4.0, end + .02 * (top - end)); first = max(-1.0, last + .1 * (top - end)); groups = list(dict.fromkeys((o.parent or o).name if o.get('practical') else o.name for o in lamps))              # the lamps of one thing come on together
    for o in lamps: i = groups.index((o.parent or o).name if o.get('practical') else o.name); on = first + (last - first) * (i + .5) / len(groups); o.data['on'] = [start + frames * (on - high) / (low - high), 1 if high > low else -1]
    _play(lamps); sc.frame_set(start)
    for name, k in banks: getattr(air, name)(**{**k, **({'objs': [sc.objects[n] for n in k['objs'] if n in sc.objects] or None} if 'objs' in k else {})})
    return sun
