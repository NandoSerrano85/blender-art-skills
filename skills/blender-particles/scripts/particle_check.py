"""What goes wrong with particles, looked for in the scene as it is.   import particle_check as pc; pc.check()

Reads the effects of particles.py, particle systems and simulation zones. Also as a command:
    blender -b scene.blend -P particle_check.py -- [--json out.json]
ends with code 1 while a must fix stands. Every check returns findings (finding.py).
"""
import json, math, os, struct, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))) if '__file__' in globals() else None
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'particle_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
import finding, particles
from finding import must, should, note

SEEN = .35                              # a piece narrower than this many pixels is not there
COVER = .25                             # pieces over this share of the picture hide it
FEW = {'dust': 30, 'snow': 50, 'rain': 50, 'leaves': 3}


def _systems():
    """[(object, name, kind)] of all that has particles and is shown in a render."""
    out = []; shown = particles._rendered()
    for o in bpy.context.scene.objects:
        if o not in shown: continue
        if o.get(particles.MARK): out.append((o, o.name, o[particles.MARK]))
        elif any(m.type == 'PARTICLE_SYSTEM' and m.show_render and m.particle_system.settings.type == 'EMITTER' for m in o.modifiers): out.append((o, o.name, 'system'))
    return out


def _left_out():
    """An effect that is in the scene and that no render shows."""
    out = []; shown = particles._rendered()
    for o in bpy.context.scene.objects:
        if not o.get(particles.MARK): continue
        off = any(m.type == 'NODES' and not m.show_render for m in o.modifiers)
        if o.hide_render: why = 'hidden from render'
        elif o not in shown: why = 'in a collection that is hidden from render or left out of the view layer'
        elif off: why = 'switched off for render (the screen icon of its modifier)'
        else: continue
        out.append(should(f'{o.name} is {why}: the render has none of it', 'switch it on, or particles.clear() if it is not wanted', object=o.name))
    return out


def _real(o):
    """Have the pieces of an effect been made into a mesh (Realize Instances before the end of its tree)? Then they cannot be counted."""
    for m in o.modifiers:
        if m.type == 'NODES' and m.node_group:
            end = next((n for n in m.node_group.nodes if n.type == 'GROUP_OUTPUT'), None)
            if end and end.inputs[0].links and end.inputs[0].links[0].from_node.bl_idname == 'GeometryNodeRealizeInstances': return True
    return False


def _sources():
    """The objects that particle systems copy."""
    return {s.settings.instance_object for o in bpy.context.scene.objects for s in o.particle_systems if s.settings.instance_object}


def pieces(systems):
    """{object name: (places (n, 3), half sizes (n, 3) longest first)} at the current frame. Pieces of no size are left out."""
    names = {o.name for o, _, _ in systems}; got = {n: ([], []) for n in names}; half = {}
    dg = bpy.context.evaluated_depsgraph_get()
    for i in dg.object_instances:
        if not i.is_instance or not i.parent or i.parent.original.name not in names: continue
        ob = i.object
        if ob.name not in half:
            B = np.array([c[:] for c in ob.bound_box]); half[ob.name] = (B.max(0) - B.min(0)) / 2
        M = np.array(i.matrix_world); h = half[ob.name] * np.linalg.norm(M[:3, :3], axis=0)
        if h.max() <= 1e-7: continue
        P, S = got[i.parent.original.name]; P.append(M[:3, 3].copy()); S.append(np.sort(h)[::-1])
    return {n: (np.array(P, float).reshape(-1, 3), np.array(S, float).reshape(-1, 3)) for n, (P, S) in got.items()}


def _on_screen(P, S, view):
    """-> (which are in the frame, width of each in pixels, length in pixels, its place from the corner as shares of the frame)."""
    inv, _, w, h, sx, sy, ortho = view; sc = bpy.context.scene; high = sc.render.resolution_y
    q = P @ inv[:3, :3].T + inv[:3, 3]; d = -q[:, 2]; k = np.ones_like(d) if ortho else np.maximum(d, 1e-6)
    x, y = (q[:, 0] / k - sx) / (2 * w) + .5, (q[:, 1] / k - sy) / (2 * h) + .5
    inside = (d > (0 if ortho else .05)) & (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1)
    px = 2 * S / (2 * h / high * k)[:, None]
    return inside, px[:, 1], px[:, 0], np.stack([x, y], 1)


