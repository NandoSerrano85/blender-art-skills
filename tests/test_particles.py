"""blender-particles: dust in a beam, snow, rain and leaves as a formula of the frame, and the checks of particles."""
SECONDS = 170
import math

import bpy
import bmesh
import numpy as np
from mathutils import Vector

from harness import case, expect, flagged, metric, out, pixels, use, main
use('blender-particles', 'blender-nature')
import particles as p, particle_check as pc, finding

KINDS = ('snow', 'rain', 'leaves', 'dust')


def box(name, lo, hi, color=(.05, .05, .05)):
    m = bpy.data.materials.new(name); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*color, 1)
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def stage(size=(160, 100), sky=(.05, .06, .08), ground=(.02, .02, .02), samples=8):
    """A dark yard: ground, a wall behind, a camera at eye height looking along +Y, a low sun."""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.frame_end = 48; sc.render.fps = 24
    box('ground', (-30, -10, -.2), (30, 40, 0), ground); box('wall', (-12, 14, 0), (12, 14.5, 7), ground)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -2, 1.7); cam.rotation_euler = (math.radians(91), 0, 0); cam.data.lens = 35
    sc.world = bpy.data.worlds.new('w'); sc.world.node_tree.nodes['Background'].inputs[0].default_value = (*sky, 1)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.render.engine = 'CYCLES'; sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.seed = samples, False, 1
    sc.render.resolution_x, sc.render.resolution_y = size; bpy.context.view_layer.update(); return sc


