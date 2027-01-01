"""The four proof animals of issue 27, the two sheets, and the fox with one number changed.   python animals.py [--draft]   (Python with bpy and Pillow)

Each body is lowpoly.from_side_outline from a short list of numbers; ears, tails, wings and eyes are lowpoly.limb; mane and hood are
lowpoly.shell. Faces -Y, metres, flat colours."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'skills', 'blender-modeling', 'scripts'))
import bpy
from mathutils import Matrix, Vector
import lowpoly as lp, mesh_check

DARK, WHITE, BLACK = '#3a2418', '#f3ecdc', '#17120f'


def eyes(y, z, x, size, depth=None, hexed=BLACK, glint=True, name='eyes'):
    """A small six-sided gem standing out of the head, with a white glint."""
    d = depth or size * .6
    e = lp.limb(name, [(x - d, y, z, size * .5, size * .6), (x, y, z, size * .75, size), (x + d * .55, y, z, size * .25, size * .35)], sides=6, mirror=True, quiet=True)
    lp.colour(e, hexed)
    if not glint: return [e]
    s = size * .28
    g = lp.limb(name + ' glint', [(x + d * .4, y - size * .25, z + size * .3, s), (x + d * .85, y - size * .25, z + size * .3, s * .6)], sides=4, mirror=True, quiet=True)
    lp.colour(g, WHITE); return [e, g]


def fox(leg=0.0, muzzle=1.0, fat=1.0):
    """leg: metres longer in the leg. muzzle: its length, 1 as drawn. fat: how thick. One number changes, the fox stays whole."""
    up = lambda p: tuple(up(q) for q in p) if isinstance(p[0], tuple) else (p[0], *(z + leg for z in p[1:]))
    nose = lambda y: -.355 + (y + .355) * muzzle
    deep = .03 * (fat - 1)
    points = [(.25, .27, .34), (.18, .235, .40), (.04, .245 - deep, .385), (-.09, .19 - deep, .395), (-.17, .185, .42),
              ((-.215, .465), (-.265, .285)), ((-.27, .535), (-.295, .355)), ((-.355, .51), (-.36, .355)), (nose(-.40), .372, .452), (nose(-.49), .385, .418)]
    widths = [w * (fat if i < 7 else 1) for i, w in enumerate([.08, .17, .135, .185, .18, .125, .195, .17, .075, .032])]
    body = lp.from_side_outline('fox', [up(p) for p in points], widths,
        legs=[lp.leg(-.135, .085 * fat, x=.07 * fat), lp.leg(.155, .11 * fat, end='hind', x=.08 * fat)], budget=1000)
    lp.colour(body, '#d4651f')
    lp.colour(body, WHITE, where=lambda c, n, p: p == 'body' and (n.z < -.25 and c.y < -.08 and abs(c.x) < .055 * fat or c.y < -.33 and c.z < .43 + leg or c.y < -.17 and n.y < -.3 and c.z < .36 + leg and abs(c.x) < .075 * fat))
    lp.colour(body, DARK, where=lambda c, n, p: p.endswith('leg') and c.z < .125 + leg * .4)
    lp.colour(body, BLACK, where=lambda c, n, p: p == 'last end')
    tail = lp.limb('tail', [(0, y, z + leg, r * fat) for y, z, r in ((.22, .33, .03), (.30, .31, .062), (.40, .255, .082), (.49, .205, .062), (.585, .20, .008))], sides=8, budget=120)
    lp.colour(tail, '#d4651f'); lp.colour(tail, WHITE, where=lambda c, n, p: c.y > .475)
    ears = lp.limb('ears', [(.05, -.283, .49 + leg, .042, .03), (.08, -.295, .555 + leg, .036, .038), (.118, -.325, .63 + leg, .003)], sides=6, mirror=True, face=(1, 0, 0), budget=80)
    _cup(ears, .555 + leg)
    lp.colour(ears, '#d4651f'); lp.colour(ears, '#5a2d1c', where=lambda c, n, p: n.y < -.35 and c.z < .585 + leg)
    lp.colour(ears, DARK, where=lambda c, n, p: c.z > .575 + leg or n.y > .5)
    return [body, tail, ears, *eyes(-.352, .468 + leg, .072 + .012 * (fat - 1), .019, .014)]


def _cup(ears, height):
    """The front of the middle loop pushed back: a hollow ear."""
    ring = [v for v in ears.data.vertices if abs((ears.matrix_world @ v.co).z - height) < .03]
    for side in (1, -1):
        mine = [v for v in ring if (ears.matrix_world @ v.co).x * side > 0]
        front = min(mine, key=lambda v: v.co.y); back = max(v.co.y for v in mine)
        front.co.y += (back - front.co.y) * .75


def _crest(co, outer):
    """A mane: narrow, standing most in the middle of the neck, running out to nothing on the withers."""
    end = min(1, max(0, (-.40 - co.y) / .36))
    stand = .075 * end * outer - .052 * (1 - end)              # at the withers both layers sink, so it runs out
    return Vector((co.x * (.1 + .35 * end), co.y + stand * .6, co.z + stand * .8))


def horse():
    body = lp.from_side_outline('horse',
        [((.76, 1.42), (.74, 1.14)), (.60, 1.00, 1.545), (.30, .94, 1.50), (-.05, .82, 1.50), (-.40, .77, 1.58),
         ((-.55, 1.67), (-.75, 1.04)), ((-.72, 1.95), (-.88, 1.50)), ((-.87, 2.14), (-.90, 1.80)), ((-1.01, 2.10), (-.94, 1.72)),
         ((-1.19, 1.84), (-1.06, 1.65)), ((-1.31, 1.69), (-1.16, 1.52)), ((-1.33, 1.62), (-1.22, 1.51))],
        [.34, .56, .50, .58, .54, .34, .22, .22, .27, .13, .14, .11],
        legs=[lp.leg(-.38, .24, stance='hoof', x=.17, mass=1.14), lp.leg(.52, .33, end='hind', stance='hoof', x=.19, mass=1.06)], budget=1200)
    coat, mane = '#8e4a22', '#2a1a12'
    lp.colour(body, coat)
    lp.colour(body, '#33211a', where=lambda c, n, p: p.endswith('leg') and c.z < .47 or p == 'last end' or c.y < -1.14 and p == 'body')
    lp.colour(body, BLACK, where=lambda c, n, p: p.endswith('leg') and c.z < .09)
    lp.colour(body, WHITE, where=lambda c, n, p: p == 'body' and c.y < -.98 and abs(c.x) < .06 and n.y < -.5 and c.z > 1.7)
    crest = lp.shell('mane', body, lambda c, n, p: p == 'body' and abs(c.x) < .1 and n.z > .15 and n.y > -.25 and -.93 < c.y < -.36, .05, lift=.006, move=_crest, budget=200, quiet=True)
    lp.colour(crest, mane)
    fore = lp.limb('forelock', [(0, -.90, 2.12, .05, .025), (0, -1.0, 2.07, .055, .018), (0, -1.07, 1.95, .006)], sides=4, quiet=True); lp.colour(fore, mane)
    tail = lp.limb('tail', [(0, .72, 1.36, .06), (0, .83, 1.30, .082, .075), (0, .93, 1.15, .11, .095), (0, 1.01, .92, .125, .11), (0, 1.04, .66, .11, .09), (0, 1.01, .44, .065, .05)], sides=8, budget=120, quiet=True)
    lp.colour(tail, mane)
    ears = lp.limb('ears', [(.065, -.88, 2.08, .045, .03), (.08, -.875, 2.19, .036, .022), (.098, -.88, 2.31, .004)], sides=4, mirror=True, face=(1, 0, 0), budget=60, quiet=True)
    lp.colour(ears, coat); lp.colour(ears, mane, where=lambda c, n, p: c.z > 2.2 or n.y < -.4)
    return [body, crest, fore, tail, ears, *eyes(-.985, 1.975, .135, .038, .024)]


def hen():
    body = lp.from_side_outline('hen',
        [((.235, .475), (.25, .43)), (.165, .25, .39), (.07, .155, .33), (-.035, .14, .315), (-.115, .18, .355),
         ((-.115, .42), (-.17, .30)), ((-.10, .485), (-.18, .375)), ((-.16, .49), (-.19, .38)), (-.205, .405, .452), (-.27, .405, .413)],
        [.035, .15, .25, .245, .18, .095, .115, .09, .045, .008],
        legs=[lp.leg(-.01, .085, end='hind', stance='bird', x=.05)], budget=700)
    feathers, dark = '#f0e2c4', '#c98f3c'
    lp.colour(body, feathers)
    lp.colour(body, '#e9a81e', where=lambda c, n, p: p.endswith('leg') and c.z < .10 or c.y < -.19 and p != 'hind leg')
    lp.colour(body, '#d9a23a', where=lambda c, n, p: p == 'last end')
    wings = lp.limb('wings', [(.045, -.10, .278, .004, .014), (.112, -.045, .266, .016, .058), (.122, .048, .265, .016, .052), (.085, .175, .305, .002)],
                    sides=6, mirror=True, quiet=True, face=(1, 0, 0))       # folded: the front sunk in the breast, the lower edge up to a point
    lp.colour(wings, dark)
    tail = lp.limb('tail', [(0, .17, .35, .045, .05), (0, .255, .42, .026, .07), (0, .335, .475, .006, .022)], sides=6, quiet=True); lp.colour(tail, dark)
    comb = lp.limb('comb', [(0, -.175, .47, .012, .02), (0, -.17, .51, .011, .035), (0, -.135, .535, .004, .012)], sides=4, quiet=True); lp.colour(comb, '#c9261e')
    front = lp.limb('comb front', [(0, -.185, .47, .009, .012), (0, -.197, .53, .002)], sides=4, quiet=True); lp.colour(front, '#c9261e')
    wattle = lp.limb('wattle', [(.012, -.20, .405, .009, .013), (.017, -.205, .355, .011, .017), (.015, -.203, .332, .003)], sides=4, mirror=True, quiet=True); lp.colour(wattle, '#c9261e')
    foot = body['joints']['hind.L']['sole']; toes = []
    for k, (dx, dy) in enumerate(((-.036, -.062), (0, -.078), (.036, -.062), (.004, .05))):
        t = lp.limb(f'toe {k}', [(foot[0], foot[1] + .012, .016, .011), (foot[0] + dx, foot[1] + dy, .006, .005)], sides=4, mirror=True, quiet=True)
        lp.colour(t, '#e9a81e'); toes.append(t)
    return [body, wings, tail, comb, front, wattle, *toes, *eyes(-.166, .452, .05, .014, .01)]


def _peak(co, outer):
    """The tip of the hood: the back of its lower edge, drawn down along the back."""
    near = max(0, 1 - abs(co.x) / .17) * max(0, min(1, (co.y - .12) / .08)) * max(0, min(1, (.62 - co.z) / .14))
    return Vector((co.x * (1 - .6 * near), co.y - .02 * near, co.z - .14 * near))


def mascot():
    body = lp.from_side_outline('mascot',
        [(.24, .31, .53), (.21, .19, .68), (.11, .12, .79), (-.02, .11, .82), (-.14, .13, .79), (-.23, .19, .70), (-.29, .27, .60), (-.33, .33, .52)],
        [.22, .46, .60, .64, .59, .46, .30, .17],
        legs=[lp.leg(-.05, .15, stance='flat', x=.14)], budget=700, sides=12, round=.9)
    coat, cream, hoodc = '#3f9c9a', '#f6ead0', '#e8633f'
    lp.colour(body, coat)
    lp.colour(body, cream, where=lambda c, n, p: p == 'last end' or p == 'body' and c.y < -.13 or p == 'body' and c.y < -.08 and c.z < .42 and n.y < -.1)
    lp.colour(body, '#f2a93b', where=lambda c, n, p: p.endswith('leg') and c.z < .11)
    hood = lp.shell('hood', body, lambda c, n, p: p in ('body', 'first end') and c.y > -.17 and c.z > .53 - max(0, c.y) * .5 and n.z > -.35, .03, lift=.008,
                    move=_peak, budget=400, quiet=True)
    lp.colour(hood, hoodc)
    ears = lp.limb('ears', [(.17, -.07, .78, .075, .045), (.235, -.025, .93, .05, .03), (.30, .055, 1.05, .006)], sides=4, mirror=True, face=(1, 0, 0), budget=60, quiet=True)
    lp.colour(ears, hoodc); lp.colour(ears, cream, where=lambda c, n, p: n.y < -.4 and c.z < .93)
    arms = lp.limb('arms', [(.27, -.08, .42, .05, .06), (.37, -.10, .34, .055, .065), (.415, -.115, .26, .02, .025)], sides=6, mirror=True, face=(1, 0, 0), budget=80, quiet=True)
    lp.colour(arms, coat)
    eye = []                                                   # looking forward: these sit on the flat of the face
    for label, x, z, path, hexed in (('eyes', .105, .50, ((-.315, .04), (-.337, .048), (-.348, .018)), BLACK), ('eyes glint', .092, .515, ((-.343, .012), (-.355, .007)), WHITE)):
        e = lp.limb(label, [(x, y, z, r) for y, r in path], sides=6 if label == 'eyes' else 4, mirror=True, quiet=True); lp.colour(e, hexed); eye.append(e)
    beak = lp.limb('nose', [(0, -.31, .42, .058, .042), (0, -.39, .41, .038, .026), (0, -.46, .388, .006)], sides=6, quiet=True); lp.colour(beak, '#f2a93b')
    return [body, hood, ears, arms, beak, *eye]


BUILDERS = {'fox': fox, 'horse': horse, 'hen': hen, 'mascot': mascot}


def material(name, hexed):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lp._linear(hexed), 1); b.inputs['Roughness'].default_value = .9; return m


def stage(turn, wire, draft):
    """All four on one floor at their true sizes, turned by `turn` degrees, seen from the front. -> the width in metres."""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    x = 0.0; gap = .22; tris = {}
    ink = material('wire', '#1a1a1a')
    for name, build in BUILDERS.items():
        parts = build(); tris[name] = lp.spent(parts)['triangles']
        rz = math.radians(turn)
        turned = Matrix.Rotation(rz, 4, 'Z'); co = [(turned @ o.matrix_world @ v.co).x for o in parts for v in o.data.vertices]
        shift = x - min(co); x += max(co) - min(co) + gap
        for o in parts:
            o.matrix_world = Matrix.Translation((shift, 0, 0)) @ turned @ o.matrix_world
            if wire:
                w = o.copy(); w.data = o.data.copy(); sc.collection.objects.link(w); w.data.materials.clear(); w.data.materials.append(ink)
                for p in w.data.polygons: p.material_index = 0
                mod = w.modifiers.new('wire', 'WIREFRAME'); mod.thickness = .0045 if name == 'horse' else .0028; mod.use_even_offset = False; mod.offset = 0
    width = x - gap
    return width, tris


def light(sc):
    for name, az, el, strength, soft in (('key', -38, 44, 3.4, 12), ('fill', 55, 20, .9, 40), ('rim', 150, 35, 1.6, 10)):
        l = bpy.data.lights.new(name, 'SUN'); l.energy = strength; l.angle = math.radians(soft); o = bpy.data.objects.new(name, l); sc.collection.objects.link(o)
        a, e = math.radians(az), math.radians(el)
        o.rotation_euler = Vector((-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e))).to_track_quat('-Z', 'Y').to_euler()
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.75, .8, .9, 1); bg.inputs['Strength'].default_value = .55


def render(path, wide, high, draft):
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = wide, high
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 16 if draft else 64; sc.cycles.use_denoising = False
    sc.view_settings.view_transform = 'Standard'; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def shoot(path, turn, wire, draft, px):
    width, tris = stage(turn, wire, draft); sc = bpy.context.scene
    floor = bpy.data.meshes.new('floor'); floor.from_pydata([(-5, -5, 0), (9, -5, 0), (9, 6, 0), (-5, 6, 0)], [], [(0, 1, 2, 3)])
    f = bpy.data.objects.new('floor', floor); sc.collection.objects.link(f); floor.materials.append(material('floor', '#a9a59c'))
    top, low = 2.42, -.12
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c); sc.camera = c
    wide = width + .3; cam.ortho_scale = wide
    tilt = math.radians(9); d = 8
    c.location = (width / 2, -d * math.cos(tilt), (top + low) / 2 + d * math.sin(tilt)); c.rotation_euler = (math.pi / 2 - tilt, 0, 0)
    sc.render.resolution_x = px; sc.render.resolution_y = round(px * (top - low) / wide)
    light(sc); render(path, px, round(px * (top - low) / wide), draft)
    return tris


def sheet(out, wire, draft=False, px=1800):
    from PIL import Image, ImageDraw
    rows = []
    for name, turn in (('front', 0), ('side', -90), ('three quarters', -40)):
        p = os.path.join(bpy.app.tempdir or '/tmp', f'{name}.png'); tris = shoot(p, turn, wire, draft, px); im = Image.open(p).convert('RGB')
        ImageDraw.Draw(im).text((8, 6), name, fill=(20, 20, 20), font_size=20); rows.append(im)
    W = max(r.width for r in rows); H = sum(round(r.height * W / r.width) for r in rows) + 34
    page = Image.new('RGB', (W, H), (238, 236, 230)); y = 34
    ImageDraw.Draw(page).text((8, 8), '   '.join(f'{k} {v:,} triangles' for k, v in tris.items()) + '   (true relative size)', fill=(20, 20, 20), font_size=18)
    for r in rows:
        r = r.resize((W, round(r.height * W / r.width))); page.paste(r, (0, y)); y += r.height
    page.save(out, quality=88, optimize=True)
    print(out, os.path.getsize(out) // 1000, 'kB', tris)


def close(out, draft=False):
    """Each animal alone, filling its frame, at three quarters: the faces."""
    from PIL import Image
    page = Image.new('RGB', (1600, 400), (238, 236, 230))
    for i, (name, build) in enumerate(BUILDERS.items()):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; parts = build()
        pts = [o.matrix_world @ v.co for o in parts for v in o.data.vertices]
        lo = Vector((min(p[k] for p in pts) for k in range(3))); hi = Vector((max(p[k] for p in pts) for k in range(3))); mid = (lo + hi) / 2
        az, el = math.radians(-35), math.radians(12); away = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c); sc.camera = c
        c.location = mid + away * 8; c.rotation_euler = (-away).to_track_quat('-Z', 'Y').to_euler()
        right = Vector((math.cos(az), math.sin(az), 0)); up = right.cross(-away)
        cam.ortho_scale = 1.08 * max(max(p.dot(a) for p in pts) - min(p.dot(a) for p in pts) for a in (right, up))
        light(sc); render(os.path.join(bpy.app.tempdir or '/tmp', name + '.png'), 400, 400, draft)
        page.paste(Image.open(sc.render.filepath).convert('RGB'), (i * 400, 0))
    page.save(out, quality=90, optimize=True)


VARIANTS = (('as drawn', {}), ('leg=0.12', {'leg': .12}), ('muzzle=0.4', {'muzzle': .4}), ('fat=1.4', {'fat': 1.4}))


def variants(out, draft=False):
    """The fox four times from the same call with one number changed, side view, one scale: it stays whole."""
    from PIL import Image, ImageDraw
    page = Image.new('RGB', (1600, 360), (238, 236, 230))
    for i, (label, numbers) in enumerate(VARIANTS):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; parts = fox(**numbers)
        cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c); sc.camera = c
        az = math.radians(-82); el = math.radians(8); away = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        c.location = Vector((0, .07, .36)) + away * 8; c.rotation_euler = (-away).to_track_quat('-Z', 'Y').to_euler(); cam.ortho_scale = 1.2
        light(sc); p = os.path.join(bpy.app.tempdir or '/tmp', f'variant{i}.png'); render(p, 400, 360, draft)
        tile = Image.open(p).convert('RGB'); ImageDraw.Draw(tile).text((8, 6), f'{label}   {lp.spent(parts)["triangles"]} triangles', fill=(20, 20, 20), font_size=17)
        page.paste(tile, (i * 400, 0))
    page.save(out, quality=90, optimize=True)


def thumbs(out, draft=False):
    """Each animal's side silhouette at 64 pixels, shown four times as large."""
    from PIL import Image
    page = Image.new('L', (4 * 72 * 4, 72 * 4), 255)
    for i, (name, build) in enumerate(BUILDERS.items()):
        bpy.ops.wm.read_factory_settings(use_empty=True); parts = build()
        mask = lp.silhouette(parts, 64)[0]
        im = Image.fromarray(((~mask) * 255).astype('uint8')); tile = Image.new('L', (72, 72), 255); tile.paste(im, ((72 - im.width) // 2, 72 - im.height - 2))
        page.paste(tile.resize((288, 288), Image.NEAREST), (i * 288, 0))
    page.save(out)


if __name__ == '__main__':
    draft = '--draft' in sys.argv
    where = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else HERE
    thumbs(os.path.join(where, 'silhouettes-64px.png'))
    close(os.path.join(where, 'faces.jpg'), draft)
    variants(os.path.join(where, 'one-number.jpg'), draft)
    sheet(os.path.join(where, 'sheet.jpg'), False, draft, 1200 if draft else 1800)
    sheet(os.path.join(where, 'sheet-wires.jpg'), True, draft, 1200 if draft else 1800)