def _shot():
    sc = bpy.context.scene; return sorted({int(round(sc.frame_start + (sc.frame_end - sc.frame_start) * i / 6)) for i in range(7)})


def _open(camera, P, rng):
    """(the share of the points that nothing hides from the camera, the object that hides the most). Glass and fog hide nothing."""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); eye = camera.matrix_world.translation; seen, by = 0, []
    if len(P) > 120: P = P[rng.choice(len(P), 120, replace=False)]
    through = {o.name for o in _sources()} | {o.name for o in sc.objects if o.get(particles.MARK) or o.get('air') or not o.visible_camera or o.type == 'MESH' and (particles._hollow(o) or not o.visible_shadow)}
    for point in P:
        p, end = Vector(eye), Vector(point); way = (end - p).normalized(); left = (end - p).length; blocker = None
        for _ in range(8):
            hit, at, _, _, ob, _ = sc.ray_cast(dg, p, way, distance=left)
            if not hit: break
            if ob.name not in through: blocker = ob.name; break
            left -= (at - p).length + 1e-3; p = at + way * 1e-3
        if blocker: by.append(blocker)
        else: seen += 1
    return seen / max(len(P), 1), max(set(by), key=by.count) if by else None


def look(camera, systems):
    """The pieces at seven frames of the shot, through the camera that films each: {name: [(frame, places, half sizes, in frame, width px,
    length px, xy, share not hidden, what hides)]}. camera: None for the scene's own, which markers may switch."""
    sc = bpy.context.scene; out = {o.name: [] for o, _, _ in systems}
    frames = _shot()
    particle_systems = any(k == 'system' for _, _, k in systems)
    walk = range(min(frames), max(frames) + 1) if particle_systems else frames           # a particle system is right only after every frame before
    with particles._kept():
        for f in walk:
            sc.frame_set(f)
            if f not in frames: continue
            cam = camera or sc.camera; view = particles.views(cam, (f, f))[0]; got = pieces(systems)
            rows = {n: (P, S, _on_screen(P, S, view)) for n, (P, S) in got.items()}
            with particles._without_effects():
                for n, (P, S, row) in rows.items(): out[n].append((f, P, S, *row, *_open(cam, P[row[0]], np.random.default_rng(f))))
    return out


def emitters(quiet=False):
    """A thing that only gives out pieces and shows in the picture itself."""
    out = []; dg = bpy.context.evaluated_depsgraph_get()
    for o, name, kind in _systems():
        if kind == 'system':
            if o.type == 'MESH' and len(o.data.polygons) and o.show_instancer_for_render and o.visible_camera and max(o.dimensions) > 0 and not len(o.data.materials):
                out.append(should(f'the emitter {name} shows in the render as a bare grey shape', 'o.show_instancer_for_render = False', object=name))
            elif o.type == 'MESH' and len(o.data.polygons) and o.show_instancer_for_render and o.visible_camera:
                out.append(note(f'the emitter {name} is drawn in the render as well as its particles', 'o.show_instancer_for_render = False, unless the thing itself should be seen', object=name))
            for s in o.particle_systems:
                st = s.settings
                if st.render_type == 'HALO' or st.render_type == 'LINE' or st.render_type == 'PATH' and st.type == 'EMITTER':
                    out.append(should(f'the particles of {name} are drawn as {st.render_type.lower()}, and a render shows nothing of that', "settings.render_type = 'OBJECT' and settings.instance_object", object=name))
                if st.render_type == 'OBJECT' and not st.instance_object or st.render_type == 'COLLECTION' and not st.instance_collection:
                    out.append(should(f'the particles of {name} have nothing to copy', 'settings.instance_object', object=name))
        elif not _real(o):
            ev = o.evaluated_get(dg)
            if ev.type == 'MESH' and len(ev.data.polygons): out.append(should(f'the emitter {name} shows in the render: it has faces of its own', 'put out the instances alone', object=name))
    return finding.done(out, '', 'particle_check.emitters', quiet, 'no emitter shows')


