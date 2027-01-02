"""The measurements behind the note beside this file: the particle system, a formula of the frame in geometry nodes, and a simulation
zone, asked the same questions. Run on a Blender 5 (`pip install bpy`):

    python measure.py same|loop|blur|cost|export|cache|collide [out folder]
"""
import hashlib, json, math, os, subprocess, sys, tempfile, time
import bpy, numpy as np

OUT = sys.argv[-1] if len(sys.argv) > 2 and not sys.argv[-1].isdigit() else tempfile.mkdtemp()
HIGH, SPEED, LOOP = 4.0, 1.0, 48          # the box pieces fall through (m), metres a second, frames of a loop


def scene(engine='CYCLES', size=(160, 90)):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 24; sc.frame_end = 200
    sc.render.engine = engine; sc.render.resolution_x, sc.render.resolution_y = size
    if engine == 'CYCLES': sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.seed = 4, False, 1
    else: sc.eevee.taa_render_samples = 8
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -6, 2); cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.world = bpy.data.worlds.new('w'); sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
    return sc


def piece(size=.02):
    import bmesh
    me = bpy.data.meshes.new('flake'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new('white'); n = m.node_tree.nodes; n.clear(); e = n.new('ShaderNodeEmission'); o = n.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(e.outputs[0], o.inputs[0]); me.materials.append(m)
    ob = bpy.data.objects.new('flake', me); bpy.context.scene.collection.objects.link(ob); ob.hide_render = True; ob.hide_viewport = True; return ob


def box(name='emitter', lo=(-3, -2, HIGH), hi=(3, 2, HIGH)):
    me = bpy.data.meshes.new(name); me.from_pydata([(lo[0], lo[1], lo[2]), (hi[0], lo[1], lo[2]), (hi[0], hi[1], lo[2]), (lo[0], hi[1], lo[2])], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def particles(count, frames=200, seed=1, size=.02):
    flake = piece(size); em = box(); mod = em.modifiers.new('p', 'PARTICLE_SYSTEM'); ps = em.particle_systems[0]; s = ps.settings; ps.seed = seed
    s.count, s.frame_start, s.frame_end, s.lifetime = count, -int(HIGH / SPEED * 24), frames, int(HIGH / SPEED * 24)   # born before the shot, so that frame 1 is full
    s.emit_from, s.physics_type, s.normal_factor, s.object_align_factor = 'FACE', 'NEWTON', 0, (0, 0, -SPEED)
    s.effector_weights.gravity, s.brownian_factor, s.particle_size, s.render_type, s.instance_object = 0, .3, 1.0, 'OBJECT', flake
    em.show_instancer_for_render = False
    ps.point_cache.frame_start, ps.point_cache.frame_end = int(s.frame_start), int(frames)
    return em


def tree(name='fall'):
    t = bpy.data.node_groups.new(name, 'GeometryNodeTree'); t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); return t


def maths(t, op, a, b=None, vector=False):
    n = t.nodes.new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath'); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float, tuple)): n.inputs[i].default_value = x
        else: t.links.new(x, n.inputs[i])
    return n.outputs[0]


def rnd(t, seed, lo, hi, kind='FLOAT_VECTOR'):
    n = t.nodes.new('FunctionNodeRandomValue'); n.data_type = kind; ins = [s for s in n.inputs if s.enabled]
    ins[0].default_value, ins[1].default_value = lo, hi; t.links.new(t.nodes.new('GeometryNodeInputIndex').outputs[0], n.inputs['ID']); n.inputs['Seed'].default_value = seed
    return [s for s in n.outputs if s.enabled][0]


def formula(count, loop=0, seed=1, size=.02, fade=0, speed=SPEED, points=False):
    """Place = start + speed * time, wrapped into the box: a function of the frame number and nothing else."""
    flake = piece(size); em = box(); t = tree(); L, N = t.links.new, t.nodes.new
    pts = N('GeometryNodePoints'); pts.inputs['Count'].default_value = count
    start = rnd(t, seed, (-3, -2, 0), (3, 2, HIGH)); now = N('GeometryNodeInputSceneTime').outputs['Seconds']
    v = speed
    if loop: v = max(1, round(speed * loop / 24 / HIGH)) * HIGH * 24 / loop           # a whole number of falls in the loop
    sep = N('ShaderNodeSeparateXYZ'); L(start, sep.inputs[0])
    z = maths(t, 'FLOORED_MODULO', maths(t, 'SUBTRACT', sep.outputs['Z'], maths(t, 'MULTIPLY', now, v)), HIGH)
    sway = N('ShaderNodeCombineXYZ'); w = math.tau * 24 / (loop or 96)
    L(maths(t, 'MULTIPLY', maths(t, 'SINE', maths(t, 'ADD', maths(t, 'MULTIPLY', now, w), maths(t, 'MULTIPLY', sep.outputs['Z'], 9.0))), .1), sway.inputs['X'])
    at = N('ShaderNodeCombineXYZ'); L(sep.outputs['X'], at.inputs['X']); L(sep.outputs['Y'], at.inputs['Y']); L(z, at.inputs['Z'])
    setp = N('GeometryNodeSetPosition'); L(pts.outputs[0], setp.inputs['Geometry']); L(maths(t, 'ADD', at.outputs[0], sway.outputs[0], vector=True), setp.inputs['Position'])
    inst = N('GeometryNodeInstanceOnPoints'); info = N('GeometryNodeObjectInfo'); info.inputs['Object'].default_value = flake
    L(setp.outputs[0], inst.inputs['Points']); L(info.outputs['Geometry'], inst.inputs['Instance'])
    if fade:                                                # no size within `fade` frames of fall of the two ends, or the wrap is smeared across the picture
        near = maths(t, 'MINIMUM', z, maths(t, 'SUBTRACT', HIGH, z)); L(maths(t, 'GREATER_THAN', near, v / 24 * fade), inst.inputs['Scale'])
    out = N('NodeGroupOutput'); L(setp.outputs[0] if points else inst.outputs[0], out.inputs[0])
    m = em.modifiers.new('fall', 'NODES'); m.node_group = t; return em


def simulation(count, seed=1, size=.02):
    """The same fall as a state carried from frame to frame."""
    flake = piece(size); em = box(); t = tree(); L, N = t.links.new, t.nodes.new
    pts = N('GeometryNodePoints'); pts.inputs['Count'].default_value = count; setp = N('GeometryNodeSetPosition'); L(pts.outputs[0], setp.inputs['Geometry']); L(rnd(t, seed, (-3, -2, 0), (3, 2, HIGH)), setp.inputs['Position'])
    si, so = N('GeometryNodeSimulationInput'), N('GeometryNodeSimulationOutput'); si.pair_with_output(so); L(setp.outputs[0], si.inputs['Geometry'])
    sep = N('ShaderNodeSeparateXYZ'); L(N('GeometryNodeInputPosition').outputs[0], sep.inputs[0])
    z = maths(t, 'FLOORED_MODULO', maths(t, 'SUBTRACT', sep.outputs['Z'], maths(t, 'MULTIPLY', si.outputs['Delta Time'], SPEED)), HIGH)
    at = N('ShaderNodeCombineXYZ'); L(sep.outputs['X'], at.inputs['X']); L(sep.outputs['Y'], at.inputs['Y']); L(z, at.inputs['Z'])
    move = N('GeometryNodeSetPosition'); L(si.outputs['Geometry'], move.inputs['Geometry']); L(at.outputs[0], move.inputs['Position']); L(move.outputs[0], so.inputs['Geometry'])
    inst = N('GeometryNodeInstanceOnPoints'); info = N('GeometryNodeObjectInfo'); info.inputs['Object'].default_value = flake; L(so.outputs['Geometry'], inst.inputs['Points']); L(info.outputs['Geometry'], inst.inputs['Instance'])
    out = N('NodeGroupOutput'); L(inst.outputs[0], out.inputs[0]); m = em.modifiers.new('sim', 'NODES'); m.node_group = t; return em


MAKE = {'particles': particles, 'formula': formula, 'simulation': simulation}


def places(em):
    d = bpy.context.evaluated_depsgraph_get()
    if em.particle_systems:
        ps = em.evaluated_get(d).particle_systems[0]; a = np.array([p.location for p in ps.particles if p.alive_state == 'ALIVE'], np.float32)
    else: a = np.array([tuple(i.matrix_world.translation) for i in d.object_instances if i.is_instance and i.parent.original == em], np.float32)
    return a.reshape(-1, 3)


def code(a): return f'{len(a)}:' + hashlib.md5(np.round(a, 4).tobytes()).hexdigest()[:8]


def one(how, way, frame):
    """One process: build, reach the frame (alone: jump to it; order: every frame from 1), and say where the pieces are."""
    sc = scene(); em = MAKE[how](500)
    if way == 'order':
        for f in range(1, frame + 1): sc.frame_set(f)
    else: sc.frame_set(frame)
    print('PLACES', code(places(em)))


def same():
    ask = lambda how, way: [l for l in subprocess.run([sys.executable, __file__, 'one', how, way, '60'], capture_output=True, text=True).stdout.splitlines() if l.startswith('PLACES')][0].split()[1]
    for how in MAKE:
        got = {'order': ask(how, 'order'), 'order again': ask(how, 'order'), 'alone': ask(how, 'alone'), 'alone again': ask(how, 'alone')}
        print(how, got, '-> same frame 60' if len(set(got.values())) == 1 else '-> DIFFERS')
    for how in MAKE:                                                       # jumping back and forth in one session
        sc = scene(); em = MAKE[how](500)
        for f in range(1, 61): sc.frame_set(f)
        first = code(places(em)); sc.frame_set(1); sc.frame_set(60); print(how, 'in one session, 60 then 1 then 60:', 'same' if first == code(places(em)) else 'DIFFERS')
        sc.frame_set(1); print(how, 'pieces at frame 1:', len(places(em)))


def loop():
    for how in ('formula', 'particles'):
        sc = scene(); em = formula(500, loop=LOOP) if how == 'formula' else particles(500)
        at = {}
        for f in range(1, LOOP * 2 + 2):
            sc.frame_set(f)
            if f in (1, 2, LOOP, LOOP + 1, LOOP + 2): at[f] = places(em).copy()
        a, b = at[1], at[LOOP + 1]
        print(how, f'frame 1 against frame {LOOP + 1}:', 'the same' if a.shape == b.shape and np.abs(a - b).max() < 1e-3 else f'differ ({len(a)} and {len(b)} pieces)')


def shot(path):
    sc = bpy.context.scene; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); return a.reshape(h, w, 4)[..., 0]


