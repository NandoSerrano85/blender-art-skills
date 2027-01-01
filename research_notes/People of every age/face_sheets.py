"""The two pictures of section 6: the nine ages from the front, three quarters and the side and in cel shading with hair (face_ages.png),
and every face control at both ends (face_controls.png). Heads with ears, all at one size and bare but for the last row, so that only the
face can tell the age.

    python "research_notes/People of every age/face_sheets.py" [ages|controls] [--out FOLDER]

Needs Blender 5 (as a program or the bpy module) and Pillow. Cycles, on the processor: some minutes.
"""
import math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', 'blender-character-modeling', 'scripts'))
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', 'blender-cel-shading', 'scripts'))
import figure as f, toon
from PIL import Image, ImageDraw, ImageFont

COLOURS = dict(skin=(.72, .45, .33), white=(.80, .80, .78), iris=(.10, .045, .02), iris_low=(.24, .12, .05), pupil=(.006, .004, .004), glint=(.95, .95, .95),
               lash=(.025, .014, .012), brow=(.07, .037, .022), line=(.22, .07, .055), inside=(.12, .02, .02), tongue=(.45, .12, .10), fold=(.35, .17, .12))


def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*COLOURS[name], 1); p.inputs['Roughness'].default_value = .65; p.inputs['Specular IOR Level'].default_value = .2
    return m


def scene(px):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x = sc.render.resolution_y = px
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.62, .64, .68, 1); bg.inputs[1].default_value = .55
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 1.22; c = bpy.data.objects.new('c', cam); sc.collection.objects.link(c); sc.camera = c
    sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 2.4; sun.angle = math.radians(25); s = bpy.data.objects.new('s', sun); sc.collection.objects.link(s)
    return c, s


def head(**kw):
    """A head of size 1, its chin at the origin, with everything that is drawn on it."""
    h = f.Head(1.0, (0, 0, 0), material=material('skin'), **kw); m = {k: material(k) for k in COLOURS if k != 'skin'}
    f.eyes(h, m); f.mouth(h, m); f.nose(h, m['fold']); f.ears(h, h.mesh.data.materials[0])
    return h


def cel(age, turn, hair_on=True):
    """The same head in cel shading with a line round it, with the kit's hair or bare; the elder's hair grey."""
    hue = dict(skin='#eab99a', white='#f4f2ee', iris='#5a3822', iris_low='#8a5a34', pupil='#160d0a', glint='#ffffff', lash='#2a1a14', brow='#4a2f20', line='#8a4038', inside='#5a1c1c', tongue='#b8605a', fold='#b07a66')
    hair = '#b9b5ae' if age == 'elder' else '#4a3022'
    m = {k: toon.flat(k, v) for k, v in hue.items() if k != 'skin'}; skin = toon.toon('skin', hue['skin'], toon.shadow_of(hue['skin']))
    h = f.Head(1.0, age=age, material=skin); f.eyes(h, m); f.mouth(h, m); f.nose(h, m['fold']); f.ears(h, skin)
    if hair_on: f.hair(h, toon.toon('hair', hair, toon.shadow_of(hair)))
    a = math.radians(turn - 38); toon.light((math.sin(a) * .6, -math.cos(a) * .6, .6))
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and (o == h.mesh or o.name.startswith(('ear.', 'hair', 'fringe')))]: toon.ink(o, .0045)


def shoot(c, s, turn, path):
    """turn: degrees round the head from the front. The key light comes from over the camera's left shoulder."""
    a = math.radians(turn); look = Vector((0, .02, .5))
    c.location = look + Vector((math.sin(a), -math.cos(a), 0)) * 5; c.rotation_euler = (math.radians(90), 0, a)
    s.rotation_euler = (math.radians(52), 0, a - math.radians(38))
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)
    return Image.open(path).convert('RGB')


def sheet(rows, cols, cells, px, top, left, out):
    """cells: {(row, column): picture}; top and left: the labels."""
    font = ImageFont.load_default(max(13, px // 16)); L, T = (px * 2 // 5 if left else 0), px // 7
    page = Image.new('RGB', (L + cols * px, T + rows * px), (32, 34, 38)); d = ImageDraw.Draw(page)
    for (r, k), im in cells.items(): page.paste(im, (L + k * px, T + r * px))
    for k, t in enumerate(top): d.text((L + k * px + px // 2, T // 2), t, fill=(235, 235, 235), font=font, anchor='mm')
    for r, t in enumerate(left or ()): d.text((L // 2, T + r * px + px // 2), t, fill=(235, 235, 235), font=font, anchor='mm')
    page.quantize(128, dither=Image.Dither.NONE).save(out, optimize=True); print(out, os.path.getsize(out) // 1000, 'kB')     # a palette: the repository stays light


def ages(folder, tmp, px=210):
    cells = {}; names = list(f.AGES)
    for k, age in enumerate(names):
        c, s = scene(px); head(age=age)
        for r, turn in enumerate((0, 40, 90)): cells[r, k] = shoot(c, s, turn, os.path.join(tmp, f'{k}_{r}.png'))
        for r, hair_on in ((3, True), (4, False)):
            c, s = scene(px); cel(age, 30, hair_on); c.data.ortho_scale = 1.6 if hair_on else 1.22; cells[r, k] = shoot(c, s, 30, os.path.join(tmp, f'{k}_cel{r}.png'))
    sheet(5, len(names), cells, px, [f'{n} ({f.AGES[n]["years"]})' for n in names], ('front', 'three quarters', 'side', 'cel, with hair', 'cel, bare'), os.path.join(folder, 'face_ages.png'))


# the view that shows a control best: 0 the front, 40 three quarters, 90 the side
VIEW = dict(depth=90, forehead=90, brow_ridge=40, temple=0, eye_depth=40, cranium=90, bridge=90, nose=90, nose_z=0, chin=90, chin_round=25, jowl=40, fold=25,
            cheekbone=25, cheek_fullness=40, ear_out=0, lips=40)


def controls(folder, tmp, px=170):
    cells = {}; across = 4; names = list(f.CONTROLS); labels = []
    for n, name in enumerate(names):
        low, high = f.CONTROLS[name][1:3]; r, k = divmod(n, across)
        for i, v in enumerate((low, high)):
            c, s = scene(px); head(face={name: v}); im = shoot(c, s, VIEW.get(name, 0), os.path.join(tmp, f'c{n}_{i}.png'))
            ImageDraw.Draw(im).text((px // 2, px - px // 16), f'{name} {v:g}', fill=(20, 20, 20), font=ImageFont.load_default(px // 14), anchor='mm')
            cells[r, k * 2 + i] = im
    page = (len(names) + across - 1) // across
    sheet(page, across * 2, cells, px, ['lowest', 'highest'] * across, None, os.path.join(folder, 'face_controls.png'))


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    folder = argv[argv.index('--out') + 1] if '--out' in argv else HERE
    tmp = tempfile.mkdtemp()
    if 'controls' not in argv: ages(folder, tmp)
    if 'ages' not in argv: controls(folder, tmp)