def source_shows(camera, quiet=False):
    """The one object that a particle system copies, standing in the picture itself."""
    camera = camera or bpy.context.scene.camera
    out = []; now = particles.views(camera, (bpy.context.scene.frame_current,) * 2)[0]
    dg = bpy.context.evaluated_depsgraph_get(); eye = camera.matrix_world.translation
    for s in _sources():
        if s.name in bpy.context.scene.objects and not s.hide_render and s.visible_camera and particles.in_view(np.array([s.matrix_world.translation]), now, .05, 1e5)[0]:
            way = s.matrix_world.translation - eye
            hit, _, _, _, ob, _ = bpy.context.scene.ray_cast(dg, eye, way.normalized(), distance=way.length + max(s.dimensions))
            if hit and ob.name != s.name: continue                          # something stands before it
            out.append(should(f'{s.name}, which the particles copy, stands in the picture itself', 'hide_render on it (the copies stay), or move it out of view', object=s.name))
    return finding.done(out, '', 'particle_check.source_shows', quiet, '')


def _zooms():
    sc = bpy.context.scene
    if not sc.camera: return False
    a = [v[3] for v in particles.views(sc.camera, every=True)]; return max(a) > 2.5 * min(a)


def counts(camera, seen, quiet=False):
    """Too many or too few in the picture, never in it at all, not filling the shot, too large for their distance."""
    out = []; sc = bpy.context.scene; H = sc.render.resolution_y; total = sc.render.resolution_x * H
    for o, name, kind in _systems():
        rows = seen.get(name) or []
        if not rows: continue
        if o.get(particles.MARK) and _real(o):
            out.append(note(f'{name} is made into a mesh, and its pieces cannot be counted', 'check it before the Realize Instances node is added', object=name)); continue
        alive = [len(r[1]) for r in rows]
        if kind == 'dust' and o.get('lit', 1) == 0 and max(alive) <= 3:      # a mote inside a wall may see out along it
            out.append(must(f'{name}: no mote is in the light where the camera looks', 'turn the lamp, or open what stands between it and the air; then call dust() again', object=name)); continue
        if max(alive) == 0:
            out.append(should(f'{name} has no pieces in any frame of the shot', 'check the frame range, the count and the size', object=name)); continue
        fine = max(1.0, particles.LINES / H) if kind != 'dust' else 1.0      # a preview is judged as the picture of 720 lines that it stands for
        shown = [r[3] & (np.sqrt(r[4] * r[5]) * fine >= SEEN) for r in rows]; now = [int(s.sum()) for s in shown]
        if max(int(r[3].sum()) for r in rows) == 0:
            out.append(should(f'{name}: no piece comes before the camera in the whole shot', 'move the emitter or the area before the camera', object=name)); continue
        share = float(np.mean([s.mean() for s in shown if len(s)]))
        own = o.get(particles.MARK) and not o.get('given')                          # a box that a builder made follows the camera: nothing there to make smaller
        if share < .04 and not own and sum(alive) / len(alive) > 200: out.append(should(f'{name}: at any one time {1 - share:.0%} of its pieces are not to be seen in the frame', 'make the area smaller, near what the camera sees: they cost time for nothing', object=name))
        inside = [(r[7], int((r[3] & s).sum())) for r, s in zip(rows, shown) if r[3].sum() >= 10]
        if inside and float(np.mean([c for c, _ in inside])) < .1 and float(np.mean([c * n for c, n in inside])) < FEW.get(kind, 10):
            wall = next((r[8] for r in rows if r[8]), 'something')
            out.append(should(f'{name}: {1 - float(np.mean([c for c, _ in inside])):.0%} of its pieces in the frame are behind {wall} and other things', 'move the camera or what stands before it; indoors, only what a window shows is seen', object=name)); continue
        if max(now) == 0:
            out.append(should(f'{name}: every piece in the frame is under {SEEN} pixel, and none will show', 'larger pieces, or nearer', object=name)); continue
        few = FEW.get(kind, 10) * (min(1.0, H / 400) ** 1.5 if kind == 'dust' else 1); mean = float(np.mean(now))
        if mean < few: out.append(should(f'{name}: about {mean:.0f} pieces in the picture; so few read as dirt on the lens, not as {"weather" if kind in ("snow", "rain") else "many"}', 'amount= higher, or a count for what the camera sees', object=name))
        cover = float(np.mean([np.sum(r[4][s] * r[5][s] * .8) for r, s in zip(rows, shown)])) / total
        if cover > COVER: out.append(should(f'{name} covers {cover:.0%} of the picture', 'amount= lower, or smaller pieces', object=name))
        if o.get('count', max(alive)) >= particles.MOST: out.append(should(f'{name}: {max(alive)} pieces', 'fewer: each frame and each render pays for all of them', object=name))
        if min(now) < .3 * max(now) and max(now) >= few:
            f = rows[int(np.argmin(now))][0]
            out.append(should(f'{name} does not cover the shot: {min(now)} pieces in the frame at frame {f}, {max(now)} at frame {rows[int(np.argmax(now))][0]}', 'split the shot where the lens zooms' if _zooms() else 'a particle system needs frame_start before the shot and frame_end after it; an effect of particles.py is built again after the camera or the frame range changed', object=name))
        elif o.get(particles.MARK) and not o.get('given'):
            a, b = o['frames']
            if sc.frame_start < a or sc.frame_end > b: out.append(note(f'{name} was built for frames {a} to {b}, and the shot is now {sc.frame_start} to {sc.frame_end}', 'call it again if the camera moves', object=name))
        if o.get('loop') and (sc.frame_end - sc.frame_start + 1) % o['loop']:
            out.append(should(f'{name} loops every {o["loop"]} frames, and the shot has {sc.frame_end - sc.frame_start + 1}: the film will not loop', 'loop=True, or a shot that is a whole number of loops', object=name))
        # size on the screen: motes and flakes that are balls
        width = np.concatenate([r[4][s] for r, s in zip(rows, shown)]); tall = np.concatenate([r[5][s] for r, s in zip(rows, shown)])
        cam = (camera or bpy.context.scene.camera).data
        if o.get('fps') and abs(o['fps'] - sc.render.fps / sc.render.fps_base) > .01:
            out.append(should(f'{name} was built at {o["fps"]:.4g} frames a second, and the scene now has {sc.render.fps / sc.render.fps_base:.4g}: it moves at the wrong speed', 'call it again', object=name))
        if abs(sc.unit_settings.scale_length - 1) > 1e-3 and o.get(particles.MARK):
            out.append(should(f'{name}: one unit of this scene is {sc.unit_settings.scale_length:g} m, and particles take one unit for one metre', 'build the scene in metres (unit_settings.scale_length = 1, with the things scaled to match)', object=name))
        box = particles._scene_box()
        if o.get('near') and box is not None and kind != 'leaves':
            eye = np.array((camera or sc.camera).matrix_world.translation); reach = float(np.linalg.norm(np.maximum(np.abs(box[0] - eye), np.abs(box[1] - eye))))
            if reach < o['near']: out.append(should(f'{name}: the whole scene lies nearer the camera than the nearest piece ({reach:.2f} of {o["near"]:.2f} units): all of it falls behind the scene', 'a scene in metres, or area= round what is seen', object=name))
        small_kind = kind == 'dust' or kind == 'system' and float(np.median(np.concatenate([r[2][:, 0] for r in rows if len(r[2])]))) < .006
        if small_kind and not cam.dof.use_dof:
            most = max(H / 60, 6.0); big = float((tall > most).mean())
            if big > .03: out.append(should(f'{name}: {big:.0%} of the motes in the picture are over {most:.0f} pixels wide: balls, not dust', 'smaller motes, none near the lens, or focus blur (cam.data.dof)', object=name))
        elif kind == 'snow':
            big = float((tall > H / 20).mean())
            if big > .01: out.append(should(f'{name}: flakes over a twentieth of the frame high ({big:.1%} of them)', 'none so near the camera, or smaller', object=name))
    return finding.done(out, '', 'particle_check.counts', quiet, 'enough pieces, in the picture, over the whole shot')