def blur():
    for engine in ('CYCLES', 'BLENDER_EEVEE'):
        for how in ('formula', 'particles'):
            lit = {}
            for on in (False, True):
                sc = scene(engine, (320, 180)); sc.render.use_motion_blur = on; sc.render.motion_blur_shutter = 1.0
                if how == 'formula': formula(60, speed=12.0, size=.03, fade=.5)
                else:
                    em = particles(240, frames=30, size=.03); em.particle_systems[0].settings.object_align_factor = (0, 0, -12); em.particle_systems[0].settings.lifetime = 8; em.particle_systems[0].settings.brownian_factor = 0
                for f in range(1, 11): sc.frame_set(f)
                lit[on] = int((shot(os.path.join(OUT, f'blur {engine} {how} {on}.png')) > .03).sum())
            print(engine, how, f'lit pixels without blur {lit[False]}, with {lit[True]}: {lit[True] / max(lit[False], 1):.1f} times')
        for margin in (0, .5, 1):                                           # the wrap: no size within `margin` frames of fall of the two ends
            for shutter in (.5, 1.0):
                sc = scene(engine, (320, 180)); sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = shutter; sc.camera.location = (0, -9, 2)
                em = formula(30, speed=12.0, size=.03, fade=margin, ); worst = 0
                for f in range(3, 13):
                    sc.frame_set(f); a = shot(os.path.join(OUT, 'wrap.png')) > .02
                    worst = max(worst, max(max((len(s) for s in ''.join('1' if x else ' ' for x in col).split()), default=0) for col in a.T))
                print(engine, f'wrap, margin {margin} frames, shutter {shutter}: longest upright streak {worst} px of 180; one frame of fall is 25 px')
    for margin in (0, .5):                                                  # Cycles spreads a wrap thin: many samples and a low line show it
        sc = scene('CYCLES', (320, 180)); sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .5; sc.cycles.samples = 256; sc.camera.location = (0, -9, 2)
        formula(30, speed=12.0, size=.03, fade=margin); tall = 0
        for f in range(3, 11):
            sc.frame_set(f); tall = max(tall, int((shot(os.path.join(OUT, 'wrap.png')) > .003).sum(0).max()))
        print(f'CYCLES 256 samples, margin {margin}: most lit pixels in one column {tall} of 180')