def room(window=True):
    """A shut room 4 by 5 by 3 m, the sun from the side through a window in the left wall."""
    sc = stage(); [bpy.data.objects.remove(bpy.data.objects[n]) for n in ('ground', 'wall')]
    box('floor', (-2, -2.5, -.1), (2, 2.5, 0)); box('ceiling', (-2, -2.5, 3), (2, 2.5, 3.1)); box('back', (-2, 2.5, 0), (2, 2.6, 3)); box('front', (-2, -2.6, 0), (2, -2.5, 3)); box('right', (2, -2.5, 0), (2.1, 2.5, 3))
    if window: box('left a', (-2.1, -2.5, 0), (-2, -.2, 3)); box('left b', (-2.1, 1.2, 0), (-2, 2.5, 3)); box('left c', (-2.1, -.2, 0), (-2, 1.2, 1)); box('left d', (-2.1, -.2, 2.3), (-2, 1.2, 3))
    else: box('left', (-2.1, -2.5, 0), (-2, 2.5, 3))
    cam = sc.camera; cam.location = (.6, -2.3, 1.5); cam.rotation_euler = (math.radians(90), 0, math.radians(8)); cam.data.lens = 24
    bpy.data.objects['sun'].rotation_euler = Vector((1, 0, -.6)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update(); return sc


def make(kind, **k):
    if kind == 'dust':
        if 'wind' in k: del k['wind']
        room(); return p.dust(**k)
    stage(); return getattr(p, kind)(**k)


def matrices(o):
    """Every piece of an effect at this frame, in the order of its points: (n, 4, 4)."""
    d = bpy.context.evaluated_depsgraph_get()
    return np.array([np.array(i.matrix_world) for i in d.object_instances if i.is_instance and i.parent.original == o], float).reshape(-1, 4, 4)


def at(o, frame): bpy.context.scene.frame_set(frame); return matrices(o)


def matched(a, b):
    """Do two frames show the same pieces, whichever point of the tree now stands for which?"""
    a, b = a[shown(a)].reshape(-1, 16), b[shown(b)].reshape(-1, 16)
    if abs(len(a) - len(b)) > 0: return False
    return all(np.abs(b - row).max(1).min() < 3e-3 for row in a)


def shown(M): return np.linalg.norm(M[:, :3, 0], axis=1) > 1e-7


@case('a frame is the same rendered alone, in order and on a second build, and a seed gives one result')
def _():
    for kind in KINDS:
        o = make(kind, seed=3); alone = at(o, 30)
        for f in range(1, 31): order = at(o, f)
        expect(alone.shape == order.shape and np.allclose(alone, order, atol=1e-5), f'{kind}: frame 30 differs when reached in order')
        again = make(kind, seed=3); expect(np.allclose(at(again, 30), alone, atol=1e-5), f'{kind}: the same seed gave another result')
        other = make(kind, seed=4); M = at(other, 30); expect(M.shape != alone.shape or not np.allclose(M, alone, atol=1e-3), f'{kind}: another seed gave the same')


@case('a loop: the frame after the last is the first one, and without loop it is not')
def _():
    for kind in KINDS:
        for loop in (True, False):
            o = make(kind, loop=loop, amount=.15); a, b = at(o, 1), at(o, 49); same = matched(a, b)
            expect(same == loop, f'{kind}, loop={loop}: frame 49 is {"" if same else "not "}frame 1')
    o = make('snow', loop=12, amount=.15); expect(o['loop'] == 12, 'a loop of a given length'); expect(matched(at(o, 1), at(o, 13)), 'a loop of 12 frames does not come round')


@case('frame 1 is already full, and the picture stays filled over the whole shot, also with a moving camera')
def _():
    for moving in (False, True):
        for kind in ('snow', 'rain'):
            sc = stage()
            if moving:
                c = sc.camera; c.keyframe_insert('location', frame=1); c.location.x = 5; c.location.y = 1; c.keyframe_insert('location', frame=48)
            o = getattr(p, kind)()
            for f in (1, 17, 33, 48):
                M = at(o, f); view = p.views(sc.camera, (f, f))[0]; P = M[shown(M), :3, 3]; P = P[p.in_view(P, view, .1, 1e4)]
                inv, _, w, h, sx, sy, _ = view; q = P @ inv[:3, :3].T + inv[:3, 3]; xy = np.stack([(q[:, 0] / -q[:, 2] - sx) / (2 * w) + .5, (q[:, 1] / -q[:, 2] - sy) / (2 * h) + .5], 1)
                grid = np.histogram2d(xy[:, 0], xy[:, 1], bins=(4, 3), range=((0, 1), (0, 1)))[0]
                high = grid[:, 1:]                                                  # the lowest third lies partly under the ground
                expect(high.min() >= 5, f'{kind}, moving={moving}, frame {f}: a part of the picture holds {high.min():.0f} pieces ({grid.tolist()})')


@case('snow falls slowly, rain falls fast along its wind, and amount changes how many')
def _():
    speeds = {}
    for kind in ('snow', 'rain'):
        stage(); o = getattr(p, kind)(wind=(1.5, 0)); a, b = at(o, 10), at(o, 11); d = (b[:, :3, 3] - a[:, :3, 3])[shown(a) & shown(b)]
        d = d[np.abs(d[:, 2]) < 1]; speeds[kind] = float(-np.median(d[:, 2]) * 24); metric(f'{kind}: metres fallen a second', speeds[kind])
        if kind == 'rain':
            axes = a[shown(a), :3, 2]; axes /= np.linalg.norm(axes, axis=1)[:, None]; way = np.median(d, 0); way /= np.linalg.norm(way)
            expect(np.abs(axes @ way).min() > .98, 'a streak does not lie along the way it falls')
            expect(way[0] > .1, 'the wind does not carry the rain to +X')
    expect(.6 < speeds['snow'] < 1.5 and 6.5 < speeds['rain'] < 10, f'snow at {speeds["snow"]:.1f}, rain at {speeds["rain"]:.1f} m/s')
    stage(); few = p.snow(amount=.25)['count']; many = p.snow(amount=2)['count']; expect(6 < many / few < 10, f'amount .25 gives {few} flakes, 2 gives {many}')


@case('dust is seen only where the lamp reaches it: in the beam of a window, and nowhere in a shut room')
def _():
    sc = room(); o = p.dust(); M = at(o, 1); lit = M[shown(M), :3, 3]; metric('dust: motes in the beam', len(lit))
    expect(len(lit) > 100, f'only {len(lit)} motes in the beam of a picture 100 lines high')
    for i in bpy.context.scene.objects: i.select_set(False)
    o.hide_viewport = True; share = p._lit_share(lit[::7], bpy.data.objects['sun']); o.hide_viewport = False
    expect(share.mean() > .99, f'{1 - share.mean():.0%} of the shown motes lie in shadow')
    hidden = M[~shown(M), :3, 3]; share = p._lit_share(hidden[::37], bpy.data.objects['sun']); expect(share.mean() < .01, f'{share.mean():.0%} of the motes left out are in the light')
    inside = (np.abs(lit[:, 0]) < 2.25) & (np.abs(lit[:, 1]) < 2.75) & (lit[:, 2] > -.25) & (lit[:, 2] < 3.25); expect(inside.mean() > .99, 'motes outside the room and its walls')
    big = room(); big.render.resolution_x, big.render.resolution_y = 640, 400; many = int(shown(at(p.dust(), 1)).sum()); expect(many > 4 * len(lit), f'{many} motes on 400 lines, {len(lit)} on 100')
    room(window=False); o = p.dust(); left = int(shown(at(o, 1)).sum()); expect(left <= 3, f'{left} motes shine in a shut room')      # a mote inside a wall may see out along it; the wall hides it
    f = pc.check(render=False, quiet=True); expect(any(x.severity == 'must fix' and 'no mote is in the light' in x for x in f), f'a shut room: {f}')


@case('falling leaves: a tree of blender-nature sheds its own leaves from under its crown')
def _():
    import tree
    sc = stage(); oak = tree.grow('oak', height=6, seed=2, detail=.08, season='autumn', at=(-2, 9, 0)); o = p.leaves(oak)
    sources = [n.inputs['Object'].default_value for n in o.modifiers[0].node_group.nodes if n.label == 'piece']
    expect(len(sources) == 4 and all(s.data.materials[0] is oak.sprays[0].data.materials[1] for s in sources), 'the falling leaves do not wear the leaf of the tree')
    long = [max(s.dimensions) for s in sources]; worn = .11 * min(1 / math.sqrt(.08), .10 * 6 / .11); expect(all(.7 * worn < x < 1.25 * worn for x in long), f'falling leaves of {long} m under a crown whose leaves are {worn:.2f} m')      # a thin crown wears them larger
    P = at(o, 1); P = P[shown(P), :3, 3]; top = max((oak.wood.matrix_world @ Vector(c)).z for c in oak.wood.bound_box)
    expect(len(P) >= 25 and P[:, 2].max() < top and abs(float(np.median(P[:, 0])) + 2) < 2 and abs(float(np.median(P[:, 1])) - 9) < 2, f'{len(P)} leaves about {np.median(P, 0)}, top {P[:, 2].max():.1f} of {top:.1f}')
    d = p.leaves(oak, drawn=True); mats = {s.data.materials[0] for s in (n.inputs['Object'].default_value for n in d.modifiers[0].node_group.nodes if n.label == 'piece')}
    expect(all(m.node_tree.nodes.get('Emission') and not m.node_tree.nodes.get('Principled BSDF') for m in mats), 'drawn leaves take light')
    expect(all(m.diffuse_color[0] > m.diffuse_color[2] for m in mats), f'drawn autumn leaves are {[tuple(round(c, 2) for c in m.diffuse_color[:3]) for m in mats]}')


@case('drawn pieces are flat colour and turn their face to the camera, which may move')
def _():
    for kind in ('snow', 'dust', 'rain'):
        o = make(kind, drawn=True); sc = bpy.context.scene; cam = sc.camera; cam.keyframe_insert('location', frame=1); cam.location.x += 1.5; cam.keyframe_insert('location', frame=48)
        for n in o.modifiers[0].node_group.nodes:
            if n.label == 'piece':
                m = n.inputs['Object'].default_value.data.materials[0]; expect({x.bl_idname for x in m.node_tree.nodes} <= {'ShaderNodeEmission', 'ShaderNodeOutputMaterial', 'ShaderNodeMixShader', 'ShaderNodeBsdfTransparent'}, f'{kind}: a drawn piece is lit')
        M = at(o, 48); M = M[shown(M)]; eye = np.array(cam.matrix_world.translation); to = eye - M[:, :3, 3]
        flat = M[:, :3, 1] if kind == 'rain' else None
        if kind == 'rain':                                                       # a streak turns about its length: its normal is Y
            n = M[:, :3, 1]; z = M[:, :3, 2] / np.linalg.norm(M[:, :3, 2], axis=1)[:, None]; to = to - z * np.sum(to * z, 1)[:, None]
        else: n = M[:, :3, 2]
        cos = np.abs(np.sum(n * to, 1)) / np.linalg.norm(n, axis=1) / np.linalg.norm(to, axis=1); expect(np.percentile(cos, 2) > .99, f'{kind}: pieces turned {math.degrees(math.acos(min(1, np.percentile(cos, 2)))):.0f} degrees from the camera')


@case('a second call and clear() leave no litter, and an area fills the same for a camera that cannot be followed')
def _():
    sc = stage(); before = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.node_groups))
    p.snow(); p.snow(); p.rain(); expect(len([o for o in sc.objects if o.get(p.MARK)]) == 2, 'a second call does not replace the first')
    p.clear(); p.snow(); p.clear('snow'); now = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.node_groups)); expect(now == before, f'objects, meshes, node groups: {before} before, {now} after')
    area = ((-6, -6, 0), (6, 6, 5)); o = p.snow(area=area, camera=None); M = at(o, 20); P = M[shown(M), :3, 3]
    expect((P.min(0) > (-6.6, -6.6, -.1)).all() and (P.max(0) < (6.6, 6.6, 5.1)).all(), f'pieces from {P.min(0)} to {P.max(0)} for the area {area}')
    for octant in ((P[:, 0] > 0) & (P[:, 1] > 0), (P[:, 0] < 0) & (P[:, 1] < 0), P[:, 2] > 2.5): expect(octant.mean() > .15, 'the area is not filled all round')
    stage(); sc = bpy.context.scene; sc.camera = None
    try: p.snow(); expect(False, 'no camera and no area, and something was built')
    except ValueError as e: expect('camera' in str(e) and 'area' in str(e), str(e))


def fly(sc):
    """A camera that crosses the yard and turns as it goes."""
    c = sc.camera; c.keyframe_insert('location', frame=1); c.keyframe_insert('rotation_euler', frame=1); c.location.x += 6; c.location.y += 3; c.rotation_euler.z += math.radians(50); c.keyframe_insert('location', frame=48); c.keyframe_insert('rotation_euler', frame=48); sc.frame_set(1)


