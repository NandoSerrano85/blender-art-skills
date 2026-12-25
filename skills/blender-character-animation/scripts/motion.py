"""Rigs, keys and loops from Python, on every Blender since 4.2 (it hides the 5.x change from action.fcurves to slots and channelbags).

    import motion as m
    rig = m.rig('fox', {'body': ((0,0,.2),(0,0,.6),None), 'head': ((0,0,.6),(0,0,1.1),'body'), 'tail.1': (..., 'body'), 'tail.2': (..., 'tail.1')})
    m.bind(mesh, rig, 'head')                      m.bind_chain(tail, rig, ['tail.1', 'tail.2'])
    m.pose(rig, 'head', {1: (0,0,0), 9: (18,0,0), 14: (-6,0,0), 20: (0,0,0)})          # degrees, turning about the world axes
    m.follow(rig, ['tail.1', 'tail.2'], loop=48);  m.check_loop(rig, 48)
"""
import math
import bpy
from mathutils import Vector, Matrix, Quaternion, Euler


# ------------------------------------------------------------------ curves
def curves(action):
    """Every F-curve of an action, in any version."""
    if action is None: return []
    if hasattr(action, 'fcurves') and not (hasattr(action, 'layers') and len(action.layers)): return list(action.fcurves)
    return [f for layer in action.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]


def of(obj): return curves(obj.animation_data.action) if obj.animation_data else []


def key(target, path, frames, index=-1, ease='BEZIER'):
    """key(obj, 'location', {1: (0,0,0), 12: (0,0,.3)}) or key(light, 'energy', {1: 10, 24: 40}). ease: BEZIER, LINEAR, CONSTANT, BACK, BOUNCE, ELASTIC..."""
    for f, v in frames.items():
        if index >= 0: getattr(target, path)[index] = v
        elif path.startswith('['): target[path.strip('["]')] = v
        else: setattr(target, path, v)
        target.keyframe_insert(path, index=index, frame=f)
    ad = target.animation_data
    for c in curves(ad.action):
        if c.data_path == path:
            for k in c.keyframe_points: k.interpolation = ease
    return target


def ease(target, kind='BEZIER', handles='AUTO_CLAMPED'):
    for c in of(target):
        for k in c.keyframe_points: k.interpolation, k.handle_left_type, k.handle_right_type = kind, handles, handles
        c.update()


def cycle(target):
    """Repeat for ever, with the join as smooth as the middle. The first and last key must hold the same value."""
    for c in of(target):
        if not any(m.type == 'CYCLES' for m in c.modifiers): c.modifiers.new('CYCLES')


def on_twos(target, step=2, start=1):
    """Hold each drawing for `step` frames, like hand-drawn animation: 2 is standard anime, 3 is a limited, posed look. Keep the camera and
    effects on ones. Leave smooth 3D-looking work alone."""
    for c in of(target):
        for m in [m for m in c.modifiers if m.type == 'STEPPED']: c.modifiers.remove(m)
        m = c.modifiers.new('STEPPED'); m.frame_step, m.frame_offset = step, start


# ------------------------------------------------------------------ rigs
def rig(name, bones):
    """bones: {name: (head, tail, parent)} in world space. Parents first."""
    data = bpy.data.armatures.new(name); obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    vl = bpy.context.view_layer; old = vl.objects.active
    vl.objects.active = obj; obj.select_set(True)
    with bpy.context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
        bpy.ops.object.mode_set(mode='EDIT')
        for n, (h, t, p) in bones.items():
            b = data.edit_bones.new(n); b.head, b.tail = h, t
            if p: b.parent = data.edit_bones[p]
        bpy.ops.object.mode_set(mode='OBJECT')
    vl.objects.active = old
    for b in obj.pose.bones: b.rotation_mode = 'QUATERNION'
    obj['order'] = list(bones)
    return obj


def bind(mesh, rig, bone):
    """The whole object follows one bone: heads, eyes, buttons, props. No soft edges, no surprises."""
    g = mesh.vertex_groups.new(name=bone); g.add(range(len(mesh.data.vertices)), 1.0, 'REPLACE')
    return _attach(mesh, rig)


