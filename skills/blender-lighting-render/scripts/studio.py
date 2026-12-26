"""Lights, camera and render settings that fit the subject whatever its size. Everything measures the objects first, so the same call works
for a ring and for a castle.

    import studio as s
    s.window(objs, side=-60)                      # or three_point, softbox, golden_hour, moonlight, overcast, night_lamp
    cam = s.camera(objs, azimuth=25, elevation=12, lens=70, margin=1.25, thirds=(0.1, 0))
    s.render('out.png', quality='final', size=(1600, 1200))
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'studio.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector


def _lin(c):
    if not isinstance(c, str): return tuple(c)[:3]
    v = [int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)


def points(objs=None):
    bpy.context.view_layer.update()
    objs = [o for o in (objs or bpy.context.scene.objects) if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'} and not o.hide_render and not o.get('studio')]
    return [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]


def surface(objs=None):
    """Points on the real surface of the meshes (modifiers applied), where the corners of the boxes around them are not exact enough."""
    objs = [o for o in (objs or bpy.context.scene.objects) if o.type == 'MESH' and not o.hide_render and not o.get('studio')]
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P = []
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); step = max(1, len(me.vertices) // 3000)
        P += [o.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; ev.to_mesh_clear()
    return P or points(objs)


def bounds(objs=None):
    """Centre and radius of what is being photographed."""
    p = points(objs)
    lo, hi = (Vector(f(q[i] for q in p) for i in range(3)) for f in (min, max))
    return (lo + hi) / 2, (hi - lo).length / 2


def direction(azimuth, elevation):
    """Azimuth 0 is in front of the subject (toward -Y), 90 is its left (+X), 180 behind. Elevation in degrees above the horizon."""
    a, e = math.radians(azimuth), math.radians(elevation)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


# ------------------------------------------------------------------ lights
def clear():
    for o in [o for o in bpy.data.objects if o.get('studio')]: bpy.data.objects.remove(o)


def area(name, target, radius, azimuth, elevation, strength=1.0, color='#ffffff', size=1.2, distance=3.0, shape='RECTANGLE', aspect=1.0):
    """A soft light. strength 1 exposes a pale surface to about middle-bright whatever the distance, so ratios between lights are easy to
    read: key 1, fill 0.3. size is relative to the subject: 0.3 crisp, 1 soft, 2 or more wraps round."""
    d = radius * distance
    L = bpy.data.lights.new(name, 'AREA')
    L.shape, L.size, L.size_y = shape, radius * size, radius * size * aspect
    L.energy, L.color = 7.5 * d * d * strength, _lin(color)
    o = bpy.data.objects.new(name, L); o['studio'] = 1
    bpy.context.scene.collection.objects.link(o)
    o.location = target + direction(azimuth, elevation) * d
    o.rotation_euler = (target - o.location).to_track_quat('-Z', 'Y').to_euler()
    return o


def sun(azimuth, elevation, strength=3.0, color='#ffffff', softness=1.0):
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy, L.color, L.angle = strength, _lin(color), math.radians(softness)
    o = bpy.data.objects.new('sun', L); o['studio'] = 1
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-direction(azimuth, elevation)).to_track_quat('-Z', 'Y').to_euler()
    return o


def world(top='#8fb4d8', horizon='#f2e6d4', ground='#8a7a68', strength=0.4, show=None):
    """A sky from three colours: soft light from everywhere, cool from above and warm from below. show= puts a plain backdrop colour
    behind the picture without changing the light."""
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new('World'); sc.world = w
    if hasattr(w, 'use_nodes') and not w.use_nodes: w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    N = nt.nodes.new
    co, sep, ramp, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeValToRGB'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    m = N('ShaderNodeMath'); m.operation, m.inputs[1].default_value, m.inputs[2].default_value = 'MULTIPLY_ADD', 0.5, 0.5
    nt.links.new(co.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], m.inputs[0]); nt.links.new(m.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.42, (*_lin(ground), 1); e[1].position, e[1].color = 0.95, (*_lin(top), 1)
    x = e.new(0.52); x.color = (*_lin(horizon), 1)
    nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength
    if show:
        path, plain, mix = N('ShaderNodeLightPath'), N('ShaderNodeBackground'), N('ShaderNodeMixShader')
        plain.inputs[0].default_value = (*_lin(show), 1)
        nt.links.new(path.outputs['Is Camera Ray'], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(plain.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    else: nt.links.new(bg.outputs[0], out.inputs[0])
    return w


def hdri(path, strength=1.0, rotate=0):
    """Light the scene with a photographed panorama: the quickest believable daylight or studio, and good reflections on metal and glass."""
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new('World'); sc.world = w
    if hasattr(w, 'use_nodes') and not w.use_nodes: w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new
    co, mp, tex, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeMapping'), N('ShaderNodeTexEnvironment'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    tex.image = bpy.data.images.load(path, check_existing=True)
    mp.inputs['Rotation'].default_value[2] = math.radians(rotate)
    bg.inputs[1].default_value = strength
    for a, b in ((co.outputs['Generated'], mp.inputs[0]), (mp.outputs[0], tex.inputs[0]), (tex.outputs[0], bg.inputs[0]), (bg.outputs[0], out.inputs[0])): nt.links.new(a, b)


def three_point(objs=None, key=-40, warm=0.5, contrast=0.6):
    """The dependable portrait set: key from one side, weak fill from the other, a rim behind to cut the subject out of the background."""
    clear(); c, r = bounds(objs)
    area('key', c, r, key, 38, 1.0, _mix('#ffffff', '#ffd9b0', warm), 1.0)
    area('fill', c, r, key + 95, 12, 0.42 * (1 - contrast) + 0.06, _mix('#ffffff', '#bcd4ff', warm), 2.4)
    area('rim', c, r, key + 200, 42, 1.3, '#ffffff', 0.7)
    world('#8f9fb5', '#a8a4a0', '#6a625c', 0.18)


def softbox(objs=None, backdrop='#e9e4dc'):
    """Clean catalogue light: a large overhead box, strips at both sides for long highlights, an even background."""
    clear(); c, r = bounds(objs)
    area('top', c, r, 170, 72, 0.85, '#fffaf2', 2.0); area('left strip', c, r, -75, 18, 0.55, '#ffffff', 0.5, aspect=4); area('right strip', c, r, 70, 14, 0.32, '#f3f7ff', 0.4, aspect=4)
    world('#ffffff', '#f4f2ee', '#d8d2c8', 0.35, show=backdrop)


def window(objs=None, side=-70, warm=0.6, contrast=0.55):
    """Daylight through a window to one side and a little behind: the light of food photographs and still lifes."""
    clear(); c, r = bounds(objs)
    sign = 1 if side > 0 else -1
    area('window', c, r, side + 20 * sign, 36, 1.7, _mix('#ffffff', '#ffe0b8', warm), 1.3, 3.2)
    area('bounce', c, r, -side, 14, 0.7 * (1 - contrast) + 0.08, '#ffe9d2', 2.8)
    world('#a9c3e6', '#efe4d4', '#c9ae92', 0.5)


def panes(objs=None, azimuth=-60, elevation=30, strength=2.2, color='#ffdca8', across=2, up=3, opening=1.6, bar=0.10, softness=1.2):
    """Sun through a window frame: patches of light with the shadows of the bars. Add it to window() to give a plain wall and table a story.
    opening: height of the whole window compared with the subject."""
    c, r = bounds(objs); d = direction(azimuth, elevation)
    sun(azimuth, elevation, strength, color, softness)
    H, big = r * opening * 2, r * 30; W = H * across / up * 1.1
    cw, ch, b = W / across, H / up, H * bar / 2
    xs = [-big] + [x for i in range(across) for x in (-W / 2 + i * cw + b, -W / 2 + (i + 1) * cw - b)] + [big]
    ys = [-big] + [y for i in range(up) for y in (-H / 2 + i * ch + b, -H / 2 + (i + 1) * ch - b)] + [big]
    v = [(x, y, 0) for y in ys for x in xs]; n = len(xs)
    f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n - 1) if not (i % 2 and j % 2)]
    me = bpy.data.meshes.new('window frame'); me.from_pydata(v, [], f)
    o = bpy.data.objects.new('window frame', me); o['studio'] = 1; bpy.context.scene.collection.objects.link(o)
    o.location = c + d * r * 6; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    for k in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter'): setattr(o, 'visible_' + k, False)
    return o


def golden_hour(objs=None, azimuth=-125, elevation=11):
    clear(); sun(azimuth, elevation, 5.0, '#ffb066', 1.5); world('#6d8fc4', '#ffcf9a', '#6b5a4c', 0.42)


def overcast(objs=None):
    clear(); sun(-30, 60, 0.8, '#f3f6ff', 60); world('#dfe7f0', '#e9ebec', '#8c8a80', 0.95)


def moonlight(objs=None, azimuth=140):
    clear(); sun(azimuth, 42, 0.9, '#9fbcff', 2); world('#0f1b3a', '#223358', '#0a0f1c', 0.5)


def night_lamp(at, objs=None, color='#ffb45e', strength=1.0, size=0.04):
    """A lit lamp inside the picture, over a dim blue room. at: where the bulb is."""
    clear(); c, r = bounds(objs)
    L = bpy.data.lights.new('lamp', 'POINT'); L.energy, L.color, L.shadow_soft_size = 7.5 * r * r * 3 * strength, _lin(color), size
    o = bpy.data.objects.new('lamp', L); o['studio'] = 1; o.location = at; bpy.context.scene.collection.objects.link(o)
    area('moon through window', c, r, 150, 40, 0.16, '#7ea0ff', 1.5); world('#1a2342', '#1e2540', '#141018', 0.22)
    return o


def _mix(a, b, t):
    x, y = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return '#%02x%02x%02x' % tuple(round(p + (q - p) * t) for p, q in zip(x, y))


# ------------------------------------------------------------------ camera
def camera(objs=None, azimuth=25, elevation=12, lens=70, margin=1.2, thirds=(0, 0), size=(1600, 1200), ortho=False, focus=None, fstop=None, roll=0):
    """Frame the subject exactly. margin 1.2 leaves a fifth of air. thirds moves the subject in the frame: (0.12, 0) puts it right of
    centre, by shifting the lens, so the perspective does not change. lens: 24 to 35 a place, 50 to 85 objects and people, 100+ flat and
    graphic. fstop turns on focus blur; focus is an object or a point (default the nearest face of the subject)."""
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
    data = bpy.data.cameras.new('camera'); cam = bpy.data.objects.new('camera', data)
    sc.collection.objects.link(cam); sc.camera = cam
    c, r = bounds(objs); P = points(objs)
    d = direction(azimuth, elevation)
    q = (-d).to_track_quat('-Z', 'Y')
    right, up = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    asp = size[0] / size[1]
    data.lens, data.sensor_width = lens, 36
    if ortho:
        data.type = 'ORTHO'
        xs, ys = [(p - c).dot(right) for p in P], [(p - c).dot(up) for p in P]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        c = c + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
        data.ortho_scale = max(w, h * asp) * margin if asp >= 1 else max(w / asp, h) * margin
        dist = r * 6
    else:
        tx = 18 / lens * (1 if asp >= 1 else asp); ty = tx / asp
        dist = r * 4
        for _ in range(12):                           # settle distance and centring together
            eye = c + d * dist
            s = [((p - eye).dot(right) / -(p - eye).dot(d), (p - eye).dot(up) / -(p - eye).dot(d)) for p in P]
            x0, x1, y0, y1 = min(a for a, _ in s), max(a for a, _ in s), min(b for _, b in s), max(b for _, b in s)
            c = c + right * (x0 + x1) / 2 * dist + up * (y0 + y1) / 2 * dist
            dist *= max((x1 - x0) / 2 / tx, (y1 - y0) / 2 / ty) * margin
    cam.location = c + d * dist
    from mathutils import Quaternion
    cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = q @ Quaternion((0, 0, 1), math.radians(roll))
    data.shift_x, data.shift_y = -thirds[0], -thirds[1]
    data.clip_start, data.clip_end = max(dist / 1000, 1e-4), dist * 100 + r * 200
    if fstop:
        data.dof.use_dof, data.dof.aperture_fstop = True, fstop
        S = surface(objs); near, far = min((cam.location - p).dot(d) for p in S), max((cam.location - p).dot(d) for p in S)      # the surface itself: the box round a ball
        data.dof.focus_distance = near + (far - near) * 0.2 if focus is None else (cam.location - (focus.matrix_world.translation if hasattr(focus, 'matrix_world') else Vector(focus))).dot(d)
    bpy.context.view_layer.update()
    return cam


def sweep(objs=None, color='#e6ddd0', rough=0.9, scale=9.0):
    """A studio backdrop: a floor that curves up into a wall, so there is no horizon line."""
    c, r = bounds(objs); P = points(objs); z = min(p.z for p in P)
    w, y0, y1, R = r * scale, c.y - r * scale, c.y + r * 3.2, r * 1.6
    prof = [(y0, 0), (y1 - R, 0)] + [(y1 - R + R * math.sin(t * math.pi / 40), R - R * math.cos(t * math.pi / 40)) for t in range(1, 21)] + [(y1, r * scale)]
    v = [(c.x + sx * w, y, z + h) for y, h in prof for sx in (-1, 1)]
    me = bpy.data.meshes.new('sweep'); me.from_pydata(v, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new('sweep', me); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new('sweep')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*_lin(color), 1); b.inputs['Roughness'].default_value = rough
    me.materials.append(m)
    return o


# ------------------------------------------------------------------ rendering
def eevee():
    """The name of the Eevee engine: 'BLENDER_EEVEE' on Blender 5 (it was 'BLENDER_EEVEE_NEXT' on 4.2 to 4.5, which older scripts still write)."""
    return 'BLENDER_EEVEE'


def gpu():
    """Turn on the best GPU backend this computer has for Cycles. Returns its name, or None when there is only the processor."""
    try: prefs = bpy.context.preferences.addons['cycles'].preferences
    except (KeyError, AttributeError): return None
    for kind in ('OPTIX', 'METAL', 'CUDA', 'HIP', 'ONEAPI'):
        try: prefs.compute_device_type = kind
        except TypeError: continue
        prefs.get_devices_for_type(kind) if hasattr(prefs, 'get_devices_for_type') else prefs.get_devices()
        dev = [d for d in prefs.devices if d.type == kind]
        if dev:
            for d in prefs.devices: d.use = d.type == kind
            return kind
    return None


QUALITY = {'draft': (24, 0.1, 50), 'preview': (64, 0.05, 60), 'final': (256, 0.015, 100), 'hero': (1024, 0.006, 100)}


def settings(quality='preview', engine='CYCLES', transparent=False, look='AgX', contrast='Medium High Contrast', exposure=0.0):
    """look 'AgX' for realistic light (bright areas roll off to white like film), 'Standard' for flat, cel and pixel-exact colours."""
    sc = bpy.context.scene
    samples, noise, pct = QUALITY[quality]
    sc.render.resolution_percentage = pct
    sc.render.film_transparent = transparent
    if engine == 'CYCLES':
        sc.render.engine = 'CYCLES'; cy = sc.cycles
        cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = samples, True, noise
        cy.use_denoising = True
        try: cy.denoiser = 'OPENIMAGEDENOISE'
        except TypeError: pass
        cy.sample_clamp_indirect, cy.blur_glossy = 6.0, 0.5              # fewer fireflies
        cy.max_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 10, 10, 16
        cy.device = 'GPU' if gpu() else 'CPU'
    else:
        sc.render.engine = eevee(); ev = sc.eevee
        ev.taa_render_samples = {'draft': 16, 'preview': 32, 'final': 128, 'hero': 256}[quality]
        for k, v in (('use_raytracing', True), ('use_shadows', True), ('use_fast_gi', True)):
            if hasattr(ev, k): setattr(ev, k, v)
    v = sc.view_settings
    try: v.view_transform = look
    except TypeError: v.view_transform = 'Standard'                    # an older or cut-down colour setup
    v.exposure, v.gamma = exposure, 1.0
    v.look = 'None'
    if look == 'AgX' and contrast:
        for name in (f'AgX - {contrast}', contrast):
            try: v.look = name; break
            except TypeError: continue
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'
    sc.render.image_settings.color_depth = '16' if quality in ('final', 'hero') else '8'
    return sc


def render(path, quality='preview', size=None, percent=None, **kw):
    sc = settings(quality, **kw)
    if size: sc.render.resolution_x, sc.render.resolution_y = size
    if percent: sc.render.resolution_percentage = percent
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path
