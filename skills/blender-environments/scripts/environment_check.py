"""What is wrong with an outdoor scene that a render hides, or shows too late.

    import environment_check as ec
    ec.check(camera)                    # every check below; findings with a severity (finding.py)
    ec.drawn(); ec.footing(); ec.horizon(camera); ec.backdrop(camera); ec.foreground(camera); ec.repeats(); ec.unseen(camera); ec.budget(faces=2e7); ec.sizes()

Run as a program: blender -b scene.blend -P environment_check.py -- --json out.json. No check changes the scene."""
import math, os, sys
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'environment_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Matrix, Vector
import finding, scene
from finding import must, should, note


def _camera(camera):
    camera = camera or bpy.context.scene.camera
    if camera is None: raise ValueError('there is no camera in the scene: give one')
    return camera


def _grounds(on=None):
    """The grounds of the scene: those given; else what scene.ground made and what a scatter was laid on."""
    if on is not None: return [on] if isinstance(on, bpy.types.Object) else list(on)
    here = bpy.context.scene.objects; made = [o for o in here if o.get('environment') == 'ground']
    return made + [g for g in dict.fromkeys(s.get('ground') for s in _scatters()) if g is not None and g not in made and here.get(g.name) == g]


def _shown(o): return not o.hide_render and o.visible_get()


def _scatters(): return [o for o in bpy.context.scene.objects if o.get('environment') == 'scatter' and o.visible_get()]


def _land():
    """The ground and patches that render, each as a tree of its own."""
    patches = [o for o in bpy.context.scene.objects if o.get('environment') == 'patch']
    return [scene.Surface(o) for o in _grounds() + patches if _shown(o)]


def _is_air(o):
    """A box that holds fog, mist or a shaft of light: rays of a check pass through it, as the camera does."""
    mats = [s.material for s in o.material_slots if s.material]
    def socket(m, name): return any(n.type == 'OUTPUT_MATERIAL' and n.inputs[name].is_linked for n in m.node_tree.nodes)
    return bool(mats) and all(socket(m, 'Volume') and not socket(m, 'Surface') for m in mats)


def _cast(eye, way, dg, reach=1e7):
    """The first thing a render would show along this ray, or None for the sky."""
    sc = bpy.context.scene; at = eye.copy()
    for _ in range(64):
        ok, where, _, face, obj, _ = sc.ray_cast(dg, at, way, distance=reach)
        if not ok: return None
        if not obj.original.hide_render and not _is_air(obj.original): return where, face, obj
        at = where + way * max(1e-4, (where - eye).length * 1e-6)
    return None


def horizon(camera=None, quiet=False):
    """Does the world end in the picture? A ray that goes down from the camera and meets nothing has passed the edge of the ground: there is sky
    below eye level, the line where the ground stops. Water, backdrops and anything else that renders count as ground."""
    camera = _camera(camera); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); corners = scene.frame_of(camera); out = []
    eye = camera.matrix_world.translation; P = []
    for u in np.linspace(.005, .995, 48):
        for v in np.linspace(.005, .995, 48): P.append((u, scene.ray(camera, u, v, corners)))
    if not corners[1]:                                         # the edge is often a band thinner than the grid: look just under eye level too
        from bpy_extras.object_utils import world_to_camera_view
        mid = scene.ray(camera, .5, .5, corners)[1]; a0 = math.atan2(mid.y, mid.x)
        for a in np.linspace(-1.4, 1.4, 113):
            for down in (.02, .08, .2, .45, .9, 1.8, 3.5):
                e = -math.radians(down); way = Vector((math.cos(a0 + a) * math.cos(e), math.sin(a0 + a) * math.cos(e), math.sin(e))); q = world_to_camera_view(bpy.context.scene, camera, eye + way * 10)
                if q.z > 0 and 0 <= q.x <= 1 and 0 <= q.y <= 1: P.append((q.x, (eye.copy(), way)))
    columns, open_ = set(), set(); land = _land()
    for u, (start, way) in P:
        k = min(23, int(u * 24)); columns.add(k)
        if way.z >= -1e-5 or k in open_ or any(g.tree.ray_cast(start, way)[0] is not None for g in land): continue      # the ground's own tree answers at once
        if _cast(start, way, dg) is None: open_.add(k)                                                   # only what misses it asks the whole scene, which is slow among many instances
    share = len(open_) / max(1, len(columns))
    if open_: out.append(should(f'the end of the ground shows across {share * 100:.0f} % of the picture: there is sky below eye level',
                                'put ridges behind it (scene.ridges(camera)), raise the land behind the subject (scene.ground backdrop_rise=), or hide the edge with trees; leave it when an open horizon is meant', object=camera.name))
    return finding.done(out, camera.name, 'environment_check.horizon', quiet, 'the ground closes the view below eye level')


