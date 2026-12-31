"""Find what will waste a render before it starts: a subject out of frame or out of focus, lights that do nothing or burn everything, settings
that give noise, a grey veil or the wrong file. Takes a second; a final render takes minutes.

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


def _subject(objs):
    sc = bpy.context.scene
    return list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render and o.name not in ('sweep', 'ground', 'floor', 'backdrop')]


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
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); P = _points(subject); names = {o.name for o in subject}; hit_by = {}
    if not P: return None
    size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)) or 1.0
    for p in P[::max(1, len(P) // 60)]:
        if light.data.type == 'SUN': way, reach = light.matrix_world.to_3x3() @ Vector((0, 0, 1)), 1e6
        else: way = light.matrix_world.translation - p; reach = way.length
        way = way.normalized(); at = p + way * size * 1e-3
        for _ in range(8):                                  # walk through the subject's own far side: only something else counts as in the way
            ok, where, _, _, obj, _ = sc.ray_cast(dg, at, way, distance=max(reach - (at - p).length, 0))
            if not ok: return None
            if obj.name not in names and not _through(obj): hit_by[obj.name] = hit_by.get(obj.name, 0) + 1; break
            at = where + way * size * 1e-3
    return max(hit_by, key=hit_by.get) if hit_by else None


def _sky(world):
    """(light on a wall from a plain world, its strength as the checks read it). A sky or a picture has a brightness of its own that is not known here: 0 for the first."""
    if not world: return 0.0, 0.0
    if not world.node_tree: return max(world.color[:3]) / 2, max(world.color[:3])
    glow = plain = 0.0; seen = {l.from_node for l in world.node_tree.links}
    for n in world.node_tree.nodes:
        if n.type == 'BACKGROUND' and n.outputs[0].is_linked:
            s = n.inputs[1].default_value; glow = max(glow, s * (1 if n.inputs[0].is_linked else max(n.inputs[0].default_value[:3])))
            if not any(x.type in ('TEX_SKY', 'TEX_ENVIRONMENT', 'TEX_IMAGE') for x in seen): plain = max(plain, s * (.5 if n.inputs[0].is_linked else max(n.inputs[0].default_value[:3])))
    return plain / 2, glow


def _through(o): return bool(o.get('studio')) and not o.get('card') or not o.visible_shadow or o.hide_render      # throws no shadow, or a dappled one that is meant


def _open(dg, a, way, reach, step):
    """True when nothing that throws a shadow stands between a and the light."""
    at, left = a + way * step, reach - step
    for _ in range(12):
        ok, where, _, _, obj, _ = bpy.context.scene.ray_cast(dg, at, way, distance=max(left, 0))
        if not ok: return True
        if not _through(obj): return False
        left -= (where - at).length + step; at = where + way * step
    return True


def _spots(o):
    """Points spread over a lamp, so that a soft light throws a soft shadow: [(place, or None for a sun, direction toward the light or None)]."""
    L, m = o.data, o.matrix_world; ring = [(0, 0)] + [(.35 * math.cos(k * 1.0472), .35 * math.sin(k * 1.0472)) for k in range(6)]
    if L.type == 'SUN': return [(None, (m.to_3x3() @ Vector((math.tan(L.angle / 2) * 2 * x, math.tan(L.angle / 2) * 2 * y, 1))).normalized()) for x, y in ring]
    if L.type == 'AREA': return [(m @ Vector((L.size * x, (L.size_y if L.shape in ('RECTANGLE', 'ELLIPSE') else L.size) * y, 0)), None) for x, y in ring]
    face = (m.translation - Vector()).to_track_quat('Z', 'Y'); return [(m.translation + face @ Vector((2 * L.shadow_soft_size * x, 2 * L.shadow_soft_size * y, 0)), None) for x, y in ring]


def _arrives(o, p, n, dg, step):
    """Light from one lamp on a point of a surface, in watts per square metre (n None: on something that faces the lamp, shadows left out)."""
    L, m = o.data, o.matrix_world; total = 0.0; spots = _spots(o)
    k = L.energy * 2 ** L.exposure * sum(c * w for c, w in zip(L.color, (.2126, .7152, .0722)))
    for at, way in spots if n else spots[:1]:
        d = 1.0 if at is None else (at - p).length; way = way or (at - p) / d; cos = 1.0 if n is None else way.dot(n)
        if cos <= 0: continue
        if L.type == 'SUN': e = k
        elif L.type == 'AREA': e = k / (math.pi * d * d) * max(0.0, (m.to_3x3().normalized() @ Vector((0, 0, 1))).dot(way))
        else: e = k / (4 * math.pi ** 2 * d * d) * (L.type != 'SPOT' or (m.to_3x3().normalized() @ Vector((0, 0, 1))).dot(way) > math.cos(L.spot_size / 2))
        if e and (n is None or _open(dg, p, way, 1e6 if at is None else d, step)): total += e * cos
    return total / (len(spots) if n else 1)


def _lit_map(objs, f, lamps, n=48):
    """The face from the front as n by n points (row 0 at the crown), and what each lamp gives there: (place forward, [light per lamp]). nan: no face there."""
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene; names = {o.name for o in objs}; step = f['height'] * 1e-3
    fwd = np.full((n, n), np.nan); E = np.full((len(lamps), n, n), np.nan)
    for j in range(n):
        for i in range(n):
            a = f['centre'] + f['left'] * ((i + .5) / n - .5) * f['width'] + f['up'] * (.5 - (j + .5) / n) * f['height'] + f['forward'] * f['depth']
            ok, p, nor, _, o, _ = sc.ray_cast(dg, a, -f['forward'], distance=f['depth'] * 2)
            if not ok or o.name not in names: continue                     # hair, a hat or glasses in front: no skin to judge here, though they still throw their shadow
            fwd[j, i] = (p - f['centre']).dot(f['forward'])
            for k, l in enumerate(lamps): E[k, j, i] = _arrives(l, p, nor, dg, step)
    return fwd, E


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
    cheek, in face widths. contrast: light on the lit side against light in the shadows. front and head are those of studio.face."""
    import studio
    sc = bpy.context.scene; bpy.context.view_layer.update(); objs = [o for o in _subject(objs) if o.type == 'MESH']; f = studio.face(objs, front, head); c, w = f['centre'], f['width']
    lamps = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render and o.data.energy > 0]; out = {'name': 'none', 'key': None, 'triangle': None, 'contrast': None, 'relief': None}
    if not lamps: return out
    free = [_arrives(o, c, None, None, 0) for o in lamps]; toward = [_spots(o)[0][1] or (o.matrix_world.translation - c).normalized() for o in lamps]
    turn = [(math.degrees(math.atan2(d.dot(f['left']), d.dot(f['forward']))), math.degrees(math.asin(max(-1, min(1, d.dot(f['up'])))))) for d in toward]
    fore = [k for k, (a, _) in enumerate(turn) if abs(a) <= 100]; rear = [k for k in range(len(lamps)) if k not in fore]; best = lambda ks: max((free[k] for k in ks), default=0.0)
    if best(rear) > 2 * best(fore):
        k = max(rear, key=lambda i: free[i]); return {**out, 'name': 'back', 'key': lamps[k].name, 'azimuth': turn[k][0], 'elevation': turn[k][1], 'side': 1 if turn[k][0] > 0 else -1}
    fwd, E = _lit_map(objs, f, lamps); n = len(fwd); skin = ~np.isnan(fwd)
    if skin.sum() < 40: return out
    mean = [float(np.nanmean(e)) for e in E]; k = max((i for i in range(len(lamps)) if mean[i] >= .25 * max(mean)), key=lambda i: free[i]); key = np.nan_to_num(E[k]); az, el = turn[k]; side = 1 if az > 0 else -1
    x = np.tile((np.arange(n) + .5) / n - .5, (n, 1)) * side; z = ((.5 - (np.arange(n) + .5) / n) * f['height'] / w)[:, None].repeat(n, 1)            # both in face widths; x grows toward the key
    top = f['height'] / w / 2; tall = min(f['height'] / w, 1.6); nose = np.where(skin & (abs(x) < .12) & (z < top - .35 * tall) & (z > top - .8 * tall), fwd, -np.inf)
    tj, ti = np.unravel_index(np.argmax(nose), nose.shape); zt = z[tj, ti]; beside = fwd[tj][abs(abs(x[tj]) - .2) < .04]; relief = float((nose[tj, ti] - np.nanmean(beside)) / w) if np.isfinite(nose[tj, ti]) and beside.size else 0.0
    lit = skin & (key > .12 * np.percentile(key[skin], 98)); band = skin & (z < zt + .30) & (z > zt - .55)          # from the eyes down to the chin
    cheek = lambda s: skin & (abs(x * s - .24) < .13) & (abs(z - zt - .08) < .22); share = lambda m: float(lit[m].mean()) if m.any() else 0.0
    near, far = share(cheek(1)), share(cheek(-1)); under = band & ~lit & (abs(x) < .22) & (z < zt + .04) & (z > zt - .24)
    rest = np.nansum(np.delete(E, k, 0), 0) + math.pi * _sky(sc.world)[0]; dark = band & ~lit
    out.update(key=lamps[k].name, azimuth=az, elevation=el, side=side, relief=relief, near=near, far=far, contrast=float((key + rest)[band & lit].mean() / max(rest[dark].mean(), 1e-9)) if dark.any() and (band & lit).any() else None)
    P = _patches(lit & band); names, counts = np.unique(P[cheek(-1) & (P > 0)], return_counts=True); alone = False
    if len(names):
        big = names[np.argmax(counts)]; alone = not (P[cheek(1)] == big).any()                         # the light on the far cheek does not touch the lit side: an island
        J, I = np.nonzero(P == big); tri = ((I.max() - I.min() + 1) / n, (J.max() - J.min() + 1) / n * f['height'] / w)
    if near < .4 and far < .4: return out
    if abs(az) <= 15:
        low = [i for i in fore if i != k and turn[i][1] < -15 and abs(turn[i][0]) < 40]
        out['name'] = 'flat' if under.sum() < 4 or el < 10 else 'clamshell' if low and max(free[i] for i in low) > .15 * free[k] else 'butterfly'
    elif far < .06: out['name'] = 'split'
    elif alone: out['name'], out['triangle'] = 'rembrandt', tri
    else: out['name'] = 'loop' if under.any() else 'flat'
    return out