@case('a moving camera: each piece keeps its own path through the world, and none appears or goes inside the picture')
def _():
    sc = stage(); o = p.snow(area=None); still = {f: at(o, f) for f in (1, 20)}
    c = sc.camera; c.location.x += 2.5; c.location.y += 1.0; bpy.context.view_layer.update()            # the same tree, the camera elsewhere
    for f, a in still.items():
        b = at(o, f); both = shown(a) & shown(b); same = np.linalg.norm(a[both, :3, 3] - b[both, :3, 3], axis=1) < 1e-3
        expect(same.mean() > .6, f'frame {f}: only {same.mean():.0%} of the flakes stand where they stood for the other camera')
        d = (b[both, :3, 3] - a[both, :3, 3])[~same]; expect(len(d) and np.abs(d).max(1).min() > 5, 'a flake moved with the camera instead of keeping its place')
    for kind in ('snow', 'rain'):
        sc = stage(); bpy.data.objects.remove(bpy.data.objects['wall']); fly(sc); o = getattr(p, kind)(); last = at(o, 1); worst = 0      # a flake that meets a wall goes, and should
        for f in range(2, 49):
            now = at(o, f); jumped = np.linalg.norm(now[:, :3, 3] - last[:, :3, 3], axis=1) > 1.0
            came = shown(now) & ~shown(last); gone = shown(last) & ~shown(now)
            for M, g, which in ((now, f, jumped | came), (last, f - 1, jumped | gone)):
                sc.frame_set(g); view = p.views(sc.camera, (g, g))[0]; P = M[which & shown(M), :3, 3]
                P = P[np.linalg.norm(P - np.array(sc.camera.matrix_world.translation), axis=1) > 2]            # against the lens they fade
                worst = max(worst, int((p.in_view(P, view, .5, o['far']) & (P[:, 2] > .6)).sum()))                      # lower, they end on the ground
            last = now; sc.frame_set(f)
        metric(f'{kind}: pieces that appear or go inside the picture in one frame', worst); expect(worst == 0, f'{kind}: {worst} pieces pop in the picture')


@case('nothing falls through a roof or a floor, and there is no rain indoors; a height given casts no ray')
def _():
    stage(); box('roof', (-3, 4, 3), (1, 8, 3.2))
    for kind in ('snow', 'rain', 'leaves'):
        o = getattr(p, kind)(amount=12 if kind == 'leaves' else 2); M = at(o, 20); P = M[shown(M), :3, 3]
        under = (P[:, 0] > -3) & (P[:, 0] < 1) & (P[:, 1] > 4) & (P[:, 1] < 8) & (P[:, 2] < 3)
        beside = (P[:, 0] > 1.2) & (P[:, 0] < 5) & (P[:, 1] > 4) & (P[:, 1] < 8) & (P[:, 2] < 3)
        expect(not under.any() and beside.sum() > 3, f'{kind}: {under.sum()} pieces under the roof, {beside.sum()} beside it'); expect(P[:, 2].min() > -.05, f'{kind}: a piece under the ground')
    o = p.snow(ground=1.0); M = at(o, 20); P = M[shown(M), :3, 3]
    expect(P[:, 2].min() > 1 and ((P[:, 0] > -3) & (P[:, 0] < 1) & (P[:, 1] > 4) & (P[:, 1] < 8) & (P[:, 2] < 3)).any(), 'with a height given, that height alone ends the fall')
    room(window=False); o = p.rain(); M = at(o, 20); P = M[shown(M), :3, 3]; inside = int(((np.abs(P[:, 0]) < 2) & (np.abs(P[:, 1]) < 2.5) & (P[:, 2] < 3)).sum()); expect(not inside, f'{inside} drops in a shut room')


@case('falling leaves tilt the way they swing; drawn snow has three sizes; on twos a drawing is held')
def _():
    stage(); o = p.leaves(wind=0); a, b, c = at(o, 10), at(o, 11), at(o, 12); ok = shown(a) & shown(b) & shown(c)
    way = (c[ok, :3, 3] - a[ok, :3, 3])[:, :2]; ok_ = np.linalg.norm(way, axis=1) > .004
    normal = b[ok, :3, 2] / np.linalg.norm(b[ok, :3, 2], axis=1)[:, None]; share = float((np.sum(normal[ok_, :2] * way[ok_], 1) > 0).mean())
    metric('leaves: share that tilt the way they move', share); expect(share > .7, f'{share:.0%} of the leaves tilt the way they move: no flutter')
    stage(); o = p.snow(drawn=True); M = at(o, 1); M = M[shown(M)]; M = M[np.linalg.norm(M[:, :3, 3] - np.array(bpy.context.scene.camera.location), axis=1) > 3]; size = np.round(np.linalg.norm(M[:, :3, 0], axis=1), 5); expect(len(set(size)) == 3, f'{len(set(size))} sizes of drawn flake')
    for kind in KINDS:
        o = make(kind, twos=True, drawn=True); a, b, c = at(o, 11), at(o, 12), at(o, 13)
        expect(np.allclose(a, b, atol=1e-6) and not (a.shape == c.shape and np.allclose(a, c, atol=1e-4)), f'{kind}: on twos, frames 11 and 12 are one drawing and 13 another')
        expect(o.lineart.usage == 'EXCLUDE', f'{kind}: line art may outline it')


@case('a loop that does not fit the shot is answered with the length that does, and a written file is read for the effects')
def _():
    import contextlib, io
    sc = stage(); said = io.StringIO()
    with contextlib.redirect_stdout(said): o = p.snow(loop=36)
    expect('nearest length that it does is 24' in said.getvalue() or 'nearest length that it does is 48' in said.getvalue(), said.getvalue())
    path = out('snow.glb'); bpy.ops.export_scene.gltf(filepath=path)
    f = pc.exported(path, quiet=True); expect(any(x.severity == 'should fix' and 'holds nothing of the motion of snow' in x for x in f), f'a glb of the yard: {f}')
    expect(any('nothing of its motion' in x for x in p.notes()), str(p.notes()))


@case('the checks raise no alarm on what the builders make')
def _():
    for kind in KINDS:
        for drawn in (False, True):
            make(kind, drawn=drawn)
            bad = [f for f in pc.check(render=False, quiet=True) if f.severity != 'note']
            expect(not bad, f'{kind}, drawn={drawn}: {bad}')
    stage(); p.snow(loop=True); expect(not pc.check(render=False, quiet=True), 'a loop over the shot is reported')


def system(count=1200, render_type='OBJECT', hide=True, bake=False, size=.03):
    """A plain particle system as a beginner makes one: snow from a plane over the yard."""
    sc = bpy.context.scene; me = bpy.data.meshes.new('emitter'); me.from_pydata([(-6, 0, 6), (6, 0, 6), (6, 12, 6), (-6, 12, 6)], [], [(0, 1, 2, 3)]); e = bpy.data.objects.new('emitter', me); sc.collection.objects.link(e)
    e.modifiers.new('p', 'PARTICLE_SYSTEM'); s = e.particle_systems[0].settings; s.count, s.frame_start, s.frame_end, s.lifetime = count, -150, 60, 150
    s.effector_weights.gravity, s.normal_factor, s.object_align_factor, s.render_type, s.particle_size = 0, 0, (0, 0, -1), render_type, size
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); fm = bpy.data.meshes.new('flake'); bm.to_mesh(fm); bm.free(); fm.materials.append(p._flat('w', (1, 1, 1)))
    flake = bpy.data.objects.new('flake', fm); sc.collection.objects.link(flake); flake.location = (0, -20, 0); s.instance_object = flake
    e.show_instancer_for_render = not hide
    if bake: bpy.ops.ptcache.bake_all(bake=True)
    return e


@case('check: an emitter that shows, and particles that draw nothing')
def _():
    stage(); system(hide=False); f = pc.check(render=False, quiet=True); expect(flagged(f, 'emitter', 'shows in the render') and not flagged(f, 'are behind'), f'an emitter that shows: {f}')
    stage(); system(render_type='HALO'); f = pc.check(render=False, quiet=True); expect(any(x.severity == 'should fix' and 'halo' in x for x in f), f'halo particles: {f}')
    stage(); e = system(); bpy.data.objects['flake'].location = (0, 6, 2); f = pc.check(render=False, quiet=True); expect(flagged(f, 'stands in the picture'), f'the copied thing in view: {f}')
    stage(); o = p.snow(); g = o.modifiers[0].node_group; join = g.nodes.new('GeometryNodeJoinGeometry'); cube = g.nodes.new('GeometryNodeMeshCube'); end = next(n for n in g.nodes if n.type == 'GROUP_OUTPUT')
    g.links.new(end.inputs[0].links[0].from_socket, join.inputs[0]); g.links.new(cube.outputs[0], join.inputs[0]); g.links.new(join.outputs[0], end.inputs[0])
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'faces of its own'), f'an effect whose emitter has faces: {f}')


