"""Find what will waste a render before it starts: a subject out of frame or out of focus, lights that do nothing or burn everything, settings
that give noise, a grey veil or the wrong file. Takes a second, or a few for a model of millions of points; a final render takes minutes.

    import shot_check
    notes = shot_check.check(subject_objects)          # [] when the shot is ready; each note names the fault and the cure
    shot_check.portrait(head, 'rembrandt')             # is that pattern of light really on the face, and does the camera stand far enough away
    shot_check.frame(subject_objects)                  # {'left','right','bottom','top','fill','behind'}: where the subject sits in the frame

Run it after the lights and camera are set and before the final render. What each fault looks like in the picture is in
references/pitfalls.md.
"""
import math, os, sys
import bpy
import numpy as np
if bpy.app.version < (5, 0): raise RuntimeError(f'shot_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should


def _points(objs):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P = []
    for o in objs:
        if o.type != 'MESH': continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); step = max(1, len(me.vertices) // 4000)
        P += [o.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; ev.to_mesh_clear()
    return P


def _gas(o):
    """Is an object nothing but air: a box with a volume and no surface?"""
    return bool(o.material_slots) and all(s.material and s.material.node_tree and any(n.type == 'OUTPUT_MATERIAL' and n.is_active_output and n.inputs['Volume'].links and not n.inputs['Surface'].links for n in s.material.node_tree.nodes) for s in o.material_slots)


def _subject(objs):
    sc = bpy.context.scene
    if objs: return list(objs)
    import studio
    every = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render and not o.get('studio') and o.name not in ('sweep', 'ground', 'floor', 'backdrop')]
    some = [o for o in every if not studio._is_backdrop(o) and len(o.data.polygons)] or every          # hills far behind are no subject, unless there is nothing else
    return [o for o in some if not _gas(o)] or some          # fog in a box is no subject, unless there is nothing else


def frame(objs=None, cam=None):
    """Where the subject sits in the picture, as shares of the frame: left 0 and right 1 are the edges, values outside are cut off.
    fill: the share of the frame's width or height it takes, whichever is larger. behind: True when part of it is behind the camera."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; cam = cam or sc.camera; bpy.context.view_layer.update()
    S = [world_to_camera_view(sc, cam, p) for p in _points(_subject(objs))]
    if not S: return None
    xs, ys = [s.x for s in S], [s.y for s in S]
    return {'left': min(xs), 'right': max(xs), 'bottom': min(ys), 'top': max(ys), 'fill': max(max(xs) - min(xs), max(ys) - min(ys)),
            'behind': any(s.z <= 0 for s in S), 'near': min(s.z for s in S), 'far': max(s.z for s in S)}


def _blocked(light, subject):
    """The name of the object that shades the whole subject from this light, or None when some of its light arrives."""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); P = _points([o for o in subject if _linked(light, o.name)]); names = {o.name for o in subject}; hit_by = {}
    if not P: return None
    size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)) or 1.0
    for p in P[::max(1, len(P) // 60)]:
        if light.data.type == 'SUN': way, reach = light.matrix_world.to_3x3() @ Vector((0, 0, 1)), 1e6
        else: way = light.matrix_world.translation - p; reach = way.length
        way = way.normalized(); at = p + way * size * 1e-3
        for _ in range(8):                                  # walk through the subject's own far side: only something else counts as in the way
            ok, where, _, face, obj, _ = sc.ray_cast(dg, at, way, distance=max(reach - (at - p).length, 0))
            if not ok: return None
            if obj.name not in names and not _through(obj) and not _clear(obj, face) and _linked(light, obj.name, True): hit_by[obj.name] = hit_by.get(obj.name, 0) + 1; break
            at = where + way * size * 1e-3
    return max(hit_by, key=hit_by.get) if hit_by else None


def _backgrounds(world):
    """The backgrounds of a world that give light, each with whether a sky or a picture feeds it: what only the camera sees (studio.sky_override) is left out."""
    out = next((n for n in world.node_tree.nodes if n.type == 'OUTPUT_WORLD' and n.is_active_output), None) or next((n for n in world.node_tree.nodes if n.type == 'OUTPUT_WORLD'), None)
    todo = [l.from_node for l in out.inputs[0].links] if out else []; seen = set(); found = []
    while todo:
        n = todo.pop()
        if n.name in seen: continue
        seen.add(n.name); ins = list(n.inputs)
        if n.type == 'MIX_SHADER' and any(l.from_node.type == 'LIGHT_PATH' and l.from_socket.name == 'Is Camera Ray' for l in n.inputs[0].links): ins = [n.inputs[1]]
        if n.type == 'BACKGROUND':
            up = [l.from_node for i in ins for l in i.links]; fed = set()
            while up:
                x = up.pop()
                if x.name not in fed: fed.add(x.name); up += [l.from_node for i in x.inputs for l in i.links]
            found.append((n, next((world.node_tree.nodes[x].type for x in fed if world.node_tree.nodes[x].type in ('TEX_SKY', 'TEX_ENVIRONMENT', 'TEX_IMAGE')), '')))
        else: todo += [l.from_node for i in ins for l in i.links]
    return found


def _sky(world):
    """(light on a wall from a plain world, its strength as the checks read it, the same without a sky model, whose strength is no measure of its light). A sky or a picture has a brightness of its own that is not known here: 0 for the first."""
    if not world: return 0.0, 0.0, 0.0
    if not world.node_tree: return max(world.color[:3]) / 2, max(world.color[:3]), max(world.color[:3])
    glow = plain = loud = 0.0
    for n, picture in _backgrounds(world):
        s = n.inputs[1].default_value; c = 1 if n.inputs[0].is_linked else max(n.inputs[0].default_value[:3]); glow = max(glow, s * c)
        if picture != 'TEX_SKY': loud = max(loud, s * c)
        if not picture: plain = max(plain, s * (.5 if n.inputs[0].is_linked else c))
    return plain / 2, glow, loud


def _shining(objs, at):
    """Light on a point from glowing materials, in watts per square metre: (how much, the name of the strongest). Worked out from strength, area and distance; what stands between is not
    looked at. Without end when one of objs glows itself: it shows with no other light."""
    import studio
    def glow(m):
        best = 0.0
        for n, alone, value in studio.shaders(m):
            if n.type in ('EMISSION', 'BACKGROUND', 'BSDF_PRINCIPLED'):
                own = n.type == 'BSDF_PRINCIPLED'; s, c = value('Emission Strength' if own else 'Strength'), value('Emission Color' if own else 'Color'); best = max(best, (1.0 if s is None else s) * (.5 if c is None else max(c[:3])))
        return best
    on = studio.shown(); mine = {o.name for o in objs}; dg = bpy.context.evaluated_depsgraph_get(); total, first = 0.0, (0.0, None)
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.name not in on or not o.visible_diffuse: continue
        g = [glow(s.material) for s in o.material_slots]
        if not any(g): continue
        if o.name in mine: return math.inf, o.name
        me = o.evaluated_get(dg).data; n = len(me.polygons)
        if not n: continue
        A, K = np.empty(n, np.float32), np.empty(n, np.int32); me.polygons.foreach_get('area', A); me.polygons.foreach_get('material_index', K); N = np.empty(n * 3, np.float32); me.polygons.foreach_get('normal', N); m = o.matrix_world.to_3x3(); A *= np.linalg.norm(N.reshape(-1, 3) @ np.array(m.adjugated()), axis=1)      # areas as they are in the world, uneven scale included
        box = [o.matrix_world @ Vector(c) for c in o.bound_box]; near = Vector([max(min(p[i] for p in box), min(at[i], max(p[i] for p in box))) for i in range(3)]); mid = sum(box, Vector()) / 8; d = max((near - at).length, .5 * (mid - at).length, 1e-6)
        power = float((A * np.array(g)[np.clip(K, 0, len(g) - 1)]).sum()); e = min(power / 4 / (d * d), math.pi * max(g)); total += e; first = max(first, (e, o.name))      # a closed thing shows a quarter of its skin to each side
    return total, first[1]


_seen = {'hidden': set(), 'glass': {}, 'links': {}, 'gas': {}}         # what the rays look up at every hit: gathered anew by each check


def _look():
    import studio
    on = studio.shown(); _seen['hidden'] = {o.name for o in bpy.context.view_layer.objects if o.name not in on}; _seen['glass'] = {}; _seen['links'] = {}; _seen['gas'] = {}


def _unseen():
    """A note on what the picture will show and these checks cannot: objects hidden in the viewport only."""
    import studio
    on = studio.shown(); gone = [o.name for o in bpy.context.scene.objects if o.name in on and o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META') and not o.visible_get()]
    return [note(f'{", ".join(gone[:3])}{" and more" * (len(gone) > 3)}: hidden in the viewport only, and the render shows {"it" if len(gone) == 1 else "them"}. What stands in the way of a light or of the view was read without {"it" if len(gone) == 1 else "them"}', 'Show it again (the eye, or the screen icon) and check once more, or switch off its camera icon if it should be gone')] if gone else []


def _linked(lamp, name, shadow=False):
    """Does this lamp light the object of this name (shadow: does the object throw a shadow in its light), by the light linking that is set?"""
    key = (lamp.name, shadow)
    if key not in _seen['links']:
        c = lamp.light_linking.blocker_collection if shadow else lamp.light_linking.receiver_collection; state = {}
        if c:
            for sub, l in zip(c.children, c.collection_children): state.update({o.name: l.light_linking.link_state for o in sub.all_objects})
            for o, l in zip(c.objects, c.collection_objects): state[o.name] = l.light_linking.link_state
        _seen['links'][key] = state
    state = _seen['links'][key]; return state[name] == 'INCLUDE' if name in state else 'INCLUDE' not in state.values()


def _through(o): return bool(o.get('through')) or not o.visible_shadow or o.name in _seen['hidden'] or (_seen['gas'][o.name] if o.name in _seen['gas'] else _seen['gas'].setdefault(o.name, _gas(o)))      # throws no shadow, or a dappled one that is meant


def _clear(o, face, look=False):
    """Does light go on through the material at this face of the object: clear glass, or something nearly without substance? In Eevee glass throws the shadow of a wall and
    only alpha lets light pass. look=True: can it be looked through, which glass can in both."""
    import studio
    cycles = look or bpy.context.scene.render.engine != studio.eevee()
    def glass(m):
        for n, alone, value in studio.shaders(m):
            if n.type in ('BSDF_GLASS', 'BSDF_REFRACTION') and cycles: return True
            if n.type == 'BSDF_TRANSPARENT' and alone: return True
            if n.type == 'BSDF_PRINCIPLED':
                a, t = value('Alpha'), value('Transmission Weight')
                if a is not None and a < .5 or cycles and t is not None and t > .5: return True
        return False
    slots = [s.material for s in o.material_slots]; clear = [bool(m) and (_seen['glass'][m.name, cycles] if (m.name, cycles) in _seen['glass'] else _seen['glass'].setdefault((m.name, cycles), glass(m))) for m in slots]
    if not any(clear): return False
    if all(clear): return True
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; k = me.polygons[face].material_index if 0 <= face < len(getattr(me, 'polygons', ())) else 0
    return clear[min(k, len(clear) - 1)]


def _pane(name):
    """What to add when the thing in the way is glass, and only Eevee stops at it."""
    o = bpy.context.scene.objects.get(name); return ' It is glass, and in Eevee glass throws the shadow of a wall: switch its shadow off (visible_shadow = False), or render in Cycles' if o and _clear(o, 0, True) and not _clear(o, 0) else ''


def _open(dg, a, way, reach, step, lamp=None):
    """True when nothing that throws a shadow stands between a and the light."""
    at, left = a + way * step, reach - step
    for _ in range(12):
        ok, where, _, face, obj, _ = bpy.context.scene.ray_cast(dg, at, way, distance=max(left, 0))
        if not ok: return True
        if not _through(obj) and not _clear(obj, face) and (lamp is None or _linked(lamp, obj.name, True)): return False
        left -= (where - at).length + step; at = where + way * step
    return True


def _spots(o):
    """Points spread over a lamp, so that a soft light throws a soft shadow: [(place, or None for a sun, direction toward the light or None)]."""
    L, m = o.data, o.matrix_world; ring = [(0, 0)] + [(.35 * math.cos(k * 1.0472), .35 * math.sin(k * 1.0472)) for k in range(6)]
    if L.type == 'SUN': return [(None, (m.to_3x3() @ Vector((math.tan(L.angle / 2) * 2 * x, math.tan(L.angle / 2) * 2 * y, 1))).normalized()) for x, y in ring]
    if L.type == 'AREA': return [(m @ Vector((L.size * x, (L.size_y if L.shape in ('RECTANGLE', 'ELLIPSE') else L.size) * y, 0)), None) for x, y in ring]
    face = (m.translation - Vector()).to_track_quat('Z', 'Y'); return [(m.translation + face @ Vector((2 * L.shadow_soft_size * x, 2 * L.shadow_soft_size * y, 0)), None) for x, y in ring]


def _whole(L):
    """What the strength of a lamp is multiplied with when it is not shared out over its size (the switch Normalize is off): the size of what shines."""
    if getattr(L, 'normalize', True): return 1.0
    if L.type == 'AREA': return L.size * (L.size_y if L.shape in ('RECTANGLE', 'ELLIPSE') else L.size) * (math.pi / 4 if L.shape in ('DISK', 'ELLIPSE') else 1)
    if L.type == 'SUN': return math.pi * math.tan(L.angle / 2) ** 2
    return 4 * math.pi * L.shadow_soft_size ** 2


def _spread(L, cos):
    """How an area lamp with a narrowed spread sends its light, against one that shines all round: more ahead, nothing past the edge. Eevee takes no notice of the spread."""
    a = L.spread / 2
    if a > math.pi / 2 - 1e-3 or cos <= 0: return 1.0
    a = max(a, math.radians(.5)); return max(0.0, math.tan(a) - math.sqrt(max(0, 1 - cos * cos)) / cos) / (math.tan(a) - a)


def _arrives(o, p, n, dg, step):
    """Light from one lamp on a point of a surface, in watts per square metre (n None: on something that faces the lamp, shadows left out)."""
    L, m = o.data, o.matrix_world; total = 0.0; spots = _spots(o)
    k = L.energy * 2 ** L.exposure * _whole(L) * sum(c * w for c, w in zip(L.color, (.2126, .7152, .0722)))
    for at, way in spots if n else spots[:1]:
        d = 1.0 if at is None else (at - p).length; way = way or (at - p) / d; cos = 1.0 if n is None else way.dot(n)
        if cos <= 0: continue
        if L.type == 'SUN': e = k
        elif L.type == 'AREA': turn = max(0.0, (m.to_3x3().normalized() @ Vector((0, 0, 1))).dot(way)); e = k / (math.pi * d * d) * turn * (1 if bpy.context.scene.render.engine == 'BLENDER_EEVEE' else _spread(L, turn))
        else: e = k / (4 * math.pi * d * d) * (L.type != 'SPOT' or (m.to_3x3().normalized() @ Vector((0, 0, 1))).dot(way) > math.cos(L.spot_size / 2))
        if e and (n is None or not L.use_shadow or _open(dg, p, way, 1e6 if at is None else d, step, o)): total += e * cos
    return total / (len(spots) if n else 1)


def _lit_map(objs, f, lamps, n=48):
    """The face from the front as n by n points (row 0 at the crown), and what each lamp gives there: (place forward, [light per lamp], the name of what hides most of it, if anything). nan: no face there."""
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene; names = {f['skin'].name} | {o.name for o in objs if finding.named(o.name, 'nose', 'ear', 'lip')}; step = f['height'] * 1e-3
    veil = {}; fwd = np.full((n, n), np.nan); E = np.full((len(lamps), n, n), np.nan)
    for j in range(n):
        for i in range(n):
            a = f['centre'] + f['left'] * ((i + .5) / n - .5) * f['width'] + f['up'] * (.5 - (j + .5) / n) * f['height'] + f['forward'] * f['depth']
            far = f['depth'] * 2
            for _ in range(12):                                            # on through a visor, a pane, and what the camera does not see
                ok, p, nor, face, o, _ = sc.ray_cast(dg, a, -f['forward'], distance=max(far, 0))
                if not ok or o.name in names or o.name not in _seen['hidden'] and o.visible_camera and not _clear(o, face, True): break
                far -= (p - a).length + step; a = p - f['forward'] * step
            if not ok: continue
            if o.name not in names: veil[o.name] = veil.get(o.name, 0) + 1; continue                     # hair, a hat or glasses in front, or an eye: no skin to judge here, though they still throw their shadow
            fwd[j, i] = (p - f['centre']).dot(f['forward'])
            for k, l in enumerate(lamps): E[k, j, i] = _arrives(l, p, nor, dg, step) if _linked(l, o.name) else 0.0
    return fwd, E, max(veil, key=veil.get) if veil else None


def _patches(on):
    """Number the connected areas of a grid of yes and no: 0 is no, 1, 2 ... the areas."""
    out = np.zeros(on.shape, int); k = 0
    for s in zip(*np.nonzero(on)):
        if out[s]: continue
        k += 1; todo = [s]; out[s] = k
        while todo:
            j, i = todo.pop()
            for b in ((j - 1, i), (j + 1, i), (j, i - 1), (j, i + 1)):
                if 0 <= b[0] < on.shape[0] and 0 <= b[1] < on.shape[1] and on[b] and not out[b]: out[b] = k; todo.append(b)
    return out


def pattern(objs=None, front=None, head=None):
    """Which named pattern of portrait light is on this face: {'name', 'key', 'side', 'azimuth', 'elevation', 'contrast', 'triangle', ...}. Read from
    straight lines between the skin and the lamps, before anything is rendered. name is loop, rembrandt, butterfly, clamshell, split, back,
    flat (from the front and no shadow under the nose) or none. azimuth and elevation: the key, from the nose and above the eyes. triangle: width and height of the light on the far
    cheek, in face widths. contrast: light on the lit side against light in the shadows; a sky or a picture in the world is not
    counted, nor what a glowing object gives. lost: lamps before the face that give it nothing, with what stands in the way (None: the lamp points away, or light linking leaves the face out).
    covered: what hides the face, when too little skin can be seen from the front to judge. Lamps are read by their own numbers: a node tree on a lamp is not. front and head are those of studio.face."""
    return _pattern(objs, front, head)[0]


def _pattern(objs, front, head):
    """(what pattern() returns, what studio.face() found)."""
    import studio
    sc = bpy.context.scene; bpy.context.view_layer.update(); _look(); objs = [o for o in _subject(objs) if o.type == 'MESH']; f = studio.face(objs, front, head); c, w = f['centre'], f['width']
    lamps = studio.lamps(); out = {'name': 'none', 'key': None, 'triangle': None, 'contrast': None, 'relief': None, 'lost': [], 'covered': None}
    if not lamps: return out, f
    free = [_arrives(o, c, None, None, 0) if _linked(o, f['skin'].name) else 0.0 for o in lamps]; toward = [_spots(o)[0][1] or (o.matrix_world.translation - c).normalized() for o in lamps]
    turn = [(math.degrees(math.atan2(d.dot(f['left']), d.dot(f['forward']))), math.degrees(math.asin(max(-1, min(1, d.dot(f['up'])))))) for d in toward]
    fore = [k for k, (a, _) in enumerate(turn) if abs(a) <= 100]; rear = [k for k in range(len(lamps)) if k not in fore]; best = lambda ks: max((free[k] for k in ks), default=0.0)
    rim = lambda k: {'name': 'back', 'key': lamps[k].name, 'azimuth': turn[k][0], 'elevation': turn[k][1], 'side': 1 if turn[k][0] > 0 else -1}
    if best(rear) > 2 * best(fore):
        k = max(rear, key=lambda i: free[i]); by = _blocked(lamps[k], [f['skin']]) if lamps[k].data.use_shadow else None
        out['lost'] = [(lamps[i].name, by_) for i in fore for by_ in [_blocked(lamps[i], [f['skin']]) if free[i] and lamps[i].data.use_shadow else None] if by_ or not free[i]]; out['dark'] = len(out['lost']) == len(fore)
        if by: return {**out, 'lost': out['lost'] + [(lamps[k].name, by)]}, f
        return {**out, **rim(k)}, f
    fwd, E, veil = _lit_map(objs, f, lamps); n = len(fwd); skin = ~np.isnan(fwd)
    if skin.sum() < 40: return {**out, 'covered': veil or f['skin'].name}, f
    mean = [float(np.nanmean(e)) for e in E]
    out['lost'] = [(lamps[i].name, (_blocked(lamps[i], [f['skin']]) or 'the head itself') if free[i] else None) for i in fore if mean[i] <= .02 * max(free) and (free[i] > .5 * max(free) or not free[i])]
    if max(mean) < .02 * max(free) or not max(free): return out, f
    live = [i for i in fore if mean[i] > .02 * max(free)]
    if not live: return {**out, **rim(max(rear, key=lambda i: free[i])), 'dark': True}, f                     # what still falls on the skin is the edge of a light from behind
    k = max((i for i in live if mean[i] >= .25 * max(mean[j] for j in live)), key=lambda i: free[i]); key = np.nan_to_num(E[k]); az, el = turn[k]; side = 1 if az > 0 else -1
    x = np.tile((np.arange(n) + .5) / n - .5, (n, 1)) * side; z = ((.5 - (np.arange(n) + .5) / n) * f['height'] / w)[:, None].repeat(n, 1)            # both in face widths; x grows toward the key
    top = f['height'] / w / 2; tall = min(f['height'] / w, 1.6); nose = np.where(skin & (abs(x) < .12) & (z < top - .35 * tall) & (z > top - .8 * tall), fwd, -np.inf)
    tj, ti = np.unravel_index(np.argmax(nose), nose.shape); zt = z[tj, ti]; beside = fwd[tj][abs(abs(x[tj]) - .2) < .04]; relief = float((nose[tj, ti] - np.nanmean(beside)) / w) if np.isfinite(nose[tj, ti]) and beside.size else 0.0
    full = np.percentile(key[skin], 98); lit, some = skin & (key > .30 * full), skin & (key > .12 * full)       # under about 30 % of full light a patch is lost to the eye; under 12 % is what counts as shadow for the contrast
    band = skin & (z < zt + .30) & (z > zt - .55)          # from the eyes down to the chin
    cheek = lambda s: skin & (abs(x * s - .24) < .13) & (abs(z - zt - .08) < .22); share = lambda m: float(lit[m].mean()) if m.any() else 0.0
    near, far = share(cheek(1)), share(cheek(-1)); under = band & ~lit & (abs(x) < .22) & (z < zt + .04) & (z > zt - .24)
    rest = np.nansum(np.delete(E, k, 0), 0) + math.pi * _sky(sc.world)[0]; dark = band & ~some
    out.update(key=lamps[k].name, azimuth=az, elevation=el, side=side, relief=relief, near=near, far=far, contrast=float((key + rest)[band & some].mean() / max(rest[dark].mean(), 1e-9)) if dark.any() and (band & some).any() else None)
    P = _patches(lit & band); names, counts = np.unique(P[cheek(-1) & (P > 0)], return_counts=True); alone = False
    if len(names):
        big = names[np.argmax(counts)]; alone = not (P[cheek(1)] == big).any()                         # the light on the far cheek does not touch the lit side: an island
        J, I = np.nonzero(P == big); tri = ((I.max() - I.min() + 1) / n, (J.max() - J.min() + 1) / n * f['height'] / w); alone = alone and tri[0] > .12 and tri[1] > .08          # a smaller patch is a graze on the cheek that no one sees
    if near < .4 and far < .4: return out, f
    if abs(az) <= 15:
        low = [i for i in fore if i != k and turn[i][1] < -15 and abs(turn[i][0]) < 40]
        out['name'] = 'flat' if under.sum() < 4 or el < 10 else 'clamshell' if low and max(free[i] for i in low) > .15 * free[k] else 'butterfly'
    elif far < .06: out['name'] = 'split'
    elif alone: out['name'], out['triangle'] = 'rembrandt', tri
    else: out['name'] = 'loop' if under.any() else 'flat'
    return out, f


def _asked(p): return {'loop': 'Move the key to about 25 degrees from the nose and a little above the eyes, until the shadow of the nose stands free of the shadow of the cheek', 'rembrandt': 'Move the key to about 45 degrees from the nose and 45 above the eyes, until the shadow of the nose meets the shadow of the cheek',
                       'butterfly': 'Put the key straight in front and raise it to 45 degrees', 'clamshell': 'Put the key straight in front and 45 degrees up, and a light a quarter as strong below the chin',
                       'split': 'Move the key to 90 degrees from the nose', 'back': 'Put the strong light behind the head and leave under half of it in front'}[p]


def _tone(o):
    """The share of light that the skin sends back, where one colour is set and no picture, else None."""
    import studio
    for s in o.material_slots:
        for n, _, value in studio.shaders(s.material):
            if n.type in ('BSDF_PRINCIPLED', 'BSDF_DIFFUSE', 'SUBSURFACE_SCATTERING'): c = value('Base Color' if n.type == 'BSDF_PRINCIPLED' else 'Color'); return None if c is None else sum(a * w for a, w in zip(c, (.2126, .7152, .0722)))
    return None


def _why(lost, skin):
    """What to do about a lamp that gives this face nothing."""
    lamp, by = lost
    if by: return f'{by} stands between {lamp} and the face: move one of them.{_pane(by)}'
    o = bpy.context.scene.objects[lamp]; return f'{lamp} points away from the face: aim it there' if _linked(o, skin) else f'light linking keeps {lamp} off the face: add {skin} to its collection {o.light_linking.receiver_collection.name}'


def portrait(objs=None, asked=None, front=None, head=None, quiet=False, json=None):
    """Look at the light on a face, and at the camera's distance from it. asked: the pattern that was wanted (studio.PATTERNS); without it the check only says what
    spoils any portrait. Name the pattern that is there with pattern(objs), which gives the angles and the numbers behind this."""
    import studio
    if asked is not None and asked not in studio.PATTERNS: raise ValueError(f'portrait: no pattern "{asked}". There are: {", ".join(studio.PATTERNS)}')
    sc = bpy.context.scene; r, f = _pattern(objs, front, head); notes = _unseen(); skin = f['skin']; lost = [x for x in r['lost'] if x[1]]; dark = not r['key'] or r.get('dark') and asked != 'back'
    glow, lit_by = _shining([skin], f['centre']) if dark else (0.0, None)
    if not r['key'] and (_sky(sc.world)[1] > .3 or glow > .3): notes.append(note('the light on this face comes from the world or from something that glows, not from a lamp: which pattern it makes cannot be read here', 'Render it small and look at the shadow of the nose'))
    elif r['covered']: notes.append(should(f'too little of this face can be seen from the front to judge the light: {r["covered"]} covers it' if r['covered'] != skin.name else f'the skin of {skin.name} could not be found from the front', 'Pass the head without what covers it, or say where the face looks with front='))
    elif dark: notes.append(must('no lamp lights this face', (_why((lost or r['lost'])[0], skin.name) if r['lost'] else 'Start with studio.portrait(objects)') + (f'. {lit_by} glows, but too weakly to light it' if lit_by else '') + ('. If only the outline is meant, ask for it: shot_check.portrait(objects, "back")' if r['key'] else '')))
    elif lost: notes.append(should(f'{lost[0][0]} does not reach this face: {lost[0][1]} is in the way', f'Move one of them.{_pane(lost[0][1])}', object=lost[0][0]))
    elif r['name'] == 'none' and max(r['near'], r['far']) < .1: notes.append(should(f'{r["key"]} reaches hardly any of this face: something stands in its way, or it stands behind the cheek', 'Move it toward the side the face looks to, and clear the way'))
    elif r['name'] == 'back' and not asked: notes.append(note('only the outline of this face is lit: the face itself stays dark', 'Right for a silhouette. To see the face, light it from the front: studio.portrait(objects)'))
    elif asked and r['name'] != asked: notes.append(should(f'the light on this face is {"no named pattern" if r["name"] == "none" else r["name"]}, not {asked}', _asked(asked)))
    if r['key'] and not sc.objects[r['key']].data.use_shadow: notes.append(should(f'{r["key"]} throws no shadow: nose and brow shade themselves and nothing falls on the cheek or the lip', 'Turn its shadow on', object=r['key']))
    if asked == 'rembrandt' and r['name'] != asked and r['relief'] is not None and r['relief'] < .10: notes.append(note(f'the nose stands out {max(r["relief"], 0):.0%} of the width of the face (an adult: about 18 %): its shadow falls short of the shadow of the cheek', 'Move the key a few degrees either way. If the triangle still does not come, take loop, butterfly or split, which work on a flat face'))
    if r.get('elevation', 0) < -10 and r['name'] != 'back': notes.append(should('the key shines up from below the face: the shadows stand on their head, as in a horror film', 'Raise the key above the eyes, unless that is the story'))
    if r['contrast'] and r['contrast'] < 2: notes.append(should(f'the shadows of the face get more than half of the light that the lit side gets ({r["contrast"]:.1f} to 1): the pattern washes out', 'Lower the fill or the world: a fill is at most half of the key'))
    tone = _tone(skin)
    if tone is not None and r['key'] and r['name'] not in ('back', 'none') and not dark:
        front = _arrives(sc.objects[r['key']], f['centre'], None, None, 0); value = front * tone / math.pi * 2 ** sc.view_settings.exposure
        behind = max((_arrives(o, f['centre'], None, None, 0) for o in studio.lamps() if (o.matrix_world.to_3x3() @ Vector((0, 0, 1)) if o.data.type == 'SUN' else o.matrix_world.translation - f['centre']).dot(f['forward']) < 0), default=0)
        if value < .07: notes.append(note(f'the light is weak for this skin, which sends back {tone:.0%} of it: the pattern hardly shows', f'More light, studio.portrait(objects, strength={max(1.5, round(.09 / max(value, 1e-6), 1))}) for a key of strength 1, or {math.log2(.09 / max(value, 1e-6)):.1f} stops more exposure in studio.render(..., exposure=)'))
        if tone < .12 and behind < .3 * front: notes.append(note(f'this skin is dark (it sends back {tone:.0%} of the light) and no light comes from behind: the shadow side runs into a dark backdrop', 'Add a rim, studio.portrait(objects, rim=.5), or show a lighter backdrop with studio.sky_override'))
    cam = sc.camera
    if cam and (cam.matrix_world.translation - f['centre'] if cam.data.type != 'ORTHO' else cam.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized().dot(f['forward']) < -.17: notes.append(should('the camera looks at the back of this head: the light is on a face that the picture does not show', 'Turn the camera to the side the face looks to (azimuth= counts from -Y), or say where the face looks with front='))
    elif cam and cam.data.type == 'PERSP':
        eye = cam.matrix_world.translation; mid = (eye - f['centre']).length; near = f['depth'] / 2; fair = 6.5 * f['height']; swell = lambda d: d / max(d - near, 1e-6)
        if mid > near and swell(mid) / swell(fair) > 1.10: notes.append(should(f'the camera is {mid:.2g} m from this face: the nose is drawn {swell(mid) / swell(fair) - 1:.0%} larger against the ears than from the usual {fair:.2g} m of a portrait', "Step back and use a longer lens: studio.camera(objects, lens='face')"))
    finding.done(notes, '', 'shot_check.portrait', quiet, f'The light on this face ({skin.name}) is {r["name"]}.')
    if json: finding.write(json, notes)
    return notes


def _leaning(objs, cam):
    """How far apart the upright edges of a building lean in the picture, in degrees, or 0 for what is no building or was meant to be looked up at."""
    from bpy_extras.object_utils import world_to_camera_view
    P = _points(objs); high = max(p.z for p in P) - min(p.z for p in P); view = cam.matrix_world.to_3x3().normalized() @ Vector((0, 0, -1)); pitch = abs(math.degrees(math.asin(max(-1, min(1, view.z)))))
    if high < 2.5 or cam.data.type != 'PERSP' or not .5 < pitch < 25: return 0.0
    dg = bpy.context.evaluated_depsgraph_get(); upright = total = 0.0; best = None
    for o in objs:
        if o.type != 'MESH': continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); m = np.array(o.matrix_world); co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', ed); ev.to_mesh_clear(); d = co[ed[1::2]] - co[ed[::2]]; long = np.linalg.norm(d, axis=1); up = abs(d[:, 2]) > .999 * long
        total += float(long.sum()); upright += float(long[up & (long > .05 * high)].sum())
    if upright < min(.12 * total, 3 * high): return 0.0            # a box has four uprights; boards and tiles add level edges and take none away
    r = bpy.context.scene.render; asp = r.resolution_x * r.pixel_aspect_x / (r.resolution_y * r.pixel_aspect_y); lean = []
    for p in P[::max(1, len(P) // 200)]:
        a, b = (world_to_camera_view(bpy.context.scene, cam, p + Vector((0, 0, z))) for z in (0, high * .05))
        if a.z > 0 and b.z > 0: lean.append(math.degrees(math.atan2((b.x - a.x) * asp, b.y - a.y)))
    return max(lean) - min(lean) if lean else 0.0


def _layers(cam, sure=False):
    """The most see-through surfaces that lie behind one another in the picture, on a grid of 24 by 18 lines of sight."""
    import studio
    names = set(studio.see_through(sure))
    if not names or cam is None: return 0
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); m = cam.matrix_world; v = cam.data.view_frame(scene=sc); most = 0; x0, x1, y0, y1 = (f(p[i] for p in v) for i in (0, 1) for f in (min, max)); flat = cam.data.type == 'ORTHO'
    for j in range(18):
        for i in range(24):
            p = Vector((x0 + (x1 - x0) * (i + .5) / 24, y0 + (y1 - y0) * (j + .5) / 18, v[0].z)); at = m @ Vector((p.x, p.y, 0)) if flat else m.translation.copy(); way = (m.to_3x3() @ (Vector((0, 0, -1)) if flat else p)).normalized(); n = 0
            while n < 300:
                ok, where, _, _, o, _ = sc.ray_cast(dg, at, way)
                if not ok: break
                if o.visible_camera and not o.hide_render:
                    if o.name not in names: break
                    n += 1
                at = where + way * max((where - m.translation).length * 1e-5, 1e-6)
            most = max(most, n)
    return most


def _thick(m, o=None, ask=False):
    """(density per metre, does it also take light from the lamps) of the air in a material or a world; None when it holds none or a node tree that cannot be worked out. ask: True for the latter."""
    if o and o.get('air'): return o.get('density', 0.0), o['air'] == 'dust'
    nt = getattr(m, 'node_tree', None); out = next((n for n in nt.nodes if n.type in ('OUTPUT_MATERIAL', 'OUTPUT_WORLD') and n.is_active_output and n.inputs['Volume'].links), None) if nt else None
    if not out: return None
    grey = lambda v: .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; todo, total = [(out.inputs['Volume'].links[0].from_node, 1.0)], 0.0
    for _ in range(64):
        if not todo: break
        n, w = todo.pop(); d = n.inputs.get('Density')
        if d and d.links: return True if ask else None
        if n.type == 'VOLUME_SCATTER': total += w * d.default_value * grey(n.inputs['Color'].default_value)
        elif n.type == 'VOLUME_ABSORPTION': total += w * d.default_value * (1 - min(grey(n.inputs['Color'].default_value), 1))
        elif n.type == 'PRINCIPLED_VOLUME': c, a = min(grey(n.inputs['Color'].default_value), 1), max(grey(n.inputs['Absorption Color'].default_value), 0); total += w * d.default_value * (c + (1 - c) * max(0, 1 - math.sqrt(a)))
        elif n.type == 'VOLUME_COEFFICIENTS': total += w * (grey(n.inputs['Absorption Coefficients'].default_value) + grey(n.inputs['Scatter Coefficients'].default_value))
        elif n.type in ('ADD_SHADER', 'MIX_SHADER'):
            f = n.inputs[0]; k = [.5, .5] if n.type == 'MIX_SHADER' and f.links else [1 - f.default_value, f.default_value] if n.type == 'MIX_SHADER' else [1, 1]
            todo += [(l.from_node, w * x) for i, x in zip([i for i in n.inputs if i.type == 'SHADER'], k) for l in i.links]
    return None if ask else (total, True) if total > 0 else None


def _airs(but=()):
    """The things of the scene that hold air: [(object, its _thick, its evaluated self, the way into its space)]."""
    import studio
    on = studio.shown(); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.name not in on or o.name in but or not o.material_slots or o.name in _seen['hidden'] or not o.visible_get() or abs(o.matrix_world.determinant()) < 1e-18: continue
        k = next((x for x in (_thick(s.material, o) for s in o.material_slots if s.material) if x), None)
        if k and len(o.evaluated_get(dg).data.polygons): out.append((o, k, o.matrix_world.inverted()))
    return out


def _spans(a, b, lamps=False, airs=None):
    """The stretches of air between a and b, as [(depth, name, the share of the way at which it ends)]. lamps: for light on its way from a lamp, which the fog of air.py lets pass."""
    way = b - a; far = way.length; out = []; w = _thick(bpy.context.scene.world)
    if far < 1e-9: return out
    if w: out.append((w[0] * far, 'the world', 1.0))
    for o, k, inv in _airs() if airs is None else airs:
        if lamps and not k[1]: continue
        p, q = inv @ a, inv @ b; v = q - p; hits = [d / v.length for d in _crossed(o, p, v)]; inside = len(hits) % 2; hits = ([0.0] if inside else []) + hits           # where the line goes in and out
        for s, e in zip(hits[::2], hits[1::2]):
            e = min(e, 1.0); thin = 1.0
            if s >= e: continue
            if o.get('height'): zs = [a.z + way.z * (s + (e - s) * (i + .5) / 32) for i in range(32)]; thin = sum(math.exp(-max(z - o['low'], 0) / o['height']) for z in zs) / 32
            out.append((k[0] * far * (e - s) * thin, o.name, e))
    return out


def _air(a, b, lamps=False, airs=None):
    """How much of the light, 0 to 1, gets through the air of the scene from a to b, and the name of the thickest."""
    s = _spans(a, b, lamps, airs); return math.exp(-sum(x[0] for x in s)), max(s, key=lambda x: x[0])[1] if s else None


def _faces(objs, eye, n=48):
    """Points spread evenly over what the camera can see of these objects, not over their corners."""
    import studio
    out = []; rnd = np.random.default_rng(1)
    for o in objs:
        if o.type != 'MESH': continue
        P, T = studio._mesh(o)
        if not len(T): continue
        A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; N = np.cross(B - A, C - A); big = np.linalg.norm(N, axis=1) * (np.einsum('ij,ij->i', N, np.array(eye) - A) > 0); out.append((big, A, B, C))
    if not out or not sum(x[0].sum() for x in out): return []
    big, A, B, C = (np.concatenate([x[i] for x in out]) for i in range(4)); i = rnd.choice(len(big), n, p=big / big.sum()); u, v = rnd.random((2, n, 1)); flip = u + v > 1; u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v)
    return [Vector(p) for p in (A[i] + (B[i] - A[i]) * u + (C[i] - A[i]) * v).tolist()]


def _crossed(o, p, v):
    """The distances, in the object's own space, at which a line leaving p along v goes through its skin."""
    out = []; v = v.normalized(); at = p; run = 0.0
    for _ in range(64):
        ok, where, *_ = o.ray_cast(at, v)
        if not ok: break
        run += (where - at).length; out.append(run); at = where + v * 1e-5 * max(run, 1); run += 1e-5 * max(run, 1)
    return out


def _haze(cam, subject, lights):
    """Air that hides the subject, or takes its light away. What the subject holds itself, a drink or wax, is not air."""
    import studio
    notes = []; eye = cam.matrix_world.translation; w = _thick(bpy.context.scene.world); airs = _airs({o.name for o in subject})
    if w and any(o.data.type == 'SUN' and o.data.energy > 0 for o in lights): notes.append(must('the world is filled with air that has no end, and a sun shines from infinitely far: none of its light arrives', 'Take the volume off the world and put it in a box round the scene: air.fog(objects) does'))
    on = studio.shown(); mine = {o.name for o in subject}; dark = ['the world'] * bool(_thick(bpy.context.scene.world, ask=True)) + [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and o.name in on and o.name not in mine and not o.get('air') and any(s.material and _thick(s.material, ask=True) for s in o.material_slots)]
    if dark: notes.append(note(f'the air of {", ".join(dark[:3])} could not be read, for a pattern sets its density: how much it hides, and whether light gets through, was not checked', 'Render it small and look. air.fog(objects, patches=...) makes patchy fog that can be checked'))
    if not airs and not w: return notes
    C = _points(subject); P = _faces(subject, eye) or C[::max(1, len(C) // 24)]; got = [_air(eye, p, airs=airs) for p in P]; keep = sum(k for k, _ in got) / len(got); lost = sum(k < .05 for k, _ in got) / len(got); by = min(got, key=lambda x: x[0])[1]
    cure = 'Thin it: air.fog(objects, clear=.8) keeps 80 % of the contrast of the subject'
    if keep < .05: notes.append(must(f'the air hides the subject: {keep:.1%} of its contrast is left at this distance ({by})', cure))
    elif keep < .2: notes.append(should(f'the subject nearly drowns in the air: {keep:.0%} of its contrast is left ({by})', cure))
    elif lost > .4: notes.append(should(f'{by} hides {lost:.0%} of the subject', 'Move it, make it thinner, or show the subject from another side'))
    mid = sum(P, Vector()) / len(P); own = [x[0] for x in airs if x[0].get('light')]; sky = bpy.context.scene.world; plain = not (sky and sky.node_tree and any(p for _, p in _backgrounds(sky)))
    if own and plain and keep < .9:                         # under a sky model or a picture the light of the world is not known here
        white = _sky(sky)[0] * 2 + sum(_arrives(l, mid, None, None, 0) for l in lights if not l.get('air')) / math.pi; much = max(o['light'] for o in own)
        if much * (1 - keep) > .5 * white: notes.append(should(f'the air shines {much / max(white, 1e-6):.1f} times as bright as a white card in this light and washes the picture out', 'Give it a darker colour, air.fog(objects, color=...), or make it again after the light: it takes the colour of the sky, or of the room'))
    for o in lights:
        if o.data.energy <= 0 or w or o.get('air'): continue
        got, by = _air(mid, mid + (o.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized() * 1e5 if o.data.type == 'SUN' else o.matrix_world.translation.copy(), True, airs)
        if got < .4: notes.append(should(f'{by} lets {got:.0%} of the light of {o.name} through to the subject in Cycles, and all of it in Eevee: air that scatters light takes it away', 'Use air.fog, which leaves the light alone, or a smaller box', object=o.name))
    ev = bpy.context.scene.eevee; cycles = bpy.context.scene.render.engine == 'CYCLES'; far = max([(x[0].matrix_world @ Vector(c) - eye).length for x in airs for c in x[0].bound_box], default=0)
    if cycles and far > 1.01 * cam.data.clip_end: notes.append(should(f'there is air up to {far:.4g} m and the camera draws up to {cam.data.clip_end:.4g} m: Cycles leaves that air out before the sky, and hazes only the ground', 'Raise the clip end of the camera over that distance'))
    if not cycles and ev.use_volume_custom_range:
        near = [1 - math.exp(-sum(x[0] for x in _spans(eye, eye + (p - eye).normalized() * min(ev.volumetric_start, (p - eye).length), airs=airs))) for p in P[::4]] if ev.volumetric_start > 1.5 * cam.data.clip_start else [0]
        if sum(near) / len(near) > .05: notes.append(should(f'Eevee draws air from {ev.volumetric_start:.3g} m on, and {sum(near) / len(near):.0%} of what is seen should be lost before that', 'Lower the start of the volume range, or call air.fog again from where the camera is now'))
        low = next((x[0] for x in airs if x[0].get('height')), None); way = mid - eye; down = abs(way.z) / max(way.length, 1e-6)
        if low and down > .05 and keep < .9:                 # the exposure of a slice is taken at one place in it: longer than the layer, it steps over it
            a, b = ev.volumetric_start, max(ev.volumetric_end, 1.01 * ev.volumetric_start); d = 4 * max(1 - ev.volumetric_sample_distribution, .01); bend = 2 ** min(1 / d, 60); y = (1 - (b - a * bend) / (b - a)) / a; x = (b - a * bend) / (b - a); z = min(way.length, b); slice_ = abs(z * y + x) * math.log(2) / abs(d * y) / ev.volumetric_samples
            if slice_ > .8 * low['height'] / down: notes.append(should(f'the slices of air in Eevee are {slice_:.2g} m long at the subject, too long for fog that lies {low["height"]:.2g} m high: it comes out thinner than asked', 'Raise the volume samples, bring the end of the volume range nearer, or take Cycles'))
        end = max((s[2] * (p - eye).length for p in P for s in _spans(eye, p, airs=airs) if s[0] > .02), default=0)
        if ev.volumetric_end < .9 * end: notes.append(should(f'Eevee draws air up to {ev.volumetric_end:.3g} m and there is air before the subject up to {end:.3g} m', 'Raise the end of the volume range, or switch the custom range off'))
    return notes


def _lets(o):
    """Does light come through it: paper, wax, glass?"""
    import studio
    return any(k.type in ('BSDF_TRANSLUCENT', 'BSDF_GLASS', 'BSDF_REFRACTION', 'BSDF_TRANSPARENT', 'SUBSURFACE_SCATTERING') for s in o.material_slots if s.material for k, *_ in studio.shaders(s.material))


def _shut_in(lamp, others, sure=True):
    """The name of the closed thing (or things, a bulb on its socket) that a lamp sits in, so that no light gets out: a bulb, a wall. A room that others (points) stand in too does not count, nor paper, wax and milk glass.
    sure: others holds the subject. When it does not, only what closes tightly round the lamp counts."""
    import studio
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); m = lamp.matrix_world; p = m.translation; names = set(); L = lamp.data; far = 0.0; turn = m.to_3x3().normalized()
    if L.type == 'SUN' or not L.use_shadow: return None
    low = math.cos(L.spot_size / 2) if L.type == 'SPOT' else 0.0 if L.type == 'AREA' else -1.0; n = 200                                     # only the ways that the lamp shines
    for i in range(n):
        z = low + (1 - low) * (i + .5) / n; a = i * 2.39996; v = Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z)); v = turn @ (Vector((v.x, v.y, -v.z)) if L.type in ('SPOT', 'AREA') else v); at = p; name = None
        for _ in range(6):
            ok, where, _, face, o, _ = sc.ray_cast(dg, at, v)
            if not ok: return None
            if not _through(o) and not _clear(o, face) and _linked(lamp, o.name, True): name = o.name; far = max(far, (where - p).length); break
            at = where + v * max((where - p).length, 1e-3) * 1e-4
        if not name: return None
        names.add(name)
    if len(names) > 1:                                      # a bulb on its socket: two things that together close tightly round the lamp
        some = [sc.objects.get(n) for n in sorted(names)]
        if len(names) > 4 or not others or far <= L.shadow_soft_size and L.type in ('POINT', 'SPOT') or any(far > .2 * (x - p).length for x in others) or any(not o or _lets(o) for o in some): return None
        return ', '.join(o.name for o in some)
    o = sc.objects.get(names.pop())
    if not o or L.type in ('POINT', 'SPOT') and far <= L.shadow_soft_size: return None                                                       # a lamp larger than the thing in its middle
    if _lets(o): return None
    inv = o.matrix_world.inverted() if abs(o.matrix_world.determinant()) > 1e-18 else None
    if not inv or not o.visible_get(): return None
    q = inv @ p
    for x in others:
        if not sure and far > .2 * (x - p).length: return None
        v = inv @ x - q; n = sum(d < v.length for d in _crossed(o, q, v)) if v.length > 1e-9 else 0
        if n == 0: return None
    return o.name


def _glows(o):
    """How strongly the brightest face of an object glows. Materials that no face has do not count."""
    import studio
    best = 0.0; used = None
    if o.type == 'MESH' and len(o.material_slots) > 1: K = np.empty(len(o.data.polygons), np.int32); o.data.polygons.foreach_get('material_index', K); used = set(np.clip(K, 0, len(o.material_slots) - 1).tolist())
    for i, s in enumerate(o.material_slots):
        if not s.material or used is not None and i not in used: continue
        for n, _, value in studio.shaders(s.material):
            if n.type in ('EMISSION', 'BSDF_PRINCIPLED'): k = 'Emission ' if n.type == 'BSDF_PRINCIPLED' else ''; v, c = value(k + 'Strength'), value(k + 'Color'); best = max(best, (0 if v is None else v) * (.5 if c is None else max(c[:3])))
    return best


def _glowing(cam, subject, lights, own):
    """Things that are seen to glow and light nothing, or that burn out to white. own: the subject was named, so what glows in it, such as the eye of a robot, is part of it and no lamp."""
    import studio
    from bpy_extras.object_utils import world_to_camera_view
    idle = []; sc = bpy.context.scene; on = studio.shown(); notes = []; ex = 2 ** sc.view_settings.exposure; P = _points(subject); mid = sum(P, Vector()) / len(P); mine = {o.name for o in subject}; there = None; dg = bpy.context.evaluated_depsgraph_get(); eye = cam.matrix_world.translation
    for o in sc.objects:
        if o.type not in ('MESH', 'CURVE', 'FONT', 'SURFACE') or o.name not in on or o.get('studio') or not o.visible_camera or not o.material_slots: continue
        lit = _glows(o)
        if lit * ex < 1.15: continue                        # no brighter than white paper: a drawn colour, not a lamp
        box = [o.matrix_world @ Vector(c) for c in o.bound_box]; lo, hi = [Vector(f(p[i] for p in box) for i in range(3)) for f in (min, max)]; c = (lo + hi) / 2; seen = False
        for p in [c] + [c + (x - c) * .9 for x in box] + (_faces([o], eye, 24) if o.type == 'MESH' else []):
            q = world_to_camera_view(sc, cam, p)
            if q.z <= 0 or not (0 <= q.x <= 1 and 0 <= q.y <= 1): continue
            start = cam.matrix_world @ (cam.matrix_world.inverted() @ p * Vector((1, 1, 0))) if cam.data.type == 'ORTHO' else eye; v = p - start; at = start; left = v.length
            for _ in range(8):
                ok, where, _, face, hit, _ = sc.ray_cast(dg, at, v.normalized(), distance=max(left * (1 - 1e-4), 0))
                if not ok or hit.name == o.name: seen = True; break
                if hit.visible_camera and not hit.get('air') and not _clear(hit, face, True): break
                left -= (where - at).length + left * 1e-4; at = where + v.normalized() * left * 1e-4
            if seen: break
        if not seen: continue
        room = (hi - lo) * .5 + Vector((1, 1, 1)) * ((hi - lo).length * .1 + min((hi - lo).length * 1.5, .1)); Q = [world_to_camera_view(sc, cam, x) for x in box]; tiny = max(max(q[i] for q in Q) - min(q[i] for q in Q) for i in (0, 1)) < .015          # a flame has its lamp a little above it
        if lit * ex > 10 and sc.view_settings.view_transform == 'AgX': notes.append(note(f'{o.name} glows with strength {lit:.3g} and comes out flat white: its colour and form are lost', 'Between 1 and 4 it keeps its colour. Let a lamp in it do the lighting: rooms.practical(object, kind, [subject])', object=o.name))
        if own and o.name in mine or tiny: continue           # a status light, or lit windows far away, are not there to light the scene
        if any(all(abs((l.matrix_world.translation - c)[i]) <= room[i] for i in range(3)) for l in lights if l.data.type != 'SUN' and l.data.energy > 0): continue         # a lamp in it, or at it, does the lighting
        if there is None: there = math.pi * _sky(sc.world)[1] * .5 + sum(_arrives(l, mid, None, None, 0) for l in lights if l.data.energy > 0 and not l.get('air'))
        size = (hi - lo).length; d = 3 * size if o.name in mine else max((mid - c).length, size); V, T = studio._mesh(o); skin = float(np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1).sum()) / 2 if len(T) else 0.0; gives = 0.0 if sc.render.engine != 'CYCLES' or not o.visible_diffuse else min(lit * skin / 2 / d ** 2, math.pi * lit)          # half its skin at most is turned to one side
        if gives < .05 * max(there, 1.0): idle.append((o.name, gives))
    if idle:                                                # a facade has a hundred lit windows: one finding for all of them
        first, gives = idle[0]; many = len(idle) > 1; who = f'{first} is seen to glow and lights nothing' if not many else f'{len(idle)} things are seen to glow and light nothing ({", ".join(n for n, _ in idle[:3])}{", ..." if len(idle) > 3 else ""})'
        notes.append(should(who + (': in Eevee what glows gives next to no light' if sc.render.engine != 'CYCLES' else f': it gives {gives:.2g} W/m2 where the rest gives {there:.2g}' if not many else f': the first gives {gives:.2g} W/m2 where the rest gives {there:.2g}'), f'Put a lamp in {"it" if not many else "those that should light the scene"} that does the lighting: rooms.practical({first}, "bulb", [subject])', object=first))
    return notes