def _asked(p): return {'loop': 'Move the key to 30 to 40 degrees from the nose and a little above the eyes', 'rembrandt': 'Move the key to 45 to 55 degrees from the nose and 45 above the eyes, until the shadow of the nose meets the shadow of the cheek',
                       'butterfly': 'Put the key straight in front and raise it to 45 degrees', 'clamshell': 'Put the key straight in front and 45 degrees up, and a light a quarter as strong below the chin',
                       'split': 'Move the key to 90 degrees from the nose', 'back': 'Put the strong light behind the head and leave under half of it in front'}[p]


def portrait(objs=None, asked=None, front=None, head=None, quiet=False, json=None):
    """Look at the light on a face, and at the camera's distance from it. asked: the pattern that was wanted (studio.PATTERNS); without it the check only says what
    spoils any portrait. Name the pattern that is there with pattern(objs), which gives the angles and the numbers behind this."""
    import studio
    sc = bpy.context.scene; r = pattern(objs, front, head); f = studio.face([o for o in _subject(objs) if o.type == 'MESH'], front, head); notes = []
    if asked is not None and asked not in studio.PATTERNS: raise ValueError(f'portrait: no pattern "{asked}". There are: {", ".join(studio.PATTERNS)}')
    if not r['key']: notes.append(must('no lamp lights this face', 'Start with studio.portrait(objects)'))
    elif asked and r['name'] != asked: notes.append(should(f'the light on this face is {"no named pattern" if r["name"] == "none" else r["name"]}, not {asked}', _asked(asked)))
    if asked == 'rembrandt' and r['name'] != asked and r['relief'] is not None and r['relief'] < .10: notes.append(note(f'the nose stands out {max(r["relief"], 0):.0%} of the width of the face (an adult: about 18 %): at the usual angles its shadow falls short of the shadow of the cheek', 'Turn the key further, 55 to 65 degrees round and 30 up. If the triangle still does not come, take loop, butterfly or split, which work on a flat face'))
    if r.get('elevation', 0) < -10 and r['name'] != 'back': notes.append(should('the key shines up from below the face: the shadows stand on their head, as in a horror film', 'Raise the key above the eyes, unless that is the story'))
    if r['contrast'] and r['contrast'] < 2: notes.append(should(f'the shadows of the face get more than half of the light that the lit side gets ({r["contrast"]:.1f} to 1): the pattern washes out', 'Lower the fill or the world: a fill is at most half of the key'))
    cam = sc.camera
    if cam and cam.data.type == 'PERSP':
        eye = cam.matrix_world.translation; mid = (eye - f['centre']).length; near = f['depth'] / 2; fair = 6.5 * f['height']; swell = lambda d: d / max(d - near, 1e-6)
        if mid > near and swell(mid) / swell(fair) > 1.10: notes.append(should(f'the camera is {mid:.2g} m from this face: the nose is drawn {swell(mid) / swell(fair) - 1:.0%} larger against the ears than from the usual {fair:.2g} m of a portrait', "Step back and use a longer lens: studio.camera(objects, lens='face')"))
    finding.done(notes, '', 'shot_check.portrait', quiet, f'The light on this face is {r["name"]}.')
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