def bind_chain(mesh, rig, bones, soft=0.5):
    """Bend smoothly along a chain: arms, legs, tails, long hair. Weights fade across each joint over `soft` of a bone's length."""
    B = [rig.data.bones[b] for b in bones]
    G = [mesh.vertex_groups.new(name=b) for b in bones]
    M = rig.matrix_world.inverted() @ mesh.matrix_world
    for v in mesh.data.vertices:
        p = M @ v.co; w = [1.0] + [0.0] * (len(B) - 1)
        for i in range(1, len(B)):                          # how far past each joint this point is
            j, axis = B[i].head_local, ((B[i].tail_local - B[i].head_local).normalized() + (B[i - 1].tail_local - B[i - 1].head_local).normalized()).normalized()
            r = soft * min(B[i].length, B[i - 1].length)
            t = max(0, min(1, (p - j).dot(axis) / (2 * r) + 0.5)); t = t * t * (3 - 2 * t)
            w[i] = w[i - 1] * t; w[i - 1] *= 1 - t
        for g, x in zip(G, w):
            if x > 0.001: g.add([v.index], x, 'REPLACE')
    return _attach(mesh, rig)


def bind_auto(mesh, rig, bones=None, reach=1.7, smooth=12):
    """Weights for a whole figure from the distance to each bone, limited to the nearest few and smoothed over the skin. It needs no closed
    or clean mesh, so it works where automatic weights fail. Check shoulders, hips and knees in extreme poses and repaint those."""
    import numpy as np
    B = [rig.data.bones[b] for b in (bones or [b.name for b in rig.data.bones if b.use_deform and b.name != 'root'])]
    me = mesh.data; n = len(me.vertices); M = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    P = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    D = np.empty((n, len(B)))
    for i, b in enumerate(B):
        a, c = np.array(b.head_local), np.array(b.tail_local); d = c - a; t = np.clip((P - a) @ d / max(d @ d, 1e-9), 0, 1); D[:, i] = np.linalg.norm(P - (a + t[:, None] * d), axis=1)
    k = D.min(1, keepdims=True) + 1e-5; W = np.clip((reach - D / k) / (reach - 1), 0, 1) ** 2
    E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2); deg = np.bincount(E.ravel(), minlength=n)[:, None].clip(1)
    for _ in range(smooth):
        N = np.zeros_like(W); np.add.at(N, E[:, 0], W[E[:, 1]]); np.add.at(N, E[:, 1], W[E[:, 0]]); W = (W + N / deg) / 2
    cut = np.sort(W, 1)[:, -4:-3] if W.shape[1] > 4 else 0; W = np.where(W >= cut, W, 0); W /= W.sum(1, keepdims=True)
    for i, b in enumerate(B):
        g = mesh.vertex_groups.get(b.name) or mesh.vertex_groups.new(name=b.name)
        q = np.round(W[:, i], 2)                            # equal weights are added together, which is much faster
        for w in np.unique(q[q > 0]): g.add(np.nonzero(q == w)[0].tolist(), float(w), 'REPLACE')
    return _attach(mesh, rig)


def copy_weights(source, mesh, rig):
    """Give clothes the weights of the nearest skin beneath, so they bend with it and never poke through more than the body does."""
    from mathutils.kdtree import KDTree
    t = KDTree(len(source.data.vertices)); S = source.matrix_world
    for v in source.data.vertices: t.insert(S @ v.co, v.index)
    t.balance(); names = [g.name for g in source.vertex_groups]; G = {k: mesh.vertex_groups.get(k) or mesh.vertex_groups.new(name=k) for k in names}
    for v in mesh.data.vertices:
        w = {}
        for _, i, d in t.find_n(mesh.matrix_world @ v.co, 3):
            for g in source.data.vertices[i].groups: w[g.group] = w.get(g.group, 0) + g.weight / (d + 1e-4)
        s = sum(w.values()) or 1
        for g, x in w.items(): G[names[g]].add([v.index], x / s, 'REPLACE')
    return _attach(mesh, rig)