@case('check: a particle system that is not baked, or baked for a shorter shot, and a simulation')
def _():
    stage(); system(); f = pc.check(render=False, quiet=True); expect(flagged(f, 'not baked'), f'unbaked: {f}')
    stage(); system(bake=True); f = pc.check(render=False, quiet=True); expect(not [x for x in f if x.check.endswith('caches')], f'a good bake is reported: {f}')
    bpy.context.scene.frame_end = 90; f = pc.check(render=False, quiet=True); expect(any(x.severity == 'must fix' and 'bake of emitter holds' in x for x in f), f'a bake that ends early: {f}')
    sc = stage(); o = p.snow(); g = o.modifiers[0].node_group; a, b = g.nodes.new('GeometryNodeSimulationInput'), g.nodes.new('GeometryNodeSimulationOutput'); a.pair_with_output(b)
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'simulation', 'bake'), f'a simulation zone: {f}')


@case('check: too few and too many in the picture, none before the camera, and most never there')
def _():
    stage(); p.snow(amount=.004); f = pc.check(render=False, quiet=True); expect(flagged(f, 'so few'), f'too few: {f}')
    stage(); p.snow(amount=16, drawn=True); f = pc.check(render=False, quiet=True); expect(flagged(f, 'covers'), f'too many: {f}')
    stage(); p.snow(area=((-3, -16, 0), (3, -10, 5))); f = pc.check(render=False, quiet=True); expect(flagged(f, 'before the camera'), f'behind the camera: {f}')
    stage(); p.snow(area=((-150, -150, 0), (150, 150, 6)), amount=.3); f = pc.check(render=False, quiet=True); expect(flagged(f, 'not to be seen'), f'spread over a field: {f}')


@case('check: an effect that does not cover the shot, and a loop that does not fit it')
def _():
    sc = stage(); p.snow(area=((-5, -1, 0), (5, 11, 5))); c = sc.camera; c.keyframe_insert('location', frame=1); c.location.x = 60; c.keyframe_insert('location', frame=48)
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'does not cover the shot'), f'the camera left: {f}')
    stage(); p.snow(loop=36); f = pc.check(render=False, quiet=True); expect(flagged(f, 'will not loop'), f'36 frames in a shot of 48: {f}')
    sc = stage(); p.snow(); sc.frame_end = 60; f = pc.check(render=False, quiet=True); expect(flagged(f, 'built for frames'), f'a longer shot: {f}')


@case('check: motes too large for their distance, and not when the lens blurs them')
def _():
    sc = room(); o = p.dust(); g = o.modifiers[0].node_group; put = next(n for n in g.nodes if n.type == 'INSTANCE_ON_POINTS'); m = g.nodes.new('ShaderNodeMath'); m.operation = 'MULTIPLY'; m.inputs[1].default_value = 6
    g.links.new(put.inputs['Scale'].links[0].from_socket, m.inputs[0]); g.links.new(m.outputs[0], put.inputs['Scale'])
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'balls, not dust'), f'motes six times as large: {f}')
    sc.camera.data.dof.use_dof = True; expect(not flagged(pc.check(render=False, quiet=True), 'balls'), 'with focus blur the discs are wanted')


@case('check: pieces before a bright ground are lost, and before a dark one they are not')
def _():
    stage(); p.snow(); f = pc.made_out(bpy.context.scene.camera, quiet=True); expect(not f, f'snow before a dark yard: {f}')
    sc = stage(sky=(1.5, 1.5, 1.5), ground=(.95, .95, .95)); sc.view_settings.view_transform = 'Standard'; p.snow(); n = len(bpy.data.images)
    before = (sc.render.filepath, sc.render.resolution_percentage, sc.cycles.samples); f = pc.check(quiet=True)
    expect(flagged(f, 'cannot be made out', 'bright'), f'snow before white: {f}')
    expect((sc.render.filepath, sc.render.resolution_percentage, sc.cycles.samples) == before and not bpy.data.objects['snow'].hide_render, 'the check left its settings behind')


def cam_of(sc=None): return (sc or bpy.context.scene).camera


def seen_now(o, frame, camera=None):
    # (matrices of the pieces that show in the picture at this frame)
    M = at(o, frame); c = camera or bpy.context.scene.camera; view = p.views(c, (frame, frame))[0]
    return M[shown(M) & p.in_view(M[:, :3, 3], view, .05, 1e4)]


def appear_or_go(o, frames, high=.6):
    # the most pieces that appear, vanish or jump inside the picture from one frame to the next
    last = at(o, frames[0]); worst = 0
    for f in frames[1:]:
        now = at(o, f); jumped = np.linalg.norm(now[:, :3, 3] - last[:, :3, 3], axis=1) > 1.0
        for M, g, which in ((now, f, jumped | shown(now) & ~shown(last)), (last, f - 1, jumped | shown(last) & ~shown(now))):
            bpy.context.scene.frame_set(g); c = bpy.context.scene.camera; view = p.views(c, (g, g))[0]; P = M[which & shown(M), :3, 3]
            P = P[(np.linalg.norm(P - np.array(c.matrix_world.translation), axis=1) > 2) & (P[:, 2] > high)]
            worst = max(worst, int(p.in_view(P, view, .5, o['far']).sum()))
        last = now; bpy.context.scene.frame_set(f)
    return worst


@case('a loop is as thick as no loop, and nothing in it starts or ends in the picture, also from high up')
def _():
    for kind in ('snow', 'rain', 'leaves'):
        for length in (48, 240):
            count = []
            if kind != 'rain' and length == 240: continue
            for loop in (False, True):
                sc = stage(); sc.frame_end = length; o = getattr(p, kind)(loop=loop); count.append(np.mean([len(seen_now(o, f)) for f in (1, 23)]))
            expect(abs(count[1] / count[0] - 1) < (.3 if kind == 'leaves' else .15), f'{kind}, {length} frames: {count[0]:.0f} pieces seen without a loop, {count[1]:.0f} with one')
    sc = stage(); sc.frame_end = 960; o = p.rain(loop=True); every = o['loop']; long_ = np.mean([len(seen_now(o, f)) for f in (1, 400)]); sc.frame_end = 48; o = p.rain(); short = np.mean([len(seen_now(o, f)) for f in (1, 30)])
    expect(every < 960 and not 960 % every and abs(long_ / short - 1) < .2, f'rain in a loop of 960 frames: {long_:.0f} drops seen for {short:.0f}, repeating every {every}')
    sc = stage(); bpy.data.objects.remove(bpy.data.objects['wall']); c = sc.camera; c.location.z = 20; c.rotation_euler.x = math.radians(90); bpy.context.view_layer.update()
    o = p.snow(wind=1, loop=True); n = appear_or_go(o, list(range(1, 49))); expect(n == 0, f'{n} flakes start or end in the picture of a loop seen from 20 m')
    stage(); o = p.snow(area=((-4, 2, 4), (4, 10, 7)), loop=True); M = at(o, 20); expect(M[shown(M), 2, 3].min() > 3.99, f'a given box leaks down to {M[shown(M), 2, 3].min():.1f}')


def under(o, x=(-3, 1), y=(4, 8), top=3.0):
    M = at(o, 20); P = M[shown(M), :3, 3]
    return int(((P[:, 0] > x[0]) & (P[:, 0] < x[1]) & (P[:, 1] > y[0]) & (P[:, 1] < y[1]) & (P[:, 2] < top)).sum())