def cache():
    """A bake, then the file opened anew and jumped to frame 60; then the count changed without a new bake."""
    for how in ('particles', 'simulation'):
        path = os.path.join(OUT, how + '.blend')
        for step in ('bake', 'open'):
            r = subprocess.run([sys.executable, __file__, 'cached', how, step, path], capture_output=True, text=True)
            print('\n'.join(how + ' ' + l[2:] for l in r.stdout.splitlines() if l.startswith('R ')))


def cached(how, step, path):
    if step == 'bake':
        sc = scene(); sc.frame_end = 60; em = MAKE[how](500); bpy.context.view_layer.objects.active = em; em.select_set(True); bpy.ops.wm.save_as_mainfile(filepath=path)
        if how == 'particles': em.particle_systems[0].point_cache.frame_end = 60; bpy.ops.ptcache.bake_all(bake=True)
        else: bpy.ops.object.simulation_nodes_cache_bake(selected=False)
        for f in range(1, 61): sc.frame_set(f)
        bpy.ops.wm.save_mainfile(); print('R baked, frame 60 in order', code(places(em))); return
    bpy.ops.wm.open_mainfile(filepath=path); sc = bpy.context.scene; em = bpy.data.objects['emitter']; sc.frame_set(60); print('R opened anew, jumped to 60', code(places(em)))
    if how == 'particles': em.particle_systems[0].settings.count = 900
    else: em.modifiers[0].node_group.nodes['Points'].inputs['Count'].default_value = 900
    sc.frame_set(59); sc.frame_set(60); flags = ''
    if how == 'particles': pc = em.particle_systems[0].point_cache; flags = f', is_baked {pc.is_baked}, is_outdated {pc.is_outdated}'
    print('R count 500 -> 900 without a new bake:', code(places(em)) + flags)


