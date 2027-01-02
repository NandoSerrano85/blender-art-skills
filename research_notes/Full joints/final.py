"""The picture of issue 138 as built, in toon: a knee at 60 to 145 degrees from the side and the front, an elbow at 130, and the whole figure
in a sprint and a deep crouch, as motion.bind_auto leaves them and with motion.hinge.

    python final.py [cells folder]        # writes final.jpg beside this file; needs pillow
"""
import math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for s in ('modeling', 'character-modeling', 'character-animation', 'cel-shading'): sys.path.insert(0, f'{ROOT}/skills/blender-{s}/scripts')
import bpy
from mathutils import Vector, Quaternion
import figure as f, motion as m, garment as g, toon as t, runs

CELL, TALL = 420, 840


def dressed(hinged):
    """The figure in shorts and short sleeves, so that knees and elbows are bare, with a sword at the hip."""
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for a in list(bpy.data.actions): bpy.data.actions.remove(a)
    body = f.body(1.6, 6); rig = m.rig('hero', runs.with_sword(body.bones))
    m.bind_auto(body.mesh, rig, [k for k in body.bones if k != 'root'])
    meshes = [body.mesh, g.trousers(body, length=.36), g.tshirt(body, sleeve=.42)]
    if hinged: m.hinge(rig)
    sword = []
    before = set(bpy.data.objects); skin, hair = t.toon('face', '#f0c4a4'), t.toon('hair', '#3a2c34')
    h = f.Head(size=body.head_size, at=body.head_at, material=skin); f.ears(h, skin); f.hair(h, hair, fringe=9, part=-.25, length=.1)
    for o in set(bpy.data.objects) - before:
        if o.type != 'MESH': continue
        bpy.context.view_layer.update(); m.bind(o, rig, 'head'); t.ink(o, .002)
    for bone, wide, colour in (('sword', .009, '#d5dbe6'), ('scabbard', .016, '#2b2b33')):
        b = rig.data.bones[bone]; d = b.tail_local - b.head_local
        bpy.ops.mesh.primitive_cylinder_add(radius=wide, depth=d.length, vertices=12, location=b.head_local + d / 2, rotation=d.to_track_quat('Z', 'Y').to_euler())
        o = bpy.context.object; bpy.ops.object.transform_apply(); m.bind(o, rig, bone); sword.append((o, colour))
    t.setup((CELL, CELL)); t.light((.7, -.6, .6))
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = t.lin('#e9e4dc')
    for o, colour in [*zip(meshes, ('#f0c4a4', '#4d5d8c', '#c9574f')), *sword]:
        o.data.materials.clear(); o.data.materials.append(t.toon(o.name, colour)); t.ink(o, .0028)
    return rig, meshes


def camera():
    c = bpy.data.cameras.new('cam'); c.type = 'ORTHO'; o = bpy.data.objects.new('cam', c); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o; return o


def look(cam, at, turn, scale, size):
    """From `turn` degrees round the figure: 0 in front, 90 from its left."""
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = size
    a = math.radians(turn); cam.location = Vector(at) + Vector((math.sin(a), -math.cos(a), .12)) * 4
    cam.rotation_euler = (Vector(at) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.ortho_scale = scale


def shot(path): bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)


def rest(rig):
    if rig.animation_data: rig.animation_data.action = None
    for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    rig.location = (0, 0, 0)


def turn(rig, bone, degrees, way):
    b = rig.data.bones[bone]; d = (b.tail_local - b.head_local).normalized(); q = b.matrix_local.to_quaternion()
    rig.pose.bones[bone].rotation_quaternion = q.inverted() @ Quaternion(d.cross(Vector(way)).normalized(), math.radians(degrees)) @ q


def joint(rig, which, degrees):
    """The left limb held clear of the trunk, bent."""
    rest(rig)
    if which == 'knee': turn(rig, 'thigh.L', 45, (0, -1, 0)); turn(rig, 'shin.L', degrees, (0, 1, 0))
    else:
        u = rig.data.bones['upper arm.L']; was = (u.tail_local - u.head_local).normalized(); r = u.matrix_local.to_quaternion()
        rig.pose.bones['upper arm.L'].rotation_quaternion = r.inverted() @ was.rotation_difference(Vector((.15, -1, 0))) @ r
        turn(rig, 'forearm.L', degrees, (0, 0, 1))
    bpy.context.view_layer.update()