def shelters(quiet=False):
    """What was taken to stand still when an effect was built, and stands elsewhere now."""
    out = []; sc = bpy.context.scene; kept = {o.name: json.loads(o.get('still', '{}')) for o, _, k in _systems() if k != 'system'}
    names = {n for v in kept.values() for n in v}; moved = {}
    if names:
        with particles._kept():
            for f in [sc.frame_current] + _shot():
                sc.frame_set(f)
                with particles._without_effects(): now = particles._places(names)
                for n in names - set(moved):
                    if any(n in v and particles._differ(v[n], now.get(n)) for v in kept.values()): moved[n] = f
    for name, still in kept.items():
        gone = sorted(n for n in still if n in moved)
        if gone: out.append(should(f'{name}: {", ".join(gone[:4])} moved or went since it was built (frame {moved[gone[0]]}), and what shelters there is where it stood', 'call it again', object=name))
    return finding.done(out, '', 'particle_check.shelters', quiet, '')


def caches(quiet=False):
    """What must be baked and is not, or was baked for another shot."""
    out = []; sc = bpy.context.scene
    for o in sc.objects:
        if o.hide_render: continue
        for s in o.particle_systems:
            st = s.settings
            if st.type != 'EMITTER' or st.physics_type == 'NO': continue
            c = s.point_cache
            if not c.is_baked:
                out.append(should(f'the particles of {o.name} are not baked: a frame rendered alone differs from the same frame of the film', 'set point_cache.frame_start and frame_end round the shot, then bpy.ops.ptcache.bake_all(bake=True)', object=o.name)); continue
            last = min(int(sc.frame_end), int(math.ceil(st.frame_end + st.lifetime * (1 + st.lifetime_random))) - 1)      # Blender bakes no further than anything lives
            if c.frame_end < last or c.frame_start > max(sc.frame_start, int(st.frame_start)):
                out.append(must(f'the bake of {o.name} holds frames {c.frame_start} to {c.frame_end}, and the shot is {sc.frame_start} to {sc.frame_end}', 'free it, set its range round the shot and bake again', object=o.name))
        for m in o.modifiers:
            if m.type == 'NODES' and m.show_render and m.node_group and any(n.bl_idname == 'GeometryNodeSimulationOutput' for n in m.node_group.nodes):
                out.append(note(f'{o.name} carries a simulation: a frame rendered alone is right only from its bake, and an old bake is shown without a word', 'bake it again after every change (bpy.ops.object.simulation_nodes_cache_bake)', object=o.name))
    return finding.done(out, '', 'particle_check.caches', quiet, 'nothing waits for a bake')