def _flashes():
    """Lamps and glowing things that go dark and bright again, by a fifth of their best, more than three times in one second: by their strength, the colour of a lamp, or by being hidden from the render."""
    import rooms, studio
    sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base; notes = []; on = studio.shown(); todo = []; grey = (.2126, .7152, .0722)
    def seen(o): return [(c, lambda v: 1.0 - (v > .5)) for c in rooms.curves(o) if c.data_path == 'hide_render']
    for o in sc.objects:
        if o.get('air') or not (o.name in on or seen(o)): continue
        if o.type == 'LIGHT':
            parts = seen(o) + [(c, lambda v: v) for c in rooms.curves(o.data) if c.data_path == 'energy']; hue = {c.array_index: c for c in rooms.curves(o.data) if c.data_path == 'color'}
            if hue: parts.append((list(hue.values()), lambda f, o=o, hue=hue: sum(w * (hue[i].evaluate(f) if i in hue else o.data.color[i]) for i, w in enumerate(grey))))
            if parts: todo.append((o.name, parts))
        elif o.material_slots:
            hides = seen(o)
            for m in {s.material for s in o.material_slots if s.material and s.material.node_tree}:
                strengths = [c for c in rooms.curves(m.node_tree) if c.data_path.endswith('default_value') and _names(m.node_tree, c)]
                for c in strengths: todo.append((o.name, hides + [(c, lambda v: v)]))
                if hides and not strengths and _glows(o) > 1.15: todo.append((o.name, hides))
    said = set()
    for name, parts in todo:
        if name in said: continue
        C = [c for p, _ in parts for c in (p if isinstance(p, list) else [p])]; a, b = min(int(c.range()[0]) for c in C), max(int(c.range()[1]) for c in C)
        if any(c.modifiers for c in C): a, b = min(a, sc.frame_start), max(b, sc.frame_end)
        V = []
        for f in range(a, min(b, a + 5000) + 1):
            v = 1.0
            for p, how in parts: v *= how(f) if isinstance(p, list) else how(p.evaluate(f))
            V.append(v)
        most = rooms.blinks(V, fps)
        if most > 3: said.add(name); notes.append(must(f'{name} flashes {most} times in one second: more than three can set off a seizure in people with photosensitive epilepsy', 'Slow it down, or let it waver instead of going out: rooms.flicker(lamp, "neon") stays under it', object=name))
    return notes