def _standing(objects=None):
    """[(name, source name, matrix that takes the piece's own points to the world, its points, turn, scale)] of everything that should stand."""
    out = []; kept = {}
    for s in _scatters() if objects is None else [o for o in objects if o.get('environment') == 'scatter']:
        parts = scene.pieces(s); shapes = []
        for c, objs, origin in parts: shapes.append(scene.piece_points(objs, origin))
        for n, (k, M) in enumerate(scene.placements(s)):
            if shapes[k] is not None: out.append((f'{s.name} #{n}', parts[k][0].name, M, shapes[k], s))
    for o in [o for o in (objects or []) if o.get('environment') != 'scatter']:
        objs = scene._family(o, {x.name for x in bpy.data.objects}); P = scene.piece_points(objs, o.matrix_world.translation)
        if P is None: continue
        out.append((o.name, o.data.name if o.data else o.name, Matrix.Translation(o.matrix_world.translation), P, None))
    return out


def footing(objects=None, on=None, quiet=False):
    """Things that float or are buried. Looks at every scatter in the scene, each against the ground it was laid on, or at the objects given:
    things placed by hand are only looked at when given. A thing floats when a point of its lowest rim is above the ground by more than 3 % of
    its height (at least 1 cm, at most 5 cm), and is buried when the ground stands higher than its middle. on: judge against this ground."""
    bpy.context.view_layer.update(); out = []; read = {}
    def surface(g):
        if g not in read: read[g] = scene.Surface(g)
        return read[g]
    patches = [o for o in bpy.context.scene.objects if o.get('environment') == 'patch' and _shown(o)]
    def under(owner):
        own = owner.get('ground') if owner is not None and on is None else None
        base = [own] if own is not None else _grounds(on)
        return [surface(g) for g in base + [p for p in patches if p.get('ground') in base and p not in base]]
    things = _standing(objects)
    if not things: return finding.done([note('there is nothing to check: no scatter in the scene and no objects given', 'pass what was placed by hand: footing([rock, bench])')], '', 'environment_check.footing', quiet)
    if not all(under(t[4]) for t in things): return finding.done([note('there is no ground made by scene.ground: pass on=', 'nothing was checked')], '', 'environment_check.footing', quiet)
    floating, buried, off = {}, {}, {}
    for name, source, M, P, owner in things:
        grounds = under(owner); W = P @ np.array(M)[:3, :3].T + np.array(M)[:3, 3]; h = float(np.ptp(W[:, 2])); low = scene.foot(W); gaps = []
        for x, y, z in low.tolist():
            z0 = [g.height(x, y) for g in grounds]; z0 = [v for v in z0 if v is not None]
            if z0: gaps.append((z - max(z0), z))
        key = owner.name if owner else name
        if not gaps: off.setdefault(key, []).append(name); continue
        gap = max(g for g, _ in gaps); tol = max(.01, min(.05, .03 * h))
        mx, my = float(W[:, 0].mean()), float(W[:, 1].mean()); mid = [g.height(mx, my) for g in grounds]; mid = [v for v in mid if v is not None]
        if gap > tol: floating.setdefault(key, []).append((gap, name))
        elif mid and max(mid) > float(W[:, 2].min()) + .5 * h: buried.setdefault(key, []).append(name)
    for key, v in floating.items(): out.append(should(f'{len(v)} float above the ground, by up to {max(g for g, _ in v) * 100:.0f} cm ({v[0][1]})', 'scatter again after the ground changed, or lower it until its rim touches', object=key))
    for key, v in buried.items(): out.append(should(f'{len(v)} are more than half under the ground ({v[0]})', 'raise it, or keep it off ground this broken', object=key))
    for key, v in off.items(): out.append(should(f'{len(v)} stand off the edge of the ground ({v[0]})', 'move them onto the ground', object=key))
    return finding.done(out, '', 'environment_check.footing', quiet, f'{len(things)} things stand on the ground')