def _attach(mesh, rig):
    if not any(m.type == 'ARMATURE' for m in mesh.modifiers):
        a = mesh.modifiers.new('Armature', 'ARMATURE'); a.object = rig
        mesh.modifiers.move(len(mesh.modifiers) - 1, 0)      # deform first, then bevel, smooth and outline
    mesh.parent = rig; mesh.matrix_parent_inverse = rig.matrix_world.inverted()
    return mesh


def pose(rig, bone, rotate=None, move=None, stretch=None):
    """Keys for one bone. rotate {frame: (x, y, z) degrees about the WORLD axes at rest}, so x is always a nod and z always a turn, however the
    bone was drawn. move {frame: (x, y, z)} metres. stretch {frame: s} squash and stretch along the bone, keeping its volume."""
    pb = rig.pose.bones[bone]; rest = pb.bone.matrix_local.to_3x3()
    for f, e in (rotate or {}).items():
        q = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
        pb.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion(); pb.keyframe_insert('rotation_quaternion', frame=f)
    for f, v in (move or {}).items():
        pb.location = rest.inverted() @ Vector(v); pb.keyframe_insert('location', frame=f)
    for f, s in (stretch or {}).items():
        k = 1 / math.sqrt(max(s, 0.05)); pb.scale = (k, s, k); pb.keyframe_insert('scale', frame=f)
    same_way(rig)
    return pb


def same_way(rig):
    """Keep neighbouring quaternion keys on the same side, or the bone spins the long way round between them."""
    rows = {}
    for c in of(rig):
        if c.data_path.endswith('rotation_quaternion'): rows.setdefault(c.data_path, {})[c.array_index] = c
    for q in rows.values():
        if len(q) < 4: continue
        n = min(len(q[i].keyframe_points) for i in range(4)); prev = None
        for k in range(n):
            v = [q[i].keyframe_points[k].co[1] for i in range(4)]
            if prev and sum(a * b for a, b in zip(v, prev)) < 0:
                v = [-x for x in v]
                for i in range(4): q[i].keyframe_points[k].co[1] = v[i]
            prev = v
        for i in range(4): q[i].update()


# ------------------------------------------------------------------ the parts that arrive late
def follow(rig, bones, loop, start=1, stiff=2.2, damp=0.32, hang=0.35, limit=40, steps=6):
    """Overlap for tails, ears, hair, skirts, antennae: each bone's tip is a small weight on a spring, dragged along by its parent, so it trails a
    movement and swings on after it stops. Run after the main poses are keyed. The clip is repeated until the swing settles into the loop,
    so the join is clean. stiff: swings a second. damp: 0.15 whippy, 0.6 heavy. hang: 1 hangs straight down, 0 keeps the drawn angle."""
    sc = bpy.context.scene; fps = sc.render.fps; B = rig.data.bones
    rest = {b: B[b].matrix_local.copy() for b in B.keys()}
    for name in bones:                                      # root first, so each link hangs from one that has already settled
        b, p = B[name], B[name].parent
        r0, t0 = b.head_local.copy(), b.tail_local.copy(); goal = []
        for f in range(start, start + loop):
            sc.frame_set(f)
            D = rig.pose.bones[p.name].matrix @ rest[p.name].inverted() if p else Matrix()
            a = D @ r0; goal.append((a, (D @ t0).lerp(a + Vector((0, 0, -1)) * b.length, hang) if hang else D @ t0, D.to_quaternion()))
        base = [((g[1] - g[0]).normalized()) for g in goal]
        w = 2 * math.pi * stiff / fps / steps; x, v, tips = goal[0][1].copy(), Vector(), [None] * loop
        for _ in range(4):
            for i in range(loop):
                for k in range(steps):
                    g = goal[i - 1][1].lerp(goal[i][1], (k + 1) / steps); v += (g - x) * w * w - v * 2 * damp * w; x += v
                tips[i] = x.copy()
        R = rest[name].to_3x3(); d0 = (t0 - r0).normalized(); pb = rig.pose.bones[name]; prev = None
        for i in range(loop + 1):
            a, _, q = goal[i % loop]; d = q.inverted() @ (tips[i % loop] - a).normalized()
            rot = d0.rotation_difference(d); ax, an = rot.to_axis_angle(); an = max(-math.radians(limit), min(math.radians(limit), an))
            local = (R.inverted() @ Quaternion(ax, an).to_matrix() @ R).to_quaternion()
            if prev and local.dot(prev) < 0: local.negate()
            prev = local; pb.rotation_quaternion = local; pb.keyframe_insert('rotation_quaternion', frame=start + i)
    return rig