def _picture(path):
    sc = bpy.context.scene; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path); w, h = img.size; img.colorspace_settings.name = 'Non-Color'
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[..., :3] @ (.2126, .7152, .0722)


def made_out(camera, quiet=False, frame=None):
    """Renders one frame with and without the particles and asks of each piece whether it can be told from what lies behind it."""
    sc = bpy.context.scene; systems = [x for x in _systems() if not (x[0].get(particles.MARK) and _real(x[0]))]; out = []
    if not systems: return finding.done(out, '', 'particle_check.made_out', quiet, '')
    frame = sc.frame_current if frame is None else frame; r = sc.render; before = particles._kept(); before.__enter__()
    keep = (r.filepath, r.resolution_percentage, r.image_settings.file_format, r.image_settings.color_mode, r.use_motion_blur, sc.cycles.samples, sc.eevee.taa_render_samples, r.film_transparent, r.use_compositing, r.use_sequencer)
    try:
        if any(k == 'system' for _, _, k in systems):
            for f in range(min(sc.frame_start, frame), frame + 1): sc.frame_set(f)
        else: sc.frame_set(frame)
        view = particles.views(camera, (frame, frame))[0]; got = pieces(systems)
        share = min(1.0, 720 / r.resolution_y); r.resolution_percentage = max(1, int(round(share * 100))); r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
        r.use_motion_blur = r.use_compositing = r.use_sequencer = False; sc.cycles.samples = min(sc.cycles.samples, 16); sc.eevee.taa_render_samples = min(sc.eevee.taa_render_samples, 16)
        with tempfile.TemporaryDirectory() as tmp:
            with_ = _picture(os.path.join(tmp, 'with.png'))
            hidden = [(o, o.hide_render) for o, _, _ in systems]
            try:
                for o, _ in hidden: o.hide_render = True
                bare = _picture(os.path.join(tmp, 'bare.png'))
            finally:
                for o, was in hidden: o.hide_render = was
        h, w = with_.shape; diff = np.abs(with_ - bare); eye = camera.matrix_world.translation; solid = particles._without_effects(); solid.__enter__(); dg = bpy.context.evaluated_depsgraph_get()
        names = {o.name for o, _, _ in systems}; rng = np.random.default_rng(1)
        for o, name, kind in systems:
            P, S = got[name]
            if not len(P): continue
            inside, wide, tall, xy = _on_screen(P, S, view); pick = np.nonzero(inside & (np.sqrt(wide * tall) >= SEEN))[0]
            if len(pick) > 400: pick = rng.choice(pick, 400, replace=False)
            told, asked, behind = 0, 0, []
            for i in pick:
                p = Vector(P[i]); way = p - eye; far = way.length
                hit, at, _, _, ob, _ = sc.ray_cast(dg, eye, way.normalized(), distance=far)
                if hit and ob.name not in names and not ob.get('air') and ob.visible_camera and (at - eye).length < far - S[i][0] * 2: continue   # behind something: nothing to see, and no fault
                x, y = int(xy[i, 0] * (w - 1)), int(xy[i, 1] * (h - 1)); k = max(1, int(round(wide[i] * share / 2)))
                area = (slice(max(0, y - k), y + k + 1), slice(max(0, x - k), x + k + 1))
                asked += 1; told += diff[area].max() > 8 / 255; behind.append(float(np.median(bare[area])))
            if asked >= 10 and told < .5 * asked:
                back = float(np.median(behind)); narrow = float(np.median(wide[pick])) * share
                why = (f'what lies behind them is bright ({back:.2f} of white)', 'a darker ground or wall behind them, the camera turned away from the sky, or a darker tint') if back > .55 else \
                      (f'they are too faint or too small for this light ({narrow:.1f} pixels wide)', 'more light on them, a stronger colour, or larger pieces')
                out.append(should(f'{name}: {asked - told} of {asked} pieces in the frame cannot be made out, for {why[0]}', why[1], object=name))
        solid.__exit__(None, None, None)
    finally:
        r.filepath, r.resolution_percentage, r.image_settings.file_format, r.image_settings.color_mode, r.use_motion_blur, sc.cycles.samples, sc.eevee.taa_render_samples, r.film_transparent, r.use_compositing, r.use_sequencer = keep
        before.__exit__(None, None, None)
    return finding.done(out, '', 'particle_check.made_out', quiet, 'the pieces can be made out')