def repeats(quiet=False):
    """Repeats that show: a thing and its nearest neighbour made from one source, turned and sized alike; or many copies of one source only."""
    bpy.context.view_layer.update(); out = []
    for s in _scatters():
        pl = scene.placements(s); n = len(pl)
        if n < 6: continue
        parts = scene.pieces(s); k = np.array([p[0] for p in pl]); P = np.array([p[1].translation.xy for p in pl])
        yaw = np.array([p[1].to_euler().z for p in pl]); size = np.array([p[1].to_scale().z for p in pl])
        pick = np.arange(0, n, max(1, n // 1500)); D = np.linalg.norm(P[pick][:, None] - P[None], axis=2); D[np.arange(len(pick)), pick] = np.inf; j = D.argmin(1)
        alike = (k[pick] == k[j]) & (np.abs((yaw[pick] - yaw[j] + np.pi) % (2 * np.pi) - np.pi) < math.radians(12)) & (np.abs(size[pick] / np.maximum(size[j], 1e-9) - 1) < .08)
        if alike.mean() > .25: out.append(should(f'{alike.mean() * 100:.0f} % stand beside a twin: the same thing, turned and sized the same', 'scatter with a random turn and size=(.7, 1.3), from three or more sources', object=s.name))
        if len(parts) == 1 and n > 12: out.append(should(f'{n} copies of one thing ({parts[0][0].name}): the eye finds one shape at once', 'give scatter three or more sources with other seeds or shapes', object=s.name))
        elif len(parts) == 2 and n > 60: out.append(should(f'{n} copies of only two things: the eye soon knows both', 'give scatter three or more sources with other seeds or shapes', object=s.name))
    return finding.done(out, '', 'environment_check.repeats', quiet, 'no repeat stands out')


def drawn(quiet=False):
    """Copies that a render will not show, because their source is hidden from it. The viewport can still show them."""
    bpy.context.view_layer.update(); out = []; total = 0
    for s in [o for o in bpy.context.scene.objects if o.get('environment') == 'scatter' and _shown(o)]:
        pl = scene.placements(s); total += len(pl); parts = scene.pieces(s)
        gone = {k for k, (c, objs, origin) in enumerate(parts) if scene.hidden(objs)}
        n = sum(k in gone for k, _ in pl)
        part = [c for c, objs, origin in parts if not scene.hidden(objs) and any(o.type in scene.GEOMETRY and (o.hide_render or o.hide_viewport) for o in objs)]
        if part: out.append(should(f'{", ".join(c.name for c in part)}: a part of the source is hidden from the render or the viewport, and every copy lacks it', 'clear hide_render and hide_viewport on the parts that belong to it', object=s.name))
        if n: out.append(must(f'{n} of {len(pl)} copies will not be rendered: their source ({", ".join(parts[k][0].name for k in sorted(gone))}) is hidden from the render or the viewport',
                              'clear hide_render and hide_viewport on the source; to hide a source, use the eye (hide_set) or keep its collection out of the scene', object=s.name))
    return finding.done(out, '', 'environment_check.drawn', quiet, f'the sources of {total} copies can be rendered')


def unseen(camera=None, quiet=False, most=.6):
    """Scattered things that the camera can never see, because they are outside its frame. They cost memory and time; their shadows and
    reflections may still count, so a few are right. Only the frame is asked: what hides behind a hill is not found."""
    camera = _camera(camera); bpy.context.view_layer.update(); out = []; all_ = miss = 0
    for s in _scatters():
        parts = scene.pieces(s); box = []
        for c, objs, origin in parts:
            P = scene.piece_points(objs, origin); box.append((Vector((0, 0, 0)), 1.0) if P is None else (Vector((P.min(0) + P.max(0)) / 2), float(np.linalg.norm(np.ptp(P, axis=0)) / 2)))
        pl = scene.placements(s)
        C = np.array([M @ box[k][0] for k, M in pl]); r = np.array([box[k][1] * max(M.to_scale()) for k, M in pl])
        seen = scene.in_view(camera, C, r); all_ += len(pl); miss += int((~seen).sum())
    if all_ >= 50 and miss > most * all_: out.append(should(f'{miss} of {all_} scattered things are outside the picture of {camera.name}', 'scatter(..., seen_by=camera), unless they are there to throw shadows', object=camera.name))
    return finding.done(out, '', 'environment_check.unseen', quiet, f'{all_ - miss} of {all_} scattered things can be in the picture')


def _counts():
    """(instances a render draws, faces they show, faces held in memory), everything in the scene, nested copies too."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); held = {}; faces = copies = 0
    for i in dg.object_instances:
        o = i.object
        if o.type != 'MESH' or o.original.hide_render or (i.is_instance and i.parent.original.hide_render) or (not i.is_instance and not i.show_self): continue
        key = o.data.as_pointer()
        if key not in held: held[key] = len(o.data.polygons)
        faces += held[key]; copies += bool(i.is_instance)
    return copies, faces, sum(held.values())


def budget(faces=None, instances=None, quiet=False):
    """How much the scene asks of the renderer: faces drawn, instances, faces held. faces=, instances=: limits that must not be passed."""
    n, drawn, held = _counts(); out = []
    if faces and drawn > faces: out.append(must(f'{drawn:,} faces drawn, over the limit of {int(faces):,}', 'fewer copies, coarser sources far away, or seen_by=camera'))
    if instances and n > instances: out.append(must(f'{n:,} instances, over the limit of {int(instances):,}', 'fewer copies, or seen_by=camera'))
    if not faces and drawn > 5e7: out.append(note(f'{drawn / 1e6:.0f} million faces drawn from {held:,} in memory', 'instances are cheap to hold and not free to render or export'))
    return finding.done(out, '', 'environment_check.budget', quiet, f'{n:,} instances, {drawn:,} faces drawn, {held:,} held')


def _picture_of(o):
    """(the image of a picture backdrop or None, what is wrong with it or None)."""
    mats = [m for m in o.data.materials if m and m.node_tree]
    tex = next((n for m in mats for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'), None)
    if tex is None or tex.image is None: return None, 'it has no picture: its material or image is gone'
    if not tex.outputs['Color'].is_linked: return None, 'its image is not linked to its material any more'
    img = tex.image
    if not img.size[0] or not img.size[1]: return None, f'its picture has no pixels: the file is missing or not readable ({img.filepath or img.name})'
    if not img.packed_file and img.source == 'FILE' and not os.path.exists(bpy.path.abspath(img.filepath)): return None, f'the file of its picture is missing ({img.filepath})'
    return img, None


def _beyond(o, eye, fwd, right):
    """Does a ground reach into a backdrop? Land that stands clear before it or behind it does not. For a picture: land on both sides of the plane,
    within its width. For ridges, which curve round the eye: land between its near and far side in one direction, or on both sides of it."""
    V = scene.Surface(o).co
    for g in _grounds():
        if scene.is_backdrop(g): continue                    # woods stand on a ridge, which makes it no ground
        P = scene.Surface(g).co
        if o.get('backdrop') == 'picture':
            low = V[np.argsort(V[:, 2])[:2]]; along = low[1, :2] - low[0, :2]; wide = float(np.linalg.norm(along)); along = along / max(wide, 1e-9)
            away = np.array((-along[1], along[0])); away = away if (low[0, :2] - eye[:2]) @ away > 0 else -away
            D = P[:, :2] - low[0, :2]
            within = (D @ along > 0) & (D @ along < wide)
            if (D[within] @ away > 1).any() and (D[within] @ away < -1).any(): return g
            continue
        def polar(Q):
            D = Q[:, :2] - eye[:2]; return np.arctan2(D @ right, D @ fwd), np.hypot(D[:, 0], D[:, 1])
        a, d = polar(V); b, e = polar(P); k = lambda x: ((x + math.pi) / (2 * math.pi) * 180).astype(int) % 180
        nearest, farthest = np.full(180, np.inf), np.full(180, -np.inf); np.minimum.at(nearest, k(a), d); np.maximum.at(farthest, k(a), d)
        here = np.isfinite(nearest[k(b)]); e, at_ = e[here], k(b)[here]
        into = (e > nearest[at_] + 1) & (e < farthest[at_] - 1)
        if into.any() or (e > farthest[at_] + 1).any() and (e < nearest[at_] - 1).any(): return g
    return None


def _ends(o, camera, eye):
    """Is the crest of one end of a range of hills inside the picture?"""
    from bpy_extras.object_utils import world_to_camera_view
    V = scene.Surface(o).co; D = V[:, :2] - eye[:2]; mid = D.mean(0); a = np.arctan2(D[:, 0] * mid[1] - D[:, 1] * mid[0], D @ mid)
    for end in (a.min(), a.max()):
        P = V[np.abs(a - end) < .004]; q = world_to_camera_view(bpy.context.scene, camera, Vector(P[np.argmax(P[:, 2])]))
        if q.z > 0 and .01 < q.x < .99 and .01 < q.y < .99: return True
    return False


def backdrop(camera=None, quiet=False):
    """What stands behind the ground (scene.ridges, scene.picture): seen at all, inside the clip end of the camera, not lost in the haze, clear of the
    land; and of a picture, there at all, filling the frame, not coarse, lit from where the sun of the scene is, shown in its own colours. All measured from
    where the camera and the things stand now."""
    camera = _camera(camera); bpy.context.view_layer.update(); sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); out = []; corners = scene.frame_of(camera)
    things = [o for o in sc.objects if o.get('environment') == 'backdrop' and _shown(o)]
    if not things: return finding.done([], '', 'environment_check.backdrop', quiet, 'no backdrop to judge')
    from bpy_extras.object_utils import world_to_camera_view
    eye = np.array(camera.matrix_world.translation); view = np.array(scene.ray(camera, .5, .5, corners)[1]); fwd = view[:2] / max(1e-9, math.hypot(*view[:2])); right = np.array((fwd[1], -fwd[0]))
    air_ = [o for o in sc.objects if o.get('air') == 'fog' and _shown(o)]; rng = np.random.default_rng(1); width = sc.render.resolution_x * sc.render.resolution_percentage / 100
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and o.data.energy > 0 and _shown(o) and not o.get('air')]
    for o in things:
        picture = o.get('backdrop') == 'picture'; img = None
        if picture:
            img, wrong = _picture_of(o)
            if wrong: out.append(must(f'the picture cannot be shown: {wrong}', 'make it again with scene.picture(path, camera, ...)', object=o.name)); continue
        if not o.visible_camera: out.append(should('it is never in the picture: visible_camera is off', 'o.visible_camera = True, or leave it out', object=o.name)); continue
        S = scene.Surface(o); T = S.co[S.tri]; A = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
        pick = rng.choice(len(T), 3000, p=A / A.sum()); a, b = np.sqrt(rng.random(3000)), rng.random(3000)
        P = T[pick, 0] * (1 - a)[:, None] + T[pick, 1] * (a * (1 - b))[:, None] + T[pick, 2] * (a * b)[:, None]
        framed = [(p, q.z) for p in P for q in (world_to_camera_view(sc, camera, Vector(p)),) if q.z > 0 and 0 <= q.x <= 1 and 0 <= q.y <= 1]
        depth = np.array([z for _, z in framed])
        if len(depth) and (depth > camera.data.clip_end).mean() > .05:
            far = float(depth.max()); out.append(must(f'it stands up to {far:.0f} m off, beyond the clip end of {camera.name} ({camera.data.clip_end:.0f} m): it is cut away', f'camera.data.clip_end = {far * 1.2:.0f}', object=o.name)); continue
        seen = []
        for p, _ in framed:
            hit = _cast(Vector(eye), (Vector(p) - Vector(eye)).normalized(), dg)
            if hit and hit[2].original == o: seen.append(p)
            if len(seen) >= 40: break
        g = _beyond(o, eye, fwd, right)
        if g is not None: out.append(must(f'{g.name} reaches into it: it cuts into the land', 'make it again, farther off, after the ground is final', object=o.name))
        if not picture and _ends(o, camera, eye): out.append(should('the range ends inside the frame: it breaks off in the sky', 'make it again (scene.ridges) after the camera is final', object=o.name))
        if not seen: out.append(should('it is never in the picture: nearer land hides it, or it lies outside the frame', 'raise it (above= on scene.ridges), lower what stands before it, or leave it out', object=o.name)); continue
        if air_:
            kept = 0.0
            for p in seen:
                through = 1.0
                for box in air_:
                    h = box.get('height', 0.0); path = eye + (p - eye) * ((np.arange(64) + .5) / 64)[:, None]
                    mean = float(np.exp(-np.maximum(path[:, 2] - box['low'], 0) / h).mean()) if h else 1.0
                    through *= math.exp(-box['density'] * mean * float(np.linalg.norm(p - eye)))
                kept = max(kept, through)
            if kept < .08: out.append(should(f'it is lost in the haze: {kept * 100:.0f} % of its contrast is left', 'a longer visibility= in air.fog, or a nearer backdrop', object=o.name))
        if not picture: continue
        M = o.matrix_world; V = [np.array(M @ v.co) for v in o.data.vertices]; across = V[1] - V[0]; metres = float(np.linalg.norm(across)) / img.size[0]
        per = (corners[0][1] - corners[0][2]).length / width
        big = metres / (float(np.median(depth)) * per)
        if big > 2: out.append(should(f'the picture is coarse: one of its pixels covers {big:.1f} pixels of the render', 'a larger image, or a smaller render', object=o.name))
        normal = np.cross(across, V[3] - V[0]); bare = 0
        for u in (0.0, .5, 1.0):
            for v in (.5, 1.0):
                way = np.array(scene.ray(camera, u, v, corners)[1]); t = float(normal @ (V[0] - eye)) / float(normal @ way) if abs(normal @ way) > 1e-9 else -1.0
                q = eye + way * t - V[0]; s_ = float(q @ across) / float(across @ across); h_ = float(q[2]) / float(V[3][2] - V[0][2])
                bare += not (t > 0 and -.001 <= s_ <= 1.001 and h_ <= 1.001)
        off_ = float(V[0][2] + (V[3][2] - V[0][2]) * o.get('horizon', -1.0) - eye[2]) if 'horizon' in o else 0.0
        seen_at = math.degrees(math.atan2(off_, float(np.median(depth))))
        if abs(seen_at) > 2: out.append(should(f'its horizon stands {abs(seen_at):.0f} degrees {"over" if seen_at > 0 else "under"} eye level', 'make it again (scene.picture) from where the camera is', object=o.name))
        if bare: out.append(should('the picture no longer fills the frame: sky of the world shows beside or over it', 'make it again (scene.picture) after the camera is final', object=o.name))
        if sc.view_settings.view_transform != 'Standard': out.append(note(f'the view transform {sc.view_settings.view_transform} changes the colours of the picture', 'sc.view_settings.view_transform = "Standard" shows them as they are; it changes the whole render too', object=o.name))
        if 'light' in o and suns:
            sun = max(suns, key=lambda s: s.data.energy); way = np.array(sun.matrix_world.to_3x3() @ Vector((0, 0, 1)))[:2]
            if math.hypot(*way) > .15:                                     # a sun nearly overhead comes from no side
                there = math.degrees(math.atan2(way @ right, way @ fwd)); off = abs((o['light'] - there + 180) % 360 - 180)
                if off > 50: out.append(should(f'its light comes from {o["light"]:.0f} degrees and the sun of the scene from {there:.0f}: {off:.0f} apart', f'turn the sun to it, or take a picture lit from the side of the sun (0 ahead, 90 right, -90 left)', object=o.name))
    return finding.done(out, '', 'environment_check.backdrop', quiet, f'{len(things)} backdrops stand behind the ground')


def foreground(camera=None, quiet=False, most=60):
    """Is the ground under the lens fine enough? Measures how many pixels one cell of the ground covers where the picture shows it nearest."""
    camera = _camera(camera); bpy.context.view_layer.update(); sc = bpy.context.scene; corners = scene.frame_of(camera); out = []; land = _land()
    if corners[1] or not land: return finding.done([], '', 'environment_check.foreground', quiet, 'no near ground to judge')
    per = (corners[0][1] - corners[0][2]).length / (sc.render.resolution_x * sc.render.resolution_percentage / 100); sizes = []
    for u in np.linspace(.05, .95, 19):
        for v in (.02, .06, .1, .16):
            eye, way = scene.ray(camera, u, v, corners); best = None
            for g in land:
                where, _, tri, d = g.tree.ray_cast(eye, way)
                if where is not None and (best is None or d < best[0]): best = d, g, tri
            if best is None: continue
            d, g, tri = best; q = g.co[g.tri[g.poly == g.poly[tri]]]                              # the triangles of the cell that was hit
            sizes.append(float(np.median(np.linalg.norm(q - np.roll(q, 1, axis=1), axis=2))) / (max(1e-6, d) * per))
    if sizes and float(np.median(sizes)) > most: out.append(should(f'the ground nearest the camera has cells {np.median(sizes):.0f} pixels across: it will show flat facets and no relief', 'scene.foreground_patch(camera), or ground(near=) where the camera stands'))
    return finding.done(out, '', 'environment_check.foreground', quiet, f'near ground: cells of {np.median(sizes):.0f} pixels' if sizes else 'no ground at the foot of the picture')


def sizes(camera=None, quiet=False):
    """Scale: a person of 1.7 m in the scene to judge by, the camera above the ground, ground patterns of a believable size."""
    bpy.context.view_layer.update(); out = []; sc = bpy.context.scene; camera = camera or sc.camera
    figures = [o for o in sc.objects if o.get('environment') == 'figure']
    if not figures: out.append(note('no figure stands in the scene, so nothing says how large anything is', 'scene.scale_figure((x, y), on=ground); it is not rendered'))
    for f in figures:
        co = np.empty(len(f.data.vertices) * 3); f.data.vertices.foreach_get('co', co); z = (co.reshape(-1, 3) @ np.array(f.matrix_world)[:3, :3].T)[:, 2]; h = float(np.ptp(z))
        if not 1.5 <= h <= 1.95: out.append(should(f'the scale figure is {h:.2f} m high, not a person: everything judged by it is judged wrong', 'leave its scale at 1; size the scene to it, not it to the scene', object=f.name))
    if camera is not None:
        eye = camera.matrix_world.translation; trees = [scene.Surface(g).tree for g in _grounds()]
        below = any(t.ray_cast(eye, Vector((0, 0, -1)))[0] is not None for t in trees); above = [d for d in (t.ray_cast(eye, Vector((0, 0, 1)))[3] for t in trees) if d is not None]
        if above and not below: out.append(must(f'the camera is {min(above):.2f} m under the ground', 'stand it at scene.height_at(x, y) + 1.7', object=camera.name))          # a roof or an arch with ground below is no fault
    for m in {m for o in sc.objects if o.type == 'MESH' for m in o.data.materials if m and m.get('environment') == 'layers'}:
        for layer, g in zip(m['layers'], m['grain']):
            if not .005 <= g <= 5: out.append(should(f'the pattern of layer "{layer}" repeats every {g:g} m: {"finer than a picture can show" if g < .005 else "larger than any pebble or clod"}', 'grain= is in metres: .05 to 1 for soil, turf and gravel', object=m.name))
    wearing = {}
    for o in sc.objects:
        if o.type == 'MESH':
            for m in o.data.materials:
                if m and m.get('environment') == 'layers': wearing.setdefault(tuple(m['layers']), []).append(o)
    for names, objs in wearing.items():
        for layer in names[1:]:
            most = 0.0
            for o in objs:
                a = o.data.attributes.get('mask.' + layer)
                if a is not None and len(a.data): v = np.empty(len(a.data), np.float32); a.data.foreach_get('value', v); most = max(most, float(v.max()))
            if most < .35: out.append(note(f'the layer "{layer}" shows nowhere: no point of the ground fits its mask', 'widen its slope=, height= or noise=, or leave the layer out', object=objs[0].name))
    return finding.done(out, '', 'environment_check.sizes', quiet, 'sizes are believable')


def check(camera=None, faces=None, instances=None, quiet=False):
    """Every check, on the scene as it is."""
    camera = camera or bpy.context.scene.camera; out = []
    if camera is None: out.append(note('no camera in the scene: the picture was not checked'))
    else: out += horizon(camera, quiet) + backdrop(camera, quiet) + foreground(camera, quiet) + unseen(camera, quiet)
    finding.about([f for f in out if not f.check], check='environment_check.check')
    return out + drawn(quiet) + footing(quiet=quiet) + repeats(quiet) + sizes(camera, quiet) + budget(faces, instances, quiet)


if __name__ == '__main__':
    finding.command(check)
