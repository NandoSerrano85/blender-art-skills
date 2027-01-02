"""The picture of loose clothes (issue 134, review round 1): python picture.py OUT.jpg, with Blender's bpy module and Pillow. Rows: a cloak
standing, in the stride, on 3 heads; three strips from one shoulder and the belt and sash close; the same cloth in clay."""
import math, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
for s in ('blender-character-modeling', 'blender-character-animation', 'blender-cel-shading'): sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', s, 'scripts'))
import bpy
from mathutils import Vector
import figure as f, garment as g, loose as l, motion, toon
from PIL import Image, ImageDraw

W, T = 360, 600


def build(heads, H, kind, clay=False):
    bpy.ops.wm.read_factory_settings(use_empty=True); toon.setup(size=(W, T))
    C = lambda n, c, k='cloth': toon.toon(n, '#c9c4bd' if clay else c, kind=k)
    skin = C('skin', '#f2cdb4', 'skin'); hairm = C('hair', '#3a2f4a', 'hair')
    face = {k: toon.flat(k, '#c9c4bd' if clay else c) for k, c in dict(white='#fdfbff', iris='#2f6f73', iris_low='#6fb6b0', pupil='#14252a', glint='#ffffff', lash='#1d1620', brow='#241c28', line='#5e3a40', inside='#7d343f', tongue='#c9636c', fold='#b98278').items()}
    fine = f.body(height=H, heads=heads, material=skin); body = f.retopo(fine, material=skin); fine.mesh.hide_render = fine.mesh.hide_viewport = True
    rig = motion.rig('rig', body.bones); motion.bind_auto(body.mesh, rig)
    head = f.Head.from_cuts(size=fine.head_size, at=fine.head_at, material=skin)
    parts = f.eyes(head, face) + f.mouth(head, face) + f.nose(head, face['line']) + f.ears(head, skin)
    toon.round_normals(head.mesh, box=True, squash=(1, 1, 1.7), mask=head.face_mask, amount=.6, smooth=40)
    hair = f.hair(head, hairm, fringe=5, length=-.04, part=.5)
    for o in [head.mesh, *parts, *hair]:
        bpy.context.view_layer.update(); g.pin(o, rig, 'head')
    shirt = g.tshirt(body, offset=.01 * H, material=C('shirt', '#d9c7a0'), name='shirt')
    shorts = g.trousers(body, length=.5, material=C('shorts', '#34374f'), name='shorts')
    waist, knee, sh, neck = (l.level(body, n) for n in ('waist', 'knee', 'shoulder', 'neck'))
    leather = C('leather', '#3f2d22', 'gear')
    belt = l.strap([body.mesh, shorts, shirt], plane=((0, 0, waist), (0, 0, 1)), material=leather, name='belt')
    sash = l.strap([body.mesh, shirt], plane=l.sash(body, 'R', waist + .03), material=leather, name='sash')
    red, lining = C('cloak', '#8d3b3b'), C('cloak inside', '#d7a552')
    if kind == 'cloak':
        cloth = l.sheet(body, top=sh - .035, collar=([(40, neck + .022), (180, neck + .05), (320, neck + .022)], (40, 320)), hem=knee - .05,
                        over=[shirt, shorts, belt, sash], panels=[(112, 248)], flare=.035, gap=.028, gap_top=.026, material=red, inside=lining, name='cloak',
                        folds=[((140, 0), 128, .07, -.014), ((165, .1), 156, .06, .018), ((185, 0), 188, .12, -.022), ((215, .05), 224, .085, .017)])
        cord = [l.strap([body.mesh, shirt, cloth], path=[(a, neck + z) for a, z in ((42, .018), (18, .004), (0, -.002), (-18, .004), (-42, .018))], width=.008, material=leather, name='cord')]
    else:
        cloth = l.sheet(body, top=sh - .035, collar=([(40, neck + .03), (110, neck + .045), (180, neck + .05)], (40, 180)),
                        hem=[(95, knee + .03), (135, knee - .06), (180, knee - .02)], over=[shirt, shorts, belt, sash], panels=[(95, 120), (123, 150), (153, 180)],
                        flare=.04, gap=.034, gap_top=.026, material=red, inside=lining, name='cape')
        cord = []
    ink = [body.mesh, head.mesh, shirt, shorts, belt, sash, cloth, *cord, *hair]
    toon.ink(ink, .0022 * H, tint=True); l.lines(cloth, toon.creases, .0025 * H)
    return body, rig, H