@case('what shelters: a roof, also as a collection instance or of glass; not fog, not a sky dome, not a hidden collection')
def _():
    sc = stage(); fog = box('fog', (-8, -4, -1), (8, 13, 6)); m = fog.data.materials[0]; nt = m.node_tree; out_ = nt.nodes['Material Output']; nt.links.remove(out_.inputs['Surface'].links[0]); nt.links.new(nt.nodes.new('ShaderNodeVolumePrincipled').outputs[0], out_.inputs['Volume'])
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=80); me = bpy.data.meshes.new('sky'); bm.to_mesh(me); bm.free(); sc.collection.objects.link(bpy.data.objects.new('sky', me))
    hidden = bpy.data.collections.new('hidden'); sc.collection.children.link(hidden); ghost = box('ghost', (-3, 4, 3), (1, 8, 3.2)); sc.collection.objects.unlink(ghost); hidden.objects.link(ghost); hidden.hide_render = True
    bpy.context.view_layer.update(); o = p.snow(); expect(under(o) > 20, f'{under(o)} flakes under fog, a sky dome and a hidden roof')
    for how in ('instance', 'glass'):
        sc = stage(); roof = box('roof', (-3, 4, 3), (1, 8, 3.2))
        if how == 'glass': roof.visible_shadow = False
        else:
            col = bpy.data.collections.new('roofs'); sc.collection.objects.unlink(roof); col.objects.link(roof); e = bpy.data.objects.new('inst', None); e.instance_type, e.instance_collection = 'COLLECTION', col; sc.collection.objects.link(e); bpy.context.view_layer.update()
        o = p.snow(); expect(under(o) == 0, f'{under(o)} flakes under a roof of the kind {how}')


@case('a builder takes away only what a builder made, and leaves no material behind')
def _():
    sc = stage(); me = bpy.data.meshes.new('petal'); me.from_pydata([(-.05, -.05, 0), (.05, -.05, 0), (0, .05, 0)], [], [(0, 1, 2)]); petal = bpy.data.objects.new('petal', me); mine = bpy.data.objects.new('mine', me); sc.collection.objects.link(mine)
    petal.use_fake_user = True; ground = bpy.data.objects['ground']; ground['particles'] = 'snow'; before = len(bpy.data.materials)
    o = p.leaves(shapes=[petal]); o = p.leaves(shapes=[petal]); p.snow(); p.snow(); n = int(shown(at(o, 10)).sum())
    expect(n > 20 and 'petal' in bpy.data.objects and 'mine' in bpy.data.objects and 'ground' in bpy.data.objects, f'{n} petals after a second call; left: {[x.name for x in bpy.data.objects]}')
    p.clear(); expect(len(bpy.data.materials) == before and 'petal' in bpy.data.objects and 'petal' in bpy.data.meshes, f'materials {before} before, {len(bpy.data.materials)} after')


@case('cameras: markers are refused in words and checked by the camera that films; an orthographic one gets depth; a zoom is said')
def _():
    import contextlib, io
    sc = stage(); b = bpy.data.objects.new('far cam', sc.camera.data.copy()); sc.collection.objects.link(b); b.location = (70, -2, 1.7); b.rotation_euler = sc.camera.rotation_euler
    for f, c in ((1, sc.camera), (25, b)): sc.timeline_markers.new(c.name, frame=f).camera = c
    sc.frame_set(1); bpy.context.view_layer.update()
    try: p.snow(); expect(False, 'two cameras on markers, and something was built')
    except ValueError as e: expect('markers' in str(e) and 'area' in str(e), str(e))
    with contextlib.redirect_stdout(io.StringIO()): p.snow(camera=bpy.data.objects['cam'])
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'does not cover the shot'), f'the second camera has no snow: {f}')
    sc = stage(); sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 20; sc.camera.rotation_euler.x = math.radians(90); bpy.context.view_layer.update()
    for kind in ('snow', 'rain'):
        o = getattr(p, kind)(); P = seen_now(o, 10)[:, :3, 3]; expect(o['far'] - o['near'] > 5 and 300 < len(P) < 20000 and P[:, 1].std() > 2, f'{kind}, orthographic: near {o["near"]:.2f}, far {o["far"]:.2f}, {len(P)} seen, spread {P[:, 1].std():.1f} m in depth')
    sc = stage(); c = sc.camera.data; c.lens = 20; c.keyframe_insert('lens', frame=1); c.lens = 200; c.keyframe_insert('lens', frame=48); said = io.StringIO()
    with contextlib.redirect_stdout(said): p.snow()
    expect('split the shot' in said.getvalue(), f'a zoom of ten times and not a word: {said.getvalue()!r}')


@case('check: an effect that no render shows, a wall before the camera, another unit, other frames a second; no alarm for a look straight down or a realized effect')
def _():
    stage(); o = p.snow(amount=.1); o.modifiers[0].show_render = False; f = pc.check(render=False, quiet=True); expect(flagged(f, 'switched off'), f'modifier off: {f}')
    sc = stage(); o = p.snow(amount=.1); col = bpy.data.collections.new('fx'); sc.collection.children.link(col); sc.collection.objects.unlink(o); col.objects.link(o); col.hide_render = True
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'collection'), f'a hidden collection: {f}')
    stage(); box('screen', (-3, -.8, 0), (3, -.6, 5)); p.snow(amount=.2); f = pc.check(render=False, quiet=True); expect(flagged(f, 'are behind', 'screen'), f'a wall before the camera: {f}')
    sc = stage(); p.snow(amount=.1); sc.render.fps = 60; f = pc.check(render=False, quiet=True); expect(flagged(f, 'frames a second'), f'60 instead of 24: {f}')
    sc = stage(); sc.unit_settings.scale_length = 100; p.snow(amount=.1); f = pc.check(render=False, quiet=True); expect(flagged(f, 'one unit'), f'another unit: {f}')
    sc = stage(); sc.camera.location = (0, 5, 8); sc.camera.rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); p.snow(amount=.2); f = [x for x in pc.check(render=False, quiet=True) if x.severity != 'note']; expect(not f, f'straight down: {f}')
    stage(); o = p.snow(amount=.2); g = o.modifiers[0].node_group; end = next(n for n in g.nodes if n.type == 'GROUP_OUTPUT'); r = g.nodes.new('GeometryNodeRealizeInstances')
    g.links.new(end.inputs[0].links[0].from_socket, r.inputs[0]); g.links.new(r.outputs[0], end.inputs[0]); f = [x for x in pc.check(render=False, quiet=True) if x.severity != 'note']; expect(not f, f'a realized effect: {f}')


@case('check: a burst that is baked has no must fix; particles with nothing to copy, too many pieces, flakes too large; a hidden source; the frame is put back')
def _():
    sc = stage(); e = system(); s_ = e.particle_systems[0].settings; s_.frame_start, s_.frame_end, s_.lifetime = 1, 6, 20; bpy.ops.ptcache.bake_all(bake=True)
    f = pc.check(render=False, quiet=True); expect(not [x for x in f if x.severity == 'must fix'], f'a baked burst: {f}')
    stage(); e = system(); e.particle_systems[0].settings.instance_object = None; f = pc.check(render=False, quiet=True); expect(flagged(f, 'nothing to copy'), f'nothing to copy: {f}')
    stage(); e = system(); bpy.data.objects['flake'].location = (0, 17, 2); f = pc.check(render=False, quiet=True); expect(not flagged(f, 'stands in the picture'), f'a source behind the wall: {f}')
    stage(); most, p.MOST = p.MOST, 500
    try:
        o = p.snow(); f = pc.check(render=False, quiet=True); expect(o['count'] <= 500 + 4 and flagged(f, 'pieces', 'fewer'), f'the cap: {o["count"]}, {f}')
    finally: p.MOST = most
    stage(); o = p.snow(); g = o.modifiers[0].node_group; put = next(n for n in g.nodes if n.type == 'INSTANCE_ON_POINTS'); m = g.nodes.new('ShaderNodeMath'); m.operation = 'MULTIPLY'; m.inputs[1].default_value = 12
    g.links.new(put.inputs['Scale'].links[0].from_socket, m.inputs[0]); g.links.new(m.outputs[0], put.inputs['Scale']); f = pc.check(render=False, quiet=True); expect(flagged(f, 'twentieth'), f'flakes twelve times as large: {f}')
    sc = stage(); p.snow(); sc.frame_set(7, subframe=.5); pc.made_out(sc.camera, quiet=True, frame=20); expect((sc.frame_current, sc.frame_subframe) == (7, .5), f'the frame was left at {sc.frame_current} + {sc.frame_subframe}')