def collide():
    for hit in (False, True):
        sc = scene(); em = particles(600)
        if hit: box('floor', (-5, -5, 2), (5, 5, 2)).modifiers.new('c', 'COLLISION')
        for f in range(1, 97): sc.frame_set(f)
        p = places(em); print('with a collision floor at 2 m' if hit else 'without', f'{len(p)} pieces, {int((p[:, 2] < 1.9).sum())} under it')


def cost():
    for count in (1000, 10000, 100000):
        for how in MAKE:
            sc = scene(size=(320, 180)); em = MAKE[how](count)
            t = time.time()
            for f in range(1, 49): sc.frame_set(f)
            first = time.time() - t; sc.frame_set(49)
            t = time.time()
            for f in range(50, 60): sc.frame_set(f)
            step = (time.time() - t) / 10
            t = time.time(); shot(os.path.join(OUT, 'cost.png')); cyc = time.time() - t
            sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 8
            shot(os.path.join(OUT, 'cost.png')); t = time.time(); shot(os.path.join(OUT, 'cost.png')); ev = time.time() - t
            print(f'{count:6d} {how:10s} reach frame 48: {first:6.2f} s, a frame: {step * 1000:7.1f} ms, Cycles 320x180 4 samples: {cyc:5.2f} s, Eevee: {ev:5.2f} s', flush=True)


def allpoints():
    """Every corner of every mesh and point that a render would draw, instances included."""
    out = []
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        o, M = i.object, i.matrix_world.copy()
        if o.type == 'MESH': out += [tuple(M @ v.co) for v in o.data.vertices] if len(o.data.vertices) else []
        elif o.type == 'POINTCLOUD': out += [tuple(M @ p.co) for p in o.data.points]
    return np.array(out, np.float32).reshape(-1, 3)


def export():
    for how in ('instances', 'realized', 'points', 'particles'):
        for kind in ('glb', 'fbx', 'usdc', 'abc'):
            sc = scene(); sc.frame_start, sc.frame_end = 1, 12; path = os.path.join(OUT, f'{how}.{kind}')
            if how == 'particles': particles(200)
            else:
                em = formula(200, points=how == 'points')
                if how == 'realized':
                    t = em.modifiers[0].node_group; out = [n for n in t.nodes if n.type == 'GROUP_OUTPUT'][0]; r = t.nodes.new('GeometryNodeRealizeInstances')
                    t.links.new(out.inputs[0].links[0].from_socket, r.inputs[0]); t.links.new(r.outputs[0], out.inputs[0])
            for f in range(1, 13): sc.frame_set(f)
            try:
                if kind == 'glb': bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_gpu_instances=True, export_apply=True)
                elif kind == 'fbx': bpy.ops.export_scene.fbx(filepath=path)
                elif kind == 'usdc': bpy.ops.wm.usd_export(filepath=path, export_animation=True, evaluation_mode='RENDER')
                else: bpy.ops.wm.alembic_export(filepath=path, start=1, end=12, evaluation_mode='RENDER')
            except Exception as e: print(how, kind, 'fails:', str(e)[:100]); continue
            size = os.path.getsize(path); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
            if kind == 'glb': bpy.ops.import_scene.gltf(filepath=path)
            elif kind == 'fbx': bpy.ops.import_scene.fbx(filepath=path)
            elif kind == 'usdc': bpy.ops.wm.usd_import(filepath=path)
            else: bpy.ops.wm.alembic_import(filepath=path)
            sc.frame_set(1); a = allpoints(); sc.frame_set(12); b = allpoints(); moved = a.shape != b.shape or (len(a) > 0 and float(np.abs(a - b).max()) > .01)
            print(how, kind, f'{size // 1024} kB, points at frame 1: {len(a)}, at 12: {len(b)}, {"move" if moved else "still"}, spread in height {np.ptp(a[:, 2]) if len(a) else 0:.1f} m', flush=True)


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'one': one(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif what == 'cached': cached(*sys.argv[2:5])
    else: print('Blender', bpy.app.version_string); {'same': same, 'loop': loop, 'blur': blur, 'cost': cost, 'export': export, 'cache': cache, 'collide': collide}[what]()