# ------------------------------------------------------------------ checks and output
def check_loop(target, length, start=1, tolerance=0.02):
    """The frame after the last must equal the first, in place and in speed. Prints what jumps."""
    bad = []                                                # speed counts only if the join is rougher than every other frame
    for c in of(target):
        a, b = c.evaluate(start), c.evaluate(start + length)
        va, vb = c.evaluate(start + 1) - a, b - c.evaluate(start + length - 1)
        span = max((k.co[1] for k in c.keyframe_points), default=0) - min((k.co[1] for k in c.keyframe_points), default=0)
        if abs(a - b) > tolerance * max(span, 0.05): bad.append(f'{c.data_path}[{c.array_index}] jumps by {b - a:+.3f} at the join')
        elif abs(va - vb) > 0.05 * max(span, 0.05) and abs(va - vb) > 1.25 * max(abs(c.evaluate(f + 1) - 2 * c.evaluate(f) + c.evaluate(f - 1)) for f in range(start + 1, start + length)): bad.append(f'{c.data_path}[{c.array_index}] changes speed at the join')
    print(f'Loop of {length} frames: ' + ('closes cleanly' if not bad else f'{len(bad)} problems')); [print('  -', b) for b in bad[:12]]
    return not bad


def frames(folder, start, count, step=1):
    """Render frames start, start+step, ... as 0000.png, 0001.png. A loop stops one short of the repeat."""
    import os
    os.makedirs(folder, exist_ok=True); sc = bpy.context.scene; out = []
    for i in range(0, count, step):
        sc.frame_set(start + i); sc.render.filepath = os.path.join(folder, f'{i // step:04d}.png'); bpy.ops.render.render(write_still=True); out.append(sc.render.filepath)
    return out


def join(paths, dst, fps=24, scale=1.0):
    """PNG frames -> looping .webp, .gif or .mp4 (needs Pillow, or ffmpeg for mp4). Transparent frames stay transparent in WebP."""
    if dst.endswith('.mp4'):
        import subprocess, os
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(os.path.dirname(paths[0]), '%04d.png'), '-pix_fmt', 'yuv420p', '-crf', '16', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', dst], check=True); return dst
    from PIL import Image
    ims = [Image.open(p) for p in paths]
    if scale != 1: ims = [i.resize((round(i.width * scale), round(i.height * scale)), Image.LANCZOS) for i in ims]
    if dst.endswith('.webp'): ims[0].save(dst, save_all=True, append_images=ims[1:], duration=round(1000 / fps), loop=0, quality=88, method=4)
    else:
        q = [i.convert('RGB').quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for i in ims]
        q[0].save(dst, save_all=True, append_images=q[1:], duration=round(1000 / fps), loop=0)
    return dst


def strip(paths, dst, columns=8, width=240):
    """All frames on one sheet: the quickest way to see spacing, pops and dead poses without playing it."""
    from PIL import Image
    ims = [Image.open(p).convert('RGBA') for p in paths]; h = round(width * ims[0].height / ims[0].width)
    W = Image.new('RGB', (columns * width, -(-len(ims) // columns) * h), (225, 230, 230))
    for i, im in enumerate(ims): im = im.resize((width, h), Image.BOX); W.paste(im, ((i % columns) * width, i // columns * h), im)
    W.save(dst); return dst
