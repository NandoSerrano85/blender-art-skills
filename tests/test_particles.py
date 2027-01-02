"""blender-particles: dust in a beam, snow, rain and leaves as a formula of the frame, and the checks of particles."""
SECONDS = 100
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
    long = [max(s.dimensions) for s in sources]; length = tree.SPECIES['oak']['leaf']['length']; expect(all(.8 * length < x < 1.25 * length for x in long), f'a leaf of {long} m for an oak with {length} m')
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
    p.snow(); p.snow(); p.rain(); expect(len([o for o in sc.objects if o.get('particles')]) == 2, 'a second call does not replace the first')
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
    f = pc.exported(path, quiet=True); expect(any(x.severity == 'should fix' and 'holds nothing of snow' in x for x in f), f'a glb of the yard: {f}')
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
    stage(); system(hide=False); f = pc.check(render=False, quiet=True); expect(flagged(f, 'emitter', 'shows'), f'an emitter that shows: {f}')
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
    stage(); p.snow(amount=40, drawn=True); f = pc.check(render=False, quiet=True); expect(flagged(f, 'covers'), f'too many: {f}')
    stage(); p.snow(area=((-3, -16, 0), (3, -10, 5))); f = pc.check(render=False, quiet=True); expect(flagged(f, 'before the camera'), f'behind the camera: {f}')
    stage(); p.snow(area=((-150, -150, 0), (150, 150, 6))); f = pc.check(render=False, quiet=True); expect(flagged(f, 'not to be seen'), f'spread over a field: {f}')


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
