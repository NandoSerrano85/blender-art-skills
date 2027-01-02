"""The proof pictures of the four-legged walk and trot: python sheets.py [out folder]   (Python with bpy and Pillow).
Left legs orange, right legs blue, front legs lighter. A dot under a foot: it stands, measured from the posed skeleton. The ground lines
move at the speed the clip states, so a standing toe that stays on its line does not slide."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1] if len(sys.argv) > 1 else HERE
for s in ('blender-character-animation', 'blender-modeling'): sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', s, 'scripts'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tests'))
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw
import lowpoly as lp, motion as m, fourlegs as four, joints, four_animals

W, H = 400, 300
COLOURS = {'trunk': (.55, .52, .48), 'front.L': (1.0, .55, .12), 'hind.L': (.75, .25, .03), 'front.R': (.25, .65, 1.0), 'hind.R': (.04, .25, .65)}
RGB = {k: tuple(int(255 * (c ** (1 / 2.2))) for c in v) for k, v in COLOURS.items()}


def dog():
    body = lp.from_side_outline('dog', [((.36, .50), (.34, .40)), (.27, .30, .53), (.08, .31, .52), (-.08, .25, .53), (-.18, .24, .56),
        ((-.25, .62), (-.30, .38)), ((-.30, .70), (-.36, .50)), ((-.40, .69), (-.43, .52)), ((-.50, .62), (-.50, .54))],
        [.06, .17, .14, .20, .20, .13, .12, .12, .05], legs=[lp.leg(-.16, .10, x=.08), lp.leg(.22, .13, end='hind', x=.09)], budget=1200, quiet=True)
    tail = lp.limb('tail', [(0, .34, .46, .035), (0, .45, .50, .03), (0, .54, .57, .022), (0, .60, .65, .008)], sides=6, quiet=True)
    return body, tail, {'tail': [(0, .60, .65), (0, .54, .57), (0, .45, .50), (0, .34, .46)]}


def horse():
    body = lp.from_side_outline('horse',
        [((.76, 1.42), (.74, 1.14)), (.60, 1.00, 1.545), (.30, .94, 1.50), (-.05, .82, 1.50), (-.40, .77, 1.58),
         ((-.55, 1.67), (-.75, 1.04)), ((-.72, 1.95), (-.88, 1.50)), ((-.87, 2.14), (-.90, 1.80)), ((-1.01, 2.10), (-.94, 1.72)),
         ((-1.19, 1.84), (-1.06, 1.65)), ((-1.31, 1.69), (-1.16, 1.52)), ((-1.33, 1.62), (-1.22, 1.51))],
        [.34, .56, .50, .58, .54, .34, .22, .22, .27, .13, .14, .11],
        legs=[lp.leg(-.38, .24, stance='hoof', x=.17, mass=1.14), lp.leg(.52, .33, end='hind', stance='hoof', x=.19, mass=1.06)], budget=1200, quiet=True)
    tail = lp.limb('tail', [(0, .72, 1.40, .06), (0, .86, 1.28, .09), (0, .96, 1.02, .11), (0, 1.0, .70, .08), (0, .99, .50, .03)], sides=8, quiet=True)
    return body, tail, {'tail': [(0, .99, .50), (0, 1.0, .70), (0, .96, 1.02), (0, .86, 1.28), (0, .74, 1.40)]}


def flat(name, rgb):
    mat = bpy.data.materials.new(name); mat.use_nodes = True; t = mat.node_tree; t.nodes.clear()
    geo = t.nodes.new('ShaderNodeNewGeometry'); dot = t.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; dot.inputs[1].default_value = (.55, -.45, .70)
    ramp = t.nodes.new('ShaderNodeMapRange'); ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = -.4, 1, .45, 1.1
    em = t.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (*rgb, 1); out = t.nodes.new('ShaderNodeOutputMaterial')
    t.links.new(geo.outputs['True Normal'], dot.inputs[0]); t.links.new(dot.outputs['Value'], ramp.inputs[0]); t.links.new(ramp.outputs[0], em.inputs[1]); t.links.new(em.outputs[0], out.inputs[0])
    return mat


def paint(body, info):
    body.data.materials.clear(); order = ['trunk', 'front.L', 'hind.L', 'front.R', 'hind.R']
    for k in order: body.data.materials.append(flat(k, COLOURS[k]))
    of = {n: order.index(p) for p, c in info['legs'].items() for n in c['bones']}; names = {g.index: g.name for g in body.vertex_groups}
    for f in body.data.polygons:
        tally = {}
        for i in f.vertices:
            for g in body.data.vertices[i].groups: tally[of.get(names[g.group], 0)] = tally.get(of.get(names[g.group], 0), 0) + g.weight
        f.material_index = max(tally, key=tally.get) if tally else 0


def scene(make):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = make(); body, tail, points = made if len(made) == 3 else (made[0], None, made[1])          # the reviewer's animals have no tail mesh of their own
    rig = four.fit(body, points=points, quiet=True); four.bind(body, rig); info = four._info(rig, 'sheets'); paint(body, info)
    if tail:
        m.bind_chain(tail, rig, [n for n in rig.data.bones.keys() if n.startswith('tail.')]); tail.data.materials.clear(); tail.data.materials.append(flat('tail', COLOURS['trunk']))
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 6; sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = W, H; sc.view_settings.view_transform = 'Standard'; sc.render.fps = 24
    world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True; bg = world.node_tree.nodes['Background']; bg.inputs[0].default_value = (.9, .9, .9, 1)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.data.type = 'ORTHO'; sc.camera = cam
    bpy.context.view_layer.update()
    P = [o.matrix_world @ v.co for o in (body, tail) if o for v in o.data.vertices]
    y0, y1 = min(p.y for p in P), max(p.y for p in P); top = max(p.z for p in P)
    size = max((y1 - y0) * 1.16, top * 1.25 * W / H)
    return rig, info, cam, (y0 + y1) / 2, size


def shot(cam, mid, size, side, path):
    cz = size * H / W / 2 - size * .05
    if side: cam.location, cam.rotation_euler = (20, mid, cz), (math.pi / 2, 0, math.pi / 2)
    else: cam.location, cam.rotation_euler = (0, -20, cz), (math.pi / 2, 0, 0)
    cam.data.ortho_scale = size; bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)
    return Image.open(path).convert('RGB')


def at(size, mid, u, z):
    cz = size * H / W / 2 - size * .05; s = W / size
    return (W / 2 + (u - mid) * s, H / 2 - (z - cz) * s)


def marked(img, rig, info, feet, stand, side, mid, size, travelled):
    d = ImageDraw.Draw(img); floor = info['floor']
    y = at(size, mid, 0, floor)[1]; d.line([(0, y), (W, y)], fill=(90, 90, 90))
    if side:
        step = info['tall'] / 2; k = -20
        while k <= 20:
            x = at(size, mid, k * step + travelled % step, floor)[0]; d.line([(x, y), (x - 4, y + 7)], fill=(130, 130, 130)); k += 1
    for p in sorted(feet, key=lambda p: p.endswith('L')):
        if not stand[p]: continue
        u = feet[p].y if side else feet[p].x; x = at(size, mid if side else 0, u, floor)[0]
        d.ellipse([x - 5, y + 9 + (7 if p.startswith('hind') else 0) - 3, x + 5, y + 12 + (7 if p.startswith('hind') else 0) + 3], fill=RGB[p])
    return img


def measured(rig, info, got):
    """Per frame: the toe of each foot, and whether it stands (low, and moving with the ground)."""
    film, _ = four._film(rig, info, got['start'], got['start'] + got['frames']); n = got['frames']
    ground = got['stride'] / rig.matrix_world.median_scale / n
    stand = {p: four._contacts([f[0][p].y for f in film], [f[0][p].z for f in film], info['floor'], info['tall'], ground) for p in four.PAIRS}
    return film, stand


def prints(rig, film, stand, got):
    """Walk: how far behind (+) the front print of its side each hind toe comes down, in cm."""
    n = got['frames']; step = got['stride'] / rig.matrix_world.median_scale / n; out = []
    land = {p: next(i for i in range(n) if stand[p][i] and not stand[p][i - 1 if i else n - 1]) for p in four.PAIRS}
    for side in 'LR':
        f, h = f'front.{side}', f'hind.{side}'; print_y = film[land[f]][0][f].y + step * ((land[h] - land[f]) % n)
        out.append((film[land[h]][0][h].y - print_y) * rig.matrix_world.median_scale * 100)
    return out


def chart(stand, n, width, marks):
    img = Image.new('RGB', (width, 104), 'white'); d = ImageDraw.Draw(img); left = 80; w = (width - left - 10) / n
    for row, p in enumerate(('hind.L', 'front.L', 'hind.R', 'front.R')):
        y = 8 + row * 20; d.text((8, y + 2), p, fill='black'); d.line([(left, y + 14), (width - 10, y + 14)], fill=(220, 220, 220))
        for i in range(n):
            if stand[p][i]: d.rectangle([left + i * w, y, left + (i + 1) * w - 1, y + 13], fill=RGB[p])
    for k in marks: x = left + (k + .5) * w; d.line([(x, 2), (x, 90)], fill=(0, 0, 0))
    d.text((left, 90), 'one cycle, left to right; black lines: the frames above', fill='black')
    return img


def main():
    tmp = os.path.join(OUT, '_frame.png')
    for make, kinds in ((dog, ('walk', 'trot')), (horse, ('walk', 'trot')), (four_animals.bear, ('walk',)), (four_animals.giraffe, ('walk',)), (four_animals.cow, ('walk',)), (four_animals.greyhound, ('walk',))):
        rig, info, cam, mid, size = scene(make)
        for kind in kinds:
            got = four.gait(rig, kind); bad = four.notes(rig, mesh=bpy.data.objects[make.__name__], quiet=True) + joints.check(rig, quiet=True)
            n = got['frames']; film, stand = measured(rig, info, got); picks = [round(i * n / 8) for i in range(8)]; movie, cells = [], {}
            for i in range(n):
                bpy.context.scene.frame_set(got['start'] + i); gone = got['stride'] * i / n / rig.matrix_world.median_scale
                here = {p: stand[p][i] for p in four.PAIRS}
                img = marked(shot(cam, mid, size, True, tmp), rig, info, film[i][0], here, True, mid, size, gone); movie.append(img)
                if i in picks: cells[i] = (img, marked(shot(cam, mid, size, False, tmp), rig, info, film[i][0], here, False, 0, size, gone))
            sheet = Image.new('RGB', (W * 4, H * 4 + 30 + 104), 'white'); d = ImageDraw.Draw(sheet)
            d.text((10, 10), f'{make.__name__} {kind}: {n} frames a cycle at 24 a second, {got["speed"]:.2f} m/s, stride {got["stride"]:.2f} m, notes: {len(bad)}' + (
                '. Hind toe lands behind (+) the front print of its side: left {:+.1f} cm, right {:+.1f} cm (source: about on it)'.format(*prints(rig, film, stand, got)) if kind == 'walk' else ''), fill='black')
            for k, i in enumerate(picks):
                x, y = (k % 4) * W, 30 + (k // 4) * 2 * H
                sheet.paste(cells[i][0], (x, y)); sheet.paste(cells[i][1], (x, y + H)); ImageDraw.Draw(sheet).text((x + 8, y + 6), f'frame {got["start"] + i}  (side, front below)', fill='black')
            sheet.paste(chart(stand, n, W * 4, picks), (0, 30 + H * 4))
            sheet.resize((sheet.width * 3 // 4, sheet.height * 3 // 4), Image.LANCZOS).save(os.path.join(OUT, f'{make.__name__}-{kind}.jpg'), quality=86)
            movie[0].save(os.path.join(OUT, f'{make.__name__}-{kind}.webp'), save_all=True, append_images=movie[1:], duration=round(1000 / 24), loop=0, quality=75)
            print(make.__name__, kind, got, bad)
    sideways(tmp); os.remove(tmp)


def sideways(tmp):
    """From the front, the horse's walk at four moments: above with sway, hip drop and back bend, below with all three at 0."""
    sheet = Image.new('RGB', (W * 4, H * 2 + 30), 'white'); ImageDraw.Draw(sheet).text((10, 10), 'horse walk from the front. Above: sway, hip drop, back bend as shipped. Below: sway=0, drop=0, flex=0', fill='black')
    for row, kw in enumerate(({}, {'sway': 0, 'drop': 0, 'flex': 0})):
        rig, info, cam, mid, size = scene(horse); got = four.gait(rig, 'walk', **kw); n = got['frames']; film, stand = measured(rig, info, got)
        for k, share in enumerate((.05, .3, .55, .8)):
            i = round(share * n); bpy.context.scene.frame_set(got['start'] + i)
            img = marked(shot(cam, 0, size * .8, False, tmp), rig, info, film[i][0], {p: stand[p][i] for p in four.PAIRS}, False, 0, size * .8, 0)
            d = ImageDraw.Draw(img); d.line([(W / 2, 0), (W / 2, H)], fill=(180, 60, 60)); d.text((8, 6), f'frame {got["start"] + i}', fill='black')
            sheet.paste(img, (k * W, 30 + row * H))
    sheet.save(os.path.join(OUT, 'horse-walk-front.jpg'), quality=88)


main()