def _names(tree, c):
    """Does a curve of a node tree set the strength of something that glows?"""
    try: return tree.path_resolve(c.data_path.rsplit('.', 1)[0]).name in ('Emission Strength', 'Strength')
    except ValueError: return False


def _sunset(cam, subject):
    """The sun disc of studio.sunset, when the picture does not show it."""
    import studio
    from bpy_extras.object_utils import world_to_camera_view
    on = studio.shown(); o = next((o for o in bpy.context.scene.objects if 'sun disc' in o and o.name in on), None)
    if o is None: return []
    P = _points(subject); tall = max(p.z for p in P) - min(p.z for p in P); high = 1.6 if tall > 1.5 else .4 * tall         # the eyes of a person, or low beside something small
    at = o.matrix_world.translation; p = world_to_camera_view(bpy.context.scene, cam, at); aim = f'studio.camera(objects, azimuth={(o["sun disc"] - 165) % 360:.0f}, margin=2.4, thirds=(-.18, 0), eye_height={high:.2g})'
    if p.z < 0 or not (0 < p.x < 1 and 0 < p.y < 1): return [note('the sun of this sunset is outside the picture', f'Look toward it, past the subject: {aim}')]
    eye = cam.matrix_world.translation; way = at - eye; ok, _, _, _, hit, _ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), eye, way.normalized(), distance=way.length * .999)
    return [note(f'{hit.name} hides the sun of this sunset', f'Move the subject aside: {aim}. Leave it when the glow round the outline is the point')] if ok and hit != o and hit.visible_camera else []