@case('a written file: fbx, a particle system in a glb, and usd without real faces are each said')
def _():
    stage(); p.snow(); path = out('a.fbx'); open(path, 'wb').close(); f = pc.exported(path, quiet=True); expect(flagged(f, 'nothing of the motion'), f'fbx: {f}')
    path = out('a.usd'); open(path, 'wb').close(); f = pc.exported(path, quiet=True); expect(flagged(f, 'empty objects'), f'usd: {f}')
    stage(); system(); path = out('b.glb'); bpy.ops.export_scene.gltf(filepath=path); f = pc.exported(path, quiet=True); expect(flagged(f, 'none of the particles'), f'a particle system: {f}')


@case('the fall itself: speeds, streaks, sway, sizes, count, wind, turning, the lens and the ends')
def _():
    stage(); o = p.rain(wind=0); a, b = at(o, 10), at(o, 11); both = shown(a) & shown(b); v = (a[both, 2, 3] - b[both, 2, 3]) * 24; v = v[(v > 0) & (v < 20)]
    expect(6.9 < np.percentile(v, 1) and np.percentile(v, 99) < 9.6, f'rain falls at {np.percentile(v, 1):.1f} to {np.percentile(v, 99):.1f} m/s')
    long = np.linalg.norm(a[shown(a), :3, 2], axis=1); expect(.13 < np.median(long) < .21, f'a streak of {np.median(long):.2f} m for half a frame of fall')
    lean = a[shown(a), :3, 2] / long[:, None]; expect(.004 < lean[:, 0].std() < .03, f'lean spread {lean[:, 0].std():.4f}')
    o = p.rain(wind=0, shutter=1.0); M = at(o, 10); twice = np.median(np.linalg.norm(M[shown(M), :3, 2], axis=1)); expect(1.8 < twice / np.median(long) < 2.2, f'shutter twice as long, streaks {twice / np.median(long):.1f} times')
    stage(); o = p.snow(wind=0); a, b, c = at(o, 10), at(o, 16), at(o, 22); ok = shown(a) & shown(b) & shown(c); bend = (c[ok, :3, 3] - 2 * b[ok, :3, 3] + a[ok, :3, 3])[:, 0]; bend = bend[np.abs(bend) < 1]
    expect(bend.std() > .004, f'snow does not sway: {bend.std():.4f}')
    size = np.linalg.norm(a[shown(a), :3, 0], axis=1); expect(size.std() > .15 * size.mean(), 'flakes are all one size')
    n = len(seen_now(o, 10)); expect(4500 < n < 8500, f'{n} flakes in the picture at amount 1')
    eye = np.array(cam_of().location); near = np.linalg.norm(a[shown(a), :3, 3] - eye, axis=1).min(); expect(near > .55 * o['near'], f'a flake {near:.2f} m from the lens, near is {o["near"]:.2f}')
    expect(not o.visible_shadow, 'flakes cast shadows')
    half = at(o, 10); bpy.context.scene.frame_set(10, subframe=.5); mid = matrices(o); then = at(o, 11); ok = shown(half) & shown(mid) & shown(then) & (np.linalg.norm(then[:, :3, 3] - half[:, :3, 3], axis=1) < 1)
    off = np.linalg.norm(mid[ok, :3, 3] - (half[ok, :3, 3] + then[ok, :3, 3]) / 2, axis=1); expect(off.mean() < .005, f'half way between two frames the flakes are {off.mean():.3f} m from half way')
    stage(); o = p.snow(wind=(0, 2)); a, b = at(o, 10), at(o, 11); ok = shown(a) & shown(b); dy = np.median(b[ok, 1, 3] - a[ok, 1, 3]) * 24; expect(1.5 < dy < 2.5, f'wind of 2 m/s along Y carries {dy:.2f}')
    stage(); o = p.rain(area=((-3, 4, 0), (3, 9, 4))); jumps = 0; a = at(o, 1)
    for f in range(2, 14):
        b = at(o, f); ok = shown(a) & shown(b); jumps += int((np.linalg.norm(b[ok, :3, 3] - a[ok, :3, 3], axis=1) > 1).sum()); a = b
    expect(jumps == 0, f'{jumps} drops are seen to jump from the bottom to the top')
    stage(); o = p.leaves(color='#2040ff'); mats = {n_.inputs['Object'].default_value.data.materials[0] for n_ in o.modifiers[0].node_group.nodes if n_.label == 'piece'}
    expect(all(m.diffuse_color[2] > m.diffuse_color[0] for m in mats), 'color= of the leaves is not kept')
    a, b = at(o, 10), at(o, 14); ok = shown(a) & shown(b); turned = np.abs(a[ok, :3, :3] - b[ok, :3, :3]).max((1, 2)) / np.linalg.norm(a[ok, :3, 0], axis=1); expect(np.median(turned) > .1, f'leaves do not turn: {np.median(turned):.2f}')


@case('a tree: its leaves start on its twigs or above the picture, and its own material is left as it was')
def _():
    import tree
    sc = stage(); bpy.data.objects.remove(bpy.data.objects['wall']); c = sc.camera; oak = tree.grow('maple', height=7, seed=2, detail=.25, season='autumn', at=(0, 12, 0))
    leaf = oak.sprays[0].data.materials[1]; was = tuple(leaf.diffuse_color); o = p.leaves(oak, amount=4); p.leaves(oak, drawn=True); expect(tuple(leaf.diffuse_color) == was and leaf.node_tree.nodes.get('Principled BSDF'), 'the leaf of the tree was changed')
    o = p.leaves(oak, amount=4, wind=0)
    dg = bpy.context.evaluated_depsgraph_get(); lv = next(x for x in oak.wood.children if x.get('nature') == 'leaves'); twigs = np.array([i.matrix_world.translation[:] for i in dg.object_instances if i.is_instance and i.parent.original == lv])
    view = p.views(c, (1, 1))[0]; last = at(o, 1); born = []
    for f in range(2, 48):
        now = at(o, f); new = shown(now) & (~shown(last) | (np.linalg.norm(now[:, :3, 3] - last[:, :3, 3], axis=1) > 1)); P = now[new, :3, 3]; born += list(P[p.in_view(P, view, .5, 60)]); last = now
    born = np.array(born).reshape(-1, 3); far = np.array([np.linalg.norm(twigs - q, axis=1).min() for q in born]) if len(born) else np.zeros(0)
    metric('leaves: born in the picture away from a twig', int((far > .5).sum())); expect(len(born) > 20 and (far > .5).mean() < .02, f'{int((far > .5).sum())} of {len(born)} leaves appear in the picture more than half a metre from any twig')