def near(cam, rig, which, view=90):
    upper, lower = ('thigh.L', 'shin.L') if which == 'knee' else ('upper arm.L', 'forearm.L'); J = rig.pose.bones[lower].head
    mid = (J * 2 + rig.pose.bones[upper].head.lerp(J, .5) + J.lerp(rig.pose.bones[lower].tail, .5)) / 4
    look(cam, mid, view, .46 if which == 'knee' else .34, (CELL, CELL))


def sprint(rig):
    rest(rig); r = runs.run(rig, 'trail', clip='sprint', quiet=True)
    def bent(frame):
        bpy.context.scene.frame_set(frame); bpy.context.view_layer.update()
        return (rig.pose.bones['shin.L'].tail - rig.pose.bones['shin.L'].head).normalized().angle((rig.pose.bones['thigh.L'].tail - rig.pose.bones['thigh.L'].head).normalized())
    bpy.context.scene.frame_set(max(range(1, r['frames'] + 1), key=bent))


def crouch(rig, meshes):
    """Down on the heels, the back forward, both hands before the knees."""
    rest(rig)
    for s in ('.L', '.R'):
        turn(rig, 'thigh' + s, 112, (0, -1, 0)); turn(rig, 'shin' + s, 145, (0, 1, 0)); turn(rig, 'foot' + s, 30, (0, 0, 1))
        turn(rig, 'upper arm' + s, 35, (0, -1, 0)); turn(rig, 'forearm' + s, 80, (0, -1, .3))
    turn(rig, 'spine', 28, (0, -1, 0)); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    rig.location.z = -min(v.co.z for v in meshes[0].evaluated_get(dg).data.vertices); bpy.context.view_layer.update()


ANGLES = (60, 90, 110, 130, 145)
NAMES = ('bind_auto alone', 'with motion.hinge')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(); os.makedirs(out, exist_ok=True); cells = {}
    for k, hinged in enumerate((False, True)):
        rig, meshes = dressed(hinged); cam = camera()
        def keep(name): cells[k, name] = os.path.join(out, f'{k}_{name}.png'); shot(cells[k, name])
        for angle in ANGLES:
            joint(rig, 'knee', angle)
            for view in (90, 0): near(cam, rig, 'knee', view); keep(f'knee{angle}_{view}')
        joint(rig, 'elbow', 130); near(cam, rig, 'elbow'); keep('elbow')
        sprint(rig); look(cam, (0, .02, .80), 62, 1.72, (TALL, TALL)); keep('sprint')
        crouch(rig, meshes); look(cam, (0, -.02, .56), 55, 1.3, (TALL, TALL)); keep('crouch')
    assemble(cells, os.path.join(HERE, 'final.jpg'))


def assemble(cells, dst):
    from PIL import Image, ImageDraw, ImageFont
    left, top = 270, 40; wide = left + max(5 * CELL, 2 * (CELL + TALL))
    page = Image.new('RGB', (wide, top + 4 * CELL + 2 * (TALL + top)), '#ffffff'); d = ImageDraw.Draw(page)
    try: font = ImageFont.truetype('DejaVuSans.ttf', 22)
    except OSError: font = ImageFont.load_default(22)
    def put(k, name, at): page.paste(Image.open(cells[k, name]).convert('RGB'), at)
    for i, angle in enumerate(ANGLES): d.text((left + i * CELL + 12, 8), f'knee {angle}°', fill='#000', font=font)
    for r, (view, word) in enumerate(((90, 'side'), (0, 'front'))):
        for k in (0, 1):
            y = top + (2 * r + k) * CELL; d.text((8, y + CELL // 2), f'{word}\n{NAMES[k]}', fill='#000', font=font); d.line([(0, y), (wide, y)], fill='#999')
            for i, angle in enumerate(ANGLES): put(k, f'knee{angle}_{view}', (left + i * CELL, y))
    y = top + 4 * CELL
    for k in (0, 1):                              # elbow and sprint, before and after; then the crouch
        x = left + k * (CELL + TALL)
        d.text((x + 12, y + 8), f'elbow 130° and sprint: {NAMES[k]}', fill='#000', font=font); put(k, 'elbow', (x, y + top)); put(k, 'sprint', (x + CELL, y + top))
        d.text((x + 12, y + TALL + top + 8), f'deep crouch: {NAMES[k]}', fill='#000', font=font); put(k, 'crouch', (x + CELL // 2, y + TALL + 2 * top))
    page = page.resize((page.width * 3 // 5, page.height * 3 // 5), Image.LANCZOS); q = 90
    while True:
        page.save(dst, quality=q, optimize=True)
        if os.path.getsize(dst) < 400_000 or q <= 50: break
        q -= 5
    print('wrote', dst, os.path.getsize(dst), 'bytes, quality', q)


if __name__ == '__main__':
    main()
