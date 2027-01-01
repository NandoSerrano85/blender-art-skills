"""python3 sheet.py teapot|chest|penguin: one row of the report's picture, row_<subject>.png: the input picture, ours, and the three generators, all with the camera and
light of tools/compare.py, turned the way the input picture is.   python3 sheet.py all out.jpg: the three rows under one line of names.
python3 sheet.py before chest|penguin: the input picture, before/<subject>.glb (the same go.py run in a checkout of the commit to compare with) and ours, with the
same camera and light, as before_<subject>.png.   python3 sheet.py both out.jpg: the two of them under one line of names.
python3 sheet.py judged out.jpg: the penguin whose picture the owner judged (before/penguin_judged.glb, the same go.py run in a checkout of commit 0fbcddd) between
the input picture, and ours now and Meshy 7.
python3 sheet.py views out.jpg: those three from the sides, the back and in clay, one row each.
python3 sheet.py same accepted.glb out.jpg: an earlier penguin.glb above the one in ours/, from six angles, and how many pixels differ."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, *['..'] * 3, 'tools'))
ROWS = {'teapot': ('an_illustration_of_a_teapot', 30, 12), 'chest': ('an_antique_chest', -30, 14), 'penguin': ('a_baby_penguin_wearing_a_blue_hat', 12, 8)}
NAMES = ('Input picture', 'Ours', 'Meshy 7', 'Hunyuan3D 2.1', 'TRELLIS.2'); CELL, GAP, PAPER = 560, 10, (232, 227, 217)


def shot(glb, turn, up, clay=False):
    import bpy, compare as c, numpy as np
    from PIL import Image
    bpy.ops.wm.read_factory_settings(use_empty=True); objs = c.intake.load(glb); c.fit(objs); meshes = [o for o in objs if o.type == 'MESH']; sc = bpy.context.scene
    if clay:
        grey = bpy.data.materials.new('clay'); grey.use_nodes = True; n = grey.node_tree.nodes['Principled BSDF']; n.inputs['Base Color'].default_value = (.5, .5, .5, 1); n.inputs['Roughness'].default_value = .6
        for o in meshes: o.data.materials.clear(); o.data.materials.append(grey)
    sc.render.engine = 'CYCLES'; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'Standard'; c.studio.softbox(meshes); c.studio.camera(meshes, azimuth=turn, elevation=up, size=(CELL, CELL), margin=1.12)
    return Image.fromarray((np.clip(c.review.shoot(CELL, 32)[:, :, :3], 0, 1) * 255).astype('uint8'))


def row(subject, before=False):
    from PIL import Image
    folder, turn, up = ROWS[subject]; files = [f'before/{subject}.glb', f'ours/{subject}.glb'] if before else [f'ours/{subject}.glb', *(f'arena/{folder}/{m}.glb' for m in ('Meshy-7', 'Hunyuan3D-2.1', 'TRELLIS.2-4B'))]
    cells = [Image.open(f'arena/in/{folder}.jpg').convert('RGB').resize((CELL, CELL), Image.LANCZOS)] + [shot(f, turn, up) for f in files]
    w = Image.new('RGB', (GAP + len(cells) * (CELL + GAP), CELL + GAP), PAPER); [w.paste(i, (GAP + k * (CELL + GAP), 0)) for k, i in enumerate(cells)]; w.save(f'{"before" if before else "row"}_{subject}.png')


def together(out, rows, names):
    from PIL import Image, ImageDraw, ImageFont
    rows = [Image.open(f) for f in rows]; top = 60; w = Image.new('RGB', (rows[0].width, top + sum(r.height for r in rows)), PAPER); d = ImageDraw.Draw(w); font = ImageFont.load_default(30)
    for k, n in enumerate(names): d.text((GAP + k * (CELL + GAP) + CELL / 2, top / 2), n, fill=(30, 28, 26), font=font, anchor='mm')
    for k, r in enumerate(rows): w.paste(r, (0, top + k * r.height))
    w.save(out, quality=88)


def judged(out):
    from PIL import Image
    folder, turn, up = ROWS['penguin']; files = ['before/penguin_judged.glb', 'ours/penguin.glb', f'arena/{folder}/Meshy-7.glb']
    cells = [Image.open(f'arena/in/{folder}.jpg').convert('RGB').resize((CELL, CELL), Image.LANCZOS)] + [shot(f, turn, up) for f in files]
    w = Image.new('RGB', (GAP + len(cells) * (CELL + GAP), CELL + GAP), PAPER); [w.paste(i, (GAP + k * (CELL + GAP), 0)) for k, i in enumerate(cells)]; w.save('judged.png')
    together(out, ['judged.png'], ('Input picture', 'Ours, as judged', 'Ours now', 'Meshy 7'))


def views(out):
    from PIL import Image
    folder = ROWS['penguin'][0]; rows = []
    for k, f in enumerate(['before/penguin_judged.glb', 'ours/penguin.glb', f'arena/{folder}/Meshy-7.glb']):
        cells = [shot(f, turn, 5, clay) for turn, clay in ((45, False), (90, False), (180, False), (45, True))]
        w = Image.new('RGB', (GAP + len(cells) * (CELL + GAP), CELL + GAP), PAPER); [w.paste(i, (GAP + j * (CELL + GAP), 0)) for j, i in enumerate(cells)]; w.save(f'views_{k}.png'); rows.append(f'views_{k}.png')
    together(out, rows, ('Three quarters', 'Side', 'Back', 'Clay'))


ANGLES = ((12, 8), (0, 5), (50, 8), (90, 5), (180, 5), (135, 5))      # (turn, height) in degrees: the picture's own, the front, round to the back


def same(old, out):
    """The .glb at `old` above ours/penguin.glb, from ANGLES, and for each angle the share of pixels that differ by more than 20 of 255 in some channel."""
    import numpy as np; from PIL import Image
    size, w = 1024, Image.new('RGB', (GAP + len(ANGLES) * (1024 + GAP), 2 * (1024 + GAP) + GAP), PAPER); global CELL; was, CELL = CELL, size
    for i, (turn, up) in enumerate(ANGLES):
        two = [shot(f, turn, up).convert('RGB') for f in (os.path.abspath(old), 'ours/penguin.glb')]
        print('turn %3d, height %d: %.3f %% of the pixels differ by more than 20 of 255' % (turn, up, 100 * (np.abs(np.array(two[0]).astype(int) - np.array(two[1])).max(2) > 20).mean()))
        for j, im in enumerate(two): w.paste(im, (GAP + i * (size + GAP), GAP + j * (size + GAP)))
    CELL = was; w.resize((w.width * 2 // 5, w.height * 2 // 5), Image.LANCZOS).save(out, quality=90)


if __name__ == '__main__':
    what, *more = sys.argv[1:]
    if what == 'judged': judged(more[0])
    elif what == 'views': views(more[0])
    elif what == 'same': same(*more)
    elif what == 'all': together(more[0], [f'row_{s}.png' for s in ROWS], NAMES)
    elif what == 'both': together(more[0], ['before_chest.png', 'before_penguin.png'], ('Input picture', 'Ours before', 'Ours now'))
    elif what == 'before': row(more[0], True)
    else: row(what)