@case('dust: a spot lights only its cone, and amount changes how many')
def _():
    sc = room(window=False); bpy.data.objects.remove(bpy.data.objects['sun'])
    l = bpy.data.objects.new('spot', bpy.data.lights.new('spot', 'SPOT')); sc.collection.objects.link(l); l.data.energy, l.data.spot_size = 200, math.radians(35); l.location = (0, .5, 2.8); bpy.context.view_layer.update()
    sc.render.resolution_x, sc.render.resolution_y = 640, 400; o = p.dust(); M = at(o, 1); P = M[shown(M), :3, 3]; d = P - np.array(l.location); angle = np.degrees(np.arccos(-d[:, 2] / np.linalg.norm(d, axis=1)))
    expect(len(P) > 60 and angle.max() < 19, f'{len(P)} motes, as far as {angle.max() if len(P) else 0:.0f} degrees off the axis of a cone of 17.5')
    many = shown(at(p.dust(amount=3), 1)).sum(); expect(2.2 < many / len(P) < 4, f'amount 3 gives {many / len(P):.1f} times the motes')


def said(fn):
    import contextlib, io
    text = io.StringIO()
    with contextlib.redirect_stdout(text): o = fn()
    return o, text.getvalue()


def sideways(o, frame):
    # the median speed along X of the pieces in view, metres a second
    a, b = at(o, frame), at(o, frame + 1); view = p.views(cam_of(), (frame, frame))[0]
    ok = shown(a) & shown(b) & p.in_view(a[:, :3, 3], view, .5, 1e3); d = b[ok, :3, 3] - a[ok, :3, 3]; return float(np.median(d[np.abs(d[:, 2]) < 1, 0]) * 24)


@case('in a loop the wind is the wind that was asked while the camera tilts and climbs, and the loop closes')
def _():
    for kind, wind in (('snow', .3), ('rain', 1.0)):
        sc = stage(); c = sc.camera
        for f, z, a in ((1, 10, 75), (25, 16, 105), (49, 10, 75)): c.location.z = z; c.keyframe_insert('location', frame=f); c.rotation_euler.x = math.radians(a); c.keyframe_insert('rotation_euler', frame=f)
        o = getattr(p, kind)(wind=wind, loop=True, amount=.3); got = [sideways(o, f) for f in (10, 30)]
        expect(all(abs(v - wind) < (.4 if kind == 'leaves' else .15) * wind for v in got), f'{kind}, wind {wind}: in a loop the pieces go sideways at {[round(v, 2) for v in got]} m/s')
        a, b = [np.sort(M[shown(M), :3, 3], axis=0) for M in (at(o, 1), at(o, 49))]; expect(a.shape == b.shape and np.allclose(a, b, atol=3e-3), f'{kind}: the loop does not close under a moving camera')


def fog_box():
    fog = box('fog', (-40, -20, -1), (40, 50, 30)); nt = fog.data.materials[0].node_tree; end = nt.nodes['Material Output']; nt.links.remove(end.inputs['Surface'].links[0])
    nt.links.new(nt.nodes.new('ShaderNodeVolumePrincipled').outputs[0], end.inputs['Volume']); bpy.context.view_layer.update(); return fog


@case('dust in a box of fog is the dust without it; shadowless glass lets the sun through; a room in shade is not warned about')
def _():
    room(); o, text = said(p.dust); clear_ = (o['count'], int(shown(at(o, 5)).sum())); expect('hides' not in text, f'a room with a window: {text!r}')
    room(); fog_box(); o = p.dust(); fogged = (o['count'], int(shown(at(o, 5)).sum()))
    expect(abs(fogged[0] / clear_[0] - 1) < .05 and abs(fogged[1] / max(clear_[1], 1) - 1) < .1, f'motes asked and seen: {clear_} without fog, {fogged} with it')
    room(); pane = box('pane', (-2.06, -.2, 1), (-2.04, 1.2, 2.3)); pane.visible_shadow = False; bpy.context.view_layer.update(); o = p.dust(); n = int(shown(at(o, 5)).sum())
    expect(n > .8 * clear_[1] and abs(o['count'] / clear_[0] - 1) < .1, f'behind glass that casts no shadow: {n} motes of {clear_[1]}')


def live(o): return int(shown(at(o, 10)).sum())


@case('built again in a copied scene, the original keeps its pieces, also after clear')
def _():
    for how in ('FULL_COPY', 'LINK_COPY', 'by hand'):
        for gone in (False, True):
            sc = stage(); o = p.snow(amount=.2); was = live(o)
            if how == 'by hand':
                other = bpy.data.scenes.new('other'); twin = o.copy(); twin.data = o.data.copy(); other.collection.objects.link(twin); o = twin; bpy.context.window.scene = other; other.camera = sc.camera; other.frame_end = 48
                other.collection.objects.link(sc.camera)
            else: bpy.ops.scene.new(type=how)
            with __import__('contextlib').redirect_stdout(__import__('io').StringIO()): p.clear() if gone else p.snow(amount=.2)
            bpy.context.window.scene = sc; sc.frame_set(1); mine = [x for x in sc.objects if x.get(p.MARK)]
            expect(len(mine) == 1 and live(mine[0]) == was, f'{how}, {"clear" if gone else "built again"}: {len(mine)} effects in the first scene, {live(mine[0]) if mine else 0} flakes of {was}')


