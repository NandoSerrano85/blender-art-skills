"""The proof sheets beside this file:  python sheets.py [names]   (bpy, numpy, Pillow). Each: the sculpt, the quad skin's edges, the skin, and
the distance from the sculpt to the skin painted on the sculpt (blue 0, yellow half, red at 3 % of the size or more)."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', 'blender-modeling', 'scripts'))
from shapes import *
import quads
from mathutils import Matrix
from PIL import Image, ImageDraw

RED = .03
ASK = {'ball': (2000, True), 'head': (2000, True), 'rock': (2000, False), 'creature': (6000, True), 'shells': (6000, False)}
VIEW = {'sword': (25, 10), 'dumbbell': (20, 20), 'chair': (35, 20), 'sleeve': (25, 35), 'horned': (20, 10), 'ball': (25, 10), 'head': (30, 5), 'rock': (20, 30), 'creature': (55, 10), 'shells': (40, 15)}      # turned, looking down


def material(name, colour=None, attribute=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputMaterial')
    if attribute:
        e = nt.nodes.new('ShaderNodeEmission'); a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = attribute; nt.links.new(a.outputs['Color'], e.inputs['Color']); nt.links.new(e.outputs[0], out.inputs[0])
    else:
        b = nt.nodes.new('ShaderNodeBsdfDiffuse'); b.inputs['Color'].default_value = (*colour, 1); nt.links.new(b.outputs[0], out.inputs[0])
    return m


def wear(o, m): o.data.materials.clear(); o.data.materials.append(m)


def stage(o):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.render.resolution_x = sc.render.resolution_y = 560; sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.8, .82, .85, 1); bg.inputs[1].default_value = .45
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 2.2; sun.rotation_euler = (math.radians(45), 0, math.radians(-35)); sc.collection.objects.link(sun)
    bpy.context.view_layer.update(); pts = [o.matrix_world @ v.co for v in o.data.vertices]
    lo = Vector(map(min, zip(*pts))); hi = Vector(map(max, zip(*pts))); mid = (lo + hi) / 2; big = (hi - lo).length
    turn, down = (math.radians(a) for a in VIEW[o.name.split()[0]])
    d = Vector((math.sin(turn) * math.cos(down), -math.cos(turn) * math.cos(down), math.sin(down)))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); cam.data.type = 'ORTHO'; cam.data.ortho_scale = big * .84
    cam.location = mid + d * big * 3; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(cam); sc.camera = cam


def shot(path, show, hide):
    for o in hide: o.hide_render = True
    for o in show: o.hide_render = False
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True); return Image.open(path).convert('RGB')


def sheet(name):
    reset(); o = MESHES[name](); o.name = name; faces, sym = ASK[name]
    r = quads.skin(o, faces, symmetric=sym, quiet=True); low = r['low']; size = max(o.dimensions)
    wear(o, material('clay', (.55, .42, .34))); wear(low, material('skin', (.35, .5, .62)))
    wire = low.copy(); wire.data = low.data.copy(); bpy.context.scene.collection.objects.link(wire); wear(wire, material('ink', (.01, .01, .015)))
    m = wire.modifiers.new('w', 'WIREFRAME'); m.thickness = size * .0022; m.use_even_offset = False; m.offset = 0
    heat = o.copy(); heat.data = o.data.copy(); bpy.context.scene.collection.objects.link(heat)
    tree = quads._tree(low.data); M = low.matrix_world.inverted() @ o.matrix_world; col = heat.data.attributes.new('far', 'FLOAT_COLOR', 'POINT')
    for i, v in enumerate(heat.data.vertices):
        t = min(1, tree.find_nearest(M @ v.co)[3] / (RED * size)) * 2
        col.data[i].color = (t, t, 1 - t, 1) if t < 1 else (1, 2 - t, 0, 1)
    wear(heat, material('heat', attribute='far')); stage(o)
    tmp = os.path.join(HERE, '_shot.png'); every = (o, low, wire, heat)
    got = [shot(tmp, s, [x for x in every if x not in s]) for s in ((o,), (low, wire), (low,), (heat,))]
    os.remove(tmp)
    worst = max((x['far_mm'] for x in r['lost']), default=0)
    labels = [f'sculpt ({len(o.data.polygons):,} faces)', f'{r["faces"]:,} quads asked {faces:,}' + (', symmetric' if sym else ''), 'the skin',
              f'missed {r["missed"]["max_mm"]:.1f} mm max, {r["missed"]["p99_mm"]:.2f} p99; {len(r["lost"])} parts lost' + (f', worst {worst:.0f} mm' if worst else '')]
    out = Image.new('RGB', (1120, 1180), (255, 255, 255)); d = ImageDraw.Draw(out)
    for i, (im, t) in enumerate(zip(got, labels)):
        x, y = (i % 2) * 560, (i // 2) * 590; out.paste(im, (x, y + 30)); d.text((x + 10, y + 8), t, fill=(0, 0, 0), font_size=18)
    out.save(os.path.join(HERE, name + '.jpg'), quality=82)
    print(name, r['faces'], r['tries'], r['missed'], r['added'], len(r['lost']))


def review():
    """The shapes the first review round broke the skin with: each sculpt beside its skin, on one sheet."""
    rows = []
    for name, faces, sym in (('dumbbell', 1500, True), ('chair', 5000, True), ('sword', 1500, False)):
        reset(); o = MESHES[name](); o.name = name; r = quads.skin(o, faces, symmetric=sym, quiet=True); low = r['low']; bpy.context.view_layer.update()
        wear(o, material('clay', (.55, .42, .34))); wear(low, material('skin', (.35, .5, .62)))
        wire = low.copy(); wire.data = low.data.copy(); bpy.context.scene.collection.objects.link(wire); wear(wire, material('ink', (.01, .01, .015)))
        m = wire.modifiers.new('w', 'WIREFRAME'); m.thickness = max(o.dimensions) * .0018; m.use_even_offset = False; m.offset = 0
        if name == 'sword':                                  # laid on its side, so that all of it is in the picture
            for x in (o, low, wire): x.rotation_euler.y = math.pi / 2
            bpy.context.view_layer.update()
        stage(o); tmp = os.path.join(HERE, '_shot.png')
        got = [shot(tmp, (o,), (low, wire)), shot(tmp, (low, wire), (o,))]; os.remove(tmp)
        said = f'{r["faces"]:,} quads of {faces:,}' + (' symmetric' if r['symmetric'] else ' (could not be sewn: not symmetric)' if sym else '')
        rows.append((got, f'{name}: {said}; missed {r["missed"]["max_mm"]:.1f} mm, p99 {r["missed"]["p99_mm"]:.2f}; {len(r["lost"])} lost, {r["crossing"]} crossing, {r["tries"]} tries' + (f'; a part is {max(r["narrow"], key=lambda w: w["was_mm"] - w["is_mm"])["is_mm"]:.0f} of {max(r["narrow"], key=lambda w: w["was_mm"] - w["is_mm"])["was_mm"]:.0f} mm wide' if r['narrow'] else '')))
        print(rows[-1][1], flush=True)
    out = Image.new('RGB', (1120, 590 * len(rows)), (255, 255, 255)); d = ImageDraw.Draw(out)
    for i, (got, t) in enumerate(rows):
        for k, im in enumerate(got): out.paste(im, (k * 560, i * 590 + 30))
        d.text((10, i * 590 + 8), t, fill=(0, 0, 0), font_size=18)
    out.save(os.path.join(HERE, 'review.jpg'), quality=68)


for n in sys.argv[1:] or [*ASK, 'review']: review() if n == 'review' else sheet(n)