def check(objs=None, final=False, quiet=False, json=None):
    """objs: the subject. Without it everything visible is taken for the subject, walls included, so what depends on where the subject is
    can only be a guess: a wall behind the camera is then a note, not a must fix.
    final=True: also what only matters for the finished picture (full size, enough samples)."""
    import studio, rooms
    sc = bpy.context.scene; bpy.context.view_layer.update(); notes = _unseen(); cam = sc.camera; _look()
    subject = _subject(objs); sure = must if objs else note
    if not subject: notes.append(must('nothing to render: no visible mesh in the scene', 'Turn on the camera icon of the objects that should show'))
    if cam is None: notes.append(must('no camera', 'add one with studio.camera(objects), which frames the subject by itself'))
    elif subject and frame(subject, cam) is None: notes.append(note('where the subject stands in the frame cannot be told: what is left has no points of its own, only copies', 'name the subject: check(objects)'))
    elif subject:
        f = frame(subject, cam); d = cam.data
        if f['behind'] and objs: notes.append(must('part of the subject is behind the camera: the camera is inside or too close', 'Reframe with studio.camera'))
        elif f['behind']: notes.append(note('part of what is visible is behind the camera: right for a camera in a room, wrong when it stands inside the subject', 'Name the subject, check(objects), to have its place in the frame checked'))
        elif f['right'] < 0 or f['left'] > 1 or f['top'] < 0 or f['bottom'] > 1: notes.append(must('the subject is outside the frame: the picture will show only background', 'Reframe with studio.camera'))
        else:
            cut = [side for side, v in (('left', -f['left']), ('right', f['right'] - 1), ('bottom', -f['bottom']), ('top', f['top'] - 1)) if v > 0.01]
            if cut: notes.append(should(f'the subject is cut off at the {" and ".join(cut)} of the frame', 'widen the margin, unless the crop is meant'))
            if f['fill'] < 0.25: notes.append(should(f'the subject takes only {f["fill"]:.0%} of the frame: move in, most of the picture is empty'))
        if f['near'] > 0 and (f['near'] < d.clip_start or f['far'] > d.clip_end): notes.append(sure(f'the camera only draws from {d.clip_start:g} to {d.clip_end:g} m and the subject lies from {f["near"]:.3g} to {f["far"]:.3g} m: part of it is sliced away', 'Set clip start and end around the subject'))
        if max(abs(s - 1) for s in cam.matrix_world.to_scale()) > 1e-3: notes.append(should('the camera is scaled: focus distance and the size of the blur are measured wrong', 'Set its scale to 1'))
        if d.dof.use_dof and not f['behind']:
            dist = d.dof.focus_distance if d.dof.focus_object is None else (cam.matrix_world.inverted() @ d.dof.focus_object.matrix_world.translation).length
            if not (f['near'] * 0.9 <= dist <= f['far'] * 1.1): notes.append(must(f'focus is set to {dist:.3g} m and the subject lies from {f["near"]:.3g} to {f["far"]:.3g} m: it will be blurred', 'Focus on the subject (studio.camera(..., fstop=...) does)'))
            elif d.dof.aperture_fstop < 1.0 and d.type == 'PERSP': notes.append(note(f'f/{d.dof.aperture_fstop:g} is wider than real lenses: the subject looks like a miniature', 'Use f/2 to f/8'))
        if d.type == 'PERSP' and d.lens < 20: notes.append(should(f'a {d.lens:g} mm lens stretches whatever is near the edge', 'Use 50 to 85 mm for objects and people, 24 to 35 for rooms'))
        lean = _leaning(subject, cam) if not f['behind'] else 0
        if lean > 1.5: notes.append(note(f'the upright edges of this subject lean {lean:.0f} degrees toward each other: the camera is tilted', 'Hold it level and shift the lens: studio.camera(objects, eye_height=1.6). Leave it when the tilt is the point of the picture'))
        notes += _sunset(cam, subject)
        lit = studio.lamps(); notes += _haze(cam, subject, lit) + _glowing(cam, subject, lit, bool(objs))
    on = studio.shown(); lights = [o for o in sc.objects if o.type == 'LIGHT' and o.name in on]
    _, glow, loud = _sky(sc.world); P = _points(subject) or [Vector()]; mid = sum(P, Vector()) / len(P); shine, by_what = _shining(subject, mid); shining = shine > .1
    if not any(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(must('no light to speak of: the render will be black or nearly', 'Start with studio.three_point(objects) or studio.softbox(objects)' + (f'. {by_what} glows, but too weakly to light the subject' if by_what else '')))
    notes += _flashes(); eyes = ([cam.matrix_world.translation] if cam else []) + ([mid] if objs else [])
    shut = 0                                                # lamps that something keeps from the subject
    for o in lights:
        L = o.data
        if o.get('air'): continue                           # it lights the air only
        if o.get('practical') and L.energy > 0 and (not o.parent or o.parent.name not in on): notes.append(should(f'{o.name} belongs to a bulb that ' + (f'does not show, {o.parent.name}' if o.parent else 'is gone') + ': it shines out of nothing', 'Delete the lamp or hide it too, or show the bulb', object=o.name))
        if L.energy <= 0 and not rooms.curves(L): notes.append(should(f'{o.name} has strength 0: it does nothing', 'Give it strength or delete it', object=o.name))
        inside = _shut_in(o, eyes, bool(objs)) if L.energy > 0 and eyes else None
        if inside: shut += 1; notes.append(should(f'{o.name} is shut in by {inside}: no straight line leads out. This is read from geometry, not from brightness, but unless the material lets light through none gets out', f'Move it out, or let its light pass: rooms.past(lamp, [{inside}]). For a bulb that shows: rooms.practical(bulb, "bulb", [subject])', object=o.name)); continue
        if L.type == 'SUN' and L.energy > 20: notes.append(must(f'{o.name} is a sun with strength {L.energy:g}. A sun is measured in watts per square metre, not watts: {L.energy:g} burns the picture white', 'Give it 2 to 6, which is daylight', object=o.name))
        if L.type in ('POINT', 'SPOT', 'AREA') and subject:
            dist = min((o.matrix_world.translation - p).length for p in _points(subject)[::8] or [Vector()])
            if 0 < L.energy < 0.3 * dist * dist: notes.append(should(f'{o.name} has {L.energy:g} W at {dist:.2g} m from the subject: too weak to see', 'Lamps need tens to thousands of watts, growing with the square of the distance', object=o.name))
        if subject and L.energy > 0 and L.use_shadow:
            by = _blocked(o, subject)
            if not any(_linked(o, x.name) for x in subject): shut += 1            # light linking keeps it for something else, on purpose
            elif by: shut += 1; notes.append(should(f'{o.name} cannot reach the subject: {by} is in the way. This is read from straight lines, not from brightness: what bounces or shines through may still light it, or nothing may', 'Move the light to the open side, or drop the backdrop for outdoor light' + _pane(by), object=o.name))
        if L.type in ('POINT', 'SPOT') and L.shadow_soft_size < 1e-4: notes.append(should(f'{o.name} has size 0: shadows come out razor sharp, which no real lamp gives', 'Give it a radius', object=o.name))
        if max(abs(s) for s in o.matrix_world.to_scale()) > 1.001 and L.type == 'AREA': notes.append(should(f'{o.name} is an area light enlarged by scale', 'set its size instead, or the strength no longer matches', object=o.name))
    if shut and shut == sum(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(should('no lamp reaches the subject in a straight line and nothing else gives light: the picture may come out black', 'Render it small and look at the brightness before the final render'))
    many = len({(o.parent or o).name if o.get('practical') else o.name for o in lights if o.data.energy > 0 and o.data.use_shadow and not o.get('air')})           # the lamps in one neon pipe are one light
    if many > 6: notes.append(note(f'{many} lights cast shadows: several shadows from one object look staged', 'Three lights are enough for most subjects'))
    if loud > 3 and lights: notes.append(should(f'the world shines with strength {loud:.2g}: it washes out every shadow the lights make', 'Keep it under 1 when lamps do the work'))
    r = sc.render; v = sc.view_settings
    if r.engine == 'CYCLES':
        cy = sc.cycles
        if not cy.use_denoising and cy.samples < 512: notes.append(should(f'{cy.samples} samples with no denoiser: the picture will be grainy', 'Turn denoising on (studio.settings does)'))
        if final and cy.samples < 128: notes.append(should(f'{cy.samples} samples is a preview setting', 'use studio.settings("final")'))
        deep, may = _layers(cam, True), _layers(cam)
        if deep <= cy.transparent_max_bounces < may: notes.append(note(f'{may} surfaces with a see-through material lie behind one another and light passes {cy.transparent_max_bounces}: where a picture leaves them clear, what is behind them may render black', f'Raise the transparent bounces to {2 * may} if you see black patches between leaves'))
        elif cy.transparent_max_bounces < 2 * deep and deep <= cy.transparent_max_bounces: notes.append(note(f'{deep} see-through surfaces lie behind one another and light passes {cy.transparent_max_bounces}: it has to come in through them and out again, so what is behind them renders too dark', f'Raise the transparent bounces to {2 * deep} or more'))
        if deep > cy.transparent_max_bounces: notes.append(should(f'{deep} see-through surfaces lie behind one another and light passes {cy.transparent_max_bounces}: what is behind them renders black', f'Raise the transparent bounces to {2 * deep} or more, for the way in and out (studio.settings sets 64 when there are alpha cards)'))
        if cy.use_denoising and cy.samples < 16: notes.append(should(f'{cy.samples} samples is too few even for the denoiser: detail turns to smears', 'Use at least 24'))
    if final and r.resolution_percentage < 100: notes.append(should(f'the render size is at {r.resolution_percentage} %: the picture will be {r.resolution_x * r.resolution_percentage // 100} pixels wide, not {r.resolution_x}'))
    if r.film_transparent and r.image_settings.color_mode != 'RGBA' and r.image_settings.file_format in ('PNG', 'OPEN_EXR', 'TIFF', 'WEBP'): notes.append(must('the background is set transparent but the file keeps no alpha', 'set the colour mode to RGBA, or the background saves as black'))
    if r.film_transparent and r.image_settings.file_format == 'JPEG': notes.append(must('JPEG cannot store a transparent background', 'save PNG or WebP'))
    if abs(v.exposure) > 3: notes.append(should(f'exposure is {v.exposure:+.1f} stops: a setup that needs this much has lights of the wrong strength', 'Fix the lights and bring exposure back near 0'))
    if abs(v.gamma - 1) > 0.01: notes.append(should(f'gamma is {v.gamma:g}', 'leave it at 1 and change contrast with the look, or colours shift'))
    finding.done(notes, '', 'shot_check.check', quiet, 'The shot is ready to render.')
    if json: finding.write(json, notes)                     # with the stamp (finding.py)
    return notes


if __name__ == '__main__':
    finding.command(check)
