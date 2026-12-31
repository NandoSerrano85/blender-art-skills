"""python3 sheet.py teapot|chest|penguin: one row of the report's picture, row_<subject>.png: the input picture, ours, and the three generators, all with the camera and
light of tools/compare.py, turned the way the input picture is.   python3 sheet.py all out.jpg: the three rows under one line of names."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, *['..'] * 3, 'tools'))
ROWS = {'teapot': ('an_illustration_of_a_teapot', 30, 12), 'chest': ('an_antique_chest', -30, 14), 'penguin': ('a_baby_penguin_wearing_a_blue_hat', 12, 8)}
NAMES = ('Input picture', 'Ours', 'Meshy 7', 'Hunyuan3D 2.1', 'TRELLIS.2'); CELL, GAP, PAPER = 560, 10, (232, 227, 217)


def row(subject):
    import bpy, compare as c, numpy as np
    from PIL import Image
    folder, turn, up = ROWS[subject]; cells = [Image.open(f'arena/in/{folder}.jpg').convert('RGB').resize((CELL, CELL), Image.LANCZOS)]
    for f in (f'ours/{subject}.glb', *(f'arena/{folder}/{m}.glb' for m in ('Meshy-7', 'Hunyuan3D-2.1', 'TRELLIS.2-4B'))):
        bpy.ops.wm.read_factory_settings(use_empty=True); objs = c.intake.load(f); c.fit(objs); meshes = [o for o in objs if o.type == 'MESH']; sc = bpy.context.scene
        sc.render.engine = 'CYCLES'; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'Standard'; c.studio.softbox(meshes); c.studio.camera(meshes, azimuth=turn, elevation=up, size=(CELL, CELL), margin=1.12)
        cells.append(Image.fromarray((np.clip(c.review.shoot(CELL, 32)[:, :, :3], 0, 1) * 255).astype('uint8')))
    w = Image.new('RGB', (GAP + 5 * (CELL + GAP), CELL + GAP), PAPER); [w.paste(i, (GAP + k * (CELL + GAP), 0)) for k, i in enumerate(cells)]; w.save(f'row_{subject}.png')


def together(out):
    from PIL import Image, ImageDraw, ImageFont
    rows = [Image.open(f'row_{s}.png') for s in ROWS]; top = 60; w = Image.new('RGB', (rows[0].width, top + sum(r.height for r in rows)), PAPER); d = ImageDraw.Draw(w); font = ImageFont.load_default(30)
    for k, n in enumerate(NAMES): d.text((GAP + k * (CELL + GAP) + CELL / 2, top / 2), n, fill=(30, 28, 26), font=font, anchor='mm')
    for k, r in enumerate(rows): w.paste(r, (0, top + k * r.height))
    w.save(out, quality=88)


if __name__ == '__main__': together(sys.argv[2]) if sys.argv[1] == 'all' else row(sys.argv[1])