def exported(path, quiet=False):
    """Reads a written .glb or .gltf and asks whether the effects are in it; an .fbx holds none of their motion. So that no file leaves empty without a word."""
    out = []; systems = _systems(); ext = os.path.splitext(path)[1].lower(); file = os.path.basename(path); advice = 'particles.notes(): deliver rendered frames, or make the effect in the engine'
    held = set()
    if ext in ('.glb', '.gltf') and systems:
        with open(path, 'rb') as f:
            if ext == '.glb': f.read(12); doc = json.loads(f.read(struct.unpack('<I4s', f.read(8))[0]))
            else: doc = json.load(f)
        held = {n.get('name') for n in doc.get('nodes', []) if 'mesh' in n}
    for o, name, kind in systems:
        if kind == 'system': out.append(should(f'{file} holds none of the particles of {name}', advice, object=name))
        elif ext in ('.glb', '.gltf') and name in held and _real(o): out.append(note(f'{file} holds {name} as one still pose, not its motion', advice, object=name))
        elif ext in ('.glb', '.gltf') and _real(o): out.append(should(f'{file} holds nothing of {name}: its made-real mesh is written only with export_apply=True', 'bpy.ops.export_scene.gltf(filepath=..., export_apply=True)', object=name))
        elif ext in ('.glb', '.gltf', '.fbx'): out.append(should(f'{file} holds nothing of the motion of {name}', advice, object=name))
        elif not _real(o): out.append(should(f'{file}: without a Realize Instances node, {name} arrives as empty objects with no faces', advice, object=name))
        else: out.append(note(f'{file} was not read: look in it for faces (a made-real mesh is named after a piece, not after {name})', advice, object=name))
    return finding.done(out, '', 'particle_check.exported', quiet, '')


def check(camera=None, render=True, quiet=False):
    """Every check. render: also render one small frame twice, to see whether the pieces can be told from what is behind them."""
    off = _left_out()
    if not _systems() and off: return finding.done(off, '', 'particle_check.check', quiet, '')
    if not _systems():
        return finding.done([note('no particles in the scene')], '', 'particle_check.check', quiet, '')
    out = finding.done(off, '', 'particle_check.check', quiet, '') if off else []
    out += emitters(quiet) + caches(quiet) + shelters(quiet)
    if camera is None and bpy.context.scene.camera is None: return out + finding.done([note('no camera in the scene: the picture was not checked')], '', 'particle_check.check', quiet, '')
    out += source_shows(camera, quiet) + counts(camera, look(camera, _systems()), quiet)
    if render and not finding.must_fix(out) and not any('are behind' in f for f in out): out += made_out(camera or bpy.context.scene.camera, quiet)
    return out


if __name__ == '__main__':
    finding.command(check)