def _layers(cam):
    """The most see-through surfaces that lie behind one another in the picture, on a grid of 24 by 18 lines of sight."""
    import studio
    names = set(studio.see_through())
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


def check(objs=None, final=False, quiet=False, json=None):
    """objs: the subject. Without it everything visible is taken for the subject, walls included, so what depends on where the subject is
    can only be a guess: a wall behind the camera is then a note, not a must fix.
    final=True: also what only matters for the finished picture (full size, enough samples)."""
    sc = bpy.context.scene; notes = []; bpy.context.view_layer.update(); cam = sc.camera
    subject = _subject(objs); sure = must if objs else note
    if not subject: notes.append(must('nothing to render: no visible mesh in the scene', 'Turn on the camera icon of the objects that should show'))
    if cam is None: notes.append(must('no camera', 'add one with studio.camera(objects), which frames the subject by itself'))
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
        if lean > 1.5: notes.append(note(f'the upright edges of this building lean {lean:.0f} degrees toward each other: the camera is tilted', 'Hold it level and shift the lens: studio.camera(objects, eye_height=1.6). Leave it when the tilt is the point of the picture'))
    lights = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]
    glow = _sky(sc.world)[1]
    shining = any(s.material and s.material.node_tree and any(n.type in ('EMISSION', 'BACKGROUND') for n in s.material.node_tree.nodes) for o in sc.objects if o.type == 'MESH' for s in o.material_slots)
    if not any(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(must('no light to speak of: the render will be black or nearly', 'Start with studio.three_point(objects) or studio.softbox(objects)'))
    shut = 0                                                # lamps that something keeps from the subject
    for o in lights:
        L = o.data
        if L.energy <= 0: notes.append(should(f'{o.name} has strength 0: it does nothing', 'Give it strength or delete it', object=o.name))
        if L.type == 'SUN' and L.energy > 20: notes.append(must(f'{o.name} is a sun with strength {L.energy:g}. A sun is measured in watts per square metre, not watts: {L.energy:g} burns the picture white', 'Give it 2 to 6, which is daylight', object=o.name))
        if L.type in ('POINT', 'SPOT', 'AREA') and subject:
            dist = min((o.matrix_world.translation - p).length for p in _points(subject)[::8] or [Vector()])
            if 0 < L.energy < 0.3 * dist * dist: notes.append(should(f'{o.name} has {L.energy:g} W at {dist:.2g} m from the subject: too weak to see', 'Lamps need tens to thousands of watts, growing with the square of the distance', object=o.name))
        if subject and L.energy > 0 and L.use_shadow:
            by = _blocked(o, subject)
            if by: shut += 1; notes.append(should(f'{o.name} cannot reach the subject: {by} is in the way. This is read from straight lines, not from brightness: what bounces or shines through may still light it, or nothing may', 'Move the light to the open side, or drop the backdrop for outdoor light', object=o.name))
        if L.type in ('POINT', 'SPOT') and L.shadow_soft_size < 1e-4: notes.append(should(f'{o.name} has size 0: shadows come out razor sharp, which no real lamp gives', 'Give it a radius', object=o.name))
        if max(abs(s) for s in o.matrix_world.to_scale()) > 1.001 and L.type == 'AREA': notes.append(should(f'{o.name} is an area light enlarged by scale', 'set its size instead, or the strength no longer matches', object=o.name))
    if shut and shut == sum(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(should('no lamp reaches the subject in a straight line and nothing else gives light: the picture may come out black', 'Render it small and look at the brightness before the final render'))
    if len([o for o in lights if o.data.energy > 0 and o.data.use_shadow]) > 6: notes.append(note(f'{len(lights)} lights cast shadows: several shadows from one object look staged', 'Three lights are enough for most subjects'))
    if glow > 3 and lights: notes.append(should(f'the world shines with strength {glow:.2g}: it washes out every shadow the lights make', 'Keep it under 1 when lamps do the work'))
    r = sc.render; v = sc.view_settings
    if r.engine == 'CYCLES':
        cy = sc.cycles
        if not cy.use_denoising and cy.samples < 512: notes.append(should(f'{cy.samples} samples with no denoiser: the picture will be grainy', 'Turn denoising on (studio.settings does)'))
        if final and cy.samples < 128: notes.append(should(f'{cy.samples} samples is a preview setting', 'use studio.settings("final")'))
        deep = _layers(cam)
        if cy.transparent_max_bounces < 2 * deep and deep <= cy.transparent_max_bounces: notes.append(note(f'{deep} see-through surfaces lie behind one another and light passes {cy.transparent_max_bounces}: it has to come in through them and out again, so what is behind them renders too dark', f'Raise the transparent bounces to {2 * deep} or more'))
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
