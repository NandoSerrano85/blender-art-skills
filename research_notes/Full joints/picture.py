"""The picture of the gate of issue 138: knee and elbow at 90 and 130 degrees from the side, as bind_auto leaves them, with the half-turn
bone, and with the bone in the hollow as well; clay with a checker that sticks to the skin, and toon with trousers and a long sleeve.

    python picture.py [cells folder]        # writes joints.png beside this file; needs pillow
"""
import math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import measure as q
import bpy
from mathutils import Vector
import figure as f, motion as m, garment as g, toon as t

CELL = 420
VARIANTS = (('bind_auto, as now', None), ('+ half-turn bone', 'half'), ('+ hollow bone too', 'hollow'))


def build(kind):
    q.reset(); b = f.body(1.6, 6); rig = m.rig('rig', b.bones); m.bind_auto(b.mesh, rig); bpy.context.view_layer.update()
    trousers = g.trousers(b); shirt = g.tshirt(b, sleeve=1.0); meshes = [b.mesh, trousers, shirt]; hollows = {}
    for joint, (upper, lower, _) in q.HINGES.items():
        if not kind: continue
        half = q.half_bone(rig, upper, lower)
        for o in meshes: q.give_half_from_auto(o, upper, lower, half)
        if kind == 'hollow':
            most = {'knee': .03, 'elbow': .02}[joint]; at = {'knee': .04, 'elbow': .025}[joint]
            name, inner = q.hollow_bone(rig, b.mesh, joint, half, at, most); hollows[joint] = (name, inner, most)
            for o in (trousers, shirt):                   # the cloth on the same bone: the same rule of place
                rig.data.bones[name]; take(o, rig, joint, half, name)
    for o in meshes:                                      # the left half alone, so that the other leg and arm are not behind the joint
        keep = [v.index for v in o.data.vertices if (o.matrix_world @ v.co).x > -.004]
        o.vertex_groups.new(name='shown').add(keep, 1.0, 'REPLACE'); o.modifiers.new('left half', 'MASK').vertex_group = 'shown'
    return b, rig, meshes, hollows


def take(o, rig, joint, half, name):
    upper, lower, fold = q.HINGES[joint]; J = rig.data.bones[lower].head_local
    u, l = rig.data.bones[upper], rig.data.bones[lower]; axis = ((u.tail_local - u.head_local).normalized() + (l.tail_local - l.head_local).normalized()).normalized()
    inner = (fold - axis * fold.dot(axis)).normalized(); W = q.weights(o)
    for v, w in zip(o.data.vertices, W):
        have = w.get(half, 0); p = v.co - J; along = p.dot(axis); across = p - axis * along
        if not have or across.length < 1e-6: continue
        share = max(0.0, across.normalized().dot(inner)) ** 2 * (1 - q.smooth(abs(along) / .05))
        if share > 0: w[half], w[name] = have * (1 - share), have * share
    q.write(o, W)


def pose(rig, joint, degrees, hollows):
    """The limb held clear of the trunk and of the other side: the thigh 45 degrees forward, the arm straight ahead."""
    upper, lower, fold = q.HINGES[joint]; q.rest(rig); l = rig.data.bones[lower]; d = (l.tail_local - l.head_local).normalized()
    if joint == 'knee': q.turn(rig, upper, (1, 0, 0), -45)
    else:
        u = rig.data.bones[upper]; was = (u.tail_local - u.head_local).normalized(); to = was.rotation_difference(Vector((.15, -1, 0)))
        r = u.matrix_local.to_quaternion(); rig.pose.bones[upper].rotation_quaternion = r.inverted() @ to @ r
    q.turn(rig, lower, d.cross(fold), degrees)
    for j, (name, inner, most) in hollows.items():
        at = degrees if j == joint else 0
        rig.pose.bones[name].location = rig.data.bones[name].matrix_local.to_3x3().inverted() @ (inner * most * at / 130)
    bpy.context.view_layer.update()