def shots(made, wanted):
    body, rig, H = made; sc = bpy.context.scene
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'
    world = sc.world = bpy.data.worlds.new('w'); world.node_tree.nodes['Background'].inputs['Color'].default_value = toon.lin('#dfe3ea')
    P = l.poses(body); out = []; tmp = os.path.join(tempfile.mkdtemp(), 'v.png')
    for pose, az, close in wanted:
        with g._Posed(rig) as posed:
            posed.set(l.swung(rig, P[pose])); bpy.context.view_layer.update()
            d = Vector((math.sin(math.radians(az)), -math.cos(math.radians(az)), 0))
            z = l.level(body, 'chest', -.04) * H if close else .52 * H
            cam.data.ortho_scale = (.6 if close else 1.16) * H; cam.location = d * 6 + Vector((0, 0, z)); cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
            toon.light((math.sin(math.radians(az - 35)), -math.cos(math.radians(az - 35)), .8)); bpy.context.view_layer.update()
            sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); out.append(Image.open(tmp).convert('RGB'))
    return out


r, s = 'rest', 'stride'
ROWS = [('cloak, 6.5 heads: standing front, 40°, side, back; arm raised; squat', [(6.5, 1.62, 'cloak', False, [(r, 0, 0), (r, 40, 0), (r, 90, 0), (r, 180, 0), ('arm raised', 20, 0), ('squat', 40, 0)])]),
        ('the stride: front, 40°, side, back; squat from the side; arm raised from behind', [(6.5, 1.62, 'cloak', False, [(s, 0, 0), (s, 40, 0), (s, 90, 0), (s, 180, 0), ('squat', 90, 0), ('arm raised', 160, 0)])]),
        ('cloak, 3 heads: standing 40° and back; stride side and back; squat; arm raised', [(3, 1.0, 'cloak', False, [(r, 40, 0), (r, 180, 0), (s, 90, 0), (s, 180, 0), ('squat', 40, 0), ('arm raised', 20, 0)])]),
        ('three strips from one shoulder: front, back, side, stride; belt and sash close', [(6.5, 1.62, 'strips', False, [(r, 0, 0), (r, 180, 0), (r, 90, 0), (s, 140, 0)]), (6.5, 1.62, 'cloak', False, [(r, 0, 1), (r, 55, 1)])]),
        ('the same in clay: cloak 40°, side, back; stride side and back; strips from behind', [(6.5, 1.62, 'cloak', True, [(r, 40, 0), (r, 90, 0), (r, 180, 0), (s, 90, 0), (s, 180, 0)]), (6.5, 1.62, 'strips', True, [(r, 165, 0)])])]
GROUPS = [(row, x, group) for row, (_, groups) in enumerate(ROWS) for x, group in zip([0] + [len(g_[4]) for g_ in groups], groups)]
if len(sys.argv) > 3:                                       # one figure in a process of its own: many in one have crashed the renderer
    heads, H, kind, clay, wanted = GROUPS[int(sys.argv[2])][2]
    for i, im in enumerate(shots(build(heads, H, kind, clay), wanted)): im.save(os.path.join(sys.argv[3], f'{sys.argv[2]}_{i}.png'))
    sys.exit()
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'review1.jpg')
sheet = Image.new('RGB', (6 * W, len(ROWS) * T), 'white'); tiles = tempfile.mkdtemp()
for number, (row, x, group) in enumerate(GROUPS):
    subprocess.run([sys.executable, os.path.abspath(__file__), out, str(number), tiles], check=True, stdout=subprocess.DEVNULL)
    for i in range(len(group[4])): sheet.paste(Image.open(os.path.join(tiles, f'{number}_{i}.png')), ((x + i) * W, row * T))
for row, (title, _) in enumerate(ROWS): ImageDraw.Draw(sheet).text((8, row * T + 8), title, fill='black')
for quality in range(88, 30, -4):
    sheet.save(out, quality=quality)
    if os.path.getsize(out) < 395000: break
print(out, quality, os.path.getsize(out))