def dome(radius, half=False):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=radius)
    if half: bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-6], context='VERTS')
    me = bpy.data.meshes.new('sky'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('sky', me); bpy.context.scene.collection.objects.link(o); return o


@case('a sky shelters nothing and thins nothing: a dome, half a dome, a flat cloud, also when hidden in the viewport')
def _():
    stage(); plain = len(seen_now(p.snow(), 10))
    for what in ('dome', 'half', 'cloud', 'unseen dome'):
        stage(); o = dome(200 if what == 'half' else 80, what == 'half') if what != 'cloud' else box('cloud', (-300, -300, 60), (300, 300, 61))
        if what == 'cloud': o.visible_shadow = False
        if what == 'unseen dome': o.hide_viewport = True
        bpy.context.view_layer.update(); n = len(seen_now(p.snow(), 10)); expect(abs(n / plain - 1) < .12, f'{what}: {n} flakes seen, {plain} without it')


@case('what the builder prints: a roof that shades most of it by name, and the pieces it could not make; the air of the lighting skill shelters nothing')
def _():
    stage(); box('lid', (-30, -10, 12), (30, 40, 12.2)); o, text = said(lambda: p.snow(amount=.2)); expect('lid shelters' in text and 'hide it from render' in text, f'a lid over the yard: {text!r}')
    stage(); most, p.MOST = p.MOST, 500
    try: o, text = said(p.snow); expect('pieces asked' in text, f'the cap and not a word: {text!r}')
    finally: p.MOST = most
    stage(); a = box('air', (-3, 4, 3), (1, 8, 3.2)); a['air'] = 'shafts'; o = p.snow(amount=.5); expect(under(o) > 10, f'{under(o)} flakes under the air of air.py')


@case('what moves is followed: a roof, the content of an instance, an array on a moving thing; a still thing moved after the call is named')
def _():
    for how in ('roof', 'instance', 'array'):
        sc = stage(); sc.frame_end = 48; roof = box('roof', (-9, 4, 3), (-5, 8, 3.2))
        if how == 'instance':
            col = bpy.data.collections.new('roofs'); sc.collection.objects.unlink(roof); col.objects.link(roof); e = bpy.data.objects.new('inst', None); e.instance_type, e.instance_collection = 'COLLECTION', col; sc.collection.objects.link(e)
        mover = roof
        if how == 'array':
            hand = bpy.data.objects.new('hand', None); sc.collection.objects.link(hand); m = roof.modifiers.new('a', 'ARRAY'); m.count = 2; m.use_relative_offset = False; m.use_object_offset = True; m.offset_object = hand; mover = hand
        mover.keyframe_insert('location', frame=1); mover.location.x += 6; mover.keyframe_insert('location', frame=48); sc.frame_set(1); o = p.snow(amount=.5)
        M = at(o, 48); P = M[shown(M), :3, 3]; n = int(((P[:, 0] > -3) & (P[:, 0] < 1) & (P[:, 1] > 4.1) & (P[:, 1] < 7.9) & (P[:, 2] < 2.9)).sum())
        expect(n == 0, f'{how}: {n} flakes under where the roof is at frame 48')
    stage(); house = box('house', (-3, 4, 0), (1, 8, 3.2)); p.snow(amount=.2); f = pc.shelters(quiet=True); expect(not f, f'nothing moved: {f}')
    house.location.x = 12; bpy.context.view_layer.update(); f = pc.check(render=False, quiet=True); expect(flagged(f, 'house', 'moved or went'), f'a house moved after the call: {f}')


@case('a builder leaves what was placed and not keyed, and the frame, where they were')
def _():
    sc = stage(); c = sc.camera; c.keyframe_insert('location', frame=1); c.location.x = 3; c.keyframe_insert('location', frame=48); sc.frame_set(5); c.location = (0, -6, 2.5); bpy.context.view_layer.update()
    p.snow(amount=.1); expect(sc.frame_current == 5 and np.allclose(c.location, (0, -6, 2.5)), f'snow() left the camera at {tuple(c.location)}, frame {sc.frame_current}')
    sc.frame_set(7, subframe=.5); c.location.z = 4; p.snow(amount=.1); expect((sc.frame_current, sc.frame_subframe) == (7, .5) and c.location.z == 4, f'frame {sc.frame_current} + {sc.frame_subframe}, height {c.location.z}')


@case('a camera that tilts between the frames of a quick look is read at every frame; a zoom is counted at its wide end')
def _():
    sc = stage(); bpy.data.objects.remove(bpy.data.objects['wall']); c = sc.camera; c.location.z = 10
    for f, a in ((1, 90), (3, 90), (4, 20), (5, 90)): c.rotation_euler.x = math.radians(a); c.keyframe_insert('rotation_euler', frame=f)
    o = p.snow(amount=.1); sc.frame_set(4); v = p.views(c, (4, 4))[0]; P = np.array(p._corners(v, o['near'], o['far'])); need = 2 * np.abs(P[:, 2] - P[:, 2].mean()).max()
    expect(o['hi'][2] - o['lo'][2] >= need, f'a box {o["hi"][2] - o["lo"][2]:.1f} m high for a tilted view that needs {need:.1f}')
    sc = stage(); bpy.data.objects.remove(bpy.data.objects['wall']); sc.camera.data.lens = 20; still = len(seen_now(p.snow(), 1))
    c = sc.camera.data; c.keyframe_insert('lens', frame=1); c.lens = 48; c.keyframe_insert('lens', frame=48); sc.frame_set(1); wide = len(seen_now(p.snow(), 1))
    expect(.8 < wide / still < 1.25, f'a zoom from 20 mm: {wide} flakes at its wide end, {still} for a still 20 mm')


@case('drawn rain is long lines, dust obeys gain, near flakes are see-through, a dead effect and a scene behind the near distance are said')
def _():
    stage(); o = p.rain(amount=.3); M = at(o, 10); real = np.median(np.linalg.norm(M[shown(M), :3, 2], axis=1)); o = p.rain(amount=.3, drawn=True); M = at(o, 10); ink = np.median(np.linalg.norm(M[shown(M), :3, 2], axis=1))
    expect(3.8 < ink / real < 5.2, f'a drawn line is {ink / real:.1f} times the streak')
    def glow():
        o = [x for x in bpy.context.scene.objects if x.get(p.MARK)][0]
        return max(next(n for n in s.data.materials[0].node_tree.nodes if n.type == 'EMISSION').inputs['Strength'].default_value for s in (n.inputs['Object'].default_value for n in o.modifiers[0].node_group.nodes if n.label == 'piece'))
    room(); p.dust(); one = glow(); p.dust(gain=3); expect(2.8 < glow() / one < 3.2, f'gain 3 gives {glow() / one:.1f} times the light')
    stage(); o = p.snow(amount=.1); nt = next(n for n in o.modifiers[0].node_group.nodes if n.label == 'piece').inputs['Object'].default_value.data.materials[0].node_tree
    away = next((n for n in nt.nodes if n.type == 'CAMERA'), None); far = away and next(l.to_node for l in nt.links if l.from_node == away)
    expect(far and far.inputs['To Min'].default_value < .7 and far.inputs['From Max'].default_value > far.inputs['From Min'].default_value, 'a flake at the lens is as solid as a far one')
    stage(); p.snow(amount=.1, ground=100.0); f = pc.check(render=False, quiet=True); expect(flagged(f, 'no pieces in any frame'), f'an effect with nothing in it: {f}')
    stage(); bpy.data.objects.remove(bpy.data.objects['wall']); bpy.data.objects.remove(bpy.data.objects['ground']); box('pebble', (-.1, -2.1, 1.3), (.1, -1.9, 1.5)); bpy.context.view_layer.update(); p.snow(amount=.1)
    f = pc.check(render=False, quiet=True); expect(flagged(f, 'nearer the camera than the nearest piece'), f'a scene nearer than any flake: {f}')


@case("a tree's leaves: sized by its crown, carried by the wind, and some fall near the camera")
def _():
    import tree
    long = []
    for scale in (1, 2):
        stage(); oak = tree.grow('oak', height=6, seed=2, detail=.08, season='autumn', at=(0, 12, 0)); oak.wood.scale = (scale,) * 3; bpy.context.view_layer.update(); o = p.leaves(oak)
        long.append(np.median([max(n.inputs['Object'].default_value.dimensions) for n in o.modifiers[0].node_group.nodes if n.label == 'piece']))
    expect(1.85 < long[1] / long[0] < 2.15, f'a tree twice as large sheds leaves {long[1] / long[0]:.2f} times as long')
    stage(); oak = tree.grow('oak', height=6, seed=2, detail=.08, season='autumn', at=(0, 12, 0))
    mid = []
    for wind in (0.0, 1.5):
        o = p.leaves(oak, wind=wind, amount=2); M = at(o, 24); P = M[shown(M), :3, 3]; mid.append(float(P[P[:, 2] < 2, 0].mean()))
    expect(mid[1] - mid[0] > .8, f'wind of 1.5 m/s moves the fallen part of the leaves by {mid[1] - mid[0]:.2f} m')
    M = at(o, 24); P = M[shown(M), :3, 3]; near = int((P[:, 1] < 7).sum()); expect(near >= 5, f'{near} leaves on the way from the camera to the tree')


@case('pictures: snow, rain and dust show in Cycles')
def _():
    for kind in ('snow', 'rain', 'dust'):
        o = make(kind); sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = 320, 200; shots = []
        for hide in (False, True):
            o.hide_render = hide; sc.render.filepath = out(f'{kind}_{hide}.png'); bpy.ops.render.render(write_still=True); shots.append(pixels(sc.render.filepath)[..., :3])
        share = float((np.abs(shots[0] - shots[1]).max(2) > 8 / 255).mean()); metric(f'{kind}: share of the picture that the pieces change', share)
        expect(share > (.0015 if kind == 'dust' else .004), f'{kind} changes {share:.2%} of the picture')


@case('pictures: drawn snow shows in Eevee', needs='eevee')
def _():
    o = make('snow', drawn=True); sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'; sc.eevee.taa_render_samples = 4; shots = []
    for hide in (False, True):
        o.hide_render = hide; sc.render.filepath = out(f'eevee_{hide}.png'); bpy.ops.render.render(write_still=True); shots.append(pixels(sc.render.filepath)[..., :3])
    share = float((np.abs(shots[0] - shots[1]).max(2) > 40 / 255).mean()); expect(share > .004, f'drawn snow changes {share:.2%} of the picture')


main()