def clay():
    mat = bpy.data.materials.new('clay'); mat.use_nodes = True; nt = mat.node_tree; bsdf = nt.nodes['Principled BSDF']; bsdf.inputs['Roughness'].default_value = .8
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'rest'
    ch = nt.nodes.new('ShaderNodeTexChecker'); ch.inputs['Scale'].default_value = 1 / .025
    ch.inputs['Color1'].default_value = (.55, .42, .36, 1); ch.inputs['Color2'].default_value = (.30, .22, .19, 1)
    nt.links.new(at.outputs['Vector'], ch.inputs['Vector']); nt.links.new(ch.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def camera():
    c = bpy.data.cameras.new('cam'); c.type = 'ORTHO'; o = bpy.data.objects.new('cam', c); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o
    o.rotation_euler = (math.radians(90), 0, math.radians(90)); return o          # from the figure's left, looking along -X


def frame(cam, rig, joint):
    upper, lower, _ = q.HINGES[joint]; J = rig.pose.bones[lower].head
    mid = (J * 2 + rig.pose.bones[upper].head.lerp(J, .5) + J.lerp(rig.pose.bones[lower].tail, .5)) / 4
    cam.location = (3, mid.y, mid.z); cam.data.ortho_scale = .46 if joint == 'knee' else .34


def shot(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(); os.makedirs(out, exist_ok=True); cells = {}
    for style in ('clay', 'toon'):
        for k, (label, kind) in enumerate(VARIANTS):
            b, rig, meshes, hollows = build(kind); sc = bpy.context.scene; cam = camera()
            if style == 'clay':
                for o in meshes[1:]: o.hide_render = True
                a = b.mesh.data.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', [x for v in b.mesh.data.vertices for x in v.co])
                b.mesh.data.materials.clear(); b.mesh.data.materials.append(clay())
                sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x = sc.render.resolution_y = CELL; sc.view_settings.view_transform = 'Standard'
                w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (.8, .82, .85, 1); bg.inputs['Strength'].default_value = .6
                L = bpy.data.lights.new('sun', 'SUN'); L.energy = 2.2; s = bpy.data.objects.new('sun', L); sc.collection.objects.link(s); s.rotation_euler = (math.radians(45), 0, math.radians(60))
            else:
                t.setup((CELL, CELL)); t.light((.7, -.6, .6))
                w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = t.lin('#e9e4dc')
                for o, colour in zip(meshes, ('#f0c4a4', '#4d5d8c', '#c9574f')):
                    o.data.materials.clear(); o.data.materials.append(t.toon(o.name, colour)); t.ink(o, .0028)
            for joint in ('knee', 'elbow'):
                for angle in (90, 130):
                    pose(rig, joint, angle, hollows); frame(cam, rig, joint); p = os.path.join(out, f'{style}_{k}_{joint}_{angle}.png'); shot(p); cells[style, k, joint, angle] = p
    assemble(cells, os.path.join(HERE, 'joints.png'))


def assemble(cells, dst):
    from PIL import Image, ImageDraw, ImageFont
    rows = [(j, a) for j in ('knee', 'elbow') for a in (90, 130)]; left, top, gap = 110, 56, 16
    W = left + 6 * CELL + gap; H = top + 4 * CELL
    page = Image.new('RGB', (W, H), '#ffffff'); d = ImageDraw.Draw(page)
    try: font = ImageFont.truetype('DejaVuSans.ttf', 20)
    except OSError: font = ImageFont.load_default(20)
    for s, style in enumerate(('clay', 'toon')):
        x0 = left + s * (3 * CELL + gap)
        for k, (label, _) in enumerate(VARIANTS):
            d.text((x0 + k * CELL + 12, 8), ('clay' if style == 'clay' else 'toon, dressed') if k == 0 else '', fill='#000', font=font)
            d.text((x0 + k * CELL + 12, 30), label, fill='#000', font=font)
            for r, (joint, angle) in enumerate(rows):
                page.paste(Image.open(cells[style, k, joint, angle]).convert('RGB'), (x0 + k * CELL, top + r * CELL))
    for r, (joint, angle) in enumerate(rows):
        d.text((10, top + r * CELL + CELL // 2 - 12), f'{joint} {angle}°', fill='#000', font=font)
        d.line([(0, top + r * CELL), (W, top + r * CELL)], fill='#999')
    page.save(dst); print('wrote', dst)


if __name__ == '__main__':
    main()
